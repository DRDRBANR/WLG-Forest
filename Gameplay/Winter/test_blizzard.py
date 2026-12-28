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

        a.Arm(true);
        for (int i=0;i<5*hz;++i) assert(!a.Press(dt,true));
        assert(a.Charge==0.);
        assert(!a.Press(dt,false));
        assert(!a.Press(dt,true));
        for (int i=0;i<.33*hz;++i) assert(!a.Press(dt,true));
        assert(a.Charge==1.);
        for (int i=0;i<hz*3;++i) assert(!a.Press(dt,false));
        assert(a.Charge==0.);
        for (int i=1;i<=12;++i) {
            assert(a.Press(dt,true)==(i==12));
            if (i<12) assert(!a.Press(dt,false));
        }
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
