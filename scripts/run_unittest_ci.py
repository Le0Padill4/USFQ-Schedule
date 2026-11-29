"""Run all unittest suites; missing or skipped coverage must fail CI."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main() -> int:
    directory = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "tests"
    if not directory.is_dir():
        print(f"Test directory does not exist: {directory}", file=sys.stderr)
        return 1
    suite = unittest.defaultTestLoader.discover(str(directory), pattern="test*.py")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if result.testsRun == 0:
        print("No tests were discovered; failing CI.", file=sys.stderr)
        return 1
    if result.skipped:
        print(f"{len(result.skipped)} test(s) skipped; failing CI so missing coverage is visible.", file=sys.stderr)
        return 1
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
