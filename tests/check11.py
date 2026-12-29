from pathlib import Path
import sys,tempfile,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from inspect11 import *
cv.setNumThreads(1)
def field():
    a=np.random.default_rng(11).integers(0,256,(360,600),dtype=np.uint8)
    return cv.cvtColor(cv.GaussianBlur(a,(5,5),1),cv.COLOR_GRAY2BGR)
def example(root):
    a=field()
    a[180:310,400:530]=cv.rotate(a[40:170,85:215],cv.ROTATE_90_CLOCKWISE)
    cv.imwrite(str(root/'texture.png'),a)
    x=np.linspace(0,10,601)
    y=5+2*np.sin(2*x)+np.cos(5*x)
    np.savetxt(root/'raw.csv',np.c_[x,y],delimiter=',',header='x,y',comments='')
    for name,z in [('line',y),('changed',y+.8*np.exp(-((x-6)/.28)**2))]:
        chart=np.full((401,601,3),255,np.uint8)
        cv.polylines(chart,[np.int32(np.c_[x*60+.5,(10-z)*40+.5])],False,(210,90,10),2)
        cv.imwrite(str(root/(name+'.png')),chart)
class Tests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)
        example(self.root)
        self.a=image((self.root/'line.png').read_bytes())
        self.axes=[0,10,0,10]
        self.raw=self.root/'raw.csv'
    def test_rotation(self):
        r,_=clone(image((self.root/'texture.png').read_bytes()))
        self.assertEqual(r['status'],'candidate')
        self.assertGreater(len(r['points']),8)
    def test_control(self):self.assertEqual(clone(field())[0]['status'],'no_candidate')
    def test_blank(self):self.assertEqual(clone(np.zeros_like(self.a))[0]['status'],'insufficient')
    def test_calibration(self):
        r,_,_=curve(self.a,self.axes,'0A5AD2',self.raw,.1,self.a)
        self.assertTrue(r['shape']['candidate'])
        self.assertEqual(r['raw']['outside'],0)
    def test_change(self):
        r,_,_=curve(image((self.root/'changed.png').read_bytes()),self.axes,'0A5AD2',self.raw,.1)
        self.assertAlmostEqual(r['raw']['peak_x'],6,delta=.15)
        self.assertGreater(r['raw']['outside'],10)
    def test_invalid(self):
        self.raw.write_text('x,y\n1,3\n1,4\n')
        self.assertRaises(ValueError,curve,self.a,self.axes,'0A5AD2',self.raw,.1)
        self.assertRaises(ValueError,digitize,self.a,[1,0,0,2])
    def test_subset(self):
        self.raw.write_text('x,y\n2,3\n4,6\n')
        r,_,cols=curve(self.a,self.axes,'0A5AD2',self.raw,.1)
        self.assertTrue(np.isnan(cols['reference'][0]))
        self.assertEqual(r['raw']['compared'],121)
    def test_many(self):
        self.a[0:2]=0
        self.assertRaises(ValueError,digitize,self.a,self.axes)
if __name__=='__main__':unittest.main()
