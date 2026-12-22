"""Verify byte identity, Git collection, and evidence invalidation boundaries."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from tq.merkle import (assess_evidence, bind_evidence, compare, list_worktrees,
                       python_impact, snapshot_commit, snapshot_paths, snapshot_worktree)


class MerkleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="tq-merkle-tests-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def write(self, name, value):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value)

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, check=True).stdout

    def test_change_propagates_to_ancestors_and_leaves_siblings_identical(self):
        self.write("src/main.py", "a")
        self.write("docs/readme.txt", "b")
        paths = ["src/main.py", "docs/readme.txt"]
        before = snapshot_paths(self.root, paths)
        self.write("src/main.py", "c")
        after = snapshot_paths(self.root, list(reversed(paths)))
        self.assertNotEqual(before.root, after.root)
        self.assertNotEqual(before.directories["src"], after.directories["src"])
        self.assertEqual(before.directories["docs"], after.directories["docs"])
        self.assertEqual(compare(before, after)["modified"], ["src/main.py"])

    def test_content_is_portable_but_names_and_executable_modes_matter(self):
        self.write("one/run.py", "print('ok')\n")
        self.write("two/run.py", "print('ok')\n")
        one = snapshot_paths(self.root / "one", ["run.py"])
        two = snapshot_paths(self.root / "two", ["run.py"])
        self.assertEqual(one.root, two.root)
        (self.root / "two/run.py").chmod(0o755)
        self.assertNotEqual(one.root, snapshot_paths(self.root / "two", ["run.py"]).root)
        (self.root / "one/run.py").rename(self.root / "one/renamed.py")
        self.assertNotEqual(one.root, snapshot_paths(self.root / "one", ["renamed.py"]).root)

    def test_git_snapshot_includes_dirty_staged_untracked_but_not_ignored_files(self):
        self.git("init", "-q")
        self.write(".gitignore", "ignored.txt\n")
        self.write("app.py", "before")
        self.git("add", ".")
        self.git("-c", "user.name=TQ fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "-qm", "fixture")
        baseline = snapshot_commit(self.root, "HEAD")
        self.assertEqual(baseline.root, snapshot_worktree(self.root).root)
        self.write("app.py", "staged")
        self.git("add", "app.py")
        self.write("app.py", "unstaged")
        self.write("new file.py", "new")
        self.write("ignored.txt", "ignored")
        current = snapshot_worktree(self.root)
        self.assertEqual(compare(baseline, current),
                         {"added": ["new file.py"], "deleted": [], "modified": ["app.py"]})
        self.assertEqual(current.files["app.py"], snapshot_paths(self.root, ["app.py"]).files["app.py"])
        self.assertEqual(list_worktrees(self.root)[0]["worktree"], str(self.root))
        (self.root / "app.py").unlink()
        deleted = snapshot_worktree(self.root)
        self.assertEqual(compare(current, deleted)["deleted"], ["app.py"])
        self.assertIn("app.py", deleted.unknown)

    def test_changed_helper_suite_and_environment_invalidate_a_passing_result(self):
        self.write("app.py", "from helper import value\n")
        self.write("helper.py", "value = 1\n")
        paths = ["app.py", "helper.py"]
        inputs = snapshot_paths(self.root, paths)
        context = {"runtime": "pinned-runtime", "command": ["run", "approved-tests"]}
        bound = bind_evidence(inputs, "suite-one", context, "pass")
        self.assertEqual(assess_evidence(bound, inputs, "suite-one", context)["status"], "current")
        self.write("helper.py", "value = 2\n")
        result = assess_evidence(bound, snapshot_paths(self.root, paths), "suite-one", context)
        self.assertEqual(result["status"], "stale")
        self.assertEqual(result["input_changes"]["modified"], ["helper.py"])
        self.assertEqual(assess_evidence(bound, inputs, "suite-two", context)["status"], "stale")
        self.assertEqual(assess_evidence(bound, inputs, "suite-one", {"runtime": "other"})["status"], "stale")
        self.assertEqual(assess_evidence(bound, inputs, None, context)["status"], "unknown")

    def test_missing_and_symlinked_inputs_cannot_be_silently_certified(self):
        self.write("elsewhere/secret.txt", "not part of the declared scope")
        (self.root / "link").symlink_to(self.root / "elsewhere", target_is_directory=True)
        inputs = snapshot_paths(self.root, ["missing.py", "link/secret.txt", "link"])
        self.assertNotIn("link/secret.txt", inputs.files)
        self.assertEqual(set(inputs.unknown), {"missing.py", "link/secret.txt", "link"})
        with self.assertRaises(ValueError):
            bind_evidence(inputs, "suite", {"runtime": "x"}, "pass")
        with self.assertRaises(ValueError):
            snapshot_paths(self.root, ["../elsewhere"])
        with self.assertRaises(ValueError):
            bind_evidence(snapshot_paths(self.root, []), "suite", {"runtime": "x"}, "pass")

    def test_import_impact_follows_relative_dependencies_and_marks_dynamic_unknowns(self):
        self.write("pkg/__init__.py", "from .app import run\n")
        self.write("pkg/app.py", "from .helper import value\ndef run(): return value\n")
        self.write("pkg/helper.py", "value = 1\n")
        self.write("tests/test_app.py", "from pkg import run\n")
        self.write("plugin.py", "import importlib\nimportlib.import_module('runtime_plugin')\n")
        paths = [p.relative_to(self.root).as_posix() for p in self.root.rglob("*.py")]
        inputs = snapshot_paths(self.root, paths)
        impact = python_impact(self.root, inputs, ["pkg/helper.py"])
        self.assertIn("pkg/app.py", impact["possibly_affected_python_paths"])
        self.assertEqual(impact["possibly_affected_tests"], ["tests/test_app.py"])
        self.assertIn("plugin.py", impact["unknown"])
        (self.root / "pkg/helper.py").unlink()
        impact = python_impact(self.root, snapshot_paths(self.root, paths), ["pkg/helper.py"])
        self.assertEqual(impact["possibly_affected_tests"], ["tests/test_app.py"])

    def test_import_impact_counts_a_file_it_could_not_parse_as_possibly_affected(self):
        # It may import a changed file, so it and the files that import it stay in scope.
        self.write("pkg/helper.py", "value = 1\n")
        self.write("pkg/broken.py", "from .helper import value\ndef run(:\n")
        self.write("pkg/app.py", "from .broken import run\n")
        self.write("pkg/other.py", "from . import config\n")
        self.write("pkg/config.py", "debug = False\n")
        paths = [p.relative_to(self.root).as_posix() for p in self.root.rglob("*.py")]
        impact = python_impact(self.root, snapshot_paths(self.root, paths), ["pkg/config.py"])
        self.assertEqual(impact["unknown"], {"pkg/broken.py": "SyntaxError"})
        self.assertEqual(impact["possibly_affected_python_paths"],
                         ["pkg/app.py", "pkg/broken.py", "pkg/config.py", "pkg/other.py"])

    def test_import_impact_counts_a_file_the_snapshot_could_not_read_as_possibly_affected(self):
        # A path the snapshot lists as unknown (here a directory named like a module) was left out without a word.
        self.write("pkg/config.py", "debug = False\n")
        self.write("pkg/app.py", "from .views import show\n")
        (self.root / "pkg/views.py").mkdir()
        inputs = snapshot_paths(self.root, ["pkg/app.py", "pkg/config.py", "pkg/views.py"])
        self.assertEqual(sorted(inputs.unknown), ["pkg/views.py"])
        impact = python_impact(self.root, inputs, ["pkg/config.py"])
        self.assertEqual(impact["unknown"], {"pkg/views.py": "Source absent or incomplete"})
        self.assertEqual(impact["possibly_affected_python_paths"], ["pkg/app.py", "pkg/config.py", "pkg/views.py"])


if __name__ == "__main__":
    unittest.main()
