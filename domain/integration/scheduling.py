"""Boundary between the I1 graph, I2 indexes and I3 scheduling proposal.

This adapter enforces exact (term, NRC) identities at its boundary. The direct
I3 API also filters by request period following the correction in #28.
"""
from dataclasses import dataclass
from itertools import combinations
from typing import Iterable

from domain.carreras import es_codigo_carrera
from domain.course_index.nrc_index import NRCIndex
from domain.course_index.conflicts import Interval, conflicts, overlaps
from domain.integration.eligibility import eligible_course_records
from domain.scheduling import EligibleCourse, Meeting, Offering, ScheduleRequest, generate_schedules

@dataclass(frozen=True)
class CourseData:
    credits: int
    careers: frozenset[str]

    def __post_init__(self):
        if isinstance(self.credits, bool) or not isinstance(self.credits, int) or self.credits < 1:
            raise ValueError('credits must be a positive integer')
        if (not isinstance(self.careers, frozenset) or not self.careers
                or not all(es_codigo_carrera(c) for c in self.careers)):
            raise ValueError('careers must be a nonempty frozenset of career codes')


def prepare_scheduling(graph, course_index, passed_codes: Iterable[str],
                       offerings: Iterable[Offering], request: ScheduleRequest):
    """Prepare eligible courses and the index of exact (term, NRC) identities.

    The supplied graph or career-scoped rules view supplies eligibility. Caller
    must use the same career and curriculum version as the request and supply
    explicit membership and known meeting intervals. This function is read-only
    for graph and course_index; its NRCIndex is built from the supplied snapshot.
    """
    if not isinstance(request.term, str) or not request.term or request.term != request.term.strip():
        raise ValueError('term must be a nonempty exact string')
    if not es_codigo_carrera(request.career_id):
        raise ValueError('unsupported academic program')
    by_nrc = NRCIndex()
    by_course: dict[str, list[tuple[str, str]]] = {}
    for off in offerings:
        if not isinstance(off, Offering) or not off.meetings or not all(isinstance(m, Meeting) for m in off.meetings):
            raise ValueError('offering requires known meeting intervals')
        intervals = tuple(Interval(m.day, m.start_minute, m.end_minute) for m in off.meetings)
        if any(overlaps(a, b) for a, b in combinations(intervals, 2)):
            raise ValueError('an offering cannot have overlapping meetings')
        by_nrc.add(off.term, off.nrc, off)
        if off.term == request.term:
            by_course.setdefault(off.course_code, []).append((off.term, off.nrc))
    eligible = []
    for code, data in eligible_course_records(graph, course_index, passed_codes):
        if not isinstance(data, CourseData):
            raise ValueError(f'course {code} lacks explicit program membership')
        if request.career_id in data.careers:
            eligible.append(EligibleCourse(code, data.credits, tuple(
                by_nrc.get(term, nrc) for term, nrc in by_course.get(code, ())
            )))
    return eligible, by_nrc


def generate_integrated(graph, course_index, passed_codes, offerings, request, *,
                        generator='backtracking', selector='heap'):
    eligible, nrc_index = prepare_scheduling(graph, course_index, passed_codes, offerings, request)
    results = generate_schedules(request, eligible, generator=generator, selector=selector)
    for result in results:
        selected = [nrc_index.get(request.term, nrc) for nrc in result.nrcs]
        for left, right in combinations(selected, 2):
            left_times = (Interval(m.day, m.start_minute, m.end_minute) for m in left.meetings)
            right_times = (Interval(m.day, m.start_minute, m.end_minute) for m in right.meetings)
            if conflicts(left_times, right_times):
                raise RuntimeError('generator returned a schedule with overlapping offerings')
    return results
