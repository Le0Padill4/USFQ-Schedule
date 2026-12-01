import unittest
import random
from unittest.mock import patch

from domain.course_index.course_index import CourseIndex
from domain.curriculum_graph import CourseGraph
from domain.integration.scheduling import CourseData, prepare_scheduling, generate_integrated
from domain.scheduling import EligibleCourse, Meeting, Offering, ScheduleRequest, ScheduleError
from domain.scheduling.reference import reference_schedules


def offering(term, nrc, code, start=480):
    return Offering(term, nrc, code, '1', 'docente sintetico',
                    (Meeting(0, start, start + 60),), 'fixture sintetico', '2026-11-28')


class SchedulingIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.graph, self.index = CourseGraph(), CourseIndex()
        for code in ('SYN-A', 'SYN-B', 'SYN-C'):
            self.graph.add_course(code, prerequisites_known=code != 'SYN-C')
        self.graph.add_prerequisite('SYN-A', 'SYN-B')
        self.index.add('SYN-A', CourseData(3, frozenset({'1CMP', '1MAC'})))
        self.index.add('SYN-B', CourseData(3, frozenset({'1CMP'})))
        self.index.add('SYN-C', CourseData(3, frozenset({'1CMP'})))
        self.offers = [offering('T1', '001', 'SYN-A'),
                       offering('T2', '001', 'SYN-A', 600),
                       offering('T1', '002', 'SYN-B', 600)]

    def test_same_nrc_separate_terms_and_leading_zeroes(self):
        req = ScheduleRequest('T1', '1CMP', required_courses=('SYN-A',), pinned=(('SYN-A', '001'),))
        courses, index = prepare_scheduling(self.graph, self.index, [], self.offers, req)
        self.assertEqual(index.get('T1', '001').meetings[0].start_minute, 480)
        self.assertEqual(index.get('T2', '001').meetings[0].start_minute, 600)
        self.assertEqual(generate_integrated(self.graph, self.index, [], self.offers, req), reference_schedules(req, courses))
        self.assertEqual(generate_integrated(self.graph, self.index, [], self.offers, req)[0].nrcs, ('001',))
        self.assertTrue(all(o.term == 'T1' for c in courses for o in c.offerings))
        index.assert_valid()

    def test_no_wrong_term_and_no_pin_from_other_period(self):
        req = ScheduleRequest('T2', '1CMP', required_courses=('SYN-A',), pinned=(('SYN-A', '002'),))
        with self.assertRaises(ScheduleError):
            generate_integrated(self.graph, self.index, [], self.offers, req)
        req = ScheduleRequest('T2', '1CMP', required_courses=('SYN-A',))
        self.assertEqual(generate_integrated(self.graph, self.index, [], self.offers, req)[0].nrcs, ('001',))

    def test_membership_and_unknown_rules(self):
        req = ScheduleRequest('T1', '1MAC', required_courses=('SYN-B',))
        with self.assertRaises(ScheduleError):
            generate_integrated(self.graph, self.index, ['SYN-A'], self.offers, req)
        req = ScheduleRequest('T1', '1CMP', required_courses=('SYN-C',))
        with self.assertRaises(ScheduleError):
            generate_integrated(self.graph, self.index, [], self.offers, req)

    def test_duplicate_exact_key_and_invalid_term(self):
        req = ScheduleRequest('T1', '1CMP', required_courses=('SYN-A',))
        with self.assertRaises(ValueError):
            prepare_scheduling(self.graph, self.index, [], self.offers + [self.offers[0]], req)
        for bad in ('', ' T1', 123):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                prepare_scheduling(self.graph, self.index, [], self.offers, ScheduleRequest(bad, '1CMP'))

    def test_reject_missing_meetings_and_unsupported_careers(self):
        with self.assertRaises(ScheduleError):
            Offering('T1', '1', 'SYN-A', '1', 'sintetico', (), 'fixture', '2026')
        with self.assertRaises(ValueError):
            prepare_scheduling(self.graph, self.index, [], self.offers, ScheduleRequest('T1', 'OTRA'))

    def test_i2_conflict_guard_and_self_overlapping_offering(self):
        self.graph.add_course('SYN-D', prerequisites_known=True)
        self.index.add('SYN-D', CourseData(3, frozenset({'1CMP'})))
        overlap = offering('T1', '004', 'SYN-D', 500)
        adjacent = offering('T1', '005', 'SYN-D', 540)
        req = ScheduleRequest('T1', '1CMP', required_courses=('SYN-A', 'SYN-D'))
        results = generate_integrated(self.graph, self.index, [], self.offers + [overlap, adjacent], req)
        self.assertEqual([r.nrcs for r in results], [('001', '005')])
        from domain.scheduling import ScheduleResult
        with patch('domain.integration.scheduling.generate_schedules', return_value=[ScheduleResult(('001', '004'), 0, ())]):
            with self.assertRaises(RuntimeError):
                generate_integrated(self.graph, self.index, [], self.offers + [overlap], req)
        broken = Offering('T1', '009', 'SYN-D', '1', 'sintetico',
                          (Meeting(0, 480, 540), Meeting(0, 500, 560)), 'fixture', '2026')
        with self.assertRaises(ValueError):
            prepare_scheduling(self.graph, self.index, [], self.offers + [broken], req)

    def test_10000_consultas_integradas_con_referencia_sintetica(self):
        rng = random.Random(20261128)
        offers = self.offers + [offering('T1', '003', 'SYN-A', 720),
                               offering('T2', '003', 'SYN-A', 780),
                               offering('T2', '002', 'SYN-B', 840)]
        for _ in range(10000):
            term = rng.choice(('T1', 'T2'))
            career = rng.choice(('1CMP', '1MAC'))
            passed = rng.choice(([], ['SYN-A']))
            requested = rng.choice(('SYN-A', 'SYN-B', 'SYN-C'))
            req = ScheduleRequest(term, career, required_courses=(requested,), max_results=rng.randint(1, 3))
            # Eligibility and term filter are reproduced from the fixture rules,
            # without using the optimized graph or either index.
            expected_courses = []
            if not passed:
                expected_courses.append(EligibleCourse('SYN-A', 3, tuple(
                    o for o in offers if o.term == term and o.course_code == 'SYN-A')))
            elif career == '1CMP':
                expected_courses.append(EligibleCourse('SYN-B', 3, tuple(
                    o for o in offers if o.term == term and o.course_code == 'SYN-B')))
            try:
                expected = reference_schedules(req, expected_courses)
            except ScheduleError as exc:
                with self.assertRaises(ScheduleError) as actual:
                    generate_integrated(self.graph, self.index, passed, offers, req)
                self.assertEqual(actual.exception.code, exc.code)
            else:
                self.assertEqual(generate_integrated(self.graph, self.index, passed, offers, req), expected)
            # Exact lookup is checked even when the request itself is rejected.
            _, index = prepare_scheduling(self.graph, self.index, passed, offers, req)
            self.assertEqual(index.get('T1', '001').term, 'T1')
            self.assertEqual(index.get('T2', '001').term, 'T2')
            index.assert_valid()


if __name__ == '__main__':
    unittest.main()
