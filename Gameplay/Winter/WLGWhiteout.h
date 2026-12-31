#pragma once

#include "CoreMinimal.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"

// One guide and one guest per outdoor waltz pair. Keep the animated gold
// guests on the guest rig and give each of them a violet partner here.
class FWLGWhiteout
{
public:
    static constexpr int32 Count=24;
    static bool VioletGuest(int32 I) { return I%3!=0 && I%2!=0; }

    // Shared loft-local path. Pass through the real opening above the tow
    // team, turn before the partition, then follow Denis along the TV aisle.
    static FVector Hall(int32 I,double Side,double Time,const FVector& Player,double& Size)
    {
        const int32 Row=I/3, Lane=I%3-1;
        const double T=Time-.23*Row-.045*(I%3);
        Size=FMath::SmoothStep(0.,.24,T);
        const double In=FMath::SmoothStep(0.,1.83,T);
        const double Bend=FMath::SmoothStep(.93,3.18,T);
        const double Join=FMath::SmoothStep(2.77,4.95,T);
        const double A=Time*(.78+.039*I)+2.399963*I;
        const double Follow=FMath::Clamp(.64*(Player.X+24.),-42.,138.);
        const FVector Aisle(63.-26.*Row+Follow+Side*8.+8.*FMath::Sin(A),
            309.+44.*Lane+Side*10.+7.*FMath::Cos(A),
            (Lane==0 ? 203. : 181.+15.*Lane)+Side*8.+16.*FMath::Sin(A*1.41));
        const FVector Turn(-502.+272.*In+51.*Bend+10.*Lane*Bend,
            FMath::Lerp(28.*Lane+Side*7.,Aisle.Y,Bend),
            178.+12.*Lane+Side*6.+8.*In*FMath::Sin(A));
        return FMath::Lerp(Turn,Aisle,Join);
    }

private:
    TWeakObjectPtr<AActor> Rig;
    TWeakObjectPtr<APawn> Walker;
    TWeakObjectPtr<UStaticMeshComponent> Wings[Count];
    TWeakObjectPtr<UPointLightComponent> Glow;
    double Clock=0.;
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
            C->SetStaticMesh(!VioletGuest(I) && Violet ? Violet : Gold);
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
        Light->SetIntensity(0.f);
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

    void Enter(APawn* Pawn,float Dt,double RoomTime,double Fire,double ClearGrate)
    {
        if (!Prepare(Pawn,Dt)) return;
        Clock=RoomTime;
        const FVector Floor(0.,0.,-6000.);
        const FVector Start(92.,267.,149.), Rest(379.,-215.,113.);
        const FVector Player=Pawn->GetActorLocation()-Floor;
        FVector Sum=FVector::ZeroVector;
        double Weight=0.;
        for (int32 I=0; I<Count; ++I)
        {
            double Size;
            const FVector Wait=Hall(I,1.,Clock,Player,Size);
            if (Size<=0.) continue;
            const double T=Clock*(1.12+.071*I)+2.399963*I;
            const double Leave=Fire-.031*I;
            const double Cross=FMath::SmoothStep(0.,1.33,Leave);
            const double U=FMath::SmoothStep(1.33,4.,Leave);
            const double Lift=FMath::Sin(UE_DOUBLE_PI*U);
            const double Orbit=.58+.42*U;
            FVector P=FMath::Lerp(Start,Rest,U);
            P.Y+=65.*ClearGrate*U;
            P+=FVector(40.*Lift+Orbit*24.*FMath::Cos(T),
                       Orbit*27.*FMath::Sin(T),53.*Lift+14.*FMath::Sin(T*1.71)+6.*FMath::Cos(T*2.92));
            P=Floor+FMath::Lerp(Wait,P,Cross);
            const double Yaw=FMath::Lerp(-57.,-12.,U)+28.*FMath::Sin(.7*T);
            Pose(I,P,Yaw,Size*(2.7+.17*(I%3)));
            Sum+=P*Size;
            Weight+=Size;
        }
        if (Weight>0.) Illuminate(Sum/Weight,(Weight/Count)*(.65-.36*FMath::SmoothStep(.7,3.8,Fire)));
    }
};
