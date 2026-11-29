"""Checks the experimental workload can detect a stale dependency cache."""
import unittest

from experimentos.i1_dependencias.benchmark import run_candidate, trace_for


class DependencyExperimentTests(unittest.TestCase):
    def test_mutations_change_observable_dependencies(self):
        trace = [("query", "SYN-0003", None), ("toggle", "SYN-0001", "SYN-0002"),
                 ("query", "SYN-0003", None), ("toggle", "SYN-0001", "SYN-0002"),
                 ("query", "SYN-0003", None)]
        full = ("SYN-0000", "SYN-0001", "SYN-0002")
        for cached in (False, True):
            output, _ = run_candidate(4, trace, cached)
            self.assertEqual([full, ("SYN-0002",), full], output)

    def test_workload_is_reproducible(self):
        self.assertEqual(trace_for(32, "consultas_repetidas"), trace_for(32, "consultas_repetidas"))


if __name__ == "__main__":
    unittest.main()
