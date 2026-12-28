#pragma once

#include "CoreMinimal.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"

// One local view, ticked on the game thread. No render-thread references to
// the pawn, no actors per flake and no edits to an editor map.
class FWLGWeather
{
    using FHaze = UExponentialHeightFogComponent;
    using FCloud = UInstancedStaticMeshComponent;
    static constexpr int32 FarCount = 768, MidCount = 320, SquallCount = 1280;
    static constexpr int32 Capacity = FarCount + MidCount + SquallCount;
    TWeakObjectPtr<APawn> Owner;
    TWeakObjectPtr<FCloud> Cloud;
    TWeakObjectPtr<FHaze> Haze;
    bool Failed = false;
    float FogRetry = 0.f;
    float AppliedStorm = -1.f;
    FVector LastEye = FVector::ZeroVector;
    double Clock = 0.;

    struct FFogState
    {
        float Density, HeightFalloff, Start, End, Cutoff, MaxOpacity;
        FLinearColor Color, Directional;

        static FFogState Capture(const FHaze& Fog)
        {
            return {Fog.FogDensity, Fog.FogHeightFalloff, Fog.StartDistance,
                    Fog.EndDistance, Fog.FogCutoffDistance, Fog.FogMaxOpacity,
                    Fog.FogInscatteringLuminance, Fog.DirectionalInscatteringLuminance};
        }

        FFogState At(float Strength) const
        {
            // HeightFogCommon.ush: for a uniform layer, transmitted contrast
            // T = exp2(-ln(2) * density * distance_cm / 1000). Runtime setters
            // take unscaled density. At 82, T reaches 2% at 99.3 cm.
            const float S = FMath::Clamp(Strength, 0.f, 1.f);
            if (S <= 0.f) return *this;
            const float D = S * S;
            const float Fade = 1.f - S;
            // Bring haze towards the camera well before the final whiteout.
            // Color is linear, before the existing dusk exposure and TSR.
            const float Weight = FMath::SmoothStep(0.f, 1.f, S);
            const FLinearColor Whiteout(.65f, .739f, .86f, 1.f);
            // Snow crosses the lens at all ranges. Let the dense layer
            // begin just beyond arm's reach so the radio and the nearest
            // pair of pullers read against it. Mode 2 still starts at zero.
            const float Near=172.f*FMath::SmoothStep(.18f,.61f,S)*(1.f-FMath::SmoothStep(.72f,1.f,S));
            return {
                Density + (82.f - Density) * (D * D * S),
                HeightFalloff * Fade,
                Near + Start * (Fade * Fade * Fade * Fade), 0.f, 0.f,
                FMath::Lerp(MaxOpacity, 1.f, FMath::SmoothStep(0.f, .65f, S)),
                Color + (Whiteout - Color) * Weight, Directional * Fade
            };
        }

        void Set(FHaze& Fog) const
        {
            Fog.SetFogDensity(Density);
            Fog.SetFogHeightFalloff(HeightFalloff);
            Fog.SetStartDistance(Start);
            Fog.SetEndDistance(End);
            Fog.SetFogCutoffDistance(Cutoff);
            Fog.SetFogMaxOpacity(MaxOpacity);
            Fog.SetFogInscatteringColor(Color);
            Fog.SetDirectionalInscatteringColor(Directional);
        }
    };
    FFogState Original{};

    void RestoreFog()
    {
        if (FHaze* Fog = Haze.Get()) Original.Set(*Fog);
        Haze.Reset();
        AppliedStorm = -1.f;
        FogRetry = 0.f;
    }

    void UpdateFog(UWorld* World, float Dt, float Storm)
    {
        if (Storm <= 0.f)
        {
            RestoreFog();
            return;
        }
        FHaze* Fog = Haze.Get();
        if (!Fog)
        {
            FogRetry -= Dt;
            if (FogRetry > 0.f) return;
            FogRetry = .5f;
            // WLG_BlueHaze is the map's single active height fog. Do not rely
            // on editor labels (not present in a cooked game).
            for (TActorIterator<AExponentialHeightFog> It(World); It; ++It)
            {
                FHaze* Candidate = It->GetComponent();
                if (!Candidate || !Candidate->IsRegistered() || !Candidate->IsVisible() || It->IsHidden()) continue;
                Fog = Candidate;
                Haze = Fog;
                Original = FFogState::Capture(*Fog);
                AppliedStorm = -1.f;
                break;
            }
            if (!Fog)
            {
                if (AppliedStorm != -2.f)
                    UE_LOG(LogTemp, Warning, TEXT("WLG_WEATHER missing active height fog; snow only"));
                AppliedStorm = -2.f;
                return;
            }
        }
        if (AppliedStorm == Storm || (Storm < 1.f && FMath::Abs(AppliedStorm - Storm) < .001f)) return;
        Original.At(Storm).Set(*Fog);
        AppliedStorm = Storm;
    }

