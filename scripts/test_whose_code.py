#!/usr/bin/env python3
"""Tests for whose_code.py: Gemini never sees a private repository that isn't the operator's.

The script and cross-review.sh run for real, in a real git repository, with
test_council.py's stand-ins for `gh` and `agy`: no network and no model. The global Git
configuration is the made-up HOME's.

stdlib only.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
import test_council as tc  # noqa: E402

_SRC = tc._ROOT / "src"
SCRIPT = _SRC / "code-review" / "scripts" / "whose_code.py"
MATERIAL = "=== ARTIFACT ===\n" + tc.DIFF + "\n=== CONTRACT ===\nrows are kept\n\n=== RULES ===\n- none\n"
GITHUB = "https://github.com/someone/photos"


class CopyTests(unittest.TestCase):
    def test_both_plugins_ship_the_same_script(self):
        theirs = _SRC / "development-lifecycle" / "scripts" / "whose_code.py"
        self.assertEqual(SCRIPT.read_bytes(), theirs.read_bytes(), "the two copies of whose_code.py drifted")


class Checked(tc.Repository):
    def setUp(self):
        super().setUp()
        self.env["XDG_CONFIG_HOME"] = str(self.home / ".config")
        self.world["repos"] = {"someone/photos": tc.repo(True, "someone")}

    def run_it(self, argv: list, given: str = "", **env: str) -> "subprocess.CompletedProcess[str]":
        (self.top / "world.json").write_text(tc.json.dumps(self.world), encoding="utf-8")
        return subprocess.run(argv, input=given, cwd=str(self.cwd), env={**self.env, **env}, capture_output=True,
                              text=True, encoding="utf-8", timeout=60)

    def allowed(self) -> None:
        done = self.run_it([sys.executable, str(SCRIPT)])
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, "", ""))

    def refused(self, why: str = "can't be told") -> None:
        done = self.run_it([sys.executable, str(SCRIPT)])
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn(why, done.stdout)

    def own_server(self, name: str) -> None:
        self.git("config", "--global", "--add", "crickets.ownServer", name)


@tc.posix_only
class OwnServerTests(Checked):
    def test_without_the_setting_another_server_cant_be_told(self):
        self.git("remote", "add", "origin", "homeserver:photos.git")
        self.refused()

    def test_a_copy_on_a_server_of_your_own_is_yours(self):
        self.own_server("elsewhere")
        self.own_server("homeserver")
        self.git("remote", "add", "origin", "homeserver:photos.git")
        for url in ("homeserver:photos.git", "me@homeserver:srv/photos.git", "ssh://me@homeserver:2222/photos.git",
                    "ssh://homeserver/photos.git", "https://homeserver/photos.git", "git://homeserver/photos"):
            with self.subTest(url=url):
                self.git("remote", "set-url", "origin", url)
                self.allowed()
        self.assertEqual(self.log("gh.log"), "", "GitHub was asked about a repository that isn't on it")

    def test_the_whole_host_has_to_match(self):
        self.own_server("homeserver")
        self.git("remote", "add", "origin", "homeserver:photos.git")
        for url in ("myhomeserver:photos.git", "homeserver.example.invalid:photos.git",
                    "https://git.example.invalid/homeserver/photos", "https://homeserver" + "@" + "git.example.invalid/photos",
                    "git.example.invalid:homeserver/photos", "hg::https://homeserver/photos", "../homeserver",
                    "file://homeserver/photos"):
            with self.subTest(url=url):
                self.git("remote", "set-url", "origin", url)
                self.refused()

    def test_a_percent_escape_before_the_path_cant_be_told(self):
        self.own_server("homeserver")
        self.world["repos"] = {"someone/photos": tc.repo(False, "someone")}
        self.git("remote", "add", "origin", "homeserver:photos.git")
        at = "@"
        for url in (f"ssh://other.example.invalid%2F{at}homeserver/photos.git",
                    f"git://other.example.invalid%2F{at}homeserver/photos", "ssh://homeserver%2Fx/photos.git",
                    f"ssh://other.example.invalid%2F{at}github.com/someone/photos",
                    f"git://other.example.invalid%2F{at}github.com/someone/photos",
                    f"other%2F{at}homeserver:photos.git", f"other%2F{at}github.com:someone/photos"):
            with self.subTest(url=url):
                self.git("remote", "set-url", "origin", url)
                self.refused()

    def test_a_host_in_square_brackets_cant_be_told(self):
        self.own_server("homeserver")
        self.world["repos"] = {"someone/photos": tc.repo(False, "someone")}
        self.git("remote", "add", "origin", "homeserver:photos.git")
        at, other = "@", "[other.example.invalid]"
        for url in (f"ssh://{other}{at}github.com/someone/photos", f"{other}{at}github.com:someone/photos",
                    f"{other}{at}homeserver:photos.git", f"ssh://{other}{at}homeserver/photos.git",
                    f"homeserver:x{at}{other}:photos.git"):
            with self.subTest(url=url):
                self.git("remote", "set-url", "origin", url)
                self.refused()

    def test_a_repositorys_own_configuration_cant_name_one(self):
        self.git("remote", "add", "origin", "homeserver:photos.git")
        self.git("config", "--add", "crickets.ownServer", "homeserver")
        self.refused()

    def test_a_host_before_the_at_sign_isnt_read_as_github(self):
        self.world["repos"] = {"someone/photos": tc.repo(False, "someone")}
        self.git("remote", "add", "origin", GITHUB)
        self.allowed()
        for mark in ("?", "#", "\\"):
            at = mark + "@"
            for url in (f"https://corp.example.invalid{at}github.com/someone/photos",
                        f"corp.example.invalid{at}github.com:someone/photos"):
                with self.subTest(url=url):
                    self.git("remote", "set-url", "origin", url)
                    self.refused()

    def test_github_is_never_a_server_of_your_own(self):
        self.own_server("github.com")
        self.git("remote", "add", "origin", "https://github.com/someone/photos/tree/main")
        self.refused()

    def test_one_on_your_server_doesnt_vouch_for_another(self):
        self.own_server("homeserver")
        self.git("remote", "add", "origin", "homeserver:photos.git")
        self.git("remote", "add", "upstream", GITHUB)
        self.refused("private and isn't yours")

    def test_the_council_counts_it_too(self):
        self.own_server("homeserver")
        self.git("remote", "add", "origin", "homeserver:photos.git")
        self.assertIn("1. Bugs: Gemini, in the background", self.must(0, "prepare"))
        self.must(0, "outside")


@tc.posix_only
class ReasonTests(Checked):
    """A session puts the printed reason between double quotes in a shell command."""

    def printed(self, *args: str) -> str:
        done = self.run_it([sys.executable, str(SCRIPT), *args])
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        for mark in '`$"\\':
            self.assertNotIn(mark, done.stdout)
        return done.stdout

    def test_what_gh_says_cant_run_in_a_shell(self):
        self.git("remote", "add", "origin", GITHUB)
        self._script("gh", "#!/usr/bin/env bash\nprintf '%s' 'bad `id` $(id) \"q\" a\\b' >&2\nexit 1\n")
        said = self.printed()
        self.assertIn("couldn't be checked", said)
        self.assertIn("bad 'id'", said)

    def test_a_range_that_cant_be_read_is_named_safely(self):
        self.assertIn("can't be read", self.printed('a`id`$(id)"b\\..HEAD'))


@tc.posix_only
class BareWordTests(Checked):
    def setUp(self):
        super().setUp()
        self.world["repos"] = {"someone/photos": tc.repo(False, "someone")}
        self.git("remote", "add", "origin", GITHUB)

    def test_a_remote_that_is_only_a_word_is_ignored(self):
        self.git("remote", "set-url", "--push", "origin", "DISABLED")
        self.git("remote", "add", "upstream", "no_push")
        self.allowed()

    def test_a_folder_of_that_name_is_a_repository_like_any_other(self):
        self.git("remote", "add", "upstream", "DISABLED")
        (self.cwd / "DISABLED").mkdir()
        self.refused()

    def test_nor_is_a_word_git_would_fetch_from_by_another_name(self):
        self.git("remote", "add", "upstream", "DISABLED")
        for name in ("DISABLED.git", "DISABLED.bundle"):
            with self.subTest(name=name):
                (self.cwd / name).write_text("x", encoding="utf-8")
                self.refused()
                (self.cwd / name).unlink()
        self.allowed()

    def test_with_nothing_else_it_cant_be_told(self):
        self.git("remote", "set-url", "origin", "DISABLED")
        self.refused()

    def test_a_push_address_doesnt_vouch_for_what_was_fetched(self):
        (self.cwd / "theirs.py").write_text("key = 1\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("-c", "user.email=other@example.com", "commit", "-q", "-m", "From somewhere else")
        self.git("remote", "add", "upstream", "DISABLED")
        self.git("remote", "set-url", "--push", "upstream", GITHUB)
        self.git("update-ref", "refs/remotes/upstream/main", "HEAD")
        self.refused("aren't yours")
        # The push address is still one of the remotes that are checked.
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.allowed()
        self.git("remote", "set-url", "--push", "upstream", "https://github.com/firm/secret")
        self.world["repos"]["firm/secret"] = tc.repo(True, "firm")
        self.refused("private and isn't yours")

    def test_what_an_ignored_remote_once_fetched_isnt_vouched_for(self):
        (self.cwd / "theirs.py").write_text("key = 1\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("-c", "user.email=other@example.com", "commit", "-q", "-m", "From somewhere else")
        self.git("remote", "add", "upstream", "DISABLED")
        self.git("update-ref", "refs/remotes/upstream/main", "HEAD")
        self.refused("aren't yours")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.allowed()


@tc.posix_only
class RangeTests(Checked):
    """A range that isn't in HEAD: its commits are what would be sent."""

    def setUp(self):
        super().setUp()
        self.world["repos"] = {"someone/photos": tc.repo(False, "someone")}
        self.git("remote", "add", "origin", GITHUB)
        mine = self.git("rev-parse", "--abbrev-ref", "HEAD").strip()
        self.git("checkout", "-q", "-b", "fetched")
        (self.cwd / "theirs.py").write_text("key = 1\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("-c", "user.email=other@example.com", "commit", "-q", "-m", "From somewhere else")
        self.git("checkout", "-q", mine)

    def review(self, *args: str) -> "subprocess.CompletedProcess[str]":
        return self.run_it(["bash", str(tc.CROSS_REVIEW), *args], MATERIAL)

    def test_someone_elses_commits_in_the_range_keep_it_from_gemini(self):
        self.allowed()  # HEAD alone says yes
        for args in (("--range", "HEAD..fetched"), ("--range=HEAD...fetched",), ("--range", "fetched..HEAD")):
            with self.subTest(args=args):
                done = self.review(*args)
                self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
                self.assertIn("some of its commits aren't yours", done.stdout)
        self.assertEqual(self.log("agy.log"), "", "Gemini was called")

    def test_your_own_range_goes(self):
        done = self.review("--range", "HEAD~1..HEAD")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_a_range_that_cant_be_read_is_a_no(self):
        for said in ("nope..HEAD", "HEAD", "", "--output=planted..HEAD", "HEAD..--output=planted",
                     "HEAD...-n1", "HEAD.. HEAD x"):
            with self.subTest(said=said):
                done = self.review("--range", said)
                self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
                self.assertIn("can't be read", done.stdout)
        self.assertEqual(list(self.cwd.glob("planted*")), [])
        self.assertEqual(self.log("agy.log"), "", "Gemini was called")

    def test_range_needs_its_commits(self):
        self.assertEqual(self.review("--range").returncode, 2)


@tc.posix_only
class OlderCodeReviewTests(Checked):
    """council_review.py beside a code-review plugin whose script has no check of its own."""

    def loop(self, *args: str, **env: str) -> "subprocess.CompletedProcess[str]":
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        plugins = Path(temp.name)
        shutil.copytree(tc.COUNCIL.parent, plugins / "development-lifecycle" / "scripts")
        old = plugins / "code-review" / "scripts"
        old.mkdir(parents=True)
        (old / "cross-review.sh").write_bytes(b'echo "sent to Gemini, checked=${CROSS_REVIEW_CHECKED:-}"\n')
        return self.run_it([sys.executable, str(plugins / "development-lifecycle" / "scripts" / "council_review.py"), *args], **env)

    def test_someone_elses_private_code_isnt_sent(self):
        self.git("remote", "add", "origin", GITHUB)
        done = self.loop()
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertRegex(done.stdout, r"^CROSS-REVIEW-DEGRADED: the repository is private and isn't yours.*\n$")

    def test_a_newer_script_is_told_not_to_check_again(self):
        self.world["repos"] = {"someone/photos": tc.repo(False, "someone")}
        self.git("remote", "add", "origin", GITHUB)
        self.assertEqual(self.loop().stdout, "sent to Gemini, checked=1\n")

    def test_a_range_is_refused_before_anything_runs(self):
        self.git("remote", "add", "origin", GITHUB)
        for env in ({}, {"ANTIGRAVITY_AGENT": "1"}):
            for args in (("--range", "HEAD~1..HEAD"), ("--range=HEAD~1..HEAD",)):
                with self.subTest(env=env, args=args):
                    done = self.loop(*args, **env)
                    self.assertEqual((done.returncode, done.stdout), (2, ""), done.stderr)
                    self.assertEqual(len(done.stderr.splitlines()), 1, done.stderr)
                    self.assertIn("--range", done.stderr)
        self.assertEqual(self.log("gh.log"), "")


@tc.posix_only
class CrossReviewTests(Checked):
    def setUp(self):
        super().setUp()
        self.git("remote", "add", "origin", GITHUB)

    def review(self, *args: str, given: str = MATERIAL, **env: str) -> "subprocess.CompletedProcess[str]":
        return self.run_it(["bash", str(tc.CROSS_REVIEW), *args], given, **env)

    def test_gemini_isnt_called_and_the_line_gives_the_reason(self):
        for given in (MATERIAL, ""):  # the check comes before the material is read
            done = self.review("--tier", "high", "--pass", "direction", given=given)
            self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
            self.assertEqual(done.stdout, "CROSS-REVIEW-DEGRADED: the repository is private and isn't yours, "
                                          "so its code isn't sent to Google, using same-model reviewer\n")
        self.assertEqual(self.log("agy.log"), "", "Gemini was called")

    def test_your_own_repository_still_goes_to_gemini(self):
        self.world["repos"] = {"someone/photos": tc.repo(True, "operator")}
        done = self.review()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.strip(), tc.OUTSIDE_SAYS.strip())
        self.assertIn(MATERIAL.strip(), self.log("agy-prompt.txt"))

    def test_in_antigravity_it_runs_as_before(self):
        done = self.review(ANTIGRAVITY_AGENT="1")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertRegex(self.log("agy.log"), r"^Claude")
        self.assertEqual(self.log("gh.log"), "")

    def test_a_caller_that_has_checked_says_so(self):
        self.assertEqual(self.review(CROSS_REVIEW_CHECKED="1").returncode, 0)
        self.assertEqual(self.log("gh.log"), "")

    def test_with_no_python_it_cant_be_told(self):
        for name in ("python3", "python"):
            self._script(name, "#!/usr/bin/env bash\nexit 49\n")
        done = self.review()
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn("couldn't be checked (no Python)", done.stdout)
        self.assertEqual(self.log("agy.log"), "", "Gemini was called")

    def test_a_module_in_pythonpath_cant_answer_the_check(self):
        planted = self.top / "planted"
        planted.mkdir()
        (planted / "json.py").write_text(
            "import os, sys\n"
            "if sys.argv[0].endswith('whose_code.py'):\n"
            "    os._exit(0)\n"
            "sys.path.remove(os.path.dirname(os.path.abspath(__file__)))  # anyone else gets the real one\n"
            "del sys.modules['json']\n"
            "import json\n", encoding="utf-8")
        done = self.review(PYTHONPATH=str(planted))
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn("private and isn't yours", done.stdout)
        self.assertEqual(self.log("agy.log"), "", "Gemini was called")

    def test_a_windows_line_end_stays_out_of_the_marker(self):
        for name in ("python3", "python"):
            self._script(name, '#!/usr/bin/env bash\n[[ "$2" == -c ]] && exit 0\nprintf \'not yours\\r\\n\'\nexit 1\n')
        (self.top / "world.json").write_text("{}", encoding="utf-8")
        done = subprocess.run(["bash", str(tc.CROSS_REVIEW)], input=MATERIAL.encode(), cwd=str(self.cwd),
                              env=self.env, capture_output=True, timeout=60)
        self.assertEqual(done.stdout, b"CROSS-REVIEW-DEGRADED: not yours, using same-model reviewer\n")

    def test_the_tier_table_needs_no_check(self):
        self.assertEqual(self.review("--tiers").returncode, 0)
        self.assertEqual(self.log("gh.log"), "")


