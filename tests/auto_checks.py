import sys,unittest,shutil
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
from auto import *
from desk import pdf
def fixture(name):return (root/'examples'/name).read_bytes()
class Checks(unittest.TestCase):
    def test_rc(self):self.assertIn('159.154',circuit('RC R1=10kohm C1=100nF','A')[-1][3])
    def test_alias(self):self.assertEqual(circuit('R2=1kohm R2=1000ohm','p')[0][0],INFO)
    def test_clash(self):self.assertEqual(circuit('R2=1kohm R2=100ohm','p')[0][0],FLAG)
    def test_period(self):self.assertEqual(engineering('T=2 ms, f=500 Hz','p')[0][0],OK)
    def test_period_flag(self):self.assertEqual(engineering('T=2 ms, f=750 Hz','p')[0][0],FLAG)
    def test_bragg(self):self.assertEqual(engineering('2θ=60°, λ=1.54 Å, d=0.154 nm','p')[0][0],OK)
    def test_bragg_flag(self):self.assertEqual(engineering('2θ=60°, λ=1.54 Å, d=1 nm','p')[0][0],FLAG)
    def test_scope(self):self.assertIn('500 Hz',technical(image(fixture('scope.png')),'scope',10)[0][0][3])
    def test_scale(self):self.assertIn('20 nm/px',technical(image(fixture('scale.png')),'scale',2)[0][0][3])
    def test_blank(self):
        for kind in ['scale','scope']:self.assertRaises(ValueError,technical,np.zeros((100,180,3),np.uint8),kind,10)
    def test_missing(self):self.assertRaises(ValueError,technical,image(fixture('scope.png')),'scope','')
    def test_two_bars(self):
        a=image(fixture('scale.png'));a[200:204,50:130]=255
        self.assertRaises(ValueError,technical,a,'scale',2)
    def test_symbols(self):
        self.assertIsNotNone(broken.search('F (1, 23) = 6.52, p,.05'))
        self.assertIsNone(broken.search('F (1, 23) = 6.52, p<.05'))
    def test_pdf(self):
        result=screen(fixture('sample8.pdf'),pdf)
        self.assertTrue(base64.b64decode(result['pdf']).startswith(b'%PDF'))
        self.assertTrue(any('750 Hz' in row[1] for row in result['rows']))
    @unittest.skipUnless(shutil.which('tesseract'),'Tesseract')
    def test_ocr(self):self.assertEqual(len(technical(image(fixture('labels.png')),'schematic')[0]),2)
if __name__=='__main__':unittest.main()
