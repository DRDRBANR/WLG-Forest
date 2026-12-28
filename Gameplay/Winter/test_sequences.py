"""Offline geometry checks for the exact keys sent to Sequencer."""
import math
from pathlib import Path
import runpy
import unittest

HERE = Path(__file__).resolve().parent
S = runpy.run_path(str(HERE/'build_sequences.py'))
STORY = runpy.run_path(str(HERE/'build_story.py'))


class SequenceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = STORY['layout']()
        cls.scenes = S['plan'](cls.doc)

    def test_cues_and_cuts(self):
        self.assertEqual(list(self.scenes), [event for _, event, _, _ in STORY['CUES']])
        numbers = {name: index for index, name, _, _ in STORY['CUES']}
        self.assertEqual(list(numbers.values()), [*range(1,9), *range(11,20)])
        self.assertEqual((numbers['StreamHouse'],numbers['Raid'],numbers['Finale']), (8,11,19))
        self.assertTrue({'Cards','Flipendo'}.isdisjoint(self.scenes))
        self.assertEqual(S['CUT']*2, 6*S['FPS'])
        for event, shots in self.scenes.items():
            self.assertEqual(len(shots), 2)
            for i, shot in enumerate(shots):
                start = i*S['CUT']
                samples = list(S['keys'](shot, start))
                times = [frame for frame, _ in samples]
                self.assertEqual(times, sorted(set(times)))
                self.assertEqual((times[0], times[-1]), (start, start+S['CUT']-1))
                self.assertGreaterEqual(len(samples), 3)
                for (_, a), (_, b) in zip(samples, samples[1:]):
                    self.assertGreater(math.dist(a[:3], b[:3]), .1, event)
                    self.assertLess(abs(a[5]-b[5]), 30, event)

    def test_angles_and_rooms(self):
        rooms = {'Apartment': 0, 'Finale': 0}
        for event, shots in self.scenes.items():
            for shot in shots:
                for (_, values), (eye, aim) in zip(S['keys'](shot, 0), shot[1]):
                    self.assertEqual(values[:3], tuple(c*100 for c in eye))
                    length = math.dist(eye, aim)
                    self.assertGreater(length, .28 if event == "Lost" else .5)
                    pitch, yaw = map(math.radians, values[4:])
                    direction = (math.cos(pitch)*math.cos(yaw),
                                 math.cos(pitch)*math.sin(yaw), math.sin(pitch))
                    self.assertLess(math.dist(direction, [(v-u)/length for u, v in zip(eye, aim)]), 1e-6)
                    if event in rooms:
                        self.assertLess(max(abs(eye[0]-rooms[event]), abs(eye[1])), 3.8)
                        self.assertTrue(-59.8 < eye[2] < -57)
                    else:
                        self.assertGreater(eye[2], 0)

    def test_closeups_match_staged_props(self):
        plan = runpy.run_path(str(HERE/'build_props.py'))['plan']
        props = {(item.stage, item.name): item.origin.p for item in plan(self.doc)[0]}
        for event, mesh, z in [('Chatters', 'Ember1001', .012), ('SouthRidge', 'Ember1001', 0),
                               ('Jar', 'Jar', .09),
                               ('Raid', 'Orange', .11), ('Radio', 'Radio', .12)]:
            # The first camera of Raid pans up from the orange to the sawmill.
            shot = self.scenes[event][0 if event == 'Raid' else 1]
            aim = shot[1][0][1]
            center = S['above'](props[event, mesh], z)
            self.assertLess(math.dist(aim, center), .04, event)
        wall = self.doc['waypoints']['raid']['p'][1]+.44
        for _, poses in self.scenes['Raid']:
            self.assertTrue(all(eye[1] < wall-.15 for eye, _ in poses))

    def test_whiteout_and_first_violet(self):
        for event in ('Lost', 'Radio'):
            for _, poses in self.scenes[event]:
                for eye, aim in poses:
                    self.assertLess(math.dist(eye, aim), .85)
        radio = self.doc['props']['radio']['p']
        for _, poses in self.scenes['Lights']:
            for eye, aim in poses:
                self.assertLess(math.dist(eye, radio), 5.)
        self.assertLess(math.dist(self.scenes['Lights'][0][1][0][1],
                                  S['above'](radio, .964)), .03)

    def test_trees_clear_sightlines(self):
        obstacles = [o['p'] for o in self.doc['objects']
                     if any(s in o['mesh'] for s in ('Fir', 'Pine', 'Boulder', 'Marker', 'D_Waypost'))]
        for event, shots in self.scenes.items():
            for _, poses in shots:
                for eye, aim in poses:
                    if eye[2] < 0:
                        continue
                    x, y = eye[:2]
                    dx, dy = aim[0]-x, aim[1]-y
                    for a, b, _ in obstacles:
                        if abs(a-x) > abs(dx)+2 or abs(b-y) > abs(dy)+2:
                            continue
                        t = max(0, min(((a-x)*dx+(b-y)*dy)/(dx**2+dy**2), 1))
                        self.assertGreater(math.hypot((a-x)-t*dx, (b-y)-t*dy), 1.5, event)


if __name__ == '__main__':
    unittest.main()
