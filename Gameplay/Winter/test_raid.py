"""Replay the clock used for the mill alarm and the handoff to Whiteout."""
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


class TestRaid(unittest.TestCase):
    def test_gate_to_storm(self):
        compile_cpp = runpy.run_path(str(HERE / 'test_hunt.py'))['compile_cpp']
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'raid.cpp'
            exe = src.with_suffix('.exe')
            src.write_text(r"""
#include <cassert>
#include <initializer_list>
#include "WLGRaidBeat.h"

int main() {
    using Beat = FWLGRaidBeat;
    for (double fps : {5., 15., 30., 60., 144.}) {
        Beat b;
        assert(!b.Start(false));
        b.Tick(1.);
        assert(!b.Active() && b.Time == 0.);
        assert(b.Start(true) && b.Active());
        assert(!b.Start(true));
        b.Tick(-1.);
        assert(b.Time == 0.);
        double distance = 0.;
        int count = 0, captions = 0;
        while (b.Active()) {
            const auto e = b.Tick(1. / fps);
            const bool events[] = {e.Timber, e.Rack, e.OrangeA, e.OrangeB,
                                   e.Fly, e.Land, e.Place, e.Storm};
            const double times[] = {6.15, 7.87, 14.84, 15.23, 16.05, 20.95, 21.52, 23.};
            for (int i=0; i<8; ++i) {
                if (!events[i]) continue;
                assert(count == i);
                ++count;
                assert(b.Time >= times[i]-1.e-6 && b.Time <= times[i]+.10001);
            }
            assert(b.Time < 23.11);
            if (b.Caption() >= 0) captions |= 1 << b.Caption();
            assert(b.Distance() >= distance && b.Distance() <= 1.);
            assert(b.Rise() >= 0. && b.Rise() <= 1.);
            if (b.Time < Beat::Takeoff) assert(b.Distance() == 0. && b.Rise() == 0.);
            if (b.Time >= Beat::Impact) assert(b.Distance() == 1. && b.Rise() == 0.);
            distance=b.Distance();
        }
        assert(count == 8 && captions == 15);
        assert(!b.Start(true) && !b.Tick(.1).Storm);
    }
}
""", encoding='utf8')
            compile_cpp(src, exe)
            subprocess.run([exe], cwd=tmp, check=True, timeout=15)


if __name__ == '__main__':
    unittest.main()
