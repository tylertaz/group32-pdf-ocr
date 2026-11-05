import unittest
import numpy as np
from PIL import Image
from scripts.scan_degradation import degrade


class DegradationTests(unittest.TestCase):
    def test_combination_is_seeded_and_preserves_input(self):
        image=Image.fromarray(np.arange(80*80*3,dtype=np.uint8).reshape(80,80,3))
        original=image.tobytes()
        first=degrade(image,'combined',32);second=degrade(image,'combined',32)
        self.assertEqual(first.tobytes(),second.tobytes())
        self.assertEqual(image.tobytes(),original)
        self.assertGreater(first.width,image.width)
        self.assertNotEqual(first.tobytes(),original)
        first.close();second.close();image.close()

    def test_clean_control_keeps_pixels(self):
        image=Image.new('RGB',(24,24),(10,20,30));clean=degrade(image,'clean_300_dpi',32)
        self.assertEqual(image.tobytes(),clean.tobytes())
        clean.close();image.close()


if __name__=='__main__':unittest.main()
