import random
import unittest
from domain.curriculum_graph import GraphError
from domain.curriculum_graph.rules import CourseRule, CurriculumRules
from domain.course_index.course_index import CourseIndex
from domain.integration.scheduling import CourseData, generate_integrated
from domain.scheduling import Meeting, Offering, EligibleCourse, ScheduleRequest
from domain.scheduling.reference import reference_schedules
from experimentos.i1_reglas.candidates import RulesSnapshot, ScanProfile, CounterProfile


def rules(version='v1', known=True):
    both = frozenset({'1CMP', '1MAC'})
    return CurriculumRules(version, (
        CourseRule('SYN-A', both, known=True),
        CourseRule('SYN-B', both, known=True),
        CourseRule('SYN-C', both, (('SYN-A', 'SYN-B'),), known=known),
        CourseRule('SYN-D', frozenset({'1CMP'}), (('SYN-A', 'SYN-B'), ('SYN-C',)), known=True),
        CourseRule('SYN-U', both, known=False),
        CourseRule('SYN-Q', both, known=True, corequisites=('SYN-A',)),
    ))


def oracle(records, career, passed):
    # Deliberately scan immutable records and lists, without candidate indexes.
    answer = []
    for record in records:
        if (career not in record.careers or record.code in passed
                or not record.known or record.corequisites):
            continue
        if all(any(alt in passed for alt in group) for group in record.groups):
            answer.append(record.code)
    return tuple(sorted(answer))


class RulesCandidatesTests(unittest.TestCase):
    def test_or_transitions_and_conservative_rules(self):
        snapshot = RulesSnapshot(rules())
        for cls in (ScanProfile, CounterProfile):
            p = cls(snapshot, '1CMP')
            self.assertEqual(p.eligible_courses(), ('SYN-A', 'SYN-B'))
            self.assertTrue(p.approve('SYN-A'))
            self.assertFalse(p.approve('SYN-A'))
            p.approve('SYN-B')
            p.unapprove('SYN-A')
            self.assertEqual(p.eligible_courses(), ('SYN-A', 'SYN-C'))
            p.unapprove('SYN-B')
            self.assertEqual(p.eligible_courses(), ('SYN-A', 'SYN-B'))
            self.assertFalse(p.unapprove('SYN-B'))
            self.assertEqual(p.eligible_courses(('SYN-B', 'SYN-C')), ('SYN-A', 'SYN-D'))
            p.check_invariants()

    def test_invalid_updates_are_atomic_and_versions_are_detached(self):
        snap = RulesSnapshot(rules())
        newer = RulesSnapshot(rules('v2', known=False))
        for cls in (ScanProfile, CounterProfile):
            p = cls(snap, '1MAC', ('SYN-A',))
            before = p.eligible_courses()
            for bad in ('SYN-A', None, ('SYN-A', 'NO-EXISTE'), ('SYN-A', 2)):
                with self.assertRaises(GraphError):p.eligible_courses(bad)
                self.assertEqual(p.eligible_courses(), before)
            with self.assertRaises(GraphError):p.approve('NO-EXISTE')
            self.assertEqual(p.eligible_courses(), before)
            with self.assertRaises(GraphError):cls(snap, 'OTRA')
            q = cls(newer, '1MAC', ('SYN-A',))
            self.assertNotIn('SYN-C', q.eligible_courses())
            self.assertIn('SYN-C', p.eligible_courses())
            self.assertEqual((p.snapshot.version, q.snapshot.version), ('v1', 'v2'))
        with self.assertRaises(TypeError):snap.by_code['X'] = snap.records[0]

    def test_10000_mixed_profile_steps_and_scheduling_boundary(self):
        rng = random.Random(20261130)
        canonical = rules()
        snapshot = RulesSnapshot(canonical)
        career = '1CMP'
        profiles = [cls(snapshot, career) for cls in (ScanProfile, CounterProfile)]
        records = canonical.snapshot()[1]
        codes = [r.code for r in records]
        index = CourseIndex()
        offerings = []
        for i, record in enumerate(records):
            index.add(record.code, CourseData(3, record.careers))
            offerings.append(Offering('T1', f'{i:03}', record.code, '1', 'sintetico',
                                     (Meeting(i, 480, 540),), 'fixture', '2026-11-30'))
        passed = []
        counts = dict(approve=0, unapprove=0, replace=0, rebuild=0, schedule=0, nonempty=0)
        for step in range(10000):
            op = rng.randrange(8)
            code = rng.choice(codes)
            if op == 0:
                expected = code not in passed
                for p in profiles:self.assertEqual(p.approve(code), expected)
                if expected:passed.append(code)
                counts['approve'] += 1
            elif op == 1:
                expected = code in passed
                for p in profiles:self.assertEqual(p.unapprove(code), expected)
                if expected:passed.remove(code)
                counts['unapprove'] += 1
            elif op == 2:
                passed = [c for c in codes if rng.random() < .4]
                for p in profiles:p.set_passed(passed)
                counts['replace'] += 1
            elif op == 3:
                canonical = rules(f'v{step+2}', known=bool(rng.randrange(2)))
                snapshot = RulesSnapshot(canonical)
                career = rng.choice(('1CMP', '1MAC'))
                records = canonical.snapshot()[1]
                profiles = [cls(snapshot, career, passed) for cls in (ScanProfile, CounterProfile)]
                counts['rebuild'] += 1
            expected = oracle(records, career, passed)
            self.assertEqual(expected, canonical.for_career(career).eligible_courses(passed))
            for p in profiles:
                self.assertEqual(p.eligible_courses(passed), expected, f'step={step}')
                p.check_invariants()
            if op == 4:
                req = ScheduleRequest('T1', career, optional_courses=tuple((c, 1) for c in expected), max_results=3)
                eligible = [EligibleCourse(code, 3, tuple(o for o in offerings if o.course_code == code))
                            for code in expected]
                reference = reference_schedules(req, eligible)
                for p in profiles:
                    self.assertEqual(generate_integrated(p, index, passed, offerings, req), reference)
                counts['schedule'] += 1
                counts['nonempty'] += bool(reference)
        self.assertTrue(all(counts.values()), counts)
        print('I1 rules candidates seed=20261130 steps=10000:', counts)
