"""Replay skipping and title input without starting a second instance of Unreal."""
import re
import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


class StoryUpdate(unittest.TestCase):
    def test_release_tv_manifest(self):
        import hashlib
        import json
        root = HERE.parents[1]
        tv = root / 'Design/Exports/LS_Apartment/TV'
        manifest = json.loads((tv / 'channels.json').read_text('utf-8'))
        self.assertEqual(len(manifest), 5)
        self.assertEqual({p.name for p in tv.glob('*.mp4')}, {c['name'] for c in manifest})
        for i,channel in enumerate(manifest, 1):
            self.assertEqual(channel['channel'], i)
            name = f"{i:02} {channel['title']} — {channel['author']}.mp4"
            self.assertEqual(channel['name'], name)
            digest = hashlib.sha256()
            with (tv / name).open('rb') as clip:
                self.assertEqual(clip.read(8)[4:], b'ftyp')
                clip.seek(0)
                for chunk in iter(lambda: clip.read(1024 * 1024), b''):
                    digest.update(chunk)
            self.assertEqual(digest.hexdigest(), channel['sha256'])
        ini = (root / 'Setup/Windows/Contest/Config/DefaultGame.ini').read_text('utf-8')
        version = re.search(r'^ProjectVersion=(\S+)', ini, re.M).group(1)
        self.assertIn(f'Version=TEXT("{version}")', (HERE / 'WLGMenu.h').read_text('utf-8'))

    def test_title_and_packaged_art(self):
        root = HERE.parents[1]
        title = 'За дровами с огоньком'
        menu = (HERE / 'WLGMenu.h').read_text(encoding='utf-8')
        self.assertIn(f'GameTitle=TEXT("{title}")', menu)
        for path in ('README.md', 'Route.svg', 'Tools/map.py', 'Unreal/Config/DefaultGame.ini',
                     'Setup/Windows/Contest/Config/DefaultGame.ini'):
            self.assertIn(title.casefold(), (root / path).read_text(encoding='utf-8').casefold(), path)
        package = (root / 'Setup/Windows/Contest/package_player.py').read_text(encoding='utf-8')
        self.assertNotIn("t.me/", menu)
        self.assertNotIn("Telegram", menu)
        for filename in ('Title.png', 'TitleRoom.png', 'TitleLeaf.png', 'Logo.png', 'GitHub.png'):
            self.assertIn(filename, menu)
            self.assertIn('LS_Apartment/Art/' + filename, package)
            with (root / 'Design/Exports/LS_Apartment/Art' / filename).open('rb') as image:
                header = image.read(26)
            self.assertEqual(header[:8], b'\x89PNG\r\n\x1a\n')
            if filename == 'Logo.png':
                self.assertEqual(header[25], 6)  # RGBA
                width, height = (int.from_bytes(header[i:i+4], 'big') for i in (16, 20))
                self.assertLess(41 + 620 * height / width, 385 - 57 * .46)

    def test_skip_preserves_actions_and_title_hitboxes(self):
        menu = (HERE / "WLGMenu.h").read_text(encoding="utf-8")
        layout = menu[menu.index("    struct FTitleLayout"):menu.index("    void ReadCard()")]
        links = menu[menu.index("    static const TCHAR* Link("):menu.index("    struct FTitleLayout")]
        finale = (HERE / "WLGHomeFinale.h").read_text(encoding="utf-8")
        lines = finale[finale.index("    static constexpr double Ducks="):finale.index("    bool Speaking()")]
        view = (HERE / "WLGPickView.h").read_text(encoding="utf-8")
        extent = view[view.index("    static constexpr double HalfWidth"):view.index("    static double Scale(")]
        hit = view[view.index("    static V ButtonCenter"):view.index("    static void Draw(UCanvas")]
        program = """
#include "WLGPrologue.h"
#include "WLGKnock.h"
#include "WLGRaidBeat.h"
#include <cassert>
#include <algorithm>
#include <cmath>
#include <string>
using TCHAR=char;
#define TEXT(x) x
struct V {
    double X,Y;
    V operator*(V v) const {return {X*v.X,Y*v.Y};}
    V operator-(V v) const {return {X-v.X,Y-v.Y};}
};
namespace FMath {
double Abs(double x){return std::abs(x);}
double Min(double x,double y){return std::min(x,y);}
}
""" + layout + links + lines + extent + hit + """
int main() {
    assert(!Link(3) && !Link(6));
    assert(!Link(5));
    assert(std::string(Link(4))=="https://github.com/DRDRBANR/WLG-Forest");
    for (double t : {.51,.52,.63,.64,3.119,3.12,3.209,3.21,6.15,6.229,6.23,8.759,8.76}) {
        int i=LineAt(t);
        if (i<0) assert(NextLine(t)==t);
        else assert(LineAt(NextLine(t))==(i==2 ? -1 : i+1));
    }
    for (double width : {800., 1280., 1920., 3440.}) {
        for (double height : {600., 720., 1080., 1440.}) {
            FTitleLayout l(width,height);
            V size{width,height};
            V button=ButtonCenter(size);
            double right=button.X+HalfWidth*FMath::Min(width/1020.,height/760.);
            assert(OverButton(size,{(right-1)/width,button.Y/height}));
            assert(!OverButton(size,{(right+1)/width,button.Y/height}));
            assert(l.Hit(l.Right-204*l.K,l.Bottom)==-1);
            assert(l.Hit(l.Right-63*l.K,l.Bottom)==4);
            assert(l.Hit(l.Right-130*l.K,l.Bottom)==-1);
            assert(l.Hit(l.Right-137*l.K,l.Bottom-33*l.K)==-1);
            for (int i=0;i<4;i++) {
                double y=l.Y+l.Step*i;
                assert(y+l.Step*.46<height);
                assert(l.Hit(l.X+100*l.K,y)==i);
                assert(l.Hit(l.X,y+l.Step*.5)==-1);
                assert(l.Hit(width-1,y)==-1);
            }
        }
    }
    for (double dt : {1./24,1./60,1./144}) {
        FWLGPrologue p;
        using B=FWLGPrologue::EBeat;
        using L=FWLGPrologue::ELine;
        p.To(B::Warm); p.T=.65f;
        p.Advance(); p.Tick(dt,{});
        assert(p.Beat==B::Warm && p.T<.70f && p.Line()==L::None);
        for(int i=0;i<1.5/dt && p.Beat==B::Warm;i++) p.Tick(dt,{});
        assert(p.Beat==B::Basket && !p.Hold());
        p.To(B::Splinter); p.T=p.LogsAt;
        p.Advance(); p.Tick(dt,{});
        assert(p.Beat==B::Splinter && p.T<p.LogsAt+.05f && p.Line()==L::None);
        for(int i=0;i<2/dt && p.Beat==B::Splinter;i++) p.Tick(dt,{});
        assert(p.Beat==B::Desk && p.T==0 && p.Hold());
        p.To(B::Broadcast); p.T=p.WarnAt;
        for(L expected:{L::Bots,L::Funny,L::Bye,L::None}) {
            p.Advance(); p.Tick(dt,{});
            assert(p.Answer && p.Line()==expected);
        }
        assert(p.PlayingShot() && p.T<p.WarnAt+.2f);
        for(int i=0;i<7/dt && p.PlayingShot();i++) p.Tick(dt,{});
        assert(p.Beat==B::Radio && !p.HasRadio);
        p.Advance(); p.Tick(dt,{true,true,false});
        assert(p.HasRadio && p.Beat==B::Door);
        p.To(B::Meeting);
        for(int i=0;i<7;i++){ p.Advance(); p.Tick(dt,{}); }
        assert(p.Beat==B::Meeting && p.ClearingTime()<.32f && p.Line()==L::None);
        for(int i=0;i<13/dt;i++) p.Tick(dt,{});
        assert(!p.Active());
        FWLGKnock k;
        k.Hits=3; k.Time=0;
        int keys=0, lines=0;
        for(int i=0;i<16/dt;i++) {
            auto f=k.Tick(dt,true,true,false,false,k.Caption()>=0);
            keys+=f.Keys; lines+=f.Line>=0;
        }
        assert(k.Done && k.Given && keys==1 && lines==4);
        FWLGRaidBeat r;
        assert(r.Start(true));
        int events[8]={};
        for(int i=0;i<24/dt;i++) {
            auto f=r.Tick(dt,r.Caption()>=0);
            int j=0;
            for (bool b : {f.Timber,f.Rack,f.OrangeA,f.OrangeB,f.Fly,f.Land,f.Place,f.Storm})
                events[j++]+=b;
        }
        for(int count:events) assert(count==1);
    }
}
"""
        compile_cpp = runpy.run_path(str(HERE / "test_hunt.py"))["compile_cpp"]
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp) / "update.cpp", Path(tmp) / "update.exe"
            src.write_text(program, encoding="utf-8")
            compile_cpp(src, exe)
            subprocess.run([exe], check=True)

    def test_bar_walking_lane(self):
        src = (HERE / "WLGLoft.h").read_text(encoding="utf-8")
        obstacles = []
        for pos, size in re.findall(r"Solid\(\{([0-9.,]+)\},\{([0-9.,]+)\}", src):
            h, v, _ = map(float, pos.split(","))
            w, d, _ = map(float, size.split(","))
            obstacles.append((h, v, w / 2, d / 2))
        self.assertGreaterEqual(len(obstacles), 15)
        # From in front of the island, round the stove, enter the bar and return.
        route = [(250, 547), (207, 625), (192, 775), (171, 804), (171, 857), (108, 857)]
        for (x, y), (a, b) in zip(route, route[1:]):
            for n in range(101):
                u, v = x + (a-x)*n/100, y + (b-y)*n/100
                for cx, cy, w, d in obstacles:
                    distance = max(0, abs(u-cx)-w)**2 + max(0, abs(v-cy)-d)**2
                    self.assertGreater(distance, 32**2, (u, v, cx, cy))
