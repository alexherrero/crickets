#!/usr/bin/env python3
"""Wiring tests for /coordinate and the sessions it starts (task 117, step 1).

/coordinate runs a whole plan from one session: a child per step, each result
checked and recorded before the child is archived. The contract lives in three
files, so these tests hold them together: the command (what a run authorizes, what
still stops, how a child is briefed and checked), and /work and the worker agent
(what a session with a coordinator does differently).

stdlib only.
"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
import wiring_checks as wc  # noqa: E402

_ROOT = _HERE.parent
_DL = _ROOT / "src" / "development-lifecycle"
COORDINATE = _DL / "commands" / "coordinate.md"
WORK = _DL / "commands" / "work.md"
WORKER = _DL / "agents" / "worker.md"
_DIST = _ROOT / "dist"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _section(text: str, heading: str) -> str:
    """The section's body: from its heading to the next one at the same level or above."""
    level = len(heading) - len(heading.lstrip("#"))
    body = text.split(heading + "\n", 1)[1]
    return re.split(r"^#{1,%d} " % level, body, maxsplit=1, flags=re.MULTILINE)[0]


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.text = _read(COORDINATE)

    def test_what_a_run_authorizes(self):
        said = _section(self.text, "## What running this authorizes")
        self.assertIn("For this plan only", said)
        for needle in ("starting a child session for each step", "Auto-fix",
                       "once their required checks pass", "archiving a child after you have checked its result",
                       "routine choice, listed in the closing report"):
            self.assertIn(needle, said)
        self.assertEqual(len(re.findall(r"^- ", said, re.MULTILINE)), 5,
                         "a run authorizes five things; a sixth needs the operator's approval")

    def test_what_still_stops(self):
        stops = _section(self.text, "## What still stops for the operator")
        for needle in ("change to the approved spec", "turns out to be wrong", "irreversible",
                       "force-push", "published tag", "immutable publish or migration",
                       "deleting the operator's files", "credential", "real money", "live trading system",
                       "loosening a security or permission setting"):
            self.assertIn(needle, stops)

    def test_the_coordinator_is_the_only_writer_and_never_speaks_for_the_operator(self):
        rules = _section(self.text, "## Rules")
        self.assertIn("only writer of the plan, its tracker and its progress log", rules)
        self.assertIn("Never tell a child the operator approved something the operator has not said", rules)
        self.assertIn("One tag writer per repo", rules)
        self.assertIn("never in a question dialog", rules)

    def test_no_session_tools_stops_and_points_to_work(self):
        check = _section(self.text, "### 1. Check that you can run it")
        for needle in ("bare terminal", "Antigravity", "stop:", "Run `/work`",
                       "operator should open the coordinator session themself"):
            self.assertIn(needle, check)

    def test_it_takes_a_path_a_task_name_or_the_resolved_plan(self):
        read = _section(self.text, "### 2. Read the plan")
        self.assertIn("Given a path", read)
        self.assertIn("On exit 1, stop: AgentM is missing", read)
        self.assertIn("scripts/resolve_plan.py", read)
        self.assertIn("[<task name>]", read)
        self.assertEqual(wc.unguarded_agentm_calls(self.text), [])
        self.assertIn("If any `plan_tracker.py` call in this run exits 3, there is no tracker to write", read)

    def test_steps_run_side_by_side_only_with_no_shared_file_or_needed_result(self):
        waves = _section(self.text, "### 3. Sort the steps into waves")
        self.assertIn("neither edits a file the other edits and neither needs the other's result", waves)
        self.assertIn("Two steps that tag or release in the same repo never run together", waves)

    def test_every_brief_has_its_parts(self):
        start = _section(self.text, "### 4. Start the children")
        for part in ("**The step:**", "**Files:**", "**Verification:**", "**The spec:**",
                     "**The child's rules**", "**Tags:**"):
            self.assertIn(part, start)

    def test_the_app_limits_and_the_refused_start(self):
        start = _section(self.text, "### 4. Start the children")
        self.assertIn("5 children working at once, and 10 starts for each message from the operator", start)
        self.assertIn('on a "children finished" wake-up that follows one, or that follows another such wake-up', start)
        self.assertIn("The app refuses it on a turn any other automated event began", start)
        self.assertIn("With 5 working, the next step waits for one to finish", start)
        self.assertIn("With 10 starts used, offer the next steps as cards", start)
        refused = start.split("**When a start is refused,**", 1)[1].split("\n\n", 1)[0]
        for needle in ("card", "say so once", "Never work around it"):
            self.assertIn(needle, refused)

    def test_a_child_is_checked_then_recorded_then_archived(self):
        done = _section(self.text, "### 5. When a child finishes")
        order = [done.index(s) for s in ("**Check it.**", "**Record it.**", "**Archive the child,** only now",
                                         "Then start every step that is now ready")]
        self.assertEqual(order, sorted(order))
        self.assertIn("on this same wake-up", done)
        self.assertIn("A child that stops at 1 or 3 goes no further: its step stays `[ ]`", done)
        self.assertIn("fetch first and run it with the merged commit checked out", done)
        for needle in ("If the step changed a repo, its pull request is merged", "when you run it yourself", "no background work, no open pull request "
                       "and no uncommitted file", "they must agree", "waiting on the operator is left alone",
                       "Stay quiet when nothing changed"):
            self.assertIn(needle, done)

    def test_decisions_are_answered_only_where_settled_and_collected_otherwise(self):
        decide = _section(self.text, "### 6. Decisions")
        self.assertIn("in two cases only", decide)
        self.assertIn("The spec, the plan or a recorded ruling settles it.** Give that answer, even when the child "
                      "recommends another", decide)
        self.assertIn("It is a routine choice.** Take the recommended answer", decide)
        self.assertIn("Message the child your answer, say it is yours", decide)
        self.assertIn("**one message**", decide)
        self.assertIn("Keep the other steps moving", decide)

    def test_the_closing_report_lists_the_choices_taken(self):
        self.assertIn("**every choice taken without asking,**", _section(self.text, "### 7. Close"))

    def test_it_stays_short(self):
        # The operator asked for clear rules over long explanation, so a model follows them all.
        self.assertLess(len(self.text.split()), 1700)


