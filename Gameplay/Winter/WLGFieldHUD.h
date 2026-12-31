#pragma once
#include "WLGFieldKit.h"
#include "WLGHuntPanel.h"
#include "WLGStream.h"
#include "WLGIceRim.h"

struct FWLGMillTask
{
    enum class EStage { None, Cabin, Barn, Escape };
    EStage Stage=EStage::None;
    int Checks=0;
    bool Picks=false;
};

// The trail can be completed by going around the tree. That must not spend
// Denis's line before he actually gets close to the folded rack.
struct FWLGDryerCue
{
    static constexpr double RadiusCm=590.;
    static bool Near(double DistanceSq) { return DistanceSq<RadiusCm*RadiusCm; }
    double Left=0.;
    bool Said=false;

    bool Tick(double Dt,double DistanceSq,bool CanSpeak)
    {
        if (Dt<=0.) return false;
        if (Said)
        {
            Left=Left>Dt ? Left-Dt : 0.;
            return false;
        }
        if (!CanSpeak || !Near(DistanceSq)) return false;
        Said=true;
        Left=2.65;
        return true;
    }
};

// The hunt has its own dialogue and animated title. Other chapters use
// this compact card; collecting a tool is independent of holding it.
struct FWLGFieldHUD
{
    enum class EPage { Hidden, Fire, Threshold, Trail, Lake, Cabin, Mill, Escape, Home };
    EPage Page=EPage::Hidden;
    int Checks=0, Line=0, RedLine=0, GoldLine=0;
    int Speaker=-1;
    double Voice=0., Next=0., Changed=2.;
    int JustDone=0;
    bool HasClimbed=false, PassedRack=false, HasPicks=false;
    FWLGDryerCue Dryer;

    bool Tick(const FWLGPrologue& Flow, const FWLGFieldKit& Kit, double Dt,
              bool Hide, bool Joined, bool NearDoor, bool PastHunt, bool Talk, FWLGMillTask Mill={})
    {
        using B=FWLGPrologue::EBeat;
        using S=FWLGMillTask::EStage;
        HasPicks=Mill.Picks;
        const B Step=Flow.Beat;
        EPage Want=EPage::Hidden;
        int Mask=0;
        if (!Hide && Step>=B::Basket)
        {
            if (Joined) { Want=EPage::Home; Mask=NearDoor ? 1 : 0; }
            else if (Mill.Stage!=S::None && Step==B::Free)
            {
                Want=Mill.Stage==S::Cabin ? EPage::Cabin : Mill.Stage==S::Escape ? EPage::Escape : EPage::Mill;
                Mask=Mill.Checks;
            }
            else if (Step<=B::Broadcast)
            {
                Want=EPage::Fire;
                Mask=(Step>B::Basket ? 1 : 0) | (Step==B::Broadcast ? 2 : 0);
            }
            else if (Step<=B::Crossing)
            {
                Want=EPage::Threshold;
                Mask=(Flow.HasRadio ? 1 : 0) | (Step>=B::Opening ? 2 : 0);
            }
            else if (Step==B::Free)
            {
                Want=PastHunt ? EPage::Lake : EPage::Trail;
                Mask=PastHunt ? 1 : ((HasClimbed ? 1 : 0) | (PassedRack ? 2 : 0) | (Flow.HasNet ? 4 : 0));
            }
        }
        if (Page!=Want || Checks!=Mask)
        {
            JustDone=Page==Want ? Mask&~Checks : 0;
            Changed=0.;
        }
        else if (Changed<2.) Changed+=Dt;
        Page=Want;
        Checks=Mask;
        Voice=FMath::Max(0.,Voice-Dt);
        if (!Talk || !Kit.Busy() || Kit.Choice!=FWLGFieldKit::EChoice::None)
        {
            Voice=0.;
            Next=0.;
            Speaker=-1;
            return false;
        }
        if (Speaker!=Kit.Target)
        {
            Speaker=Kit.Target;
            Next=.66;
        }
        Next-=Dt;
        if (Next>0.) return false;
        int& Sequence=Kit.Red ? RedLine : GoldLine;
        Line=Sequence;
        Sequence=(Sequence+1)%8;
        Voice=2.85;
        Next=4.4+.42*(Line%3);
        return true;
    }

