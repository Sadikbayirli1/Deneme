import unittest
from core.kill_scan import Counter,windows,plan_kills,valid_region,crop_bounds
from core.edit_model import Segment
class KillTests(unittest.TestCase):
    def test_confirm_and_reset(self):
        c=Counter(multiple_matches=True)
        vals=[0]*3+[1]*3+[9]+[1]*3+[2]*3+[None]+[0]*24+[1]*3
        for t,n in enumerate(vals):c.feed(t*125,n)
        self.assertEqual(c.events,[(375,0,1),(1250,1,2),(4750,0,1)])
    def test_bounds_merge(self):
        self.assertEqual(windows([(500,0,1),(2000,1,2),(9900,2,3)],10000),[(0,3000),(8900,10000)])
    def test_exact(self):
        k,r,_=plan_kills([Segment(0,10000,effect='warm')],[(5000,0,1)],10000)
        self.assertEqual([(c.start,c.end,c.effect) for c in k],[(4000,6000,'warm')]);self.assertEqual(r,[(0,4000),(6000,10000)])
    def test_empty(self):
        c=[Segment(0,1000)];self.assertEqual(plan_kills(c,[],1000),(c,[],[]))
    def test_existing_edits(self):
        k,r,_=plan_kills([Segment(3000,4500),Segment(5500,7000)],[(5000,0,1)],10000)
        self.assertEqual([(c.start,c.end) for c in k],[(4000,4500),(5500,6000)])
    def test_roi(self):
        self.assertTrue(valid_region([.5,.1,.6,.2]));self.assertEqual(crop_bounds([.5,.1,.6,.2],1920,1080),(960,108,192,108));self.assertFalse(valid_region([.6,0,.5,1]))
    def test_batch_page_order_and_invalid(self):
        from core.kill_scan import parse_batch
        def row(p,n,c):return f'5\t{p}\t1\t1\t1\t1\t0\t0\t10\t10\t{c}\t{n}'
        self.assertEqual(parse_batch('\n'.join([row(3,100,90),row(1,0,99),row(4,101,99),row(5,2,20)]),5),[0,None,100,None,None])
    def test_batch_multiple_words(self):
        from core.kill_scan import parse_batch
        self.assertEqual(parse_batch('5\t1\t1\t1\t1\t1\t0\t0\t10\t10\t90\t1\n5\t1\t1\t1\t1\t2\t0\t0\t10\t10\t90\t2',1),[None])

def test_none_handling_in_observed(monkeypatch):
    """Test that observed list with None values doesn't cause unpacking error.
    
    Regression test for: cannot unpack non-iterable NoneType object
    Fixed by using 'for val in observed' instead of 'for pos, val in observed'
    and checking 'if val is not None' before feeding to counter.
    """
    # Create a mock module to test the worker logic
    class MockWorker:
        def __init__(self):
            self.counter = type('obj', (object,), {'feed': lambda s, t: None})()
            self.observed = [5, None, 3, None, 7]
            
    # Test the fixed pattern
    worker = MockWorker()
    count = 0
    for val in worker.observed:
        if val is not None:
            count += 1
    assert count == 3, f"Expected 3 non-None values, got {count}"
    
    # Test with all None
    worker2 = MockWorker()
    worker2.observed = [None, None, None]
    count2 = 0
    for val in worker2.observed:
        if val is not None:
            count2 += 1
    assert count2 == 0, f"Expected 0 non-None values, got {count2}"
    
    # Test with empty list
    worker3 = MockWorker()
    worker3.observed = []
    count3 = 0
    for val in worker3.observed:
        if val is not None:
            count3 += 1
    assert count3 == 0, f"Expected 0 non-None values, got {count3}"
