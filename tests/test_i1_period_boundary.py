from dataclasses import replace
import unittest
from domain.scheduling import Offering,Meeting,EligibleCourse,ScheduleRequest,ScheduleError
from domain.scheduling.engine import generate_schedules,GENERATORS,SELECTORS
from domain.scheduling.request import build_problem
from domain.scheduling.reference import reference_schedules

def off(term,nrc,day=0):
    return Offering(term,nrc,'SYN1','1','Sintetico',(Meeting(day,480,540),),'sintetico','2026-11-28T00:00:00Z')

class PeriodBoundaryTests(unittest.TestCase):
    def setUp(self):self.req=ScheduleRequest('ACTUAL','1CMP',required_courses=('SYN1',))
    def candidates(self,request,eligible):
        yield reference_schedules(request,eligible)
        for generator in GENERATORS:
            for selector in SELECTORS:
                yield generate_schedules(request,eligible,generator=generator,selector=selector)
    def test_foreign_only_is_not_available(self):
        ec=[EligibleCourse('SYN1',3,(off('OTRO','001'),))]
        for result in self.candidates(self.req,ec):self.assertEqual(result,[])
    def test_repeated_nrc_across_periods_selects_current_snapshot(self):
        current=off('ACTUAL','001',1);foreign=off('OTRO','001',4)
        expected=reference_schedules(self.req,[EligibleCourse('SYN1',3,(current,))])
        ec=[EligibleCourse('SYN1',3,(foreign,current))];before=tuple(ec)
        for result in self.candidates(self.req,ec):self.assertEqual(result,expected)
        self.assertEqual(tuple(ec),before)
        self.assertEqual(build_problem(self.req,ec).offerings_by_nrc,{'001':current})
    def test_foreign_pinned_nrc_is_unknown(self):
        req=replace(self.req,pinned=(('SYN1','099'),))
        ec=[EligibleCourse('SYN1',3,(off('ACTUAL','001'),off('OTRO','099')))]
        with self.assertRaises(ScheduleError) as e:list(self.candidates(req,ec))
        self.assertEqual(e.exception.code.value,'UNKNOWN_NRC')
        for generator in GENERATORS:
            with self.assertRaises(ScheduleError) as e:generate_schedules(req,ec,generator=generator)
            self.assertEqual(e.exception.code.value,'UNKNOWN_NRC')
    def test_duplicate_in_current_period_rejected(self):
        ec=[EligibleCourse('SYN1',3,(off('ACTUAL','001'),off('ACTUAL','001',2)))]
        for fn in (reference_schedules,generate_schedules):
            with self.assertRaises(ScheduleError) as e:fn(self.req,ec)
            self.assertEqual(e.exception.code.value,'DUPLICATE_NRC')
    def test_invalid_request_term(self):
        for term in ('',' ACTUAL','ACTUAL ',None,True):
            for fn in (reference_schedules,generate_schedules):
                with self.assertRaises(ScheduleError) as e:fn(replace(self.req,term=term),[])
                self.assertEqual(e.exception.code.value,'INVALID_RANGE')

if __name__=='__main__':unittest.main()
