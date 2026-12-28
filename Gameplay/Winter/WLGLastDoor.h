#pragma once

#include "WLGEntrySet.h"
#include "EngineUtils.h"

// The baked prop is only a transform and mesh source. The actual frame,
// swinging panel, warm light and blocker are created together in the fog.
class FWLGLastDoor
{
    enum class EState { Idle, Waiting, Built, Fallback };
    EState State = EState::Idle;
    FWLGPortal Portal;
    double Clock=-1.;
    FTransform Pose = FTransform::Identity;
    TWeakObjectPtr<AActor> Marker;
    TWeakObjectPtr<UStaticMesh> Door, Hearth;

public:
    static constexpr double Flash=1.36;
    double Age() const { return Clock; }

    static void Conceal(AActor* Actor)
    {
        if (!Actor->ActorHasTag(TEXT("WLG_Home")) && !Actor->ActorHasTag(TEXT("WLG_Merge"))) return;
        Actor->SetActorHiddenInGame(true);
        Actor->SetActorEnableCollision(false);
    }

    void Reset()
    {
        Portal.Reset();
        Clock=-1.;
        if (State == EState::Fallback)
            if (AActor* A = Marker.Get(); A && A->GetWorld() && !A->GetWorld()->bIsTearingDown)
                A->SetActorHiddenInGame(true);
        Marker.Reset();
        Door.Reset();
        Hearth.Reset();
        State = EState::Idle;
    }

    FVector Prepare(UWorld* World, const FVector& Cue)
    {
        Reset();
        Pose = FTransform(Cue);
        for (TActorIterator<AActor> It(World); It; ++It)
        {
            Conceal(*It);
            const bool Home = It->ActorHasTag(TEXT("WLG_Home"));
            if (!Home && !It->ActorHasTag(TEXT("WLG_Apartment"))) continue;
            auto* C = It->FindComponentByClass<UStaticMeshComponent>();
            UStaticMesh* Mesh = C ? C->GetStaticMesh() : nullptr;
            if (!Mesh) continue;
            if (Mesh->GetFName() == TEXT("SM_WLG_Hearth")) Hearth = Mesh;
            if (Mesh->GetFName() != TEXT("SM_WLG_Portal")) continue;
            if (Home)
            {
                Marker = *It;
                Pose = It->GetActorTransform();
            }
            if (Home || !Door.IsValid()) Door = Mesh;
        }
        State = EState::Waiting;
        return Pose.GetLocation();
    }

    bool Reveal(UWorld* World, bool Joined, const FVector& Delta, double Dt)
    {
        if (!Joined || State == EState::Idle) return false;
        // A single, latched sweep. Backtracking cannot restart it and the
        // frame and panel stay hidden until the light fills the outline.
        if (State == EState::Fallback) return true;
        if (State == EState::Built)
        {
            const double Prev=Clock;
            if (Clock<5. && Dt>0.) Clock+=Dt;
            if (Prev<Flash && Clock>=Flash)
            {
                Portal.Veil(false);
                UE_LOG(LogTemp,Display,TEXT("WLG_STORM door materialized after %.2f"),Clock);
            }
            return Clock>=Flash;
        }
        if (Delta.SizeSquared2D() > 900.*900. || FMath::Abs(Delta.Z) > 320.) return false;
        if (Portal.Build(World,Door.Get(),Hearth.Get(),Pose.GetLocation()))
        {
            Portal.Arrive(Pose,0.f);
            Portal.Veil(true);
            Clock=0.;
            State = EState::Built;
            UE_LOG(LogTemp, Display, TEXT("WLG_STORM door spawned"));
            return false;
        }
        else
        {
            // Never strand the walk behind a partially created barrier.
            Portal.Reset();
            if (AActor* A = Marker.Get()) A->SetActorHiddenInGame(false);
            State = EState::Fallback;
            UE_LOG(LogTemp, Warning, TEXT("WLG_STORM using authored doorway"));
        }
        return true;
    }

    void Open(float Seconds)
    {
        if (State == EState::Built && Clock>=Flash) Portal.Arrive(Pose,Seconds);
        else if (State == EState::Fallback && Marker.IsValid()) Marker->SetActorHiddenInGame(true);
    }
};
