import random
import unittest
from domain.curriculum_graph.rules import CourseRule,CurriculumRules
from domain.course_index.course_index import CourseIndex
from domain.integration.scheduling import CourseData,generate_integrated
from domain.scheduling import Offering,Meeting,EligibleCourse,ScheduleRequest,Constraints
from domain.scheduling.reference import reference_schedules

BOTH=frozenset({'1CMP','1MAC'})
RECORDS=(CourseRule('SYN0',BOTH,(),True),CourseRule('SYN1',BOTH,(),True),
         CourseRule('SYN2',frozenset({'1CMP'}),(),True),
         CourseRule('SYN3',BOTH,(('SYN0','SYN1'),('SYN2',)),True),
         CourseRule('SYN4',BOTH,(),False),CourseRule('SYN5',BOTH,(),True,('SYN0',)))
OFFERS=tuple(Offering('ACTUAL',f'00{i}',r.code,'1','Sintetico',(Meeting(i%5,480,540),),
                     'sintetico','2026-11-28T00:00:00Z') for i,r in enumerate(RECORDS))+(
    Offering('OTRO','003','SYN3','1','Sintetico',(Meeting(4,600,660),),'sintetico','2026-11-28T00:00:00Z'),)

class IntegrationTests(unittest.TestCase):
    def test_10000_rules_avl_nrc_generator_queries(self):
        rules=CurriculumRules('SYN-V1',RECORDS);index=CourseIndex()
        for rec in RECORDS:index.add(rec.code,CourseData(3,rec.careers))
        rng=random.Random(20261129);nonempty=0
        for step in range(10000):
            career=rng.choice(('1CMP','1MAC'));term='ACTUAL' if rng.random()<.9 else 'OTRO'
            passed=tuple(r.code for r in RECORDS if rng.random()<.4)
            # Oracle: scan rule and offering lists without I1 graph/AVL adapters.
            eligible=[]
            for rec in RECORDS:
                if (career in rec.careers and rec.code not in passed and rec.known and not rec.corequisites
                    and all(any(a in passed for a in g) for g in rec.groups)):
                    eligible.append(EligibleCourse(rec.code,3,tuple(o for o in OFFERS if
                        o.course_code==rec.code and o.term==term)))
            choices=[r.course_code for r in eligible];rng.shuffle(choices)
            request=ScheduleRequest(term,career,required_courses=tuple(choices[:1]),
                optional_courses=tuple((c,1) for c in choices[1:3]),
                constraints=Constraints(blocked_days=frozenset({rng.randrange(5)})),max_results=3)
            actual=generate_integrated(rules.for_career(career),index,passed,OFFERS,request)
            self.assertEqual(actual,reference_schedules(request,eligible),f'step={step}')
            nonempty+=bool(actual);rules.check_invariants();index.assert_valid()
        self.assertGreater(nonempty,1000)
        print('I1 rules -> I2 AVL/NRC -> I3: 10000 queries, nonempty=',nonempty)
if __name__=='__main__':unittest.main()
