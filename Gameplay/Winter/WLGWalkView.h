#pragma once
#include "WLGGait.h"
#include "WLGFoley.h"
#include "WLGSwarmCarry.h"
#include "WLGRecordings.h"
#include "Camera/CameraComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/Canvas.h"
#include "Engine/Texture2D.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "UObject/StrongObjectPtr.h"
#include "InputCoreTypes.h"

static TAutoConsoleVariable<float> CWLGWalkBob(TEXT("wlg.Walk.Bob"),1.f,
    TEXT("First person step and landing amplitude, 0 to 1."));

// Runtime only. The eye is offset from the capsule without changing aim,
// collision, portal alignment, or the transform of a cinematic camera.
class FWLGWalkView
{
    TWeakObjectPtr<ACharacter> Walker;
    TWeakObjectPtr<UCameraComponent> Camera;
    FVector Neutral=FVector::ZeroVector, Last=FVector::ZeroVector;
    FWLGGait Gait;
    FWLGFoley Steps;
    int32 IceTake=0;
    TWeakObjectPtr<UAudioComponent> Recovery;
    bool Held=false, Pressed=false;
    float OldJump=0.f;
    TStrongObjectPtr<UTexture2D> Mist;
    struct FPuff
    {
        FVector Origin, Forward, Drift;
        double Age=2., Gain=0.;
    } Puff;

    void PrepareMist()
    {
        if (Mist.IsValid() || !FApp::CanEverRender()) return;
        // A feathered wisp with a broken rim, shared by every exhale.
        constexpr int N=96;
        TArray64<uint8> Pixels;
        Pixels.SetNumUninitialized(N*N*4);
        for (int Y=0; Y<N; ++Y)
            for (int X=0; X<N; ++X)
            {
                double U=(X+.5)*2./N-1., V=(Y+.5)*2./N-1.;
                const double Noise=.18*FMath::Sin(11.*U+6.*V)+.13*FMath::Cos(17.*V-5.*U)
                    +.07*FMath::Sin(24.*U-15.*V)+.045*FMath::Cos(37.*V+13.*U);
                const double W=FMath::Max(0.,1.-U*U-V*V);
                const int I=(Y*N+X)*4;
                Pixels[I]=Pixels[I+1]=Pixels[I+2]=255;
                Pixels[I+3]=uint8(255.*W*W*(.62+.72*Noise));
            }
        Mist.Reset(UTexture2D::CreateTransient(N,N,PF_B8G8R8A8,NAME_None,Pixels));
        if (Mist.IsValid()) Mist->UpdateResource();
    }

public:
    void Reset()
    {
        if (Camera.IsValid()) Camera->SetRelativeLocation(Neutral);
        if (Walker.IsValid())
        {
            if (Pressed) Walker->StopJumping();
            if (auto* Move=Walker->GetCharacterMovement()) Move->JumpZVelocity=OldJump;
        }
        Steps.Reset();
        IceTake=0;
        Walker.Reset();
        Camera.Reset();
        Mist.Reset();
        Gait={};
        Held=Pressed=false;
        Puff.Age=2.;
    }

