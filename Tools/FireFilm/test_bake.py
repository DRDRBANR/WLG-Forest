"""Quick checks for the baked TV, without an editor or writing any GLB."""
import ast
import re
import sys
import unittest
import zlib

import numpy as np

if __package__:
    from . import bake
else:
    import bake

LOFT = bake.ROOT/'Blender/Loft'
WINTER = bake.ROOT/'Gameplay/Winter'


def clip():
    source = (WINTER/'WLGFireFilm.h').read_text(encoding='ascii')
    values = dict(re.findall(r'int32 (\w+) = (\d+);', source))
    assert int(values['Count']) == bake.FRAMES
    assert int(values['Width']) == bake.WIDTH
    assert int(values['Height']) == bake.HEIGHT
    assert int(values['FPS']) == bake.FPS
    palette = source
    entries = re.findall(r'\{(\d+),(\d+),(\d+)\}', palette)
    np.testing.assert_array_equal(np.array(entries, dtype=int), bake.ramp())
    packet = bake.CLIP.read_bytes()
    assert len(packet) == int(values['PacketBytes'])
    data = np.frombuffer(zlib.decompress(packet), 'u1')
    movie = data.reshape(bake.FRAMES, bake.HEIGHT, bake.WIDTH)
    return movie.cumsum(axis=0, dtype='u1')


def model(part):
    # Evaluate only the two pure mesh functions, never the loft export path.
    sys.path.insert(0,str(LOFT))
    try:
        from geometry import Model
    finally:
        sys.path.pop(0)
    tree = ast.parse((LOFT/'build_loft.py').read_text(encoding='utf-8'))
    tree.body = [f for f in tree.body if isinstance(f, ast.FunctionDef)
                 and f.name in ('media', 'television')]
    funcs = {}
    exec(compile(tree, 'loft_media', 'exec'), funcs)
    m = Model()
    funcs[part](m)
    return [(mat, a[:, :3]) for (_, mat), parts in m.parts.items() for a, _ in parts]


class TestTelevision(unittest.TestCase):
    def test_packet_and_loop(self):
        frames = clip()
        self.assertLess(frames.max(), len(bake.ramp()))
        scene = bake.prepare()
        for i in (0, 1, 25, 77, 119):
            np.testing.assert_array_equal(frames[i], bake.frame(scene,i))
        jumps = [np.mean(np.abs(a.astype('i2')-b)) for a,b in zip(frames, np.roll(frames,1,axis=0))]
        self.assertGreater(min(jumps), .1)
        self.assertLess(jumps[0], np.percentile(jumps, 99))
        self.assertGreater(jumps[0], np.mean(jumps)*.4)

    def test_geometry_and_screen(self):
        boxes = model('television')
        points = np.concatenate([p for _,p in boxes])
        self.assertTrue(np.all(np.isfinite(points)))
        self.assertAlmostEqual(points[:,2].min(), 53.)
        self.assertLessEqual(points[:,2].max(), 200.)
        feet = [p for _, p in boxes if p[:,2].min() == 53 and p[:,2].max()<54]
        self.assertEqual(len(feet), 4)
        glass, = [p for m,p in boxes if m == 'Screen' and np.ptp(p[:,0])>200]
        self.assertAlmostEqual(26.1-glass[:,1].max(), .3, places=4)
        # Exclude a 1 mm trim overlap on each edge. No other geometry
        # can obscure the picture through the centre of the screen.
        for mat,p in boxes:
            left, near, bottom = p.min(axis=0)
            right, far, top = p.max(axis=0)
            if far>=26.1 and left <499.9 and right>284.1 and bottom<195.65 and top>74.35:
                self.fail(f'{mat} overlaps the TV picture')
        panel = (WINTER/'WLGTelevision.h').read_text(encoding='utf-8')
        self.assertIn('FVector(173.,423.9,135.)',panel)
        self.assertIn('FVector(2.16,1.215,1.)',panel)
        self.assertEqual(bake.WIDTH*9, bake.HEIGHT*16)

    def test_speakers_and_no_candles(self):
        boxes = model('media')
        speakers = [p for mat,p in boxes if mat=='Graphite' and np.allclose(np.ptp(p,axis=0),(28,29,52))]
        self.assertEqual(sorted((p[:,0].min()+p[:,0].max())/2 for p in speakers), [242,542])
        for mat,p in boxes:
            self.assertNotIn(mat, ('Twilight','Moon','Fir','Cream'))
            if mat=='Amber':
                self.assertGreater(p[:,0].min(),275)
                self.assertLess(p[:,0].max(),507)


if __name__ == '__main__':
    unittest.main()
