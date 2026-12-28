"""Replay the actual snow walk and cooperative input at several frame rates."""
from pathlib import Path
import os
import runpy
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
PROGRAM = r"""
#include <cassert>
#include <cmath>
#include <initializer_list>
#include "WLGBlizzard.h"

int main() {
    for (double hz : {5.,12.,24.,30.,60.,90.,144.,240.}) {
        const double dt=1./hz;
        FWLGBlizzard a;
        for (int i=0; i<hz*120.; ++i) assert(!a.Walk(dt,0.,false));
        assert(a.Walking==0.);
        assert(!a.Walk(dt,5000.,false));
        while (!a.Walk(dt,dt*102.,false)) assert(a.Walking<100.);
        assert(a.Walking>=78. && a.Walking<78.+1.1*dt);

        FWLGBlizzard b;
        while (!b.Walk(dt,dt*149.,true)) assert(b.Walking<75.);
        assert(b.Walking>=60. && b.Walking<60.+1.1*dt);

        // Input inherited from the walk and keyboard repeat are not taps.
        a.Arm(true);
        for (int i=0;i<8*hz;++i) assert(!a.Press(dt,true));
        assert(a.Attempts==0 && a.Cold==0. && a.Frost()==0.);
        assert(!a.Press(dt,false));
        for (int i=0;i<9*hz;++i) assert(!a.Press(dt,true));
        assert(a.Attempts==1 && a.Assist==0. && a.Broken==0.);

        // A burst before contact cannot bank the joint presses. The first
        // movements are easy, frost grows over several seconds, then the
        // trapped key holds long enough for the helpers to arrive.
        a.Arm(false);
        assert(a.Walking>=78. && a.Age==0. && a.Frost()==0.);
        bool growing=false;
        double best=0.;
        for (int frame=0; a.Assist==0.; ++frame) {
            assert(a.Age<9.);
            const double last=a.Frost();
            assert(!a.Press(dt,frame%2==0));
            assert(a.Frost()>=last && a.Frost()<=1.);
            if (a.Cold<1.) assert(a.Frost()==0.);
            if (a.Charge>best) best=a.Charge;
            if (a.Cold>2. && a.Frost()>.1 && a.Frost()<.9) growing=true;
            assert(a.Joint==0. && a.Strain==0. && a.Broken==0.);
        }
        assert(growing && a.Cold>=5. && a.Frost()>.99);
        assert(best>=.6*a.Taps && best<a.Taps && a.Charge<best*.6);
        // Keep E down through the approach, then wait at full frost.
        for (int i=0;i<10*hz;++i) {
            assert(!a.Press(dt,true));
            assert(a.Joint==0. && a.Strain==0. && a.Broken==0.);
        }
        assert(a.Assist>=a.Reach && a.Frost()>.99);
        assert(!a.Press(dt,false));

        // Very fast input can fill the meter before the cracks have spread.
        // Waiting for that animation with E held must never finish the QTE.
        if (hz>=144.) {
            FWLGBlizzard rush=a;
            for (int i=0; rush.Joint<rush.JointTaps; ++i) {
                assert(i<2*rush.JointTaps);
                assert(!rush.Press(dt,i%2==0));
            }
            assert(rush.Broken==0. && rush.Strain<rush.Heave);
            for (int i=0;i<5*hz;++i) assert(!rush.Press(dt,true));
            assert(rush.Joint==0. && rush.Frost()>.99 && rush.Broken==0.);
        }

        // Stop on each cracked but unbroken state. Neither releasing E nor
        // keeping it down may produce the last press. The helpers stay.
        FWLGBlizzard resumed;
        const int beat=int(std::ceil(.12*hz));
        auto finish=[&](FWLGBlizzard& q, bool pause) {
            const double start=q.Age;
            int presses=0;
            bool cracked=false;
            for (int f=0; q.Broken==0.; ++f) {
                assert(q.Age-start<12.);
                const bool edge=f%(2*beat)==0;
                if (edge) ++presses;
                assert(!q.Press(dt,f%(2*beat)<beat));
                assert(q.Assist>=q.Reach);
                if (q.Broken>0.) {
                    assert(edge && cracked && presses>=q.JointTaps);
                    break;
                }
                if (!edge || q.Strain<=0.) continue;
                cracked=true;
                assert(q.Joint>0. && q.Frost()<.99);
                if (!pause) continue;
                for (bool held : {true,false}) {
                    FWLGBlizzard stalled=q;
                    const int taps=stalled.Attempts;
                    bool refreezing=false;
                    for (int i=0;i<6*hz;++i) {
                        assert(!stalled.Press(dt,held));
                        assert(stalled.Attempts==taps && stalled.Broken==0.);
                        assert(stalled.Assist>=stalled.Reach);
                        if (stalled.Frost()>q.Frost()+.03 && stalled.Frost()<.99)
                            refreezing=true;
                    }
                    assert(refreezing && stalled.Joint==0. && stalled.Strain==0.);
                    assert(stalled.Frost()>.99);
                    if (!held) resumed=stalled;
                }
            }
            // The final tap triggers a visible shatter before control returns.
            while (!q.Press(dt,false)) assert(q.Age-start<15.);
            assert(q.Broken>=q.Clear);
        };
        finish(a,true);
        finish(resumed,false); // resume after refreezing, without another approach
        a.Arm(true);
        assert(!a.Press(dt,true) && a.Attempts==0 && a.Frost()==0.);
        assert(!a.Assist && !a.Joint && !a.Strain && !a.Broken);
    }
}
"""


class BlizzardTest(unittest.TestCase):
    def test_motion_and_tapping(self):
        compile_cpp = runpy.run_path(str(HERE / "test_hunt.py"))["compile_cpp"]
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "storm.cpp"
            src.write_text(PROGRAM, encoding="utf-8")
            exe = src.with_suffix(".exe" if os.name == "nt" else "")
            compile_cpp(src, exe)
            subprocess.run([exe], cwd=tmp, check=True)

    def test_finale_dependencies(self):
        import json
        import hashlib
        assets = json.loads((HERE / "StoryAssets.json").read_text(encoding="utf-8-sig"))
        group = [k for k in assets if k.startswith("WLG_Story/Cast/Irina/")]
        self.assertTrue(any(k.endswith("/SK_WLG_Irina.uasset") for k in group))
        self.assertTrue(any(k.endswith("/T_Irina_Portrait.uasset") for k in group))
        group.extend("WLG_Story/Materials/M_WLGViolet" + kind + ".uasset"
                     for kind in ("Glow", "Trail"))
        group.extend("WLG_Story/Materials/M_WLGStorm" + tint + kind + ".uasset"
                     for tint in ("Gold", "Violet") for kind in ("Glow", "Trail"))
        for key in group:
            data = (HERE.parents[1] / "Unreal/Content" / key).read_bytes()
            # A checkout with LFS smudging disabled still has the content digest.
            if data.startswith(b"version https://git-lfs.github.com/spec/v1"):
                self.assertIn(b"oid sha256:" + assets[key].encode(), data)
            else:
                self.assertEqual(hashlib.sha256(data).hexdigest(), assets[key])


if __name__ == "__main__":
    unittest.main()
