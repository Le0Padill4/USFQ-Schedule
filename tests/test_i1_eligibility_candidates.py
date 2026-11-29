import random
import unittest

from domain.curriculum_graph import CourseGraph, GraphError
from experimentos.i1_habilitadas.candidates import (
    CurriculumSnapshot, ScanningEligibility, CounterEligibility,
)


class EligibilityCandidateTests(unittest.TestCase):
    def graph(self):
        graph = CourseGraph()
        for code in ("SYN-A", "SYN-B", "SYN-C", "SYN-D"):
            graph.add_course(code, prerequisites_known=code != "SYN-D")
        graph.add_prerequisite("SYN-A", "SYN-C")
        graph.add_prerequisite("SYN-B", "SYN-C")
        return graph

    def profiles(self, graph, passed=()):
        snapshot = CurriculumSnapshot.from_graph(graph)
        return [candidate(snapshot, passed) for candidate in (ScanningEligibility, CounterEligibility)]

    def test_and_unknown_duplicate_and_removal(self):
        for profile in self.profiles(self.graph()):
            self.assertEqual(("SYN-A", "SYN-B"), profile.eligible())
            self.assertTrue(profile.add_passed("SYN-A"))
            self.assertFalse(profile.add_passed("SYN-A"))
            self.assertEqual(("SYN-B",), profile.eligible())
            profile.add_passed("SYN-B")
            self.assertEqual(("SYN-C",), profile.eligible())
            profile.add_passed("SYN-C")
            self.assertEqual((), profile.eligible())
            profile.remove_passed("SYN-C")
            self.assertEqual(("SYN-C",), profile.eligible())
            profile.remove_passed("SYN-A")
            self.assertEqual(("SYN-A",), profile.eligible())
            self.assertFalse(profile.remove_passed("SYN-A"))
            profile.check_invariants()

    def test_empty_and_replace_with_generator(self):
        for profile in self.profiles(CourseGraph()):
            self.assertEqual((), profile.eligible())
            profile.check_invariants()
        for profile in self.profiles(self.graph()):
            profile.replace_passed(code for code in ("SYN-A", "SYN-A", "SYN-B"))
            self.assertEqual(("SYN-A", "SYN-B"), profile.passed)
            self.assertEqual(("SYN-C",), profile.eligible())
            profile.replace_passed([])
            self.assertEqual(("SYN-A", "SYN-B"), profile.eligible())
            profile.check_invariants()

    def test_invalid_operations_are_atomic(self):
        for profile in self.profiles(self.graph(), ["SYN-A"]):
            for operation in [lambda: profile.add_passed("MISSING"),
                              lambda: profile.remove_passed("MISSING"),
                              lambda: profile.replace_passed(["SYN-B", "MISSING"]),
                              lambda: profile.replace_passed(None),
                              lambda: profile.replace_passed("SYN-A"),
                              lambda: profile.replace_passed([["SYN-A"]])]:
                before = (profile.passed, profile.eligible())
                with self.assertRaises(GraphError):
                    operation()
                self.assertEqual(before, (profile.passed, profile.eligible()))
                profile.check_invariants()

    def test_snapshot_is_detached_and_immutable(self):
        graph = self.graph()
        snapshot = CurriculumSnapshot.from_graph(graph)
        first = CounterEligibility(snapshot)
        graph.add_course("SYN-NEW", prerequisites_known=True)
        graph.remove_prerequisite("SYN-A", "SYN-C")
        second = CounterEligibility(CurriculumSnapshot.from_graph(graph))
        self.assertNotIn("SYN-NEW", first.eligible())
        self.assertIn("SYN-NEW", second.eligible())
        with self.assertRaises(TypeError):
            snapshot.prerequisites["SYN-C"] = frozenset()
        with self.assertRaises(AttributeError):
            snapshot.prerequisites["SYN-C"].add("SYN-NEW")
        first.check_invariants()
        second.check_invariants()

    def test_10000_profile_operations_match_canonical_graph(self):
        rng = random.Random(20261127)
        graph = CourseGraph()
        codes = [f"SYN-{index:02}" for index in range(40)]
        for index, code in enumerate(codes):
            graph.add_course(code, prerequisites_known=index % 11 != 0)
            if index > 1:
                graph.add_prerequisite(codes[(index - 1) // 2], code)
        profiles = self.profiles(graph)
        passed = set()
        for step in range(10000):
            code = rng.choice(codes)
            action = rng.randrange(4)
            if action == 0:
                passed.add(code)
                for profile in profiles:
                    profile.add_passed(code)
            elif action == 1:
                passed.discard(code)
                for profile in profiles:
                    profile.remove_passed(code)
            elif action == 2:
                passed = set(rng.sample(codes, rng.randrange(12)))
                for profile in profiles:
                    profile.replace_passed(passed)
            expected = graph.eligible_courses(passed)
            for profile in profiles:
                self.assertEqual(expected, profile.eligible(), f"step {step}")
                self.assertEqual(tuple(sorted(passed)), profile.passed)
                profile.check_invariants()


if __name__ == "__main__":
    unittest.main()
