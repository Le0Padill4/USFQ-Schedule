"""Experimental candidates for one frozen AND curriculum, not a public API.

The snapshot is detached from its source graph. Build a NEW snapshot/profile
when curriculum rules change; this module never follows a live graph implicitly.
"""
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType

from domain.curriculum_graph import CourseGraph, GraphError


@dataclass(frozen=True, slots=True)
class CurriculumSnapshot:
    courses: tuple[str, ...]
    prerequisites: Mapping[str, frozenset[str]]
    successors: Mapping[str, frozenset[str]]
    known: frozenset[str]

    @classmethod
    def from_graph(cls, graph: CourseGraph):
        graph.check_invariants()
        courses, edges, known = graph.snapshot()
        previous = {code: set() for code in courses}
        following = {code: set() for code in courses}
        for prerequisite, course in edges:
            previous[course].add(prerequisite)
            following[prerequisite].add(course)
        return cls(courses,
                   MappingProxyType({code: frozenset(values) for code, values in previous.items()}),
                   MappingProxyType({code: frozenset(values) for code, values in following.items()}),
                   frozenset(known))


class ScanningEligibility:
    """Re-evaluate known courses at every query; retain only the passed set."""

    def __init__(self, snapshot: CurriculumSnapshot, passed_codes=()):
        self.rules = snapshot
        self._passed = self._validate_passed(passed_codes)

    def _require(self, code):
        if not isinstance(code, str) or not code or code.strip() != code:
            raise GraphError("INVALID_CODE", "Expected an exact nonempty course code.")
        if code not in self.rules.prerequisites:
            raise GraphError("UNKNOWN_COURSE", f"Unknown course: {code}")

    def _validate_passed(self, codes):
        if isinstance(codes, (str, bytes)) or not isinstance(codes, Iterable):
            raise GraphError("INVALID_CODE", "Expected a collection of course codes.")
        validated = set()
        for code in codes:
            self._require(code)
            validated.add(code)
        return validated

    @property
    def passed(self):
        return tuple(sorted(self._passed))

    def replace_passed(self, codes):
        validated = self._validate_passed(codes)
        self._passed = validated

    def add_passed(self, code):
        self._require(code)
        if code in self._passed:
            return False
        self._passed.add(code)
        return True

    def remove_passed(self, code):
        self._require(code)
        if code not in self._passed:
            return False
        self._passed.remove(code)
        return True

    def eligible(self):
        return tuple(sorted(code for code in self.rules.known - self._passed
                            if self.rules.prerequisites[code] <= self._passed))

    def check_invariants(self):
        assert self._passed <= self.rules.prerequisites.keys()


class CounterEligibility(ScanningEligibility):
    """Maintain pending prerequisite counts and the eligible set per profile."""

    def __init__(self, snapshot: CurriculumSnapshot, passed_codes=()):
        super().__init__(snapshot, passed_codes)
        self._rebuild()

    def _rebuild(self):
        self._pending = {code: len(values - self._passed)
                         for code, values in self.rules.prerequisites.items()}
        self._eligible = {code for code in self.rules.known - self._passed
                          if self._pending[code] == 0}

    def replace_passed(self, codes):
        validated = self._validate_passed(codes)
        self._passed = validated
        self._rebuild()

    def add_passed(self, code):
        if not super().add_passed(code):
            return False
        self._eligible.discard(code)
        for successor in self.rules.successors[code]:
            self._pending[successor] -= 1
            if (self._pending[successor] == 0 and successor in self.rules.known
                    and successor not in self._passed):
                self._eligible.add(successor)
        return True

    def remove_passed(self, code):
        if not super().remove_passed(code):
            return False
        if code in self.rules.known and self._pending[code] == 0:
            self._eligible.add(code)
        for successor in self.rules.successors[code]:
            self._pending[successor] += 1
            self._eligible.discard(successor)
        return True

    def eligible(self):
        return tuple(sorted(self._eligible))

    def check_invariants(self):
        super().check_invariants()
        expected_counts = {code: len(values - self._passed)
                           for code, values in self.rules.prerequisites.items()}
        assert self._pending == expected_counts, "Pending prerequisite counts diverged"
        assert self._eligible == {code for code in self.rules.known - self._passed
                                  if expected_counts[code] == 0}, "Eligible set diverged"
