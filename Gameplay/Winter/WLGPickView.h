#pragma once

#include "WLGFieldHUD.h"
#include "WLGMillLock.h"

// Side cutaway of the mill padlock. The hook, pin travel and spring compression
// share one contact point. The lock state, input and timing live in WLGMillLock.
struct FWLGPickView
{
private:
    using HUD=FWLGFieldHUD;
    using Painter=HUD::FFieldPainter;
    using V=FVector2D;
    static constexpr double HalfWidth=216., HalfHeight=34.;

    static double Scale(UCanvas* C) { return FMath::Min(C->SizeX/1020.,C->SizeY/760.); }

    // Opaque coloured triangles in one canvas batch. All the metal surfaces
    // are shaded across their width, including bent and rotating parts.
    struct FMetal
    {
        TArray<FCanvasUVTri> Tris;
        double K;
        V Offset;

        FMetal(double InScale,V Origin) : K(InScale), Offset(Origin) { Tris.Reserve(1024); }

        static V Unit(double A) { return {FMath::Cos(A),FMath::Sin(A)}; }
        static FLinearColor Ink(uint32 C) { return Painter::Color((C<<8)|255u); }
        void Face(V A,V B,V C,uint32 I,uint32 J,uint32 L)
        {
            auto& T=Tris.AddDefaulted_GetRef();
            T.V0_Pos=Offset+A*K; T.V0_Color=Ink(I);
            T.V1_Pos=Offset+B*K; T.V1_Color=Ink(J);
            T.V2_Pos=Offset+C*K; T.V2_Color=Ink(L);
        }
        void Strip(V A,V B,V C,V D,uint32 From,uint32 To)
        {
            Face(A,B,C,From,From,To);
            Face(C,D,A,To,To,From);
        }
        void Plate(double X,double Y,double W,double H,uint32 Top,uint32 Bottom)
        {
            Strip({X,Y},{X+W,Y},{X+W,Y+H},{X,Y+H},Top,Bottom);
        }
        void Bar(V A,V B,double Width,uint32 Top,uint32 Bottom)
        {
            const V D=(B-A).GetSafeNormal()*(.5*Width);
            const V N(-D.Y,D.X);
            Strip(A-N,B-N,B+N,A+N,Top,Bottom);
        }
        void Disc(V Center,double Radius,uint32 Light,uint32 Shade,int Sides=18)
        {
            V Last(Radius,0.);
            for (int I=1;I<=Sides;++I)
            {
                const V Next=Unit(2.*UE_PI*I/Sides)*Radius;
                Face(Center,Center+Last,Center+Next,Light,Shade,Shade);
                Last=Next;
            }
        }
        void Tube(V A,V B,double Width,bool Brass=false)
        {
            const V D=(B-A).GetSafeNormal()*Width;
            const V N(-D.Y,D.X);
            const uint32 Edge=Brass ? 0x4c2714 : 0x253139;
            const uint32 Glint=Brass ? 0xffe6a1 : 0xd8edf0;
            const uint32 Mid=Brass ? 0xb9702e : 0x738a92;
            Strip(A-N*.5,B-N*.5,B-N*.23,A-N*.23,Edge,Glint);
            Strip(A-N*.23,B-N*.23,B+N*.34,A+N*.34,Glint,Edge);
            Strip(A+N*.34,B+N*.34,B+N*.5,A+N*.5,Edge,Mid);
        }
        void Bolt(V Pos,double Angle)
        {
            Disc(Pos,10.,0x100d09,0x694021,12);
            Disc(Pos-V(1.,1.),8.,0xffeabc,0x946335,12);
            const V Arm=Unit(Angle)*6.;
            Bar(Pos-Arm,Pos+Arm,3.,0x100e0b,0x5d4325);
        }

