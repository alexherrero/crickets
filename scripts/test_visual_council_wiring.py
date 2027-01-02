#!/usr/bin/env python3
"""Wiring tests for `--council` on `/creative-workflow`: what the command, the art-director
agent and the reference page promise about the visual council.

Most of it is prose an agent follows, so each test pins the line that makes one promise.
test_loop_record.py covers the record, test_code_council_wiring.py the code council.

stdlib only.
"""
from __future__ import annotations

import base64
import importlib.util
import io
import re
import shlex
import shutil
import struct
import sys
import tempfile
import unittest
import zlib
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_DL = _ROOT / "src" / "development-lifecycle"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


lr = _load("loop_record", _DL / "scripts" / "loop_record.py")
rm = _load("review_material_for_visual", _ROOT / "src" / "code-review" / "scripts" / "review_material.py")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


CREATIVE = _read(_DL / "commands" / "creative-workflow.md")
PLAN = _read(_DL / "commands" / "plan.md")
REFERENCE = _read(_DL / "reference" / "visual-council.md")
ART_DIRECTOR = _read(_DL / "agents" / "art-director.md")
ASKED = next(line for line in CREATIVE.splitlines() if line.startswith("**The council.**"))


def part(head: str) -> str:
    return REFERENCE.split("\n" + head + "\n", 1)[1].split("\n## ", 1)[0]


def blocks(text: str):
    return re.findall(r"```\n(.+?)\n```", text, re.S)


def png() -> bytes:
    """A real 2x2 PNG."""
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    rows = b"".join(b"\0" + b"\xff\x00\x00" * 2 for _ in range(2))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


class CommandTests(unittest.TestCase):
    def test_the_command_takes_the_flag(self):
        head = CREATIVE.split("---", 2)[1]
        self.assertIn("|  --council", head)
        self.assertIn("`--council` gives the first likeness review of visual work to three reviewers", head)
        self.assertRegex(CREATIVE, r"loop_record\.py init --record <record>[^`]*\[--council\] \[--sound\] \[--pictures\]")

    def test_the_page_is_read_at_step_0_before_any_reviewer(self):
        self.assertIn("read `${CLAUDE_PLUGIN_ROOT}/reference/visual-council.md` at step 0, before any reviewer is "
                      "called", ASKED)
        self.assertLess(CREATIVE.index(ASKED), CREATIVE.index("### 1. Anchor"))

    def test_the_paragraph_says_what_changes_and_that_without_it_nothing_does(self):
        for words in ("take round one of the likeness pass in place of step 6's two readers",
                      "each later round has one",
                      'the direction check included, goes through `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/council_review.py"`',
                      "Without the flag, nothing changes"):
            self.assertIn(words, ASKED)

    def test_the_ordinary_steps_say_nothing_about_it(self):
        for start, end in (("### 3.", "### 4."), ("### 6.", "### 7."), ("### 7.", "\0")):
            self.assertNotIn("council", CREATIVE.split(start, 1)[1].split(end, 1)[0].lower(), start)

    def test_a_plan_step_can_ask_for_visual_work(self):
        flags = next(x for x in PLAN.splitlines() if x.startswith("**Flags**"))
        self.assertIn("It reviews code and visual work, so it isn't for writing or sound", flags)


