"""El empaquetado excluye historial, caches y ejecutables, e incluye resultados de benchmarks."""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "empaquetar_zip.py"


@unittest.skipUnless(SCRIPT.exists(), "scripts/empaquetar_zip.py no existe en esta rama")
class PackagingTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location("empaquetar_zip", SCRIPT)
        self.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.mod)

    def test_excludes_and_includes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, out = Path(tmp) / "repo", Path(tmp) / "out"
            for rel in ("README.md", "domain/a.py", "benchmarks/results/topk_raw.csv",
                        ".git/config", "domain/__pycache__/a.pyc", "tool.exe", ".env",
                        "old.zip", ".venv/lib/x.py"):
                f = root / rel
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text("x")
            out.mkdir()
            target, count = self.mod.build_zip(root, out, "proyecto-a-b", files=[
                "README.md", "domain/a.py", "benchmarks/results/topk_raw.csv"])
            with zipfile.ZipFile(target) as zf:
                names = sorted(zf.namelist())
            self.assertEqual(names, ["proyecto-a-b/README.md", "proyecto-a-b/benchmarks/results/topk_raw.csv",
                                     "proyecto-a-b/domain/a.py"])
            self.assertEqual(count, 3)

    def test_rejects_bad_name(self):
        for bad in ("", "a/b", "x.zip", ".", ".."):
            with self.assertRaises(ValueError):
                self.mod.build_zip(Path("."), Path("."), bad, files=["README.md"])

    def test_existing_archive_is_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, out = Path(tmp) / "repo", Path(tmp) / "out"
            root.mkdir()
            out.mkdir()
            (root / "README.md").write_text("synthetic source")
            target = out / "proyecto-revision.zip"
            original = b"previous delivery: preserve exactly"
            target.write_bytes(original)
            with self.assertRaises(FileExistsError):
                self.mod.build_zip(root, out, "proyecto-revision", files=["README.md"])
            self.assertEqual(target.read_bytes(), original)

    def test_direct_api_rejects_destination_inside_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            out = root / "subfolder"
            out.mkdir(parents=True)
            (root / "README.md").write_text("synthetic source")
            for destination in (root, out, out / ".."):
                with self.subTest(destination=destination), self.assertRaises(ValueError):
                    self.mod.build_zip(root, destination, "proyecto-revision", files=["README.md"])
            self.assertFalse(list(root.rglob("*.zip")))

    def test_worktree_pointer_and_web_caches_are_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, out = Path(tmp) / "repo", Path(tmp) / "out"
            for rel in ("README.md", ".git", "web/.next/server/app.js",
                        "web/coverage/report.html", "web/.test-build/tests/a.js",
                        "web/test-results/result.txt", "web/playwright-report/index.html",
                        "benchmarks/results/result.csv"):
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("synthetic")
            out.mkdir()
            target, count = self.mod.build_zip(root, out, "proyecto-revision", files=[
                "README.md", "benchmarks/results/result.csv"])
            with zipfile.ZipFile(target) as archive:
                self.assertEqual(sorted(archive.namelist()), [
                    "proyecto-revision/README.md", "proyecto-revision/benchmarks/results/result.csv"])
            self.assertEqual(count, 2)


if __name__ == "__main__":
    unittest.main()
