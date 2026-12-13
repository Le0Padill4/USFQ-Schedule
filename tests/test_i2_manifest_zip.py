import importlib.util
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'empaquetar_zip.py'
spec = importlib.util.spec_from_file_location('zip_manifest', SCRIPT)
packer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(packer)


class ManifestPackagingTests(unittest.TestCase):
    def test_only_explicit_files_are_archived(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, out = Path(tmp) / 'repo', Path(tmp) / 'out'
            for name in ('README.md', 'domain/engine.py', 'benchmarks/results/data.csv',
                         'PAA/private.txt', 'credentials.json', 'app'):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('synthetic')
            out.mkdir()
            target, count = packer.build_zip(root, out, 'proyecto',
                                             files=['README.md', 'domain/engine.py',
                                                    'benchmarks/results/data.csv'])
            with zipfile.ZipFile(target) as zf:
                self.assertEqual(sorted(zf.namelist()),
                                 ['proyecto/README.md', 'proyecto/benchmarks/results/data.csv',
                                  'proyecto/domain/engine.py'])
            self.assertEqual(count, 3)

    def test_rejects_unsafe_manifest_paths_and_binary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, out = Path(tmp) / 'repo', Path(tmp) / 'out'
            root.mkdir(); out.mkdir()
            (root / 'README.md').write_text('synthetic')
            (root / 'credentials.json').write_text('synthetic')
            (root / 'app').write_bytes(b'\x7fELFsynthetic')
            unsafe = ['../README.md', '/etc/passwd', 'credentials.json', 'app',
                      'missing.py', 'README.md/..', '.git/config', 'PAA/file.py']
            try:
                (root / 'link').symlink_to(root / 'README.md')
            except OSError:
                pass  # Windows may not grant symlink creation to the runner.
            else:
                unsafe.append('link')
            for name in unsafe:
                with self.subTest(name=name), self.assertRaises(ValueError):
                    packer.build_zip(root, out, 'proyecto', files=[name])
                self.assertFalse((out / 'proyecto.zip').exists())
            with self.assertRaises(ValueError):
                packer.build_zip(root, out, 'proyecto', files=['README.md', 'README.md'])
            with self.assertRaises(ValueError):
                packer.build_zip(root, out, 'proyecto', files=[])

    def test_cli_reads_explicit_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            manifest = out / 'manifest.txt'
            manifest.write_text('# synthetic selection\ndomain/scheduling/README.md\n')
            result = subprocess.run(
                [sys.executable, str(SCRIPT), 'proyecto', '--manifest', str(manifest),
                 '--salida', str(out)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            with zipfile.ZipFile(out / 'proyecto.zip') as zf:
                self.assertEqual(zf.namelist(), ['proyecto/domain/scheduling/README.md'])


if __name__ == '__main__':
    unittest.main()
