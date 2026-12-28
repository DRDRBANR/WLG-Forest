#pragma once
#include "WLGRecordings.h"

#include "WLGRangerVoice.h"
#include "Camera/CameraComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"

// The ranger's walnut call on its own braided loop. Keep it between the
// player's tools without taking their slots or changing the inventory.
class FWLGDuckCall
{
    TWeakObjectPtr<AActor> OnLid;
    TWeakObjectPtr<UStaticMeshComponent> Reed;
    TWeakObjectPtr<UPointLightComponent> Fill;
    FWLGRangerVoice Sound;
    int Turn=0, Logged=-1;
    double Age=0., SinceBlow=2.;

public:
    void Prepare(APawn* Pawn)
    {
        Reset();
        if (!IsValid(Pawn) || !Pawn->GetWorld()) return;
        auto* Camera=Pawn->FindComponentByClass<UCameraComponent>();
        if (!Camera) return;
        UStaticMesh* Mesh=nullptr;
        for (TActorIterator<AActor> It(Pawn->GetWorld());It;++It)
        {
            if (!It->ActorHasTag(TEXT("WLG_Jaeger"))) continue;
            auto* C=It->FindComponentByClass<UStaticMeshComponent>();
            if (!C || !C->GetStaticMesh() || C->GetStaticMesh()->GetFName()!=TEXT("SM_WLG_Call")) continue;
            Mesh=C->GetStaticMesh();
            if (!It->IsHidden()) OnLid=*It;
            break;
        }
        if (!Mesh) Mesh=LoadObject<UStaticMesh>(nullptr,
            TEXT("/Game/WLG_Story/Props/Call/SM_WLG_Call/StaticMeshes/SM_WLG_Call.SM_WLG_Call"));
        if (!Mesh || !Pawn->GetRootComponent())
        {
            UE_LOG(LogTemp,Verbose,TEXT("WLG_DUCK_CALL missing prop or pawn root"));
            return;
        }
        auto* Part=NewObject<UStaticMeshComponent>(Pawn,NAME_None,RF_Transient);
        Part->SetupAttachment(Camera);
        Part->SetMobility(EComponentMobility::Movable);
        Part->SetStaticMesh(Mesh);
        Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Part->SetGenerateOverlapEvents(false);
        Part->SetCanEverAffectNavigation(false);
        Part->SetCastShadow(false);
        Part->SetOnlyOwnerSee(true);
        Part->SetHiddenInSceneCapture(true);
        Part->SetVisibleInRayTracing(false);
        Part->SetFirstPersonPrimitiveType(EFirstPersonPrimitiveType::FirstPerson);
        // Register fully behind the lens during dialogue so the renderer
        // can prepare the first-person mesh before the first short lift.
        Part->SetRelativeLocation(FVector(-180.,0.,0.));
        Part->RegisterComponent();
        Reed=Part;
        auto* Light=NewObject<UPointLightComponent>(Pawn,NAME_None,RF_Transient);
        Light->SetupAttachment(Camera);
        Light->SetRelativeLocation(FVector(8.,-10.,5.));
        Light->SetMobility(EComponentMobility::Movable);
        Light->SetIntensityUnits(ELightUnits::Candelas);
        Light->SetIntensity(.075f);
        Light->SetLightColor(FLinearColor(1.f,.82f,.62f));
        Light->SetAttenuationRadius(54.f);
        Light->SetCastShadows(false);
        Light->SetVisibility(false);
        Light->RegisterComponent();
        Fill=Light;
    }

    void Give(APawn* Pawn)
    {
        if (!Reed.IsValid() || Reed->GetOwner()!=Pawn) Prepare(Pawn);
        if (!Reed.IsValid()) return;
        UStaticMesh* Mesh=Reed->GetStaticMesh();
        Reed->SetRelativeLocation(FVector(26.,0.,-33.));
        UE_LOG(LogTemp,Verbose,TEXT("WLG_DUCK_CALL give pawn=%s mesh=%s size=%s"),
            *Pawn->GetActorLocation().ToString(),*Mesh->GetName(),*Mesh->GetBounds().BoxExtent.ToString());
        if (auto* A=OnLid.Get()) A->SetActorHiddenInGame(true);
    }

