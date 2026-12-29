"""Synthetic controls, no real-paper performance claims."""
import sys,unittest,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from regions import run,cv,np,fitz,compare,classify
from desk import pdf
from auto import screen
cv.setNumThreads(1)
def document(ims=(),text=''):
    with fitz.open() as d:
        p=d.new_page()
        if text:p.insert_text((30,40),text)
        for i,im in enumerate(ims):
            p.insert_image(fitz.Rect(25,i*360+20,365,i*360+360),stream=cv.imencode('.png',im)[1].tobytes())
        return d.tobytes()
def samples():
    g=np.random.default_rng(1027)
    def texture():
        a=cv.GaussianBlur(g.integers(0,256,(420,420),dtype=np.uint8),(5,5),1)
        return cv.cvtColor(a,cv.COLOR_GRAY2BGR)
    x,y,a,b=[texture() for _ in range(4)]
    y[120:300,90:270]=cv.rotate(x[70:250,135:315],cv.ROTATE_90_CLOCKWISE)
    for im in (a,b):
        im[:70]=255
        cv.putText(im,'CONTROL 01 + 02',(25,48),cv.FONT_HERSHEY_SIMPLEX,1,(0,0,0),2)
    return x,y,a,b
def demo(root):
    x,y,a,b=samples()
    paths=[root/'Synthetic-A.pdf',root/'Synthetic-B.pdf']
    for path,ims in zip(paths,[(x,a),(y,b)]):path.write_bytes(document(ims))
    return run(paths,root/'result')
class Checks(unittest.TestCase):
    def test_stats(self):
        rows=pdf(document(text='z = 1.96, p = 5e-2\nchi2(1) = 3.84, P <= .051\nZ = 3.50, p > .1'))
        self.assertEqual([('相容' in v,'冲突' in v) for _,_,v in rows],[(True,False),(True,False),(False,True)])
    def test_skip(self):
        for s in ['z = 2.1, p = 3%','F(4) = 2, p = .005','z = 4, p = 1.5 * 10^-5','t = 4, p = .001','z = 3, p = 2e-']:
            self.assertFalse(any('p≈' in r[2] for r in pdf(document(text=s))))
    def test_comparison(self):
        with tempfile.TemporaryDirectory() as td:
            r=demo(Path(td))
            self.assertEqual((r['pairs'],len(r['failed']),len(r['matches'])),(4,0,2))
            self.assertIn('图例',r['matches'][1]['label'])
            self.assertEqual(r['matches'][0]['label'],'核对图像内容')
            self.assertEqual(json.loads((Path(td)/'result/matches.json').read_text())['pairs'],4)
    def test_controls(self):
        x,y,a,b=samples()
        for t in [x[40:320,40:300],cv.flip(x,1),cv.resize(x,(315,315)),y]:
            state,pts,_,_=compare(x,t,True)
            self.assertEqual(state,'待核')
            self.assertFalse(classify(x,t,pts))
        self.assertNotEqual(compare(x,a,True)[0],'待核')
    def test_preserve(self):
        data=document(samples()[2:])
        old=screen(data,pdf,False)['rows']
        new=screen(data,pdf)['rows']
        self.assertTrue(any('待复核 · p.' in r[0] for r in old))
        self.assertTrue(any('另核图例' in r[2] for r in new))
    def test_duplicates(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'one.pdf'
            path.write_bytes(document())
            with self.assertRaises(ValueError):run([path,path],Path(td)/'out')
if __name__=='__main__':unittest.main()