    void Tick(APlayerController* PC, APawn* Pawn, double Dt, bool Free, bool Outside, bool Footsteps=true, bool AllowJump=true)
    {
        Steps.Tick(float(Dt));
        auto* C=Cast<ACharacter>(Pawn);
        if (!C || !C->GetCharacterMovement()) { if (Walker.IsValid()) Reset(); return; }
        auto* M=C->GetCharacterMovement();
        const FVector Now=C->GetActorLocation();
        const bool Space=PC->IsInputKeyDown(EKeys::SpaceBar);
        if (C!=Walker.Get())
        {
            Reset();
            Walker=C;
            Camera=C->FindComponentByClass<UCameraComponent>();
            if (Camera.IsValid()) Neutral=Camera->GetRelativeLocation();
            OldJump=M->JumpZVelocity;
            M->JumpZVelocity=365.f;
            Last=Now;
            Held=Space;
            PrepareMist();
        }
        const FVector Delta=Now-Last;
        Last=Now;
        Free=Free && !PC->IsMoveInputIgnored() && PC->GetViewTarget()==C &&
             (M->IsMovingOnGround() || M->IsFalling()) && Dt>0. &&
             Delta.SizeSquared()<FMath::Square(14.+Dt*1150.);
        if (Pressed && (!Space || !Free)) { C->StopJumping(); Pressed=false; }
        if (Free && AllowJump && !Held && Space && M->IsMovingOnGround() && C->CanJump())
        {
            C->Jump();
            Pressed=true;
        }
        Held=Space;
        if (!Free)
        {
            Gait={};
            Puff.Age=2.;
            if (Camera.IsValid()) Camera->SetRelativeLocation(Neutral);
            return;
        }
        const double D=FMath::Min(Delta.Size2D(),M->Velocity.Size2D()*Dt);
        const int32 Foot=int32(Gait.Step);
        const double Exhale=Gait.Advance(Dt,D,M->Velocity.Z,M->IsMovingOnGround(),Outside);
        const bool IceSurface=Outside && FWLGLake::OnIce(Now-FVector::UpVector*C->GetSimpleCollisionHalfHeight());
        if (Footsteps && !Gait.Air && Foot!=int32(Gait.Step) && D>0.)
        {
            // The open barn is outdoors for weather. Its deck and sill share a tagged mesh.
            const auto* Floor=M->CurrentFloor.HitResult.GetComponent();
            const bool OnBoards=Floor && (Floor->ComponentHasTag(TEXT("WLG_MillFloor")) ||
                                           Floor->ComponentHasTag(TEXT("WLG_CabinFloor")));
            if (IceSurface && !OnBoards) Steps.IceStep(Pawn->GetWorld(),IceTake++%8,Gait.Running>.48);
            else WLGRecordings::Foot(Pawn->GetWorld(),Outside && !OnBoards,Gait.Running>.48);
        }
        if (Exhale>0. && !Recovery.IsValid())
        {
            // A quiet trace of effort (-26 dB). Mist keeps the full gait envelope.
            constexpr float RecoveryGain=.05f;
            Recovery=WLGRecordings::Play(Pawn->GetWorld(),
                Exhale>.84 ? TEXT("FX_DenisRecover_01") : TEXT("FX_DenisRecover_02"),
                WLGSoundMix::Effects,false,nullptr,RecoveryGain);
        }
        if (!Camera.IsValid()) return;
        const double K=FMath::Clamp(double(CWLGWalkBob.GetValueOnGameThread()),0.,1.);
        Camera->SetRelativeLocation(Neutral+K*FVector(Gait.Fore,Gait.Side,Gait.Up));
        Puff.Age=Outside ? Puff.Age+Dt : 2.;
        if (Exhale>0.)
        {
            FVector Eye; FRotator R;
            PC->GetPlayerViewPoint(Eye,R);
            Puff.Forward=R.Vector();
            Puff.Origin=Eye+R.RotateVector(FVector(17.,1.,-11.));
            Puff.Drift=M->Velocity.GetClampedToMaxSize(160.)+FVector(-4.,7.,13.);
            Puff.Gain=Exhale;
            Puff.Age=0.;
            UE_LOG(LogTemp,Verbose,TEXT("WLG_WALK exhale=%.2f ready=%d"),Exhale,int32(Mist.IsValid()));
        }
    }

    void Draw(UCanvas* Canvas, APlayerController* PC) const
    {
        if (!Mist.IsValid() || Puff.Age>1.2 || !PC || PC->GetViewTarget()!=Walker.Get()) return;
        FVector Eye; FRotator View;
        PC->GetPlayerViewPoint(Eye,View);
        const FVector Right=View.RotateVector(FVector::RightVector);
        for (int I=0; I<7; ++I)
        {
            const double T=Puff.Age-I*.036;
            if (T<=0. || T>=.92) continue;
            const double Travel=1.-FMath::Exp(-2.8*T);
            const FVector P=Puff.Origin+Puff.Forward*(44.*Travel)+Puff.Drift*T+
                FVector(2.*T*FMath::Cos(I*2.7),7.*T*FMath::Sin(I*1.94),3.7*T*FMath::Cos(I*3.1));
            if (FVector::DotProduct(P-Eye,View.Vector())<14.) continue;
            FVector2D At,Edge;
            if (!PC->ProjectWorldLocationToScreen(P,At,true) ||
                !PC->ProjectWorldLocationToScreen(P+Right*(6.+23.*T),Edge,true)) continue;
            const double Width=FMath::Abs(Edge.X-At.X);
            if (Width<1. || Width>Canvas->SizeX*.49) continue;
            const double Fade=FMath::SmoothStep(.0,.135,T)*(1.-FMath::SmoothStep(.16,.92,T));
            const FVector2D Size(Width,.82*Width);
            Canvas->K2_DrawTexture(Mist.Get(),FVector2D(At.X,At.Y)-Size*.5,Size,{0,0},{1,1},
                FLinearColor(.71f,.82f,.91f,float(Puff.Gain*.10*Fade)),BLEND_Translucent,float(74*I+31.*T));
        }
    }
};