    struct FGrain
    {
        FVector Offset;
        float Radius, Diameter, Response, Sink, Phase, Threshold;
    };
    TArray<FGrain> Grains;
    TArray<FTransform> Transforms;

    FCloud* Prepare(APawn* Pawn, const FVector& Eye)
    {
        if (FCloud* Existing = Cloud.Get()) return Existing;
        if (Failed) return nullptr;
        UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
        UMaterialInterface* Flake = LoadObject<UMaterialInterface>(
            nullptr, TEXT("/Game/WLG_Story/Materials/M_WLGSnowfall.M_WLGSnowfall"));
        if (!Plane || !Flake)
        {
            Failed = true;
            UE_LOG(LogTemp, Warning, TEXT("WLG_WEATHER missing flake material or plane; fog only"));
            return nullptr;
        }
        // The plane is 100 x 100 cm. Transforms carry world coordinates on
        // an identity component, so turning the camera never spins the snow.
        FCloud* Batch = NewObject<FCloud>(Pawn, NAME_None, RF_Transient);
        Pawn->AddInstanceComponent(Batch);
        Batch->SetupAttachment(Pawn->GetRootComponent());
        Batch->SetAbsolute(true, true, true);
        Batch->SetMobility(EComponentMobility::Movable);
        Batch->SetStaticMesh(Plane);
        Batch->SetMaterial(0, Flake);
        Batch->SetForceDisableNanite(true);
        Batch->SetCanEverAffectNavigation(false);
        Batch->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Batch->SetGenerateOverlapEvents(false);
        Batch->SetCastShadow(false);
        Batch->SetAffectDistanceFieldLighting(false);
        Batch->SetReceivesDecals(false);
        Batch->SetVisibleInRayTracing(false);
        Batch->SetHiddenInSceneCapture(true);
        Cloud = Batch;
        FRandomStream Random(20261228);
        // FRandRange returns FVector::FReal (double in UE5). Keep the flake
        // parameters in float and make the conversion explicit before list initialization.
        const auto Sample = [&Random](float Min, float Max)
        {
            return static_cast<float>(Random.FRandRange(Min, Max));
        };
        Grains.Reset(Capacity);
        Transforms.SetNum(Capacity);
        LastEye = Eye;
        for (int32 I = 0; I < Capacity; ++I)
        {
            const bool Close = I >= FarCount + MidCount;
            const float R = I < FarCount ? 1350.f : (Close ? 112.f : 440.f);
            const float X = Sample(-R, R);
            const float Y = Sample(-R, R);
            const float Z = Sample(-R, R);
            const float Size = I < FarCount ? 1.65f : (Close ? .24f : .76f);
            Grains.Add(FGrain{FVector(X, Y, Z), R, Size * Sample(.65f, 1.42f),
                Sample(.67f, 1.25f), Sample(38.f, 105.f),
                Sample(0.f, 2.f * UE_PI), Sample(0.f, .9f)});
        }
        UE_LOG(LogTemp, Display, TEXT("WLG_WEATHER pool=%d peakVisibilityCm=99"), Capacity);
        return Batch;
    }