    struct FFieldPainter
    {
        UCanvas* C;
        double K, X, Y;
        static FLinearColor Color(uint32 V)
        {
            return FLinearColor::FromSRGBColor(FColor(uint8(V>>24),uint8(V>>16),uint8(V>>8),uint8(V)));
        }
        void Box(double L,double T,double W,double H,uint32 Ink) const
        {
            C->K2_DrawTexture(nullptr,{X+L*K,Y+T*K},{W*K,H*K},{0.,0.},{1.,1.},Color(Ink),BLEND_Translucent);
        }
        void Rule(double L,double T,double R,double B,double Width,uint32 Ink) const
        {
            C->K2_DrawLine({X+L*K,Y+T*K},{X+R*K,Y+B*K},float(Width*K),Color(Ink));
        }
        void Text(const FString& S,double L,double T,double H,double W,uint32 Ink,bool Center=false) const
        {
            WLGStream::Text(C,S,{X+L*K,Y+T*K},H*K,W*K,Color(Ink),Center,false);
        }
    };
    static constexpr uint32 Dark=0x101c22e7, Paper=0xf8fcffff, Gold=0xffcf82ff,
        Muted=0xccdfedff, Mint=0xb1e9eaff, LineInk=0x91bcc147;

    void Task(UCanvas* C, bool Expand) const
    {
        if (Page==EPage::Hidden) return;
        const TCHAR* Title=nullptr;
        const TCHAR* Rows[3]={};
        switch (Page)
        {
        case EPage::Fire:
            Title=TEXT("Последняя веточка"); Rows[0]=TEXT("Взять веточку из корзины");
            Rows[1]=TEXT("Предупредить чат"); break;
        case EPage::Threshold:
            Title=TEXT("За дровами"); Rows[0]=TEXT("Взять рацию у выхода");
            Rows[1]=TEXT("Открыть дверь"); Rows[2]=TEXT("Переступить порог"); break;
        case EPage::Trail:
            Title=TEXT("По огонькам"); Rows[0]=TEXT("Подняться по тропе");
            Rows[1]=TEXT("Пройти мимо сушилки у дерева");
            Rows[2]=TEXT("Поговорить с егерем у озера"); break;
        case EPage::Lake:
            Title=TEXT("За Южный увал"); Rows[0]=TEXT("Добраться до саней");
            Rows[1]=TEXT("Продолжить путь по тропе"); break;
        case EPage::Cabin:
            Title=TEXT("В гостях у Джуса"); Rows[0]=TEXT("Зайти в дом Джуса");
            Rows[1]=TEXT("Трижды постучать в дверь туалета"); break;
        case EPage::Mill:
            Title=TEXT("Дрова для камина"); Rows[0]=TEXT("Найти амбар лесопилки");
            Rows[1]=TEXT("Взломать замок"); Rows[2]=TEXT("Доставить дрова к саням"); break;
        case EPage::Escape:
            Title=TEXT("Пора домой"); Rows[0]=TEXT("Погрузить дрова на сани");
            Rows[1]=TEXT("Идти за огоньками"); break;
        case EPage::Home:
            Title=TEXT("Вместе домой"); Rows[0]=TEXT("Подойти к двери"); Rows[1]=TEXT("Открыть дверь"); break;
        default: return;
        }
        Panel(C,Title,Rows,Rows[2] ? 3 : 2,Checks,Expand,Changed,JustDone);
    }

    static void Single(UCanvas* C,const TCHAR* Title,const TCHAR* Goal,double Age)
    {
        const TCHAR* Rows[]={Goal};
        Panel(C,Title,Rows,1,0,false,Age,0);
    }

