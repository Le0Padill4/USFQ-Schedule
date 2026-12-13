"""Experimental candidates for the same versioned AND/OR eligibility contract.

No timing from the earlier AND-only experiment applies to this module. Profiles
can satisfy I2's eligible_courses(passed) protocol; only profile cache state is
updated. Catalog changes require a new snapshot and new profiles.
"""
from dataclasses import dataclass, field
from types import MappingProxyType
from domain.curriculum_graph import GraphError
from domain.curriculum_graph.rules import CurriculumRules


@dataclass(frozen=True, init=False)
class RulesSnapshot:
    version: str
    records: tuple
    by_code: object = field(repr=False)
    occurrences: object = field(repr=False)
    careers: frozenset = field(repr=False, default=frozenset())

    def __init__(self, rules):
        if not isinstance(rules, CurriculumRules):
            raise TypeError('Expected validated CurriculumRules.')
        version, records, _ = rules.snapshot()
        reverse = {r.code: [] for r in records}
        for record in records:
            for i, group in enumerate(record.groups):
                for alternative in group:reverse[alternative].append((record.code, i))
        object.__setattr__(self, 'version', version)
        object.__setattr__(self, 'records', records)
        object.__setattr__(self, 'careers', rules.careers)
        object.__setattr__(self, 'by_code', MappingProxyType({r.code: r for r in records}))
        object.__setattr__(self, 'occurrences', MappingProxyType({c: tuple(v) for c, v in reverse.items()}))


_UNCHANGED = object()


class ScanProfile:
    def __init__(self, snapshot, career_id, passed_codes=()):
        if not isinstance(snapshot, RulesSnapshot):raise TypeError('Expected RulesSnapshot.')
        if not isinstance(career_id, str) or career_id not in snapshot.careers:
            raise GraphError('CAREER_NOT_SUPPORTED', 'Career is not part of these rules.')
        self.snapshot, self.career_id = snapshot, career_id
        self.set_passed(passed_codes)

    def _code(self, code):
        if not isinstance(code, str) or not code or code.strip() != code:
            raise GraphError('INVALID_CODE', 'Expected an exact nonempty course code.')
        if code not in self.snapshot.by_code:raise GraphError('UNKNOWN_COURSE', code)

    def _validated(self, passed_codes):
        if isinstance(passed_codes, (str, bytes)):
            raise GraphError('INVALID_CODE', 'Expected a collection of codes.')
        try:values = tuple(passed_codes)
        except TypeError:raise GraphError('INVALID_CODE', 'Expected a collection of codes.') from None
        for code in values:self._code(code)
        return set(values)

    def set_passed(self, passed_codes):
        values = self._validated(passed_codes)
        self._passed = values
        self._rebuild()

    def _rebuild(self):pass

    def _update(self, code, added):pass

    def _change(self, code, added):
        if (code in self._passed) == added:return False
        if added:self._passed.add(code)
        else:self._passed.remove(code)
        self._update(code, added)
        return True

    def approve(self, code):
        self._code(code)
        return self._change(code, True)

    def unapprove(self, code):
        self._code(code)
        return self._change(code, False)

    def _synchronize(self, values):
        self._passed = values

    def _permitted(self, record):
        return (self.career_id in record.careers and record.known
                and not record.corequisites and record.code not in self._passed)

    def _eligible(self):
        return tuple(r.code for r in self.snapshot.records if self._permitted(r)
                     and all(any(a in self._passed for a in group) for group in r.groups))

    def eligible_courses(self, passed_codes=_UNCHANGED):
        if passed_codes is not _UNCHANGED:self._synchronize(self._validated(passed_codes))
        return self._eligible()

    def check_invariants(self):
        assert self._passed <= self.snapshot.by_code.keys()
        assert self.career_id in self.snapshot.careers


class CounterProfile(ScanProfile):
    """Count passed alternatives in each group and unsatisfied groups per course."""
    def _rebuild(self):
        self._counts = {r.code: [sum(a in self._passed for a in group) for group in r.groups]
                        for r in self.snapshot.records}
        self._missing = {code: sum(n == 0 for n in counts) for code, counts in self._counts.items()}
        self._ready = set()
        for record in self.snapshot.records:self._refresh(record.code)

    def _refresh(self, code):
        record = self.snapshot.by_code[code]
        if self._permitted(record) and self._missing[code] == 0:self._ready.add(code)
        else:self._ready.discard(code)

    def _update(self, code, added):
        touched = {code}
        for target, group in self.snapshot.occurrences[code]:
            old = self._counts[target][group]
            new = old + (1 if added else -1)
            self._counts[target][group] = new
            self._missing[target] += int(new == 0) - int(old == 0)
            touched.add(target)
        for target in touched:self._refresh(target)

    def _synchronize(self, values):
        # Validate the entire request before applying any delta.
        for code in self._passed - values:self._change(code, False)
        for code in values - self._passed:self._change(code, True)

    def _eligible(self):return tuple(sorted(self._ready))

    def check_invariants(self):
        super().check_invariants()
        for r in self.snapshot.records:
            expected = [sum(a in self._passed for a in group) for group in r.groups]
            assert self._counts[r.code] == expected
            assert self._missing[r.code] == sum(n == 0 for n in expected)
        assert self._eligible() == ScanProfile._eligible(self)
