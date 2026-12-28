"""Portable checks for the same atlas and cadence code used by the UE bridge."""
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
HEADER = HERE / 'WLGFootprints.h'


class PrintTest(unittest.TestCase):
    def test_atlas(self):
        module = runpy.run_path(str(HERE/'build_prints.py'))
        size = module['RES']
        base, normal = module['atlas']()
        self.assertEqual(len(normal), 4*size*size)
        self.assertEqual(len(base), len(normal))
        # RGBA coverage is bounded to the boot and its narrow crumb halo.
        # Leave space for bilinear filtering between the two soles.
        def sample(x, y, channel):
            return base[(size*y+x)*4+channel]
        for x in range(size):
            for y in (0,1,size//2-1,size//2,size-1):
                self.assertEqual(sample(x,y,3),0)
        for y in range(size):
            for x in (0,1,size-1):
                self.assertEqual(sample(x,y,3),0)
        self.assertLess(min(normal[2::4]), 86)
        self.assertGreater(max(normal[1::4]), 169)
        self.assertGreater(min(normal[0::4]), 127)
        # One toe bulges inward on each side. The two boots have independent
        # edge noise; their silhouettes mirror one another to within a pixel.
        middle = size//2
        means=[]
        for start in (0,middle):
            ys=[y for x in range(208,220) for y in range(middle) if sample(x,y+start,3)>170]
            means.append(sum(ys)/len(ys))
        self.assertGreater(means[0]-means[1], 6.)
        self.assertAlmostEqual(sum(means),middle-1,delta=1.)
        # Enough modulation for tread bars across flat, lit areas of the sole.
        line=[sample(x,middle//2+12,1) for x in range(111,211)]
        self.assertGreater(max(line)-min(line),20)
        self.assertGreater(sum(abs(x-y)>13 for x,y in zip(line,line[1:])),6)

    @unittest.skipUnless(shutil.which('clang++'), 'requires clang++')
    def test_stride_and_snow_cover(self):
        h = HEADER.read_text(encoding='utf-8')
        core = h[h.index('    static double Accumulation'):h.index('    static FLinearColor Color')]
        source = r'''
#include <algorithm>
#include <cassert>
#include <cmath>
using int32 = int;
namespace FMath {
    template<typename T> T Clamp(T x,T a,T b){return std::clamp(x,a,b);}
    auto Max(auto a, auto b){return std::max(a,b);}
    auto Abs(auto x){return std::abs(x);}
    int RoundToInt32(double x){return int(std::round(x));}
}
''' + (HERE/'WLGGait.h').read_text(encoding='utf-8').replace('#pragma once','') + next(x for x in h.splitlines() if 'int32 Levels =' in x) + core + r'''
int main(){
    for (const int fps : {12,20,30,60,144}) {
        for (const double speed : {155.,300.,380.}) {
            double phase = .5;
            int count = 0;
            const double stride = speed==155.?64.:(speed==300.?87.:109.);
            for (int i=0;i<60*fps;++i){
                const double t=StepFraction(phase, speed/fps, 0., 1.f/fps);
                if (t<0) continue;
                assert(t<=1.);
                assert(std::abs((i+t)*speed/fps-(count+.5)*stride)<.01);
                ++count;
            }
            assert(count==int(std::round(60.*speed/stride)));
        }
        for(const int seconds : {12,120}){
            double age=0;
            int previous=Levels;
            for (int i=0;i<(seconds+1)*fps;++i){
                age+=Accumulation(1.f/fps,seconds==12?1.f:0.f);
                int opacity=Level(age);
                assert(opacity<=previous && opacity>=0);
                if (i<(seconds-1)*fps) assert(opacity>0);
                previous=opacity;
            }
            assert(previous==0);
        }
    }
    double phase=.98;
    assert(StepFraction(phase,3400,0.,.03f)<0 && phase==.5); // R or a portal
    assert(StepFraction(phase,1.,90.,.03f)<0 && phase==.5); // a drop
    assert(StepFraction(phase,0.,0.,.03f)<0 && phase==.5); // look around
    assert(Level(Accumulation(60,0)+Accumulation(6,1))==0);
    assert(Level(Accumulation(6,1))>0); // younger tracks are still readable
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp)/'step'
            subprocess.run(['clang++','-std=c++20','-x','c++','-','-o',binary],
                           input=source,text=True,check=True)
            subprocess.run([binary],check=True)

    @unittest.skipUnless(os.environ.get('WLG_UE_SOURCE') and os.environ.get('WLG_UE_SYNTAX_RSP')
                         and shutil.which('clang++'), 'requires UE headers and compile response file')
    def test_native_syntax(self):
        engine = Path(os.environ['WLG_UE_SOURCE']).resolve()
        rsp = Path(os.environ['WLG_UE_SYNTAX_RSP']).resolve(strict=True)
        subprocess.run(['clang++','-fsyntax-only','@'+str(rsp),'-Werror=c++11-narrowing','-x','c++','-'],
                       input='#include "'+str(HEADER)+'"\n',text=True,check=True,
                       cwd=engine/'Source' if (engine/'Source').is_dir() else engine)


if __name__ == '__main__':
    unittest.main()
