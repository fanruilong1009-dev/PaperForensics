from pathlib import Path
import sys,unittest,base64
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'scripts'))
import evidence as e
import fitz,cv2
import numpy as np
def sample(name):return (base/'examples'/name).read_bytes()
class Tests(unittest.TestCase):
    def test_units(self):
        self.assertEqual([r[0] for r in e.units(sample('units.txt'))],[e.OK,e.OK,e.FAIL,e.SKIP])
    def test_add(self):self.assertEqual(e.units(b'p1|x=y+z|x:m,y:m,z:s')[0][0],e.FAIL)
    def test_metric(self):self.assertEqual(e.units(b'p1|x=y|x:MHz,y:Hz')[0][0],e.OK)
    def test_unknown(self):self.assertEqual(e.units(b'p1|x=y|x:bad,y:Hz')[0][0],e.SKIP)
    def test_repeats(self):self.assertEqual(sum(r[0]==e.FLAG for r in e.series(sample('signals.csv'))),3)
    def test_random(self):
        nums=np.random.default_rng(2026).normal(size=(80,3))
        text='a,b,c\n'+'\n'.join(','.join(map(str,row)) for row in nums)
        self.assertFalse(any(r[0]==e.FLAG for r in e.series(text.encode())))
    def test_short(self):self.assertRaises(ValueError,e.series,b'a\n1\n')
    def test_overlap(self):self.assertIn('P01 / P03',e.graph(sample('network.json'))[0][1])
    def test_duplicates(self):self.assertRaises(ValueError,e.graph,b'{"papers":[{"id":"a"},{"id":"a"}]}')
    def test_curves(self):
        rows,_=e.figures([sample('curve0.png'),sample('curve1.png')])
        self.assertIn('300',rows[0][2])
        self.assertEqual(rows[-1][0],e.FLAG)
    def test_different(self):
        a=np.full((160,300),255,np.uint8)
        a[np.int32(85+25*np.cos(np.arange(300)/20)),np.arange(300)]=0
        rows,_=e.figures([sample('curve0.png'),cv2.imencode('.png',a)[1].tobytes()])
        self.assertEqual(rows[-1][0],e.INFO)
    def test_blank(self):
        a=cv2.imencode('.png',np.full((80,80),255,np.uint8))[1].tobytes()
        self.assertEqual(e.figures([a,a])[0][0][0],e.SKIP)
    def test_report(self):
        pdf=fitz.open(stream=base64.b64decode(e.bundle('units',[sample('units.txt')])['pdf']),filetype='pdf')
        self.assertIn('E004',pdf[0].get_text())
if __name__=='__main__':unittest.main()