        void Housing(double Twist)
        {
            // Polished U-shaped shackle with a dark reflection on the right.
            const V Centre(-108.,150.);
            auto Shine=[Twist](double Index)
            {
                const double T=FMath::SmoothStep(.38,.73,Index/36.-Twist*.06);
                return (uint32(246.-109.*T)<<16)|(uint32(230.-76.*T)<<8)|uint32(198.-38.*T);
            };
            for (int I=0;I<36;++I)
            {
                const V A=Unit(UE_PI*(1.+I/36.)),B=Unit(UE_PI*(1.+(I+1)/36.));
                const V Left=Centre+A*109.,Right=Centre+B*109.;
                const uint32 L=Shine(I),R=Shine(I+1);
                Strip(Centre+A*82.,Centre+B*82.,Centre+B*87.,Centre+A*87.,0x78929d,0x212933);
                Face(Centre+A*87.,Centre+B*87.,Right,0x212933,0x212933,R);
                Face(Right,Left,Centre+A*87.,R,L,0x212933);
                Face(Left,Right,Centre+B*118.,L,R,0x36434a);
                Face(Centre+B*118.,Centre+A*118.,Left,0x36434a,0x36434a,L);
            }
            Plate(-338.,151.,460.,258.,0x261815,0x0d1114);
            Plate(-334.,155.,452.,246.,0xf3c78c,0x503322);
            Plate(-329.,162.,442.,211.,0x21394d,0x54788b);
            Plate(-329.,164.,442.,8.,0x102336,0x769aaf);
            for (double X : {-208.,-8.})
            {
                Plate(X-26.,143.,52.,8.,0xf4c376,0x6a371c);
                Plate(X-28.,151.,56.,4.,0x5b351e,0xbd863e);
            }
            for (double Y : {149.,378.})
            {
                Plate(-344.,Y,472.,5.,0xffdf8f,0xcd903e);
                Plate(-344.,Y+5.,472.,8.,0x9f5422,0x663817);
                Plate(-344.,Y+13.,472.,2.,0xf4b756,0x815122);
            }
            for (double X : {-310.,94.})
            {
                Bolt({X,186.},.72);
                Bolt({X,356.},-.42);
            }

            // Stamped fir above the rotating cylinder.
            for (double Side : {-1.,1.})
                for (int I=0;I<3;++I)
                    Bar({-274.,187.+I*9.},{-274.+Side*(10.+I*5.),200.+I*9.},3.,0x143044,0xf5ebcf);
            Bar({-274.,187.},{-274.,224.},3.,0x143044,0xf5ebcf);
            const V Hub(-274.,287.);
            Disc(Hub,48.,0x120e0a,0xf4b963,42);
            Disc(Hub,45.,0xe7a04d,0x4a2a19,42);
            Disc(Hub,39.,0xffdf8f,0xb46a2a,42);
            const V Shaft=Unit(Twist+UE_PI*.5);
            Bar(Hub-Shaft*6.,Hub+Shaft*25.,13.,0x070b0e,0x281d1b);
            Disc(Hub-Shaft*9.,12.,0x090c0c,0x1d1615);
            for (double Side : {-1.,1.})
            {
                const V Mark=Hub+Unit(Twist)*(Side*29.);
                Disc(Mark,3.8,0xffecab,0x6e3d19,10);
            }
        }

        void Pins(double HookX,double HookY)
        {
            Plate(-219.,176.,294.,174.,0x553218,0xffcd79);
            Plate(-216.,179.,288.,166.,0x0b1c2a,0x405e71);
            Plate(-216.,267.,288.,78.,0x102035,0x496b7d);
            Plate(-216.,267.,288.,2.,0xe5c375,0x71431b);
            Plate(-216.,302.,341.,44.,0x091014,0x17232b);
            Plate(-216.,346.,341.,3.,0x583922,0xefbc70);
            for (int I=0;I<5;++I)
            {
                // The driver and the key pin have different lengths at each
                // station. Only the single pin in reach of the hook is lifted.
                const double X=-188.+58.*I;
                const double Contact=1.-FMath::SmoothStep(9.,29.,FMath::Abs(HookX-X));
                // A reflection follows the hook, including when using the mouse.
                if (Contact>.12)
                    Disc({X,186.},2.+Contact*2.,0xfffce5,0xeeba75,10);
                const double End=313.-Contact*FMath::Max(0.,313.-HookY);
                constexpr double Length[]={31.,25.,36.,27.,33.};
                const double Split=End-Length[I], Shoulder=Split-36.;
                Plate(X-20.,186.,40.,116.,0x0a1013,0x383630);
                Plate(X-17.,189.,34.,113.,0x162028,0x050809);
                for (int J=0;J<6;++J)
                {
                    const double Pitch=(Shoulder-191.)/6.,Y=191.+J*Pitch;
                    Bar({X+12.,Y},{X-12.,Y+Pitch*.52},2.,0x535f64,0x1d2529);
                    Bar({X-12.,Y+Pitch*.52},{X+12.,Y+Pitch},3.1,0xc7d4d7,0x566976);
                }
                Tube({X,Split-1.},{X,Shoulder},29.);
                Plate(X-15.,Shoulder,30.,4.,0xc3ceb8,0x43535c);
                Plate(X-15.,Split-5.,30.,4.,0x9ea5a2,0x34414b);
                Tube({X,End-9.},{X,Split+1.},29.,true);
                Strip({X-14.5,End-9.},{X+14.5,End-9.},{X+5.,End},{X-5.,End},
                      0x9d602c,Contact>.15 ? 0xffedb5 : 0xd7994d);
                Plate(X-14.,Split+1.,28.,2.,0xffdfa1,0xa2652e);
            }
        }

