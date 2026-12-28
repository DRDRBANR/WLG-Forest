#pragma once
#include "WLGFieldKit.h"
#include "WLGHuntPanel.h"
#include "WLGStream.h"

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
    static constexpr uint32 Dark=0x101c22e7, Paper=0xfff6ddff, Gold=0xffcf82ff,
        Muted=0xb3c6caff, Mint=0x91e1c4ff, LineInk=0x91bcc147;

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
            Title=TEXT("Дрова для камина"); Rows[0]=TEXT("Войти в амбар лесопилки");
            Rows[1]=TEXT("Взломать замок клетки"); Rows[2]=TEXT("Доставить дрова к саням"); break;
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
        const double Height=56.+(Expand ? 21.*(N-1) : 0.);
        P.Box(0,0,Corner.Width,Height,Corner.Back);
        const bool Confirm=DoneNow && Age<1.05;
        const uint32 Accent=Confirm ? Mint : Gold;
        P.Box(0,0,2,Height,Accent);
        const double Flash=1.-WLGHuntPanel::Ease(.18,1.05,Age);
        if (Flash>0.)
        {
            P.Box(0,0,Corner.Width,Height,(Accent&0xffffff00u)|uint32(37.*Flash));
            P.Box(0,0,Corner.Width,2.*Flash,(Accent&0xffffff00u)|uint32(230.*Flash));
        }
        P.Text(Title,13,16,18,N>1 ? 199 : 244,Paper);
        int Focus=0;
        while (Focus<N-1 && (Mask&(1<<Focus))) ++Focus;
        if (Confirm && !Expand)
            for (int I=0; I<N; ++I) if (DoneNow&(1<<I)) { Focus=I; break; }
        if (N>1) P.Text(FString::Printf(TEXT("%d / %d"),Focus+1,N),239,16,13,42,Gold,true);
        for (int I=0; I<N; ++I)
        {
            if (!Expand && I!=Focus) continue;
            const double Y=40.+(Expand ? I*21. : 0.);
            const bool Done=(Mask&(1<<I))!=0;
            if (Done)
            {
                const bool Recent=Confirm && (DoneNow&(1<<I));
                const double A=Recent ? WLGHuntPanel::Ease(0.,.16,Age) : 1.;
                const double B=Recent ? WLGHuntPanel::Ease(.14,.37,Age) : 1.;
                if (A>0.) P.Rule(13,Y,13+3*A,Y+3.*A,2.,Mint);
                if (B>0.) P.Rule(16,Y+3.,16+6*B,Y+3.-7.*B,2.,Mint);
            }
            else P.Box(15,Y-2.5,5,5,I==Focus ? Gold : Muted);
            const double Slide=!Expand && DoneNow && !Confirm ? 7.*(1.-WLGHuntPanel::Ease(1.05,1.34,Age)) : 0.;
            P.Text(Rows[I],29,Y+Slide,15.5,229,Confirm && (DoneNow&(1<<I)) ? Mint :
                   !Done && I==Focus ? Paper : Muted);
        }
    }

    // Miniatures use the same colours as the actual props. Draw in local
    // canvas units so the mesh, dial and glass stay crisp at any HUD scale.
    enum class EItem { Net, Radio, Jar, Picks };
    static void Icon(const FFieldPainter& P,EItem Item,int Stored)
    {
        if (Item==EItem::Net)
        {
            // Woven bag with a turquoise hoop and a wrapped wooden handle.
            P.Rule(12,40,30,22,5,0x935131ff);
            P.Rule(12,39,29,22,2,0xffc17cff);
            for (int I=0;I<4;++I) P.Rule(11+I*2,37-I*2,15+I*2,41-I*2,1.5,0x673e2dff);
            for (int I=0;I<5;++I)
            {
                P.Rule(17+4*I,8,22+5*I,23,1,0xbbe2e9cb);
                P.Rule(18+I,9+3*I,33+2*I,8+4*I,1,0xd2e7f4d5);
            }
            P.Rule(16,8,34,8,1.5,Paper);
            P.Rule(16,8,22,23,1.5,Paper);
            for (int I=0;I<20;++I)
            {
                auto Rim=[](double T)
                {
                    const double U=9.*FMath::Cos(T),V=4.*FMath::Sin(T);
                    return FVector2D(32.+U+V,17.+U-V);
                };
                const FVector2D A=Rim(UE_PI*I*.1),B=Rim(UE_PI*(I+1)*.1);
                P.Rule(A.X,A.Y,B.X,B.Y,2.7,I<10 ? 0x76eadfff : 0x319994ff);
            }
        }
        else if (Item==EItem::Radio)
        {
            P.Box(32,3,3,13,0xbfd4d9ff);
            P.Box(17,10,6,5,0xe8994aff);
            P.Box(14,14,24,27,0x90adb4ff);
            P.Box(16,15,20,26,0x253848ff);
            P.Box(13,20,3,8,0xfcaa64ff);
            P.Box(19,18,14,8,0x94ebc7ff);
            for (int I=0;I<4;++I) P.Box(21+I*3,23-I,1.5,2+I,0x226e64ff);
            for (int I=0;I<3;++I) P.Box(20,30+I*3,12,1.2,0x859facff);
            P.Box(19,41,14,2,0x5d788bff);
        }
        else if (Item==EItem::Picks)
        {
            // A brass-handled hook and bent tension wrench. Both are passive.
            P.Rule(10,33,37,8,2.4,0xb7d2dbff);
            P.Rule(37,8,42,10,2.4,0xb7d2dbff);
            P.Rule(10,33,23,21,6,0x96602aff);
            P.Rule(10,32,23,20,2,Gold);
            P.Rule(19,40,44,17,2.6,Paper);
            P.Rule(44,17,40,13,2.6,Paper);
            P.Rule(19,40,30,30,5,0xa26b39ff);
            P.Rule(19,39,30,29,1.8,Gold);
        }
        else
        {
            P.Box(16,10,20,5,0xb9e7eaff);
            P.Box(13,16,26,23,0x5998ab93);
            P.Box(16,14,20,2,0xc1e6eaff);
            P.Box(13,16,2,22,0xbddee4ff);
            P.Box(37,16,2,22,0xbddee4ff);
            P.Box(15,38,22,2,0xd2edf4ff);
            P.Box(17,18,2,8,0xecfcffff);
            P.Box(15,7,22,5,0xcf8b4dff);
            P.Box(15,7,22,2,Gold);
            if (Stored)
            {
                P.Box(14,23,24,10,0xffe4b3ff);
                P.Text(TEXT("БАН"),26,28,11,23,0x472c1bff,true);
                P.Box(29,17,4,4,0xff6551ff);
            }
        }
    }

    void Belt(UCanvas* Canvas,const FWLGFieldKit& Kit,double K) const
    {
        // The jar hangs on the belt from the same pickup as the net.
        const int Count=int(Kit.HasRadio)+2*int(Kit.HasNet)+int(HasPicks);
        if (!Count) return;
        const double Width=Count*57.+8.;
        const double Height=Kit.Open ? 81. : 58.;
        const FFieldPainter Plate{Canvas,K,(Canvas->SizeX-Width*K)*.5,Canvas->SizeY-(Height+20.)*K};
        Plate.Box(0,0,Width,Height,0x0c1926a0);
        Plate.Box(4,0,Width-8,1,0xc5e1f254);
        int Index=0;
        auto Slot=[&](EItem Item,const TCHAR* Key,bool Active)
        {
            const double DX=5.+57.*Index++;
            const FFieldPainter P{Canvas,K,Plate.X+DX*K,Plate.Y+5.*K};
            P.Box(0,0,55,48,Active ? 0xffc36d35 : 0x86aec319);
            if (Active) P.Box(6,46,43,2,Gold);
            Icon(P,Item,Kit.Stored);
            if (Item==EItem::Jar)
                P.Text(FString::FromInt(Kit.Stored),46,38,14,17,Gold,true);
            else P.Text(Key,7,9,13,13,Active ? Gold : Paper,true);
            if (Kit.Open)
                P.Text(Item==EItem::Net ? TEXT("Сачок") : Item==EItem::Radio ? TEXT("Рация") :
                       Item==EItem::Picks ? TEXT("Отмычки") : Kit.Stored ? TEXT("БАНка") : TEXT("Банка"),
                       27,62,13,54,Active ? Gold : Paper,true);
        };
        if (Kit.HasNet) Slot(EItem::Net,TEXT("1"),Kit.ShowNet());
        if (Kit.HasRadio) Slot(EItem::Radio,TEXT("2"),Kit.ShowRadio());
        if (Kit.HasNet) Slot(EItem::Jar,TEXT(""),false);
        if (HasPicks) Slot(EItem::Picks,TEXT(""),false);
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
        const double SpeechY=Kit.Busy() ? H-158.*K : H*.72;
        if (Kit.Busy())
        {
            if (Kit.Deciding())
            {
                const FFieldPainter P{C,K,W*.5-282.*K,H-96.*K};
                P.Box(0,0,564,62,Dark);
                P.Text(!Kit.CanStore() ? TEXT("Сначала красного") : Kit.Stored ? TEXT("←   В БАНку") : TEXT("←   В банку"),
                       89,24,19,164,Kit.Drag<0. && Kit.CanStore() ? Mint : Paper,true);
                P.Text(Kit.Hold>0. ? TEXT("Веди мышь") : TEXT("Удерживай R"),282,24,17,176,Gold,true);
                P.Text(TEXT("Отпустить   →"),470,24,19,168,Kit.Drag>0. ? Mint : Paper,true);
                P.Box(29,48,506,2,LineInk);
                P.Box(278.+248.*FMath::Clamp(Kit.Drag/46.,-1.,1.),45,8,8,Gold);
            }
        }
        else if (Kit.Open || Kit.Toast>0.) Belt(C,Kit,FMath::Max(K,FMath::Min(.93,W/680.)));
        if (Kit.Miss>0.) Say(TEXT("Чатерс ускользнул!"),H*.72);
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