    static void Panel(UCanvas* C,const TCHAR* Title,const TCHAR* const* Rows,int N,int Mask,bool Expand,double Age,int DoneNow)
    {
        WLGHuntPanel::FTaskCorner Corner(C->SizeX,C->SizeY);
        Corner.Notify(Age);
        const FFieldPainter P{C,Corner.K,Corner.X,Corner.Y};
        // The small chapter heading stays put. The current action always has
        // the largest type, including while the previous objective is checked.
        int Focus=0;
        while (Focus<N-1 && (Mask&(1<<Focus))) ++Focus;
        const double Height=Expand ? 39.+27.*N : 70.;
        const bool Complete=(Mask&(1<<Focus))!=0;
        const bool Checked=!Complete && DoneNow!=0 && Age<1.6;
        auto Glint=[&](double Y,double R)
        {
            P.Rule(21.,Y-R,21.,Y+R,1.8,Paper);
            P.Rule(21.-R*.67,Y,21.+R*.67,Y,1.8,Paper);
        };
        FWLGIceRim::Wash(C,{P.X,P.Y},{Corner.Width*P.K,(Height+(Checked && !Expand ? 35. : 0.))*P.K},
                           P.Color(Corner.Back));
        if (Complete)
        {
            Glint(17.,6.+2.*FMath::Sin(3.14*FMath::Min(1.,Age/.58)));
            P.Text(TEXT("ЗАДАНИЕ ВЫПОЛНЕНО"),36,17,16,Corner.Width-97,Gold);
        }
        else P.Text(Title,16,17,16,Corner.Width-87,0xc8dcedff);
        if (N>1) P.Text(FString::Printf(TEXT("%d / %d"),Focus+1,N),Corner.Width-36,17,15,51,Paper,true);
        for (int I=0;I<N;++I)
        {
            if (!Expand && I!=Focus) continue;
            const bool Done=(Mask&(1<<I))!=0;
            const double Y=Expand ? 45.+I*27. : 45.;
            const double X=Expand ? 37. : 16.;
            if (Expand && Done) Glint(Y,5.);
            P.Text(Rows[I],X,Y,I==Focus ? 22. : 18.,Corner.Width-X-13.,
                   I==Focus ? Paper : Muted);
        }
        if (Checked && !Expand)
        {
            int Last=0;
            while (Last+1<N && !(DoneNow&(1<<Last))) ++Last;
            const double Y=Height+19.;
            Glint(Y,5.+2.*FMath::Sin(3.14*Age/1.6));
            P.Text(Rows[Last],37,Y,16.,Corner.Width-50.,Muted);
        }
    }

    enum class EItem { Net, Radio, Jar, Picks };

