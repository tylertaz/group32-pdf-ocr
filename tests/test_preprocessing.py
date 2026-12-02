import unittest
from PIL import Image, ImageDraw, ImageFilter, ImageOps
import numpy as np

from src.preprocessing import PreparedImage, estimate_rotation, prepare_image


class PreprocessingTests(unittest.TestCase):
    def test_baseline_matches_original_and_does_not_change_source(self):
        image = Image.new('RGB',(100,80),'white')
        ImageDraw.Draw(image).rectangle((20,20,70,55),fill='black')
        original = image.tobytes()
        expected = ImageOps.autocontrast(ImageOps.grayscale(image)).filter(ImageFilter.MedianFilter(3))
        result = prepare_image(image)
        self.assertEqual(result.image.tobytes(),expected.tobytes())
        self.assertEqual(image.tobytes(),original)
        self.assertEqual(result.source_polygon([20,20,70,55]),[[20,20],[70,20],[70,55],[20,55]])

    def test_blank_pages_are_not_rotated(self):
        for color in ['white','black']:
            image = Image.new('L',(100,80),color)
            for variant in ['deskew','deskew_otsu','deskew_adaptive']:
                result = prepare_image(image,variant)
                self.assertEqual(result.rotation_degrees,0.)

    def test_inverse_rotation_maps_back_to_source(self):
        # A point ten pixels below the center of a 90-degree CCW rotated canvas
        # corresponds to ten pixels left of the original center.
        result = PreparedImage(Image.new('L',(80,100)),(100,80),90.,{})
        point = result.source_polygon([40,60,40,60])[0]
        self.assertAlmostEqual(point[0],40.)
        self.assertAlmostEqual(point[1],40.)

    def test_small_skew_is_corrected_in_opposite_direction(self):
        image = Image.new('L',(600,500),255)
        draw = ImageDraw.Draw(image)
        for y in range(60,440,30):
            for x in range(40,540,35):
                draw.rectangle((x,y,x+22,y+7),fill=0)
        skewed=image.rotate(2.,expand=True,fillcolor=255)
        correction,gain=estimate_rotation(skewed)
        self.assertAlmostEqual(correction,-2.,delta=.3)
        self.assertGreater(gain,1.05)

    def test_threshold_outputs_binary_pixels(self):
        image=Image.fromarray(np.tile(np.arange(256,dtype=np.uint8),(100,1)))
        for variant in ['otsu','adaptive']:
            result=prepare_image(image,variant)
            self.assertTrue(set(np.unique(np.asarray(result.image))).issubset({0,255}))


if __name__=='__main__':
    unittest.main()
