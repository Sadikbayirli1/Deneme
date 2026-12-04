import unittest
from core.edit_model import Segment,EditModel
from core.auto_cut import plan
class AutoCutTests(unittest.TestCase):
    def test_middle(self):
        c,r,_=plan([Segment(0,10000)],[(2,5)],10000)
        self.assertEqual([(x.start,x.end) for x in c],[(0,2150),(4850,10000)])
        self.assertEqual(r,[(2150,4850)])
    def test_preserve_effect_speed(self):
        c,r,_=plan([Segment(1000,8000,effect='warm',speed=2)],[(3,5)],10000)
        self.assertTrue(all(x.effect=='warm' and x.speed==2 for x in c))
    def test_no_overlap(self):
        c,r,_=plan([Segment(0,1000)],[(3,5)],10000)
        self.assertEqual(r,[])
    def test_undo(self):
        m=EditModel();m.load(10000);c,r,_=plan(m.clips,[(2,5)],10000);m._change(c,0);m.undo();self.assertEqual(m.clips,[Segment(0,10000)])
    def test_all_silent(self):
        c,r,_=plan([Segment(0,10000)],[(0,10)],10000,0);self.assertEqual(r,[])
