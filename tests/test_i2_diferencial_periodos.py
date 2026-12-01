"""Mixed synthetic sequence; the scheduling reference is independent of indexes."""
import random
import unittest
from collections import Counter
from dataclasses import replace

from domain.course_index.course_index import CourseIndex
from domain.course_index.nrc_index import NRCIndex
from domain.curriculum_graph.rules import CourseRule, CurriculumRules
from domain.integration.scheduling import CourseData, generate_integrated, prepare_scheduling
from domain.scheduling import EligibleCourse, Meeting, Offering, ScheduleRequest
from domain.scheduling.reference import reference_schedules


class MixedPeriodDifferential(unittest.TestCase):
    def test_mixed_operations_with_rules_and_period_scoped_index(self):
        rng = random.Random(20261130)
        both = frozenset(('1CMP', '1MAC'))
        records = [
            CourseRule('SYN0', both, (), True),
            CourseRule('SYN1', both, (), True),
            CourseRule('SYN2', both, (('SYN0', 'SYN1'),), True),
            CourseRule('SYN3', frozenset(('1CMP',)), (('SYN0',), ('SYN1',)), True),
            CourseRule('SYN4', both, (), False),
            CourseRule('SYN5', both, (), True, ('SYN0',)),
        ]
        rules = CurriculumRules('SYN-V1', records)
        courses = CourseIndex()
        for record in records:
            courses.add(record.code, CourseData(3, record.careers))
        slow_courses = [(record.code, CourseData(3, record.careers)) for record in records]
        fast = NRCIndex()
        slow = []  # [(term, nrc, Offering)], searched and updated by linear scan.
        counts = Counter()

        for step in range(10000):
            term = rng.choice(('T1', 'T2'))
            nrc = f'{rng.randrange(36):03d}'
            matches = [entry for entry in slow if entry[0] == term and entry[1] == nrc]
            op = rng.choices(('add', 'remove', 'get', 'course_add', 'course_remove',
                              'course_get', 'change_rules', 'schedule'),
                             (20, 12, 12, 7, 7, 7, 5, 30))[0]
            if op == 'add':
                code = rng.choice(records).code
                off = Offering(term, nrc, code, '1', 'sintetico',
                               (Meeting(rng.randrange(5), 480, 540),),
                               'sintetico', '2026-11-29')
                if matches:
                    with self.assertRaises(ValueError):
                        fast.add(term, nrc, off)
                    counts['duplicate'] += 1
                else:
                    fast.add(term, nrc, off)
                    if any(t != term and number == nrc for t, number, _ in slow):
                        counts['same_nrc_other_term'] += 1
                    slow.append((term, nrc, off))
                    counts['added'] += 1
            elif op == 'remove':
                if matches:
                    fast.remove(term, nrc)
                    slow.remove(matches[0])
                    counts['removed'] += 1
                else:
                    with self.assertRaises(KeyError):
                        fast.remove(term, nrc)
                    counts['missing_remove'] += 1
            elif op == 'get':
                if matches:
                    self.assertEqual(fast.get(term, nrc), matches[0][2])
                    counts['found'] += 1
                else:
                    with self.assertRaises(KeyError):
                        fast.get(term, nrc)
                    counts['missing_get'] += 1
            elif op in ('course_add', 'course_remove', 'course_get'):
                record = rng.choice(records)
                existing = [item for item in slow_courses if item[0] == record.code]
                if op == 'course_add':
                    value = CourseData(3, record.careers)
                    if existing:
                        with self.assertRaises(ValueError):
                            courses.add(record.code, value)
                        counts['course_duplicate'] += 1
                    else:
                        courses.add(record.code, value)
                        slow_courses.append((record.code, value))
                        counts['course_added'] += 1
                elif op == 'course_remove':
                    if existing:
                        courses.remove(record.code)
                        slow_courses.remove(existing[0])
                        counts['course_removed'] += 1
                    else:
                        with self.assertRaises(KeyError):
                            courses.remove(record.code)
                        counts['course_missing_remove'] += 1
                elif existing:
                    self.assertEqual(courses.get(record.code), existing[0][1])
                    counts['course_found'] += 1
                else:
                    with self.assertRaises(KeyError):
                        courses.get(record.code)
                    counts['course_missing_get'] += 1
            elif op == 'change_rules':
                pos = rng.choice((2, 3))
                # Alternatives only refer to earlier codes, preserving acyclicity.
                groups = rng.choice(((), (('SYN0',),), (('SYN0', 'SYN1'),),
                                     (('SYN0',), ('SYN1',))))
                records[pos] = replace(records[pos], groups=groups, known=rng.choice((True, False)))
                rules = CurriculumRules('SYN-V1', records)
                counts['rules_changed'] += 1
            else:
                career = rng.choice(('1CMP', '1MAC'))
                passed = tuple(record.code for record in records if rng.random() < .35)
                eligible = []
                missing_record = False
                for record in records:
                    if (career in record.careers and record.code not in passed and record.known
                            and not record.corequisites
                            and all(any(a in passed for a in group) for group in record.groups)):
                        matching_course = [value for code, value in slow_courses
                                           if code == record.code]
                        if not matching_course:
                            missing_record = True
                            continue
                        offerings = tuple(off for t, _, off in slow
                                          if t == term and off.course_code == record.code)
                        eligible.append(EligibleCourse(record.code, matching_course[0].credits, offerings))
                choices = [course.course_code for course in eligible]
                rng.shuffle(choices)
                req = ScheduleRequest(term, career, required_courses=tuple(choices[:1]),
                                      optional_courses=tuple((code, 1) for code in choices[1:3]),
                                      max_results=3)
                offerings = [entry[2] for entry in slow]
                if missing_record:
                    with self.assertRaises(KeyError):
                        generate_integrated(rules.for_career(career), courses, passed, offerings, req)
                    counts['missing_eligible_course'] += 1
                    self.assertEqual(len(fast), len(slow))
                    self.assertEqual(len(courses), len(slow_courses))
                    fast.assert_valid()
                    courses.assert_valid()
                    rules.check_invariants()
                    continue
                expected = reference_schedules(req, eligible)
                actual = generate_integrated(rules.for_career(career), courses, passed, offerings, req)
                self.assertEqual(actual, expected, f'step={step}')
                prepared, rebuilt = prepare_scheduling(rules.for_career(career), courses,
                                                       passed, offerings, req)
                self.assertEqual(prepared, eligible, f'eligibility step={step}')
                for t, number, off in slow:
                    self.assertEqual(rebuilt.get(t, number), off)
                self.assertTrue(all(off.term == term for course in prepared for off in course.offerings))
                counts['schedule'] += 1
                counts['nonempty'] += bool(actual)
            self.assertEqual(len(fast), len(slow))
            self.assertEqual(len(courses), len(slow_courses))
            fast.assert_valid()
            courses.assert_valid()
            rules.check_invariants()
        for required in ('added', 'duplicate', 'removed', 'missing_remove',
                         'found', 'missing_get', 'same_nrc_other_term', 'schedule', 'nonempty',
                         'course_added', 'course_duplicate', 'course_removed', 'course_missing_remove',
                         'course_found', 'course_missing_get', 'rules_changed', 'missing_eligible_course'):
            self.assertGreater(counts[required], 0, (required, counts))
        print('I2 mixed differential seed=20261130:', dict(counts))


if __name__ == '__main__':
    unittest.main()
