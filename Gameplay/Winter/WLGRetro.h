#pragma once

#include "CoreMinimal.h"
#include "Engine/Canvas.h"
#include "Engine/Texture2D.h"
#include "Misc/Compression.h"
#include "UObject/StrongObjectPtr.h"
#include "WLGWords.h"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundWaveProcedural.h"
#include "WLGSoundMix.h"

// Winter Spark. One unit of collision geometry is one game pixel.
// Six hand-set winter routes, simulated at 40 Hz independent of rendering.
namespace WLGRetro
{
    enum class ESound { Jump, Spark, Duck, Fall, Gate, Finish, Restart, Count };

    struct FPlatform { int Left,Right,Top; };
    struct FPatrol { int Left,Right,Top; };
    struct FPoint { int X,Y; };
    struct FMap
    {
        int Door,Floor;
        FPlatform Ledges[17];
        FPatrol Flock[6];
        FPoint Lights[5];
    };

    inline constexpr FMap Routes[]={
        // The bay. Learn the jump over small cracks and meet a lone duck.
        {823,174,{{0,154,184},{186,321,168},{360,542,187},{586,691,155},{735,887,174},
                   {234,293,124},{425,491,143},{622,671,113}},
                 {{398,503,187}},
                 {{87,127},{260,89},{458,105},{648,79},{759,116}}},
        // The trestle. There are two ways over the first frozen pool.
        {945,151,{{0,123,185},{171,269,154},{324,483,182},{523,601,154},{657,744,131},
                   {800,899,178},{874,1010,151},{205,292,194},{360,434,137},{716,777,94}},
                 {{351,451,182},{822,873,178}},
                 {{100,126},{217,100},{394,103},{591,98},{747,55}}},
        // Blue ravine. High footholds across a deep hollow.
        {1068,165,{{0,110,174},{169,255,140},{316,394,106},{460,572,157},{615,771,190},
                    {831,879,154},{921,988,122},{1025,1132,165},{474,548,111},{672,745,145}},
                  {{189,236,140},{656,741,190},{943,973,122}},
                  {{75,113},{341,55},{513,76},{715,103},{855,98}}},
        // The old ferry. Bounce from a duck to reach the tall bank.
        {1120,137,{{0,155,182},{196,318,153},{372,525,186},{556,708,113},{747,818,147},
                    {861,997,176},{1048,1190,137},{230,287,111},{890,955,133}},
                  {{428,475,186},{604,677,113},{900,960,176}},
                  {{95,123},{259,75},{637,62},{773,94},{919,97}}},
        // Violet cliffs. A low route beneath the split ridge and a ladder out.
        {1260,166,{{0,120,190},{165,246,154},{294,394,117},{430,574,152},{619,681,185},
                    {742,872,170},{919,976,134},{1029,1102,100},{1150,1325,166},
                    {279,357,192},{371,450,189},{474,546,109},{803,869,128},{1168,1225,122}},
                  {{185,224,154},{466,539,152},{774,839,170},{1051,1081,100}},
                  {{200,92},{337,61},{512,70},{838,83},{1201,82}}},
        // The northern lights. Two duck lifts and an icy staircase home.
        {1429,151,{{0,133,173},{187,365,192},{389,523,118},{576,641,145},{706,770,174},
                    {833,1020,190},{1051,1175,114},{1225,1297,153},{1344,1495,151},
                    {422,488,79},{601,655,103},{1233,1284,111}},
                  {{264,311,192},{469,505,118},{892,951,190},{1098,1146,114},{1371,1409,151}},
                  {{53,110},{468,48},{640,55},{1155,47},{1259,72}}}
    };

    // The exported character poses and lights remain in the original atlas.
    // The free half of this runtime sheet holds the six winter skies, props
    // and key legends. No disk reads or texture uploads during play.
    constexpr int Side=1024;
    inline int SkyX(int Stage) { return Stage<4 ? 512 : 0; }
    inline int SkyY(int Stage) { return Stage<4 ? Stage*244 : 512+(Stage-4)*244; }
    struct FArt
    {
        using RGB=std::uint32_t;
        std::uint8_t* Data;
        int OX=0,OY=0;
        static RGB Blend(RGB A,RGB B,double T)
        {
            T=std::clamp(T,0.,1.);
            RGB Out=0;
            for (int I=0;I<=16;I+=8) Out|=static_cast<RGB>(((A>>I)&255)*(1.-T)+((B>>I)&255)*T)<<I;
            return Out;
        }
        void Pixel(int X,int Y,RGB C)
        {
            const int P=((Y+OY)*Side+X+OX)*4;
            Data[P]=std::uint8_t(C); Data[P+1]=std::uint8_t(C>>8);
            Data[P+2]=std::uint8_t(C>>16); Data[P+3]=255;
        }
        void Box(int X,int Y,int W,int H,RGB C)
        {
            for (int J=Y;J<Y+H;++J) for (int I=X;I<X+W;++I) Pixel(I,J,C);
        }
        void Sky(int N)
        {
            OX=SkyX(N); OY=SkyY(N);
            struct FPalette { RGB Zenith, Dusk, Glow, Pine, Lake; };
            constexpr FPalette Set[]={
                {0x151545,0xf299bb,0x68faed,0x23356e,0x141941},
                {0x132246,0x58bee3,0x67ffb1,0x194368,0x112540},
                {0x301557,0xe68c97,0xff88a9,0x472766,0x271739},
                {0x081b4c,0x6382be,0x39e9e7,0x15336b,0x0d1637},
                {0x2a1549,0xf7a475,0xe695ff,0x382456,0x20153c},
                {0x0d1235,0xa899db,0x6fffbe,0x203c66,0x15143d}
            };
            const auto& P=Set[N];
            const int Moon[]={296,105,334,155,251,326};
            const int MX=Moon[N],MY=54+(N%3)*6;
            for (int X=0;X<432;++X)
            {
                const double Veil=24.+10.*std::sin(X*.035+N)+8.*std::cos(X*.058-N)+4.*std::sin(X*.21);
                const int Ridge=86+int(24.*std::sin(.041*X+N)+13.*std::sin(.068*X-N)+3.*std::sin(.32*X));
                for (int Y=0;Y<221;++Y)
                {
                    RGB C=Blend(P.Zenith,P.Dusk,(Y/2)*.018);
                    const int DX=X-MX,DY=Y-MY,R2=DX*DX+DY*DY;
                    if (Y<Veil+8.)
                    {
                        const double Ray=.51+.17*std::cos(.4*X)+.095*std::sin(X*1.4);
                        C=Blend(C,P.Glow,Ray*(1.-std::abs(Veil-Y)/27.)*std::min(1.,(Veil+8.-Y)*.125));
                    }
                    if (R2<3000) C=Blend(C,0xffd385,.57*(1.-R2/3000.));
                    if (R2<21*21) C=R2<18*18 ? 0xfff1bd : 0xffd080;
                    if (Y>Ridge)
                    {
                        const int Snow=4+((X+Y*2+N*7)%17)/2;
                        C=Y<Ridge+Snow ? Blend(P.Dusk,0xfffaeb,.6) :
                            Blend(P.Pine,P.Dusk,.25+.22*std::sin((X+Y/2)*.12));
                    }
                    if (Y>118+12*std::sin(X*.029+N))
                        C=Blend(P.Pine,P.Dusk,.21);
                    if (Y>=165) C=Blend(P.Pine,P.Lake,(Y-165.)/31.);
                    Pixel(X,Y,C);
                }
            }
            unsigned Seed=512u+unsigned(N);
            auto Dice=[&](unsigned Max) { Seed=1664525u*Seed+1013904223u; return int((Seed>>8)%Max); };
            for (int I=0;I<106;++I)
            {
                const int X=2+Dice(428),Y=3+Dice(69);
                if (I%17==0) { Box(X,Y-2,1,5,0xffecb2); Box(X-1,Y,3,1,0xffecb2); }
                else Pixel(X,Y,0xc0e2f5);
            }
            for (int I=0;I<2;++I)
                for (int X=0;X<432;X+=3+Dice(5))
                {
                    const int Tip=108+I*18+int(7.*std::sin(X/14.+N))-Dice(25);
                    const RGB C=I ? P.Pine : Blend(P.Pine,P.Dusk,.10);
                    for (int Y=Tip;Y<165;++Y)
                    {
                        const int D=std::min(12,(Y-Tip)/6-(Y-Tip)%9/5);
                        const int L=std::max(0,X-D);
                        Box(L,Y,std::min(432,X+D+1)-L,1,C);
                    }
                }
            for (int X=0;X<432;++X)
            {
                const int Line=156+int(2.*std::sin(X*.028)+2.*std::sin(X*.07));
                Box(X,Line,1,166-Line,Blend(P.Pine,P.Lake,.69));
                Box(X,Line,1,1+Dice(3),Blend(P.Pine,P.Dusk,.39));
            }
            for (int I=0;I<220;++I)
            {
                const int Y=165+Dice(55),X=Dice(415);
                Box(X,Y,2+Dice(15),1,Blend(P.Lake,std::abs(X-MX)<23 ? P.Dusk : P.Glow,.12+Dice(7)*.035));
            }
            Box(0,221,432,22,0x0d112d); Box(0,221,432,1,0x51628d);
            for (int X:{5,169,384}) Box(X,4,X==169 ? 94 : 43,16,0x111436);
            for (int X:{20,119,259,365}) Box(X-4,226,X==20 ? 25 : X==119 ? 44 : 14,13,0xffde90);
        }
        void Scenery()
        {
            constexpr RGB Ink=0x100f31, Snow=0xdcfaff, Cold=0x7ecde5;
            OX=944; OY=0;
            Box(25,34,6,66,0x12112d);
            Box(25,75,2,23,0x35315b);
            Box(7,96,43,4,0x131638);
            for (int X=1;X<55;++X)
            {
                const int Y=93+std::abs(X-28)/6+(X*X%3);
                Box(X,Y,1,101-Y,0x1d214a); Box(X,Y,1,2,0x657ab7);
            }
            unsigned Seed=4873;
            auto Dice=[&](unsigned Max) { Seed=1664525u*Seed+1013904223u; return int((Seed>>8)%Max); };
            for (int I=6;I>=0;--I)
            {
                const int Radius=6+3*I;
                for (int SideSign : {-1,1})
                {
                    for (int X=0;X<=Radius;++X)
                    {
                        const int Tip=X*X/(Radius+9);
                        const int U=27+SideSign*X;
                        const int A=1+9*I+X/2+Tip+Dice(4);
                        const int H=5+(Radius-X)*9/Radius+Dice(5);
                        Box(U,A,1,H+2,0x09193c);
                        Box(U,A,1,H-1,SideSign>0 ? 0x134564 : 0x115573);
                        Box(U,A,1,2+Dice(4),0x3577a0);
                        Box(U,A,1,2+Dice(3),SideSign>0 ? 0x62a0cb : 0x87c9de);
                        if (Dice(5)) Box(U,A,1,1+Dice(2),0xd3f7ff);
                        if (X%5==1 && X<Radius-1)
                        {
                            Box(U+SideSign,A+4,2,3,0x18446e);
                            Box(U+SideSign,A+4,2,1,0x6bb2cd);
                        }
                    }
                }
            }
            OY=104;
            Box(10,26,54,39,Ink);
            for (int I=0;I<7;++I)
            {
                Box(12,28+5*I,50,4,0x934135);
                Box(12,28+5*I,50,1,0xe47939);
            }
            Box(50,9,9,24,Ink); Box(51,9,6,20,0xa13d28); Box(48,9,13,4,Snow);
            for (int X=-35;X<=35;++X)
            {
                const int Y=1+std::abs(X)*4/5;
                Box(37+X,Y,1,9,Ink); Box(37+X,Y,1,6,Cold);
                Box(37+X,Y,1,4,Snow);
            }
            Box(27,30,20,35,Ink); Box(29,32,16,33,0xea7834); Box(31,33,12,32,0xffc658);
            Box(32,34,10,31,0xffec9c); Box(31,33,12,1,0xfff6d5);
            for (int X:{14,49})
            {
                Box(X,38,11,15,Ink); Box(X+1,39,9,12,0xffc541);
                Box(X+5,38,1,15,0x733125); Box(X,44,11,1,0x733125);
                Box(X-1,52,13,2,Snow);
            }
            Box(7,63,20,2,Snow); Box(47,63,20,2,Snow);
            for (int I=0;I<2;++I)
            {
                OY=176+I*84;
                Box(0,0,52,I ? 13 : 82,Ink);
                if (!I)
                {
                    for (int Y=8;Y<82;++Y)
                    {
                        const int Depth=Y-8;
                        for (int X=0;X<52;++X)
                        {
                            const int Fold=(X+Y/6+int(1.7*std::sin(.2*Y)))%13;
                            const RGB C=Fold<3 ? 0x35418b : Fold<7 ? 0x253168 : 0x1a1b50;
                            Pixel(X,Y,Blend(C,Ink,Depth/56.));
                        }
                    }
                    for (int J=0;J<19;++J)
                    {
                        const int X=Dice(49),Y=Dice(38)+11;
                        Box(X,Y,1,2+Dice(4),0x384480);
                        if (J%4==0) Box(X+1,Y+1,1,1,0x889cd5);
                    }
                }
                for (int X=0;X<52;++X)
                {
                    const int Gap=6+(X*X+3*X)%5;
                    if (I) Box(X,6,1,5,X%9 ? 0x934536 : 0x451e33);
                    if ((X%13<3 && X<43) || X%17==1 || X==23)
                    {
                        const int Tip=Gap+(X*X%9)+2+(I ? 0 : Dice(9));
                        Box(X,4,1,Tip,0x4267b1); Box(X,5,1,Tip-2,0x96edff);
                    }
                    Box(X,0,1,Gap,0x5683dc);
                    Box(X,0,1,Gap-3,Cold); Box(X,0,1,3,Snow);
                }
            }
        }
        void Ducks()
        {
            constexpr const char* Bird[]={
                ".............xxxxxx....",
                "............xwwgwwgx...",
                "...........xwgggggggx..",
                "...........xggggwkwgx..",
                "...........xgggggggxyyy",
                "...........xggggggxooo.",
                "xx.........xggggggx....",
                "xaxxxxxxxx.xwwwwwx.....",
                ".xwawaaaaxxoobbbbx.....",
                ".xwwaaaaaaaxbbbbbxx....",
                "..xwraaaaaaxbbbbbx.....",
                "..xrrraaaaxwbbbbwxx....",
                "...xrrrrrxwwwwwwrx.....",
                "....xrrrrrrrrrrrx......",
                ".....xxxxxxxxxxx......."
            };
            for (int I=0;I<4;++I)
            {
                OX=944; OY=300+I*24;
                const int Squash=I==3 ? 9 : 0;
                for (int Y=0;Y<15;++Y)
                    for (int X=0;X<23;++X)
                    {
                        const char C=Bird[Y][X];
                        if (C=='.') continue;
                        const RGB Color=C=='x' || C=='k' ? 0x100f31 : C=='w' ? 0xfff1de :
                            C=='g' ? 0x269683 : C=='y' ? 0xffcd48 : C=='o' ? 0xe57525 :
                            C=='b' ? 0xae4a24 : C=='a' ? 0xa28469 : 0x574260;
                        Pixel(X+2,1+Squash+(I==3 ? Y/2 : Y+(I==1)),Color);
                    }
                for (int K=0;K<2;++K)
                {
                    const int DX=K ? 1 : -1;
                    const int X=12+DX*(I==1 ? 2 : 4), Y=I==K*2 ? 17 : 18;
                    Box(X,15,2,Y-14,0xef9228); Box(X,Y,5,1,0xffd350);
                }
            }
        }
        inline static constexpr wchar_t Letters[]=L" АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЫЬЭЮЯABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789/!";
        static int Glyph(wchar_t C)
        {
            for (int I=0;Letters[I];++I) if (Letters[I]==C) return I;
            return 0;
        }
        void Stamp()
        {
            constexpr std::uint64_t Bits[]={
                0x00000000000000ULL,0x0e11111f111111ULL,0x1f10101e11111eULL,0x1e11111e11111eULL,0x1f101010101010ULL,
                0x0e0a0a0a0a1f11ULL,0x1f10101e10101fULL,0x0a001f101e101fULL,0x1515150e151515ULL,0x1e01010e01011eULL,
                0x11111315191111ULL,0x0a041113151911ULL,0x11121418141211ULL,0x0f090909090911ULL,0x111b1511111111ULL,
                0x1111111f111111ULL,0x0e11111111110eULL,0x1f111111111111ULL,0x1e11111e101010ULL,0x0f10101010100fULL,
                0x1f040404040404ULL,0x11110a04040810ULL,0x041f15151f0404ULL,0x11110a040a1111ULL,0x1212121212121fULL,
                0x1111110f010101ULL,0x1515151515151fULL,0x15151515151f01ULL,0x1111111d15151dULL,0x1010101e11111eULL,
                0x0e11010701110eULL,0x1215151d151512ULL,0x0f11110f050911ULL,0x0e11111f111111ULL,0x1e11111e11111eULL,
                0x0f10101010100fULL,0x1e11111111111eULL,0x1f10101e10101fULL,0x1f10101e101010ULL,0x0f10101311110fULL,
                0x1111111f111111ULL,0x1f04040404041fULL,0x0702020202120cULL,0x11121418141211ULL,0x1010101010101fULL,
                0x111b1511111111ULL,0x11191515131111ULL,0x0e11111111110eULL,0x1e11111e101010ULL,0x0e11111115120dULL,
                0x1e11111e141211ULL,0x0f10100e01011eULL,0x1f040404040404ULL,0x1111111111110eULL,0x11111111110a04ULL,
                0x11111111151b11ULL,0x11110a040a1111ULL,0x11110a04040404ULL,0x1f01020408101fULL,0x0e11131519110eULL,
                0x040c040404040eULL,0x0e11010204081fULL,0x1e01010e01011eULL,0x02060a121f0202ULL,0x1f10101e01011eULL,
                0x0708101e11110eULL,0x1f010204080808ULL,0x0e11110e11110eULL,0x0e11110f01021cULL,0x01010204081010ULL,
                0x04040404040004ULL
            };
            static_assert(sizeof(Bits)/sizeof(Bits[0])+1==sizeof(Letters)/sizeof(Letters[0]));
            constexpr RGB Ink[]={0xfff5e1,0x15132f,0xffda73};
            OX=944; OY=420;
            for (int I=0;Letters[I];++I)
                for (int J=0;J<3;++J)
                    for (int Y=0;Y<7;++Y)
                        for (int X=0;X<5;++X)
                            if ((Bits[I]>>((6-Y)*8+4-X))&1)
                                Pixel((I%10)*8+X,(I/10)*9+Y+J*72,Ink[J]);
            OX=0; OY=393;
            Box(0,0,234,43,0x0d112d);
            Box(0,0,234,1,0xdbbc8a); Box(0,42,234,1,0xdbbc8a);
        }
        void Build()
        {
            for (int N=0;N<6;++N) Sky(N);
            Scenery(); Ducks(); Stamp();
        }
    };

    struct FGame
    {
        static constexpr int Width=432,Height=243,Levels=int(sizeof(Routes)/sizeof(Routes[0]));
        int Stage=0, Frame=0, X=28, Face=1, Lives=3, Found=0, Count=0;
        int Grace=3, Buffer=0, Shield=0, Crossing=0, Events=0;
        int Flat[6]{},Flash[5]{};
        int LaunchX=0, LaunchY=0, LaunchFrame=-20;
        double Y=184., VY=0., Accum=0.;
        bool Grounded=true, Moving=false, Won=false, JumpPending=false;

        const FMap& Map() const { return Routes[Stage]; }
        void Cue(ESound Effect) { Events|=1<<int(Effect); }
        void Load(int Level)
        {
            *this=FGame{};
            Stage=Level;
            Y=Map().Ledges[0].Top;
        }
        int PatrolX(int I,bool& Left) const
        {
            const auto& D=Map().Flock[I];
            const int Span=D.Right-D.Left;
            const int T=(Frame*(3+I%2)/4+17*I)%(2*Span);
            Left=T>=Span;
            return D.Left+(Left ? 2*Span-T : T);
        }
        void Hop(double Velocity)
        {
            VY=Velocity;
            Grace=Buffer=0;
            Grounded=false;
            LaunchFrame=Frame; LaunchX=X; LaunchY=int(Y);
        }
        void Lose()
        {
            --Lives;
            Cue(ESound::Fall);
            X=28; Y=Map().Ledges[0].Top; VY=0.;
            Grounded=true; Moving=false; Face=1;
            Grace=3; Buffer=0; Shield=44; LaunchFrame=-20;
            for (int& Down:Flat) Down=0;
        }
        void Step(int Direction,bool Jump)
        {
            ++Frame;
            if (Won || Lives==0) return;
            if (Crossing)
            {
                if (--Crossing==0)
                {
                    const double Time=Accum;
                    const int Audio=Events;
                    Load(Stage+1);
                    Accum=Time; Events=Audio;
                }
                return;
            }
            if (Shield>0) --Shield;
            if (Jump) Buffer=4;
            if (Grounded) Grace=3;
            if (Buffer && Grace)
            {
                Hop(-4.92);
                Cue(ESound::Jump);
            }
            if (Buffer) --Buffer;
            if (Grace) --Grace;
            Moving=Direction!=0;
            if (Moving) Face=Direction;
            X=std::clamp(X+3*Direction,13,Map().Door+28);
            const double OldY=Y;
            VY+=.24;
            Y+=VY;
            if (Y<54.) { Y=54.; VY=0.; }
            Grounded=false;
            // Snow shelves are one-way. A jump can pass their underside.
            for (const auto& P:Map().Ledges)
                if (P.Right && X>=P.Left-4 && X<P.Right+4 && OldY<=P.Top && Y>=P.Top)
                {
                    Y=P.Top;
                    VY=0.;
                    Grounded=true;
                }
            if (Y>Height+18) { Lose(); return; }
            for (int I=0;I<6;++I)
            {
                const auto& D=Map().Flock[I];
                if (!D.Right) break;
                if (Flat[I]) { --Flat[I]; continue; }
                bool Left=false;
                const int Dist=std::abs(X-PatrolX(I,Left));
                if (Dist>16) continue;
                if (VY>=0. && OldY<=D.Top-14 && Y>=D.Top-17 && Y<=D.Top+1)
                {
                    Y=D.Top-17;
                    Flat[I]=54;
                    Hop(-6.60);
                    Cue(ESound::Duck);
                }
                else if (Dist<=13 && Y>D.Top-14 && Y-25.<D.Top && !Shield)
                {
                    Lose();
                    return;
                }
            }
            for (int I=0;I<5;++I)
            {
                if (Flash[I]) --Flash[I];
                const auto& S=Map().Lights[I];
                if (!(Found&(1<<I)) && std::abs(S.X-X)<=10 && Y-34.<=S.Y && S.Y<=Y+3.)
                {
                    Found|=1<<I; ++Count;
                    Flash[I]=18;
                    Cue(ESound::Spark);
                }
            }
            // The cabin is always open. Sparks are a bonus, never a lock.
            if (Grounded && X>=Map().Door-8 && Y==Map().Floor)
            {
                Moving=false;
                Won=Stage+1==Levels;
                if (!Won) Crossing=38;
                Cue(Won ? ESound::Finish : ESound::Gate);
            }
        }