        void Tool(double X,double Y,double Turn,double Snap,double Stress)
        {
            const V Tip(X,Y),Break(X+42.,332.);
            const double Tremor=Stress*FMath::Sin(Stress*36.)*2.;
            const double Pull=FMath::Sin(UE_PI*Snap);
            const V Handle(204.+.47*(X+72.)+Pull*28.,333.+Turn*13.+Tremor+Pull*17.);
            const V Neck=Break+V(22.*Pull,11.*Pull);
            const V Grip=Handle+Unit(.07+Turn*.21+Pull*.12)*123.;
            const V Bend=(Handle+Neck)*.5+V(0.,11.*Stress+4.*Turn);
            Tube(Neck,Bend+V(1.,0.),7.);
            Tube(Bend,Handle,7.);
            Tube(Handle,Grip,29.,true);
            const V Arm=(Grip-Handle).GetSafeNormal();
            Bar(Handle+Arm*14.,Grip-Arm*11.,30.,0xad4f29,0x341e19);
            for (int I=0;I<10;++I)
            {
                const V Ring=Handle+Arm*(17.+10.*I);
                Tube(Ring,Ring+Arm*3.,30.,true);
            }
            Tube(Handle,Handle+Arm*10.,35.,true);
            Tube(Grip-Arm*7.,Grip,33.,true);

            // The detached hook tumbles away. Its flight fits above the keys
            // even on narrow screens. A few chips fan out from the break.
            const double Flight=Snap/.8;
            if (Flight<1.)
            {
                const V Loose=Break+V(-59.*Flight,96.*Flight*Flight-36.*Flight);
                auto Rotate=[&](V Point)
                {
                    const V D=Point-Break,U=Unit(-5.4*Flight);
                    return Loose+U*D.X+V(-U.Y,U.X)*D.Y;
                };
                const V Elbow=Rotate(Tip+V(16.,332.-Y));
                const V Knuckle=Rotate(Tip+V(3.,11.));
                Tube(Rotate(Tip),Knuckle,7.);
                Tube(Knuckle,Elbow,7.);
                Tube(Elbow,Loose,7.);
                Disc(Rotate(Tip),3.7,0xffffed,0x90a7ae,10);
                if (Snap>0.)
                    for (int I=0;I<8;++I)
                    {
                        const V Dir=Unit(.36+I*2.39);
                        const V Start=Break+Dir*((32.+10.*(I%3))*Flight)+V(0.,18.*Flight*Flight);
                        Bar(Start,Start+Dir*(18.*(1.-Flight)),3.*(1.-Flight),0xffedb3,0xf68832);
                    }
            }
        }
    };

    static void Frost(const Painter& P,double L,double T,double W,double H,uint32 Ink)
    {
        FWLGIceRim::Wash(P.C,{P.X+L*P.K,P.Y+T*P.K},{W*P.K,H*P.K},P.Color(Ink),.16);
    }

public:
    // These lights extinguish on the very frame that a pick breaks.
    static void Handoff(UCanvas* Canvas,const FWLGMillLock& Lock)
    {
        if (!Canvas || Canvas->SizeX<=0 || Canvas->SizeY<=0) return;
        const Painter P{Canvas,Scale(Canvas),Canvas->SizeX*.5,Canvas->SizeY*.86};
        Frost(P,-171.,-32.,342.,64.,WLGHuntPanel::Ink);
        if (Lock.DashaInFrame())
        {
            if (Lock.Time<FWLGMillLock::Unlock)
                P.Text(TEXT("Даша"),0.,0.,29.,270.,HUD::Paper,true);
            else
            {
                P.Text(TEXT("Даша"),0.,-13.,19.,270.,HUD::Paper,true);
                P.Text(TEXT("С первой попытки!"),0.,11.,25.,312.,HUD::Gold,true);
            }
            return;
        }
        P.Text(TEXT("Чатерс"),-69.,0.,25.,148.,HUD::Paper,true);
        P.Text(FString::Printf(TEXT("%d / %d"),Lock.ShownAttempt(),FWLGMillLock::Tries),
               78.,-10.,21.,110.,HUD::Paper,true);
        for (int I=0;I<FWLGMillLock::Tries;++I)
        {
            const bool Spent=I<Lock.ChatBroken;
            const bool Live=!Spent && I+1==Lock.ShownAttempt();
            const double X=22.+I*28.;
            const double R=Live ? 7.+1.2*FMath::Sin(9.*Lock.Time) : Spent ? 2. : 4.;
            const uint32 Ink=Live ? HUD::Gold : Spent ? 0x7792a8ff : HUD::Paper;
            P.Rule(X,13.-R,X,13.+R,2.,Ink);
            P.Rule(X-R*.73,13.,X+R*.73,13.,2.,Ink);
        }
    }

