#!/usr/bin/env python3
"""Wiring tests for `--council` on a loop that writes: what the commands, the two agents and
the reference page promise about the code council.

Most of it is prose an agent follows, so each test pins the line that makes one promise.
test_council.py runs `--check --council`, test_council_review.py the ownership check, and
test_loop_record.py the record.

stdlib only.
"""
from __future__ import annotations

import importlib.util
import io
import re
import shlex
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

_ROOT = _HERE.parent
_DL = _ROOT / "src" / "development-lifecycle"
_CR = _ROOT / "src" / "code-review"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


lr = _load("loop_record", _DL / "scripts" / "loop_record.py")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


DEVELOPER = _read(_DL / "commands" / "developer-workflow.md")
CREATIVE = _read(_DL / "commands" / "creative-workflow.md")
PLAN = _read(_DL / "commands" / "plan.md")
WORK = _read(_DL / "commands" / "work.md")
REFERENCE = _read(_DL / "reference" / "code-council.md")
TECH_LEAD = _read(_CR / "agents" / "tech-lead.md")
AUDITOR = _read(_CR / "agents" / "security-auditor.md")
CUE = "This is a council review."
ASKED = next(line for line in DEVELOPER.splitlines() if line.startswith("**The council.**"))


def part(text: str, head: str) -> str:
    return text.split("\n" + head, 1)[1].split("\n## ", 1)[0]


class CommandTests(unittest.TestCase):
    def test_the_flag_works_without_check(self):
        head = DEVELOPER.split("---", 2)[1]
        self.assertIn("|  --council  |", head)
        self.assertRegex(DEVELOPER, r"loop_record\.py init --record <record>[^`]*\[--council\]")

    def test_the_page_is_read_at_step_0_before_any_reviewer(self):
        self.assertIn("With `--council` and no `--check`, read `${CLAUDE_PLUGIN_ROOT}/reference/code-council.md` now, "
                      "before any reviewer is called", ASKED)
        self.assertLess(DEVELOPER.index(ASKED), DEVELOPER.index("### 1. Anchor"))

    def test_every_cross_model_call_goes_through_the_ownership_check(self):
        self.assertIn('the direction check included, goes through `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/council_review.py"`', ASKED)
        self.assertIn("The direction check is the first", part(REFERENCE, "## Cross-model calls"))

    def test_without_the_flag_the_ordinary_round_is_as_before(self):
        self.assertIn("Without the flag, nothing changes", ASKED)
        rounds = DEVELOPER.split("### 6. Focused passes", 1)[1].split("### 7.", 1)[0]
        self.assertNotIn("council", rounds.lower())
        for line in ("Correctness is one pass with one reviewer; it also covers simplicity.",
                     "Run `cross-review.sh --tier <tier> --pass <name>` on `<scratch>/<name>.txt`",
                     "For correctness, `<contract>` is the spec plus one more rule"):
            self.assertIn(line, rounds)

    def test_there_is_no_council_for_writing(self):
        self.assertIn("Writing and sound get today's reviews", CREATIVE)
        rec = lr.new_record("create", "large", prose=True, council=True)
        self.assertEqual([e["name"] for e in rec["passes"] if "seats" in e], [])


