#pragma once

#include "CoreMinimal.h"
#include "CollisionQueryParams.h"
#include "Components/DecalComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/HitResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"
#include "Math/RotationMatrix.h"

// Game thread only. One owner per world, no per-step actors, MIDs or timers.
class FWLGFootprints
{
    static constexpr int32 Capacity = 96;
    static constexpr int32 Levels = 24;
    struct FMark
    {
        TWeakObjectPtr<UDecalComponent> Decal;
        double Born = 0.;
        int32 Opacity = 0;
        bool Right = false;
    };

    TWeakObjectPtr<UWorld> Scene;
    TWeakObjectPtr<AActor> Holder;
    TWeakObjectPtr<APawn> Walker;
    TWeakObjectPtr<UMaterialInterface> Material;
    FMark Pool[Capacity];
    FVector Previous = FVector::ZeroVector;
    int32 Cursor = 0;
    double Progress = .5;
    double Burial = 0.;
    float UntilFade = 0.f;
    bool Tracking = false;
    bool Right = false;
    bool MissingMaterial = false;

    // Integrate snow cover so that old and new marks fill with the *current*
    // weather. A print survives about two minutes in light snow, 12 s in a gale.
    static double Accumulation(float Dt, float Storm)
    {
        return double(Dt) * (1. + 9. * FMath::Clamp(Storm, 0.f, 1.f)) / 120.;
    }

    static int32 Level(double Age)
    {
        const double T = FMath::Clamp((1. - Age) / .72, 0., 1.);
        return T <= 0. ? 0 : FMath::Max(1, FMath::RoundToInt32(Levels * T*T*(3. - 2.*T)));
    }

    // Strides measured along the actual path. AWLGWalker walks at 155 cm/s,
    // briskly at 300 cm/s. A frame crosses at most one step after reset checks.
    static double StepFraction(double& Phase, double Distance, double Rise, float Dt)
    {
        if (Dt <= 0.f || Distance > 60. || Distance > 370.*Dt + 4. || FMath::Abs(Rise) > 40.)
        {
            Phase = .5;
            return -1.;
        }
        if (Distance < .001) return -1.;
        const double Speed = Distance / double(Dt);
        const double Stride = 64. + 23. * FMath::Clamp((Speed - 155.) / 145., 0., 1.);
        const double Inc = Distance / Stride;
        Phase += Inc;
        if (Phase < 1.) return -1.;
        Phase -= 1.;
        return 1. - Phase / Inc;
    }

    static FLinearColor Color(const FMark& Mark)
    {
        // RG shifts V by half an atlas for the other foot, A controls coverage.
        return FLinearColor(0, Mark.Right ? .5f : 0.f, 0, float(Mark.Opacity) / Levels);
    }

    void Fade(float Dt, float Storm)
    {
        Burial += Accumulation(Dt, Storm);
        UntilFade -= Dt;
        if (UntilFade > 0.f) return;
        UntilFade = .2f;
        for (FMark& Mark : Pool)
        {
            if (Mark.Opacity == 0) continue;
            const int32 Value = Level(Burial - Mark.Born);
            if (Value == Mark.Opacity) continue;
            Mark.Opacity = Value;
            if (UDecalComponent* D = Mark.Decal.Get())
            {
                if (Value == 0) D->SetVisibility(false);
                else D->SetDecalColor(Color(Mark));
            }
        }
    }

    static bool IsSnow(const FHitResult& Hit)
    {
        const UPrimitiveComponent* Surface = Hit.GetComponent();
        if (!Surface || !Surface->bReceivesDecals) return false;
        if (Surface->ComponentHasTag(TEXT("WLG_SnowGround"))) return true;
        const auto* Floor = Cast<UStaticMeshComponent>(Surface);
        const UStaticMesh* Mesh = Floor ? Floor->GetStaticMesh() : nullptr;
        const UMaterialInterface* Snow = Floor ? Floor->GetMaterial(0) : nullptr;
        return Mesh && Snow && Mesh->GetName().StartsWith(TEXT("Land_"))
            && Snow->GetName().StartsWith(TEXT("M_WindSnow_"));
    }