    // Small silhouettes in oiled wood, linen, brass and smoked glass. All
    // translucent faces share one canvas submission, including the shadows.
    struct FBeltArt
    {
        using V=FVector2D;
        TArray<FCanvasUVTri> Faces;
        double K, AA, Alpha=1.;
        V At;
        explicit FBeltArt(double Scale) : K(Scale), AA(.62/Scale) { Faces.Reserve(2048); }
        FLinearColor Tint(uint32 Ink) const
        {
            FLinearColor C=FFieldPainter::Color(Ink);
            C.A*=float(Alpha);
            return C;
        }
        void Face(V A,V B,V D,FLinearColor L,FLinearColor M,FLinearColor R)
        {
            auto& T=Faces.AddDefaulted_GetRef();
            T.V0_Pos=At+A*K; T.V0_Color=L;
            T.V1_Pos=At+B*K; T.V1_Color=M;
            T.V2_Pos=At+D*K; T.V2_Color=R;
        }
        // Fade to zero coverage across a little over one physical pixel.
        // Keep RGB at the edge so the translucent fringe does not go black.
        void Fringe(V A,V B,V FarA,V FarB,FLinearColor L,FLinearColor R)
        {
            FLinearColor ClearL=L,ClearR=R;
            ClearL.A=ClearR.A=0.f;
            Face(A,FarA,FarB,L,ClearL,ClearR);
            Face(A,FarB,B,L,ClearR,R);
        }
        void Brush(V From,V To,double Width,uint32 Top,uint32 Bottom)
        {
            const V Mid=(From+To)*.5, Axis=(To-From).GetSafeNormal();
            const V Across(-Axis.Y,Axis.X);
            const double Half=(To-From).Size()*.5;
            const double L=FMath::Max(0.,Half-AA), R=FMath::Max(0.,.5*Width-AA);
            // Even the thinnest net threads keep their integrated coverage.
            const float Coverage=float(FMath::Min(1.,Half/AA)*FMath::Min(1.,Width/(2.*AA)));
            auto U=Tint(Top),D=Tint(Bottom);
            U.A*=Coverage; D.A*=Coverage;
            const V A=Mid-Axis*L-Across*R, B=Mid+Axis*L-Across*R;
            const V C=Mid+Axis*L+Across*R, E=Mid-Axis*L+Across*R;
            const V End=Axis*(2.*AA), Side=Across*(2.*AA);
            Face(A,B,C,U,D,D);
            Face(A,C,E,U,D,U);
            Fringe(A,B,A-End-Side,B+End-Side,U,D);
            Fringe(B,C,B+End-Side,C+End+Side,D,D);
            Fringe(C,E,C+End+Side,E-End+Side,D,U);
            Fringe(E,A,E-End+Side,A-End-Side,U,U);
        }
        void Band(double X,double Y,double W,double H,uint32 Top,uint32 Bottom)
        {
            Brush({X+.5*W,Y},{X+.5*W,Y+H},W,Top,Bottom);
        }
        void Thread(V A,V B,double Width,uint32 Ink)
        {
            Brush(A,B,Width,Ink,Ink);
        }
        // A continuous contour avoids seams between separate strokes on the
        // slanted net and jar. Both sides of a ring have their own falloff.
        void Oval(V Mid,V U,V Vt,uint32 Ink,double Rim=0.)
        {
            const double Radius=FMath::Max(U.Size(),Vt.Size());
            const int N=FMath::Clamp(FMath::CeilToInt(11.*FMath::Sqrt(Radius*K)),20,64);
            const double Half=FMath::Max(0.,Rim*.5-AA);
            const double Feather=Rim>0. ? AA : FMath::Min(AA,.8*FMath::Min(U.Size(),Vt.Size()));
            auto InkColor=Tint(Ink);
            if (Rim>0.) InkColor.A*=float(FMath::Min(1.,Rim/(2.*AA)));
            V Prev=Mid,PrevNormal=Mid;
            for (int I=0;I<=N;++I)
            {
                const double Angle=(I%N)*(2.*UE_DOUBLE_PI/N);
                const double Co=FMath::Cos(Angle),Si=FMath::Sin(Angle);
                const V Point=Mid+U*Co+Vt*Si;
                const V Tangent=Vt*Co-U*Si;
                const V Normal=V(Tangent.Y,-Tangent.X).GetSafeNormal();
                if (I)
                {
                    const double Outside=Rim>0. ? Half : -Feather;
                    const V B=Prev+PrevNormal*Outside, C=Point+Normal*Outside;
                    Fringe(B,C,B+PrevNormal*(2.*Feather),C+Normal*(2.*Feather),InkColor,InkColor);
                    if (Rim>0.)
                    {
                        const V A=Prev-PrevNormal*Half, D=Point-Normal*Half;
                        Face(A,B,C,InkColor,InkColor,InkColor);
                        Face(A,C,D,InkColor,InkColor,InkColor);
                        Fringe(D,A,D-Normal*(2.*Feather),A-PrevNormal*(2.*Feather),InkColor,InkColor);
                    }
                    else Face(Mid,B,C,InkColor,InkColor,InkColor);
                }
                Prev=Point;
                PrevNormal=Normal;
            }
        }
        void Icon(EItem Item,bool Named)
        {
            constexpr uint32 Flax=0xf5ebd5ff, Brass=0xe6b56aff, Steel=0xc9c9bfff;
            if (Item==EItem::Net)
            {
                // A slack bag behind the hoop, lashing at the neck.
                Thread({8,42},{30,21},6,0x382317ff);
                Thread({8,41},{30,20},4,0xc28451ff);
                Thread({8,40},{29,20},1.4,0xffdb9aff);
                for (int I=0;I<4;++I)
                    Thread({7.+2*I,39.-2*I},{11.+2*I,43.-2*I},1.4,0x70442aff);
                Thread({14,7},{21,25},1.6,Flax);
                Thread({14,7},{37,7},1.6,Flax);
                for (int I=0;I<5;++I)
                {
                    Thread({15.+4*I,8},{22.+3*I,24.-I},1.,0xefdfbed0);
                    Thread({16.+I,9.+3*I},{36.+I,8.+3*I},1.,0xf5ead2db);
                }
                Oval({32,17},{8,10},{-7,5},0x39271aff,4.);
                Oval({32,16},{8,10},{-7,5},Brass,2.4);
                Thread({25,8},{31,6},1.7,Flax);
                Thread({21,26},{24,23},6,Brass);
            }
            else if (Item==EItem::Radio)
            {
                Thread({34,16},{36,1},4,0x392d23ff);
                Thread({33,14},{35,1},1.7,Steel);
                Band(17,9,7,6,Brass,0x915125ff);
                Band(31,11,6,4,Steel,0x685542ff);
                for (int I=0;I<3;++I) Thread({18.+2*I,10},{18.+2*I,13},.85,0x6a462cff);
                Band(13,13,26,30,0xc3b7a3ff,0x837360ff);
                Band(15,14,22,28,0x48463dff,0x211e19ff);
                Band(12,20,3,9,0xdc8647ff,0xa44b25ff);
                Band(17,16,18,10,0x161b17ff,0x7d7860ff);
                Band(18,17,16,8,0xf6e3a8ff,0xa99d65ff);
                Thread({18.5,17.8},{33.5,17.8},1.,0xfff5dae0);
                Thread({15.7,15},{15.7,40},1.,0xffe6c47b);
                Oval({32.7,13.6},{1.25,0},{0,1.25},0xc5e591ff);
                for (int I=0;I<4;++I) Band(20.+3*I,22.-I,1.7,2.+I,0x52533eff,0x393e2eff);
                for (int I=0;I<4;++I) Band(19,28.+3*I,14,1.4,0xaba493ff,0x776a57ff);
                Band(26,12,4,2,Flax,Brass);
            }
            else if (Item==EItem::Jar)
            {
                Oval({26,38},{13,0},{0,4},0x9ca99eae);
                Band(13,16,26,22,0xc6d4c473,0x75898061);
                for (double S : {-1.,1.})
                {
                    Thread({26.+S*9,11},{26.+S*13,17},2.,Steel);
                    Thread({26.+S*13,16},{26.+S*13,38},2.,Steel);
                }
                Oval({26,38},{13,0},{0,3.8},0xe7ebdede,1.6);
                Band(15,7,22,6,Brass,0x9f6137ff);
                Oval({26,7},{11,0},{0,2.5},0xffd69aff);
                Thread({16,11},{35,11},1.,0xf5c587bf);
                Thread({17,18},{17,25},2.4,Flax);
                Thread({19.5,17},{19.5,22},1.,0xf0faffc2);
                Thread({35.5,18},{35.5,28},1.,0xf0faffa6);
                Thread({34,31},{34,36},1.2,Flax);
                if (Named)
                {
                    Band(14,22,24,11,0xffe9bdff,0xecc88eff);
                    Oval({30,18},{2.5,0},{0,2.5},0xef5034ff);
                }
            }
            else
            {
                Thread({7,35},{35,8},3,Steel);
                Thread({34,8},{39,10},3,Flax);
                Thread({7,35},{21,22},7,0x86552fff);
                Thread({7,34},{21,21},3,Brass);
                Thread({17,42},{43,17},3,Steel);
                Thread({43,18},{40,14},3,Flax);
                Thread({17,42},{29,30},6,0x925930ff);
                Thread({17,41},{29,29},2.5,Brass);
                Oval({10,32},{1.6,0},{0,1.6},Flax);
            }
        }
    };

