import json
import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/recover-mosaic-text/scripts'))
import demo
import mosaic

FONT = os.environ.get('CJK_FONT', '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
FACE = int(os.environ.get('CJK_FACE', '2'))


class GridTests(unittest.TestCase):
    def test_shift_and_repeat(self):
        y, x = np.indices((212, 354))
        image = 24. + 231 * (((x-3)//12 + (y-7)//12) % 2)
        self.assertEqual(mosaic.inspect(image)['square']['grid'], [12, 3, 7])
        indices = np.s_[7:199, 3:339]
        repeated = image.copy()
        repeated[indices] = image[indices][::12, ::12].repeat(12, 0).repeat(12, 1)
        np.testing.assert_array_equal(image, repeated)

    def test_two_phases(self):
        y, x = np.indices((240, 480))
        d = np.where(x < 240, 0, 5)
        image = 255. * (((x-d)//12 + y//12) % 2)
        grid = lambda a,b: mosaic.inspect(image,[a,0,b,240])['square']['grid']
        self.assertEqual(grid(0,230), [12,0,0])
        self.assertEqual(grid(250,480), [12,5,0])

    def test_no_grid(self):
        self.assertIsNone(mosaic.inspect(np.ones((80,80)))['square'])

    def test_character_count(self):
        self.assertEqual(len(set(mosaic.gb2312())), 6763)

    def test_samples(self):
        layers = [(np.array([[0, 0], [0, 255]]), 0, 0)]
        for method, target in [('mean',.25),('center',1),('corner',0),([1,1],1)]:
            self.assertEqual(mosaic.predict(layers,np.array([[0,0]]),2,method,0,0)[0],target)


class FontTests(unittest.TestCase):
    def setUp(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            demo.build(root, FONT, FACE)
            self.image = mosaic.load(root / "sample.png")
            self.layout = json.loads((root / 'layout.json').read_text(encoding='utf-8'))
            self.glyph = json.loads((root / 'glyph.json').read_text(encoding='utf-8'))

    def test_phrase(self):
        self.assertEqual(mosaic.inspect(self.image)['square']['grid'], [12,0,0])
        data = mosaic.compare(self.image,self.layout,FONT,FACE,self.layout['candidates'])
        self.assertEqual(data['ranked'][0]['label'], '周六')
        self.assertEqual(data['tied_best'], 1)
        self.assertEqual(data['ranked'][0]['check_mae'], 0)
        self.assertGreater(data['check_blocks'],0)

    def test_ambiguous(self):
        data = mosaic.compare(self.image,self.glyph,FONT,FACE,{'a':['周'],'b':['周']})
        self.assertEqual(data['tied_best'], 2)

    def test_reveal_only(self):
        self.glyph['rows'][0]['box'] = [18,40,67,60]
        data = mosaic.compare(self.image,self.glyph,FONT,FACE,{c:[c] for c in '月周日'})
        self.assertEqual(data['blocks'],0)
        self.assertIsNone(data['ranked'][0]['full_corr'])
        self.assertEqual(data['ranked'][0]['label'],'周')


if __name__ == '__main__':
    unittest.main()