class PageTests(unittest.TestCase):
    def test_when_there_is_a_round_and_when_not(self):
        when = part("## When it applies")
        for words in ("Round one of the likeness pass", "at medium and large, in `per-step` review",
                      "`--council` is for visual work", "`--prose` or `--sound` to `init` with `--council`",
                      "review as without the flag", "counts as visual", "add `--pictures` to `--prose` or `--sound`",
                      "`--prose` still gives the writing its voice pass", "Not a small task or `per-plan` review",
                      "Say it in one line"):
            self.assertIn(words, when)

    def test_who_takes_each_seat_on_each_host(self):
        rows = {r.split("|")[1].strip(" `"): r.split("|")[2:4] for r in part("## The seats").splitlines()
                if r.startswith("| `")}
        self.assertEqual(tuple(rows), lr.SEATS["likeness"])
        self.assertIn("`development-lifecycle:art-director` agent. Name no model", rows["art-director"][0])
        self.assertIn("`development-lifecycle:evaluator` agent, model sonnet", rows["reference-checker"][0])
        self.assertIn("Gemini", rows["craft"][0])
        self.assertIn("Claude", rows["craft"][1], "the models swap in Antigravity")
        for seat in ("art-director", "reference-checker"):
            self.assertIn("doesn't run", rows[seat][1])
        seats = part("## The seats")
        for words in ("no picture is sent to Gemini", "Record both seats as not run, with that reason",
                      "not-checked", "on the playtest list", "the full council needs Claude Code"):
            self.assertIn(words, seats)

    def test_every_cross_model_call_goes_through_the_ownership_check(self):
        calls = part("## Cross-model calls")
        for words in ("the direction check first, the later craft pass too", "**Exit 4**",
                      "stop the whole loop", "This holds for writing and sound too",
                      "run `python3 -I <this plugin's scripts folder>/whose_code.py`",
                      "**On a non-zero exit** Gemini may not see it: do the voice pass yourself",
                      "In Antigravity, run `council_review.py < /dev/null` instead: **Exit 4** stops the whole loop"):
            self.assertIn(words, calls)

    def test_without_the_code_review_plugin(self):
        without = part("## Without the code-review plugin")
        for words in ("**Exit 4** is Antigravity's, and still stops", "**Exit 2** means the plugin isn't there",
                      "In Claude Code nothing then checks who owns the repository", "direction check is then yours",
                      "a stand-in takes the `craft` seat", "`whose_code.py` check above", "you still run it",
                      "=== ARTIFACT ===", "=== CONTRACT ===", "=== RULES ==="):
            self.assertIn(words, without)
        self.assertNotIn("voice", without)  # said once, under Cross-model calls

    def test_the_reference_checker_gets_every_picture_and_likeness_line(self):
        self.assertIn("one `- <picture>` line for each picture and one item for each likeness line",
                      part("## What each seat is told"))

    def test_one_material_file_for_all_three_and_what_is_in_it(self):
        material = part("## The material")
        for words in ("All three seats get one file", "`<scratch>/council.txt`", "the whole spec", "## Pictures",
                      "## Measurements", "Leave out of `--files` any `.svg`", "`data:image`",
                      "its own `asset_checks.py --out-dir`",
                      "makes no side-by-side, because it doesn't read the picture or lists it under `skipped`, make one"):
            self.assertIn(words, material)
        told = part("## What each seat is told")
        art, checker = blocks(told)
        self.assertEqual(re.findall(r"<[^>]+>", art), ["<path>"])
        self.assertIn("- <path>\n", checker)
        self.assertIn("< <scratch>/council.txt", told)

    def test_no_seat_is_told_what_another_found(self):
        told = part("## What each seat is told")
        self.assertIn("with only the paths and likeness lines filled in. Add nothing: not what you think, and never "
                      "what another reviewer found", told)
        art, checker = blocks(told)
        self.assertEqual(set(re.findall(r"<[^>]+>", checker)), {"<path>", "<picture>", "<likeness line>"})
        for words in ("Each reference the spec names is listed with a side-by-side", "matches the reference on:"):
            self.assertIn(words, checker)
        self.assertIn("Your findings must be your own", art)

    def test_the_round(self):
        round_one = part("## The round")
        for words in ("open-round --record <record> --pass likeness", "Start all three together and wait for all three",
                      "With no made picture, the art director doesn't run: record it with that reason",
                      "**1 or 2:** a fresh read-only reviewer on model sonnet takes the seat as a `stand-in`",
                      "started once more. If it fails again, its seat didn't run"):
            self.assertIn(words, round_one)
        self.assertLess(round_one.index("open-round"), round_one.index("loop_record.py references"))
        sign_in = next(x for x in round_one.splitlines() if x.startswith("- **3:**"))
        for words in ("Stop, ask the operator", "Nothing takes the seat", "run that seat again on the same file"):
            self.assertIn(words, sign_in)

    def test_later_rounds_have_one_reviewer(self):
        later = part("## Round two on")
        for words in ("One reviewer", "when the last round had a real finding of its own",
                      "a fresh one with the same text and fresh material. Tell it nothing about the earlier round",
                      "Record its answer with `look`", "Otherwise the reference checker", "In Antigravity**, the craft call",
                      "Run the free checks and `references` again each round", "record `look --answer no` with why",
                      "goes to the operator, also in a coordinated run",
                      "Outside Antigravity, the done-check also gets the pictures", "as `RUBRIC:`"):
            self.assertIn(words, later)

    def test_a_yes_doesnt_replace_the_operators_look(self):
        look = part("## The operator's look")
        self.assertIn("A yes never replaces it", look)
        self.assertIn("the playtest list is never empty", look)


