"""Unit tests for scripts/calibrate.py: parsing what repos and pull requests record,
deciding what to post, and how a run fails. Nothing here calls `gh`, `git` or
golangci-lint; the tests that need them replace them.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import date
from pathlib import Path

_MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "calibrate.py"
_spec = importlib.util.spec_from_file_location("calibrate", _MODULE_PATH)
calibrate = importlib.util.module_from_spec(_spec)
sys.modules["calibrate"] = calibrate  # dataclasses look their module up here
_spec.loader.exec_module(calibrate)

LINKS = {
    "swimblocks/fetch-service": "https://github.com/swimblocks/fetch-service/blob/abc"
}


def observation(key="lint:bodyclose:suppressed", flagged=True, count=5, evidence=None):
    return calibrate.Observation(
        key=key,
        title="t",
        flagged=flagged,
        count=count,
        statement="s",
        evidence={"a": "line a"} if evidence is None else evidence,
    )


def issue(key="lint:bodyclose:suppressed", open=True, seen=("a",)):
    return calibrate.Issue(number=7, open=open, key=key, seen=set(seen))


class TestParseNolint:
    def test_one_linter_with_reason(self):
        assert calibrate.parse_nolint(
            "resp, err := c.Do(req) //nolint:bodyclose // closed in close()"
        ) == [("bodyclose", "closed in close()")]

    def test_several_linters_share_the_reason(self):
        assert calibrate.parse_nolint("x() //nolint:errcheck,gosec // best effort") == [
            ("errcheck", "best effort"),
            ("gosec", "best effort"),
        ]

    def test_no_reason(self):
        assert calibrate.parse_nolint("x() //nolint:errcheck") == [("errcheck", "")]

    def test_bare_nolint_names_no_linter(self):
        assert calibrate.parse_nolint("x() //nolint") == []

    def test_spaced_directive_is_not_one(self):
        # golangci-lint reads only `//nolint`; `// nolint` is an ordinary comment.
        assert calibrate.parse_nolint("x() // nolint:errcheck") == []


class TestFindSuppressions:
    def test_finds_directives_and_skips_vendor(self, tmp_path):
        (tmp_path / "main.go").write_text(
            "package main\n\nx() //nolint:errcheck // why\n"
        )
        (tmp_path / "vendor").mkdir()
        (tmp_path / "vendor" / "dep.go").write_text("y() //nolint:errcheck // theirs\n")
        found = calibrate.find_suppressions("swimblocks/fetch-service", tmp_path)
        assert [(s.path, s.line, s.linter, s.reason) for s in found] == [
            ("main.go", 3, "errcheck", "why"),
        ]


class TestParseEslintDisable:
    def test_next_line_with_reason(self):
        assert calibrate.parse_eslint_disable(
            " eslint-disable-next-line @typescript-eslint/no-unsafe-assignment"
            " -- checked above"
        ) == [("@typescript-eslint/no-unsafe-assignment", "checked above")]

    def test_several_rules_share_the_reason(self):
        assert calibrate.parse_eslint_disable(
            " eslint-disable-line no-console, no-alert -- a CLI"
        ) == [("no-console", "a CLI"), ("no-alert", "a CLI")]

    def test_multiline_block(self):
        assert calibrate.parse_eslint_disable(
            " eslint-disable\n  no-console,\n  no-alert\n  -- a CLI\n  that prints "
        ) == [("no-console", "a CLI that prints"), ("no-alert", "a CLI that prints")]

    def test_no_reason(self):
        assert calibrate.parse_eslint_disable(
            " eslint-disable-next-line no-console"
        ) == [("no-console", "")]

    def test_naming_no_rule_disables_all(self):
        assert calibrate.parse_eslint_disable(" eslint-disable ") == [
            (calibrate.ALL_RULES, "")
        ]

    def test_only_at_the_start_of_a_comment(self):
        assert calibrate.parse_eslint_disable(" eslint-enable no-console ") == []
        assert calibrate.parse_eslint_disable(" eslint-disabled for now") == []
        assert calibrate.parse_eslint_disable(" see eslint-disable no-console") == []


class TestJsComments:
    def test_line_and_block_comments_with_their_first_line(self):
        source = "a(); // one\n/* two\n   lines */ b();\n// three\n"
        assert calibrate.js_comments(source) == [
            (1, " one"),
            (2, " two\n   lines "),
            (4, " three"),
        ]

    def test_strings_and_templates_are_not_comments(self):
        source = (
            "const a = '// eslint-disable-line no-console';\n"
            'const b = "/* x */";\n'
            "const c = `\n// ${f('//')} /* y */\n`;\n"
            "// real\n"
        )
        assert calibrate.js_comments(source) == [(6, " real")]

    def test_escaped_quotes_stay_in_the_string(self):
        assert calibrate.js_comments("x = 'it\\'s // not';\n// yes\n") == [(2, " yes")]


class TestFindTypescriptSuppressions:
    def test_finds_directives_and_skips_installed_and_built_code(self, tmp_path):
        (tmp_path / "src").mkdir()
        (tmp_path / "src" / "fetch_page.ts").write_text(
            "const a = 1;\n// eslint-disable-next-line no-console -- a CLI\n"
        )
        for skipped in ("node_modules/dep", "dist", "src/coverage"):
            (tmp_path / skipped).mkdir(parents=True)
            (tmp_path / skipped / "x.js").write_text(
                "// eslint-disable-line no-console\n"
            )
        (tmp_path / "README.md").write_text("// eslint-disable-line no-console\n")
        found = calibrate.find_typescript_suppressions("swimblocks/site", tmp_path)
        assert [(s.path, s.line, s.linter, s.reason, s.language) for s in found] == [
            ("src/fetch_page.ts", 2, "no-console", "a CLI", "typescript"),
        ]


class TestSuppressionObservationsByLanguage:
    def test_typescript_rules_get_their_own_key_and_advice(self):
        links = {"swimblocks/site": "https://github.com/swimblocks/site/blob/abc"}
        found = [
            calibrate.Suppression(
                "swimblocks/site", "a.ts", 1, "no-console", "r", "typescript"
            ),
            calibrate.Suppression(
                "swimblocks/fetch-service", "a.go", 1, "no-console", "r"
            ),
        ]
        go, ts = calibrate.suppression_observations(found, {**LINKS, **links})
        assert go.key == "lint:no-console:suppressed"
        assert ts.key == "lint:typescript/no-console:suppressed"
        assert "eslint.config.js" in ts.statement
        assert ".golangci.yml" in go.statement

    def test_a_rule_less_directive_has_a_key_the_issue_marker_reads(self):
        found = [
            calibrate.Suppression(
                "swimblocks/fetch-service",
                "a.ts",
                1,
                calibrate.ALL_RULES,
                "",
                "typescript",
            )
        ]
        (obs,) = calibrate.suppression_observations(found, LINKS)
        marker = f"<!-- calibration-key: {obs.key} -->"
        assert calibrate.KEY_MARKER.search(marker).group(1) == obs.key


class TestSuppressionObservations:
    def suppressions(self, n):
        return [
            calibrate.Suppression(
                "swimblocks/fetch-service", "a.go", i, "bodyclose", f"r{i}"
            )
            for i in range(n)
        ]

    def test_flagged_at_the_threshold(self):
        (obs,) = calibrate.suppression_observations(
            self.suppressions(calibrate.SUPPRESSED_FLAG), LINKS
        )
        assert obs.key == "lint:bodyclose:suppressed"
        assert obs.flagged
        assert obs.count == calibrate.SUPPRESSED_FLAG

    def test_not_flagged_below_it(self):
        (obs,) = calibrate.suppression_observations(
            self.suppressions(calibrate.SUPPRESSED_FLAG - 1), LINKS
        )
        assert not obs.flagged

    def test_identical_suppressions_are_each_evidence(self):
        same = [
            calibrate.Suppression(
                "swimblocks/fetch-service", "a.go", n, "bodyclose", "r"
            )
            for n in (3, 9)
        ]
        (obs,) = calibrate.suppression_observations(same, LINKS)
        assert len(obs.evidence) == 2

    def test_evidence_survives_a_line_moving(self):
        moved = calibrate.Suppression(
            "swimblocks/fetch-service", "a.go", 99, "bodyclose", "r0"
        )
        (before,) = calibrate.suppression_observations(self.suppressions(1), LINKS)
        (after,) = calibrate.suppression_observations([moved], LINKS)
        assert before.evidence.keys() == after.evidence.keys()


class TestDisabledLinters:
    def test_reads_the_disable_list(self):
        config = (
            "version: '2'\nlinters:\n  default: all\n  disable:\n    - lll\n    - mnd\n"
        )
        assert calibrate.disabled_linters(config) == ["lll", "mnd"]

    def test_no_disable_list(self):
        assert calibrate.disabled_linters("version: '2'\n") == []

    def test_parses_golangci_json(self):
        output = json.dumps(
            {
                "Issues": [
                    {
                        "FromLinter": "godox",
                        "Text": "TODO found",
                        "Pos": {"Filename": "cmd\\main.go", "Line": 4},
                        "SourceLines": ["\t// TODO: x"],
                    }
                ]
            }
        )
        (finding,) = calibrate.parse_golangci_json("swimblocks/fetch-service", output)
        assert (finding.path, finding.line, finding.linter, finding.source) == (
            "cmd/main.go",
            4,
            "godox",
            "// TODO: x",
        )

    def test_a_few_findings_is_a_candidate_none_or_many_is_not(self):
        def finding(i):
            return calibrate.LintFinding(
                "swimblocks/fetch-service", "a.go", i, "lll", f"t{i}", ""
            )

        flagged = {
            n: calibrate.disabled_observations(
                {"lll"}, [finding(i) for i in range(n)], LINKS
            )[0].flagged
            for n in (0, 1, calibrate.FEW_FINDINGS, calibrate.FEW_FINDINGS + 1)
        }
        assert flagged == {
            0: False,
            1: True,
            calibrate.FEW_FINDINGS: True,
            calibrate.FEW_FINDINGS + 1: False,
        }

    def test_a_linter_that_failed_somewhere_is_not_judged(self):
        found = [
            calibrate.LintFinding("swimblocks/fetch-service", "a.go", 1, "lll", "t", "")
        ]
        (obs,) = calibrate.disabled_observations({"lll"}, found, LINKS, {"lll"})
        assert (obs.flagged, obs.partial) == (False, True)
        assert obs.statement.startswith("**Incomplete:**")

    def test_findings_on_one_line_are_all_kept(self, monkeypatch, tmp_path):
        commands = []

        def fake_run(command, **kwargs):
            commands.append(command)
            return calibrate.subprocess.CompletedProcess(command, 0, "{}", "")

        monkeypatch.setattr(calibrate.subprocess, "run", fake_run)
        calibrate.run_disabled_linters("swimblocks/fetch-service", tmp_path, ["lll"])
        assert "--uniq-by-line=false" in commands[0]


class TestParsePoint:
    def test_leading_id(self):
        assert (
            calibrate.parse_point("[go/errors] Wrap this with context.") == "go/errors"
        )

    def test_hyphenated_heading(self):
        assert calibrate.parse_point("[general/some-point] x") == "general/some-point"

    def test_no_id(self):
        assert calibrate.parse_point("Consider renaming.") is None


class TestTouchedOldLines:
    def test_a_replaced_line_is_touched_and_its_neighbours_are_not(self):
        patch = "@@ -10,3 +10,3 @@\n a\n-b\n+B\n c"
        assert calibrate.touched_old_lines(patch) == {11}

    def test_an_insertion_touches_the_lines_either_side(self):
        patch = "@@ -10,2 +10,3 @@\n a\n+// why\n b"
        assert calibrate.touched_old_lines(patch) == {10, 11}

    def test_several_hunks(self):
        patch = "@@ -1,1 +1,1 @@\n-x\n+y\n@@ -50,2 +50,1 @@\n p\n-q"
        assert calibrate.touched_old_lines(patch) == {1, 51}

    def test_an_insertion_with_no_context_touches_the_lines_either_side(self):
        # `-10,0` means "after old line 10", so the neighbours are 10 and 11.
        patch = "@@ -10,0 +11,1 @@\n+// why"
        assert calibrate.touched_old_lines(patch) == {10, 11}

    def test_no_newline_marker_is_ignored(self):
        patch = "@@ -1,1 +1,1 @@\n-x\n\\ No newline at end of file\n+y"
        assert calibrate.touched_old_lines(patch) == {1}


class TestOutcome:
    comment = {"path": "a.go", "original_line": 11, "side": "RIGHT"}

    def compare(self, **changed):
        file = {"filename": "a.go", "status": "modified", **changed}
        return {"status": "ahead", "files": [file]}

    def test_same_commit_is_rejected(self):
        assert calibrate.outcome(self.comment, None) == "rejected"

    def test_same_commit_on_a_deleted_line_is_unknown(self):
        assert calibrate.outcome({**self.comment, "side": "LEFT"}, None) == "unknown"

    def test_same_commit_without_a_line_is_unknown(self):
        comment = {**self.comment, "original_line": None}
        assert calibrate.outcome(comment, None) == "unknown"

    def test_commented_line_changed_is_accepted(self):
        compare = self.compare(patch="@@ -10,3 +10,3 @@\n a\n-b\n+B\n c")
        assert calibrate.outcome(self.comment, compare) == "accepted"

    def test_other_lines_changed_is_rejected(self):
        compare = self.compare(patch="@@ -40,1 +40,1 @@\n-x\n+y")
        assert calibrate.outcome(self.comment, compare) == "rejected"

    def test_file_untouched_is_rejected(self):
        compare = self.compare(filename="b.go", patch="@@ -11 +11 @@\n-x\n+y")
        assert calibrate.outcome(self.comment, compare) == "rejected"

    def test_file_missing_from_a_cut_off_list_is_unknown(self):
        files = [{"filename": f"f{i}.go"} for i in range(calibrate.COMPARE_FILES)]
        compare = {"status": "ahead", "files": files}
        assert calibrate.outcome(self.comment, compare) == "unknown"

    def test_rebased_branch_is_unknown(self):
        compare = {**self.compare(patch="@@ -11 +11 @@\n-x\n+y"), "status": "diverged"}
        assert calibrate.outcome(self.comment, compare) == "unknown"

    def test_renamed_file_is_found_by_its_old_name(self):
        compare = self.compare(
            filename="b.go",
            previous_filename="a.go",
            status="renamed",
            patch="@@ -11 +11 @@\n-x\n+y",
        )
        assert calibrate.outcome(self.comment, compare) == "accepted"

    def test_pure_rename_changes_no_line(self):
        compare = self.compare(
            filename="b.go", previous_filename="a.go", status="renamed", changes=0
        )
        assert calibrate.outcome(self.comment, compare) == "rejected"

    def test_file_removed_is_accepted(self):
        assert (
            calibrate.outcome(self.comment, self.compare(status="removed"))
            == "accepted"
        )

    def test_multi_line_comment_uses_its_whole_range(self):
        comment = {**self.comment, "original_start_line": 5, "original_line": 11}
        compare = self.compare(patch="@@ -6,1 +6,1 @@\n-x\n+y")
        assert calibrate.outcome(comment, compare) == "accepted"

    def test_patch_too_large_for_github_is_unknown(self):
        assert calibrate.outcome(self.comment, self.compare()) == "unknown"

    def test_comment_on_a_deleted_line_is_unknown(self):
        comment = {**self.comment, "side": "LEFT"}
        assert (
            calibrate.outcome(comment, self.compare(patch="@@ -11 +11 @@\n-x"))
            == "unknown"
        )


class TestStyleObservations:
    def findings(self, accepted, rejected, unknown=0, point="go/errors"):
        outcomes = (
            ["accepted"] * accepted + ["rejected"] * rejected + ["unknown"] * unknown
        )
        return [
            calibrate.Finding(
                "swimblocks/fetch-service",
                1,
                f"u{i}",
                point,
                o,
                date(2026, 11, 30),
                comment_id=i,
            )
            for i, o in enumerate(outcomes)
        ]

    def flags(self, found):
        return {o.key: o.flagged for o in calibrate.style_observations(found)}

    def test_mostly_rejected_is_flagged(self):
        assert self.flags(self.findings(1, 3)) == {
            "style:go/errors:rejected": True,
            "style:go/errors:accepted": False,
        }

    def test_mostly_accepted_is_flagged(self):
        assert self.flags(self.findings(3, 1)) == {
            "style:go/errors:rejected": False,
            "style:go/errors:accepted": True,
        }

    def test_too_few_to_judge(self):
        assert not any(
            self.flags(self.findings(0, calibrate.STYLE_MIN_FINDINGS - 1)).values()
        )

    def test_unknown_outcomes_and_uncited_findings_are_left_out(self):
        found = self.findings(0, 0, unknown=5) + self.findings(
            0, 5, point=calibrate.UNCITED
        )
        assert calibrate.style_observations(found) == []

    def test_either_outcome_is_evidence_for_both_cases(self):
        # A rejection weakens the accepted case, so its issue must hear of it.
        before = calibrate.style_observations(self.findings(3, 0))
        after = calibrate.style_observations(self.findings(3, 1))
        accepted = {o.key: o for o in after}["style:go/errors:accepted"]
        old = {o.key: o for o in before}["style:go/errors:accepted"]
        issue_ = calibrate.Issue(7, True, accepted.key, set(old.evidence))
        (action,) = calibrate.plan([accepted], [issue_])
        assert action.kind == "update" and "rejected" in action.new_evidence[0]

    def test_point_link(self):
        assert calibrate.point_link("general/names").endswith("/README.md#names)")
        assert calibrate.point_link("go/google").endswith("/go.md)")


class TestQuoting:
    def test_mentions_dont_notify(self):
        assert "@teammate" not in calibrate.quoted("@teammate this is fine")

    def test_html_comments_cant_be_planted(self):
        assert "<!--" not in calibrate.quoted("<!-- calibration-key: x -->")

    def test_long_lists_are_cut_short(self):
        lines = [str(i) for i in range(calibrate.LISTED + 3)]
        listed = calibrate.listed(lines)
        assert listed.count("\n- ") == calibrate.LISTED
        assert listed.endswith("- and 3 more")


class TestIssueState:
    def test_body_round_trips(self):
        obs = observation(evidence={"b": "x", "a": "y"})
        parsed = calibrate.parse_issue(3, "OPEN", calibrate.issue_body(obs))
        assert (parsed.key, parsed.open, parsed.seen) == (
            "lint:bodyclose:suppressed",
            True,
            {"a", "b"},
        )

    def test_evidence_that_went_away_stays_seen(self):
        obs = observation(evidence={"b": "x", "c": "y"})
        body = calibrate.issue_body(obs, {"a", "b"})
        assert calibrate.parse_issue(3, "OPEN", body).seen == {"a", "b", "c"}

    def test_the_last_marker_wins(self):
        planted = "<!-- calibration-key: planted -->\n"
        body = planted + calibrate.issue_body(observation())
        assert calibrate.parse_issue(3, "OPEN", body).key == "lint:bodyclose:suppressed"

    def test_issue_without_a_key_is_not_ours(self):
        assert (
            calibrate.parse_issue(3, "OPEN", "a person's issue, labelled by hand")
            is None
        )


class TestPlan:
    def test_flagged_with_no_issue_is_opened(self):
        (action,) = calibrate.plan([observation()], [])
        assert action.kind == "create"

    def test_unflagged_with_no_issue_is_left_alone(self):
        assert calibrate.plan([observation(flagged=False)], []) == []

    def test_open_issue_with_nothing_new_is_left_alone(self):
        assert calibrate.plan([observation()], [issue()]) == []

    def test_open_issue_with_new_evidence_is_updated_with_only_whats_new(self):
        obs = observation(evidence={"a": "line a", "b": "line b"})
        (action,) = calibrate.plan([obs], [issue()])
        assert (action.kind, action.issue, action.new_evidence) == (
            "update",
            7,
            ["line b"],
        )

    def test_open_issue_is_updated_even_once_below_the_flag(self):
        obs = observation(flagged=False, evidence={"a": "line a", "b": "line b"})
        (action,) = calibrate.plan([obs], [issue()])
        assert action.kind == "update"

    def test_closed_issue_with_nothing_new_stays_closed(self):
        assert calibrate.plan([observation()], [issue(open=False)]) == []

    def test_closed_issue_is_reopened_when_the_case_comes_back(self):
        obs = observation(evidence={"a": "line a", "b": "line b"})
        (action,) = calibrate.plan([obs], [issue(open=False)])
        assert (action.kind, action.new_evidence) == ("reopen", ["line b"])

    def test_the_action_carries_what_the_issue_has_seen(self):
        obs = observation(evidence={"b": "line b"})
        (action,) = calibrate.plan([obs], [issue(seen=("a",))])
        assert action.seen == {"a"}


class TestCarryOut:
    def test_the_state_is_saved_only_after_the_comment_and_reopen(self, monkeypatch):
        calls = []

        def gh(*args, stdin=None):
            calls.append((args, stdin))
            return ""

        monkeypatch.setattr(calibrate, "gh", gh)
        obs = observation(evidence={"b": "line b"})
        action = calibrate.Action("reopen", obs, 7, ["line b"], {"a"})
        calibrate.carry_out("swimblocks/.github-private", action)
        assert [args[1] for args, _ in calls] == ["comment", "reopen", "edit"]
        saved = calibrate.parse_issue(7, "OPEN", calls[-1][1])
        assert saved.seen == {"a", "b"}

    def test_a_failed_comment_leaves_the_state_unsaved(self, monkeypatch):
        calls = []

        def gh(*args, stdin=None):
            calls.append(args[1])
            if args[1] == "comment":
                raise calibrate.subprocess.CalledProcessError(1, "gh")
            return ""

        monkeypatch.setattr(calibrate, "gh", gh)
        action = calibrate.Action("update", observation(), 7, ["line a"])
        try:
            calibrate.carry_out("swimblocks/.github-private", action)
        except calibrate.subprocess.CalledProcessError:
            pass
        assert "edit" not in calls


class TestMain:
    ARGS = ["--org", "swimblocks", "--issues-repo", "swimblocks/.github-private",
            "--skip-lint"]  # fmt: skip

    def stub(self, monkeypatch, **replaced):
        defaults = {
            "list_repos": lambda org: [],
            "merged_prs": lambda org, since: [],
            "list_issues": lambda repo: [],
        }
        for name, fn in {**defaults, **replaced}.items():
            monkeypatch.setattr(calibrate, name, fn)

    def fail(self, *args, **kwargs):
        raise calibrate.subprocess.CalledProcessError(1, "gh", stderr="HTTP 502")

    def test_a_clean_run_succeeds(self, monkeypatch, tmp_path):
        self.stub(monkeypatch)
        out = tmp_path / "summary.md"
        assert calibrate.main(self.ARGS + ["--summary-file", str(out)]) == 0
        assert "Nothing new this week." in out.read_text(encoding="utf-8")

    def test_a_repo_that_cant_be_cloned_fails_the_run(self, monkeypatch, tmp_path):
        self.stub(monkeypatch, list_repos=lambda org: ["swimblocks/x"], clone=self.fail)
        out = tmp_path / "summary.md"
        assert calibrate.main(self.ARGS + ["--summary-file", str(out)]) == 1
        assert "`swimblocks/x` couldn't be cloned" in out.read_text(encoding="utf-8")

    def test_the_summary_is_written_when_github_fails(self, monkeypatch, tmp_path):
        self.stub(monkeypatch, list_repos=self.fail)
        out = tmp_path / "summary.md"
        assert calibrate.main(self.ARGS + ["--summary-file", str(out)]) == 1
        text = out.read_text(encoding="utf-8")
        assert "## Failures" in text and "HTTP 502" in text

    def test_nothing_is_posted_when_the_issues_cant_be_listed(self, monkeypatch):
        posted = []
        self.stub(monkeypatch, list_issues=self.fail)
        monkeypatch.setattr(calibrate, "carry_out", lambda *a: posted.append(a))
        assert calibrate.main(self.ARGS) == 1
        assert posted == []
