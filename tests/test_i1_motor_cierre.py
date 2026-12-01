"""One mixed trace, mandatory imports; no missing-module skip or pooled runs.

List models below cover indexes, rule eligibility and potential dependencies.
I3's existing independent reference covers generation/scoring (lists and minute
sets). This fixture is bounded; it is not a proof over all institutional rules.
"""
import random
import unittest
from collections import Counter
from dataclasses import replace

from domain.course_index.course_index import CourseIndex
from domain.course_index.nrc_index import NRCIndex
from domain.curriculum_graph import GraphError
from domain.curriculum_graph.rules import CourseRule, CurriculumRules
from domain.integration.scheduling import CourseData, prepare_scheduling, generate_integrated
from domain.scheduling import (Constraints, Preferences, Meeting, Offering, EligibleCourse,
                               ScheduleRequest, ScheduleResult, ScheduleError)
from domain.scheduling.engine import GENERATORS, SELECTORS, METHODS, best_schedules
from domain.scheduling.topk import top_k_heap, top_k_sort
from domain.scheduling.reference import reference_schedules
from experimentos.i1_reglas.candidates import RulesSnapshot, ScanProfile, CounterProfile


class ListIndex:
    def __init__(self):self.rows = []
    def get(self, key):
        for k, value in self.rows:
            if k == key:return value
        raise KeyError(key)
    def add(self, key, value):
        if any(k == key for k, _ in self.rows):raise ValueError('duplicate')
        self.rows.append((key, value))
    def remove(self, key):
        for i, (k, _) in enumerate(self.rows):
            if k == key:
                self.rows.pop(i)
                return
        raise KeyError(key)
    def range_items(self, lo, hi):return sorted((k, v) for k, v in self.rows if lo <= k <= hi)


def outcome(call):
    try:return ('ok', call())
    except GraphError as exc:return ('graph', exc.code)
    except ScheduleError as exc:return ('schedule', exc.code.value)
    except (KeyError, ValueError) as exc:return ('error', type(exc).__name__)


def list_eligible(records, career, passed):
    for code in passed:
        if not any(r.code == code for r in records):raise GraphError('UNKNOWN_COURSE', code)
    return tuple(sorted(r.code for r in records
                        if career in r.careers and r.code not in passed and r.known
                        and not r.corequisites
                        and all(any(a in passed for a in group) for group in r.groups)))


def list_dependencies(records, code):
    if not any(r.code == code for r in records):raise GraphError('UNKNOWN_COURSE', code)
    pending, found = [code], []
    while pending:
        current = pending.pop()
        record = next(r for r in records if r.code == current)
        for group in record.groups:
            for pre in group:
                if pre not in found:
                    found.append(pre)
                    pending.append(pre)
    return tuple(sorted(found))


def list_prepared(records, career, passed, courses, offers, term):
    return [EligibleCourse(code, courses.get(code).credits,
                           tuple(off for (period, _), off in offers.rows
                                 if period == term and off.course_code == code))
            for code in list_eligible(records, career, passed)
            if career in courses.get(code).careers]


def list_topk(rows, k):
    remaining, answer = list(rows), []
    while remaining and len(answer) < k:
        best = remaining[0]
        for item in remaining[1:]:
            if (-item.score, item.nrcs) < (-best.score, best.nrcs):best = item
        answer.append(best)
        remaining.remove(best)
    return answer


