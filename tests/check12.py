import unittest
from check11 import field,cv,np
from clone12 import detect,network,features
def make(kind):
    a=field()
    patch=a[55:115,55:115].copy()
    if kind=='mirror':patch=cv.flip(patch,1)
    if kind=='small':patch=patch[:20,:20]
    if kind=='weak':
        patch=(patch.astype(float)*.18+60).astype('uint8')
        a[55:115,55:115]=patch
    h,w=patch.shape[:2]
    a[220:220+h,410:410+w]=patch
    return a
class Test(unittest.TestCase):
    def test_mirror(self):
        r,_=detect(make('mirror'))
        self.assertTrue(r.get('mirror'))
    def test_small(self):self.assertTrue(detect(make('small'))[0]['points'])
    def test_weak(self):self.assertTrue(detect(make('weak'))[0]['points'])
    def test_control(self):self.assertFalse(detect(field())[0]['points'])
    def test_flat(self):self.assertEqual(detect(np.zeros((90,100,3),np.uint8))[0]['status'],'insufficient')
    def test_net(self):
        a=field()[:,:,0].astype('f')
        self.assertGreater(network(features(a,a)),1)
        self.assertLess(network(features(a,a[::-1])),0)
if __name__=='__main__':unittest.main()
