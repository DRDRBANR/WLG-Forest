"""Check the game pointer and scripted interactions without a second Unreal process."""
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


def read(name):
    return (HERE / ("WLG"+name+".h")).read_text(encoding="utf-8")


class WinterUI(unittest.TestCase):
    def test_title_and_cursor(self):
        menu = read("Menu")
        link = menu.split('Imprint(FString(TEXT("v"))',1)[1].split('return;',1)[0]
        self.assertIn('Imprint(TEXT("DRDR_BANR")',link)
        self.assertIn('SparkleAt(',link)
        self.assertIn("https://github.com/DRDRBANR/WLG-Forest",menu)
        cur = read("Cursor")
        raster = cur[cur.index("namespace WLGPointer"):cur.index("class FWLGCursor")]
        program = """
#include <cmath>
#include <algorithm>
#include <cassert>
""" + raster + """
int main() {
    using namespace WLGPointer;
    constexpr int W=Width*Scale, H=Height*Scale;
    unsigned char pixels[H][W][4]={};
    Raster(&pixels[0][0][0]);
    assert(pixels[H/2][W/2][3]==255);
    int partial=0, cream=0, visible=0;
    for (int y=0;y<H;++y) for (int x=0;x<W;++x) {
        const auto* p=pixels[y][x];
        if (!p[3]) continue;
        ++visible;
        assert(x>=W/2-2*Scale && x<W/2+18*Scale);
        assert(y>=H/2-2*Scale && y<H/2+24*Scale);
        if (p[3]<255) ++partial;
        if (p[2]>240 && p[1]>200 && p[0]>128 && p[0]<190) ++cream;
    }
    assert(partial>40 && cream>400 && visible<1800);
}
"""
        compile_cpp = runpy.run_path(str(HERE/"test_hunt.py"))["compile_cpp"]
        with tempfile.TemporaryDirectory() as folder:
            src = Path(folder)/"cursor.cpp"
            exe = Path(folder)/"cursor.exe"
            src.write_text(program,encoding="utf-8")
            compile_cpp(src,exe)
            subprocess.run([exe],cwd=folder,check=True)
        self.assertIn("Cursor.Draw(Canvas,P)", read("PickScene"))
        self.assertIn("SetSoftwareCursorWidget(EMouseCursor::Default,Previous)",cur)

    def test_first_person_and_prompts(self):
        winter=read("Winter")
        hunter=read("HuntScene")
        self.assertIn('!Test && (Cue->Id==TEXT("Jaeger")',winter)
        self.assertNotIn("SpawnActor<ACameraActor>",hunter)
        self.assertNotIn("SetViewTarget",hunter)
        self.assertIn("FaceRanger(PC,Pawn,Dt)",hunter)
        self.assertIn("if (Ranger) FWLGKeycap::DialogueSpace",winter)
        self.assertIn("else FWLGKeycap::Space",winter)
        self.assertNotIn("K2_DrawLine(",read("Stream").split("void DialogueSpace(")[1].split("void Space(")[0])
        handoff=read("PickView").split("static void Handoff(")[1].split("static V ButtonCenter")[0]
        self.assertIn("С первой попытки!",handoff)
        self.assertEqual(handoff.count("TEXT("),3)
        angel=read("SnowAngel")
        self.assertIn("Backing(At,178.,50.)",angel)
        self.assertIn("Backing(Top,Width,70.)",angel)
        for cue in ("Left","Right","West","East","Space","Sprint"):
            self.assertIn("case Q::"+cue+":",angel)

    def test_title_door(self):
        scene=read("TitleScene")
        menu=read("Menu")
        self.assertIn("SmoothStep(.78,.985,TravelTime)",menu)
        self.assertIn("Scene.Door(C,Leaf,Pose,T)",scene)
        hinge=scene[scene.index("    struct FHinge"):scene.index("    V Screen")]
        program="""
#include <cassert>
#include <cmath>
#include <algorithm>
struct V { double X,Y; };
struct FMath {
    static double Cos(double x) {return cos(x);}
    static double Sin(double x) {return sin(x);}
    static double DegreesToRadians(double x) {return x*acos(-1.)/180.;}
    static double SmoothStep(double a,double b,double t) {
        double u=std::clamp((t-a)/(b-a),0.,1.);return u*u*(3.-2.*u);
    }
};
""" + hinge + """
int main() {
    FHinge closed(0),open(.565);
    assert(closed.Project(0,0).X<1168 && closed.Project(0,0).Y<207);
    assert(closed.Project(0,1).Y>646 && closed.Project(1,1).Y>663);
    double angle=0;
    for(int i=0;i<=1000;++i) {
        FHinge pose(i/1000.);
        double a=atan2(pose.Sin,pose.Cos)-atan2(closed.Sin,closed.Cos);
        assert(a>=angle && a-angle<.005); angle=a;
        assert(pose.Project(1,0).X==1417 && pose.Project(1,0).Y==182);
        assert(pose.Project(1,1).X==1417 && pose.Project(1,1).Y==666);
        // No disappearing panel, inverted UVs or floating hardware.
        for(int j=0;j<=32;++j) {
            double u=j/32.;
            assert(pose.Project(u,0).Y<pose.Project(u,1).Y);
            if(j)assert(pose.Project(u,.5).X>pose.Project(u-1./32.,.5).X);
        }
        if(i>=565)assert(pose.Project(0,0).X==open.Project(0,0).X);
    }
    assert(angle>acos(-1.)/2 && open.Project(0,.5).X>1320);
}
"""
        compile_cpp=runpy.run_path(str(HERE/"test_hunt.py"))["compile_cpp"]
        with tempfile.TemporaryDirectory() as folder:
            src,exe=Path(folder)/"hinge.cpp",Path(folder)/"hinge.exe"
            src.write_text(program,encoding="utf-8")
            compile_cpp(src,exe)
            subprocess.run([exe],cwd=folder,check=True)