class ChildRulesTests(unittest.TestCase):
    """The same child rules, in the brief the coordinator sends and the two files a child loads."""

    HEADINGS = {WORK: "## When a coordinator started this session", WORKER: "## When a coordinator started it"}

    def _child_texts(self):
        brief = _section(_read(COORDINATE), "### 4. Start the children")
        yield "coordinate.md", " ".join(line.strip()[2:] for line in brief.splitlines()
                                        if line.strip().startswith("> "))
        for path, heading in self.HEADINGS.items():
            yield path.name, _section(_read(path), heading)

    def test_each_rule_is_in_all_three(self):
        rules = {
            "only its own step": r"[Oo]nly (?:this step|the step in your brief|its own step)",
            "no question dialog": r"[Nn]ever (?:use|open|opens) a question dialog",
            "the heading": r"section headed `Needs a decision`",
            "its four parts": r"the question, the options, (?:your|its) recommendation, and what is blocked"
                              r"|the question, the options, its recommendation, what is blocked",
            "hands off the plan": r"plan, (?:its )?tracker (?:or its|and) progress log",
            "Auto-fix where the host has it": r"Auto-fix\b.{0,60}where the host (?:has|offers) it",
            "stays until merged": r"until (?:it has merged|the merge)",
            "a report": r"[Ee]nds? with a report",
            "what shipped": r"what shipped, with links",
            "what was checked": r"what (?:you|it) checked",
            "what is left": r"what is left",
            "what was not checked": r"what (?:you|it) did not check",
            "the choices made": r"the choices (?:you|it) made, with (?:your|its) reasons",
        }
        for name, text in self._child_texts():
            for rule, pattern in rules.items():
                with self.subTest(file=name, rule=rule):
                    self.assertRegex(text, pattern)

    def test_work_applies_it_only_with_a_coordinator(self):
        work = _read(WORK)
        section = _section(work, self.HEADINGS[WORK])
        self.assertIn("only when your brief says a coordinator runs this plan", section)
        self.assertIn("Without one, skip it", section)
        # Everything else in /work is what a session with no coordinator reads.
        self.assertNotIn("coordinator", work.replace(section, "").replace(self.HEADINGS[WORK], ""))
        self.assertNotIn("Needs a decision", work.replace(section, ""))

    def test_the_brief_says_what_turns_the_section_on(self):
        brief = _section(_read(COORDINATE), "### 4. Start the children")
        self.assertIn("A coordinator runs this plan.", brief)

    def test_the_brief_carries_the_merge_rules_for_a_child_that_never_loads_work(self):
        # A release child follows the repo's release steps, so /work's section never reaches it.
        brief = _section(_read(COORDINATE), "### 4. Start the children")
        self.assertIn("rebase; never merge the base branch back, and never pass `--delete-branch`", brief)
        self.assertIn("Follow the repo's own `AGENTS.md`", brief)

    def test_a_child_opens_its_own_pull_request(self):
        # finalize_unit.py pushes with no pull request when the isolation mode is
        # `direct`, which is what a worktree with no .harness/project.json reads as.
        section = _section(_read(WORK), self.HEADINGS[WORK])
        self.assertIn("(`gh pr create`, then `gh pr merge --auto --squash`)", section)
        self.assertIn("A step that changes no repo opens no pull request", section)
        self.assertIn("rebase; never merge the base branch back, and never pass `--delete-branch`", section)

    def test_a_child_skips_what_another_child_could_share(self):
        # The plan's worktree pointer names one worktree, and the plan's one review
        # would run after its steps had already merged one by one.
        section = _section(_read(WORK), self.HEADINGS[WORK])
        self.assertIn("Skip step 1.5", section)
        self.assertIn("Review mode is `per-step`", section)

    def test_the_worker_applies_it_only_with_a_coordinator(self):
        section = _section(_read(WORKER), self.HEADINGS[WORKER])
        self.assertTrue(section.strip().startswith("If the brief says a coordinator runs the plan"))


class HostTests(unittest.TestCase):
    def test_it_ships_for_claude_code_only(self):
        plugin = "plugins/development-lifecycle"
        self.assertTrue((_DIST / "claude-code" / plugin / "commands" / "coordinate.md").is_file())
        self.assertFalse((_DIST / "antigravity" / plugin / "skills" / "coordinate").exists())


if __name__ == "__main__":
    unittest.main()
