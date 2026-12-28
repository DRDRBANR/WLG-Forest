#pragma once

#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "GameFramework/PlayerController.h"
#include "WLGPrologue.h"

// The broadcast is local fiction. Project graphics onto the three FX sockets
// of the Desk mesh. No web view or second scene render in the main pass.
namespace WLGStream
{
    inline const FLinearColor Ink(.009f,.012f,.026f,.99f), Snow(.92f,.95f,1.f),
        Violet(.59f,.39f,1.f), Coral(1.f,.095f,.087f), Mint(.19f,.86f,.68f),
        Grey(.44f,.52f,.68f);

    inline void Text(UCanvas* C, const FString& S, FVector2D P, double Height, double MaxWidth,
                     FLinearColor Color, bool Center = true, bool Backdrop = false)
    {
        if (S.IsEmpty() || Height < 6. || MaxWidth < 4.) return;
        UFont* Font = GEngine->GetLargeFont();
        float W = 0.f, H = 0.f;
        C->StrLen(Font,S,W,H);
        const double Scale = FMath::Min(Height / FMath::Max(1.,double(H)), MaxWidth / FMath::Max(1.,double(W)));
        if (Backdrop)
        {
            const FVector2D Half(.5*Scale*W+.54*Height,.73*Height);
            C->K2_DrawTexture(nullptr,P-Half,Half*2.,FVector2D::ZeroVector,{1.,1.},
                              FLinearColor(.006f,.009f,.018f,.67f),BLEND_Translucent);
        }
        C->K2_DrawText(Font,S,P,{Scale,Scale},Color,0.f,FLinearColor::Black,
                       {1.,1.},Center,true,true,FLinearColor::Black);
    }

    struct FMonitor
    {
        UCanvas* Canvas;
        FVector Centre, Right;
        double Width = 0.;
        FMonitor(UCanvas* C, FVector Eye, FVector Forward, FVector CentreIn, double Yaw) :
            Canvas(C), Centre(CentreIn)
        {
            const FVector Normal = FRotator(0.,Yaw,0.).Vector();
            Right = FVector(Normal.Y,-Normal.X,0.);
            // Reject grazing angles, the far side of the kitchen and any
            // corner behind the camera. Never draw the chat over the door.
            if (FVector::DotProduct(Normal,(Eye-Centre).GetSafeNormal()) < .46 ||
                FVector::DotProduct(Forward,Centre-Eye) < 38. || FVector::DistSquared(Eye,Centre)>310.*310.) return;
            Width = FVector2D::Distance(P(0,.5),P(1,.5));
        }
        FVector2D P(double X, double Y) const
        {
            const FVector V = Canvas->Project(Centre + Right*((X-.5)*53.8) + FVector(0.,0.,(.5-Y)*29.7));
            return FVector2D(V.X,V.Y);
        }
        void Box(double X,double Y,double W,double H,FLinearColor Color) const
        {
            FCanvasUVTri A,B;
            A.V0_Pos = B.V0_Pos = P(X,Y);
            A.V1_Pos = P(X+W,Y);
            A.V2_Pos = B.V1_Pos = P(X+W,Y+H);
            B.V2_Pos = P(X,Y+H);
            A.V0_Color=A.V1_Color=A.V2_Color=B.V0_Color=B.V1_Color=B.V2_Color=Color;
            Canvas->K2_DrawTriangle(nullptr,{A,B});
        }
        void Label(const FString& S,double X,double Y,double Size,double Space,FLinearColor Color) const
        {
            Text(Canvas,S,P(X,Y),Width*Size,Width*Space,Color,false);
        }
    };

    inline void Draw(UCanvas* C, APlayerController* PC, const FVector& Origin, const FWLGPrologue& Flow)
    {
        FVector Eye;
        FRotator View;
        PC->GetPlayerViewPoint(Eye,View);
        const FVector D = View.Vector();
        FMonitor Left(C,Eye,D,Origin+FVector(215.877,406.851,108.),-108.56);
        FMonitor Centre(C,Eye,D,Origin+FVector(160.,415.9,108.),-90.);
        FMonitor Right(C,Eye,D,Origin+FVector(104.123,406.851,108.),-71.44);
        if (Left.Width > 64.)
        {
            Left.Box(0,0,1,1,Ink);
            Left.Label(TEXT("ПОДПИСКИ"),.06,.12,.064,.75,Violet);
            static const TCHAR* Names[] = { TEXT("Mandarin"), TEXT("north_star"), TEXT("tyho"), TEXT("sneg") };
            for (int32 I=0; I<4; ++I)
            {
                const double Y = .33+I*.17;
                Left.Box(.07,Y-.028,.032,.056,I%2 ? Mint : Violet);
                Left.Label(Names[I],.145,Y,.053,.52,Snow);
                Left.Label(FString::Printf(TEXT("%d мес."),12-I*3),.72,Y,.046,.24,Grey);
            }
        }
        if (Centre.Width > 64.)
        {
            // Keep the original lake, moon and pause symbol on the game screen.
            Centre.Box(0.,0.,1.,.165,Ink);
            Centre.Box(.035,.045,.045,.075,Coral);
            Centre.Label(TEXT("В ЭФИРЕ"),.11,.085,.054,.36,Snow);
            const int32 T = 7484 + int32(Flow.Live);
            Centre.Label(FString::Printf(TEXT("%02d:%02d:%02d"),T/3600,(T/60)%60,T%60),.62,.085,.052,.35,Grey);
            Centre.Box(0.,.82,1.,.18,Ink);
            Centre.Label(TEXT("ПАУЗА"),.05,.91,.059,.36,Snow);
            for (int32 J=0; J<13; ++J)
            {
                const double V = Flow.Line()==FWLGPrologue::ELine::None ? .014 :
                    .043+.068*FMath::Abs(FMath::Sin(Flow.Live*12.+J*.32));
                Centre.Box(.56+.03*J,.96-V,.017,V,Mint);
            }
        }
        if (Right.Width > 58.)
        {
            Right.Box(0.,0.,1.,1.,Ink);
            Right.Label(TEXT("ЧАТ"),.07,.108,.065,.28,Violet);
            Right.Label(TEXT("WELOVEGAMES"),.49,.108,.05,.465,Grey);
            Right.Box(.055,.185,.89,.006,Violet);
            if ((Flow.PlayingShot() && Flow.T >= 1.0f) || Flow.Answer)
            {
                Right.Label(TEXT("Денис"),.07,.32,.067,.265,Coral);
                Right.Label(TEXT("Чат, вы тут?"),.37,.32,.068,.62,Snow);
            }
            if (Flow.Answer)
            {
                Right.Box(.04,.44,.92,.238,FLinearColor(.07f,.04f,.16f));
                Right.Label(TEXT("1001"),.074,.557,.088,.26,Mint);
                Right.Label(TEXT("1001."),.37,.557,.096,.52,Snow);
            }
            Right.Box(.052,.79,.896,.15,FLinearColor(.037f,.043f,.074f));
            Right.Label(TEXT("Написать в чат"),.093,.866,.048,.73,Grey);
        }
    }
}