    void Blow(APawn* Pawn)
    {
        if (!IsValid(Pawn) || Turn>=3) return;
        SinceBlow=0.;
        if (!WLGRecordings::Fx(Pawn->GetWorld(),TEXT("DuckCall"),3)) Sound.Call(Pawn->GetWorld(),Turn);
        ++Turn;
    }

    void Answer(APawn* Pawn,const FVector& Source)
    {
        if (IsValid(Pawn) && Turn>0)
        {
            constexpr const TCHAR* Replies[]={TEXT("VO_41a"),TEXT("VO_41b"),TEXT("VO_41c")};
            if (!WLGRecordings::Play(Pawn->GetWorld(),Replies[Turn-1],WLGSoundMix::Voice,false,&Source))
                Sound.Call(Pawn->GetWorld(),Turn-1,&Source);
        }
    }

    void Tick(APawn* Pawn,float Dt)
    {
        auto* Part=Reed.Get();
        if (!Part || Part->GetOwner()!=Pawn || Dt<=0.f) return;
        Age+=FMath::Min(.1f,Dt);
        SinceBlow+=FMath::Min(.1f,Dt);
        // Show the wood and brass broadside when handed over, then let the
        // loop settle below the frame. The mouthpiece is at -X, bell at +X.
        const double Offer=FMath::SmoothStep(0.,.39,Age)*(1.-FMath::SmoothStep(1.13,1.58,Age));
        const double Raise=FMath::SmoothStep(0.,.215,SinceBlow)*(1.-FMath::SmoothStep(.53,.87,SinceBlow));
        const double Show=FMath::Max(Offer,Raise);
        auto* PC=Cast<APlayerController>(Pawn->GetController());
        if (Show<=0. || !PC || PC->GetViewTarget()!=Pawn)
        {
            if (Part->IsVisible()) Part->SetVisibility(false);
            if (auto* Light=Fill.Get(); Light && Light->IsVisible()) Light->SetVisibility(false);
            return;
        }
        const double Swing=FMath::Sin(9.*Age)*FMath::Exp(-1.85*Age);
        const FVector Display(38.,1.8*Swing,-7.2+.65*Swing);
        const FVector AtMouth(29.,-2.8,-8.6+.17*FMath::Sin(32.*SinceBlow));
        const FVector Target=FMath::Lerp(Display,AtMouth,Raise);
        const FVector P=FMath::Lerp(FVector(26.,0.,-33.),Target,Show);
        const FRotator R(7.+5.*Raise,74.-98.*Raise+6.*Swing,-7.+12.*Raise+10.*Swing);
        Part->SetRelativeLocationAndRotation(P,R);
        if (!Part->IsVisible()) Part->SetVisibility(true);
        if (auto* Light=Fill.Get(); Light && !Light->IsVisible()) Light->SetVisibility(true);
        if (Turn!=Logged && Show>.8)
        {
            FVector Eye;
            FRotator Rotation;
            PC->GetPlayerViewPoint(Eye,Rotation);
            Logged=Turn;
            UE_LOG(LogTemp,Verbose,TEXT("WLG_DUCK_CALL turn=%d eye=%s local=%s world=%s visible=%d"),
                Turn,*Eye.ToString(),*P.ToString(),*Part->GetComponentLocation().ToString(),int32(Part->IsVisible()));
        }
    }

    void Reset()
    {
        Sound.Reset();
        if (auto* C=Fill.Get(); C && C->GetWorld() && !C->GetWorld()->bIsTearingDown)
            C->DestroyComponent();
        if (auto* C=Reed.Get(); C && C->GetWorld() && !C->GetWorld()->bIsTearingDown)
            C->DestroyComponent();
        if (auto* A=OnLid.Get(); A && A->GetWorld() && !A->GetWorld()->bIsTearingDown)
            A->SetActorHiddenInGame(false);
        *this=FWLGDuckCall{};
    }
};
