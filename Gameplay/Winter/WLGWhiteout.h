#pragma once

#include "CoreMinimal.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"

// A handful of partners from the outdoor dance follow Denis over the sofa.
class FWLGWhiteout
{
    static constexpr int32 GoldCount = 6;
    static constexpr int32 Count = GoldCount + 2;
    TWeakObjectPtr<AActor> Rig;
    TWeakObjectPtr<APawn> Walker;
    TWeakObjectPtr<UStaticMeshComponent> Wings[Count];
    TWeakObjectPtr<UPointLightComponent> Glow;
    double Clock=0., IndoorTime=0.;
    bool Failed=false;

    static UStaticMesh* Ember(const TCHAR* Id)
    {
        const FString Path = FString::Printf(
            TEXT("/Game/WLG_Story/Props/%s/SM_WLG_%s/StaticMeshes/SM_WLG_%s.SM_WLG_%s"), Id, Id, Id, Id);
        return LoadObject<UStaticMesh>(nullptr, *Path);
    }

    bool Prepare(APawn* Pawn, float Dt)
    {
        if (!IsValid(Pawn) || !Pawn->GetWorld() || Dt <= 0.f) return false;
        if (Walker.Get() != Pawn)
        {
            Reset();
            Walker = Pawn;
        }
        if (Failed) return false;
        if (Rig.IsValid()) return true;
        auto* Gold = Ember(TEXT("EmberGold"));
        auto* Violet = Ember(TEXT("EmberViolet"));
        FActorSpawnParameters Params;
        Params.ObjectFlags |= RF_Transient;
        AActor* Owner = Gold ? Pawn->GetWorld()->SpawnActor<AActor>(Params) : nullptr;
        if (!Owner)
        {
            Failed = true;
            UE_LOG(LogTemp, Warning, TEXT("WLG_WHITEOUT guide spawn failed"));
            return false;
        }
        Rig = Owner;
        Owner->Tags.Add(TEXT("WLG_Whiteout"));
        auto* Root = NewObject<USceneComponent>(Owner, NAME_None, RF_Transient);
        Root->SetMobility(EComponentMobility::Movable);
        Owner->SetRootComponent(Root);
        Root->RegisterComponent();
        for (int32 I=0; I<Count; ++I)
        {
            auto* C = NewObject<UStaticMeshComponent>(Owner, NAME_None, RF_Transient);
            C->SetupAttachment(Root);
            C->SetMobility(EComponentMobility::Movable);
            C->SetStaticMesh(I >= GoldCount && Violet ? Violet : Gold);
            C->SetCanEverAffectNavigation(false);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetGenerateOverlapEvents(false);
            C->SetCastShadow(false);
            C->SetAffectDistanceFieldLighting(false);
            C->SetReceivesDecals(false);
            C->SetVisibleInRayTracing(false);
            C->SetVisibility(false);
            Owner->AddInstanceComponent(C);
            C->RegisterComponent();
            Wings[I] = C;
        }
        // The wing and flame materials already emit light. Just one soft,
        // shadowless source adds the reflected pool below the entire group.
        auto* Light = NewObject<UPointLightComponent>(Owner, NAME_None, RF_Transient);
        Light->SetupAttachment(Root);
        Light->SetMobility(EComponentMobility::Movable);
        Light->SetIntensityUnits(ELightUnits::Candelas);
        Light->SetLightColor(FLinearColor(1.f,.50f,.145f));
        Light->SetAttenuationRadius(236.f);
        Light->SetSourceRadius(15.f);
        Light->SetCastShadows(false);
        Owner->AddInstanceComponent(Light);
        Light->RegisterComponent();
        Glow = Light;
        return true;
    }

    void Illuminate(FVector P, double Cd)
    {
        if (auto* L = Glow.Get())
        {
            L->SetWorldLocation(P);
            L->SetIntensity(float(Cd*(1.+.086*FMath::Sin(3.2*Clock)+.037*FMath::Sin(7.5*Clock))));
        }
    }

    void Pose(int32 I, FVector P, double Yaw, double Scale)
    {
        auto* C = Wings[I].Get();
        if (!C) return;
        const double Beat = Clock*(4.4+.19*I)+I*2.15;
        const FRotator R(7.*FMath::Cos(Beat), Yaw+14.*FMath::Sin(Beat*.46), 12.*FMath::Sin(Beat));
        // Origins are at the bottom of the tiny authored meshes.
        C->SetWorldTransform(FTransform(R,P-FVector(0.,0.,Scale),FVector(Scale)));
        if (!C->IsVisible()) C->SetVisibility(true);
    }

public:
    void Reset()
    {
        if (auto* A = Rig.Get(); A && A->GetWorld() && !A->GetWorld()->bIsTearingDown) A->Destroy();
        *this = FWLGWhiteout{};
    }

    void Enter(APawn* Pawn, float Dt)
    {
        if (!Prepare(Pawn,Dt)) return;
        const double Step = FMath::Min(double(Dt),.1);
        Clock += Step;
        IndoorTime += Step;
        // Depart just ahead of Denis in the TV aisle. Rise over the sofa
        // and settle above the cat, clear of the hot glass and log basket.
        const FVector Floor(0.,0.,-6000.);
        const FVector Start(92.,267.,149.), Rest(379.,-215.,86.);
        FVector Sum = FVector::ZeroVector;
        constexpr int32 Visible = Count;
        for (int32 I=0; I<Visible; ++I)
        {
            const double T = Clock*(1.12+.071*I)+2.399963*I;
            const double U = FMath::SmoothStep(0.,2.08+.076*I,IndoorTime-.094*I);
            const double Lift = FMath::Sin(UE_DOUBLE_PI*U);
            const double Orbit = .58+.42*U;
            FVector P = Floor+FMath::Lerp(Start,Rest,U);
            P += FVector(40.*Lift+Orbit*24.*FMath::Cos(T),
                         Orbit*27.*FMath::Sin(T),53.*Lift+14.*FMath::Sin(T*1.71)+6.*FMath::Cos(T*2.92));
            const double Yaw = FMath::Lerp(-57.,-12.,U)+28.*FMath::Sin(.7*T);
            Pose(I,P,Yaw,2.7+.17*(I%3));
            Sum += P;
        }
        Illuminate(Sum/double(Visible),.65-.36*FMath::SmoothStep(.7,3.8,IndoorTime));
    }
};