    static V ButtonCenter(V Size)
    {
        return {Size.X*.5,Size.Y*.405+273.*FMath::Min(Size.X/1020.,Size.Y/760.)};
    }

    static bool OverButton(V Size,V Pointer)
    {
        if (Size.X<=0. || Size.Y<=0.) return false;
        const V D=Pointer*Size-ButtonCenter(Size);
        const double K=FMath::Min(Size.X/1020.,Size.Y/760.);
        return FMath::Abs(D.X)<=HalfWidth*K && FMath::Abs(D.Y)<=HalfHeight*K;
    }

    static void Draw(UCanvas* Canvas,double Axis,double Turn,double Cycle,int Broken,bool Offer,bool Hover)
    {
        if (!Canvas || Canvas->SizeX<=0 || Canvas->SizeY<=0) return;
        const double K=Scale(Canvas);
        const Painter P{Canvas,K,Canvas->SizeX*.5,Canvas->SizeY*.405-292.*K};
        const double Snap=Broken>0 && Cycle<.35 ? Cycle/.35 : 0.;
        const double Stress=FMath::SmoothStep(1.33,2.,Cycle);
        const double Force=FMath::Clamp(.15+.65*Turn+.2*Stress,0.,1.);
        const double X=-72.+116.*FMath::Clamp(Axis,-1.,1.);
        const double Height=Snap>0. ? 320. : 313.-24.*Force;
        const double Kick=Snap>0. ? 4.*FMath::Sin(Snap*19.)*(1.-Snap) : 0.;
        FMetal M(K,{P.X+(72.+Kick)*K,P.Y});
        M.Housing(.73*Turn+.09*Stress);
        M.Pins(X,Height);
        M.Tool(X,Height,Turn,Snap,Stress);
        Canvas->K2_DrawTriangle(nullptr,MoveTemp(M.Tris));

        Frost(P,-385.,430.,770.,68.,WLGHuntPanel::Ink);
        auto Key=[&](const TCHAR* Name,double L,bool Down)
        {
            Frost(P,L,446.,35.,36.,Down ? HUD::Gold : 0x46647de6);
            P.Text(Name,L+17.5,464.,23.,26.,Down ? 0x102238ff : HUD::Paper,true);
        };
        Key(TEXT("A"),-363.,Axis<-.05);
        Key(TEXT("D"),-320.,Axis>.05);
        P.Text(TEXT("Двигать отмычку"),-270.,453.,21.,193.,HUD::Paper);
        P.Text(TEXT("Клавиши или мышь"),-270.,477.,17.,193.,HUD::Muted);
        Key(TEXT("E"),-43.,Turn>.1);
        P.Text(TEXT("Повернуть замок"),7.,453.,21.,201.,HUD::Paper);
        P.Text(TEXT("Нажми или удерживай"),7.,477.,17.,201.,HUD::Muted);
        Key(TEXT("X"),238.,false);
        P.Text(TEXT("Выйти"),288.,464.,21.,76.,HUD::Paper);
        if (!Offer) return;
        const V Center=ButtonCenter({double(Canvas->SizeX),double(Canvas->SizeY)});
        const Painter Button{Canvas,K,Center.X,Center.Y};
        const double Pulse=.5+.5*FMath::Sin(5.*FPlatformTime::Seconds());
        Frost(Button,-HalfWidth,-HalfHeight,2.*HalfWidth,2.*HalfHeight,
              Hover ? 0x274867ff : WLGHuntPanel::Ink);
        Frost(Button,-196.,-21.,42.,42.,Hover ? HUD::Gold : HUD::Paper);
        Button.Text(TEXT("F"),-175.,0.,26.,31.,0x102238ff,true);
        Button.Text(TEXT("Отдать управление чату"),27.,0.,26.+1.2*Pulse,337.,
                    Hover ? HUD::Gold : HUD::Paper,true);
    }
};
