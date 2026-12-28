"""Exercise the mill's actual PCM synthesis without a sound device."""
from pathlib import Path
import runpy
import shutil
import unittest

HERE = Path(__file__).resolve().parent


class PickAudioTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
    def test_voice_and_tool_headroom(self):
        foley = (HERE / "WLGFoley.h").read_text(encoding="utf-8")
        picks = (HERE / "WLGPickAudio.h").read_text(encoding="utf-8")
        source = foley[foley.index("#include <algorithm>"):foley.index("class FWLGFoley")]
        source += "using int16=std::int16_t;\n"
        source += picks[picks.index("namespace WLGPickDSP"):picks.index("class FWLGPickAudio")]
        source += r"""
#include <cassert>
#include <vector>
using namespace WLGPickDSP;
int check(const std::vector<int16>& pcm, int low) {
    assert(!pcm.front() && !pcm.back());
    int peak=0;
    double sum=0;
    for (int x : pcm) {
        peak=std::max(peak,std::abs(x));
        sum+=double(x)*x;
    }
    double rms=std::sqrt(sum/pcm.size());
    assert(rms>low && rms<3200);
    return peak;
}
int main() {
    int voice=0, tool=0;
    for (int n=0;n<4;++n) {
        assert(Calls[n].Ms>=800 && Calls[n].Ms<=1300);
        std::vector<int16> pcm(Calls[n].Ms*SamplesPerMs);
        Protest(pcm.data(),n);
        voice=std::max(voice,check(pcm,1400));
        int end=0;
        for (auto beat : Calls[n].Beats) {
            if (!beat.End) break;
            assert(end<=beat.Start && beat.Start<beat.End && beat.End<Calls[n].Ms);
            assert(!pcm.at(beat.Start*SamplesPerMs) && !pcm.at(beat.End*SamplesPerMs));
            end=beat.End;
        }
        std::vector<int16> effect(DurationMs[n]*SamplesPerMs), prev;
        for (int take=0;take<11;++take) {
            Action(effect.data(),int(effect.size()),EAction(n),take);
            tool=std::max(tool,check(effect,500));
            assert(prev!=effect);
            prev=effect;
        }
    }
    // At most one tool and one voice can overlap. Reserve 6 dB for ambience.
    assert(voice+tool<16384);
}
"""
        runpy.run_path(str(HERE / "test_hands.py"))["run_cpp"](source)


if __name__ == "__main__":
    unittest.main()