        void Tick(float Dt,bool Left,bool Right,bool JumpPressed,bool RestartPressed)
        {
            if (RestartPressed) { Load(Stage); Cue(ESound::Restart); return; }
            JumpPending|=JumpPressed;
            Accum+=std::clamp(double(Dt),0.,.25)*40.;
            while (Accum+1.e-6>=1.)
            {
                Accum-=1.;
                if (std::abs(Accum)<1.e-6) Accum=0.;
                Step(int(Right)-int(Left),JumpPending);
                JumpPending=false;
            }
        }

        template<class FBlit> void Paint(FBlit Blit,bool English,bool Attract=false) const
        {
            const int View=std::clamp(X-146,0,Map().Door+59-Width);
            const int SX=SkyX(Stage),SY=SkyY(Stage);
            Blit(0,0,SX,SY,Width,Height);
            for (int I=0;I<8;++I)
            {
                const int U=I*126-View/4-28+int(42.*std::sin(I*2.7+Stage));
                if (U>-55 && U<Width) Blit(U,62,944,0,55,101);
            }
            for (int I=0;I<56;++I)
            {
                const int U=(Width*2+I*67-View/5+int(4.*std::sin(Frame*.03+I)))%Width;
                const int V=(I*29+Frame/(2+I%4))%218;
                if (I%13==1) Blit(U-1,V-2,448,26,3,5);
                else Blit(U,V,448+I%3,24,1,1);
            }
            for (const auto& P:Map().Ledges)
            {
                if (!P.Right || P.Right<=View || P.Left>=View+Width) continue;
                const bool Bridge=P.Top<161 && P.Right-P.Left<122;
                for (int U=P.Left;U<P.Right;U+=52)
                {
                    const int Span=std::min(52,P.Right-U);
                    Blit(U-View,P.Top,944,Bridge ? 260 : 176,Span,Bridge ? 25 : 82);
                    if (!Bridge && P.Top+82<221)
                        Blit(U-View,P.Top+82,944,232,Span,221-P.Top-82);
                }
            }
            const int Door=Map().Door-View, Floor=Map().Floor;
            if (Door<Width+40)
            {
                Blit(Door-37,Floor-65,944,104,75,65);
                for (int I=0;I<4;++I)
                {
                    const int V=(Frame/2+I*10)%40;
                    Blit(Door+16+V/3+int(2.*std::sin(V*.3)),Floor-60-V,448,32,1+V%3,2);
                }
            }
            for (int I=0;I<6;++I)
            {
                const auto& D=Map().Flock[I];
                if (!D.Right) break;
                bool Left=false;
                const int U=PatrolX(I,Left)-View;
                if (U< -20 || U>Width+20) continue;
                const int Phase=(Frame/5+I)%4;
                const int Pose=Flat[I] ? 3 : Phase==3 ? 1 : Phase;
                if (Flat[I]<18 || Flat[I]%6<4) Blit(U-13,D.Top-19,944,300+24*Pose,26,19,Left);
                if (Flat[I]) Blit(U-1,D.Top-24+(Frame/6)%3,452,26,3,5);
            }
            for (int I=0;I<5;++I)
            {
                const int U=Map().Lights[I].X-View,V=Map().Lights[I].Y;
                if (U< -27 || U>Width+27) continue;
                if (!(Found&(1<<I)))
                    Blit(U-10,V-10+int(std::round(2.*std::sin(Frame/7.+I))),((Frame+I*6)%32<8) ? 470 : 448,0,21,21);
                if (Flash[I])
                    for (int J=0;J<7;++J)
                    {
                        const double T=J*.8976+Flash[I]*.075;
                        Blit(U+int((20-Flash[I])*std::cos(T)),V+int((20-Flash[I])*std::sin(T)),452,26,3,5);
                    }
            }
            const int Age=Frame-LaunchFrame;
            if (Age<18)
                for (int I=0;I<10;++I)
                {
                    const int DX=int(std::round((I%5-2)*Age*.55));
                    const int DY=int(std::round((I%4+1)*Age*(18-Age)*.046));
                    Blit(LaunchX-View+DX,LaunchY-DY,448,32,1+I%3,1+I%2);
                }
            const int Hero=X-View,Foot=int(std::round(Y));
            if (Lives>0)
            {
                const int Many=Won ? 7 : 2+Count/2;
                for (int I=0;I<Many;++I)
                {
                    const double A=Frame*(.041+.004*I)+6.283185307*I/Many;
                    const int U=std::clamp(Hero+int((34.+8.*std::sin(Frame*.023+I))*std::cos(A)),10,Width-11);
                    const int V=std::max(28,Foot-43+int(17.*std::sin(A)+5.*std::sin(1.7*A+I)));
                    const int Wing=(Frame+I*2)%6;
                    Blit(U-36,V-23,256+64*(Wing%3),48+48*(Wing/3),60,47);
                    for (int J=1;J<=3;++J)
                        Blit(U+int(J*4.*std::sin(A)),V-int(J*2.5*std::cos(A)),452,27,2,2);
                }
                constexpr int Stride[]={2,2,2,3,4,5,5,5,6,6};
                const int Pose=!Grounded ? 1 : Moving ? Stride[Frame%10] : 0;
                const int Sprite=Pose*5+2+int(std::round(1.7*std::sin(Frame*.4)));
                if (!Shield || Shield%6<4)
                    Blit(Hero-(Face>0 ? 32 : 27),Foot-40,64*(Sprite%8),146+48*(Sprite/8),60,48,Face<0);
            }
            if (Attract) return;
            auto Text=[&](int U,int V,const wchar_t* String,int Color=0)
            {
                for (;*String;++String,U+=6)
                {
                    const int G=FArt::Glyph(*String);
                    if (G) Blit(U,V,944+(G%10)*8,420+9*(G/10)+72*Color,5,7);
                }
            };
            Blit(0,0,SX,SY,Width,21);
            Blit(9,7,256,12*Lives,34,9);
            const wchar_t Number[]={wchar_t(L'1'+Stage),L'/',L'6',0};
            const wchar_t Prize[]={wchar_t(L'0'+Count),0};
            Text(179,8,English ? L"STAGE" : L"УРОВЕНЬ");
            Text(234,8,Number,2);
            Blit(386,1,448,0,21,21);
            Text(412,8,Prize,2);
            if (Won || !Lives || Crossing)
            {
                Blit(99,67,0,393,234,43);
                const wchar_t* Head=!Lives ? (English ? L"OUT OF HEARTS" : L"ЖИЗНИ КОНЧИЛИСЬ") :
                    Won ? (English ? L"HOME AT LAST!" : L"ВОТ И ДОМА!") :
                    (English ? L"STAGE CLEAR" : L"УРОВЕНЬ ПРОЙДЕН");
                const wchar_t* Hint=Crossing ? (English ? L"ONWARD!" : L"ВПЕРЁД!") :
                    (English ? L"R RETRY    E EXIT" : L"R СНАЧАЛА    E ВЫХОД");
                auto Line=[&](int V,const wchar_t* S,int Ink)
                {
                    int N=0; while(S[N]) ++N;
                    Text(Width/2-N*3,V,S,Ink);
                };
                Line(78,Head,2); Line(94,Hint,0);
            }
            Blit(0,221,SX,SY+221,Width,22);
            Text(20,229,L"A D",1); Text(47,229,English ? L"WALK" : L"ХОДЬБА");
            Text(119,229,English ? L"SPACE" : L"ПРОБЕЛ",1); Text(168,229,English ? L"JUMP" : L"ПРЫЖОК");
            Text(259,229,L"R",1); Text(275,229,English ? L"RESTART" : L"СНАЧАЛА");
            Text(365,229,L"E",1); Text(381,229,English ? L"EXIT" : L"ВЫХОД");
        }
    };
    // Silent cabinet loop. Play back a short input sequence on the ferry
    // using a private simulation. Its score, sound events and lives are local.
    struct FAttract
    {
        static constexpr int Width=336,Height=219,First=169,Last=369;
        FGame Run;
        double Time=0.;
        FAttract() { Rewind(); }
        void Rewind()
        {
            Run.Load(3);
            Run.Frame=First;
            Run.X=319;
            Run.Y=Run.Map().Ledges[1].Top;
        }
        bool Advance(double Dt)
        {
            Time+=std::clamp(Dt,0.,.25)*40.;
            // 20 visible frames per second, two real physics ticks per frame.
            if (Time<2.) return false;
            while (Time>=2.)
            {
                Time-=2.;
                for (int I=0;I<2;++I)
                {
                    const int F=Run.Frame;
                    Run.Step(F<251 || F>=260,F==First || F==265 || F==325);
                    if (Run.Frame==Last) Rewind();
                }
            }
            return true;
        }

        void Render(const std::uint8_t* Sheet,std::uint8_t* Output,bool English) const
        {
            auto Blit=[&](int U,int V,int SX,int SY,int DX,int DY,bool Flip=false)
            {
                U-=48;
                for (int Y=std::max(0,-V);Y<std::min(DY,Height-V);++Y)
                for (int X=std::max(0,-U);X<std::min(DX,Width-U);++X)
                {
                    const auto* Source=Sheet+4*((SY+Y)*Side+SX+(Flip ? DX-1-X : X));
                    if (!Source[3]) continue;
                    auto* Pixel=Output+4*((Y+V)*Width+X+U);
                    for (int C=0;C<3;++C)
                        Pixel[C]=Source[3]==255 ? Source[C] :
                            std::uint8_t((Source[C]*Source[3]+Pixel[C]*(255-Source[3]))/255);
                    Pixel[3]=255;
                }
            };
            Run.Paint(Blit,English,true);
            // Fade only the scene across the splice. The E legend stays put.
            const int Edge=std::min(Run.Frame-First,Last-Run.Frame);
            if (Edge<10)
                for (int I=0;I<Width*Height;++I)
                    for (int C=0;C<3;++C)
                    {
                        auto& V=Output[4*I+C];
                        V=std::uint8_t((V*Edge+(10-Edge)*(C==0 ? 49 : 16))/10);
                    }
            const wchar_t* Label=English ? L"E  PLAY" : L"E  ИГРАТЬ";
            const int N=English ? 7 : 9;
            for (int I=0;I<N;++I)
            {
                const int G=FArt::Glyph(Label[I]);
                if (!G) continue;
                const int Ink=I==0 && Run.Frame%64<42 ? 2 : 0;
                for (int Y=0;Y<21;++Y)
                for (int X=0;X<15;++X)
                {
                    const int SX=944+G%10*8+X/3, SY=420+G/10*9+Ink*72+Y/3;
                    const auto* Source=Sheet+4*(SY*Side+SX);
                    if (!Source[3]) continue;
                    auto* Pixel=Output+4*((Y+9)*Width+Width/2-N*9+18*I+X+1);
                    for (int C=0;C<3;++C)
                    {
                        Pixel[C]=Source[C];
                        Pixel[4*Width+C]=17;
                    }
                }
            }
        }
    };

    // Short, non-musical chip noises. A swept pulse and a noise register
    // share a soft envelope; no score or samples are loaded by the cabinet.
    struct FChip
    {
        static constexpr int Rate=24000;
        static int Length(ESound Effect)
        {
            constexpr int Millis[]={118,105,154,277,242,385,132};
            static_assert(sizeof(Millis)/sizeof(Millis[0])==int(ESound::Count));
            return Millis[int(Effect)]*(Rate/1000);
        }
        static void Render(ESound Effect,std::int16_t* PCM)
        {
            const int N=Length(Effect);
            double Phase=0.,Tone=0.,Noise=0.;
            unsigned Seed=119u+unsigned(Effect);
            for (int I=0;I<N;++I)
            {
                const double T=double(I)/(N-1);
                double Hz=0.,Air=.04,Strength=1.;
                switch (Effect)
                {
                case ESound::Jump: Hz=186.+548.*T-.31*T*T*500.; break;
                case ESound::Spark: Hz=1620.-680.*T+120.*std::sin(T*8.); Strength=.67; break;
                case ESound::Duck: Hz=340.-189.*T+39.*std::sin(35.*T); Air=.28; break;
                case ESound::Fall: Hz=349.-288.*T; Air=.18+.54*T; break;
                case ESound::Gate: Hz=146.+679.*T*T; Air=.49*(1.-T); break;
                case ESound::Finish: Hz=245.+984.*T; Strength=.72+.25*std::sin(44.*T); Air=.21; break;
                case ESound::Restart: Hz=630.-435.*T; Air=.32; break;
                default: break;
                }
                Phase+=Hz/Rate;
                Phase-=std::floor(Phase);
                if (I%4==0)
                {
                    Seed=Seed*1664525u+1013904223u;
                    Noise=(double(Seed>>16)/32768.)-1.;
                }
                const double Pulse=Phase<.42 ? 1. : -.72414;
                Tone+=.29*((1.-Air)*Pulse+Air*Noise-Tone);
                const double Fade=std::min(T*27.,1.)*(1.-T)*(1.-.41*T);
                PCM[I]=std::int16_t(std::round(51.*Tone)*256.*Strength*Fade);
            }
        }
    };
}

class FWLGRetro
{
    static constexpr int Side=WLGRetro::Side;
    TStrongObjectPtr<UTexture2D> Atlas;
    WLGRetro::FGame Game;
    TWeakObjectPtr<UAudioComponent> Voice[int(WLGRetro::ESound::Count)];

    void Beep(UWorld* World,WLGRetro::ESound Effect)
    {
        using FChip=WLGRetro::FChip;
        if (!World || World->bIsTearingDown || !World->bAllowAudioPlayback || WLGSoundMix::Levels[WLGSoundMix::Effects]<=0.f) return;
        auto& Channel=Voice[int(Effect)];
        if (auto* C=Channel.Get()) C->Stop();
        const int N=FChip::Length(Effect);
        TArray<int16> PCM;
        PCM.SetNumUninitialized(N);
        FChip::Render(Effect,PCM.GetData());
        auto* Wave=NewObject<USoundWaveProcedural>(GetTransientPackageAsObject(),NAME_None,RF_Transient);
        Wave->SetSampleRate(FChip::Rate);
        Wave->NumChannels=1;
        Wave->bLooping=false;
        Wave->Duration=float(N)/FChip::Rate;
        Wave->QueueAudio(reinterpret_cast<const uint8*>(PCM.GetData()),N*int32(sizeof(int16)));
        constexpr float Gain=.35f;
        const float Volume=Gain*WLGSoundMix::Levels[WLGSoundMix::Effects];
        if (auto* C=UGameplayStatics::SpawnSound2D(World,Wave,Volume,1.f,0.f,nullptr,false,true))
        {
            C->StopDelayed(Wave->Duration+.05f);
            WLGSoundMix::Track(C,WLGSoundMix::Effects,Gain);
            Channel=C;
        }
    }

public:
    static bool BuildSheet(TArray64<uint8>& Pixels)
    {
        constexpr int Legacy=512;
        TArray64<uint8> Art;
        Art.SetNumUninitialized(Legacy*Legacy*4);
        if (!FCompression::UncompressMemory(NAME_Zlib,Art.GetData(),Art.Num(),Packed,sizeof(Packed)))
            return false;
        Pixels.SetNumZeroed(Side*Side*4);
        for (int Y=0;Y<Legacy;++Y)
            FMemory::Memcpy(Pixels.GetData()+Y*Side*4,Art.GetData()+Y*Legacy*4,Legacy*4);
        WLGRetro::FArt{Pixels.GetData()}.Build();
        return true;
    }

    bool Start()
    {
        Game={};
        if (Atlas.IsValid()) return true;
        TArray64<uint8> Pixels;
        if (!BuildSheet(Pixels)) return false;
        Atlas.Reset(UTexture2D::CreateTransient(Side,Side,PF_B8G8R8A8,NAME_None,Pixels));
        if (!Atlas.IsValid()) return false;
        Atlas->SRGB=true;
        Atlas->Filter=TF_Nearest;
        Atlas->AddressX=TA_Clamp;
        Atlas->AddressY=TA_Clamp;
        Atlas->UpdateResource();
        return true;
    }

    void Tick(UWorld* World,float Dt,bool Left,bool Right,bool JumpPressed,bool RestartPressed)
    {
        if (!Atlas.IsValid()) return;
        Game.Tick(Dt,Left,Right,JumpPressed,RestartPressed);
        for (int I=0;I<int(WLGRetro::ESound::Count);++I)
            if (Game.Events&(1<<I)) Beep(World,WLGRetro::ESound(I));
        Game.Events=0;
    }

    void Draw(UCanvas* C) const
    {
        auto* Sheet=Atlas.Get();
        if (!C || !C->Canvas || !Sheet || C->SizeX<=0 || C->SizeY<=0) return;
        constexpr int W=WLGRetro::FGame::Width,H=WLGRetro::FGame::Height;
        const double Scale=std::min(double(C->SizeX)/W,double(C->SizeY)/H);
        const double X=(C->SizeX-W*Scale)*.5,Y=(C->SizeY-H*Scale)*.5;
        C->K2_DrawTexture(nullptr,{0.,0.},{double(C->SizeX),double(C->SizeY)},{0.,0.},{1.,1.},
                          FLinearColor::Black,BLEND_Opaque);
        // Clip at the virtual screen, so no scarf or ice fragments end up
        // in the black margins. Only facing left changes the sign of U.
        auto Blit=[&](int U,int V,int SX,int SY,int DX,int DY,bool Flip=false)
        {
            const int L=std::max(0,U), R=std::min(W,U+DX);
            const int A=std::max(0,V), B=std::min(H,V+DY);
            if (L>=R || A>=B) return;
            const double PX=std::round(X+L*Scale), PY=std::round(Y+A*Scale);
            const double EndX=std::round(X+R*Scale), EndY=std::round(Y+B*Scale);
            const int Source=Flip ? SX+DX-(L-U) : SX+(L-U);
            C->K2_DrawTexture(Sheet,{PX,PY},{EndX-PX,EndY-PY},
                {double(Source)/Side,double(SY+A-V)/Side},
                {double(Flip ? L-R : R-L)/Side,double(B-A)/Side},FLinearColor::White,BLEND_Translucent);
        };
        Game.Paint(Blit,WLGWords::Language==WLGWords::English);
    }