class SeatTests(unittest.TestCase):
    def test_who_takes_each_seat_on_each_host(self):
        rows = {r.split("|")[1].strip(" `"): r.split("|")[2:4] for r in part(REFERENCE, "## The seats").splitlines()
                if r.startswith("| `")}
        self.assertEqual(tuple(rows), lr.SEATS["correctness"])
        self.assertIn("Gemini", rows["bugs"][0])
        self.assertIn("Claude", rows["bugs"][1], "the models swap in Antigravity")
        self.assertIn("`code-review:tech-lead`", rows["tech-lead"][0])
        self.assertIn("Name no model", rows["tech-lead"][0])
        self.assertIn("`code-review:security-auditor` agent, model sonnet", rows["security"][0])
        for seat in ("tech-lead", "security"):
            self.assertIn("Gemini", rows[seat][1])

    def test_every_agent_the_page_starts_has_its_model_said(self):
        lines = REFERENCE.splitlines()
        for agent, model in (("code-review:tech-lead", "Name no model: it runs on the session's"),
                             ("code-review:security-auditor", "model sonnet"),
                             ("code-review:adversarial-reviewer", "Name no model: it runs on the session's"),
                             ("general-purpose", "Name no model: it runs on the session's")):
            starts = [x for x in lines if f"`{agent}`" in x]
            self.assertEqual(len(starts), 1, agent)
            said = starts[0].split("|")[2] if starts[0].startswith("|") else starts[0]
            self.assertIn(model, said, agent)

    def test_the_plain_stand_in_is_told_the_form_of_a_finding(self):
        without = part(REFERENCE, "## Without the code-review plugin")
        for words in ("Change no files", "DEFECT path:line", "NO ISSUES FOUND"):
            self.assertIn(words, without)

    def test_without_the_plugin_is_said_before_the_steps_that_need_it(self):
        without = part(REFERENCE, "## Without the code-review plugin")
        self.assertLess(REFERENCE.index("## Without the code-review plugin"), REFERENCE.index("## The material"))
        for words in ("`sibling_plugin.py` says `code-review` isn't installed", "write the material file yourself",
                      "takes the `bugs` seat as a `stand-in`",
                      "The `tech-lead` and `security` seats didn't run"):
            self.assertIn(words, without)
        self.assertNotIn("plugin", part(REFERENCE, "## The round"))

    def test_without_the_plugin_the_ownership_stop_runs_before_any_reviewer(self):
        without = part(REFERENCE, "## Without the code-review plugin")
        self.assertIn("this applies from the direction check on", without)
        first = next(x for x in without.splitlines() if x.startswith("- "))
        for words in ("Before any reviewer of the run, the direction check's included", "council_review.py < /dev/null`",
                      "`BypassSandbox: true`", "**Exit 4** stops the whole loop", "**Exit 2** means carry on",
                      "Only Antigravity's stop is checked then",
                      "Don't call it again"):
            self.assertIn(words, first)
        self.assertNotIn("already went through it", REFERENCE)

    def test_without_the_plugin_no_later_round_calls_the_ownership_check_again(self):
        section = REFERENCE.split("## Without the code-review plugin", 1)[1].split("\n## ", 1)[0]
        self.assertIn("Don't call it again in this run: later rounds use the same plain agent, "
                      "one reviewer.", section)

    def test_the_contract_is_the_spec_alone_and_one_file_for_all(self):
        material = part(REFERENCE, "## The material")
        self.assertIn("the contract is the spec alone. Leave out the simplicity rule", material)
        self.assertIn("All three get that one file", material)

    def test_the_text_holds_nothing_but_the_files_path(self):
        material = part(REFERENCE, "## The material")
        said = re.search(r"```\n(.+?)\n```", material, re.S).group(1)
        self.assertEqual(re.findall(r"<[^>]+>", said), ["<path>"])
        for words in ("Read all of that file: ARTIFACT", "CONTRACT", "RULES", "The repository is open to you",
                      "Run none of the change's code", "Report every defect", "Your findings must be your own"):
            self.assertIn(words, said)
        self.assertIn("never what another reviewer found", material)

    def test_they_start_together(self):
        self.assertIn("Start all three together and wait for all three", part(REFERENCE, "## The round"))

    def test_a_stand_in_takes_the_bugs_seat_and_nothing_takes_a_signed_out_one(self):
        round_one = part(REFERENCE, "## The round")
        self.assertIn("**1 or 2 with `CROSS-REVIEW-DEGRADED`:** the `adversarial-reviewer` agent (`code-review:adversarial-reviewer` "
                      "in Claude Code) takes the bugs seat, with the text above",
                      round_one)
        sign_in = next(x for x in round_one.splitlines() if x.startswith("- **3:**"))
        for words in ("Stop, ask the operator", "Nothing takes the seat", "run that seat again on the same file"):
            self.assertIn(words, sign_in)
        calls = part(REFERENCE, "## Cross-model calls")
        self.assertIn("**Exit 4**, on any of these calls, means this session may not see the code: stop the whole loop", calls)
        self.assertIn("started once more. If it fails again, its seat didn't run", round_one)

    def test_later_rounds_have_one_reviewer(self):
        later = part(REFERENCE, "## Round two on")
        for words in ("One reviewer", "with the simplicity rule back", "still goes through `council_review.py`",
                      "The `security` pass, when the record has one, still runs"):
            self.assertIn(words, later)

    def test_it_says_when_there_is_no_round_for_it(self):
        when = part(REFERENCE, "## When it applies")
        for words in ("Round one of the correctness pass", "at medium and large", "A small task and `per-plan` review have no round",
                      "Say it in one line"):
            self.assertIn(words, when)