    static double Wrap(double X, double R)
    {
        // Supports teleporting between story beats, not just a single step.
        return X >= -R && X < R ? X : X - 2. * R * FMath::FloorToDouble((X + R) / (2. * R));
    }

public:
    void Tick(UWorld* World, APawn* Pawn, float Dt, float Snow, float Storm)
    {
        if (Owner.Get() != Pawn || !IsValid(Pawn) || !World || Pawn->GetWorld() != World || !World->IsGameWorld())
        {
            Reset();
            if (!IsValid(Pawn) || !World || Pawn->GetWorld() != World || !World->IsGameWorld()) return;
            Owner = Pawn;
        }
        Dt = FMath::Clamp(Dt, 0.f, .1f);
        Storm = FMath::Clamp(Storm, 0.f, 1.f);
        Snow = FMath::Clamp(Snow, 0.f, 1.f);
        UpdateFog(World, Dt, Storm);
        if (Snow <= 0.f && Storm <= 0.f)
        {
            if (FCloud* Batch = Cloud.Get(); Batch && Batch->IsVisible()) Batch->SetVisibility(false);
            return;
        }
        FVector Eye;
        FRotator Rotation;
        if (APlayerController* PC = Cast<APlayerController>(Pawn->GetController()))
            PC->GetPlayerViewPoint(Eye, Rotation);
        else
            Pawn->GetActorEyesViewPoint(Eye, Rotation);
        FCloud* Batch = Prepare(Pawn, Eye);
        if (!Batch) return;
        if (!Batch->IsVisible()) Batch->SetVisibility(true);

        Clock += Dt;
        const FVector Delta = Eye - LastEye;
        LastEye = Eye;
        const FVector Forward = Rotation.Vector();
        const double Gust = .83 + .2 * FMath::Sin(Clock * 1.12) + .11 * FMath::Sin(Clock * 2.43);
        // The last clearing faces east. The squall drives snow into the
        // raised forearm and obliquely across the camera.
        const FVector Wind((19. - 375. * Storm) * Gust, 12. + Storm * (228. + 54. * FMath::Cos(Clock * .8)), 0.);
        const FVector Fall = Wind + FVector(0., 0., -73. - 38. * Storm);
        // Align the streak with the projected wind. Avoid lines of constant
        // length when the camera looks along the direction of the snowfall.
        const FQuat Facing = FRotationMatrix::MakeFromZX(-Forward, Fall).ToQuat();
        const double Across = FVector::CrossProduct(Forward, Fall).Size() / Fall.Size();
        // Keep the small flakes readable against snow after temporal filtering.
        // Intensify the near curtain only in gusts, not in the prologue.
        const double Curtain=FMath::SmoothStep(.20,.57,double(Storm));
        const FTransform Parked(FQuat::Identity, Eye - Forward * 20., FVector(.0001));
        for (int32 I = 0; I < Capacity; ++I)
        {
            FGrain& Grain = Grains[I];
            const bool Close = I >= FarCount + MidCount;
            const float Weight = Close ? float(Curtain) : FMath::Max(Snow, Storm);
            FVector& P = Grain.Offset;
            const double Flutter = FMath::Sin(Grain.Phase + Clock * Grain.Response * 1.9);
            P += Wind * (Dt * Grain.Response) - Delta;
            P.X = Wrap(P.X + Dt * 15. * Flutter, Grain.Radius);
            P.Y = Wrap(P.Y - Dt * 21. * Flutter, Grain.Radius);
            P.Z = Wrap(P.Z - Dt * (Grain.Sink + Storm * (35. + 45. * Flutter)), Grain.Radius);
            const double R2 = P.SizeSquared();
            const double Depth = FVector::DotProduct(P, Forward);
            if (Weight <= Grain.Threshold || Depth <= 18. || R2 >= Grain.Radius * Grain.Radius)
            {
                Transforms[I] = Parked;
                continue;
            }
            const double R = FMath::Sqrt(R2);
            const double Edge = FMath::SmoothStep(.0, .20, 1. - R / Grain.Radius);
            const double Near = FMath::SmoothStep(18., Close ? 37. : 95., Depth);
            const double Amount = FMath::SmoothStep(Grain.Threshold, Grain.Threshold + .10f, Weight);
            const double Scale = FMath::Max(.0001, .01 * Grain.Diameter * Edge * Near * Amount * (1.+Curtain*(Close ? 2.08 : 2.28)));
            const double Stretch = 1.12 + Across * Storm * Grain.Response * (Close ? 9. : 6.2);
            Transforms[I] = FTransform(Facing, Eye + P, FVector(Scale * Stretch, Scale, Scale));
        }
        // A pawn may temporarily unregister its components during a seamless
        // transition. The existing instance array survives that round trip.
        if (Batch->GetInstanceCount() == 0)
            Batch->AddInstances(Transforms, false, false, false);
        else
        {
            Batch->BatchUpdateInstancesTransforms(0, Transforms, false, false, true);
            Batch->MarkRenderInstancesDirty();
        }
        if (!Batch->IsRegistered()) Batch->RegisterComponent();
    }

    void Reset()
    {
        RestoreFog();
        if (FCloud* Batch = Cloud.Get()) Batch->DestroyComponent();
        Cloud.Reset();
        Owner.Reset();
        Grains.Reset();
        Transforms.Reset();
        Failed = false;
        Clock = 0.;
    }
};
