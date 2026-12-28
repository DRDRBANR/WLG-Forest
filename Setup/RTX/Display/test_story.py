"""Offline Story integration checks with the actual saved UE packages."""
import json
import os
from pathlib import Path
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
        self.assertEqual(len([s for s in names if '/Sequences/LS_' in s]), 19)
        models = [Path(s).stem for s in names if '/StaticMeshes/SM_WLG_' in s]
        # Older packages build the articulated door from the same material
        # slots in PIE. A later rebake must include both pieces together.
        self.assertTrue({'SM_WLG_Portal','SM_WLG_Hearth','SM_WLG_Dryer','SM_WLG_Cat'} <= set(models))
        parts = {'SM_WLG_PortalFrame', 'SM_WLG_PortalLeaf'}
        self.assertIn(len(parts.intersection(models)), (0, 2))
        self.assertEqual(len(set(models) - parts), 62)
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
