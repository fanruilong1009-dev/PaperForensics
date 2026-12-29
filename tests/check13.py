from check12 import make,field
from clone13 import *
from pdf13 import screen
import tempfile,unittest,fitz
cv.setNumThreads(1)
def double():
    a=make('double')
    a[190:245,135:195]=a[285:340,360:420]
    return a
def build(folder):
    a=double()
    cv.imwrite(str(folder/'two.png'),a)
    return export(a,folder/'areas')
class Tests(unittest.TestCase):
    def test_two(self):
        r,m=detect(double())
        self.assertGreaterEqual(len(r['regions']),2)
        self.assertEqual(set(np.unique(m)),{0,255})
        self.assertTrue(all(m[y,x] for y,x in [(85,85),(245,440),(210,160),(315,390)]))
    def test_mirror(self):
        r,m=detect(make('mirror'))
        self.assertTrue(m[85,85] and m[245,440])
    def test_low(self):self.assertTrue(detect(make('weak'))[1].any())
    def test_small(self):self.assertTrue(detect(make('small'))[1].any())
    def test_random(self):self.assertFalse(detect(field())[1].any())
    def test_blank(self):self.assertEqual(detect(np.zeros((90,120,3),np.uint8))[0]['status'],'insufficient')
    def test_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            with fitz.open() as doc:
                p=doc.new_page()
                x=p.insert_image(fitz.Rect(20,20,550,400),stream=cv.imencode('.png',double())[1].tobytes())
                doc.new_page().insert_image(fitz.Rect(20,20,550,400),xref=x)
                doc.save(root/'a.pdf')
            r=screen(root/'a.pdf',root/'out')
            self.assertEqual(r['images'][0]['pages'],[1,2])
            self.assertEqual(len(r['images']),1)
            self.assertEqual(cv.imread(str(root/'out'/str(x)/'mask.png'),0).shape,(360,600))
if __name__=='__main__':unittest.main()
