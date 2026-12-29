from pathlib import Path
import unittest,sys,math
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'scripts'))
from verify import equations,replay
def check(s):return equations(s)[0][2]
def calc(data,m='accuracy',v=1,t=0):return replay(('actual,predicted\n'+data).encode(),m,v,t)
class Cases(unittest.TestCase):
    def test_identity(self):self.assertTrue(check('(a+b)^3=a^3+3*a*a*b+3*a*b*b+b^3').startswith('恒等'))
    def test_nested(self):self.assertIn('(x) ≠ 0',check('1/(1/x)=x'))
    def test_domain(self):self.assertIn('(x - 1) ≠ 0',check('(x^2-1)/(x-1)=x+1'))
    def test_counter(self):self.assertIn('左侧 4，右侧 2',check('(x+y)^2=x^2+y^2'))
    def test_no_fake_example(self):self.assertNotIn('x=1 ',check('1/(1/(x-1))=x'))
    def test_zero(self):self.assertIn('未核实',check('x/(x-x)=3'))
    def test_decimal(self):self.assertTrue(check('0.1+0.2=0.3').startswith('恒等'))
    def test_no_calls(self):self.assertIn('未核实',check('open(x)=y'))
    def test_limit(self):self.assertIn('未核实',check('(a+b)^100=a'))
    def test_class(self):
        result=replay((base/'examples/predictions.csv').read_bytes(),'f1',.667,.0005)
        self.assertIn('共有 1 个 ID',result[0][2])
        self.assertIn('相容',result[5][2])
        self.assertEqual(result[2][2],'0.6')
    def test_mismatch(self):self.assertIn('超出容差',calc('1,0')[2][2])
    def test_undefined(self):self.assertIn('未定义',calc('0,0','f1')[5][2])
    def test_regression(self):
        result=replay((base/'examples/regression.csv').read_bytes(),'rmse',math.sqrt(25/3),0)
        self.assertIn('相容',result[2][2])
        self.assertAlmostEqual(float(result[1][2]),7/3)
    def test_prob(self):self.assertRaises(ValueError,calc,'1,0.95')
    def test_missing(self):self.assertRaises(ValueError,calc,'1,')
    def test_nan(self):self.assertRaises(ValueError,calc,'NaN,1')
    def test_duplicate(self):self.assertIn('重复记录 1',replay(b'sample_id,actual,predicted\nx,1,1\nx,0,1','accuracy',.5,0)[0][2])
if __name__=='__main__':unittest.main()
