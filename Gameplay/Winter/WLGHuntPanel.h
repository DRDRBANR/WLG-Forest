#pragma once
#include "WLGHunt.h"

// One layout for drawing and hit testing, measured in viewport pixels.
// Colours are packed sRGB with an alpha byte at the end.
namespace WLGHuntPanel
{
    constexpr unsigned Ink=0x081d32ef, Gold=0xd2efffff, Cream=0xf8fcffff,
        Muted=0xc9dceeff, Paper=0xe4f5fffa, Dark=0x10243aff, Alarm=0xffae94ff, Green=0xb3edebff;
    // Dialogues keep their own bottom-centred layout. All objectives use
    // the same safe inset and translucent backing, even on ultrawide screens.
    inline double Ease(double A,double B,double Age)
    {
        const double T=Age<A ? 0. : Age>B ? 1. : (Age-A)/(B-A);
        return T*T*(3.-2.*T);
    }

    struct FTaskCorner
    {
        static constexpr double Width=341.;
        static constexpr unsigned Back=0x07192ce8;
        double K,X,Y;
        FTaskCorner(double W,double H)
        {
            K=W/920. < H/720. ? W/920. : H/720.;
            X=18.*K;
            Y=45.*K;
        }
        // Bring each new objective in from the left, then let it settle.
        void Notify(double Age)
        {
            const double Pop=Ease(0.,.16,Age)*(1.-Ease(.16,.66,Age));
            X-=K*(Width+18.)*(1.-Ease(-.08,.32,Age));
            Y+=K*8.*Pop;
            K*=1.+.085*Pop;
        }
        template<class TPainter>
        void Flash(TPainter& P,double Age,unsigned Accent) const
        {
            const double Pulse=1.-Ease(.18,1.05,Age);
            if (Pulse<=0.) return;
            P.Rect(X,Y,Width*K,56.*K,(Accent&0xffffff00u)|unsigned(16.*Pulse));
        }
    };
    struct FLayout
    {
        double W, H, K, X, Y;
        FLayout(double Width, double Height) : W(Width), H(Height)
        {
            K = W/920. < H/720. ? W/920. : H/720.;
            X = (W-776.*K)*.5;
            Y = H-224.*K;
        }
        static constexpr double RowTop(int I) { return 87.+52.*I; }
        static constexpr double RowHeight=46.;
        static int TalkHeight(const FWLGHunt& Q)
        {
            using S=FWLGHunt::EStep;
            return Q.Step==S::Choose ? 204 : Q.Step==S::Mill || Q.Step==S::Warning ? 120 : 93;
        }
        double TalkY(const FWLGHunt& Q) const { return Y+(204-TalkHeight(Q))*K; }
        int Pick(double PointX, double PointY) const
        {
            if (K<=0.) return -1;
            const double U=(PointX-X)/K, V=(PointY-Y)/K;
            if (U<20. || U>756.) return -1;
            for (int I=0;I<2;++I)
                if (V>=RowTop(I) && V<RowTop(I)+RowHeight) return I;
            return -1;
        }
    };
    inline const TCHAR* Question(int N)
    {
        return N==0 ? TEXT("Где я?") : TEXT("Как добраться до лесопилки?");
    }
    inline const TCHAR* Caption(int N, bool Second = false)
    {
        if (Second)
        {
            if (N==2) return TEXT("За Южным увалом пройдёшь мимо дома, там и лесопилка.");
            if (N==3) return TEXT("Тебе нужно прокачать живучесть, чтобы тут выжить.");
            return TEXT("");
        }
        switch (N)
        {
        case 0: return TEXT("Привет, Партизана тут не встречал?");
        case 1: return TEXT("На берегу озера. Дальше — Южный увал.");
        case 2: return TEXT("Держись берега до саней.");
        case 3: return TEXT("Это место гиблое.");
        case 4: return TEXT("Выполни одно дельце для меня.");
        case 5: return TEXT("Держи манок и сачок. Подмани утку и поймай её.");
        default: return TEXT("");
        }
    }

    inline double CallPulse(const FWLGHunt& Q)
    {
        // Search accepts a fresh E press. Listen, Follow and a held key
        // must never suggest that a second call is available.
        if (Q.Step!=FWLGHunt::S::Search || Q.Held || Q.Calls<=0 || Q.Calls>=FWLGHunt::CallCount) return 0.;
        const double Phase=Q.Age*.82;
        const double T=Phase-int(Phase);
        return Ease(0.,.5,T)*(1.-Ease(.5,1.,T));
    }