    void Belt(UCanvas* Canvas,const FWLGFieldKit& Kit,double K) const
    {
        if (K<=0. || Kit.Lowered || Kit.Busy()) return;
        struct FSlot { EItem Item; const TCHAR* Key; const TCHAR* Name; bool Active; };
        FSlot Slots[4]{};
        int Count=0;
        if (Kit.HasNet) Slots[Count++]={EItem::Net,TEXT("1"),TEXT("Сачок"),Kit.ShowNet()};
        if (Kit.HasRadio) Slots[Count++]={EItem::Radio,TEXT("2"),TEXT("Рация"),Kit.ShowRadio()};
        if (Kit.HasNet) Slots[Count++]={EItem::Jar,TEXT("3"),Kit.Stored ? TEXT("БАНка") : TEXT("Банка"),Kit.ShowJar()};
        if (HasPicks) Slots[Count++]={EItem::Picks,nullptr,TEXT("Отмычки"),false};
        if (!Count) return;

        const bool Hint=Kit.HasRadio && (Kit.Open || Kit.ShowRadio());
        const double Focus=Kit.Open ? 1. : FMath::SmoothStep(0.,.55,Kit.Toast);
        // Anchor the four pockets to the bottom edge. Only the wash grows
        // upward, by exactly the space used by the names and the radio hint.
        constexpr double Scale=.75,Step=64.*Scale,Width=4.*Step+28.,Row=48.;
        constexpr double KeyX=12.,KeyY=15.,KeyRadius=12.,Top=2.;
        const double Names=Kit.Open ? 18. : 0., Extra=Names+(Hint ? 20. : 0.);
        const double Left=Kit.HasNet ? 0. : Kit.HasRadio ? .5*Step : 3.*Step;
        auto Pocket=[=](EItem Item)
        {
            // Reserve the outer shoulder for the longer lockpick label.
            return 4.+static_cast<int>(Item)*Step+(Item==EItem::Picks ? 8. : 0.);
        };
        const FFieldPainter P{Canvas,K,Canvas->SizeX-(Width+13.)*K,Canvas->SizeY-(Row+12.)*K};
        const FVector2D Origin(P.X,P.Y);
        FBeltArt Art(K*Scale);
        FLinearColor Back=P.Color(WLGHuntPanel::FTaskCorner::Back);
        Back.A*=float(.74+.26*Focus);
        FWLGIceRim::Wash(Canvas,Origin+FVector2D(Left,-Extra)*K,{(Width-Left)*K,(Row+Extra)*K},Back,.08);
        const double CountX=Kit.Stored>=100 ? 59. : 55.;
        const double CountRadius=Kit.Stored>=100 ? 16.5 : 12.5;
        for (int I=0;I<Count;++I)
        {
            const auto& S=Slots[I];
            const FVector2D Slot=Origin+FVector2D(Pocket(S.Item),Top)*K;
            Art.At=Slot;
            Art.Alpha=S.Active ? 1. : .64+.36*Focus;
            if (S.Active)
            {
                auto Shine=Art.Tint(WLGHuntPanel::Gold),Clear=Shine;
                Shine.A=.52f;
                Clear.A=0.f;
                const FVector2D Mid(32.,29.);
                FVector2D Prev(65.,29.);
                for (int J=1; J<=40; ++J)
                {
                    const double A=J*(UE_DOUBLE_PI/20.);
                    const FVector2D NextVertex=Mid+FVector2D(33.*FMath::Cos(A),30.*FMath::Sin(A));
                    Art.Face(Mid,Prev,NextVertex,Shine,Clear,Clear);
                    Prev=NextVertex;
                }
                Art.Oval({32,54},{3,0},{0,2},Paper);
            }
            Art.At+=FVector2D(S.Key && S.Item!=EItem::Jar ? 10. : 5.,6.)*Art.K;
            Art.Icon(S.Item,Kit.Stored>0);
            Art.At=Slot;
            if (S.Key)
                Art.Oval({KeyX,KeyY},{KeyRadius,0},{0,KeyRadius},S.Active ? Paper : WLGHuntPanel::Ink);
            if (S.Item==EItem::Jar)
                Art.Oval({CountX,44},{CountRadius,0},{0,12.5},WLGHuntPanel::Ink);
        }
        FWLGIceRim::Paint(Canvas,MoveTemp(Art.Faces));
        const uint32 Idle=Focus>.5 ? Paper : Muted;
        for (int I=0;I<Count;++I)
        {
            const auto& S=Slots[I];
            const double X=Pocket(S.Item);
            const FVector2D Slot=Origin+FVector2D(X,Top)*K;
            if (S.Key) WLGStream::RawText(Canvas,S.Key,Slot+FVector2D(KeyX,KeyY)*Art.K,
                17.*K,15.*K,P.Color(S.Active ? WLGHuntPanel::Dark : Idle));
            if (S.Item==EItem::Jar)
            {
                if (Kit.Stored) P.Text(TEXT("БАН"),X+31.*Scale,Top+33.5*Scale,10.,22.*Scale,0x472c1bff,true);
                P.Text(FString::FromInt(Kit.Stored),X+CountX*Scale,Top+44.*Scale,16.,
                       (2.*CountRadius-2.)*Scale,Kit.Stored ? Paper : Idle,true);
            }
            if (Kit.Open)
                P.Text(S.Name,X+.5*Step,-.5*Names,16.,S.Item==EItem::Picks ? 60. : Step-4.,
                       S.Active ? Paper : Muted,true);
        }
        P.Text(TEXT("I"),Width-11.,Row*.5,17,15,Kit.Open ? Paper : Idle,true);
        if (Hint)
            P.Text(TEXT("ПКМ   Проверить связь"),(Left+Width)*.5,10.-Extra,18.,Width-Left-16.,Paper,true);
    }

