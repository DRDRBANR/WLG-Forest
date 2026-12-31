"""Run the same prologue state machine that ships in the Temporal plugin."""
import csv
import json
import runpy
import math
import re
import shutil
import unittest
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent


class EntranceTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
    def test_loft_interactions(self):
        # Exercise the actual E-key predicate with a translated apartment.
        # The second workstation and the far side of the bathroom wall
        # must not trigger the broadcast or the radio pickup.
        entrance = (HERE / 'WLGEntrance.h').read_text(encoding='utf-8')
        stream = (HERE / 'WLGStream.h').read_text(encoding='utf-8')
        desk = stream[stream.index('inline const FVector DeskBase'):stream.index('inline const FLinearColor Ink')]
        points = entrance[entrance.index('inline static const FVector FireStart'):entrance.index('FVector Anchor')]
        reach = entrance[entrance.index('bool InReach('):entrance.index('bool Seated=false, SofaPrompt=')]
        code = r"""
#include "WLGPrologue.h"
#include <cassert>
#include <cmath>
using EBeat = FWLGPrologue::EBeat;
namespace FMath { double Abs(double a) { return std::abs(a); } }
struct FVector {
    double X,Y,Z;
    FVector operator+(FVector q)const{return {X+q.X,Y+q.Y,Z+q.Z};}
    FVector operator-(FVector q)const{return {X-q.X,Y-q.Y,Z-q.Z};}
    static double DistSquared2D(FVector a,FVector b){ auto v=a-b; return v.X*v.X+v.Y*v.Y; }
};
namespace WLGStream { /* desk */ }
struct Probe {
    FWLGPrologue Flow;
    FVector Origin{11250., -4400., 735.};
    struct {
        bool IsValid() const { return false; }
        auto operator->() const { return this; }
        FVector GetActorLocation() const { return {}; }
    } Dryer;
    /* points */
    /* reach */
};
int main(){
    Probe p;
    auto near = [&](EBeat b, FVector local){
        p.Flow.Beat=b;
        return p.InReach(p.Origin+local+FVector{0.,0.,92.});
    };
    assert(near(EBeat::Basket,p.FireStart));
    assert(!near(EBeat::Basket,{325.,0.,0.}));
    assert(near(EBeat::Desk,{407.,239.,0.}));
    assert(near(EBeat::Desk,p.StreamSeat));
    assert(!near(EBeat::Desk,{407.,10.,0.}));
    assert(!near(EBeat::Desk,{407.,118.,0.}));
    assert(near(EBeat::Radio,{-370.,-78.,0.}));
    assert(!near(EBeat::Radio,{-425.,-215.,0.}));
    assert(near(EBeat::Door,{-355.,0.,0.}));
}
"""
        run = runpy.run_path(str(HERE / "test_hands.py"))["run_cpp"]
        run(code.replace("WLGPrologue.h", (HERE / "WLGPrologue.h").as_posix())
                .replace("/* desk */", desk).replace("/* points */", points).replace("/* reach */", reach))

    def test_opening_composition(self):
        source = (HERE / 'WLGEntrance.h').read_text(encoding='utf-8')
        shot = source.split('case EBeat::Loft:')[1].split('case EBeat::Warm:')[0]
        def lerp(name, k):
            line = next(s for s in shot.splitlines() if 'FVector '+name+'=' in s)
            a, b = [list(map(float, s.split(','))) for s in re.findall(r'FVector\(([^)]+)\)', line)]
            return [x+(y-x)*k for x,y in zip(a,b)]
        fov, zoom = map(float, re.search(r'SetFieldOfView\(float\(([\d.]+)-([\d.]+)\*K', shot).groups())
        for i in range(21):
            k = i/20.
            x,y,z = lerp('At',k)
            self.assertLess(z+60., 500.-.5*abs(x-32.5))
            tx,ty,tz = lerp('Target',k)
            yaw = math.atan2(ty-y,tx-x)
            pitch = math.atan2(tz-z,math.hypot(tx-x,ty-y))
            # Counter, fire and first workstation should stay in the 16:9 frame.
            for px,py,pz in [(155.,-420.,130.), (461.,-235.,87.), (521.,10.,108.)]:
                forward = math.cos(yaw)*(px-x)+math.sin(yaw)*(py-y)
                side = math.cos(yaw)*(py-y)-math.sin(yaw)*(px-x)
                depth = math.cos(pitch)*forward+math.sin(pitch)*(pz-z)
                up = math.cos(pitch)*(pz-z)-math.sin(pitch)*forward
                width = depth*math.tan(math.radians(.5*(fov-zoom*k)))
                self.assertLess(abs(side), width)
                self.assertLess(abs(up), width*9./16.)

    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
    def test_idle_held_keys_crossing_and_meeting(self):
        code = r"""
#include "WLGPrologue.h"
#include <cassert>
#include <initializer_list>
using B = FWLGPrologue::EBeat;
using L = FWLGPrologue::ELine;
int main() {
    for (int fps : {5, 15, 20, 30, 60, 144, 240}) {
        FWLGPrologue p;
        int lines[int(L::Together)+1]{}, answered=0;
        static_assert(FWLGPrologue::MittensAt+5.16f < FWLGPrologue::CallAt);
        static_assert(FWLGPrologue::CallAt < FWLGPrologue::HitchAt);
        static_assert(FWLGPrologue::HitchAt < FWLGPrologue::PullAt);
        static_assert(FWLGPrologue::PullAt < FWLGPrologue::OnRoadAt);
        static_assert(p.GrabAt < p.SnapAt && p.SnapAt < p.ReleaseAt && p.ReleaseAt < p.ImpactAt);
        static_assert(p.ImpactAt+.57f < p.LogsAt && p.LogsAt < p.StandAt);
        static_assert(p.WarnAt < p.ReplyAt && p.ReplyAt < p.BotsAt);
        auto tick = [&](bool use=false, bool near=false, bool cross=false) {
            auto last = p.Line();
            bool reply = p.Answer;
            p.Tick(1.f/fps,{use,near,cross});
            if (p.Line()!=last && p.Line()!=L::None) ++lines[int(p.Line())];
            if (reply!=p.Answer) ++answered;
            if (p.Beat==B::Splinter && p.T<p.LogsAt) assert(p.Line()==L::None);
            if (p.PlayingShot()) {
                assert(p.Answer==(p.T>=p.ReplyAt));
                if (p.Line()==L::Warn) assert(!p.Answer);
                if (p.Line()==L::Bots) assert(p.Answer);
            }
            if (p.Inside()) assert(!p.VisibleRack());
            if (!p.Inside()) assert(p.HasRadio);
        };
        auto wait = [&](B b) {
            for(int i=0; p.Beat!=b && i<fps*30; ++i) tick();
            assert(p.Beat==b);
        };
        auto tap = [&]{tick(); tick(true,true);};
        // Compiling shaders and holding use from the previous window cannot skip the opening.
        p.Tick(14.f,{true,true,true});
        assert(p.Hold() && p.Beat==B::Loft && p.T<=.101f);
        for(int i=0; i<fps*16; ++i) tick(true,true,true);
        assert(p.Beat==B::Basket && !p.Hold());
        tick(); tick(true); tick(true,true);
        assert(p.Beat==B::Basket);
        tap(); assert(p.Beat==B::Splinter && p.Hold());
        wait(B::Desk);
        assert(p.Hold() && p.TwigTime()>=p.StandAt);
        auto walk=p;
        while(walk.Beat==B::Desk && walk.T<p.WalkTime+.2f)
            walk.Tick(1.f/fps,{false,true,false});
        assert(walk.PlayingShot() && walk.Hold()); // no second key press
        while(p.Hold()) tick(false,false);
        assert(p.Beat==B::Desk && !p.Hold()); // blocked aisle
        tick(false,true); assert(p.PlayingShot() && p.Hold());
        for(int i=0; i<fps*30 && !p.Answer; ++i) tick(true,true);
        assert(p.Answer && p.PlayingShot() && p.T>=p.ReplyAt && p.T<p.ReplyAt+.11f);
        for(int i=0; i<fps*20; ++i) tick(true,true);
        assert(answered==1 && p.Beat==B::Radio && !p.HasRadio && !p.Hold());
        tap(); assert(p.HasRadio && p.Beat==B::Door);
        for(int i=0; i<fps*4; ++i) tick(true,true,true);
        assert(p.Beat==B::Door);
        tap(); assert(p.Beat==B::Opening && p.Hold());
        wait(B::Crossing);
        for(int i=0; i<fps*5; ++i) tick(false,true,false);
        assert(p.Inside() && !p.Hold());
        tick(false,false,true);
        assert(p.Beat==B::ReturnLook && p.Hold() && !p.Inside());
        while (p.Beat==B::ReturnLook) {
            assert(p.VisibleRack());
            assert(p.Line()==L::None && p.ClearingTime()==0.f);
            tick(false,false,true);
        }
        assert(!p.Hold() && p.Beat==B::Notice && p.VisibleRack());
        wait(B::Meeting);
        assert(p.Line()==L::Where && p.ClearingTime()==0.f);
        for(int i=0; i<fps*8; ++i) tick(true,true);
        assert(p.Beat==B::Meeting && !p.HasNet);
        for(int i=0; i<fps*50 && p.Beat==B::Meeting; ++i) {
            if (p.Line()==L::Together) assert(p.ClearingTime()<p.HitchAt);
            p.RangerGift(); assert(!p.HasNet);
            if (p.ClearingTime()>=p.PullAt) assert(lines[int(L::Together)]==1);
            tick(true,true);
        }
        assert(p.Beat==B::Free && !p.HasNet && p.HasRadio);
        for(int i=0; i<fps*2; ++i) tick(true,true);
        tap(); assert(!p.HasNet);
        p.RangerGift(); assert(p.HasNet && p.HasRadio);
        for(int i=0; i<fps*10; ++i) tick(true,true,true);
        assert(!p.Active() && !p.Hold() && answered==1);
        for(int i=1;i<=int(L::Together);++i) assert(lines[i]==1);
    }
}
"""
        run = runpy.run_path(str(HERE / "test_hands.py"))["run_cpp"]
        run(code.replace("WLGPrologue.h", (HERE / "WLGPrologue.h").as_posix()))

    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
    def test_speech_follows_one_press_without_seeking_the_camera(self):
        # Exercise the actual recorded line mapping, captions and dispatch.
        entry = (HERE / 'WLGEntrance.h').read_text(encoding='utf-8')
        speech = entry[entry.index('    void Speak('):entry.index('    const TCHAR* Hint()')]
        dispatch = entry[entry.index('        if (Flow.Line()==ELine::Gift'):entry.index('        if (Previous==Flow.Beat)')]
        code = r"""
#include "WLGPrologue.h"
#include <cassert>
#include <cmath>
#include <string>
using TCHAR=char;
using int32=int;
using ELine=FWLGPrologue::ELine;
using EBeat=FWLGPrologue::EBeat;
#define TEXT(x) x
#define UE_LOG(...)
struct UWorld {};
namespace WLGSoundMix { enum {Voice}; }
namespace WLGRecordings {
    int clip, starts;
    bool Say(UWorld*,int id){clip=id; ++starts; return true;}
    bool Play(UWorld* w,std::string id,int) {
        return Say(w,id=="VO_04b" ? 404 : id=="VO_02b" ? 402 : -1);
    }
}
struct Scene {
    FWLGPrologue Flow;
    int gifts=0;
    struct {
        void Murmur(UWorld*,float,int){assert(false);}
        void Chime(UWorld*){assert(false);}
        void Glass(UWorld*){++replies;}
        int replies=0;
    } Foley;
    void Welcome(bool){++gifts;}
    /* speech */
    void step(float dt, bool skip=false) {
        UWorld* World=nullptr;
        const bool Answer=Flow.Answer;
        const auto Before=Flow.Line();
        if (skip) {
            WLGRecordings::clip=0; // previous voice faded by WLGWinter
            auto t=Flow.T;
            Flow.Advance();
            assert(Flow.T==t);
        }
        Flow.Tick(dt,{});
        /* dispatch */
    }
    void press(float dt,ELine next,int expected) {
        int count=WLGRecordings::starts;
        std::string before=Caption();
        assert(!before.empty());
        step(dt,true);
        assert(Flow.Line()==next && before!=Caption());
        assert(WLGRecordings::clip==expected);
        assert(WLGRecordings::starts==count+(expected!=0));
    }
};
int main(){
    using B=EBeat;
    using L=ELine;
    for (float dt: {.1f, 1.f/24, 1.f/60, 1.f/144}) {
        Scene s;
        auto& p=s.Flow;
        p.To(B::Broadcast); p.T=p.WarnAt;
        s.press(dt,L::Bots,4);
        assert(s.Foley.replies==1 && p.Answer && p.T<1.21f);
        s.press(dt,L::Funny,404);
        s.press(dt,L::Bye,5);
        s.press(dt,L::None,0);
        assert(s.Foley.replies==1 && p.T<1.51f);
        for(int i=0;i<8/dt && p.PlayingShot();++i) s.step(dt);
        assert(p.Beat==B::Radio && !p.HasRadio);
        p.To(B::Meeting);
        s.press(dt,L::Chorus,7);
        s.press(dt,L::Recognized,8);
        s.press(dt,L::Mill,9);
        s.press(dt,L::Gift,10);
        float gloveStart=p.T;
        s.press(dt,L::Mittens,11);
        s.press(dt,L::Together,12);
        s.press(dt,L::None,0);
        assert(p.ClearingTime()<1.f && s.gifts==1);
        for(int i=0;i<13/dt && p.Active();++i) {
            const float a=p.ClearingTime();
            if (a>=p.HitchAt) assert(p.T-gloveStart>=5.16f);
            s.step(dt);
            const float b=p.ClearingTime();
            assert(b>=a && (a<p.HitchAt || b-a<dt+.001f));
            assert(p.Line()==L::None);
        }
        assert(!p.Active() && s.gifts==1 && !p.HasNet);
    }
}
"""
        run = runpy.run_path(str(HERE / "test_hands.py"))["run_cpp"]
        run(code.replace("WLGPrologue.h", (HERE / "WLGPrologue.h").as_posix())
                .replace("/* speech */", speech).replace("/* dispatch */", dispatch))

    def test_portal_and_dryer_framing(self):
        doc = runpy.run_path(str(HERE/'build_story.py'))['layout']()
        portal = doc['waypoints']['portal']
        eye = [portal['p'][0]-7.05,portal['p'][1]-1.8]
        dx,dy = [val-start for val,start in zip(doc['props']['dryer']['p'],eye)]
        self.assertTrue(3.<math.hypot(dx,dy)<13.5)
        self.assertLess(abs(math.degrees(math.atan2(dy,dx))),40.)
        src = (HERE/'WLGEntrance.h').read_text(encoding='utf-8')
        crossing = src.split('void Transfer(')[1].split('static FRotator Turn')[0]
        self.assertNotIn('Place(',crossing)
        self.assertNotIn('SetControlRotation',crossing)
        self.assertIn('Portal.Transfer();',crossing)

    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
    def test_folded_dryer_on_trail(self):
        stops = (HERE / "WLGForestStops.h").read_text(encoding="utf-8")
        def xy(name):
            match = re.search(r"static FVector " + name + r"\(\).*?FVector\((.*?)\)", stops)
            return tuple(map(float, match[1].split(",")[:2]))
        rack = [a+b for a,b in zip(xy("RackTree"), xy("Rack"))]
        layout = json.loads((HERE.parents[1] / "Data/Boreal/Layout_Story.json").read_text(encoding="utf-8-sig"))
        road = [math.dist(rack, [100*x for x in p[:2]])**2 for p in layout["paths"][0]]
        hud = (HERE / "WLGFieldHUD.h").read_text(encoding="utf-8")
        cue = hud[hud.index("struct FWLGDryerCue"):hud.index("struct FWLGFieldHUD")]
        run = runpy.run_path(str(HERE / "test_hands.py"))["run_cpp"]
        run("#include <cassert>\n" + cue + "\nconstexpr double road[]={" +
            ",".join(map(str, road)) + r"""};
int main(){
    FWLGDryerCue c;
    // Do not spend the line on a distant bypass or a cutscene.
    assert(!c.Tick(.1,1400.*1400.,true));
    assert(!c.Tick(.1,200.*200.,false));
    assert(!c.Tick(0.,200.*200.,true));
    int calls=0;
    for(double d : road) if(c.Tick(.016,d,true)) ++calls;
    assert(calls==1);
    for(int i=0;i<300;++i) assert(!c.Tick(.016,100.,true));
    assert(!c.Tick(.016,10000000.,true));
    assert(!c.Tick(.016,25.,true));
    assert(c.Left==0.);
    c={};
    assert(c.Tick(.016,250.*250.,true));
    assert(!c.Tick(2.,10000000.,true) && c.Left>0.);
    assert(!c.Tick(1.,10000000.,true) && c.Left==0.);
}
""")

    def test_trail_props_are_mounted_on_existing_trees(self):
        layout = json.loads((HERE.parents[1] / "Data/Boreal/Layout_Story.json").read_text(encoding="utf-8-sig"))
        stops = (HERE / "WLGForestStops.h").read_text(encoding="utf-8")
        for marker, kind in (("RackTree", "FirA"), ("AdTree", "FirB")):
            with self.subTest(marker=marker):
                contact = re.search(r"static FVector " + marker + r"\(\).*?FVector\((.*?)\)", stops)
                self.assertIsNotNone(contact)
                p = tuple(map(float, contact.group(1).split(",")))
                nearest = min(math.dist(p, [x*100 for x in obj["p"]])
                              for obj in layout["objects"] if obj["mesh"] == kind)
                self.assertLess(nearest, 1., "Update trail contact after moving this tree in L_Story.")

    def test_staging(self):
        plugin = (HERE / 'WLGWinter.h').read_text(encoding='utf-8')
        self.assertNotIn('Play(Event(TEXT("intro")))', plugin)
        self.assertIn('Entrance.Reset()',plugin)
        self.assertIn('RestoreHouse();',(HERE/'WLGEntrance.h').read_text(encoding='utf-8'))
        self.assertIn('Entrance.Present(',plugin)
        source = (HERE / 'WLGEntrance.h').read_text(encoding='utf-8')
        self.assertIn('Flow.VisibleRack()',source)
        self.assertNotIn('WLGRackLook',source)
        self.assertIn('Foley.Murmur',source)
        speech = source.split('void Speak(')[1].split('case ELine::Where:')[0]
        self.assertNotIn('Foley.Murmur', speech)
        self.assertEqual(source.count('Foley.Glass(World)'),1)
        self.assertIn('if (!Answer && Flow.Answer) Foley.Glass(World)',source)
        lines = ('Пора сходить за дровами в «Десяточку».', 'Чат, я за дровами отойду.',
                 'Чёрт, опять боты сидят.', 'Очень смешно, чат…', 'Ладно, сидите, скоро вернусь.')
        self.assertEqual(sorted(map(source.index, lines)), list(map(source.index, lines)))
        self.assertNotIn('В чате   •',source)
        self.assertIn('Portal.Transfer(',source)
        lines = ('Где я? Лес?', 'Мы не что! Мы кто! Мы твои чатерсы!',
                 'Сразу и не признал…', 'Мне нужно на лесопилку за дровами.',
                 'Мы пойдём с тобой!', 'Вот, возьми варежки, чтобы согреться.', 'Мы с тобой!')
        self.assertEqual(sorted(map(source.index, lines)), list(map(source.index, lines)))
        self.assertNotIn('О, вот где она!',source)
        self.assertIn('Ах, вот где она!',plugin)
        self.assertIn('TEXT("VO_12b"),WLGSoundMix::Voice',plugin)
        self.assertIn('Field.Dryer.Tick(Dt,RackDistance,CanNoticeRack)',plugin)
        self.assertIn('Foley.Chime(World)',source)
        self.assertNotIn('Снять клетчатую рубашку',source)
        self.assertIn('Show(Laundry,false)',source)
        self.assertIn('Show(Tools,false)',source)
        self.assertNotIn('ExtraShirts.Build',source)
        self.assertIn('if (After==H::Gift) Entrance.RangerGift()',plugin)
        swarm = (HERE / 'WLGSwarm.h').read_text(encoding='utf-8')
        self.assertIn('FWLGForestStops::Fold(',swarm)
        self.assertIn('Prop(TEXT("Ad"))',swarm)
        self.assertIn('WLG_Story',source)

    def test_chat_after_warning(self):
        stream = (HERE / 'WLGStream.h').read_text(encoding='utf-8')
        self.assertNotIn('Text(', stream.split('void UpdateChat(')[1].split('\n        }', 1)[0])
        self.assertIn('Flow.SpeechTime()-FWLGPrologue::ReplyAt', stream)
        with (HERE.parents[1] / 'Tools/ChatFilm/messages.csv').open(encoding='utf-8-sig', newline='') as f:
            chat = list(csv.DictReader(f))
        self.assertTrue(all(None not in row for row in chat))
        self.assertEqual(chat[1]['body'], 'о, снег!')
        messages = [(r['delay'], r['viewer'], r['body']) for r in chat[5:]]
        self.assertEqual([body for _, _, body in messages[:2]], ['10010', '1001110'])
        self.assertGreaterEqual(len(messages), 12)
        self.assertTrue(all(set(body) == {'0', '1'} for _, _, body in messages))
        times = [float(t) for t, _, _ in messages]
        self.assertEqual(times, sorted(set(times)))
        self.assertEqual(times[0], 0.)
        self.assertLess(times[4], 1.1)
        self.assertLess(times[-1], 13.6-4.15)

        film = (HERE / 'WLGChatFilm.h').read_text(encoding='ascii')
        def packet(key):
            return map(int, re.search(key + r'\[\] = \{([^}]+)\}', film)[1].split(','))
        width, height, header, full, fps = [int(re.search(key + r' = (\d+);', film)[1])
            for key in ('Width','Height','Header','FullHeight','FPS')]
        offsets = list(packet('Offsets'))
        self.assertEqual(len(offsets), 1 + round(7.5 * fps))
        self.assertEqual(offsets, sorted(offsets))
        self.assertEqual((offsets[0], offsets[-1]), (0, full-height))
        for i, t in enumerate(times):
            self.assertAlmostEqual(offsets[round(t*fps)], i*(height-header)/5, delta=6)
        for lang in ('Ru', 'En', 'Neural'):
            self.assertEqual(len(zlib.decompress(bytes(packet(lang)))), width*full*4)
