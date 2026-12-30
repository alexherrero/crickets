#!/usr/bin/env python3
"""The plan parsers read a `## Steps` plan exactly as they read a `## Tasks`
one (PLAN-tracker-commands task 5).

/plan's template now writes `## Steps` where it wrote `## Tasks`. No production
parser keys on that heading: they read `### N.` headings and the
`- **Status:** [ ]` checkboxes. This test keeps it that way for the two that
read plan steps — task_isolation.parse_task_flags and orient_render's
checklist. Each gets the same plan under both headings and must give the same,
non-empty answer.
"""
from __future__ import annotations

import importlib.util
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
_SCRIPTS = _ROOT / "src" / "development-lifecycle" / "scripts"


def _load(name: str, path: Path):
    if path.parent == _SCRIPTS and str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))  # orient_render imports its siblings by name
    spec = importlib.util.spec_from_file_location(f"heading_parity_{name}", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


task_isolation = _load("task_isolation", _SCRIPTS / "task_isolation.py")
orient_render = _load("orient_render", _SCRIPTS / "orient_render.py")
plan_tracker = _load("plan_tracker", _SCRIPTS / "plan_tracker.py")

_PLAN = """---
parent_design_doc: wiki/designs/crickets-development-lifecycle.md
touches_architecture: true
---

# Plan: Parity probe

**Status:** in-progress

## Goal

The parsers read steps the way they read tasks.

{heading}

### 1. The bridge
- **What:** the verbs.
- **Isolated:** true
- **Verification:** `python3 -m unittest scripts/test_bridge.py`
- **Status:** [x]

### 2. The resolver
- **What:** the third field.
- **Verification:** `python3 -m unittest scripts/test_resolver.py`
- **Status:** [ ]

### 3. The helper
- **Verification:** `python3 -m unittest scripts/test_helper.py`
- **Status:** [ ]

## Risks / open questions

- None identified.
"""


class TestStepsHeadingParity(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="heading-parity-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.texts, self.paths = {}, {}
        for heading in ("## Tasks", "## Steps"):
            text = _PLAN.format(heading=heading)
            path = self.tmp / heading.strip("# ").lower() / "PLAN.md"
            path.parent.mkdir()
            path.write_text(text, encoding="utf-8")
            self.texts[heading], self.paths[heading] = text, path

    def same_under_both(self, read):
        under_tasks = read("## Tasks")
        self.assertTrue(under_tasks, "the parser found nothing, so parity would prove nothing")
        self.assertEqual(read("## Steps"), under_tasks)
        return under_tasks

    def test_task_isolation_flags(self):
        flags = self.same_under_both(lambda h: task_isolation.parse_task_flags(self.paths[h]))
        self.assertEqual([f["isolated"] for f in flags], [True, False, False])

    def test_orient_render_checklist(self):
        checklist = self.same_under_both(lambda h: orient_render._task_checklist(self.texts[h]))
        self.assertEqual(checklist, ["✅ The bridge", "⬜ The resolver", "⬜ The helper"])


# The same plan with the loop tags /plan now writes on every step (plan 103, step 11).
_TAGS = "- **Anchor:** spec.md\n- **Profile:** build\n- **Size:** medium\n"
_TAGGED_PLAN = (_PLAN.replace("- **What:** the verbs.\n", "- **What:** the verbs.\n" + _TAGS)
                .replace("- **What:** the third field.\n", "- **What:** the third field.\n" + _TAGS)
                .replace("### 3. The helper\n", "### 3. The helper\n" + _TAGS))


class TestLoopTagsDoNotChangeWhatTheParsersRead(unittest.TestCase):
    """The three tags are new lines inside a step. Every parser must read the tagged plan
    exactly as it reads the untagged one (a step body may differ; nothing it keys on may)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="loop-tags-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.texts, self.paths = {}, {}
        for label, template in (("plain", _PLAN), ("tagged", _TAGGED_PLAN)):
            text = template.format(heading="## Steps")
            path = self.tmp / label / "PLAN.md"
            path.parent.mkdir()
            path.write_text(text, encoding="utf-8")
            self.texts[label], self.paths[label] = text, path

    def test_the_tagged_plan_really_has_the_tags(self):
        self.assertEqual(self.texts["tagged"].count("**Anchor:**"), 3)
        self.assertEqual(self.texts["plain"].count("**Anchor:**"), 0)

    def test_task_isolation_flags(self):
        read = lambda k: task_isolation.parse_task_flags(self.paths[k])
        self.assertTrue(read("plain"))
        self.assertEqual(read("tagged"), read("plain"))

    def test_orient_render_checklist(self):
        read = lambda k: orient_render._task_checklist(self.texts[k])
        self.assertEqual(read("plain"), ["✅ The bridge", "⬜ The resolver", "⬜ The helper"])
        self.assertEqual(read("tagged"), read("plain"))


# The optional Flags line a step may carry (plan.md), on the same tagged plan.
_FLAGGED_PLAN = _TAGGED_PLAN.replace("- **Size:** medium\n", "- **Size:** medium\n- **Flags:** --clean-writer\n")


class TestAFlagsLineDoesNotChangeWhatTheParsersRead(unittest.TestCase):
    """Step status, isolation flags and the checklist read a flagged plan as one without."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="flags-line-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.texts, self.paths = {}, {}
        for label, template in (("plain", _TAGGED_PLAN), ("flagged", _FLAGGED_PLAN)):
            text = template.format(heading="## Steps")
            path = self.tmp / label / "PLAN.md"
            path.parent.mkdir()
            path.write_text(text, encoding="utf-8")
            self.texts[label], self.paths[label] = text, path

    def same(self, read):
        self.assertEqual(self.texts["flagged"].count("**Flags:**"), 3)
        self.assertTrue(read("plain"))
        self.assertEqual(read("flagged"), read("plain"))
        return read("plain")

    def test_step_status(self):
        first = self.same(lambda k: plan_tracker.first_open_step(self.texts[k]))
        self.assertEqual(first, ("2", "The resolver"))

    def test_task_isolation_flags(self):
        self.same(lambda k: task_isolation.parse_task_flags(self.paths[k]))

    def test_orient_render_checklist(self):
        self.same(lambda k: orient_render._task_checklist(self.texts[k]))


if __name__ == "__main__":
    unittest.main()