    void Equipment(UCanvas* C,const FWLGFieldKit& Kit) const
    {
        const double W=C->SizeX,H=C->SizeY,K=FMath::Min(W/950.,H/800.);
        auto Say=[&](const TCHAR* T,double Y)
        {
            WLGStream::Text(C,T,{W*.5,Y},23.*K,W*.85,WLGStream::Snow,true,true);
        };
        // Reserve a line above the decision bar. The jar briefly crosses
        // this line as the left hand lifts it off the belt.
        const double SpeechY=H-122.*K;
        if (Kit.Busy())
        {
            if (Kit.Deciding())
            {
                const FFieldPainter P{C,K,W*.5-282.*K,H-83.*K};
                FWLGIceRim::Wash(C,{P.X,P.Y},{564.*K,62.*K},P.Color(WLGHuntPanel::Ink));
                P.Text(!Kit.CanStore() ? TEXT("Сначала красного") : Kit.Stored ? TEXT("←   В БАНку") : TEXT("←   В банку"),
                       89,24,19,164,Kit.Drag<0. && Kit.CanStore() ? Mint : Paper,true);
                P.Text(Kit.Hold>0. ? TEXT("Веди мышь") : TEXT("Удерживай R"),282,24,17,176,Paper,true);
                P.Text(TEXT("Отпустить   →"),470,24,19,168,Kit.Drag>0. ? Mint : Paper,true);
                P.Box(29,48,506,2,LineInk);
                P.Box(278.+248.*FMath::Clamp(Kit.Drag/46.,-1.,1.),45,8,8,Gold);
            }
        }
        else Belt(C,Kit,K);
        if (Kit.Miss>0.) Say(TEXT("Чатерс ускользнул!"),H*.735);
        else if (Voice>0. && !Kit.Open)
        {
            constexpr const TCHAR* Bots[]={
                TEXT("Денис, да ты играть не умеешь!"),TEXT("Ну и когда Вангеры? Я уже ждать устал!"),
                TEXT("Когда прохождение Baldur’s Gate 3?"),TEXT("Когда прохождение Clair Obscur, Денис?"),
                TEXT("Скипай игру, Денис! Дальше только сложнее."),
                TEXT("Сачок на лёгкой сложности выдали?"),TEXT("Дай сюда мышку, я сам пройду!"),
                TEXT("Чат, вы видели? Он с первого раза попал!")};
            constexpr const TCHAR* Golds[]={
                TEXT("Ой, ты такой милашка вблизи!"),TEXT("Привет, Денис!"),
                TEXT("Дениска-пиписка, хи-хи-хи!"),TEXT("А можно я в кармашке поеду?"),
                TEXT("Щёки холодные! Давай погрею?"),TEXT("У тебя на носу снежинка. Ой, уже две!"),
                TEXT("Я сам в сачок залетел. Обниматься!"),TEXT("Только за крылышки не щекочи, хи-хи!")};
            Say(Kit.Red ? Bots[Line] : Golds[Line],SpeechY);
        }
    }
};