    void Reset()
    {
        for (auto& Channel:Voice)
        {
            if (auto* C=Channel.Get()) C->Stop();
            Channel.Reset();
        }
        Atlas.Reset();
        Game={};
    }

private:
    // Original Retro.py art, baked straight from its renderer (BGRA zlib).
    inline static constexpr uint8 Packed[]={
            120,218,237,125,105,216,101,85,117,166,191,250,135,62,79,183,221,13,17,49,81,192,66,202,146,161,102,40,102,10,10,138,
            161,160,152,161,16,176,10,196,2,2,2,50,136,202,160,32,2,50,91,202,40,32,147,160,136,136,32,42,136,88,193,1,
            13,104,212,24,77,27,73,144,16,141,81,72,36,146,216,116,118,127,235,124,181,206,183,238,250,246,120,166,123,134,247,125,
            158,245,220,123,198,187,223,125,207,94,239,218,195,217,123,239,255,189,158,217,123,128,118,216,102,27,88,63,99,175,35,59,
            110,219,63,205,140,246,145,217,190,211,231,123,246,221,40,179,243,87,205,200,76,127,151,219,100,87,156,49,51,179,27,47,
            217,60,255,228,239,100,242,28,121,46,159,35,239,163,127,143,140,210,36,247,243,39,165,151,190,203,52,211,119,226,74,223,
            153,51,127,167,79,201,215,150,87,188,159,207,147,118,248,230,155,100,182,207,235,223,24,101,251,190,113,102,178,197,222,155,
            205,245,95,187,158,29,249,157,255,115,206,39,206,35,153,55,242,185,144,121,35,207,209,191,171,127,71,110,135,210,26,58,
            231,85,235,48,231,127,188,214,144,185,182,53,234,62,31,0,128,250,81,68,59,255,234,242,211,90,167,231,47,254,205,131,
            181,232,191,220,111,243,247,218,164,30,218,180,95,155,62,174,245,92,155,214,125,219,249,114,63,255,134,140,11,180,238,203,
            184,32,69,255,41,207,93,250,175,247,203,188,97,221,151,38,53,152,183,139,232,125,85,241,128,235,153,176,197,49,58,230,
            179,233,63,239,231,152,201,167,255,58,22,144,207,157,204,71,91,62,167,62,243,172,197,171,22,109,151,25,235,178,220,182,
            105,121,157,231,3,0,208,12,246,255,147,215,153,46,219,81,111,125,195,200,103,202,117,218,124,247,183,93,115,226,14,111,
            180,154,60,246,222,229,155,100,118,225,177,111,9,154,237,247,111,190,116,203,105,118,245,89,179,50,211,251,63,123,243,156,
            145,227,108,116,111,249,73,233,113,237,39,163,116,115,154,104,155,248,208,119,250,228,115,40,109,124,140,249,202,255,66,238,
            167,125,156,31,71,111,57,195,106,7,252,233,198,185,29,61,111,75,115,224,198,179,106,53,254,173,199,254,197,76,251,125,
            54,253,108,217,158,25,253,127,243,185,50,143,120,63,231,31,63,23,58,111,248,63,151,223,245,243,41,127,79,30,151,215,
            196,150,21,250,148,90,236,50,93,111,175,243,252,42,240,218,143,155,215,176,117,201,23,35,221,195,226,215,134,124,235,138,
            198,187,116,190,46,253,215,62,191,140,254,199,106,125,172,73,205,255,198,139,38,215,126,54,29,43,176,190,187,226,1,54,
            78,171,76,179,77,255,249,59,125,106,222,182,252,201,53,110,151,205,50,173,229,79,173,255,164,203,79,94,113,110,166,255,
            190,24,224,224,205,230,7,45,37,14,112,233,63,237,183,61,11,54,205,151,154,206,249,68,215,112,30,202,253,50,46,228,
            188,145,177,20,239,151,177,129,142,21,164,254,235,248,97,136,250,47,125,169,203,218,174,45,72,119,255,249,181,45,223,14,
            221,240,245,166,173,118,204,22,127,150,127,198,124,143,185,159,190,150,237,148,157,55,154,118,94,200,232,154,144,125,224,192,
            25,230,226,227,54,203,173,234,60,250,212,101,91,154,207,221,58,215,106,116,140,236,227,103,191,109,196,40,29,252,93,30,
            231,52,202,52,211,119,226,65,223,37,31,226,207,251,120,191,43,111,142,153,251,22,115,202,110,111,29,49,218,199,118,236,
            194,217,230,240,77,55,207,141,182,229,190,21,179,22,150,54,121,127,109,244,91,135,189,233,205,211,140,210,198,159,252,92,
            132,254,235,140,239,196,121,156,31,50,15,57,31,105,155,141,238,203,223,57,239,120,191,254,61,62,55,207,87,113,156,175,
            177,149,31,87,89,161,207,62,232,191,240,157,235,11,219,72,109,231,190,149,251,32,92,230,26,187,96,59,158,122,175,50,
            233,142,73,79,27,211,221,150,252,174,235,121,74,189,239,243,175,24,83,229,125,135,174,255,114,95,170,254,75,63,26,163,
            253,54,127,239,211,131,39,254,205,52,150,95,95,253,226,194,204,116,12,192,58,47,227,1,219,126,142,11,228,39,107,188,
            142,11,228,62,173,125,50,15,222,127,200,22,153,126,210,167,77,255,181,214,231,250,191,221,162,204,170,208,126,109,182,223,
            163,79,169,251,28,179,200,56,192,167,249,172,225,82,231,249,83,199,81,156,143,172,249,188,173,181,188,106,253,231,123,200,
            207,144,70,135,250,243,235,56,191,132,175,222,104,157,205,18,182,145,240,177,217,185,244,155,228,131,109,230,74,255,249,127,
            109,50,179,233,81,202,189,202,164,219,246,155,33,253,111,67,186,219,144,223,117,62,79,169,247,93,167,255,149,220,183,44,
            222,254,103,127,106,218,106,171,103,191,41,251,60,125,215,55,103,198,251,120,63,127,39,227,227,161,251,233,107,233,58,121,
            189,188,167,205,56,45,100,231,31,242,150,204,228,62,125,156,244,191,233,124,123,228,193,173,51,251,252,167,230,101,118,199,
            21,179,157,38,143,95,247,254,45,50,187,108,245,91,71,190,19,15,250,78,159,124,140,248,241,49,103,62,236,177,185,57,
            239,240,173,70,62,115,219,107,129,89,189,104,238,136,29,53,115,43,115,212,22,219,152,227,119,220,46,55,218,150,118,244,
            220,197,209,166,175,229,251,229,247,157,248,189,145,223,94,103,171,231,207,204,140,210,121,228,38,155,142,124,242,255,170,255,
            127,157,15,148,55,244,41,243,144,243,143,63,201,232,153,226,109,206,55,222,175,239,75,255,173,252,61,253,28,186,202,15,
            127,231,103,92,62,243,62,141,14,105,75,157,231,23,244,213,228,71,23,76,216,206,111,254,219,204,199,238,188,110,123,150,
            244,173,41,26,194,245,202,42,245,168,76,186,217,66,191,209,182,116,143,51,191,235,126,158,66,90,173,181,159,173,236,125,
            171,128,244,17,77,235,186,75,155,217,164,191,210,190,203,166,223,82,219,83,244,159,45,164,253,46,253,183,105,31,253,6,
            105,63,219,56,226,39,159,254,243,126,155,254,75,147,250,47,227,2,25,19,208,123,0,182,60,32,205,151,250,159,199,0,
            19,218,207,54,162,255,235,180,249,61,251,238,152,235,127,138,222,107,59,126,241,110,163,219,90,255,39,140,126,151,210,193,
            177,64,30,19,56,244,95,254,231,218,108,58,239,202,71,54,214,123,125,45,199,5,210,244,62,253,12,106,189,183,61,235,
            230,15,223,177,234,191,109,156,126,200,119,212,125,126,164,191,214,190,122,175,215,159,246,178,33,191,74,159,180,173,125,171,
            214,79,159,158,106,45,242,233,81,108,123,116,21,233,142,209,255,54,165,91,91,147,249,93,247,243,20,169,255,249,125,215,
            105,127,233,251,86,129,147,230,111,108,86,109,252,198,70,141,126,83,255,46,239,147,251,207,222,125,70,254,73,70,199,228,
            119,222,150,159,250,30,114,91,30,231,251,72,147,199,109,166,207,191,240,176,153,35,198,233,149,70,218,239,203,11,210,206,
            186,243,251,129,219,230,71,217,93,87,205,201,236,198,115,183,28,177,171,78,124,219,200,167,222,199,198,121,64,159,23,28,
            49,39,183,179,247,218,194,60,254,59,147,125,255,208,81,219,102,246,222,101,11,115,59,105,151,29,70,236,189,251,239,100,
            206,58,104,169,57,105,201,238,230,216,133,187,77,183,237,150,229,118,210,94,251,101,198,219,127,253,189,39,38,191,79,156,
            167,175,231,109,254,157,99,103,111,155,255,222,49,111,155,99,78,218,97,190,249,234,175,77,254,73,233,62,105,155,89,249,
            39,243,209,255,59,155,204,7,202,27,254,148,249,164,243,140,242,139,247,243,125,232,59,231,35,223,143,140,158,65,185,45,
            159,65,218,175,159,123,126,30,229,179,75,250,47,203,140,171,222,24,235,63,234,62,63,193,175,230,190,122,195,167,38,245,
            129,62,149,111,77,210,255,80,93,180,34,29,45,148,238,80,251,121,219,210,29,163,255,117,165,187,238,231,41,81,255,23,
            208,189,170,184,111,85,250,31,138,1,98,206,169,75,255,105,155,125,157,214,255,144,126,235,251,198,232,63,125,146,102,251,
            174,177,249,126,23,215,144,254,55,109,90,243,191,246,208,214,214,24,64,198,2,164,45,252,157,247,187,244,95,107,255,149,
            39,205,207,62,73,255,89,251,71,244,127,66,123,201,114,253,159,208,104,210,126,214,255,92,195,29,154,175,245,223,250,93,
            235,63,223,87,232,127,246,125,66,247,57,14,32,163,244,209,251,129,90,255,137,147,230,45,183,101,222,200,120,74,198,79,
            108,124,173,142,17,108,247,228,88,65,199,5,242,184,124,238,117,156,76,218,207,198,207,113,15,198,103,175,191,174,206,180,
            51,251,84,233,87,133,111,221,121,221,121,73,250,239,171,139,22,105,143,46,155,238,152,246,255,54,166,59,230,183,234,72,
            119,19,207,147,175,173,190,174,251,86,133,247,44,156,97,200,86,207,216,56,51,249,93,238,179,237,215,231,248,142,203,115,
            206,93,186,89,102,242,24,239,147,247,225,237,75,142,152,149,25,127,231,253,124,141,188,150,247,243,119,54,170,103,235,115,
            164,241,125,201,72,179,245,61,244,185,210,66,188,219,104,95,255,210,54,211,236,193,59,22,100,246,153,107,230,230,118,203,
            121,179,51,227,239,114,63,127,174,57,105,139,204,40,47,46,62,106,94,110,215,188,123,97,102,164,253,95,251,205,164,125,
            228,29,219,103,118,206,126,139,204,7,14,88,156,219,105,187,238,100,78,219,99,105,102,239,63,100,239,73,91,113,144,57,
            109,239,3,204,241,59,236,151,25,127,167,207,211,150,31,97,78,88,124,88,246,201,223,121,59,63,71,92,155,95,191,205,
            238,249,239,144,241,239,31,63,111,135,44,13,171,183,156,159,165,141,237,61,59,46,204,184,156,179,207,236,17,78,100,204,
            219,102,156,47,174,124,100,163,60,227,239,242,90,218,175,239,73,207,158,220,214,231,216,158,111,249,93,234,63,63,199,61,
            208,127,110,171,205,250,82,201,164,38,240,62,225,87,55,138,209,255,152,186,104,73,29,77,78,183,109,60,93,106,255,249,
            56,210,29,243,91,117,165,187,137,231,41,82,255,43,189,111,85,144,154,75,26,169,99,1,105,46,77,143,137,15,98,245,
            95,238,103,77,102,157,213,58,237,210,111,87,44,96,243,137,250,122,217,103,47,175,183,105,127,93,218,76,239,244,143,43,
            22,208,250,175,117,223,166,255,82,187,180,70,146,145,222,147,246,95,125,234,142,185,254,75,237,207,244,95,104,50,107,191,
            212,127,214,118,250,188,104,66,194,66,38,227,2,25,15,144,209,253,229,111,113,252,193,159,172,253,28,167,100,159,19,250,
            175,121,217,52,223,21,47,217,242,140,243,77,239,167,239,250,126,54,189,215,191,173,99,99,142,153,249,59,107,255,47,30,
            125,79,246,217,19,253,175,165,254,31,83,23,117,189,143,86,87,61,58,86,255,219,150,238,152,54,251,186,210,141,250,191,
            31,23,236,51,211,144,157,60,243,205,153,189,119,219,183,140,124,151,198,251,165,133,142,203,243,232,119,248,147,127,147,230,
            18,166,79,222,39,211,114,249,81,111,203,182,233,211,246,157,183,229,167,52,249,91,174,239,124,63,121,61,105,191,190,151,
            60,223,199,179,235,246,240,157,11,115,187,119,205,252,105,166,143,221,246,161,57,185,125,226,180,173,173,182,230,244,157,50,
            253,167,207,75,143,217,193,92,114,220,238,153,157,127,200,174,147,118,248,62,185,157,119,228,193,35,118,230,1,111,207,140,
            117,253,107,255,30,182,107,159,31,141,5,78,94,178,98,242,62,251,30,152,89,118,95,250,190,215,94,217,111,94,188,122,
            95,115,214,238,187,100,105,225,207,15,30,184,109,150,86,254,188,108,229,252,156,207,173,23,108,155,27,241,190,238,148,45,
            71,242,129,204,149,95,210,244,185,188,79,231,43,27,61,123,242,247,244,239,234,114,33,183,111,88,181,205,52,253,167,227,
            174,126,249,46,204,255,95,87,255,127,108,93,180,168,30,85,209,143,238,211,211,54,166,219,151,222,186,211,221,182,254,255,
            170,238,91,165,254,147,63,96,29,214,186,174,117,89,154,212,211,88,253,103,223,164,239,227,210,127,242,115,100,174,88,192,
            21,19,196,152,190,158,218,64,124,250,95,183,254,114,60,212,22,147,26,230,138,13,72,123,72,11,109,218,127,243,133,139,
            51,221,231,207,143,157,185,116,84,255,45,218,255,145,19,15,53,231,190,227,168,204,98,53,63,38,22,224,88,66,198,23,
            172,255,89,44,32,244,159,76,234,63,153,214,126,25,3,216,180,63,54,239,108,49,150,220,207,247,213,122,111,219,118,197,
            204,172,251,108,180,77,231,179,79,221,123,51,147,25,251,84,185,29,26,199,63,174,249,255,171,28,71,175,245,41,166,46,
            90,242,61,58,164,187,161,116,183,109,252,127,85,247,173,2,23,239,251,54,67,150,189,23,244,182,183,100,223,207,221,97,
            102,102,124,140,141,142,147,209,49,254,110,59,30,58,239,154,119,108,153,153,60,151,247,241,126,186,246,166,211,102,103,219,
            244,41,191,203,115,165,145,118,243,119,157,118,155,185,238,99,59,87,115,27,178,125,229,211,219,228,118,255,199,23,100,118,
            199,133,219,101,118,195,233,139,50,163,239,159,250,240,174,35,246,137,179,246,202,237,138,213,75,205,101,39,236,111,46,60,
            98,223,204,46,56,234,208,220,46,121,247,170,204,202,232,190,43,14,120,223,193,71,153,15,173,122,199,200,239,201,116,124,
            248,176,221,51,163,244,145,93,249,206,157,204,117,103,238,146,25,113,96,158,210,238,186,96,110,110,156,31,50,143,164,209,
            51,42,243,205,117,190,62,78,247,166,103,95,254,150,254,93,95,217,208,250,207,49,0,107,61,249,207,251,126,100,204,41,
            199,154,92,251,201,104,187,173,243,255,213,245,62,122,108,93,180,109,239,209,35,221,237,127,255,191,202,251,86,1,246,13,
            108,180,109,211,126,25,23,184,116,93,238,151,250,207,247,99,109,213,250,79,199,165,175,226,223,72,213,127,159,197,106,191,
            62,31,122,31,97,179,183,178,234,162,214,255,91,46,218,39,215,127,210,92,54,169,197,164,205,101,235,252,49,109,1,28,
            3,92,250,231,43,50,35,237,231,56,128,181,223,165,255,159,251,248,14,153,241,119,142,1,108,90,254,23,95,222,118,196,
            108,26,239,138,21,116,28,192,191,97,139,55,100,140,160,203,12,183,253,251,244,159,180,95,234,190,180,54,207,255,91,116,
            62,186,20,139,121,159,49,245,90,164,187,217,116,183,105,254,191,42,239,91,22,159,56,102,171,17,253,167,237,203,14,216,
            98,196,120,223,135,118,158,149,25,125,63,123,171,153,153,241,49,250,164,99,188,159,207,149,215,208,57,100,183,156,62,39,
            51,121,30,31,227,251,80,59,56,159,119,247,69,243,51,227,109,50,121,62,223,83,222,91,31,151,60,100,90,244,245,108,
            204,3,22,97,243,231,76,179,247,110,179,173,185,253,226,37,185,125,234,146,101,153,93,127,246,222,230,218,247,31,104,174,
            252,243,3,50,187,226,221,43,204,69,43,15,207,236,194,99,87,213,166,253,182,24,224,178,83,143,201,126,159,211,64,233,
            249,200,81,203,179,207,171,79,216,51,75,43,125,222,120,214,226,156,199,189,215,238,97,62,127,237,142,211,236,129,107,23,
            102,22,155,103,143,222,189,205,52,251,230,87,183,27,49,222,207,247,166,50,64,237,7,188,173,77,151,17,126,166,99,244,
            223,101,123,174,255,213,222,205,255,223,210,49,140,72,119,207,249,181,49,223,164,254,179,79,208,186,47,117,217,166,255,242,
            184,212,127,142,25,180,222,178,111,146,247,147,62,139,207,103,127,230,211,127,237,239,124,49,130,142,5,108,247,128,158,87,
            167,255,100,52,143,206,123,119,216,53,51,210,255,155,47,61,36,215,127,214,94,50,210,226,186,181,63,20,3,144,113,92,
            66,70,250,207,198,218,175,245,63,231,92,81,94,134,98,0,155,201,115,108,101,197,166,253,108,186,255,223,167,253,49,154,
            222,244,252,255,22,223,138,117,244,144,238,214,242,107,91,190,221,240,206,57,211,244,255,234,131,38,234,12,19,251,181,209,
            126,182,139,119,221,34,51,125,252,188,185,111,203,143,201,243,233,248,237,103,206,203,62,239,253,200,130,236,187,60,135,182,
            217,248,124,62,143,62,229,119,121,110,140,217,184,176,209,113,74,115,19,70,239,245,53,245,91,77,217,185,11,231,79,183,
            237,118,24,177,115,118,218,61,183,15,236,182,111,102,55,124,224,96,115,245,41,111,207,236,202,247,28,235,213,254,59,126,
            93,111,12,240,137,243,143,203,211,242,177,147,15,204,237,166,247,239,147,217,29,151,238,107,62,127,221,158,185,101,188,44,
            188,235,200,223,111,63,178,189,121,236,51,219,102,246,208,117,219,76,51,62,198,199,185,172,176,185,234,254,82,255,101,12,
            192,253,255,46,237,247,105,122,211,243,255,199,248,216,174,106,14,210,221,127,126,109,200,55,219,184,224,155,222,53,215,106,
            107,14,153,157,25,125,255,232,146,45,51,187,243,189,243,115,163,99,188,159,207,227,79,121,222,125,151,44,204,76,222,79,
            30,231,109,62,239,75,55,108,147,141,201,231,109,121,174,54,215,57,54,62,31,154,191,121,110,212,223,32,183,97,113,246,
            193,109,22,76,179,243,119,216,113,202,118,217,61,183,243,150,236,151,219,185,123,29,150,217,57,251,174,52,87,157,254,78,
            175,246,179,213,21,3,92,251,193,119,101,118,195,249,71,153,107,78,59,210,220,116,238,33,185,221,252,129,101,230,174,143,
            238,55,201,65,240,178,241,78,205,59,138,7,139,228,57,149,135,175,79,232,189,205,232,24,25,151,3,217,183,103,139,3,
            180,70,147,238,135,180,223,53,174,191,234,243,1,0,104,86,255,101,12,32,181,88,107,40,107,183,214,88,214,126,214,117,
            234,175,148,122,174,245,159,142,145,31,148,251,249,124,246,99,90,255,109,250,46,143,217,206,209,122,63,116,43,170,61,73,
            218,239,208,127,214,126,214,255,144,230,215,161,253,182,24,128,244,159,141,180,159,210,42,211,175,185,209,188,134,101,99,128,
            170,77,198,0,182,178,77,237,1,108,90,255,229,248,170,88,255,49,206,249,255,1,0,168,71,255,239,126,223,162,105,118,
            203,9,91,103,70,223,175,61,124,97,246,253,254,143,110,59,114,156,246,243,49,121,62,157,199,246,229,155,182,207,62,249,
            152,62,206,219,116,30,153,156,147,207,118,158,207,46,218,102,94,110,164,121,114,187,207,214,4,215,15,111,191,253,52,187,
            112,231,221,70,236,130,221,246,201,236,67,123,30,156,219,7,151,29,149,217,249,251,31,55,173,221,95,106,127,93,245,126,
            173,255,28,3,220,240,161,19,204,77,31,92,149,165,77,166,151,57,104,110,164,255,154,127,76,190,81,91,83,221,255,141,
            171,205,159,181,255,152,221,94,155,125,194,3,2,0,244,95,235,63,155,214,127,29,11,104,61,214,186,111,211,119,214,117,
            215,113,173,255,223,184,119,135,76,251,121,59,86,239,219,104,212,30,210,151,24,35,164,255,172,155,62,253,111,186,205,223,
            215,6,64,233,225,180,217,244,95,198,0,52,159,33,233,191,142,1,218,16,195,249,250,251,89,251,183,126,221,107,160,255,
            0,48,112,184,252,4,199,1,159,61,103,135,105,246,197,203,119,28,249,206,70,219,183,159,180,125,102,250,124,178,71,110,
            30,53,125,189,52,58,254,23,247,237,148,127,146,254,243,117,242,188,143,110,191,168,247,70,58,208,198,116,93,186,243,46,
            211,236,146,221,246,202,237,35,75,15,200,237,162,125,86,100,118,255,47,38,244,114,249,42,115,225,65,39,52,54,222,63,
            165,13,128,210,69,233,35,227,52,75,30,146,31,105,191,230,223,134,255,69,235,189,174,247,147,246,147,209,119,120,64,0,
            128,254,187,244,95,235,187,214,127,169,231,114,191,214,118,121,30,233,57,153,235,184,62,79,90,157,126,243,158,203,159,169,
            221,218,168,227,20,91,85,161,255,82,27,93,250,207,218,218,7,253,167,54,128,182,234,191,236,231,151,237,253,172,253,108,
            174,126,249,46,204,255,239,2,198,209,35,221,177,248,221,218,53,230,183,63,253,170,249,237,75,191,55,208,127,123,12,240,
            208,85,139,157,246,181,91,167,140,182,239,59,127,151,204,108,231,124,243,243,163,38,175,213,38,207,187,114,231,157,11,219,
            119,255,201,68,159,219,132,254,151,225,82,151,145,254,167,94,115,197,110,75,167,217,101,75,151,143,216,71,247,57,44,179,
            75,247,123,71,110,23,31,184,58,179,143,28,122,74,43,180,95,247,1,80,186,56,141,50,221,204,69,115,180,229,195,184,
            255,79,214,121,169,255,92,223,183,233,127,145,249,255,235,92,47,160,172,6,225,61,122,164,27,136,239,255,39,211,227,130,
            165,185,52,95,235,63,239,211,231,82,251,181,214,126,214,127,91,28,80,86,243,165,246,179,197,156,127,221,35,166,113,107,
            131,246,179,85,169,255,172,151,82,255,89,87,201,218,82,247,183,181,1,200,116,106,253,215,49,64,27,245,95,198,1,244,
            105,211,125,50,42,219,69,230,255,175,115,189,128,146,90,20,53,175,90,234,28,178,190,227,101,230,163,69,186,155,77,183,
            11,127,252,231,159,140,92,183,207,51,102,48,109,1,174,113,193,50,22,248,242,53,75,204,227,183,45,201,63,165,125,251,
            11,83,198,231,176,217,206,33,123,250,27,147,166,175,93,179,219,238,149,153,212,126,105,174,243,63,254,144,233,132,85,153,
            71,108,164,253,169,215,92,179,116,223,105,118,245,222,7,231,118,229,126,71,230,118,197,129,239,204,236,178,67,78,202,236,
            210,21,167,183,90,255,41,125,156,86,78,187,228,35,121,218,242,161,142,255,168,168,81,108,111,211,125,182,34,243,255,215,
            185,94,64,73,237,143,158,143,62,101,13,25,223,250,52,69,215,163,41,155,238,152,181,111,219,152,238,113,229,55,244,63,
            172,255,114,92,176,108,67,244,105,190,214,112,223,185,172,251,210,234,240,121,46,237,15,197,0,41,70,239,112,213,229,179,
            171,232,103,128,254,87,167,255,117,244,3,53,165,255,174,122,191,214,255,148,249,255,235,92,47,160,164,246,87,178,30,157,
            173,190,89,165,30,85,145,238,144,254,183,53,221,227,200,239,144,246,179,177,246,179,13,73,255,245,184,96,210,253,235,150,
            46,27,177,181,119,44,53,223,249,226,168,125,127,237,30,35,219,116,142,52,62,71,154,190,111,149,22,210,126,182,58,211,
            16,107,212,47,98,219,95,149,198,212,153,246,79,236,115,208,52,91,179,223,219,115,251,216,1,199,228,118,245,33,39,102,
            118,229,138,211,50,187,226,200,247,181,90,255,41,125,156,86,74,119,29,250,223,196,243,37,223,227,117,233,191,79,211,125,
            243,255,215,185,94,64,162,254,23,90,143,94,155,79,143,124,107,211,219,52,57,212,30,93,38,221,41,250,223,230,116,251,
            218,247,171,78,55,234,255,110,200,186,190,180,24,255,162,117,93,199,6,100,77,234,233,243,183,223,93,72,255,233,157,252,
            54,196,3,185,85,53,190,0,250,31,189,158,128,79,255,107,25,251,209,128,238,219,198,243,218,244,95,106,122,202,252,255,
            117,174,23,80,64,255,115,45,218,240,169,73,125,160,79,165,73,73,250,31,179,54,125,5,58,154,148,238,24,253,239,66,
            186,109,191,85,87,186,161,255,110,184,222,11,34,251,228,222,7,117,198,82,180,159,173,141,60,170,30,47,80,87,58,111,
            220,247,136,105,118,253,1,171,114,187,246,224,227,115,251,248,97,167,100,246,177,183,191,55,179,171,143,62,111,108,250,239,
            154,91,72,234,63,165,143,211,154,165,189,230,49,29,101,255,139,127,124,248,222,252,187,111,238,31,223,250,63,236,91,83,
            231,255,175,115,189,128,132,182,127,170,107,238,204,90,36,245,72,104,210,206,235,206,91,63,182,13,57,84,23,45,210,30,
            141,116,55,155,110,192,15,219,123,65,228,67,186,170,253,174,56,224,222,175,77,90,85,250,79,109,6,93,202,163,54,234,
            63,233,237,184,98,128,186,223,243,108,242,191,96,253,79,213,254,46,207,255,47,244,136,219,162,179,62,104,50,169,9,188,
            79,232,209,70,49,26,18,83,23,45,169,163,72,119,3,233,14,190,255,246,199,159,27,182,161,234,191,238,23,36,63,242,
            169,253,86,212,106,212,247,93,197,125,124,218,47,245,158,245,95,199,0,117,243,236,171,221,114,192,202,105,246,201,131,87,
            231,118,227,225,239,206,237,186,183,159,153,217,39,142,254,64,102,107,86,93,48,86,253,39,107,250,61,207,186,254,7,210,
            126,54,219,92,191,182,53,127,124,250,223,21,148,173,143,134,218,255,99,234,162,174,247,209,234,172,71,35,221,105,233,134,
            254,23,211,127,242,21,93,208,33,214,125,54,214,245,171,119,223,127,68,239,165,254,203,253,116,30,244,188,89,253,39,107,
            74,255,101,123,127,23,222,239,44,171,255,122,222,63,126,175,71,191,215,203,214,101,223,85,87,255,127,108,93,180,168,30,
            21,77,183,158,83,167,43,233,30,119,126,3,105,250,207,49,192,157,7,174,108,181,249,180,95,234,191,207,232,252,182,243,
            108,163,221,126,200,234,105,118,235,225,39,143,216,205,111,63,35,179,155,142,126,127,110,55,172,250,80,102,215,190,243,226,
            90,99,0,219,58,130,190,126,255,124,29,224,137,116,113,26,101,186,153,139,230,104,203,135,38,255,7,169,255,114,28,143,
            109,238,63,25,3,240,118,143,244,191,208,120,116,91,27,114,108,93,180,228,123,116,201,233,142,209,255,54,166,123,220,249,
            13,20,211,127,242,19,109,213,31,169,251,82,255,191,250,206,211,162,181,159,141,206,239,171,78,211,56,133,166,98,0,151,
            254,203,24,160,139,250,47,121,132,244,191,105,237,127,234,99,231,228,250,79,251,168,95,141,62,185,236,234,177,61,82,251,
            187,62,255,127,93,239,163,199,214,69,75,234,104,114,186,83,245,191,45,233,30,119,126,3,110,184,222,11,146,239,14,215,
            53,70,234,51,135,190,171,144,105,221,39,205,103,179,213,253,99,226,129,162,105,105,163,145,230,55,241,59,119,175,56,105,
            154,221,121,228,233,185,221,246,142,247,229,118,235,170,243,51,187,249,157,31,201,236,198,213,151,231,250,95,71,12,16,163,
            255,82,251,89,255,41,93,156,70,78,179,228,33,249,217,248,55,249,63,179,254,179,209,182,62,71,191,211,163,227,1,249,
            46,95,157,243,255,167,156,95,50,6,136,154,143,46,197,98,198,51,166,94,91,36,221,85,253,118,211,233,110,67,126,3,
            118,184,198,5,233,56,160,171,250,159,210,23,208,167,24,160,173,250,223,100,12,16,243,190,95,72,251,219,166,255,223,188,
            247,87,153,201,118,127,151,254,219,222,233,213,214,196,252,255,41,231,87,16,3,4,231,163,111,233,24,70,164,27,104,28,
            220,39,24,179,14,96,153,241,207,182,235,169,158,122,223,17,39,39,153,79,251,181,254,243,247,88,253,167,243,82,211,51,
            100,251,236,81,167,79,179,123,38,52,82,218,93,199,156,159,217,237,199,93,148,219,167,142,191,44,179,155,79,188,102,68,
            255,155,122,31,64,107,63,235,63,165,135,211,38,211,203,28,52,55,27,255,186,243,252,91,215,124,49,55,89,247,151,253,
            0,100,116,174,124,31,48,164,255,117,206,255,159,114,126,5,154,132,117,244,144,110,32,65,255,201,98,222,21,38,127,82,
            116,92,51,183,35,148,25,27,109,235,243,183,105,191,182,148,177,0,208,245,122,244,95,198,0,172,177,227,136,1,98,180,
            95,234,191,76,127,72,255,31,253,190,169,84,223,93,251,108,218,175,227,0,223,252,127,182,245,255,234,156,255,63,229,252,
            170,181,169,131,227,25,145,110,160,241,241,127,250,189,32,249,254,176,180,91,223,241,17,243,197,163,207,72,50,57,150,32,
            245,90,182,144,246,87,165,255,100,69,211,56,68,187,127,213,251,167,217,231,142,61,223,252,232,69,147,125,126,230,93,23,
            229,118,247,132,174,146,165,246,19,213,173,253,183,157,124,93,102,119,254,249,53,153,113,58,201,100,250,137,15,155,230,76,
            218,255,141,83,207,116,230,19,61,135,161,188,148,58,207,198,237,253,100,174,122,191,52,89,214,108,243,0,143,107,254,255,
            166,180,31,0,128,226,250,239,123,87,152,245,159,237,161,149,239,141,50,233,135,232,51,246,58,54,155,238,167,232,127,145,
            24,32,53,141,77,25,141,239,110,83,122,30,56,230,220,105,70,218,207,246,249,227,46,48,247,174,190,36,183,123,78,188,
            162,22,253,183,205,233,31,163,253,100,183,159,114,131,185,235,164,53,153,101,233,91,103,50,221,196,67,154,228,75,218,207,
            250,239,123,6,201,92,249,40,117,94,106,189,205,164,222,127,250,232,61,71,180,191,232,252,127,77,204,255,159,114,62,0,
            0,205,234,191,124,47,72,191,63,204,251,164,254,199,198,0,85,234,63,107,127,108,219,127,29,250,127,231,99,237,141,15,
            218,16,3,72,253,127,248,241,63,102,250,89,229,92,122,177,99,252,92,186,239,210,254,88,253,215,186,207,218,31,163,255,
            58,14,240,233,188,203,72,243,165,249,214,251,105,219,252,255,41,231,3,0,208,140,254,235,247,130,104,251,161,119,94,104,
            213,124,155,209,185,46,211,250,207,230,187,134,236,175,46,63,205,218,222,159,90,247,47,28,3,168,244,100,243,4,76,104,
            63,91,40,253,67,177,7,222,117,73,110,82,251,243,54,128,19,174,168,101,174,60,87,253,223,165,249,211,180,255,61,183,
            155,187,78,185,57,183,123,78,190,46,183,123,255,252,99,185,81,250,201,158,188,226,220,236,147,120,218,180,63,69,255,201,
            138,106,255,193,155,109,50,162,253,174,121,127,251,60,255,63,0,0,229,225,27,31,28,171,253,58,6,160,241,71,82,251,
            109,227,8,99,116,197,213,215,159,90,247,47,27,3,240,181,143,157,113,213,136,254,183,33,6,8,197,94,77,234,255,83,
            231,175,177,234,63,199,0,82,83,165,214,74,13,38,77,102,125,14,233,120,17,43,170,253,108,90,251,139,234,127,108,123,
            191,43,207,73,251,207,91,58,211,170,253,172,255,182,126,188,190,204,255,15,0,64,189,250,95,36,6,144,239,32,61,116,
            194,85,206,118,201,44,6,152,56,238,50,223,56,191,34,117,127,87,12,16,138,9,124,218,159,199,0,30,30,117,153,53,
            254,26,67,58,216,30,248,243,143,79,107,247,39,147,251,238,157,208,89,105,247,156,118,91,110,119,157,254,233,220,110,63,
            243,222,204,170,142,1,50,221,95,119,111,249,123,50,29,50,125,148,167,159,63,249,250,17,243,105,127,138,254,199,212,245,
            93,121,205,229,139,218,1,92,115,254,203,254,60,25,7,64,255,1,0,240,233,191,158,3,56,69,251,229,123,200,85,232,
            127,72,251,235,214,127,50,159,246,147,209,113,153,118,154,215,160,105,237,175,34,22,160,254,150,162,105,210,245,125,214,127,
            25,3,100,99,1,10,196,0,101,227,128,188,206,239,208,126,122,86,165,246,219,242,51,70,251,171,210,127,95,62,115,25,
            35,237,231,242,233,122,135,71,246,229,185,198,245,194,3,2,0,244,95,191,23,148,26,3,200,122,63,251,40,217,215,111,
            171,127,60,116,242,141,153,198,211,167,180,58,181,191,76,12,160,109,90,12,160,120,84,109,41,237,48,121,28,80,115,154,
            216,92,218,175,227,128,44,175,79,191,123,196,238,153,208,100,182,187,222,123,255,136,221,254,190,7,51,99,13,143,141,5,
            228,249,124,15,125,111,250,61,249,204,186,242,80,235,126,89,253,247,106,191,39,143,245,124,191,84,174,40,14,96,163,242,
            69,159,116,76,143,231,177,197,8,93,95,255,7,0,128,106,244,63,52,255,47,89,76,221,159,235,255,250,125,36,91,63,
            164,237,157,254,20,237,47,163,255,169,115,4,219,244,95,199,1,174,24,32,107,15,104,88,247,155,138,3,232,222,82,251,
            105,12,128,75,255,99,99,0,95,28,160,99,1,151,201,243,109,186,175,181,223,21,7,164,104,127,140,254,251,250,252,243,
            119,3,34,180,95,198,215,172,255,242,152,175,63,79,182,7,192,3,2,0,244,63,118,254,191,144,246,187,230,31,99,191,
            35,99,128,162,218,95,70,243,109,49,64,236,24,193,216,24,224,75,167,125,186,50,171,66,251,181,85,153,46,61,230,79,
            106,61,229,165,43,14,184,255,204,251,204,231,206,122,96,196,62,115,246,151,70,236,211,239,255,138,211,238,248,192,215,156,
            230,187,78,222,95,246,87,241,103,25,237,143,209,127,91,157,223,117,174,204,111,253,206,191,140,203,229,251,0,62,237,119,
            173,255,3,0,192,48,17,90,255,199,213,30,224,211,127,219,92,36,236,119,56,6,24,183,238,187,218,0,66,113,128,47,
            6,224,56,160,73,221,255,200,146,61,188,219,190,243,171,72,23,215,249,109,117,127,206,199,50,49,64,76,44,16,50,121,
            31,95,123,149,140,1,164,222,187,214,27,77,181,87,126,243,19,167,133,98,0,214,125,253,206,191,52,122,31,64,158,67,
            229,140,246,251,226,1,120,64,0,128,254,251,52,223,118,92,198,0,182,249,200,244,245,210,231,164,104,127,29,154,31,211,
            6,224,139,3,66,49,64,214,6,112,230,23,11,89,106,93,62,164,255,49,241,65,209,52,145,222,107,211,26,31,140,1,
            206,254,138,249,220,251,31,157,102,159,249,192,227,78,251,244,185,127,17,52,125,77,76,127,21,127,215,218,255,183,255,106,
            140,249,187,191,42,109,190,24,192,247,252,209,127,96,123,239,95,206,169,65,218,47,143,187,230,6,104,155,254,239,185,233,
            190,175,9,89,159,253,47,248,15,155,255,184,225,155,239,151,215,5,114,197,8,82,255,165,223,97,253,183,141,69,102,243,
            205,229,211,180,254,167,182,21,196,232,127,106,12,144,170,243,85,234,191,43,22,240,157,103,211,126,159,254,187,98,0,218,
            79,49,64,145,56,128,44,52,119,176,51,253,142,57,116,201,108,218,95,101,12,96,91,183,60,230,249,227,56,192,54,223,
            31,247,3,80,28,64,252,98,214,255,25,151,254,199,248,252,62,107,1,248,15,155,127,155,224,26,23,236,139,11,244,90,
            0,82,251,185,13,82,223,79,190,91,72,190,41,70,251,219,166,255,50,14,32,125,231,121,1,188,49,192,251,30,11,90,
            153,122,126,104,127,170,254,219,116,190,42,253,247,198,0,231,252,69,102,159,59,247,91,94,251,204,249,79,142,88,170,238,
            187,98,86,25,187,186,234,253,117,198,0,177,207,158,75,219,229,56,64,110,247,119,233,255,184,222,255,183,249,243,45,151,
            220,253,39,108,91,111,119,249,155,216,228,254,190,232,0,248,15,155,127,219,245,95,234,126,232,157,98,253,78,32,107,63,
            183,65,202,49,127,182,121,5,216,186,166,253,210,202,198,0,101,219,249,165,233,125,239,154,63,115,90,28,160,207,143,209,
            254,20,11,105,127,108,12,64,86,116,109,128,216,252,180,105,63,155,175,205,191,142,24,32,229,153,211,239,212,72,45,15,
            105,127,204,252,191,77,248,125,155,191,15,153,75,11,186,168,123,224,63,44,254,93,208,127,215,251,194,180,159,125,102,104,
            30,0,174,127,176,254,187,230,21,146,113,192,184,245,159,116,178,172,254,203,109,103,12,112,222,119,115,43,50,102,95,215,
            231,41,221,33,253,215,154,31,163,255,116,140,180,156,63,139,232,127,108,254,77,27,11,240,193,167,51,43,178,22,64,234,
            28,149,92,255,167,152,149,141,235,255,90,227,127,190,230,242,218,98,0,178,50,250,47,219,227,66,107,255,142,67,255,181,
            223,183,249,246,237,22,156,51,107,222,78,215,205,213,70,251,93,90,208,21,13,0,255,97,243,239,138,254,251,44,198,167,
            202,121,72,92,125,141,125,211,127,91,12,64,247,243,197,0,58,223,184,158,30,210,126,93,175,119,233,63,239,215,159,177,
            49,64,89,253,47,146,135,35,109,0,235,98,0,105,122,255,231,46,248,171,220,138,196,82,114,188,159,124,110,105,91,215,
            253,73,251,169,142,94,87,12,192,113,64,108,94,217,230,250,79,125,135,167,41,253,247,249,126,155,191,15,89,215,52,0,
            252,135,205,191,11,8,205,255,31,27,3,176,63,245,141,57,114,189,79,56,14,253,103,221,119,233,127,209,184,192,167,255,
            28,43,216,244,95,214,235,125,237,246,46,253,215,245,254,84,253,215,186,175,245,63,38,30,40,243,127,196,180,29,220,255,
            225,159,229,86,116,238,3,151,246,147,185,180,159,236,228,195,238,205,182,101,28,208,116,12,192,245,121,61,78,167,168,246,
            215,169,255,177,126,127,206,226,91,151,132,44,86,7,218,168,125,224,63,76,254,93,215,255,148,249,127,229,216,105,215,122,
            100,114,44,129,62,103,156,245,254,58,244,63,212,23,64,199,93,122,239,210,127,169,231,82,255,181,190,167,234,191,252,44,
            163,255,85,253,47,161,24,32,86,231,93,237,42,122,158,10,155,246,179,206,75,237,223,107,209,37,99,137,1,40,223,249,
            83,206,163,45,199,226,20,93,251,183,46,253,143,241,253,236,219,231,239,248,137,125,201,102,239,122,199,33,203,255,201,24,
            250,100,227,99,54,29,104,179,6,128,255,176,249,119,85,255,125,115,254,200,113,0,62,127,106,123,135,208,183,205,250,95,
            181,190,179,223,116,233,57,213,3,139,232,127,40,46,144,199,125,49,0,167,175,136,254,251,244,189,136,254,147,126,187,206,
            179,229,103,157,250,31,59,6,222,182,246,68,72,255,105,92,191,109,220,191,214,126,57,46,159,181,159,141,182,117,127,64,
            157,49,0,231,187,238,247,215,227,117,98,214,254,109,98,253,63,217,38,107,243,253,210,239,179,159,223,98,207,79,31,71,
            70,220,73,3,102,45,251,194,187,121,159,212,2,173,3,242,254,109,105,11,6,255,97,243,239,170,254,23,89,3,32,211,
            2,139,254,203,186,190,156,243,143,125,150,110,19,168,67,35,154,210,127,89,63,179,29,247,233,63,125,202,250,124,85,250,
            175,205,213,79,32,235,245,190,56,193,150,159,186,61,160,233,119,47,124,107,79,217,244,159,223,233,215,243,232,164,104,255,
            56,98,0,202,103,226,228,123,143,223,54,30,64,190,203,227,123,143,183,137,186,159,246,253,210,239,147,175,223,124,175,207,
            158,73,70,190,159,53,128,183,89,11,248,26,151,6,180,165,14,8,254,195,230,223,71,253,183,197,2,236,159,92,239,80,
            233,58,138,254,94,84,247,181,206,106,93,74,209,127,169,145,117,233,191,62,143,245,159,199,9,216,244,60,164,255,62,125,
            79,209,127,254,30,210,127,95,123,192,184,244,159,99,0,185,222,164,108,3,144,250,111,155,183,191,168,246,219,98,0,142,
            3,170,140,1,200,248,57,213,243,105,249,198,212,218,206,113,197,1,85,175,255,19,235,251,165,223,159,181,236,193,115,222,
            186,252,193,75,255,251,169,47,25,233,255,217,104,255,228,121,83,58,208,86,13,0,255,97,243,31,130,254,235,56,64,215,
            167,232,61,170,152,49,133,50,134,136,105,87,103,63,175,251,237,93,250,175,143,203,109,89,87,116,197,0,33,253,215,247,
            213,154,235,235,199,245,233,180,212,255,144,174,107,125,143,57,199,245,126,96,81,253,231,24,96,92,115,48,72,253,151,49,
            0,231,163,109,189,30,58,167,140,246,55,25,3,248,218,213,92,125,118,174,119,121,235,94,255,79,183,251,146,111,254,209,
            255,51,70,27,249,114,246,251,155,29,240,232,85,210,247,107,255,79,219,116,156,206,143,209,128,54,232,31,248,15,147,127,
            23,17,251,238,144,235,28,214,241,20,237,151,49,0,95,239,211,127,221,190,235,211,127,91,187,120,140,254,235,123,72,221,
            44,162,255,190,118,130,144,86,199,212,233,109,113,67,234,61,171,210,127,95,187,75,19,218,239,210,127,210,126,74,79,81,
            237,95,248,186,183,154,5,127,58,119,154,53,29,3,248,218,213,108,229,114,28,235,255,217,234,126,228,235,247,248,177,49,
            127,114,238,111,51,163,239,100,172,3,111,57,248,145,155,102,28,186,246,54,246,255,46,163,227,164,21,54,13,104,75,29,
            16,252,135,205,191,235,250,239,178,208,26,0,100,49,239,254,185,218,44,99,245,159,125,187,75,255,165,14,251,244,159,62,
            109,250,47,207,115,233,184,171,206,109,211,95,87,255,64,172,166,199,214,235,139,156,87,70,255,93,241,64,211,250,207,255,
            163,94,191,135,76,115,150,107,243,166,212,251,73,235,223,244,97,51,98,11,54,217,206,236,185,195,21,141,199,0,212,198,
            198,241,178,107,110,78,215,90,27,77,172,255,167,253,63,215,253,164,255,183,233,192,155,15,127,226,97,221,246,171,63,233,
            56,105,133,212,0,57,38,76,106,64,91,244,15,252,135,197,191,171,112,245,11,198,140,29,226,120,192,165,253,190,121,199,
            117,12,224,210,127,93,183,35,115,233,151,75,255,165,30,232,254,98,91,191,66,27,244,63,37,78,136,53,219,61,109,219,
            117,234,127,209,248,64,199,113,242,185,208,243,247,187,254,11,186,198,165,253,62,253,255,214,111,140,249,210,179,198,108,116,
            145,49,243,55,219,109,154,254,219,98,0,178,74,99,128,117,227,255,109,109,249,182,119,108,109,231,55,161,255,186,223,215,
            165,1,172,3,116,92,251,127,202,71,174,251,209,247,73,255,255,216,221,172,1,212,31,236,171,3,142,83,255,192,127,152,
            252,187,138,208,252,255,190,53,0,248,152,109,189,95,219,252,164,161,241,4,54,125,40,162,255,62,211,117,69,221,7,224,
            210,127,95,187,187,77,167,93,227,2,235,104,255,143,237,3,40,242,219,117,233,127,106,28,16,171,255,100,174,254,27,174,
            251,199,104,191,212,127,210,254,91,126,50,161,255,23,187,245,191,246,24,64,205,229,43,219,242,83,230,0,170,67,255,93,
            227,190,248,61,47,110,239,229,122,159,79,3,178,49,223,119,77,110,243,62,250,164,122,34,181,21,83,127,177,171,14,56,
            174,54,96,240,31,54,255,62,232,191,111,204,16,29,99,63,202,227,246,67,239,253,235,249,201,108,237,6,218,103,217,116,
            65,107,181,180,24,141,148,199,180,246,235,24,192,167,255,174,122,114,140,254,199,190,167,215,132,254,87,169,253,50,238,10,
            197,5,190,246,144,34,250,47,255,63,57,127,191,235,127,98,237,167,115,98,180,95,234,255,162,111,26,179,245,227,254,250,
            191,142,1,100,28,80,58,6,136,88,203,55,118,220,110,29,235,255,105,255,207,243,185,179,255,167,186,26,213,217,180,14,
            200,118,224,13,79,252,187,95,219,250,129,105,223,27,87,253,240,123,27,31,249,228,35,51,86,172,189,151,254,71,89,7,
            148,254,159,231,139,31,183,254,129,255,176,248,247,65,255,67,166,253,189,94,63,93,183,63,202,119,255,101,12,224,138,9,
            200,23,217,234,205,178,126,103,171,179,167,104,94,81,253,119,181,147,135,126,215,166,255,169,109,245,85,247,1,180,85,255,
            99,219,13,228,243,199,207,133,156,191,223,198,167,136,246,167,244,255,199,196,0,230,87,223,28,105,23,72,217,142,121,199,
            79,151,189,38,231,255,179,245,253,178,255,231,247,189,200,95,147,223,166,54,92,219,152,240,215,157,250,220,139,235,159,254,
            171,127,39,127,47,251,125,229,184,112,178,152,54,224,113,235,31,248,15,139,255,16,244,159,99,0,246,191,182,119,254,169,
            14,38,231,31,115,189,119,100,139,19,232,83,215,183,245,239,184,218,237,99,245,95,199,44,174,49,99,101,198,216,135,198,
            219,165,94,223,164,246,23,137,1,92,227,46,108,239,75,248,230,21,242,205,51,100,203,71,249,92,232,53,124,36,23,214,
            126,250,158,162,253,177,227,255,99,99,128,178,250,111,155,67,211,166,253,252,221,213,102,80,199,252,63,174,190,95,246,255,
            252,174,55,181,221,82,27,46,181,229,110,114,228,119,159,248,179,99,127,252,179,55,172,254,217,179,27,156,252,236,11,210,
            199,75,255,79,199,233,60,58,95,182,1,243,59,225,109,232,3,6,255,97,243,239,50,98,198,233,243,188,227,90,255,229,
            123,255,188,237,186,159,142,7,228,123,5,60,174,89,107,15,251,127,142,45,138,232,191,52,91,95,177,107,204,88,85,58,
            58,206,235,199,169,255,174,113,15,177,113,128,126,159,211,214,22,194,207,133,212,126,253,95,146,246,211,117,169,218,111,51,
            170,247,135,204,21,3,148,209,127,215,156,154,186,60,197,190,199,59,14,253,167,62,91,233,255,55,250,188,49,228,215,217,
            223,175,119,214,191,252,199,255,252,192,191,254,95,93,255,219,240,196,159,63,71,231,109,180,242,169,239,184,250,128,187,160,
            127,224,63,197,159,184,19,159,190,240,239,139,254,199,204,247,51,50,111,156,168,71,167,190,251,239,90,15,88,235,130,92,
            167,37,181,206,174,205,53,87,33,89,145,120,98,8,250,31,138,7,170,208,127,91,28,160,239,107,203,11,250,207,88,251,
            93,227,255,138,212,251,139,232,190,43,14,224,24,128,244,92,167,67,154,62,110,59,223,54,239,127,234,24,128,58,230,255,
            73,173,255,233,186,30,213,255,184,237,215,214,255,219,183,250,47,248,247,139,127,31,244,63,101,13,0,50,223,154,127,177,
            115,145,132,98,0,214,127,155,143,79,213,127,217,238,207,227,197,120,204,88,209,246,132,62,235,127,204,250,65,161,245,8,
            82,245,223,53,95,67,72,251,125,250,159,162,253,31,124,233,191,188,186,79,199,125,154,111,59,206,49,0,233,57,29,247,
            197,0,242,184,77,255,229,187,255,69,99,128,58,230,255,137,233,255,149,254,254,191,93,96,204,234,231,39,141,182,229,216,
            47,219,187,223,111,90,249,253,31,144,255,223,228,136,239,124,161,171,253,223,224,223,95,254,67,208,127,87,60,144,50,238,
            88,143,5,112,205,43,104,235,231,213,62,222,86,207,11,105,191,109,221,247,50,253,9,125,213,127,91,28,224,210,126,223,
            249,85,234,191,109,30,7,249,95,202,88,206,198,69,234,40,157,195,122,187,255,118,239,179,218,126,59,157,63,114,60,239,
            255,223,100,59,51,127,179,93,51,59,231,197,255,202,191,211,126,62,135,175,225,235,15,220,250,244,145,190,0,155,222,7,
            227,129,128,246,199,180,245,219,198,12,54,49,254,155,124,57,249,122,237,247,201,184,15,152,52,128,231,122,165,250,32,183,
            3,211,113,57,254,91,251,255,46,140,127,7,255,126,243,31,162,254,135,230,9,214,99,252,101,255,101,232,189,64,215,56,
            47,89,103,79,209,107,151,246,215,29,3,140,91,191,235,212,255,216,243,109,58,94,86,255,245,123,28,250,127,180,197,0,
            116,13,107,63,235,255,200,184,62,210,239,117,54,127,227,41,155,179,254,134,153,145,198,191,233,34,19,52,58,143,175,25,
            49,143,206,251,142,83,218,109,239,254,167,212,247,99,245,255,190,151,77,190,77,125,180,182,253,49,254,95,190,255,173,219,
            122,201,228,24,48,170,219,113,63,48,247,247,146,30,240,54,215,253,154,120,255,123,232,252,139,112,247,241,167,251,116,145,
            63,244,63,126,13,0,223,188,193,174,121,5,109,239,43,201,125,82,71,100,155,189,244,243,182,245,123,98,251,253,109,218,
            95,116,76,193,144,44,229,61,6,87,251,64,202,184,194,216,247,56,109,255,167,47,6,204,222,3,156,208,92,253,126,223,
            150,251,60,56,170,229,19,250,191,203,81,95,55,187,28,249,245,92,255,191,255,162,49,223,254,205,116,163,253,172,255,116,
            254,226,183,63,106,118,61,252,43,35,182,219,33,95,50,43,118,190,202,249,94,1,27,157,67,109,6,92,239,247,181,169,
            133,230,212,208,115,121,150,173,255,75,109,112,245,1,147,102,132,222,1,163,249,220,88,3,168,126,199,58,192,70,219,180,
            159,125,127,91,230,127,235,43,255,24,157,247,197,5,252,155,180,63,230,29,192,174,254,255,125,213,255,144,142,187,230,243,
            211,218,173,245,220,231,123,104,31,249,102,249,238,159,244,245,190,122,123,74,125,221,182,70,161,173,63,1,250,95,157,254,
            87,241,94,65,236,123,156,49,99,0,229,187,31,183,173,220,127,82,255,39,234,250,164,251,79,191,48,57,199,239,150,203,
            31,54,95,255,167,73,61,127,211,71,38,124,248,230,123,155,125,118,191,52,51,214,127,155,246,179,177,254,47,219,245,195,
            153,81,31,2,25,247,7,144,166,147,145,198,191,241,66,17,119,236,121,255,212,252,2,235,250,15,232,188,80,255,90,76,
            123,154,173,175,96,171,255,245,191,51,163,124,41,227,59,116,125,217,213,7,76,117,52,57,14,92,107,0,181,237,102,253,
            187,19,70,227,188,249,59,237,215,190,191,77,243,191,15,157,191,230,62,84,254,125,212,255,148,53,0,116,92,224,27,163,
            108,91,3,208,230,235,125,218,95,100,204,158,110,71,224,239,122,124,1,116,190,157,245,127,93,247,215,237,57,242,191,180,
            253,143,242,63,214,250,79,218,255,216,132,238,111,121,232,99,230,203,207,25,243,149,231,214,233,255,236,3,114,253,159,183,
            249,62,102,227,139,141,217,102,237,132,61,110,177,137,253,116,156,206,99,253,183,197,0,60,150,128,227,14,50,106,119,160,
            79,158,95,136,207,11,205,169,29,51,167,70,157,250,31,211,6,172,235,128,90,3,168,77,151,250,117,105,108,23,249,122,
            54,218,166,253,116,92,251,254,174,172,127,7,254,195,225,223,85,248,52,223,183,6,128,205,183,164,190,255,167,215,1,118,
            233,191,239,29,128,152,24,192,118,31,142,3,88,55,160,239,213,142,103,40,170,255,169,115,56,240,152,144,208,24,64,238,
            47,162,227,223,250,216,135,204,236,13,103,100,115,249,210,156,190,164,221,52,191,239,22,111,255,166,89,240,168,49,11,31,
            155,212,242,185,243,143,48,179,183,220,221,204,158,183,220,204,95,112,132,217,228,146,81,205,223,250,107,163,219,116,156,206,
            155,189,213,30,102,206,166,11,205,236,55,109,49,105,19,191,69,198,99,1,100,220,145,181,59,28,244,72,246,201,243,11,
            243,185,62,189,183,189,11,40,227,0,95,121,171,67,255,67,239,129,185,52,128,250,115,39,235,130,235,180,96,157,241,62,
            58,238,242,253,109,107,251,5,255,97,243,239,178,254,135,234,236,116,92,207,247,207,122,154,242,190,159,111,220,146,140,1,
            92,243,11,74,31,31,211,103,31,26,251,71,102,91,15,24,54,30,253,15,253,134,212,127,57,38,196,55,6,80,143,23,
            144,250,63,115,255,199,204,204,131,190,97,102,30,249,93,51,243,184,31,154,153,71,255,165,153,185,226,91,153,205,91,180,
            202,236,112,252,247,204,142,171,159,52,243,183,61,38,211,119,210,252,173,31,177,216,215,214,233,255,196,121,59,30,247,173,
            204,118,121,199,218,124,44,0,219,33,123,92,159,235,63,175,43,176,197,138,181,35,235,11,208,57,84,255,15,205,169,237,
            42,87,146,235,56,244,223,85,7,212,26,48,249,14,247,164,14,176,22,176,241,62,58,206,239,122,135,124,255,184,235,126,
            224,63,108,254,93,132,207,151,104,211,117,114,242,193,41,239,254,167,188,87,232,234,179,79,157,7,192,150,102,215,59,0,
            208,255,122,245,191,138,54,0,249,92,184,226,57,169,255,182,53,31,14,220,252,109,211,234,255,84,231,223,226,168,111,103,
            245,127,210,243,77,46,53,102,222,14,199,155,61,14,250,164,217,115,255,235,39,245,255,210,201,99,11,191,58,221,248,26,
            58,111,175,125,215,100,182,247,94,87,153,101,123,92,154,25,245,1,112,127,0,233,255,204,101,143,76,198,29,71,124,199,
            204,92,245,244,228,231,196,54,165,137,251,11,184,255,63,181,95,77,199,0,100,172,249,117,234,127,138,6,104,29,96,99,
            127,63,181,61,229,247,187,224,251,193,127,216,252,187,134,212,182,122,214,221,216,247,3,98,230,23,180,93,199,115,12,185,
            234,121,177,125,246,182,54,4,189,102,76,157,115,0,192,210,99,128,152,181,155,109,186,111,27,207,105,139,255,168,254,47,
            219,225,169,30,78,250,191,229,138,111,76,182,233,63,54,89,151,39,253,39,237,95,178,226,46,51,127,215,83,204,230,183,
            254,231,132,253,113,210,110,22,198,251,38,142,211,121,123,28,126,219,180,24,96,191,221,62,156,199,0,161,250,63,157,103,
            27,251,87,100,222,31,206,7,214,124,105,117,234,191,108,7,182,105,0,143,9,99,29,152,106,23,158,52,222,199,231,240,
            88,47,155,239,151,237,190,109,209,63,240,31,38,255,62,233,191,30,239,37,117,211,53,22,217,246,206,177,239,221,2,125,
            173,52,151,175,151,115,0,132,52,91,183,35,200,190,127,223,90,128,176,122,181,63,101,94,161,152,121,156,108,99,57,165,
            230,75,211,227,255,182,253,246,132,14,127,195,152,173,86,60,62,217,175,47,244,127,246,14,71,155,217,187,28,151,233,250,
            140,203,38,226,132,47,27,179,224,75,147,54,255,193,169,239,180,159,142,211,121,179,119,124,135,153,189,237,161,217,56,128,
            217,179,118,204,108,206,70,91,100,70,227,1,164,254,147,81,255,63,125,202,254,255,88,237,143,105,83,35,206,77,233,191,
            171,14,40,53,64,235,128,212,2,105,124,76,251,125,237,251,219,86,247,3,255,97,243,239,170,254,75,191,16,26,239,29,
            210,117,223,123,3,49,239,21,176,254,135,218,120,99,199,255,133,250,16,48,7,64,55,244,223,54,135,131,45,6,176,205,
            247,32,247,141,188,255,127,209,228,120,255,173,14,249,154,217,248,146,73,237,207,250,242,119,60,222,236,112,242,211,153,205,
            221,239,66,179,233,21,147,58,79,186,63,239,129,9,251,194,228,39,109,211,126,58,78,231,101,215,156,248,151,102,199,227,
            159,52,59,31,243,205,204,22,31,253,245,204,14,218,235,147,217,188,2,211,230,29,16,235,11,31,182,219,199,157,239,228,
            250,198,229,186,218,210,154,214,255,88,13,144,58,224,51,125,77,23,124,63,248,15,155,127,31,244,223,215,151,235,122,239,
            223,245,238,191,214,253,208,181,60,190,48,52,111,95,72,255,93,247,208,253,1,152,3,160,189,243,10,250,218,114,92,125,
            0,182,190,33,222,166,255,92,206,255,151,205,245,55,231,128,41,155,191,194,204,223,118,165,153,183,248,221,102,207,131,63,
            105,150,28,253,25,51,111,159,115,39,245,255,161,9,141,126,112,210,230,127,97,234,251,220,227,31,205,142,211,121,116,62,
            93,71,182,215,126,31,207,250,0,178,246,255,117,70,191,167,231,28,204,109,221,251,255,190,121,53,244,59,127,161,88,122,
            28,250,175,219,130,67,58,16,99,46,191,223,86,223,15,254,195,230,223,5,184,198,5,197,140,229,98,159,75,62,134,191,
            187,198,40,249,246,203,152,194,53,102,207,213,103,239,139,1,66,115,8,232,121,128,48,7,192,248,214,23,74,25,95,232,
            26,19,34,255,91,223,245,116,14,233,63,205,177,147,205,245,63,161,201,60,78,143,180,122,175,3,174,203,140,244,123,233,
            225,159,202,244,124,254,242,11,205,102,87,77,233,255,194,47,78,89,182,61,177,159,142,211,121,116,62,93,199,250,79,182,
            108,247,75,115,253,95,190,243,249,206,117,7,228,60,65,60,255,47,151,11,91,221,223,247,254,63,239,163,107,199,161,255,
            33,13,96,227,249,226,181,241,124,238,218,186,228,251,193,127,216,252,187,162,255,218,47,164,26,251,222,212,241,132,100,41,
            99,246,92,109,246,58,6,176,245,237,219,222,255,215,239,141,99,12,192,120,245,127,207,213,175,100,22,251,188,217,44,230,
            58,158,95,127,54,189,147,255,134,25,121,255,252,220,205,119,52,115,168,223,126,254,126,102,206,182,135,154,57,59,29,109,
            230,46,61,217,204,63,232,82,51,243,106,99,182,126,104,157,230,63,48,101,180,77,251,233,56,157,71,231,211,117,116,125,
            118,159,137,251,101,247,93,247,27,244,123,179,215,205,249,111,254,248,95,86,227,124,112,29,39,179,189,255,175,227,113,230,
            61,46,253,215,26,192,58,224,210,2,151,241,53,250,94,93,240,177,224,63,108,254,67,208,127,178,34,218,175,99,0,249,
            142,158,107,126,55,91,155,189,110,183,215,237,7,182,57,227,124,235,0,32,6,24,79,60,16,163,255,62,237,143,137,1,
            120,61,64,170,99,103,115,243,211,187,249,235,250,231,119,126,231,19,153,237,116,226,247,50,219,254,61,63,202,108,193,97,
            87,154,153,19,245,251,173,101,221,255,129,169,239,180,159,142,211,121,124,13,223,131,239,73,247,63,120,239,79,154,67,151,
            94,111,94,249,199,71,188,198,249,16,58,143,76,150,35,87,94,140,83,255,93,58,32,181,64,235,129,220,111,187,174,139,
            190,22,252,135,205,191,239,250,79,182,114,230,91,115,75,169,243,187,116,91,143,217,115,181,217,107,253,15,205,31,228,106,
            55,198,56,192,230,237,208,185,255,146,25,233,255,103,79,92,152,239,223,103,227,191,203,44,37,14,136,253,77,214,127,106,
            139,103,163,182,249,125,246,190,50,179,61,15,185,57,179,61,142,252,180,217,253,216,251,204,130,131,47,53,179,62,102,204,
            54,95,154,176,9,173,223,154,116,255,254,201,79,218,166,253,116,156,206,163,243,233,58,190,7,223,243,165,95,62,54,98,
            90,199,57,31,232,59,229,3,239,231,124,136,141,5,108,124,219,160,255,62,29,136,181,62,248,92,240,31,54,255,161,232,
            191,244,61,60,190,160,204,90,125,182,54,123,223,88,47,61,230,155,175,211,125,199,182,113,227,208,255,230,245,159,190,179,
            254,83,251,54,235,158,175,13,156,140,254,67,249,188,21,213,255,125,151,126,116,82,171,247,91,99,246,58,240,6,179,231,
            138,219,50,29,223,99,229,103,205,194,21,87,153,183,94,109,204,162,117,250,191,136,52,255,129,117,159,15,78,238,167,227,
            116,30,157,159,233,255,196,245,116,31,186,223,111,255,254,27,153,213,173,255,100,109,215,255,84,45,232,179,255,5,127,104,
            126,215,244,223,215,70,235,210,255,216,123,199,204,239,38,235,122,49,243,255,240,152,111,219,251,98,182,181,0,49,14,112,
            60,246,190,93,54,29,209,61,218,142,213,60,159,246,185,244,63,51,234,251,95,103,115,55,153,236,255,159,59,119,15,51,
            119,225,114,51,119,251,195,204,220,157,142,54,243,150,158,108,22,30,250,209,172,126,79,58,79,182,237,131,83,198,251,232,
            56,157,71,231,211,117,217,245,19,247,249,199,95,60,17,165,255,146,119,213,249,208,86,253,7,0,160,93,250,127,252,236,
            55,123,141,245,223,118,76,234,63,239,75,185,55,27,233,47,125,250,198,121,147,197,222,207,166,253,122,155,251,28,168,239,
            63,246,190,93,177,27,254,209,140,88,219,210,199,186,85,86,247,200,98,126,143,235,255,187,173,152,236,255,207,236,29,235,
            250,255,87,127,59,179,3,175,253,55,115,192,117,255,102,246,191,238,247,102,249,13,47,153,101,55,254,187,89,118,211,31,
            204,222,159,124,217,236,117,243,148,209,54,237,167,227,116,30,157,79,215,209,245,116,159,84,253,175,34,31,52,95,87,57,
            135,7,4,0,232,127,72,163,185,109,146,190,147,111,226,253,220,54,89,181,254,187,116,187,136,254,199,140,23,179,205,5,
            220,39,253,95,240,186,165,102,199,149,95,201,140,190,183,81,251,89,247,72,239,138,106,127,108,12,192,250,127,192,246,239,
            155,234,3,160,119,243,104,12,192,126,107,50,211,250,191,223,141,47,101,58,191,207,39,39,140,180,255,150,255,200,62,105,
            155,246,211,113,173,255,79,92,127,113,97,253,47,147,15,63,249,196,89,208,127,0,0,106,211,255,148,62,218,34,250,95,
            69,189,223,55,103,108,76,12,240,228,133,103,70,91,83,122,121,205,238,59,38,91,155,245,223,188,242,47,94,43,171,125,
            169,250,191,239,178,171,38,99,128,131,174,55,123,29,113,123,102,75,143,185,215,44,125,215,253,102,143,147,190,108,150,156,
            254,184,89,114,214,19,83,54,177,77,251,233,56,157,199,215,208,245,164,255,100,49,250,95,85,62,16,127,232,63,0,0,
            85,183,255,87,209,55,121,235,193,203,163,77,199,1,178,93,33,69,247,125,113,128,124,63,80,159,215,38,157,124,254,21,
            147,108,116,29,197,38,172,255,161,243,155,142,107,204,31,190,29,212,61,78,219,175,255,223,148,85,181,239,217,63,78,218,
            51,255,105,204,79,255,221,152,255,243,7,99,126,252,251,73,251,222,11,147,246,237,137,100,60,254,107,99,190,242,188,49,
            15,255,163,49,247,63,107,204,103,159,153,50,218,166,253,116,156,206,163,243,249,90,190,23,221,151,238,79,191,195,191,169,
            211,18,147,15,85,231,1,60,32,0,64,255,99,244,191,202,62,90,159,222,187,198,21,196,234,127,72,251,89,255,245,59,
            129,182,119,0,170,208,184,178,154,106,254,249,142,204,138,232,63,95,27,123,15,58,167,209,186,255,132,254,179,30,73,125,
            170,194,124,247,180,233,63,105,52,235,255,15,255,205,152,167,95,156,52,210,243,199,126,53,21,3,144,61,240,236,148,73,
            237,103,253,231,107,165,254,147,189,252,242,63,140,232,127,10,15,253,89,133,193,3,2,0,244,63,164,255,227,232,163,13,
            141,43,140,213,127,219,252,63,82,251,109,227,255,121,95,29,154,23,219,238,193,237,212,90,195,235,54,250,205,212,126,136,
            162,253,22,89,253,63,179,167,149,53,179,239,229,223,255,96,196,94,120,241,47,39,236,135,230,87,191,253,177,249,135,31,
            223,103,126,246,195,7,204,15,255,234,161,204,190,251,253,175,152,31,60,247,183,230,59,255,240,243,9,251,155,117,159,147,
            70,251,127,240,220,95,155,159,254,211,79,51,251,251,127,254,73,118,143,95,253,246,233,236,126,100,217,111,76,232,255,203,
            191,127,50,251,158,146,230,151,255,246,54,167,149,201,3,120,64,0,128,254,135,244,191,142,62,218,80,159,181,212,67,169,
            255,161,246,2,91,93,94,215,245,109,227,255,229,123,7,109,177,108,142,218,197,183,154,213,143,25,167,209,113,58,111,215,
            249,151,140,232,56,109,23,49,126,55,174,169,250,191,91,171,108,22,123,222,164,141,106,164,253,216,139,63,189,203,170,255,
            100,164,227,127,255,207,63,152,208,244,31,101,70,26,63,101,127,59,98,147,231,252,116,221,53,22,253,39,237,95,103,241,
            220,98,247,21,187,31,60,32,0,12,23,230,15,223,49,100,161,62,195,144,254,151,233,131,36,191,84,101,253,223,181,230,
            171,107,254,159,212,49,133,177,125,22,117,104,255,188,131,30,203,205,22,3,116,77,255,255,237,155,231,229,38,235,180,114,
            191,52,173,95,174,243,82,236,55,79,92,152,25,197,1,191,250,201,103,114,189,230,24,224,175,191,177,38,51,110,7,96,
            227,186,62,25,239,163,246,2,50,106,59,160,107,159,251,139,75,115,163,223,32,237,167,207,50,233,117,181,7,20,185,23,
            60,32,0,12,23,180,62,56,233,127,76,159,105,108,255,100,234,125,170,208,127,87,255,122,236,60,2,190,24,64,235,125,
            74,187,69,153,24,65,235,63,235,254,193,215,254,215,180,24,128,245,191,106,171,75,247,57,95,130,90,247,204,213,185,165,
            158,23,187,143,245,159,77,106,246,207,215,94,153,25,233,255,223,255,205,237,185,61,253,248,13,185,113,124,192,198,215,104,
            237,215,250,31,203,45,58,46,40,112,191,113,251,31,204,127,7,254,152,255,111,252,250,63,213,78,90,174,127,181,104,191,
            100,149,245,255,186,222,37,28,103,187,191,212,126,54,87,12,48,247,192,251,163,236,192,235,204,52,163,253,77,232,63,219,
            215,222,189,91,110,82,191,228,254,186,141,126,239,229,191,251,68,102,95,62,109,159,204,190,120,250,65,185,221,119,214,17,
            185,221,115,246,49,78,147,231,201,235,233,126,124,127,178,80,90,116,30,20,205,151,172,109,47,112,191,182,250,124,204,127,
            15,254,136,5,154,209,127,142,1,66,125,169,190,190,197,233,99,146,210,250,42,235,212,24,151,238,23,141,37,198,165,255,
            172,251,155,206,185,126,36,6,40,170,255,46,107,187,254,87,29,39,240,189,164,254,211,247,23,254,207,13,153,233,24,64,
            218,175,126,118,75,110,188,143,175,35,147,247,35,43,194,173,104,76,192,125,123,109,209,127,172,127,7,254,88,255,175,157,
            250,79,230,27,99,28,219,47,233,138,9,66,253,181,60,159,80,140,165,204,71,156,114,223,152,223,74,177,80,186,138,232,
            63,105,63,155,75,255,187,208,254,159,243,92,239,181,153,253,118,237,187,141,249,207,135,204,173,7,110,147,111,243,119,125,
            92,234,151,60,159,143,159,185,96,190,245,126,250,56,125,151,199,95,254,195,151,205,77,135,238,108,78,223,118,251,92,175,
            73,195,79,219,105,137,121,230,241,247,155,23,126,255,136,89,115,212,254,230,148,221,150,153,159,126,253,131,230,87,47,62,
            54,162,255,116,252,186,21,123,230,218,79,215,243,253,158,255,198,25,217,119,250,109,215,239,187,248,218,210,47,243,64,222,
            143,175,207,181,127,194,124,252,199,225,247,135,182,254,59,248,15,155,127,155,113,195,170,109,12,25,233,127,106,191,105,149,
            125,149,69,223,33,164,190,126,214,89,221,255,95,230,221,196,50,239,42,214,169,255,49,245,255,109,230,94,144,219,130,227,
            190,51,205,228,113,155,73,253,175,123,46,32,151,222,105,107,66,255,233,184,214,127,50,169,255,164,239,114,91,214,245,165,
            254,243,181,82,255,249,183,125,250,47,143,187,248,248,244,159,175,103,237,231,182,61,125,61,91,147,190,223,229,243,183,91,
            112,206,172,121,59,93,55,87,27,237,119,105,65,87,52,0,252,135,205,191,11,250,79,107,243,210,103,209,118,211,42,218,
            97,83,245,88,175,149,170,215,35,168,82,251,83,98,129,216,117,18,234,236,255,15,233,123,138,254,143,163,254,207,218,52,
            77,255,255,248,247,73,250,94,68,255,105,155,245,90,182,7,240,54,233,251,254,91,205,31,137,7,230,109,60,35,219,214,
            231,243,119,50,169,185,182,223,191,105,159,165,153,197,234,191,214,123,121,189,212,253,113,234,191,207,247,219,252,125,200,186,
            166,1,224,63,108,254,93,209,255,162,26,94,180,175,146,252,120,213,250,79,227,238,139,172,149,30,99,41,125,5,156,46,
            170,43,83,186,184,222,204,233,74,169,79,247,121,252,127,21,250,175,219,203,93,245,103,215,113,87,123,59,31,183,233,249,
            254,179,222,150,153,140,15,230,110,184,225,200,54,31,167,239,7,204,216,36,51,151,254,51,207,24,253,215,218,45,45,164,
            255,108,116,15,78,19,89,221,190,63,228,247,231,44,190,117,73,200,98,117,160,141,218,7,254,195,228,223,21,80,221,63,
            215,231,136,250,134,175,191,82,183,205,186,218,107,201,143,235,251,21,213,230,42,214,35,168,195,56,93,252,158,27,109,55,
            241,254,255,194,141,222,89,218,170,212,254,208,60,135,177,250,79,207,12,91,221,250,79,186,40,251,3,164,158,75,253,103,
            237,183,233,63,153,212,217,166,244,95,106,189,28,219,195,113,64,19,250,31,227,251,217,183,207,223,241,19,251,146,205,222,
            245,142,67,150,255,211,196,115,60,241,201,198,199,108,58,208,102,13,0,255,97,243,239,156,254,243,24,225,6,244,95,250,
            241,42,244,159,230,17,108,163,254,235,126,137,84,253,207,245,49,97,254,191,42,180,191,106,253,111,91,253,95,106,159,107,
            124,193,1,51,103,78,59,159,182,67,250,47,235,251,218,92,186,205,60,109,241,65,170,254,219,52,191,105,253,151,109,178,
            54,223,47,253,62,251,249,45,246,252,244,113,100,52,103,8,105,192,172,101,95,120,55,239,147,90,160,117,64,222,191,45,
            109,193,224,63,108,254,93,28,255,175,219,7,203,182,63,134,250,95,101,253,159,253,47,175,89,154,178,190,41,91,85,235,
            17,212,161,255,156,174,50,239,1,114,12,160,227,0,222,215,197,118,127,158,43,73,235,175,214,69,173,255,124,236,63,95,
            185,122,228,56,109,219,244,83,30,215,154,172,239,159,107,163,69,255,245,245,174,248,131,143,159,56,103,235,204,92,241,128,
            78,135,175,125,128,249,250,98,8,217,238,31,138,1,154,208,127,89,247,211,190,95,250,125,242,245,155,239,245,217,51,201,
            200,247,179,6,240,54,107,1,95,227,210,128,182,212,1,193,127,216,252,187,168,255,186,126,48,78,253,143,181,170,215,35,
            208,241,69,225,177,2,129,116,217,214,2,12,173,15,168,99,0,105,77,104,127,234,58,63,69,235,255,250,249,178,233,179,
            235,184,214,84,253,124,185,116,215,165,223,182,246,2,105,28,15,52,165,255,69,180,95,190,219,35,173,46,253,143,245,253,
            210,239,207,90,246,224,57,111,93,254,224,165,255,253,212,151,140,244,255,108,180,127,242,188,41,29,104,171,6,128,255,176,
            249,119,93,255,57,6,8,141,47,182,153,205,255,250,198,95,107,31,206,235,192,198,174,33,48,142,181,210,99,246,197,172,
            147,16,115,191,95,220,241,161,105,102,211,106,219,121,85,91,212,255,81,112,14,167,182,234,191,174,239,239,185,209,159,101,
            230,186,135,173,125,33,214,170,208,127,151,246,107,107,66,255,99,124,63,251,253,205,14,120,244,42,233,251,181,255,167,109,
            58,78,231,199,104,64,27,244,15,252,135,201,191,15,250,47,223,23,74,241,63,49,250,111,187,159,75,255,83,214,112,47,
            178,230,64,234,58,7,117,172,79,111,179,38,244,188,108,28,80,116,13,135,50,250,31,106,191,47,171,255,33,253,14,233,
            127,200,66,250,239,106,95,136,53,151,230,31,179,219,107,243,239,252,158,111,29,250,31,170,251,217,124,255,91,14,126,228,
            166,25,135,174,189,141,253,191,203,232,56,157,111,211,128,182,212,1,193,127,216,252,187,10,174,19,232,118,194,42,244,223,
            55,62,203,166,255,141,173,3,79,227,15,199,176,214,124,202,190,54,233,126,236,250,179,101,244,63,85,223,67,218,171,199,
            7,132,174,47,83,119,175,67,255,83,127,79,234,59,235,62,25,237,227,24,192,118,191,186,252,63,251,229,31,77,196,134,
            218,216,247,191,229,224,199,238,126,243,225,79,60,172,219,126,245,39,29,167,243,165,6,200,49,97,82,3,218,162,127,224,
            63,44,254,93,133,172,31,200,54,66,61,222,40,213,47,86,169,255,190,117,5,124,115,22,187,214,125,183,235,255,183,75,
            172,37,255,116,161,251,21,89,111,161,57,157,127,58,152,15,58,63,202,232,127,25,109,45,170,191,85,234,63,183,15,140,
            75,255,121,220,34,107,63,233,190,52,215,253,234,108,251,37,95,191,199,143,141,249,147,115,127,155,25,125,39,99,29,32,
            223,191,201,145,223,125,66,251,127,234,215,226,186,31,125,159,244,255,143,221,205,26,64,253,193,190,58,224,56,245,15,252,
            135,201,191,171,144,117,6,89,135,8,213,239,83,245,223,213,158,201,199,139,174,239,158,186,246,185,124,255,176,170,53,212,
            155,176,50,235,222,199,94,91,230,55,120,13,7,159,89,199,54,182,68,255,139,214,223,91,165,255,235,76,107,63,155,237,
            186,58,219,126,181,255,183,233,192,155,86,126,255,7,127,118,236,143,127,38,219,128,103,221,53,89,231,227,125,244,73,90,
            65,109,197,212,95,236,170,3,142,171,13,24,252,135,205,191,235,250,79,245,5,210,120,155,238,23,213,255,152,246,87,155,
            254,215,162,157,106,173,1,210,254,170,215,144,175,250,126,85,175,183,80,102,189,248,216,244,81,188,55,238,250,63,143,187,
            111,90,255,199,221,254,239,211,126,238,211,107,74,255,121,62,119,242,203,46,13,96,29,160,227,111,88,253,179,103,55,60,
            241,239,126,109,235,7,166,125,111,92,245,195,239,109,124,228,147,143,204,88,177,246,94,170,35,202,58,160,244,255,60,95,
            252,184,245,15,252,135,197,191,235,250,63,173,125,112,230,204,73,43,216,38,154,210,190,202,199,235,154,107,216,122,47,170,
            255,215,180,134,236,56,214,174,175,106,189,248,178,214,102,253,175,163,253,160,141,250,207,239,1,106,237,111,82,255,245,184,
            47,110,239,229,122,159,77,3,94,119,234,115,47,174,127,250,175,254,157,252,189,236,247,149,227,194,201,98,218,128,199,173,
            127,224,63,44,254,125,208,255,145,24,96,204,250,95,70,235,199,189,134,124,157,154,219,246,124,177,233,127,236,252,191,85,
            232,127,168,13,190,45,250,175,223,37,208,250,93,133,254,115,12,160,223,237,169,83,255,93,227,190,249,93,111,173,3,178,
            29,88,250,120,233,255,169,110,72,237,195,212,79,44,219,128,249,157,240,54,244,1,131,255,176,249,119,93,255,67,62,167,
            9,253,31,153,231,77,104,80,236,188,195,190,117,92,248,122,223,188,176,69,214,161,119,221,223,150,62,219,60,8,190,223,
            179,165,55,180,238,173,111,29,60,219,181,54,126,174,117,101,99,242,115,220,227,255,170,210,127,91,27,66,19,250,207,115,
            112,250,222,63,244,221,95,206,227,233,154,11,112,92,250,79,125,182,228,183,201,127,203,177,224,236,239,215,59,235,95,254,
            227,127,126,224,95,255,175,174,255,109,120,226,207,159,35,255,191,209,202,167,190,227,234,3,238,130,254,129,127,127,249,119,
            25,114,78,208,162,237,151,77,232,191,75,175,124,235,196,135,244,42,180,14,76,17,253,183,205,131,24,154,151,126,28,250,
            239,156,71,46,82,255,109,124,10,173,111,32,158,15,214,184,58,235,241,227,236,67,8,149,175,50,250,31,51,247,175,45,
            6,104,178,254,199,254,95,215,245,54,56,249,217,23,184,237,215,214,255,219,151,250,47,165,123,163,207,79,175,235,130,127,
            183,249,119,93,255,57,6,168,83,255,99,253,106,72,159,125,243,16,250,174,119,173,171,162,223,67,116,29,143,93,151,37,
            69,255,125,237,17,69,214,185,143,185,127,104,30,71,223,58,245,85,234,191,173,254,223,22,253,175,218,98,248,232,186,123,
            106,123,67,138,254,203,24,160,137,254,95,94,219,133,237,191,93,96,204,234,231,39,141,182,229,216,47,219,187,223,52,70,
            156,252,255,38,71,124,231,11,93,236,255,6,255,126,243,239,139,254,179,217,244,186,138,185,80,138,232,191,214,231,174,233,
            127,232,250,108,44,98,96,157,218,38,245,223,245,30,167,111,29,219,42,244,191,207,22,171,255,178,28,166,148,49,151,246,
            235,57,61,154,210,127,57,254,155,198,103,147,47,39,95,175,253,62,25,213,237,120,252,55,207,245,74,245,65,110,7,166,
            227,114,252,183,246,255,109,31,255,14,254,253,231,223,7,253,215,113,64,29,250,31,99,33,125,14,173,163,154,170,223,69,
            244,63,101,29,164,113,232,191,111,157,251,174,234,63,143,73,237,99,124,32,245,187,136,254,135,230,254,183,205,241,229,211,
            127,106,163,229,239,247,189,108,76,170,255,231,58,160,173,173,151,140,218,112,121,238,23,126,255,155,125,63,245,247,146,30,
            240,54,215,253,154,122,255,59,149,187,143,63,165,11,252,187,197,127,232,250,239,234,15,232,146,254,251,244,57,52,15,97,
            147,250,47,231,34,98,141,78,93,71,33,118,187,168,254,135,214,177,31,178,254,87,213,79,161,235,239,182,182,56,159,105,
            205,151,122,207,115,1,234,249,189,180,254,199,248,122,159,54,176,191,165,253,174,54,96,170,179,233,185,95,201,183,83,253,
            142,117,128,141,182,105,63,251,254,58,231,127,43,203,221,214,7,78,231,131,127,55,248,67,255,195,49,64,211,250,239,210,
            231,88,253,15,205,75,232,211,255,34,241,67,106,127,122,62,222,110,93,253,63,180,142,13,231,111,172,222,115,219,77,204,
            58,56,41,230,210,127,186,119,221,237,255,109,27,23,80,85,122,92,101,47,118,12,162,158,251,159,231,244,146,243,0,115,
            76,80,199,248,127,242,245,190,62,96,170,163,201,113,224,90,3,168,109,55,235,223,157,48,26,231,205,223,105,191,246,253,
            109,155,255,157,117,145,99,31,240,31,22,255,174,131,235,8,182,53,128,100,63,97,147,250,111,211,239,182,232,127,104,93,
            182,34,250,239,211,103,151,254,187,218,231,57,125,172,255,177,243,48,106,115,173,95,207,233,182,197,23,67,211,255,170,76,
            214,223,125,109,112,161,54,4,215,220,255,108,117,233,191,175,13,56,102,253,55,234,215,165,177,93,228,235,217,104,155,246,
            211,113,237,251,251,182,254,29,248,119,159,127,87,193,245,4,215,90,225,77,251,223,178,250,175,245,206,182,46,156,47,118,
            9,197,15,169,245,227,144,254,135,234,231,90,255,117,250,99,214,137,173,82,255,245,241,38,245,191,175,230,26,167,23,171,
            255,122,206,31,159,213,165,255,161,247,192,124,235,191,79,214,5,215,105,193,58,227,125,116,220,229,251,219,214,246,11,254,
            195,230,223,85,253,183,173,1,100,171,47,116,65,255,203,90,234,186,235,69,214,69,8,173,83,47,181,87,158,95,231,60,
            12,41,107,222,187,210,63,20,253,175,122,126,0,89,119,215,49,64,85,218,95,231,251,255,177,117,64,173,1,147,239,112,
            79,234,0,107,1,27,239,163,227,252,174,119,200,247,143,187,238,7,254,195,230,223,69,200,254,65,174,139,212,62,215,137,
            103,44,87,168,126,94,183,254,215,177,14,66,48,30,16,121,33,245,223,53,79,92,140,46,39,233,191,131,103,204,239,240,
            255,213,53,253,47,163,225,117,232,63,235,183,175,253,45,246,189,63,151,238,215,245,254,95,17,13,208,58,192,198,254,126,
            106,123,202,239,119,193,247,131,255,176,249,119,85,255,101,219,96,221,99,173,125,247,15,105,88,221,227,15,66,233,172,43,
            14,72,153,39,54,69,255,181,86,165,232,127,106,250,135,162,255,117,188,251,39,219,220,108,239,233,133,198,13,114,188,160,
            219,241,66,115,0,213,229,255,101,59,176,77,3,120,76,24,235,192,84,187,240,164,241,62,62,135,199,122,217,124,191,108,
            247,109,139,254,129,255,48,249,119,89,255,57,6,24,231,187,86,169,250,40,219,202,199,153,190,216,56,164,10,253,79,177,
            40,253,175,32,30,232,115,251,127,157,229,65,183,223,203,241,56,161,62,0,215,187,254,182,126,4,151,53,85,7,148,26,
            160,117,64,106,129,52,62,166,253,190,246,253,109,171,251,129,255,176,249,119,77,255,139,190,119,92,71,157,43,52,239,121,
            27,244,63,84,255,174,74,255,203,172,19,91,164,255,63,231,52,38,253,247,182,11,141,51,38,173,241,183,117,29,62,118,
            221,94,219,123,127,250,221,63,219,120,94,29,23,140,83,3,164,14,248,76,95,211,5,223,15,254,195,230,223,21,196,206,
            255,83,133,143,172,90,255,139,180,255,151,109,247,173,67,255,99,231,89,244,29,151,105,210,99,247,147,245,191,96,140,113,
            205,238,59,6,173,139,250,95,119,219,191,109,236,173,212,245,208,243,202,253,4,250,221,63,91,155,128,182,166,218,130,67,
            58,16,99,46,191,223,86,223,15,254,195,230,223,101,253,215,115,1,55,85,71,242,181,125,135,198,231,85,214,6,81,96,
            124,66,31,244,63,101,157,249,33,181,255,215,169,255,186,237,222,54,14,32,230,61,0,50,219,251,254,114,30,32,29,103,
            212,173,255,33,13,96,227,249,226,181,241,124,238,218,186,228,251,193,127,216,252,187,166,255,182,126,195,186,250,3,138,204,
            245,146,170,255,169,239,44,102,26,90,82,255,125,191,89,213,216,197,113,141,95,131,254,87,223,239,111,155,183,39,245,93,
            64,219,59,127,182,123,242,239,213,53,254,63,164,1,172,3,46,45,112,25,95,163,239,213,5,31,11,254,195,230,223,102,
            200,186,135,107,30,50,178,182,204,189,150,90,103,45,162,255,101,121,54,145,87,109,25,191,46,211,210,118,253,111,83,31,
            130,239,157,61,215,187,123,177,107,7,167,204,3,48,78,29,144,90,160,245,64,238,183,93,215,69,95,11,254,195,230,223,
            70,112,251,160,171,127,144,99,129,174,234,127,151,116,180,171,198,121,248,228,133,103,38,219,56,244,191,13,207,178,140,181,
            125,122,237,123,23,144,245,222,213,127,23,19,3,180,69,7,98,173,15,62,23,252,135,205,191,109,250,239,122,247,216,55,
            111,248,184,230,102,15,233,127,170,158,231,125,229,9,245,66,223,111,244,117,142,250,24,235,74,251,127,27,254,35,219,154,
            61,46,237,183,149,65,159,238,167,204,3,212,5,45,232,179,255,5,127,104,254,56,161,251,7,245,152,226,182,249,212,50,
            250,239,28,83,144,216,46,92,84,255,243,241,10,29,127,151,205,197,17,253,255,197,226,0,215,154,61,174,53,251,98,180,
            223,54,159,160,109,157,47,120,64,0,128,254,187,214,7,233,147,85,21,163,20,189,15,244,127,216,250,175,227,70,206,199,
            152,245,122,100,158,187,198,236,250,250,240,92,125,124,240,128,0,0,253,79,137,1,124,245,223,33,244,167,15,185,141,191,
            108,251,191,158,15,160,207,99,252,98,244,63,180,94,31,151,71,173,255,177,26,47,223,255,179,189,3,8,15,8,0,0,
            0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,
            0,0,0,0,0,0,0,0,0,195,195,156,255,241,90,35,13,252,193,31,252,193,31,252,193,31,252,251,207,253,249,87,
            140,121,234,165,73,219,96,173,25,201,3,157,55,125,203,35,240,7,127,240,7,127,240,7,255,161,242,103,222,100,175,190,
            194,140,240,156,187,183,25,177,229,103,79,126,246,37,31,192,31,252,193,31,252,193,31,252,135,200,223,22,227,44,94,255,
            158,105,188,109,70,121,209,151,103,0,252,193,31,252,193,31,252,193,127,104,252,101,62,48,247,133,179,126,153,217,144,242,
            0,252,193,31,252,193,31,252,193,127,104,252,153,59,113,230,79,110,235,224,252,144,237,31,50,111,192,31,252,193,31,252,
            193,31,252,193,191,251,252,99,226,30,109,93,207,3,240,7,127,240,7,127,240,7,255,161,242,47,107,224,15,254,224,15,
            254,224,15,254,224,223,189,216,71,183,127,200,120,200,21,19,201,54,146,174,230,1,248,131,63,248,131,63,248,131,255,144,
            249,167,182,123,72,238,224,15,254,224,15,254,224,15,254,224,63,188,182,143,174,183,127,128,63,248,131,63,248,131,63,248,
            15,181,255,99,238,122,243,204,162,141,86,230,182,217,162,91,50,59,227,9,51,205,110,120,102,202,250,50,254,17,252,193,
            31,252,193,31,252,193,31,252,87,58,185,211,121,100,188,13,254,224,15,254,224,15,254,224,15,254,227,231,81,150,255,226,
            171,76,102,196,109,198,225,191,152,198,159,219,59,244,190,190,252,255,224,15,254,224,223,77,254,240,127,120,254,251,204,223,
            213,247,176,245,51,102,154,21,229,207,156,40,254,145,219,154,63,181,125,112,94,81,62,181,225,25,168,162,252,119,153,127,
            21,207,63,248,131,127,91,249,195,255,193,255,13,189,252,219,158,247,215,172,49,102,227,37,47,100,86,164,28,48,39,221,
            247,193,219,196,143,140,227,34,54,230,222,198,242,159,146,158,174,240,175,179,252,247,129,127,217,231,10,252,219,207,31,254,
            15,254,111,232,254,207,246,191,243,243,79,101,129,44,182,28,208,125,120,221,35,217,7,34,249,211,119,238,247,208,214,244,
            248,199,212,242,31,74,91,151,248,167,150,255,152,116,117,237,255,175,186,252,247,137,127,209,60,235,26,127,248,63,248,191,
            161,251,63,254,93,126,222,245,243,31,83,14,232,122,142,93,242,53,15,85,30,232,124,224,243,121,205,228,113,114,79,41,
            255,182,178,208,69,254,169,229,95,150,133,174,243,79,41,255,154,119,31,248,23,205,159,62,242,135,255,131,255,27,154,255,
            227,52,235,103,220,247,252,187,158,7,186,15,205,121,112,208,169,38,183,217,155,78,229,133,237,93,8,110,235,224,109,178,
            174,149,127,249,60,116,149,127,209,242,175,203,66,23,249,23,41,255,174,120,160,107,252,83,227,31,87,12,212,245,255,31,
            254,15,254,111,104,254,175,200,156,4,190,114,64,199,153,179,54,91,44,164,121,235,62,143,166,230,66,40,90,254,245,51,
            209,85,254,169,229,223,231,3,186,202,63,166,252,251,124,64,215,159,255,162,241,79,151,249,195,255,193,255,193,255,21,43,
            47,58,63,124,220,37,127,91,44,196,241,16,243,228,115,46,59,99,189,220,234,200,135,162,243,50,217,158,135,46,242,175,
            162,252,115,89,232,50,255,34,229,63,197,247,119,129,127,108,252,83,196,247,117,229,255,135,255,131,255,27,178,255,43,90,
            14,66,220,153,63,207,105,204,159,174,126,68,230,254,236,111,206,27,177,182,140,7,213,229,160,171,252,171,42,255,93,255,
            255,203,150,255,190,60,255,69,226,159,161,149,127,248,63,248,191,161,63,255,182,252,11,113,231,53,143,244,247,13,214,154,
            204,228,189,100,220,163,173,141,62,96,72,252,93,101,162,139,252,171,154,167,187,235,255,127,209,248,103,200,229,31,254,15,
            254,111,168,255,63,167,243,132,93,167,204,149,15,204,87,174,105,36,191,203,188,216,254,13,15,131,63,248,131,127,71,226,
            31,252,255,224,15,254,195,228,255,220,239,206,203,237,250,139,94,151,153,228,47,185,73,211,156,121,221,67,240,7,127,240,
            7,127,240,7,127,240,111,119,251,7,197,59,204,89,154,140,131,120,253,99,50,249,93,30,179,197,63,190,60,104,203,127,
            15,254,224,15,254,224,15,254,224,63,84,254,46,227,119,28,92,198,253,29,100,114,190,35,230,206,252,219,58,254,17,252,
            193,31,252,193,31,252,193,31,252,237,252,233,125,6,91,236,67,223,57,254,225,253,220,15,98,227,223,182,247,31,193,31,
            252,193,31,252,193,31,252,135,202,223,151,7,85,141,165,126,85,203,1,254,224,15,254,195,228,111,27,251,85,150,255,3,
            231,190,185,51,121,0,254,195,230,239,202,3,222,119,249,170,25,211,76,206,107,224,59,222,21,128,63,248,131,255,48,249,
            135,222,127,144,118,225,178,5,185,177,159,247,217,147,143,30,154,107,1,248,131,127,151,202,66,76,249,238,139,255,3,127,
            240,7,255,225,241,167,116,202,181,91,92,190,222,101,174,186,95,87,52,0,252,135,205,63,38,127,134,228,255,192,31,252,
            193,127,56,252,229,252,237,252,25,242,253,55,190,107,81,254,221,117,79,246,253,93,232,247,5,255,225,242,79,169,15,244,
            181,239,19,252,193,31,252,135,201,95,142,237,150,115,182,75,95,47,253,125,200,247,235,60,91,124,149,201,215,129,225,123,
            183,109,236,27,248,15,151,127,76,254,108,181,248,78,171,49,151,208,241,174,251,63,240,7,127,240,239,47,127,93,7,180,
            245,249,106,29,8,241,226,107,245,122,112,100,164,9,109,212,64,240,31,38,127,248,63,240,7,127,240,31,50,127,95,123,
            133,109,220,87,236,253,244,154,112,182,181,225,192,31,252,209,254,7,254,224,15,254,224,223,189,248,32,166,109,217,102,93,
            125,71,2,252,135,195,31,254,15,252,193,31,252,135,174,255,117,228,31,248,131,63,0,0,0,0,0,0,0,0,0,0,
            0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,
            0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,16,134,62,119,37,248,131,63,248,131,63,248,131,
            255,208,248,19,223,231,95,49,230,169,151,38,109,131,181,163,235,87,246,125,126,107,240,7,127,240,7,127,240,7,255,161,
            242,103,222,100,175,190,194,140,240,156,187,183,25,177,229,103,79,126,246,37,31,192,31,252,193,31,252,193,31,252,135,200,
            223,22,227,44,94,255,158,105,188,109,70,121,209,151,103,0,252,193,31,252,193,31,252,193,127,104,252,101,62,48,247,133,
            179,126,153,217,144,242,0,252,193,31,252,193,31,252,193,127,104,252,153,59,113,230,79,110,235,224,252,144,237,31,50,111,
            192,31,252,193,31,252,193,31,252,193,191,251,252,99,226,30,109,93,207,3,240,7,127,240,7,127,240,7,255,161,242,47,
            107,224,15,254,224,15,254,224,15,254,224,223,189,216,71,183,127,200,120,200,21,19,201,54,146,174,230,1,248,131,63,248,
            131,63,248,131,255,144,249,167,182,123,72,238,224,15,254,224,15,254,224,15,254,224,63,188,182,143,174,183,127,128,63,248,
            131,63,248,131,63,248,15,181,255,99,238,122,243,204,162,141,86,230,182,217,162,91,50,59,227,9,51,205,110,120,102,202,
            250,50,254,17,252,193,31,252,193,31,252,193,31,252,87,58,185,211,121,100,188,13,254,224,15,254,224,15,254,224,15,254,
            227,231,81,150,255,226,171,76,102,196,109,198,225,191,152,198,159,219,59,244,190,190,252,255,224,15,254,224,223,77,254,240,
            127,120,254,251,204,223,213,247,176,245,51,102,154,21,229,207,156,40,254,145,219,154,63,181,125,112,94,81,62,181,225,25,
            168,162,252,119,153,127,21,207,63,248,131,127,91,249,195,255,225,249,31,58,127,219,243,254,154,53,198,108,188,228,133,204,
            138,148,3,230,164,251,62,120,155,248,145,113,92,196,198,220,219,88,254,83,210,211,21,254,117,198,63,125,224,95,246,185,
            2,255,246,243,31,178,255,195,255,15,254,50,189,242,57,231,231,159,202,2,89,108,57,160,251,240,186,71,178,15,68,242,
            167,239,220,239,161,173,233,241,143,169,229,63,148,182,46,241,79,141,127,98,210,213,181,255,191,234,248,167,79,252,139,230,
            89,215,248,15,217,255,225,249,199,243,47,203,0,63,239,250,249,143,41,7,116,61,199,46,249,154,135,42,15,116,62,240,
            249,188,102,242,56,185,167,148,127,91,44,208,69,254,169,241,143,140,5,186,206,63,37,254,209,188,251,192,191,104,254,244,
            145,255,16,253,31,158,127,60,255,242,153,151,230,122,254,93,229,128,238,67,115,30,28,116,170,201,109,246,166,83,121,97,
            123,23,130,219,58,120,155,172,107,229,95,150,139,174,242,47,26,255,104,159,208,69,254,69,226,31,151,63,236,26,255,84,
            255,239,210,128,174,255,255,67,246,127,120,254,135,249,252,23,153,147,192,87,14,232,56,115,214,102,139,133,52,111,221,231,
            209,212,92,8,69,203,191,246,1,93,229,159,26,255,248,98,160,174,242,143,137,127,124,49,80,215,159,255,162,254,191,203,
            252,225,255,240,252,15,249,249,47,83,94,116,25,240,113,151,252,109,177,16,199,67,204,147,207,185,236,140,245,114,171,35,
            31,138,206,203,100,243,1,93,228,95,69,252,195,62,161,203,252,139,196,63,41,190,191,11,252,99,253,127,145,216,175,43,
            255,255,208,252,31,158,127,60,255,85,148,131,16,119,230,207,115,26,243,167,171,31,133,185,63,251,155,243,70,172,45,227,
            225,117,57,233,42,255,170,226,159,174,255,255,101,227,159,190,60,255,69,252,255,208,202,127,31,253,31,158,127,60,255,101,
            203,65,136,59,175,121,164,191,111,176,214,100,38,239,37,227,30,109,109,244,1,67,226,239,138,9,186,200,191,170,121,186,
            187,254,255,23,245,255,67,46,255,125,240,127,120,254,241,252,151,121,110,78,216,117,202,92,249,192,124,229,154,70,242,187,
            204,139,237,223,240,48,248,131,63,248,119,196,255,227,255,7,127,60,255,195,252,255,159,251,221,121,185,93,127,209,235,50,
            147,252,37,55,105,154,51,175,123,8,254,224,15,254,224,15,254,224,15,254,237,110,255,165,120,135,57,75,147,113,16,175,
            127,76,38,191,203,99,182,248,199,151,7,109,249,239,193,31,252,193,31,252,193,31,252,135,202,223,101,252,142,131,203,184,
            191,131,76,206,119,196,220,153,127,91,199,63,130,63,248,131,63,248,131,63,248,131,191,157,63,189,207,96,139,125,232,59,
            199,63,188,159,251,65,108,252,219,246,254,35,248,131,63,248,131,63,248,131,255,80,249,251,242,160,232,56,138,7,206,125,
            115,107,185,130,63,248,131,63,248,215,201,159,239,217,5,254,182,177,111,85,255,255,109,206,3,240,247,143,127,148,207,243,
            133,203,22,100,198,28,67,246,228,163,135,230,121,1,254,224,15,254,224,223,21,13,208,220,47,95,53,35,55,189,45,247,
            191,170,99,136,249,255,217,248,255,143,125,6,250,242,252,247,157,63,207,91,104,227,10,254,224,15,254,224,223,87,254,46,
            45,208,251,251,168,255,148,94,185,118,141,235,191,118,153,171,238,219,149,103,0,252,71,249,243,216,133,24,238,224,15,254,
            224,15,254,93,230,159,146,79,125,213,127,158,191,158,63,67,255,255,141,239,90,148,127,119,221,147,255,251,46,244,123,131,
            63,248,131,63,248,131,255,240,248,67,255,167,198,182,203,57,235,229,127,45,255,239,208,127,175,219,80,22,95,101,242,117,
            112,100,251,18,248,131,63,248,131,63,248,131,127,215,250,5,82,198,0,118,177,13,192,214,231,173,159,131,16,63,190,86,
            175,135,71,70,207,68,27,203,0,248,131,63,248,131,63,248,15,139,127,108,30,109,181,248,206,220,244,182,62,214,69,126,
            174,116,219,198,125,196,222,79,175,137,103,91,27,15,252,193,31,252,193,31,252,193,31,250,223,189,248,32,166,109,201,102,
            93,251,255,193,31,252,193,31,252,193,127,216,252,251,214,254,63,174,124,3,127,240,7,127,240,7,127,240,135,254,3,0,
            0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,
            0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,48,116,12,125,110,67,240,
            7,127,204,237,9,0,192,16,125,223,243,175,24,243,212,75,147,182,193,218,209,245,27,251,62,255,49,248,131,255,144,249,
            35,254,1,127,240,31,46,127,226,203,126,143,236,213,87,152,145,188,152,187,183,25,177,229,103,79,126,246,37,175,192,31,
            252,135,206,31,241,31,248,131,63,226,127,182,197,235,223,51,205,239,217,140,124,97,95,124,32,248,131,255,16,249,35,254,
            1,127,240,31,46,127,157,23,236,251,22,206,250,101,102,67,209,0,240,7,255,161,242,71,252,7,254,224,63,92,254,210,
            247,145,207,227,79,142,117,216,31,202,248,71,250,198,190,60,3,224,15,254,67,229,143,248,15,252,193,127,184,252,165,255,
            139,225,173,173,15,117,32,240,7,127,240,71,252,7,254,224,63,68,254,101,13,252,193,31,252,17,255,128,63,248,131,127,
            247,184,235,248,71,230,135,43,79,100,140,212,213,60,0,127,240,31,50,127,196,63,224,15,254,195,229,47,99,159,148,152,
            71,250,190,62,248,127,240,7,255,33,243,71,252,7,254,224,63,76,254,67,143,127,192,31,252,17,255,35,254,3,127,240,
            31,26,127,206,131,185,235,205,51,139,54,90,153,219,102,139,110,201,236,140,39,204,52,187,225,153,41,235,203,248,7,240,
            7,255,33,242,71,252,3,254,224,143,254,15,155,255,179,249,62,58,143,140,183,251,236,255,193,31,252,135,204,31,241,31,
            248,131,255,176,248,47,190,202,100,70,60,103,28,254,139,105,220,57,222,209,251,192,31,252,193,31,241,15,248,131,63,248,
            143,143,71,89,254,204,139,248,203,109,237,255,40,246,97,95,73,126,178,47,253,31,224,15,254,93,229,95,69,249,71,252,
            7,254,224,223,78,254,174,190,135,173,39,124,145,182,148,52,241,125,116,219,7,111,83,62,144,113,190,176,177,239,235,131,
            255,235,3,255,178,207,21,248,183,155,127,74,249,71,252,131,248,23,252,251,199,223,86,222,95,179,198,152,141,151,188,144,
            89,106,28,64,199,121,221,3,217,6,34,253,31,125,231,118,15,109,77,142,127,72,141,127,98,210,213,37,254,117,248,191,
            62,241,47,154,103,93,226,159,90,254,135,26,255,160,254,131,248,191,175,252,109,207,61,151,127,242,5,100,49,101,130,182,
            57,237,249,154,71,202,7,106,63,200,231,243,154,137,77,255,239,169,254,79,198,2,93,231,159,226,255,52,239,62,240,47,
            154,63,125,227,95,164,252,15,53,254,65,253,7,245,159,62,242,231,223,229,242,174,203,127,40,14,32,163,119,30,15,58,
            213,228,54,123,211,41,95,104,27,11,201,177,14,111,147,117,197,255,217,52,177,139,252,139,196,63,174,120,160,107,252,83,
            227,31,87,12,212,245,231,191,76,249,31,106,252,131,250,15,234,63,125,249,255,117,25,247,149,127,151,47,160,251,176,207,
            211,102,203,11,237,247,116,155,71,211,239,66,198,250,63,159,47,232,42,255,24,255,231,139,129,186,204,191,76,252,211,23,
            254,69,202,191,141,255,16,227,31,212,127,80,255,233,34,255,162,243,18,216,124,129,207,247,201,60,176,229,5,231,7,243,
            230,115,46,59,99,189,220,234,244,131,101,226,31,46,23,93,230,95,36,254,209,62,161,235,252,99,227,159,34,177,95,91,
            249,87,85,246,135,26,255,160,254,131,250,79,159,254,255,84,159,17,171,253,204,159,231,52,228,79,87,59,10,251,190,103,
            127,115,222,136,181,193,255,217,124,69,87,249,87,21,255,116,157,127,153,248,167,79,252,139,148,253,46,199,255,168,255,160,
            254,131,250,79,53,101,39,228,251,120,205,3,253,125,131,181,38,51,121,47,201,91,91,155,124,96,215,249,87,53,79,101,
            215,255,255,162,254,111,136,207,191,45,14,24,74,252,131,250,15,234,63,67,142,255,245,115,115,194,174,83,230,242,131,236,
            239,228,154,6,242,187,244,133,219,191,225,225,78,249,63,240,239,54,255,178,49,207,80,255,127,91,254,13,41,254,65,253,
            7,245,159,161,254,255,156,111,207,253,238,188,220,174,191,232,117,153,201,124,144,60,165,105,254,188,238,81,215,244,15,252,
            193,127,200,252,17,255,130,63,248,15,143,63,243,102,159,39,77,230,131,92,235,88,126,151,199,108,252,125,121,208,150,255,
            30,252,193,127,168,252,17,255,128,63,248,15,151,191,142,123,180,241,24,71,151,113,123,7,153,156,239,128,125,31,231,65,
            91,199,63,128,63,248,131,63,226,63,240,7,255,33,243,247,249,63,26,207,104,227,78,223,153,63,239,231,118,16,155,255,
            107,235,251,15,224,15,254,224,143,248,15,252,193,127,104,252,125,121,80,116,236,132,236,83,233,194,156,207,224,15,254,67,
            229,143,248,7,252,193,127,184,252,165,175,178,249,62,62,126,249,170,25,185,233,109,185,255,85,29,4,248,131,255,208,249,
            35,254,3,127,240,31,38,127,237,7,109,115,32,247,217,255,129,63,248,15,153,63,226,31,240,7,255,225,242,143,201,31,
            240,7,127,240,71,252,3,254,224,15,254,240,127,224,15,254,224,15,254,224,15,254,224,223,127,254,69,250,64,192,31,252,
            193,31,252,193,31,252,193,191,219,252,183,90,124,103,110,122,91,31,3,127,240,7,127,240,7,127,240,7,127,240,7,127,
            240,7,127,240,7,127,240,7,127,180,127,128,63,248,131,63,248,131,63,248,131,63,248,131,63,248,131,63,248,131,63,248,
            131,63,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,
            0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,
            0,0,0,67,192,208,231,54,6,127,240,7,127,240,7,127,240,31,26,127,226,251,252,43,198,60,245,210,164,109,176,214,
            140,228,65,223,215,63,0,127,240,7,127,240,7,127,240,31,42,127,230,77,246,234,43,204,8,207,185,123,155,17,91,126,
            246,228,103,95,242,1,252,193,31,252,193,31,252,193,127,136,252,109,49,206,226,245,239,153,198,219,102,148,23,125,121,6,
            192,31,252,193,31,252,193,31,252,135,198,95,230,3,115,95,56,235,151,153,13,41,15,192,31,252,193,31,252,193,31,252,
            135,198,159,185,19,103,254,228,182,14,206,15,217,254,33,243,6,252,193,31,252,193,31,252,193,31,252,187,207,63,38,238,
            209,214,245,60,0,127,240,7,127,240,7,127,240,31,42,255,178,6,254,224,15,254,224,15,254,224,15,254,221,139,125,116,
            251,135,140,135,92,49,145,108,35,233,106,30,128,63,248,131,63,248,131,63,248,15,153,127,106,187,135,228,14,254,224,15,
            254,224,15,254,224,15,254,195,107,251,232,122,251,7,248,131,63,248,131,63,248,131,255,80,251,63,230,174,55,207,44,218,
            104,101,110,155,45,186,37,179,51,158,48,211,236,134,103,166,172,47,227,31,193,31,252,193,31,252,193,31,252,193,127,165,
            147,59,157,71,198,219,224,15,254,224,15,254,224,15,254,224,223,125,254,139,175,50,153,17,183,25,135,255,98,26,127,110,
            239,208,251,218,194,99,200,252,135,254,255,131,63,248,195,255,225,255,7,255,226,252,153,19,197,63,114,91,243,167,182,15,
            206,43,202,167,38,242,192,213,247,178,245,68,90,180,245,145,127,19,229,191,203,252,251,254,252,131,63,252,31,252,31,252,
            95,93,207,149,238,251,224,109,226,71,198,113,17,27,115,111,146,191,237,121,127,205,26,99,54,94,242,66,102,69,202,65,
            87,248,167,148,255,148,244,116,233,255,175,171,252,247,129,255,16,202,63,252,31,252,31,252,95,181,121,202,235,30,201,62,
            16,201,159,190,115,191,135,182,113,140,127,180,253,239,252,252,83,89,32,139,45,7,93,227,159,90,254,67,105,235,18,255,
            212,242,31,147,174,46,62,255,85,198,63,125,226,15,255,7,255,215,103,255,87,212,63,186,222,83,160,109,142,93,242,53,
            15,85,30,232,124,224,243,121,205,228,113,113,231,244,242,243,174,159,255,152,114,208,85,254,69,202,191,173,44,116,145,127,
            106,249,151,177,64,215,249,167,196,63,154,119,223,202,63,252,31,252,223,208,252,95,106,249,119,249,0,54,154,243,224,160,
            83,77,110,179,55,157,202,11,219,187,16,220,214,193,219,100,227,240,255,250,25,247,61,255,174,231,129,249,211,39,241,102,
            107,59,255,178,229,95,62,19,93,229,95,180,252,235,242,208,69,254,69,226,31,151,47,232,26,255,58,252,95,23,255,127,
            248,191,225,250,191,50,229,95,231,1,107,190,54,91,44,164,121,235,62,143,186,231,66,40,50,39,131,175,28,240,57,85,
            241,111,123,249,215,101,161,171,252,83,203,127,200,7,116,145,127,76,252,227,139,129,186,254,252,87,229,255,186,196,31,254,
            15,254,47,181,252,251,124,159,75,251,37,127,91,44,196,241,16,115,231,115,46,59,99,189,220,218,208,39,226,43,7,174,
            216,207,149,7,46,254,109,47,255,174,178,210,69,254,85,148,127,46,15,93,230,95,36,254,177,249,254,46,243,175,194,255,
            117,253,255,135,255,27,166,255,43,83,254,153,187,79,251,153,59,207,105,204,159,174,126,52,214,254,103,127,115,222,136,181,
            113,76,4,243,231,245,30,124,255,191,43,22,98,187,104,245,235,91,63,238,201,86,14,186,202,191,170,242,223,245,255,191,
            108,252,211,151,231,191,140,255,27,74,249,135,255,235,143,255,43,91,254,101,218,67,124,121,205,35,253,125,131,181,38,51,
            121,47,89,239,215,214,214,177,65,114,189,167,152,252,160,255,218,101,93,243,1,67,226,239,42,187,93,228,95,118,126,114,
            155,255,235,226,255,95,101,252,51,148,242,15,255,135,242,127,194,174,83,230,138,3,88,239,229,154,70,242,187,140,5,182,
            127,195,195,157,210,127,157,143,50,6,12,181,3,245,161,252,131,191,221,7,14,129,191,47,6,234,10,255,170,214,105,65,
            249,7,255,33,241,167,244,61,247,187,243,114,187,254,162,215,101,38,57,75,109,151,166,53,159,215,61,236,178,254,187,158,
            3,87,44,216,183,231,31,252,193,31,252,193,31,252,251,207,159,235,253,172,249,210,100,59,0,243,39,147,223,229,49,91,
            253,223,23,3,180,61,95,56,237,242,255,79,125,6,186,252,236,131,63,248,131,63,248,131,127,127,249,235,118,127,109,252,
            142,131,203,184,191,159,76,206,119,196,218,207,121,216,198,241,255,177,255,191,107,78,39,219,24,16,253,223,247,225,249,7,
            127,240,7,127,240,7,255,254,241,143,209,127,122,159,193,86,247,231,190,17,25,31,241,56,0,155,254,215,253,254,127,217,
            118,30,87,31,160,139,191,62,79,239,123,224,220,55,119,182,239,23,252,193,31,252,135,193,63,212,246,93,148,255,171,58,
            140,33,241,119,197,0,69,199,205,232,50,213,118,238,180,70,131,156,171,233,194,101,11,74,141,27,162,114,79,246,228,163,
            135,182,222,7,128,63,248,131,255,112,249,23,141,139,98,231,79,238,67,12,208,119,254,190,241,255,124,252,242,85,51,114,
            211,219,114,127,23,185,243,188,77,20,231,113,249,103,211,255,173,220,207,229,220,101,93,241,127,224,15,254,224,63,76,254,
            169,26,216,55,255,15,254,118,174,122,127,31,245,159,210,43,215,110,224,126,29,89,254,125,230,139,253,187,224,3,192,31,
            252,193,127,184,252,83,242,169,175,245,63,240,31,46,127,57,127,51,127,134,202,255,141,239,90,148,127,119,221,147,203,126,
            23,198,61,128,63,248,131,255,48,249,67,255,192,191,72,27,72,95,250,64,228,216,78,57,103,179,44,235,178,188,135,202,
            190,206,43,238,87,228,246,197,182,229,13,248,131,63,248,15,151,255,208,253,63,248,199,243,223,106,241,157,185,233,109,125,
            172,107,99,31,101,29,192,214,223,167,253,64,136,31,95,171,215,131,34,35,159,208,70,31,8,254,224,15,254,195,227,63,
            116,255,15,254,224,239,139,219,108,227,129,98,239,167,215,132,178,173,141,8,254,224,15,254,224,15,255,15,254,104,255,232,
            94,124,16,211,182,232,154,63,2,252,193,31,252,193,31,254,31,252,193,191,127,24,122,254,128,63,248,131,127,247,249,67,
            255,160,127,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,
            0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,
            0,0,0,0,84,139,161,207,109,12,254,152,219,26,0,0,96,136,190,255,249,87,140,121,234,165,73,219,96,237,232,250,
            213,125,95,255,0,252,135,205,31,0,0,96,200,250,207,126,159,236,213,87,152,17,63,63,119,111,51,98,203,207,158,252,
            236,139,14,128,255,176,249,3,0,0,12,61,6,144,182,120,253,123,166,249,125,155,145,22,244,69,3,193,127,184,252,1,
            0,0,16,7,76,249,254,133,179,126,153,217,144,52,0,252,135,205,31,0,0,96,200,218,79,62,159,63,185,173,151,245,
            64,182,255,74,109,232,75,29,24,252,135,203,31,0,0,0,250,31,87,239,211,214,117,13,0,255,97,243,7,0,0,24,
            178,254,151,53,240,7,127,0,0,0,160,123,117,63,221,254,43,235,131,174,58,161,108,35,238,170,6,128,255,176,249,3,
            0,0,12,93,255,83,219,125,165,239,239,131,254,129,255,48,249,3,0,0,12,89,255,135,220,254,11,254,195,230,15,0,
            0,48,244,24,96,238,122,243,204,162,141,86,230,182,217,162,91,50,59,227,9,51,205,110,120,102,202,250,50,254,29,252,
            135,203,31,0,0,0,250,63,234,255,109,190,159,206,35,227,237,62,235,31,248,15,131,63,0,0,0,244,127,165,89,124,
            149,201,140,124,251,140,195,127,49,205,255,115,123,175,222,7,254,224,15,0,0,0,116,215,255,179,79,167,250,159,220,214,
            254,159,218,126,89,43,72,39,186,222,7,14,254,195,229,15,0,0,208,7,29,47,122,29,153,238,251,229,109,242,239,100,
            92,47,100,99,223,223,7,253,3,255,225,242,7,0,0,232,138,159,214,182,245,68,93,76,91,236,184,108,58,135,215,125,
            147,125,192,210,255,211,119,238,247,213,214,166,241,223,69,210,209,39,254,69,243,108,200,252,1,0,0,186,228,175,181,214,
            191,102,141,49,27,47,121,33,51,95,44,160,253,52,109,115,221,45,95,243,85,105,128,214,1,62,159,215,140,111,210,247,
            167,196,63,154,119,31,248,23,205,159,161,240,7,0,0,24,74,59,128,212,58,214,127,138,5,200,98,52,145,230,124,161,
            207,217,155,254,34,55,221,22,44,117,128,219,122,121,155,172,105,255,95,36,254,113,197,3,93,227,159,26,255,184,98,160,
            46,255,255,0,0,0,136,1,38,253,52,235,189,214,127,105,62,93,144,190,95,107,128,172,11,106,191,63,206,62,223,152,
            248,199,23,3,117,153,127,153,248,167,47,255,63,0,0,192,80,117,223,166,241,62,253,215,154,232,170,251,217,52,64,215,
            5,185,62,56,238,126,223,148,248,71,199,3,93,231,31,27,255,248,98,191,174,255,255,0,0,0,67,171,239,167,154,214,
            3,185,222,139,207,255,219,116,64,218,69,171,95,63,182,250,111,153,248,167,235,252,203,196,63,125,226,15,0,0,0,164,
            199,12,114,189,183,144,6,176,175,119,89,83,26,80,118,126,122,155,254,117,137,127,29,241,79,23,249,3,0,0,0,229,
            52,84,214,1,67,237,192,93,247,255,190,24,168,43,252,171,90,167,103,136,255,63,0,0,0,48,93,79,66,117,193,190,
            250,127,240,31,54,127,0,0,128,161,106,255,246,111,120,120,154,255,79,213,128,46,107,31,248,15,151,63,0,0,0,244,
            255,181,206,57,221,108,99,192,180,239,239,131,254,129,255,240,248,3,0,0,12,89,255,185,238,71,239,115,113,221,79,215,
            3,229,121,122,31,248,131,63,0,0,0,208,93,13,72,53,240,7,127,0,0,0,160,95,26,112,249,170,25,249,167,182,
            62,250,126,240,31,54,127,0,0,128,161,199,0,218,207,15,201,255,131,255,176,249,3,0,0,64,255,161,127,224,15,253,
            7,0,0,24,146,254,15,185,15,24,252,49,6,0,0,0,96,168,250,191,213,226,59,115,211,219,250,88,31,245,15,252,
            135,203,31,0,0,0,250,15,253,3,127,232,63,0,0,192,144,244,31,237,223,224,143,246,127,0,0,0,232,63,244,15,
            252,161,255,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,
            0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,
            0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,
            195,69,104,221,123,50,215,121,169,251,99,205,150,182,212,123,198,156,239,75,63,0,12,173,252,215,81,198,138,150,253,20,
            255,84,69,122,108,121,1,0,67,40,255,167,60,99,70,140,203,0,127,151,231,201,79,125,158,235,252,208,111,232,253,58,
            109,41,247,244,165,205,246,251,250,24,202,63,48,196,242,239,42,231,101,202,88,234,126,87,252,159,114,173,171,60,135,124,
            156,205,231,1,192,16,235,255,177,229,220,246,189,72,188,224,42,123,41,215,218,202,115,76,57,71,249,7,160,255,238,24,
            219,181,29,83,182,92,219,177,218,91,228,218,50,251,17,255,3,208,127,119,217,208,251,93,159,101,203,164,171,252,251,234,
            32,177,247,134,254,3,64,121,253,47,82,214,218,172,255,250,56,158,12,96,104,62,192,21,215,167,232,124,74,59,127,74,
            251,191,235,211,197,195,230,47,98,126,31,250,15,12,85,255,67,253,126,161,50,233,59,63,197,39,232,186,73,25,127,18,
            234,47,176,249,11,60,21,192,144,219,0,108,109,251,101,98,236,212,235,125,122,30,163,255,85,214,65,0,96,40,250,159,
            162,231,54,253,140,109,79,8,249,131,212,182,201,42,218,42,208,246,15,64,251,211,117,58,86,115,83,190,199,212,77,202,
            246,255,67,255,1,96,122,140,237,26,79,23,91,102,138,232,191,75,127,235,208,255,216,239,120,50,128,161,149,255,216,113,
            61,33,253,143,141,11,202,140,255,43,50,254,223,215,94,96,219,6,128,33,213,255,83,198,243,167,234,127,234,125,98,125,
            83,108,121,198,248,31,0,136,171,255,247,225,253,255,152,247,139,241,254,47,128,242,95,174,44,165,108,151,41,255,101,203,
            115,217,121,8,0,0,250,223,204,254,42,202,179,239,183,160,255,0,80,125,25,43,122,191,152,242,95,149,254,167,250,32,
            0,0,0,0,0,0,0,0,0,0,0,0,96,88,168,122,190,235,170,230,169,110,203,124,250,49,191,21,202,207,38,243,
            185,170,180,197,60,39,177,121,88,245,88,11,148,218,246,149,255,148,114,91,71,89,45,123,109,74,218,202,248,142,42,203,
            118,29,125,15,85,231,85,19,126,13,40,87,246,159,127,197,140,152,109,191,235,92,62,22,187,95,222,71,254,175,114,155,
            247,133,230,178,241,221,199,245,219,242,184,220,118,165,51,230,183,116,158,218,238,83,87,126,106,94,85,166,173,44,47,87,
            62,219,210,233,58,63,38,109,64,245,229,63,245,249,75,45,183,177,191,155,90,126,66,207,159,235,26,95,218,98,158,233,
            24,223,145,82,254,99,203,91,108,249,47,226,59,98,254,235,178,250,17,227,7,109,121,142,210,91,77,249,215,249,27,235,
            191,67,231,167,222,199,229,71,66,117,141,50,233,140,41,219,49,191,229,202,211,20,61,44,154,159,177,233,47,146,182,178,
            188,92,223,67,249,144,154,54,160,254,242,31,58,94,182,220,22,245,23,101,159,167,84,159,98,187,87,25,223,81,181,255,
            245,233,127,76,153,138,249,173,58,254,71,223,182,171,222,8,244,67,255,125,245,136,148,231,207,167,51,69,159,195,152,223,
            106,155,254,87,149,182,42,120,185,62,93,255,87,234,255,2,64,255,99,158,191,170,244,63,229,55,198,161,255,190,52,164,
            104,110,155,244,223,213,126,8,84,87,254,125,251,99,218,186,138,236,247,253,175,177,243,105,135,202,164,171,13,219,246,188,
            198,182,255,199,252,134,75,39,171,200,207,152,223,172,34,109,101,121,165,250,208,152,255,5,229,191,62,253,15,181,195,135,
            252,70,74,185,173,178,125,216,119,190,75,155,82,218,234,99,245,63,165,237,189,108,123,184,175,111,206,87,78,92,233,141,
            205,219,20,253,72,249,191,98,116,7,250,223,14,253,175,170,30,235,211,53,223,92,152,62,61,47,162,127,41,177,110,76,
            154,171,212,73,95,59,95,221,105,171,139,87,76,28,136,250,255,120,234,255,190,231,47,86,255,99,202,109,108,187,92,106,
            189,48,246,126,101,235,234,69,250,222,83,252,78,204,248,153,212,190,201,152,49,83,177,207,64,172,126,164,244,149,196,142,
            231,66,249,111,79,251,127,213,253,2,69,244,191,142,254,255,34,101,172,200,56,150,42,245,191,234,180,85,193,171,72,188,
            131,254,255,118,234,127,168,141,104,156,250,95,164,207,191,108,91,125,209,246,255,152,180,85,221,254,95,149,254,143,171,253,
            31,229,191,158,242,223,212,248,205,34,122,149,210,254,31,59,206,55,37,174,46,170,177,41,227,216,155,204,207,162,99,236,
            139,242,42,211,222,145,242,94,3,80,125,249,247,181,39,87,209,254,95,180,127,171,138,231,169,232,123,62,85,220,51,116,
            109,232,185,47,58,254,63,134,95,168,111,50,101,252,127,217,254,78,140,255,111,174,252,55,245,254,166,237,119,109,219,161,
            180,197,220,167,234,121,178,171,122,199,182,141,249,89,197,188,229,85,189,255,143,247,127,219,93,254,67,255,67,219,231,193,
            175,194,167,164,114,168,251,157,255,162,255,79,209,188,77,253,31,241,254,63,98,128,170,244,170,42,191,224,43,219,85,232,
            127,221,121,91,119,218,154,200,103,204,103,222,189,242,95,84,255,83,127,51,245,249,43,163,213,85,253,86,147,229,167,13,
            250,31,155,15,208,127,0,0,0,0,0,0,0,0,0,0,0,0,32,22,85,182,51,217,238,153,122,159,178,231,135,184,
            197,220,63,246,28,223,111,3,64,155,202,115,76,59,122,209,123,182,121,109,129,54,250,46,248,13,160,77,254,194,53,190,
            216,117,44,102,62,114,185,79,207,97,230,186,167,237,29,39,87,218,92,247,247,113,115,241,210,247,180,109,187,198,95,187,
            126,27,0,198,165,253,161,242,226,42,167,177,247,12,149,77,95,26,202,148,59,215,123,143,169,191,85,149,239,10,165,223,
            247,91,240,27,64,155,244,223,245,252,250,222,63,246,197,208,101,238,25,91,182,98,245,63,229,158,174,239,174,247,175,81,
            142,129,46,149,229,34,250,31,235,7,98,98,249,208,126,95,57,45,227,103,66,254,39,70,255,203,250,13,212,27,128,33,
            234,127,76,153,8,149,177,216,243,202,234,191,239,19,250,15,64,255,235,211,255,80,217,111,90,255,139,166,31,250,15,244,
            161,253,63,166,77,61,86,119,99,252,144,173,188,196,180,227,21,213,255,212,248,30,237,120,64,215,202,114,21,250,95,85,
            27,123,232,124,87,140,225,155,247,168,232,111,133,124,87,40,15,139,248,13,95,59,3,0,116,173,206,224,27,147,227,138,
            37,82,116,58,165,189,192,215,55,88,133,254,163,254,15,12,181,254,31,219,86,151,218,190,22,123,63,223,188,199,85,180,
            41,20,201,195,162,124,160,255,192,208,218,255,171,236,255,79,209,255,80,28,95,182,124,107,255,136,167,9,232,99,89,174,
            90,255,139,148,247,162,250,223,228,152,130,144,223,192,248,127,160,75,237,255,85,140,255,143,29,211,91,164,222,226,107,223,
            44,50,158,63,84,142,109,113,59,226,120,160,141,250,111,123,134,203,148,229,162,239,20,148,29,23,16,211,254,95,85,95,
            94,232,158,69,252,6,250,13,129,182,251,140,54,189,67,91,246,157,223,42,120,185,174,15,113,195,211,4,180,165,44,87,
            81,6,98,239,81,87,26,154,244,51,85,220,51,37,191,224,55,128,54,235,127,145,242,84,103,25,42,163,255,85,166,1,
            229,24,128,254,247,107,109,1,232,63,0,0,0,0,0,0,0,0,0,0,0,0,208,71,52,49,31,127,157,107,252,198,
            254,86,147,107,17,0,0,124,201,120,231,252,47,155,30,0,24,74,153,125,254,149,201,49,168,174,79,219,121,210,184,220,
            248,206,183,237,183,165,65,223,75,255,94,209,223,114,237,119,241,41,115,62,0,12,85,251,125,190,193,85,134,245,182,190,
            135,205,95,20,241,11,174,114,107,187,15,254,81,0,250,239,214,100,87,185,245,105,175,173,140,186,244,53,198,71,20,209,
            255,208,111,132,206,15,229,1,158,40,96,232,126,196,85,54,92,58,111,251,30,26,159,87,212,47,196,166,13,255,40,0,
            253,159,30,191,199,232,191,111,191,43,158,143,141,57,82,245,57,134,75,72,255,99,124,147,109,63,158,46,0,250,31,46,
            147,161,122,7,244,31,0,154,107,183,11,149,83,223,249,190,182,113,87,91,185,47,190,72,109,207,11,181,207,187,184,164,
            250,38,155,239,67,59,34,0,253,127,173,179,110,239,42,147,161,246,127,87,121,75,109,255,139,245,21,40,183,0,234,255,
            175,13,246,215,165,212,189,93,125,116,177,245,255,212,118,130,216,52,248,244,223,23,23,132,234,62,168,71,0,67,175,255,
            87,209,86,231,26,251,151,234,23,82,125,23,254,81,0,250,95,172,255,63,118,191,175,238,80,180,253,63,53,109,85,247,
            255,67,255,1,232,127,90,89,10,105,120,74,251,127,76,27,95,140,31,192,63,10,64,255,227,219,231,170,28,255,87,102,
            252,127,136,91,217,152,197,215,191,128,118,68,96,200,126,36,245,93,154,212,190,61,223,111,197,196,227,41,125,16,248,71,
            129,33,149,219,182,188,255,95,246,221,225,16,183,170,184,224,93,98,0,168,198,143,164,92,95,182,60,162,220,2,64,123,
            245,191,236,111,21,213,255,170,226,5,248,16,0,190,164,94,253,247,221,167,168,63,241,249,17,0,0,0,0,0,0,0,
            0,0,0,0,0,0,24,39,154,232,199,46,58,31,119,204,239,150,73,155,235,218,178,249,86,69,222,150,225,142,167,26,
            232,179,95,168,171,207,62,165,12,213,93,254,209,79,8,52,85,206,79,121,198,76,51,222,47,159,53,185,223,117,126,204,
            126,215,59,57,174,49,185,41,99,248,99,231,23,10,221,191,76,190,197,240,42,187,214,128,47,253,120,170,129,190,251,133,
            216,57,249,139,190,119,84,87,249,47,250,254,66,232,189,6,0,40,83,206,109,177,165,46,151,174,114,239,218,14,157,231,
            139,147,171,122,255,183,236,252,2,69,242,77,151,255,58,211,31,154,95,8,0,186,236,23,82,231,210,8,205,169,49,238,
            242,159,154,190,208,117,120,82,129,58,203,185,237,179,77,250,95,215,254,166,244,191,232,28,36,208,127,96,8,126,161,110,
            253,119,221,179,110,253,15,113,129,254,3,227,106,231,11,149,115,253,252,199,220,199,215,206,103,107,43,43,211,206,87,197,
            186,195,69,243,205,199,201,215,150,31,235,175,92,253,2,208,127,160,111,126,33,117,238,125,155,238,134,238,83,84,87,203,
            150,127,223,239,198,204,73,134,39,20,104,42,206,215,109,126,190,114,30,83,95,136,25,235,83,182,62,159,218,174,94,84,
            255,99,231,26,143,93,35,40,180,47,70,255,225,31,128,62,248,133,212,57,187,67,250,31,91,175,46,147,63,161,242,31,
            242,101,208,127,160,141,229,60,54,206,143,241,23,49,227,100,135,210,254,159,50,111,114,204,124,202,240,15,64,159,252,66,
            236,218,30,62,253,12,205,213,95,68,87,155,238,255,135,254,3,77,181,243,133,250,245,98,219,249,98,238,19,211,206,87,
            197,56,249,54,142,255,247,173,49,156,186,150,1,230,32,7,250,234,23,82,227,222,144,127,40,211,238,87,182,252,151,137,
            231,81,190,129,58,202,121,145,119,99,171,120,135,181,76,26,234,124,7,185,201,247,127,241,94,48,0,191,80,93,249,73,
            77,131,237,252,178,249,83,133,95,195,28,195,64,223,202,185,235,25,30,151,254,251,238,217,53,253,135,127,0,250,236,23,
            234,74,19,244,31,0,0,0,0,0,0,0,0,0,0,0,160,223,136,105,255,45,58,103,117,236,181,41,109,208,77,247,
            35,55,181,182,118,85,233,180,253,7,69,242,176,142,124,43,242,92,85,157,135,69,238,153,154,135,85,228,115,29,101,167,
            235,190,162,236,186,183,85,248,148,50,255,87,153,188,43,251,156,84,145,7,117,251,4,172,119,208,236,184,38,219,60,20,
            174,255,37,117,206,234,186,230,112,47,50,159,182,139,99,234,124,221,161,57,47,170,156,127,59,244,126,124,153,113,240,109,
            153,219,220,149,47,69,222,109,40,243,188,133,206,79,205,67,223,243,208,213,245,15,234,246,21,169,239,123,216,242,173,200,
            123,160,190,114,157,234,79,98,239,99,155,43,199,246,188,20,157,207,163,234,247,121,176,222,65,63,215,59,72,153,155,182,
            170,119,86,202,206,225,26,122,30,203,236,15,205,215,233,122,103,183,12,247,84,253,143,185,127,172,118,181,109,110,243,88,
            109,44,59,231,81,204,252,65,177,49,212,80,214,63,168,211,87,104,159,87,69,190,85,49,143,109,221,254,196,21,139,164,
            196,59,177,249,86,54,31,176,222,65,255,214,59,136,121,151,213,55,79,133,207,7,212,53,135,123,95,245,191,170,249,113,
            98,158,151,182,206,109,94,180,236,150,209,204,113,235,127,87,214,63,168,203,87,20,125,206,161,255,105,249,86,69,62,96,
            189,131,126,173,119,16,106,235,78,157,235,66,247,109,212,49,135,187,47,13,161,249,186,83,206,183,181,241,164,232,127,168,
            157,39,102,30,252,34,237,159,177,125,215,109,153,219,60,102,206,240,80,155,152,175,31,33,212,14,88,180,13,121,104,235,
            31,212,229,43,138,234,124,76,249,42,219,175,17,251,108,219,202,74,202,115,98,123,102,202,180,133,85,213,254,143,245,14,
            170,43,239,109,92,239,32,20,187,217,226,157,88,253,175,107,14,247,144,158,251,226,206,208,249,190,251,84,161,255,49,49,
            97,236,103,168,62,144,218,134,50,206,185,205,125,254,47,117,14,244,113,215,255,83,185,116,101,253,131,186,124,69,93,253,
            35,101,198,189,165,214,231,99,244,63,101,220,91,89,253,175,179,29,4,235,29,244,103,189,131,20,13,76,233,3,172,115,
            14,247,50,250,95,182,29,175,77,250,95,103,255,255,56,230,54,47,211,254,223,38,253,239,235,250,7,117,251,138,34,99,
            55,98,231,195,111,90,255,83,219,255,83,230,249,47,210,15,82,70,223,176,222,193,120,250,255,155,214,127,159,150,198,180,
            17,85,49,166,55,213,239,186,210,92,119,251,94,25,127,22,59,222,183,109,227,255,99,219,250,82,242,42,117,252,127,204,
            216,221,166,214,66,28,218,250,7,117,251,138,148,247,29,92,188,139,142,255,143,233,55,140,201,135,162,227,255,53,7,27,
            215,34,239,143,84,213,191,131,245,14,250,185,222,65,234,187,196,169,239,64,214,241,174,99,149,105,174,243,253,255,182,165,
            173,236,187,190,85,253,183,117,188,27,31,243,142,122,147,115,40,180,97,62,136,161,249,138,58,214,177,168,122,206,130,38,
            159,147,42,230,118,192,122,7,227,123,255,191,104,58,199,81,166,235,154,211,163,138,52,215,53,103,69,91,245,191,174,249,
            127,138,254,183,169,90,221,164,254,23,185,127,91,245,191,110,127,209,6,95,81,228,186,46,232,191,237,62,85,148,145,182,
            234,127,25,255,137,245,14,0,0,0,0,0,0,0,0,0,0,0,0,128,174,161,238,190,237,212,107,99,247,251,210,10,
            0,40,211,245,205,131,159,114,94,209,52,85,217,7,9,63,1,0,110,95,17,26,27,43,207,75,89,223,32,244,158,114,
            202,251,144,250,124,219,54,0,0,225,249,146,66,239,69,196,204,49,20,51,23,191,214,254,148,244,84,249,126,20,252,4,
            0,196,233,127,236,218,42,49,58,239,250,30,122,127,57,118,30,87,148,107,0,240,215,255,83,230,73,140,189,54,20,187,
            187,98,138,42,230,71,241,109,199,204,187,138,167,3,0,194,186,94,133,254,135,230,239,182,197,5,190,185,220,116,108,130,
            114,13,0,205,235,127,236,220,67,77,235,127,108,187,33,0,0,211,219,251,66,239,49,250,244,63,20,75,196,196,5,177,
            115,31,162,92,3,64,90,108,31,179,29,115,109,236,218,186,190,123,217,124,79,202,122,189,49,126,7,250,15,0,197,235,
            255,182,250,68,85,250,31,179,190,135,111,109,183,144,95,1,0,160,30,253,79,89,179,36,86,255,83,234,255,49,105,11,
            173,19,0,0,128,189,12,22,29,19,84,213,56,191,80,91,159,171,157,19,255,36,0,20,215,240,170,245,127,92,237,255,
            190,245,161,225,39,0,192,175,255,174,62,193,208,250,107,41,235,30,151,89,15,41,166,94,1,0,128,93,195,67,227,255,
            139,180,29,148,25,255,95,118,125,116,140,255,7,128,114,62,98,92,115,132,151,157,79,29,113,61,0,196,149,237,216,178,
            30,115,109,108,217,77,241,31,101,253,12,222,255,7,128,106,125,68,17,63,82,231,252,63,208,127,0,40,94,182,203,148,
            173,186,231,255,129,254,3,0,0,0,0,0,0,0,0,0,0,0,0,64,58,234,232,139,143,57,223,149,134,58,214,99,
            79,77,15,0,116,189,44,215,177,166,115,234,239,249,252,76,106,250,139,242,44,147,47,177,215,226,201,3,186,236,51,158,
            127,101,116,44,44,111,135,246,187,62,245,249,252,157,45,229,253,193,152,116,234,251,235,244,200,115,92,231,162,28,3,125,
            41,203,174,178,80,101,25,241,149,107,89,78,93,229,215,149,254,216,119,5,98,56,106,94,182,116,250,210,111,219,182,93,
            131,39,15,232,179,254,219,124,67,138,254,187,238,163,203,125,168,254,31,74,143,54,87,153,14,165,7,0,186,94,150,93,
            230,210,197,80,153,178,149,217,80,121,44,170,255,169,126,32,84,174,203,236,247,249,13,212,27,128,62,250,140,144,63,8,
            233,127,17,95,146,90,238,125,117,152,216,223,135,254,3,208,255,180,178,60,36,253,15,249,13,232,63,208,231,54,67,223,
            115,31,211,158,22,106,23,240,181,251,249,202,189,175,221,193,198,203,151,118,180,255,3,125,46,203,177,125,104,177,109,121,
            49,126,163,202,246,255,212,126,135,84,191,228,59,223,21,99,192,111,0,67,169,255,87,81,103,136,241,37,174,121,63,125,
            122,30,235,111,16,199,3,67,174,255,199,232,191,171,77,45,164,255,85,215,255,99,252,64,108,59,95,170,255,138,189,31,
            218,13,129,161,232,191,142,115,235,106,255,143,213,255,58,250,255,81,134,129,62,235,127,153,216,190,76,251,127,232,183,99,
            230,30,106,66,255,139,244,249,67,255,129,190,249,140,80,189,185,104,155,97,145,241,255,41,227,255,138,140,255,71,185,5,
            250,94,150,109,109,103,85,142,255,247,249,141,148,119,16,138,248,129,162,239,29,148,29,23,128,246,127,160,111,62,35,230,
            125,87,95,252,93,246,189,217,186,223,255,199,123,187,192,16,203,114,83,101,182,108,121,44,234,7,138,204,59,80,133,223,
            128,31,1,134,164,255,117,248,146,152,123,86,85,142,99,120,1,0,244,127,60,186,90,212,15,84,149,206,212,253,240,33,
            0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,
            0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,
            0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,
            0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,
            0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,208,15,252,127,213,98,77,241
    };
};
