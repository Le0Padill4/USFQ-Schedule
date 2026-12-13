"""Explicit AND-of-OR rules over I1's existing graph; synthetic until verified.

The original CourseGraph AND API is unchanged. Corequisites are retained and
blocked, pending an agreed concurrent-enrolment contract with scheduling.
"""
from dataclasses import dataclass
from domain.carreras import es_codigo_carrera
from .graph import CourseGraph, GraphError


def exact(value):
    if not isinstance(value,str) or not value or value.strip()!=value:
        raise GraphError('INVALID_CODE','Expected an exact nonempty code/version.')


@dataclass(frozen=True)
class CourseRule:
    code: str
    careers: frozenset[str]
    groups: tuple[tuple[str,...],...]=()
    known: bool=False
    corequisites: tuple[str,...]=()

    def __post_init__(self):
        exact(self.code)
        if (not isinstance(self.careers,frozenset) or not self.careers
                or not all(es_codigo_carrera(c) for c in self.careers)):
            raise GraphError('INVALID_MEMBERSHIP','Use explicit membership with career codes.')
        if type(self.known) is not bool:
            raise GraphError('INVALID_FLAG','known must be a boolean.')
        if not isinstance(self.groups,tuple):
            raise GraphError('INVALID_GROUP','groups must be immutable tuples.')
        for group in self.groups:
            if not isinstance(group,tuple) or not group:
                raise GraphError('INVALID_GROUP','Each OR group must contain alternatives.')
            for code in group:exact(code)
            if len(set(group))!=len(group):
                raise GraphError('INVALID_GROUP','Repeated alternative.')
        if not isinstance(self.corequisites,tuple):
            raise GraphError('INVALID_GROUP','corequisites must be an immutable tuple.')
        for code in self.corequisites:exact(code)
        if self.code in self.corequisites or len(set(self.corequisites))!=len(self.corequisites):
            raise GraphError('INVALID_GROUP','Repeated or self corequisite.')


@dataclass(frozen=True)
class Eligibility:
    code: str
    status: str
    missing_groups: tuple[tuple[str,...],...]=()


class CurriculumRules:
    """Immutable, versioned metadata plus one existing adjacency-list graph.

    Every alternative contributes a potential edge. A cycle in their union is
    rejected conservatively, even if another alternative could bypass it. These
    edges support traversal/cycle checks; eligibility evaluates groups, not the
    graph's AND eligibility. No institutional rules or membership are inferred.
    """
    def __init__(self,version,records):
        exact(version)
        self._version=version
        self._records=tuple(records)
        self._graph=CourseGraph()
        for record in self._records:
            if not isinstance(record,CourseRule):
                raise GraphError('INVALID_RULE','Expected CourseRule records.')
            self._graph.add_course(record.code)  # Intentionally unknown in the AND projection.
        codes=set(self._graph.courses)
        for record in self._records:
            for code in record.corequisites:
                if code not in codes:raise GraphError('UNKNOWN_COURSE',code)
            for group in record.groups:
                for alternative in group:self._graph.add_prerequisite(alternative,record.code)
        self._records=tuple(sorted(self._records,key=lambda r:r.code))
        self._careers=frozenset(c for r in self._records for c in r.careers)
        self.check_invariants()

    @property
    def version(self):return self._version

    @property
    def careers(self):return self._careers

    def snapshot(self):return self.version,self._records,self._graph.snapshot()

    def for_career(self,career_id):
        if not es_codigo_carrera(career_id) or career_id not in self._careers:
            raise GraphError('CAREER_NOT_SUPPORTED','Career is not part of these rules.')
        return CareerView(self,career_id)

    def report(self,career_id,passed_codes):
        self.for_career(career_id)
        if isinstance(passed_codes,(str,bytes)):
            raise GraphError('INVALID_CODE','Expected a collection of passed codes.')
        try:passed=tuple(passed_codes)
        except TypeError:raise GraphError('INVALID_CODE','Expected passed codes.') from None
        self._graph.eligible_courses(passed)  # Validate codes using the established API.
        passed=set(passed)
        result=[]
        for record in self._records:
            if career_id not in record.careers:continue
            missing=tuple(g for g in record.groups if not any(code in passed for code in g))
            if record.code in passed:status='PASSED'
            elif not record.known:status='UNKNOWN_RULES'
            elif record.corequisites:status='UNSUPPORTED_COREQUISITE'
            elif missing:status='UNSATISFIED_PREREQUISITES'
            else:status='ELIGIBLE'
            result.append(Eligibility(record.code,status,missing))
        return tuple(result)

    def potential_dependencies(self,code):
        """All reachable alternatives; this is not a list of mandatory courses."""
        return self._graph.dependencies(code)

    def topological_order(self):return self._graph.topological_order()

    def check_invariants(self):
        self._graph.check_invariants()
        assert not self._graph.snapshot()[2], 'AND projection must remain conservatively unknown'
        assert self._graph.courses==tuple(r.code for r in self._records)
        expected={(alt,r.code) for r in self._records for group in r.groups for alt in group}
        assert expected==set(self._graph.edges), 'Rule metadata and potential edges disagree'


@dataclass(frozen=True)
class CareerView:
    rules: CurriculumRules
    career_id: str

    def eligible_courses(self,passed_codes):
        return tuple(r.code for r in self.rules.report(self.career_id,passed_codes) if r.status=='ELIGIBLE')

    def check_invariants(self):self.rules.check_invariants()