    void Plant(UWorld* World, ACharacter* Player, const FVector& Position, bool IsRight)
    {
        // Offset before tracing: reject a plank or the ice even if the other foot is on snow.
        const FVector Ahead = Player->GetActorForwardVector().GetSafeNormal2D();
        const double Sign = IsRight ? 1. : -1.;
        const FVector Across = FVector::CrossProduct(FVector::UpVector, Ahead);
        const FVector Base = Position + Sign*9.5*Across;
        FHitResult Hit;
        const FCollisionQueryParams Params(SCENE_QUERY_STAT(WLGSnowStep), true, Player);
        if (!World->LineTraceSingleByChannel(Hit, Base, Base - FVector(0.,0.,148.), ECC_Visibility, Params)
            || Hit.ImpactNormal.Z < .70 || !IsSnow(Hit)) return;

        if (MissingMaterial) return;
        if (!Material.IsValid())
        {
            Material = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/WLG_Story/Tracks/M_WLG_Boot.M_WLG_Boot"));
            if (!Material.IsValid())
            {
                MissingMaterial = true;
                UE_LOG(LogTemp, Warning, TEXT("WLG_TRACKS Missing M_WLG_Boot. Snow prints disabled for this world."));
                return;
            }
        }
        if (!Holder.IsValid())
        {
            FActorSpawnParameters Spawn;
            Spawn.ObjectFlags = RF_Transient | RF_DuplicateTransient | RF_TextExportTransient;
            Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
            Holder = World->SpawnActor<AActor>(Spawn);
            if (!Holder.IsValid()) return;
            Holder->SetActorEnableCollision(false);
            UE_LOG(LogTemp, Display, TEXT("WLG_TRACKS ground=%s pool=%d"), *Hit.GetComponent()->GetName(), Capacity);
        }

        FMark& Mark = Pool[Cursor];
        Cursor = (Cursor+1) % Capacity;
        UDecalComponent* D = Mark.Decal.Get();
        if (!D)
        {
            D = NewObject<UDecalComponent>(Holder.Get(), NAME_None, RF_Transient);
            D->SetMobility(EComponentMobility::Movable);
            D->SetAbsolute(true, true, true);
            // Half extents in cm: projector depth, half width, half length.
            D->DecalSize = FVector(2.4,9.,18.);
            D->SetFadeScreenSize(.009f);
            D->SetDecalMaterial(Material.Get());
            Mark.Decal = D;
        }
        Mark.Born = Burial;
        Mark.Right = IsRight;
        Mark.Opacity = Levels;
        // UE DeferredDecal UV = local Z,Y. X points into the slope.
        const FVector Toe = Ahead + Sign*.105*Across;
        const FQuat Rotation = FRotationMatrix::MakeFromXZ(-Hit.ImpactNormal, Toe).ToQuat();
        D->SetWorldLocationAndRotation(Hit.ImpactPoint, Rotation);
        D->SetDecalColor(Color(Mark));
        D->SetVisibility(true);
        if (!D->IsRegistered()) D->RegisterComponentWithWorld(World);
    }

public:
    void Tick(UWorld* World, APawn* Pawn, float Dt, float Storm)
    {
        static TAutoConsoleVariable<int32> Switch(TEXT("wlg.Snow.Footprints"), 1,
            TEXT("Boot impressions on snow. 0 removes all tracks, 1 enables the bounded pool."));
        if (!World || !World->IsGameWorld() || World->bIsTearingDown || Switch.GetValueOnGameThread() == 0)
        {
            if (!Scene.IsExplicitlyNull()) Reset();
            return;
        }
        if (Scene.Get() != World)
        {
            Reset();
            Scene = World;
        }
        if (Dt <= 0.f) return;
        Fade(Dt, Storm);
        ACharacter* Player = Cast<ACharacter>(Pawn);
        if (!IsValid(Player) || Player->GetWorld() != World || !Player->GetCharacterMovement()
            || !Player->GetCharacterMovement()->IsMovingOnGround())
        {
            Tracking = false;
            return;
        }
        const FVector At = Pawn->GetActorLocation();
        if (!Tracking || Walker.Get() != Pawn)
        {
            Walker = Pawn;
            Previous = At;
            Tracking = true;
            Progress = .5;
            Right = false;
            return;
        }
        const FVector Delta = At - Previous;
        const double T = StepFraction(Progress, Delta.Size2D(), Delta.Z, Dt);
        if (T >= 0.)
        {
            Plant(World, Player, Previous + Delta*T, Right);
            Right = !Right;
        }
        Previous = At;
    }

    void Reset()
    {
        for (FMark& Mark : Pool) Mark = FMark{};
        // During world teardown UE owns destruction of transient actors.
        if (AActor* Owner = Holder.Get())
            if (UWorld* World = Owner->GetWorld(); World && !World->bIsTearingDown)
                Owner->Destroy();
        Holder.Reset();
        Material.Reset();
        Scene.Reset();
        Walker.Reset();
        Tracking = Right = MissingMaterial = false;
        UntilFade = 0.f;
        Cursor = 0;
        Burial = 0.;
        Progress = .5;
    }
};
