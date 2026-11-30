import random
import unittest
from domain.curriculum_graph import GraphError
from domain.curriculum_graph.rules import CourseRule, CurriculumRules


def fixture():
    both=frozenset({'1CMP','1MAC'})
    return (CourseRule('SYN0',both,(),True), CourseRule('SYN1',both,(),True),
            CourseRule('SYN2',frozenset({'1CMP'}),(),True),
            CourseRule('SYN3',both,(('SYN0','SYN1'),('SYN2',)),True),
            CourseRule('SYN4',both,(),False),
            CourseRule('SYN5',both,(),True,('SYN0',)))


def slow(records,career,passed):
    # Lists only; no production graph, eligibility or report helpers.
    out=[]
    for r in records:
        if career not in r.careers or r.code in passed or not r.known or r.corequisites:
            continue
        satisfied=True
        for group in r.groups:
            found=False
            for alt in group:
                for code in passed:
                    if code==alt:found=True
            if not found:satisfied=False
        if satisfied:out.append(r.code)
    return tuple(sorted(out))


class RulesTests(unittest.TestCase):
    def test_or_groups_and_knownness(self):
        rules=CurriculumRules('SYN-V1',fixture())
        self.assertNotIn('SYN3',rules.for_career('1CMP').eligible_courses(('SYN0',)))
        self.assertIn('SYN3',rules.for_career('1CMP').eligible_courses(('SYN1','SYN2')))
        states={r.code:r.status for r in rules.report('1MAC',())}
        self.assertEqual(states['SYN4'],'UNKNOWN_RULES')
        self.assertEqual(states['SYN5'],'UNSUPPORTED_COREQUISITE')
        self.assertNotIn('SYN2',states)
        self.assertIn('SYN0',rules.for_career('1MAC').eligible_courses(()))
        rules.check_invariants()

    def test_rejects_cycles_unknown_codes_and_invalid_groups(self):
        both=frozenset({'1CMP'})
        bad=[(CourseRule('A',both,(('B',),),True),CourseRule('B',both,(('A',),),True)),
             (CourseRule('A',both,(('MISSING',),),True),)]
        for records in bad:
            with self.assertRaises(GraphError):CurriculumRules('V',records)
        for groups in (((),),(('A','A'),),('A',)):
            with self.assertRaises(GraphError):CourseRule('B',both,groups,True)
        for careers in (frozenset(),frozenset({'OTHER'}),{'1CMP'}):
            with self.assertRaises(GraphError):CourseRule('A',careers,(),True)

    def test_input_snapshots_and_exact_errors(self):
        records=list(fixture());rules=CurriculumRules('V',records);before=rules.snapshot()
        records.clear()
        self.assertEqual(before,rules.snapshot())
        for passed in ('SYN0',None,('MISSING',),(['SYN0'],)):
            with self.assertRaises(GraphError):rules.for_career('1CMP').eligible_courses(passed)
        with self.assertRaises(GraphError):rules.for_career('OTHER')
        self.assertEqual(before,rules.snapshot())
        self.assertEqual(('SYN0','SYN1','SYN2'),rules.potential_dependencies('SYN3'))

    def test_10000_queries_and_catalog_replacements_against_lists(self):
        rng=random.Random(20261129);records=list(fixture());rules=CurriculumRules('V',records)
        codes=[r.code for r in records];counts={'catalogs':0,'queries':0,'nonempty':0}
        for step in range(10000):
            if step%5==0:
                # Regenerate acyclic group rules from earlier codes; no real academic data.
                generated=[]
                for i,code in enumerate(codes):
                    alts=tuple(rng.sample(codes[:i],min(i,rng.randrange(3))))
                    groups=(alts,) if alts else ()
                    generated.append(CourseRule(code,frozenset({'1CMP','1MAC'}),groups,
                                                rng.random()>.15))
                old=rules.snapshot();records=generated;rules=CurriculumRules('V',records)
                self.assertTrue(old)
                counts['catalogs']+=1
            career=rng.choice(('1CMP','1MAC'))
            passed=rng.sample(codes,rng.randrange(len(codes)+1))
            got=rules.for_career(career).eligible_courses(iter(passed))
            self.assertEqual(got,slow(records,career,passed),f'step={step}')
            rules.check_invariants();counts['queries']+=1;counts['nonempty']+=bool(got)
        self.assertGreater(counts['nonempty'],1000)
        print('I1 AND/OR differential seed=20261129',counts)

    def test_i2_eligibility_adapter_accepts_career_view(self):
        from domain.course_index.course_index import CourseIndex
        rules=CurriculumRules('V',fixture());index=CourseIndex()
        for rec in fixture():index.add(rec.code,rec.code)
        # Exact same protocol used by the pending graph/AVL adapter, no ownership changes.
        got=tuple((code,index.get(code)) for code in rules.for_career('1CMP').eligible_courses(('SYN1','SYN2')))
        self.assertEqual(got,(('SYN0','SYN0'),('SYN3','SYN3')))
        index.assert_valid()

if __name__=='__main__':unittest.main()