class AgentTests(unittest.TestCase):
    def test_the_tech_lead_cant_edit_and_asks_the_five_questions(self):
        tools = re.search(r"^tools: (.+)$", TECH_LEAD, re.M).group(1).split(", ")
        self.assertEqual(tools, ["Read", "Glob", "Grep", "Bash"])
        self.assertNotRegex(TECH_LEAD, r"(?m)^model:")
        self.assertEqual(len(re.findall(r"(?m)^\d\. .+\?", TECH_LEAD)), 5)
        self.assertIn("never run the change's code", TECH_LEAD)

    def test_each_of_its_findings_shows_something(self):
        self.assertIn("`FINDING <file>:<line> [kind]`", TECH_LEAD)
        self.assertEqual(tuple(re.findall(r"(?m)^   - `([a-z-]+)`: ", TECH_LEAD)), lr.SHOWS)
        self.assertEqual(tuple(re.findall(r"(?m)^\| `([a-z][a-z-]*)` \|", part(REFERENCE, "## Record it"))), lr.SHOWS)
        self.assertIn("Without that proof it is `noise`", REFERENCE)

    def test_the_auditor_looks_for_lost_saves_and_crashes_only_in_a_council(self):
        body = AUDITOR.split("---", 2)[2]
        before, rest = body.split("**Council review or not.**", 1)
        council, after = rest.split("**Required output — one of:**", 1)
        self.assertIn(f'If the request says "{CUE}", do everything below and also the next two checks', council)
        self.assertIn("If it doesn't, skip the two checks: don't run them, report them or mention them", council)
        for words in ("`DEFECT <file>:<line> [lost save]`", "`DEFECT <file>:<line> [crash on bad input]`",
                      "also one that touches no tier", "one sentence for each of them too"):
            self.assertIn(words, council)
        self.assertNotRegex(before + after, r"(?i)lost save|crash")
        self.assertIn(f'Only when the request says "{CUE}"', AUDITOR.split("---", 2)[1])
        for tier in ("**Tier 1 —", "**Tier 2 —", "**Tier 3 —"):
            self.assertIn(tier, after)

    def test_in_a_council_defect_is_a_form_and_scope_doesnt_limit_the_two_checks(self):
        council = AUDITOR.split("In a council review only:", 1)[1].split("**Required output", 1)[0]
        self.assertIn("For these two checks, `DEFECT` is a form too, "
                      "and the Scope line below doesn't limit them.", council)


class CueTests(unittest.TestCase):
    def test_both_councils_give_their_agents_the_same_sentence(self):
        said = re.search(r"```\n(.+?)\n```", part(REFERENCE, "## The material"), re.S).group(1)
        self.assertTrue(said.startswith(f"{CUE} Review the change in <path>."), said)
        sys.path.insert(0, str(_DL / "scripts"))
        try:
            brief = _load("council_for_cue", _DL / "scripts" / "council.py").brief(Path("note"), {"kind": "file"})
        finally:
            sys.path.remove(str(_DL / "scripts"))
        self.assertTrue(brief.startswith(f"{CUE} Review the change in "), brief)

    def test_the_ordinary_security_pass_doesnt_say_it(self):
        self.assertIn("The `security` pass is a dispatch of the `security-auditor` agent", DEVELOPER)
        self.assertNotIn(CUE, DEVELOPER)


class PlanStepTests(unittest.TestCase):
    def test_a_plan_step_can_ask_and_is_never_given_it_unasked(self):
        flags = next(x for x in PLAN.splitlines() if x.startswith("**Flags**"))
        self.assertIn("`--council`, alone or on the same line", flags)
        self.assertIn("Never add it unasked", flags)

    def test_work_passes_it_to_each_loop(self):
        flags = next(x for x in WORK.splitlines() if x.startswith("- **Pass on the step's Flags.**"))
        self.assertIn("Hand them to its loop as written, to each loop for `both`", flags)
        self.assertNotIn("`--council` goes to", flags)
        self.assertNotIn("without a council", flags)
        self.assertIn("make the one record once, with `--profile both`", flags)
        self.assertIn("each council reads only its own half's files", flags)


class RecordCallTests(unittest.TestCase):
    def calls(self):
        """Every `loop_record.py` call on the page, in order, as argument lists."""
        fill = {"<record>": "r.json", "<model>": "sonnet", "<why>": "why", "<finding>": "a fault"}
        out = [[fill.get(a, a) for a in shlex.split(span)]
               for span in re.findall(r"`loop_record\.py ([^`]+)`", REFERENCE) if not span.startswith("init ")]
        self.assertEqual(sorted({c[0] for c in out}), ["add", "cross-review", "open-round", "seat"])
        return out

    def test_each_record_call_on_the_page_is_accepted_as_written(self):
        with tempfile.TemporaryDirectory() as d:
            record = str(Path(d) / "loop.json")
            lr.save(record, lr.new_record("build", "large", council=True))
            for call in self.calls():
                call = [record if a == "r.json" else a for a in call]
                err = io.StringIO()
                with redirect_stderr(err), redirect_stdout(io.StringIO()):
                    self.assertEqual(lr.main(call), 0, "%s: %s" % (call, err.getvalue()))


class HostTests(unittest.TestCase):
    def test_both_apps_get_the_page_and_the_agent(self):
        self.assertNotIn("CLAUDE_PLUGIN_ROOT", REFERENCE)
        for host in ("claude-code", "antigravity"):
            plugins = _ROOT / "dist" / host / "plugins"
            self.assertEqual(_read(plugins / "development-lifecycle" / "reference" / "code-council.md"), REFERENCE)
            self.assertTrue((plugins / "development-lifecycle" / "scripts" / "council_review.py").is_file(), host)
            self.assertTrue((plugins / "code-review" / "agents" / "tech-lead.md").is_file(), host)


if __name__ == "__main__":
    unittest.main()
