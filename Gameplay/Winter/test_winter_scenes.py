"""Checks for the two in-world music cues and the updated pointing shots."""
from array import array
import math
from pathlib import Path
import re
import sys
import unittest
import wave

HERE = Path(__file__).resolve().parent
AUDIO = HERE.parents[1] / 'Design/Exports'


def pcm(scene, name):
    with wave.open(str(AUDIO / ('LS_' + scene) / 'Audio' / (name + '.wav')), 'rb') as wave_file:
        assert wave_file.getsampwidth() == 2 and wave_file.getframerate() == 48000
        samples = array('h', wave_file.readframes(wave_file.getnframes()))
        if sys.byteorder != 'little':
            samples.byteswap()
        return samples, wave_file.getnframes() / 48000


def rms(samples):
    return math.sqrt(sum(x * x for x in samples[::23]) / len(samples[::23]))


class WinterSceneTest(unittest.TestCase):
    def test_quiet_music_on_hinge_only(self):
        src = (HERE / 'WLGJuiceScene.h').read_text('utf-8')
        name = 'MX_Juice_Appearance'
        self.assertEqual(src.count(name), 1)
        self.assertIn(f'TEXT("{name}"),WLGSoundMix::Music);', src.split('if (Event.Open)')[1].split('if (Event.Line')[0])
        self.assertIn('EndCue();', src)
        cue, duration = pcm('StreamHouse', name)
        voice, _ = pcm('StreamHouse', 'VO_44_Juice_Busy')
        self.assertTrue(12 < duration < 15.1)
        self.assertLess(rms(cue), rms(voice) * .34)
        self.assertLessEqual(max(map(abs, cue[-200:])), 1)  # PCM16 rounding

    def test_reunion_loop(self):
        scene = (HERE / 'WLGWinter.h').read_text('utf-8')
        self.assertTrue(scene.index('if (!Blizzard.Join') < scene.index('Blizzard.Reunite(World)') < scene.index('Phase=EPhase::Panorama;'))
        src = (HERE / 'WLGStormWalk.h').read_text('utf-8')
        shelter = float(re.search(r'Shelter=([.0-9]+)f', src)[1])
        music = float(re.search(r'MX_Reunion".*Music,true,nullptr,([.0-9]+)f', src)[1])
        self.assertAlmostEqual(music, .243*.90)
        wind, _ = pcm('Blizzard','FX_Wind_01')
        song, duration = pcm('Blizzard','MX_Reunion')
        self.assertGreater(duration, 46)
        self.assertLess(rms(wind)*shelter, .12*rms(song)*music)
        self.assertLess(max(map(abs, song[:48]+song[-48:])), 4)

    def test_world_targets(self):
        story = (HERE / 'WLGWinter.h').read_text('utf-8')
        gate = (HERE / 'WLGMill.h').read_text('utf-8')
        lens = (HERE / 'WLGTrailShot.h').read_text('utf-8')
        self.assertIn('Mill.AtThreshold()', story)
        self.assertIn('Mill.LockPoint() : Mill.DoorPoint()', story)
        self.assertIn('Here.X<=813.', gate)
        self.assertIn('FMath::Abs(Here.Y)<=191.', gate)
        self.assertIn('if (Mode==EKind::Seat)', lens)
        self.assertIn('if (!Seated() && PC->GetPawn()==Pawn)', lens)
        self.assertNotIn('const bool Detail=', lens)
        self.assertIn('ProjectWorldLocationToScreen', story)
        self.assertIn('286.,-73.,110.', gate)
        self.assertIn('286.,-73.,110.', lens)