class GeminiSeesNoPictureTests(unittest.TestCase):
    def test_the_material_holds_none_of_a_pictures_bytes(self):
        data = png()
        with tempfile.TemporaryDirectory() as d:
            made = Path(d) / "made.png"
            made.write_bytes(data)
            contract = "# Spec\n\n## Pictures\n%s\n\n## Measurements\n2x2" % made
            artifact, paths = rm.artifact_from_files([str(made)], Path(d))
            text, _ = rm.build(artifact=artifact, paths=paths, contract=contract, repo_root=Path(d))
        self.assertIn(str(made), text)
        self.assertIn("binary asset, %d bytes; not shown" % len(data), text)
        self.assertNotIn(base64.b64encode(data).decode(), text)
        self.assertNotIn("data:image", text)
        for piece in (data[:8], data[12:16], data[-12:]):
            self.assertNotIn(piece.decode("latin-1"), text)
            self.assertNotIn(piece.decode("utf-8", errors="replace"), text)


class AgentTests(unittest.TestCase):
    def test_it_reads_files_only_and_names_no_model(self):
        head = ART_DIRECTOR.split("---", 2)[1]
        self.assertIn("\ntools: Read, Glob, Grep\n", head)
        self.assertIn("supported_hosts: [claude-code, antigravity]", head)
        self.assertNotRegex(head, r"(?m)^model:")

    def test_what_it_looks_at_and_what_it_answers(self):
        for words in ("Open every picture you are given", "what was made, the references and the side-by-sides",
                      "strong professional work of the same kind", "Would a professional be impressed?",
                      "Is it good enough to ship?", "three biggest things holding it back",
                      "The first line is `YES` or `NO`", "and nothing else", "at most 3 numbered", "biggest first",
                      "starts with the path of the picture", "A `NO` names at least one",
                      "can't point at in a picture is not a finding", "If you couldn't open a picture, say which one",
                      "give no `YES` or `NO`"):
            self.assertIn(words, ART_DIRECTOR.split("---", 2)[2])  # the description has some of them too


class RecordCallTests(unittest.TestCase):
    def test_each_record_call_on_the_page_is_accepted_as_written(self):
        calls = [shlex.split(span) for span in re.findall(r"`loop_record\.py ([^`]+)`", REFERENCE)
                 if not span.startswith("init ")]
        self.assertEqual(sorted({c[0] for c in calls}),
                         ["add", "cross-review", "look", "not-checked", "open-round", "pair", "playtest",
                          "references", "seat"])
        with tempfile.TemporaryDirectory() as d:
            sbs = Path(d) / "sbs.png"
            sbs.write_bytes(png())
            record = str(Path(d) / "loop.json")
            lr.save(record, lr.new_record("create", "large", council=True))
            fill = {"<record>": record, "<model>": "sonnet", "<why>": "why", "<finding>": "a fault",
                    "<reference>": "ref.png", "<made>": "made.png", "<side-by-side>": str(sbs),
                    "<spec:LINE>": "spec.md:4", "<picture>:1": "made.png:1", "<what and why>": "why",
                    "<what to try>": "look at it"}
            # `pair` is on the page before the round opens, so the calls run as written, in order.
            for call in calls:
                argv = [fill.get(a, a) for a in call] + ([] if "--record" in call else ["--record", record])
                target = record
                if call[0] == "look":
                    # Its two forms are alternatives: a round has one answer.
                    target = str(Path(d) / "one-answer.json")
                    shutil.copyfile(record, target)
                    argv = [target if a == record else a for a in argv]
                err = io.StringIO()
                with redirect_stderr(err), redirect_stdout(io.StringIO()):
                    self.assertEqual(lr.main(argv), 0, "%s: %s" % (argv, err.getvalue()))


class HostTests(unittest.TestCase):
    def test_both_apps_get_the_page_and_the_agent(self):
        self.assertNotIn("CLAUDE_PLUGIN_ROOT", REFERENCE)
        for host in ("claude-code", "antigravity"):
            plugin = _ROOT / "dist" / host / "plugins" / "development-lifecycle"
            self.assertEqual(_read(plugin / "reference" / "visual-council.md"), REFERENCE)
            self.assertTrue((plugin / "agents" / "art-director.md").is_file(), host)


if __name__ == "__main__":
    unittest.main()