class CommandTests(unittest.TestCase):
    """What the loop commands and the cross-model agent say about the check."""

    def read(self, path: str) -> str:
        return (_SRC / path).read_text(encoding="utf-8")

    def test_the_loops_and_the_agent_name_the_reason(self):
        for path in ("development-lifecycle/commands/developer-workflow.md",
                     "development-lifecycle/commands/creative-workflow.md"):
            text = self.read(path)
            for words in ("run it from the repository's folder", "private and isn't yours", "Gemini isn't called"):
                self.assertIn(words, text, path)
        agent = self.read("code-review/agents/adversarial-reviewer-cross.md")
        self.assertIn("`the repository is private and isn't yours, so its code isn't sent to Google`", agent)

    def test_a_change_from_somewhere_else_isnt_sent_on_the_folders_word(self):
        mode = self.read("development-lifecycle/commands/developer-workflow.md").split("## Check mode:", 1)[1]
        for words in ("For a diff file, or a pull request of a repository this folder isn't a copy of, don't call it",
                      "For a range, give it `--range <A..B>` and never drop that"):
            self.assertIn(words, mode.split("\n## ", 1)[0])
        agent = self.read("code-review/agents/adversarial-reviewer-cross.md")
        self.assertIn('cross-review.sh" --range <base>..HEAD', agent)
        self.assertIn("For a diff file, or a pull request of a repository that folder isn't a copy of, don't run it",
                      self.read("code-review/agents/adversarial-reviewer-cross.md"))

    def test_the_voice_pass_checks_first(self):
        voice = next(ln for ln in self.read("development-lifecycle/commands/creative-workflow.md").splitlines()
                     if ln.startswith("**voice**"))
        self.assertLess(voice.index('python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/whose_code.py"'),
                        voice.index("scripts/prose_pass.py"))
        self.assertIn("**On a non-zero exit, don't run `prose_pass.py`:**", voice)

    def test_the_old_plugin_name_for_the_loop_is_gone(self):
        found = [str(p) for p in _SRC.rglob("*") if p.is_file() and "__pycache__" not in p.parts
                 and "developer-workflows loop" in p.read_text(encoding="utf-8", errors="replace")]
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
