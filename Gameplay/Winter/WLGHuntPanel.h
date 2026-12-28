#pragma once
#include "WLGHunt.h"

// One layout for drawing and hit testing, measured in viewport pixels.
// Colours are packed sRGB with an alpha byte at the end.
namespace WLGHuntPanel
{
    constexpr unsigned Ink=0x101715f4, Edge=0x77847890, Gold=0xeac17fff, Cream=0xf5f2e7ff,
        Muted=0xb7bcb2ff, Paper=0xedd3a0ff, Dark=0x171d1bff, Alarm=0xff9865ff, Green=0xb7d4a0ff;
    struct FLayout
    {
        double W, H, K, X, Y;
        FLayout(double Width, double Height) : W(Width), H(Height)
        {
            K = W/920. < H/720. ? W/920. : H/720.;
            X = (W-776.*K)*.5;
            Y = H-246.*K;
        }
        int Pick(double PointX, double PointY) const
        {
            if (K<=0.) return -1;
            const double U=(PointX-X)/K, V=(PointY-Y)/K;
            if (U<20. || U>756.) return -1;
            if (V>=87. && V<133.) return 0;
            if (V>=139. && V<185.) return 1;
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

    template<class TPainter>
    void Paint(TPainter& P, const FLayout& L, const FWLGHunt& Q)
    {
        using S = FWLGHunt::EStep;
        if (L.K<=0. || Q.Step==S::Waiting || Q.Step==S::Done || Q.Step==S::Approach) return;
        const double K=L.K;
        if (Q.Lesson())
        {
            if (Q.Step==S::Bait && !Q.CanCatch()) return;
            const bool Dialogue=Q.Step==S::Question || Q.Step==S::Yes || Q.Step==S::Invite;
            const bool Wide=Q.Step==S::Invite;
            const double Width=(Wide ? 686. : Dialogue ? 446. : 393.)*K;
            const double Height=(Wide ? 104. : Dialogue ? 81. : 69.)*K;
            const double X=Dialogue ? (L.W-Width)*.5 : 32.*K;
            const double Y=Dialogue ? L.H-Height-104.*K : 66.*K;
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
            P.Rect(X,Y,Width,Height,Ink);
            P.Rect(X,Y,3.*K,Height,Accent);
            P.Label(Head,X+18.*K,Y+18.*K,15.*K,Width-34.*K,Accent,false);
            P.Label(Line,X+18.*K,Y+(Dialogue ? 49. : 45.)*K,(Dialogue ? 24. : 19.)*K,Width-34.*K,Cream,false);
            if (Wide) P.Label(TEXT("ты же не в Тарков играешь!"),X+18.*K,Y+78.*K,24.*K,Width-34.*K,Cream,false);
            if (Q.Step==S::Practice && Q.Age<7.f)
                P.Label(TEXT("ЛКМ   Поймать золотого чатерса"),X+14.*K,Y+Height+21.*K,18.*K,Width,Cream,false,true);
            return;
        }
        const bool Choice=Q.Step==S::Choose;
        const bool Two=Q.Step==S::Mill || Q.Step==S::Warning;
        const int Height=Choice ? 204 : Two ? 120 : 93;
        const double X=Q.Talking() ? L.X : 34.*K;
        const double Y=Q.Talking() ? L.Y+(204-Height)*K : 75.*K;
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
            Box(0,0,776,1,Edge);
            Box(0,0,4,Height,Gold);
            // Echo the brass spruce on his cap.
            for (int J=0; J<3; ++J)
                for (int Side : {-1,1})
                    Stroke(33,14+5*J,33+Side*(5+2*J),21+5*J,1.8,Gold);
            Stroke(33,19,33,35,1.6,Gold);
            TextAt(TEXT("ЕГЕРЬ"),54,26,19,139,Gold);
            Box(139,25,Choice ? 434 : 612,1,Edge);
            if (Choice) TextAt(TEXT("ВЫБЕРИ ВОПРОС"),592,26,14.7,164,Muted);
            TextAt(Choice && Q.Asked ? TEXT("Что ещё хочешь узнать?") : Caption(Choice?0:Q.Line()),
                   25,60,24.5,722,Cream);
            if (Two) TextAt(Caption(Q.Line(),true),25,90,24.5,722,Cream);
            if (!Choice) return;
            for (int I=0;I<2;++I)
            {
                const double Top=87.+52.*I;
                const bool Enabled=Q.Available(I);
                const bool Focus=Enabled && I==Q.Selected;
                const unsigned Fore=Focus ? Dark : Enabled ? Cream : 0x96a099ff;
                Box(20,Top,736,46,Focus ? Paper : Enabled ? 0x33403bff : 0x212925ff);
                if (Enabled)
                {
                    Box(32,Top+9,28,28,Focus ? Dark : 0x53615bff);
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
        const double TaskHeight=Q.Calling() ? 147. : 116.;
        Box(0,0,369,TaskHeight,Ink);
        Box(0,0,4,TaskHeight,Accent);
        TextAt(Safe ? TEXT("ЗАДАНИЕ ВЫПОЛНЕНО") : TEXT("ЕГЕРЬ   /   ЗАДАНИЕ"),19,19,15,309,Accent);
        // Keep the entire line intact. Only the ink changes in the ambush.
        const double TitleX=X+19*K, TitleH=26*K;
        P.Label(TEXT("Охота на уток"),TitleX,Y+47*K,TitleH,330*K,Cream,false);
        if (Ambush)
        {
            constexpr unsigned Red=0xff4a39ff;
            const double Left=P.PrefixEnd(TEXT("Охота "),TitleX,TitleH);
            const double Right=P.PrefixEnd(TEXT("Охота на"),TitleX,TitleH);
            const double T=Q.Step==S::Reversal ? Q.Age/.34 : 2.;
            const double A=T<1. ? T : 1., B=T<1. ? 0. : T<2. ? T-1. : 1.;
            if (A>0.) P.Rule(Left,Y+54*K,Left+(Right-Left)*A,Y+(54-12*A)*K,3.8*K,Red);
            if (B>0.) P.Rule(Right,Y+52*K,Right-(Right-Left)*B,Y+(52-8*B)*K,2.4*K,Red);
        }
        Box(19,66,330,1,Edge);
        constexpr double Ring[][2]={{0,-8},{5.7,-5.7},{8,0},{5.7,5.7},{0,8},
                                    {-5.7,5.7},{-8,0},{-5.7,-5.7},{0,-8}};
        for (int J=0;J<8;++J)
            Stroke(28+Ring[J][0],90+Ring[J][1],28+Ring[J+1][0],90+Ring[J+1][1],1.7,Accent);
        if (Safe)
        {
            Stroke(24,90,27,93,2,Green);
            Stroke(27,93,32,87,2,Green);
        }
        TextAt(Safe ? TEXT("Ушли от погони!") :
            Run ? TEXT("БЕГИ") : TEXT("найти и поймать сачком утку"),47,90,Run ? 28 : 20,308,Run ? Alarm : Cream);
        if (Q.Step==S::Search)
        {
            Box(47,111,25,23,Gold);
            TextAt(TEXT("E"),59.5,122,17,20,Dark,true);
            TextAt(Q.Calls ? TEXT("Крякнуть ещё раз") : TEXT("Крякнуть в манок"),82,122,18,252,Gold);
        }
        else if (Q.Calling())
            TextAt(Q.Step==S::Listen ? TEXT("Прислушайся…") : TEXT("Иди на голос утки"),47,122,18,287,Gold);
        if (Carry)
            P.Label(TEXT("Чатерсы   •   ты не правильно играешь. Денис!!!"),
                    L.W*.5,L.H-85*K,25*K,785*K,Cream,true,true);
    }
}

