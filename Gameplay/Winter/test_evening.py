"""Final loft montage, optional music transitions and hand-off to play."""
from pathlib import Path
import re
import runpy
import shutil
import unittest

HERE = Path(__file__).resolve().parent
HOLIDAY = (HERE / "WLGHoliday.h").read_text(encoding="utf-8")


class Evening(unittest.TestCase):
    def test_roll_and_titles_fit(self):
        manifest = runpy.run_path(str(HERE.parents[1] / "Setup/RTX/Temporal/temporal_patch.py"))
        self.assertTrue({"WLGTea.h", "WLGPets.h", "WLGLastLook.h", "WLGHoliday.h"}
                        <= set(manifest["WINTER_HEADERS"]))
        close, black, end = map(float, re.search(
            r"Close=([\d.]+), Black=([\d.]+), End=([\d.]+)", HOLIDAY).groups())
        self.assertGreater(black - close, 1.5)
        stops = [float(t) for t in re.search(r"Stops\[\]=\{([^}]+)", HOLIDAY)[1].split(",")]
        self.assertGreater(stops[0], black)
        self.assertLess(stops[-1], end)
        cards = HOLIDAY.split("Lines[][4]=", 1)[1].split("};", 1)[0]
        groups = re.findall(r"\{([^{}]+)\}", cards)
        self.assertEqual(len(groups), len(stops) - 1)
        for group, a, b in zip(groups, stops, stops[1:]):
            text = " ".join(re.findall(r'TEXT\("([^"]+)"\)', group))
            self.assertGreater(b - a - .7, len(text) / 17., text)
        self.assertIn("С Новым годом!!!", groups[-1])
        words = (HERE / "WLGWords.h").read_text(encoding="utf-8")
        self.assertIn('FinaleSignature[]=TEXT("Ваш DRDR_BANR")', words)
        self.assertIn("WLGStream::RawText(C,WLGWords::FinaleSignature", HOLIDAY)

    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
    def test_optional_stems(self):
        # Exercise the actual transition code without a sound device or assets.
        code = HOLIDAY[HOLIDAY.index("    void Tick("):HOLIDAY.index("    static void Shade(")]
        timing = re.search(r"static constexpr double Close=[^;]+;", HOLIDAY)[0]
        run_cpp = runpy.run_path(str(HERE / "test_hands.py"))["run_cpp"]
        run_cpp(r"""
#include <cassert>
#include <initializer_list>
#define TEXT(x) x
struct Clip {
    bool paused=false;
    int stops=0, fades=0;
    float gain=.29f;
    void SetPaused(bool v) { paused=v; }
    void Stop() { ++stops; }
    void AdjustVolume(float,float v) { gain=v; }
    void FadeOut(float,float v) { ++fades; gain=v; }
};
struct Handle {
    Clip* p=nullptr;
    Handle(Clip* c=nullptr):p(c) {}
    Clip* operator->() { return p; }
    bool IsValid() const { return p!=nullptr; }
    void Reset() { p=nullptr; }
};
struct Music {
    TIMING
    Handle Room,Bells,Scene;
    bool Paused=false;
    Clip* second=nullptr;
    int hits=0;
    double when=0.;
    Clip* Play(const char*,float,float gain,float start) {
        ++hits; when=Black+start;
        if(second) second->gain=gain;
        return second;
    }
    METHODS
};
int main(){
    for (double hz : {5.,24.,30.,59.94,144.}) for(int set=0;set<4;++set){
        Clip a,b;
        Music m;
        if(set&1) m.Room=&a;
        if(set&2) m.second=&b;
        for(int i=1;i<=59*hz;++i) {
            double t=i/hz;
            m.Tick((i-1)/hz,t);
            if(t<26.) assert(!m.hits);
            if(t>28. && t<55.) {
                assert(m.hits==1 && m.when>=26. && m.when<=26.+1./hz+.001);
                if(set&1) assert(a.gain==((set&2)?0.f:1.f));
                if(set&2) assert(b.gain==1.f);
                m.Pause(true);
                if(set&2) assert(b.paused);
                m.Pause(false);
                assert(!a.paused && !b.paused);
            }
        }
        m.Stop(); m.Stop();
        assert(m.hits==1 && !m.Bells.IsValid() && !m.Room.IsValid());
        if(set&1) assert(a.stops==1 && a.gain==0);
        if(set&2) assert(b.stops==1 && b.fades==1 && b.gain==0);
    }
}
""".replace("TIMING", timing).replace("METHODS", code))


if __name__ == "__main__":
    unittest.main()
