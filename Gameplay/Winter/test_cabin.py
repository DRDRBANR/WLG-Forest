"""Walking clearances for the live cabin, independent of the UE editor."""
from pathlib import Path
import math
import re
import runpy
import struct
import unittest

HERE = Path(__file__).parent
CABIN = (HERE / 'WLGCabin.h').read_text(encoding='utf-8')
STORY = (HERE / 'WLGWinter.h').read_text(encoding='utf-8')
INTERIOR = runpy.run_path(str(HERE.parents[1] / 'Blender/Cabin/interior.py'))


def blocks():
    for centre, size, yaw in re.findall(r'Block\(\{([^}]+)\},\{([^}]+)\}(?:,(-?[\d.]+))?\);', CABIN):
        for sign in (-1, 1) if 'S*' in centre else (1,):
            xyz = tuple(float(n[2:])*sign if n.startswith('S*') else float(n) for n in centre.split(','))
            yield xyz, tuple(map(float, size.split(','))), float(yaw or 0)


class CabinTest(unittest.TestCase):
    def test_props_and_walls(self):
        collision = list(blocks())
        self.assertEqual(len(collision), 21)
        for part in INTERIOR['BLOCKS']:
            self.assertIn(part, collision)
        self.assertIn(((420, 0, 251), (28, 150, 74), 0), collision)
        self.assertIn(((420, -215, 144), (28, 280, 288), 0), collision)
        self.assertIn(((420, 215, 144), (28, 280, 288), 0), collision)
        self.assertNotIn(((504, -190, 45), (130, 85, 90), 0), collision)
        self.assertNotIn(((-354, -20, 31), (94, 66, 62), 0), collision)

    def test_firewood_removed_from_model(self):
        read = runpy.run_path(str(HERE / 'build_meshes.py'))['_read']
        doc, raw = read(HERE.parents[1] / 'Blender/Cabin/SM_WLG_Cabin.glb')
        # The two piles were baked into the shell. Check the space above
        # the floor in glTF metres, leaving the snow by the railing intact.
        for part in doc['meshes'][0]['primitives']:
            material = doc['materials'][part['material']]['name']
            if material == 'M_Cabin_Powder':
                continue
            pos = doc['accessors'][part['attributes']['POSITION']]
            view = doc['bufferViews'][pos['bufferView']]
            start = view.get('byteOffset', 0) + pos.get('byteOffset', 0)
            for x,z,y in struct.iter_unpack('<fff', raw[start:start+12*pos['count']]):
                porch = 4.5<x<5.5 and -2.22<y<-1.58 and .045<z<.74
                stove = -4.01<x<-3.11 and -.54<y<.13 and .02<z<.65
                if porch or stove:
                    self.fail((material, x, y, z))

    def test_walk_surface(self):
        # Conservative upright cylinder, also test walking off-centre.
        solids = list(blocks())
        for y in (-27, 0, 27):
            floor = -24
            heights = []
            for x in range(940, -151, -1):
                base = -24
                ceiling = 9999
                for (cx, cy, cz), (w, d, h), yaw in solids:
                    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
                    u = abs((x-cx)*c+(y-cy)*s) - w/2
                    v = abs((y-cy)*c-(x-cx)*s) - d/2
                    if u <= 0 and v <= 0 and cz+h/2 <= 0:
                        base = max(base, cz+h/2)
                    if math.hypot(max(u, 0), max(v, 0)) < 42 and cz+h/2 > 0:
                        ceiling = min(ceiling, cz-h/2)
                if base != floor:
                    self.assertLessEqual(abs(base-floor), 8)
                    heights.append(base)
                    floor = base
                self.assertGreaterEqual(ceiling-floor, 190, (x, y))
            self.assertEqual(heights, [-16, -8, 0])

    def test_walk_and_home_are_separate(self):
        for prohibited in ('TeleportTo(', 'SetActorLocation(', 'SetViewTarget(', 'SetControlRotation('):
            self.assertNotIn(prohibited, CABIN)
        self.assertIn('Cabin.Bind(World)', STORY)
        self.assertIn('Cabin.Inside(Eye)', STORY)
        self.assertIn('Cabin.Visiting(Pawn->GetActorLocation())', STORY)
        self.assertIn('if (!Entrance.ReturnHome(PC,Pawn)) return;', STORY)
        self.assertNotIn('Play(Event(TEXT("enter")))', STORY)
        self.assertNotIn('Flipendo', (HERE / 'WLGCast.h').read_text(encoding='utf-8'))
        for shot in ('Cards', 'Flipendo', 'Finale'):
            self.assertIn('Cue.Id==TEXT("'+shot+'")', STORY.split('Cues.Add(')[0])
        self.assertIn('Cue->Id==TEXT("StreamHouse")', STORY)
        self.assertIn('WLG_Cards', CABIN)


if __name__ == '__main__':
    unittest.main()
