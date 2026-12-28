"""Offline Story integration checks with the actual saved UE packages."""
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent/'Integrated')]
import display
import native as n
import story_install as story


class StoryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name).resolve()/'TemporalForest'
        (self.project/'Content').mkdir(parents=True)
        self.map = self.project/'Content'/story.PACKAGE

    def test_delivery_is_complete_and_local_saves_survive(self):
        source = n.ROOT/'Unreal/Content'
        names = {path.relative_to(source).as_posix() for path in story.packages(source)}
        # Support both the shipped level and a clean bake without the card room.
        recipe = runpy.run_path(str(n.ROOT/'Gameplay/Winter/build_story.py'))
        expected = {'LS_'+name for _, name, _, _ in recipe['CUES']}
        sequences = {Path(s).stem for s in names if '/Sequences/LS_' in s and s.endswith('.uasset')}
        self.assertIn(sequences, (expected, expected | {'LS_Cards','LS_Flipendo'}))
        models = [Path(s).stem for s in names if '/StaticMeshes/SM_WLG_' in s]
        # Older packages build the articulated door from the same material
        # slots in PIE. A later rebake must include both pieces together.
        self.assertTrue({'SM_WLG_Portal','SM_WLG_Hearth','SM_WLG_Dryer','SM_WLG_Cat'} <= set(models))
        parts = {'SM_WLG_PortalFrame', 'SM_WLG_PortalLeaf'}
        self.assertIn(len(parts.intersection(models)), (0, 2))
        # The two walkable sets ship alongside the original BlueHour props.
        self.assertIn('SM_WLG_Loft', models)
        self.assertIn('SM_WLG_Cabin', models)
        self.assertIn('SM_WLG_CabinDoor', models)
        self.assertIn('WLG_Story/Cast/Juice/SK_WLG_Juice/SkeletalMeshes/SK_WLG_Juice.uasset',names)
        self.assertIn('WLG_Story/Props/Cabin/SM_WLG_Cabin/Textures/T_Cabin_Timber.uasset',names)
        articulated = {'SM_WLG_FT95_Frame','SM_WLG_FT95_Hare','SM_WLG_FT95_Key'}
        self.assertTrue(articulated <= set(models))
        self.assertEqual(len(set(models) - parts - articulated - {'SM_WLG_Loft','SM_WLG_Cabin','SM_WLG_CabinDoor'}), 62)
        for texture in ('Brick','Grain','Dusk'):
            self.assertIn(f'WLG_Story/Props/Loft/SM_WLG_Loft/Textures/T_Loft_{texture}.uasset',names)
        story.install(n, self.project)
        self.assertEqual(n.sha(self.map), n.sha(source/story.PACKAGE))
        self.map.write_bytes(b'local sequencer edit')
        story.install(n, self.project)
        self.assertEqual(self.map.read_bytes(), b'local sequencer edit')
        self.assertFalse((self.project/'Content/WLG_Dusk/Maps/L_BlueHour.umap').exists())

    def test_ownership_collision_preserves_all_files(self):
        self.map.parent.mkdir(parents=True)
        self.map.write_bytes(b'local project')
        with self.assertRaisesRegex(ValueError, 'локальная правка'):
            story.install(n, self.project)
        self.assertEqual(self.map.read_bytes(), b'local project')
        self.assertFalse((self.project/'Content/WLG_Story').exists())
        self.assertFalse((self.project/story.STATE).exists())

    def test_sled_stops_at_blizzard(self):
        layout = n.preview.read_json(n.ROOT/'Data/Boreal/Layout_Story.json')
        points = story.swarm_route(layout).decode("ascii").splitlines()
        def xyz(line):
            return [float(s.split('=')[1])*.01 for s in line.split()]
        for line, name in [(points[0],"portal"), (points[-1],"blizzard")]:
            for got, want in zip(xyz(line),layout["waypoints"][name]["p"]):
                self.assertAlmostEqual(got,want,places=4)
        self.assertTrue(all(a!=b for a,b in zip(points,points[1:])))
        story.install_swarm_route(n,self.project)
        lines = (self.project/'Saved/WLG/SwarmRoute.txt').read_text().splitlines()
        markers = [o["p"] for o in layout["objects"] if o["mesh"]=="Marker"]
        self.assertTrue(markers)
        self.assertEqual(lines[:len(points)],points)
        self.assertEqual(len(lines),len(points)+len(markers))
        for row, (x,y,z) in zip(lines[len(points):],markers):
            self.assertTrue(row.startswith("Lamp "))
            for got, want in zip(xyz(row[5:]),(x,y,z+2.16)):
                self.assertAlmostEqual(got,want,places=4)
        layout["waypoints"]["blizzard"]["index"] = -1
        with self.assertRaises(ValueError):
            story.swarm_route(layout)

    def test_story_settings_only_reach_selected_renderer(self):
        args = (self.project/'Editor.exe', self.project, story.MAP,
                self.project/'Scenes/WLG-Light-a125/WLG-Test-Dawn.nvforest',
                self.project/'output.log', (2560,1440))
        meta = {'level':'Story','trees':5383,'y0':.317}
        for edit in (True,False):
            line = display.command(*args, temporal=True, editor=edit, tsr=True, story_meta=meta)
            for value in ('Map='+story.MAP,'Trees=5383','TerrainMinimum=0.317'):
                self.assertIn(value, line)
            for key, value in (('NeedleSaturation','0.50'), ('Snow','0.82'), ('Fill','0.90'), ('Exposure','0.89')):
                setting = '[SystemSettings]:wlg.Forest.'+key+'='
                self.assertEqual(line.count(setting), 1)
                self.assertIn(setting+value, line)
            self.assertNotIn('r.Exposure', line)
            self.assertNotIn('r.EyeAdaptation', line)
            original = (*args[:2], display.MAP+'BlueHour', *args[3:])
            before = display.command(*original, temporal=True, editor=edit, tsr=True)
            self.assertNotIn('TerrainMinimum', before)
            self.assertNotIn('wlg.Forest.', before)
        raster = display.command(*args[:3], None, *args[4:], temporal=True, editor=True, tsr=True)
        self.assertNotIn('wlg.Forest.', raster)
        with self.assertRaisesRegex(ValueError, 'карта NVIDIA'):
            display.command(*args, temporal=True, editor=True, tsr=True, story_meta={**meta,'trees':0})

    def test_no_export_for_nanite_and_environment_restored_after_failure(self):
        raw = self.project/'Scenes/Source/WLG.nvforest'
        raw.parent.mkdir(parents=True)
        raw.with_name('WLG-Bridge.json').write_text(json.dumps({'budget':16}))
        def fail(root,budget):
            self.assertEqual(budget,16)
            self.assertEqual(os.environ['WLG_MAP'],'Story')
            raise ValueError('cancelled')
        with patch.object(story,'install'), patch.dict(os.environ,WLG_MAP='Ridge'), \
                patch.object(n.scene_patch,'export',side_effect=fail):
            self.assertEqual(story.activate(n,self.project,raw,raster=True),(story.MAP,raw,None))
            with self.assertRaisesRegex(ValueError, 'cancelled'):
                story.activate(n,self.project,raw)
            self.assertEqual(os.environ['WLG_MAP'],'Ridge')


if __name__ == '__main__':
    unittest.main()
