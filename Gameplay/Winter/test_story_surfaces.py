"""Numerical checks of L_Story detail data and material inputs outside Unreal."""
import math
from pathlib import Path
import runpy
import struct
import tempfile
import unittest


recipe = runpy.run_path(str(Path(__file__).with_name('story_surfaces.py')))
size = recipe['SIZE']


class SurfaceData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.normal, cls.mask = recipe['powder']()
        cls.air = recipe['inclusions']()

    def test_normal_packing_and_facet_coverage(self):
        self.assertEqual(len(self.normal), 4*size*size)
        # 8-bit tangent vectors remain in the upper hemisphere. The finest
        # facet cores must never form a continuous sheet of specular highlights.
        self.assertGreater(min(self.normal[::4]), 218)
        for i in range(0, len(self.normal), 4*79):
            length = math.sqrt(sum((c/127.5-1.)**2 for c in self.normal[i:i+3]))
            self.assertAlmostEqual(length, 1., delta=.007)
        coverage = sum(c > 200 for c in self.mask[::4]) / (size*size)
        self.assertTrue(.002 < coverage < .01)
        tone = .92 + .155*sum(self.mask[2::4])/(255*size*size)
        self.assertAlmostEqual(tone, 1., delta=.015)

    def test_wrapped_brush_and_detail_channels(self):
        brush = dict((i, d) for i, d, _ in recipe['_disc'](0., 0., 2.))
        self.assertEqual(brush[size-1], brush[1])
        self.assertEqual(brush[-size+size*size], brush[size])
        for channel in (1, 2):
            coverage = sum(c > 30 for c in self.air[channel::4]) / (size*size)
            self.assertTrue(.003 < coverage < .02)
        with tempfile.TemporaryDirectory() as tmp:
            data = recipe['_tga'](Path(tmp)/'test.tga', self.air).read_bytes()
            self.assertEqual(struct.unpack_from('<HHBB', data, 12), (size, size, 32, 40))
            self.assertEqual(data[18:], self.air)


class SurfaceGraph:
    """Evaluate scalar expressions and UV offsets without a graphics device."""
    def __init__(self, depth, roughness=.3):
        self.depth, self.roughness = depth, roughness
        self.samples = {}

    def sample(self, tex, x, y, uv=None, sampler='COLOR'):
        self.samples[tex] = uv
        return tex

    def resolve(self, value):
        if isinstance(value, tuple):
            if value == ('ice_r', 'R'):
                return self.roughness
            return 1.
        return 0. if isinstance(value, str) else value

    def node(self, kind, x, y, inputs=None, **props):
        data = {k: self.resolve(v) for k, v in (inputs or {}).items()}
        a = data.get('A', props.get('const_a', 0.))
        b = data.get('B', props.get('const_b', 1.))
        if kind == 'LinearInterpolate':
            return a + (b-a)*data['Alpha']
        if kind == 'Add':
            return a+b
        if kind == 'Multiply':
            return a*b
        if kind == 'Saturate':
            return max(0., min(1., data['']))
        if kind == 'PixelDepth':
            return self.depth
        if kind == 'ComponentMask':
            return data['']
        if kind in ('CameraVectorWS', 'Constant3Vector'):
            return 1.
        if kind == 'TextureCoordinate':
            return 0.
        raise AssertionError('Unknown expression '+kind)

    def slope(self, *args):
        return 1.

    def output(self, color, normal, roughness, specular):
        return color, roughness, specular

    class ue:
        LinearColor = staticmethod(lambda *args: args)


class MaterialInputs(unittest.TestCase):
    textures = {k: k for k in ('snow', 'powder', 'drift', 'grain_n', 'ice', 'ice_r', 'ice_n', 'air')}

    def test_filtered_sparkles(self):
        snow = recipe['_snow']
        _, close, bright = snow(SurfaceGraph(145.), self.textures)
        _, middle, _ = snow(SurfaceGraph(400.), self.textures)
        _, far, dim = snow(SurfaceGraph(600.), self.textures)
        self.assertTrue(.19 < close < middle < far < .95)
        self.assertGreater(bright, dim)
        self.assertEqual(snow(SurfaceGraph(3000.), self.textures),
                         snow(SurfaceGraph(601.), self.textures))

    def test_frost_hides_deep_layer(self):
        glass, rim = SurfaceGraph(180.), SurfaceGraph(180., .85)
        air, glass_rough, _ = recipe['_ice'](glass, self.textures)
        frozen, rim_rough, _ = recipe['_ice'](rim, self.textures)
        self.assertGreater(air, frozen)
        self.assertEqual(frozen, 0.)
        self.assertAlmostEqual(glass_rough, .2472)
        self.assertEqual(rim_rough, .85)
        self.assertAlmostEqual(glass.samples['air'], -.018)
        self.assertIsNone(glass.samples['ice'])


if __name__ == '__main__':
    unittest.main()
