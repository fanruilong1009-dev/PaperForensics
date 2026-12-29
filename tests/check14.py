import unittest,sys,json
from pathlib import Path
from check12 import make,field
from triage14 import *
from review14 import interpret,save
from checks14 import signals,references
import tempfile
cv.setNumThreads(1)
def synth():
    rng=np.random.default_rng(14128)
    n=160
    t=np.arange(n)
    noise=rng.normal(size=n)
    y=np.roll(noise,3)+t*.37
    z=rng.normal(size=n)
    z[80:]*=30
    return ('A,B,C\n'+''.join(f'{a},{b},{c}\n' for a,b,c in zip(noise,y,z))).encode()
def ref(m):
    return references(json.dumps([m]).encode())['引用复核'][0]['复核']
class Checks(unittest.TestCase):
    def test_map(self):self.assertEqual(classify(field(),interpret('Schematic of the factory ﬂoor space'))['types'],['示意图'])
    def test_circuit(self):self.assertIn('电路图',classify(field(),interpret('Schematic of the circuit'))['types'])
    def test_types(self):
        for cap,key in [('SEM micrograph','显微图'),('power spectrum','频谱图'),('oscilloscope','曲线图')]:
            self.assertIn(key,classify(field(),cap)['types'])
    def test_field(self):self.assertEqual(len(domains('JWST antenna materials microscopy')),3)
    def test_pos(self):
        result=compare(make('double'))
        self.assertGreaterEqual(result['covered'],4)
        self.assertIn(result['state'],['位置重合','先核图表元素'])
    def test_neg(self):self.assertEqual(compare(field())['state'],'未提示')
    def test_lag(self):self.assertIn('滞后 3 行',str(signals(synth())))
    def test_change(self):self.assertIn('波动变化',str(signals(synth())))
    def test_noisy(self):self.assertRaises(ValueError,signals,b'a\n'+b'nan\n'*100)
    def test_skip(self):self.assertIn('不足 40',str(signals(b'a\n'+b'1\n'*15)))
    def test_update(self):
        m=dict(input=dict(doi='example'),title='A',updates=[dict(type='retraction')])
        self.assertIn('该文的更新通知 · 撤稿',ref(m))
        m['notice_for']=m.pop('updates')
        self.assertIn('本条是通知',ref(m))
    def test_missing(self):self.assertIn('未核实',ref(dict(input=dict(doi='bad'),error='404')))
    def test_claim(self):
        m=dict(input=dict(doi='x',claim='increase 45%',excerpt='increase 15%'),title='Y',title_similarity=.4)
        self.assertIn('题名相似度低',ref(m))
        self.assertIn('45%',ref(m))
    def test_escape(self):
        with tempfile.TemporaryDirectory() as name:
            out=Path(name)
            save(dict(file='<script>bad</script>'),out)
            self.assertNotIn('<script>',(out/'report.html').read_text())
if __name__=='__main__':unittest.main()