    template<class TPainter>
    void Paint(TPainter& P, const FLayout& L, const FWLGHunt& Q)
    {
        using S = FWLGHunt::EStep;
        if (L.K<=0. || Q.Step==S::Waiting || Q.Step==S::Done || Q.Step==S::Approach) return;
        FTaskCorner Corner(L.W,L.H);
        const bool Reverse=Q.Step==S::Reversal;
        const double Age=Q.Step==S::Bait ? Q.Age-.5 : Q.Age;
        const bool Notice=!Q.Talking() && !Reverse && Q.Step!=S::Chase;
        if (Notice) Corner.Notify(Age);
        const double Fly=Reverse ? Ease(1.16,FWLGHunt::RevealSeconds,Q.Age) : 1.;
        const double Centre=1.-Fly;
        const double WidthNow=Corner.Width-175.*Centre;
        if (Reverse)
        {
            const double Scale=1.+Centre*(1.12+.14*(1.-Ease(.0,.18,Q.Age)));
            Corner.X=Corner.X*Fly+Centre*(L.W-WidthNow*Corner.K*Scale)*.5;
            Corner.Y=Corner.Y*Fly+Centre*(L.H-56.*Corner.K*Scale)*.5;
            Corner.K*=Scale;
        }
        const double K=Corner.K;
        if (Q.Lesson())
        {
            if (Q.Step==S::Bait && !Q.CanCatch()) return;
            const bool Dialogue=Q.Step==S::Question || Q.Step==S::Yes || Q.Step==S::Invite;
            const bool Wide=Q.Step==S::Invite;
            const bool Tip=Q.Step==S::Practice && Q.Age<7.f;
            const double Width=(Wide ? 686. : Dialogue ? 446. : Corner.Width)*K;
            const double Height=(Wide ? 104. : Dialogue ? 81. : Tip ? 77. : 56.)*K;
            const double X=Dialogue ? (L.W-Width)*.5 : Corner.X;
            const double Y=Dialogue ? L.H-Height-68.*K : Corner.Y;
            const bool Red=Dialogue && Q.Step!=S::Yes;
            const unsigned Accent=Red ? Alarm : Gold;
            const TCHAR* Head=Red ? TEXT("КРАСНЫЙ ЧАТЕРС") : Dialogue ? TEXT("ДЕНИС") :
                Q.Step==S::Gift ? TEXT("ЕГЕРЬ") : Q.Step==S::Practice ? TEXT("МАНОК") : TEXT("КРАСНЫЙ ЧАТЕРС");
            const TCHAR* Line=Q.Step==S::Gift ? TEXT("Получены манок и сачок") :
                Q.Step==S::Question ? TEXT("Денис, ты дрова ищешь?") :
                Q.Step==S::Yes ? TEXT("Да.") :
                Wide ? TEXT("Тогда идём со мной. Не слушай этого деда,") :
                Q.Step==S::Lead ? TEXT("Иди за красным к объявлению на дереве") :
                Q.Step==S::Bait ? TEXT("[ ЛКМ ]   Поймать чатерса") :
                TEXT("[ E ]   Крякнуть, когда будешь готов");
            if (Dialogue)
            {
                P.Rect(X,Y,Width,Height,Ink);
                P.Label(Head,X+18.*K,Y+18.*K,15.*K,Width-34.*K,Accent,false);
                P.Label(Line,X+18.*K,Y+49.*K,24.*K,Width-34.*K,Cream,false);
                if (Wide) P.Label(TEXT("ты же не в Тарков играешь!"),X+18.*K,Y+78.*K,24.*K,Width-34.*K,Cream,false);
            }
            else
            {
                P.Rect(X,Y,Width,Height,Corner.Back);
                Corner.Flash(P,Age,Accent);
                P.Label(Head,X+15.*K,Y+15.*K,15.*K,310.*K,Muted,false);
                P.Label(Line,X+15.*K,Y+39.*K,21.*K,310.*K,Cream,false);
                if (Tip) P.Label(TEXT("ЛКМ   Поймать золотого чатерса"),X+15.*K,Y+62.*K,17.*K,310.*K,Cream,false);
            }
            return;
        }
        const bool Choice=Q.Step==S::Choose;
        const bool Two=Q.Step==S::Mill || Q.Step==S::Warning;
        const int Height=L.TalkHeight(Q);
        const double X=Q.Talking() ? L.X : Corner.X;
        const double Y=Q.Talking() ? L.TalkY(Q) : Corner.Y;
        auto Box=[&](double A,double B,double W,double H,unsigned C) {
            P.Rect(X+A*K,Y+B*K,W*K,H*K,C);
        };
        auto TextAt=[&](const TCHAR* T,double A,double B,double Size,double Span,unsigned C,bool Centre=false) {
            P.Label(T,X+A*K,Y+B*K,Size*K,Span*K,C,Centre);
        };
        auto Stroke=[&](double A,double B,double U,double V,double Weight,unsigned C) {
            P.Rule(X+A*K,Y+B*K,X+U*K,Y+V*K,Weight*K,C);
        };
        if (Q.Talking())
        {
            Box(0,0,776,Height,Ink);
            // Echo the brass spruce on his cap.
            for (int J=0; J<3; ++J)
                for (int Side : {-1,1})
                    Stroke(33,14+5*J,33+Side*(5+2*J),21+5*J,1.8,Gold);
            Stroke(33,19,33,35,1.6,Gold);
            TextAt(TEXT("ЕГЕРЬ"),54,26,19,139,Gold);
            if (Choice) TextAt(TEXT("ВЫБЕРИ ВОПРОС"),592,26,14.7,164,Muted);
            TextAt(Choice && Q.Asked ? TEXT("Что ещё хочешь узнать?") : Caption(Choice?0:Q.Line()),
                   25,60,24.5,722,Cream);
            if (Two) TextAt(Caption(Q.Line(),true),25,90,24.5,722,Cream);
            if (!Choice) return;
            for (int I=0;I<2;++I)
            {
                const double Top=L.RowTop(I);
                const bool Enabled=Q.Available(I);
                const bool Focus=Enabled && I==Q.Selected;
                const unsigned Fore=Focus ? Dark : Enabled ? Cream : 0xacc4d7ff;
                Box(20,Top,736,L.RowHeight,Focus ? Paper : Enabled ? 0x385b79ad : 0x09233b70);
                if (Enabled)
                {
                    Box(32,Top+9,28,28,Focus ? Dark : 0x213f5fff);
                    TextAt(I==0 ? TEXT("1") : TEXT("2"),46,Top+23,18,21,Focus ? Paper : Cream,true);
                }
                else
                {
                    Stroke(37,Top+23,43,Top+29,2.4,Green);
                    Stroke(43,Top+29,55,Top+16,2.4,Green);
                }
                TextAt(Question(I),76,Top+23,22,537,Fore);
                if (Focus)
                {
                    TextAt(TEXT("E"),700,Top+23,17,21,Dark,true);
                    Stroke(719,Top+23,737,Top+23,2,Dark);
                    Stroke(730,Top+16,737,Top+23,2,Dark);
                    Stroke(730,Top+30,737,Top+23,2,Dark);
                }
            }
            return;
        }
        const bool Safe=Q.Step==S::Safe;
        const bool Carry=Q.Step==S::Carry;
        const bool Ambush=Q.Pursuit() || Carry || Safe || Q.Step==S::Ride;
        const bool Run=Ambush && !Safe;
        const unsigned Accent=Safe ? Green : Run ? Alarm : Gold;
        const double TaskHeight=Q.Calling() ? 77. : 56.;
        if (Reverse) Box(0,0,WidthNow,TaskHeight,0x07121ee5);
        else Box(0,0,WidthNow,TaskHeight,Corner.Back);
        if (Notice) Corner.Flash(P,Age,Accent);
        // Keep the entire line intact. Only the ink changes in the ambush.
        const double TitleH=18*K;
        const double Offset=Reverse ? (WidthNow-P.PrefixEnd(TEXT("Охота на уток"),0.,TitleH)/K)*.5 : 13.;
        const double TitleX=X+(13.+(Offset-13.)*Centre)*K;
        P.Label(TEXT("Охота на уток"),TitleX,Y+16*K,TitleH,244*K,Cream,false);
        if (Ambush)
        {
            constexpr unsigned Red=0xff4a39ff;
            const double Left=P.PrefixEnd(TEXT("Охота "),TitleX,TitleH);
            const double Right=P.PrefixEnd(TEXT("Охота на"),TitleX,TitleH);
            const double T=Reverse ? (Q.Age>.20 ? (Q.Age-.20)/.29 : 0.) : 2.;
            const double A=T<1. ? T : 1., B=T<1. ? 0. : T<2. ? T-1. : 1.;
            if (A>0.) P.Rule(Left,Y+21*K,Left+(Right-Left)*A,Y+(21-9*A)*K,2.7*K,Red);
            if (B>0.) P.Rule(Right,Y+20*K,Right-(Right-Left)*B,Y+(20-6*B)*K,1.9*K,Red);
        }
        if (Safe)
        {
            TextAt(TEXT("ЗАДАНИЕ ВЫПОЛНЕНО"),13,40,16,245,Cream);
        }
        else
        {
            if (Reverse && Q.Age<.52) return;
            TextAt(Run ? TEXT("БЕГИ") : TEXT("найти и поймать сачком утку"),14+49.*Centre,40,Run ? 23 : 21,307,Run ? Alarm : Cream);
        }
        if (Q.Step==S::Search)
        {
            const double Pulse=CallPulse(Q);
            if (Pulse>0.) Box(17,49,188,25,0xffac2500u | unsigned(82.*Pulse));
            const unsigned Warm=0xff0000ffu | (unsigned(192.+54.*Pulse)<<16) | (unsigned(70.+104.*Pulse)<<8);
            const unsigned Key=Q.Calls && !Q.Held && Q.Calls<FWLGHunt::CallCount ? Warm : Paper;
            Box(27.-Pulse,52.-Pulse,21.+2.*Pulse,18.+2.*Pulse,Key);
            TextAt(TEXT("E"),37.5,61,15,17,Dark,true);
            TextAt(Q.Calls ? TEXT("Крякнуть ещё раз") : TEXT("Крякнуть в манок"),56,61,17,232,Key);
        }
        else if (Q.Calling())
            TextAt(Q.Step==S::Listen ? TEXT("Прислушайся…") : TEXT("Иди на голос утки"),14,61,18,305,Cream);
        if (Carry)
            P.Label(TEXT("Чатерсы   •   ты не правильно играешь. Денис!!!"),
                    L.W*.5,L.H-61*K,25*K,785*K,Cream,true,true);
    }
}