class ClosingMotorDifferential(unittest.TestCase):
    def test_10000_mixed_steps_all_scheduler_candidates(self):
        rng = random.Random(20261130)
        both = frozenset(('1CMP', '1MAC'))
        records = [CourseRule('SYN0', both, known=True), CourseRule('SYN1', both, known=True),
                   CourseRule('SYN2', both, (('SYN0', 'SYN1'),), True),
                   CourseRule('SYN3', frozenset(('1CMP',)), (('SYN0',), ('SYN1',)), True),
                   CourseRule('SYN4', both, known=False),
                   CourseRule('SYN5', both, known=True, corequisites=('SYN0',))]
        courses, slow_courses, nrcs, slow_nrcs = CourseIndex(), ListIndex(), NRCIndex(), ListIndex()
        for r in records:
            value = CourseData(3, r.careers)
            courses.add(r.code, value)
            slow_courses.add(r.code, value)
        progress = {'1CMP': [], '1MAC': []}
        rules = CurriculumRules('SYN-V0', records)
        def profiles():
            snapshot = RulesSnapshot(rules)
            return {career: [cls(snapshot, career, progress[career])
                             for cls in (ScanProfile, CounterProfile)] for career in progress}
        views = profiles()
        counts = Counter()
        operations = ('course_add', 'course_remove', 'course_get', 'range', 'nrc_add',
                      'nrc_remove', 'nrc_get', 'rules', 'progress', 'eligible',
                      'dependencies', 'topk', 'schedule')
        weights = (7, 6, 5, 4, 15, 10, 8, 6, 4, 8, 6, 5, 16)
        history = [ScheduleResult((f'{n:03}',), n % 3, ()) for n in range(12)]
        for step in range(10000):
            op = rng.choices(operations, weights)[0]
            counts[op] += 1
            career = rng.choice(('1CMP', '1MAC'))
            code = f'SYN{rng.randrange(8)}'
            term, number = rng.choice(('T1', 'T2')), f'{rng.randrange(12):03}'
            key = (term, number)
            if op in ('course_add', 'course_remove', 'course_get'):
                if op == 'course_add':
                    r = next((r for r in records if r.code == code), None)
                    value = CourseData(3, r.careers if r else both)
                    a = outcome(lambda: courses.add(code, value))
                    b = outcome(lambda: slow_courses.add(code, value))
                elif op == 'course_remove':
                    a, b = outcome(lambda: courses.remove(code)), outcome(lambda: slow_courses.remove(code))
                else:
                    a, b = outcome(lambda: courses.get(code)), outcome(lambda: slow_courses.get(code))
                self.assertEqual(a, b, (step, op))
                counts[op+'_'+a[0]] += 1
            elif op == 'range':
                lo, hi = sorted((code, f'SYN{rng.randrange(8)}'))
                self.assertEqual(list(courses.range_items(lo, hi)), slow_courses.range_items(lo, hi))
            elif op in ('nrc_add', 'nrc_remove', 'nrc_get'):
                if op == 'nrc_add':
                    start = 480 + 30 * rng.randrange(4)
                    off = Offering(term, number, rng.choice(records).code, '1', 'sintetico',
                                   (Meeting(rng.randrange(5), start, start+15),), 'fixture', '2026-11-30')
                    reused = any(t != term and n == number for (t, n), _ in slow_nrcs.rows)
                    a = outcome(lambda: nrcs.add(term, number, off))
                    b = outcome(lambda: slow_nrcs.add(key, off))
                    if a[0] == 'ok' and reused:counts['nrc_other_period'] += 1
                elif op == 'nrc_remove':
                    a, b = outcome(lambda: nrcs.remove(*key)), outcome(lambda: slow_nrcs.remove(key))
                else:
                    a, b = outcome(lambda: nrcs.get(*key)), outcome(lambda: slow_nrcs.get(key))
                self.assertEqual(a, b, (step, op))
                counts[op+'_'+a[0]] += 1
            elif op == 'rules':
                pos = rng.choice((2, 3))
                records[pos] = replace(records[pos], known=rng.choice((True, False)),
                                       groups=rng.choice(((), (('SYN0',),), (('SYN0', 'SYN1'),),
                                                          (('SYN0',), ('SYN1',)))))
                rules = CurriculumRules(f'SYN-V{step+1}', records)
                views = profiles()
            elif op == 'progress':
                code = rng.choice(records).code
                adding = code not in progress[career]
                if adding:progress[career].append(code)
                else:progress[career].remove(code)
                for view in views[career]:
                    self.assertTrue(view.approve(code) if adding else view.unapprove(code))
            elif op == 'eligible':
                passed = progress[career] + (['NOEXISTE'] if rng.random() < .1 else [])
                expected = outcome(lambda: list_eligible(records, career, passed))
                self.assertEqual(outcome(lambda: rules.for_career(career).eligible_courses(passed)), expected)
                for view in views[career]:self.assertEqual(outcome(lambda: view.eligible_courses(passed)), expected)
                counts['invalid_progress'] += expected[0] != 'ok'
            elif op == 'dependencies':
                self.assertEqual(outcome(lambda: rules.potential_dependencies(code)),
                                 outcome(lambda: list_dependencies(records, code)))
            elif op == 'topk':
                k = rng.randint(1, 15)
                expected = list_topk(history, k)
                self.assertEqual(top_k_heap(history, k), expected)
                self.assertEqual(top_k_sort(history, k), expected)
            else:
                passed = progress[career]
                expected_prepared = outcome(lambda: list_prepared(records, career, passed, slow_courses, slow_nrcs, term))
                # Read the fast index, rather than feeding its list oracle's
                # payloads into the production pipeline.
                off_list = [nrcs.get(*key) for key, _ in slow_nrcs.rows]
                if expected_prepared[0] != 'ok':
                    req = ScheduleRequest(term, career)
                    self.assertEqual(outcome(lambda: prepare_scheduling(rules.for_career(career), courses, passed, off_list, req)), expected_prepared)
                    counts['missing_eligible_record'] += 1
                else:
                    eligible = expected_prepared[1]
                    choices = [c.course_code for c in eligible]
                    rng.shuffle(choices)
                    chosen = choices[:3]
                    required = tuple(chosen[:1])
                    optional = tuple((c, rng.randint(1, 3)) for c in chosen[1:])
                    pins = ()
                    if chosen and rng.random() < .4:
                        candidates = [o for _, o in slow_nrcs.rows if o.course_code == chosen[0]]
                        pins = ((chosen[0], rng.choice(candidates).nrc if candidates else '999'),)
                        counts['pinned_request'] += 1
                    prefs = Preferences(free_day=rng.choice((None, 4)), minimize_days=bool(rng.randrange(2)),
                                        minimize_gaps=bool(rng.randrange(2)),
                                        preferred_ranges=(Meeting(0, 480, 600),), avoided_ranges=(Meeting(1, 480, 600),),
                                        w_free_day=rng.choice((-10, 0, 100)), w_days=rng.choice((-1, 0, 10)),
                                        w_gaps=rng.choice((-1, 0, 1)), w_preferred=rng.choice((-1, 0, 2)),
                                        w_avoided=rng.choice((-1, 0, 3)), w_priority=rng.choice((-1, 0, 10)))
                    constraints = Constraints(max_credits=rng.choice((None, 3, 6, 9)),
                                              blocked_days=frozenset((4,)) if rng.random() < .2 else frozenset())
                    req = ScheduleRequest(term, career, required, optional, pins, constraints, prefs, rng.randint(1, 4))
                    if rng.random() < .08:req = replace(req, max_results=0)
                    expected = outcome(lambda: reference_schedules(req, eligible))
                    actual_eligible, rebuilt = prepare_scheduling(rules.for_career(career), courses, passed, off_list, req)
                    self.assertEqual(actual_eligible, eligible)
                    for (t, n), off in slow_nrcs.rows:self.assertEqual(rebuilt.get(t, n), off)
                    for view in (rules.for_career(career), *views[career]):
                        for generator in GENERATORS:
                            for selector in SELECTORS:
                                actual = outcome(lambda: generate_integrated(view, courses, passed, off_list, req, generator=generator, selector=selector))
                                self.assertEqual(actual, expected, (step, generator, selector))
                    for method in METHODS:
                        self.assertEqual(outcome(lambda: best_schedules(req, actual_eligible, method=method)), expected, (step, method))
                    counts['compared_requests'] += 1
                    counts['multiple_courses'] += len(chosen) > 1
                    counts['nonempty'] += expected[0] == 'ok' and bool(expected[1])
                    counts['request_error'] += expected[0] != 'ok'
                    counts['foreign_pin_error'] += expected == ('schedule', 'UNKNOWN_NRC')
                    counts['invalid_range_error'] += expected == ('schedule', 'INVALID_RANGE')
                    # Rank one scoring context; equal keys from different
                    # preference requests need not carry equal explanations.
                    if expected[0] == 'ok' and expected[1]:history = list(expected[1])
            courses.assert_valid()
            nrcs.assert_valid()
            rules.check_invariants()
            self.assertEqual(len(courses), len(slow_courses.rows))
            self.assertEqual(len(nrcs), len(slow_nrcs.rows))
            for key, value in slow_nrcs.rows:self.assertEqual(nrcs.get(*key), value)
            self.assertEqual(list(courses.range_items('A', 'ZZZ')), sorted(slow_courses.rows))
            for career in progress:
                expected = list_eligible(records, career, progress[career])
                for view in views[career]:
                    self.assertEqual(view.eligible_courses(progress[career]), expected)
                    view.check_invariants()
        for name in (*operations, 'nrc_other_period', 'invalid_progress', 'missing_eligible_record',
                     'pinned_request', 'compared_requests', 'multiple_courses', 'nonempty', 'request_error',
                     'foreign_pin_error', 'invalid_range_error'):
            self.assertGreater(counts[name], 0, (name, counts))
        print('I1 integrated closing seed=20261130 steps=10000:', dict(counts))
