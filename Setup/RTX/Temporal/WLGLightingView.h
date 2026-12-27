#pragma once
#include "WLGForestLight.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "HAL/PlatformTime.h"
#include "Misc/ScopeLock.h"

static TAutoConsoleVariable<int32> CWLGMode(TEXT("wlg.Forest.LightMode"), 1,
    TEXT("0: sample shading, 1: winter light, 2: snow mask."));
static TAutoConsoleVariable<float> CWLGFill(TEXT("wlg.Forest.Fill"), 1.f,
    TEXT("Sky and snow bounce strength, 0 to 3."));
static TAutoConsoleVariable<float> CWLGSnow(TEXT("wlg.Forest.Snow"), 1.f,
    TEXT("Snow shading strength, 0 to 2. Does not remove mesh geometry."));
static TAutoConsoleVariable<float> CWLGNeedleSaturation(TEXT("wlg.Forest.NeedleSaturation"), 1.f,
    TEXT("Needle pigment and transmission color, 0 neutral to 1 original. Leaves illuminants unchanged."));
static TAutoConsoleVariable<int32> CWLGMist(TEXT("wlg.Forest.Mist"), 0,
    TEXT("0: keep the map fog. 1: opt into additional local volumetric fog during native play."));

// All scene access is on the game thread. The render thread only sees a
// complete copy of the POD, even while the next frame is being prepared.
class FWLGWorldLighting
{
    TWeakObjectPtr<UWorld> SceneWorld;
    TArray<TWeakObjectPtr<UPointLightComponent>> Lamps;
    TWeakObjectPtr<UDirectionalLightComponent> Sun;
    TWeakObjectPtr<USkyLightComponent> Sky;
    TWeakObjectPtr<UExponentialHeightFogComponent> Haze, Changed;
    int32 FramesToScan = 0;
    struct FLightState
    {
        int32 Mode = -1, Count = 0;
        uint32 Moon = 0, Sky = 0, Fog = 0, LampSet = 0;
        bool Requested = false, Volumetric = false;
        bool operator==(const FLightState&) const = default;
    };
    FLightState LastState;
    uint32 PendingChanges = 0;
    double NextReport = 0;
    float Distance = 0, Phase = 0, Extinction = 0;
    FCriticalSection Guard;
    WLGForestLight Snapshot{};

    static bool Visible(const USceneComponent* C, const UWorld* World)
    {
        return C && World && C->GetWorld() == World && C->IsRegistered() &&
               C->IsVisible() && C->GetOwner() && !C->GetOwner()->IsHidden();
    }

    void Scan(UWorld* World)
    {
        // A periodic discovery pass must not change the active light simply
        // because another actor was added or the iterator order changed.
        Lamps.Reset();
        if (!Visible(Sun.Get(), World)) Sun.Reset();
        if (!Visible(Sky.Get(), World)) Sky.Reset();
        if (!Visible(Haze.Get(), World)) Haze.Reset();
        for (TActorIterator<AActor> It(World); It; ++It)
        {
            TInlineComponentArray<USceneComponent*> Components;
            It->GetComponents(Components);
            for (USceneComponent* C : Components)
            {
                if (!Visible(C, World)) continue;
                if (auto* L = Cast<UPointLightComponent>(C))
                {
                    if (!L->IsA<USpotLightComponent>()) Lamps.Add(L);
                }
                else if (auto* D = Cast<UDirectionalLightComponent>(C); D && !Sun.IsValid()) Sun = D;
                else if (auto* S = Cast<USkyLightComponent>(C); S && !Sky.IsValid()) Sky = S;
                else if (auto* F = Cast<UExponentialHeightFogComponent>(C); F && !Haze.IsValid()) Haze = F;
            }
        }
    }

    void Report(const FLightState& State)
    {
        if (!(LastState == State))
        {
            LastState = State;
            ++PendingChanges;
        }
        if (!PendingChanges) return;
        const double Now = FPlatformTime::Seconds();
        if (Now < NextReport) return;
        UE_LOG(LogWLGForest, Display,
            TEXT("WLG_LIGHT mode=%d moon=%d sky=%d lamps=%d mistRequested=%d volumetric=%d moonId=%u skyId=%u fogId=%u lampSet=%u changes=%u"),
            State.Mode, int32(State.Moon != 0), int32(State.Sky != 0), State.Count, int32(State.Requested),
            int32(State.Volumetric), State.Moon, State.Sky, State.Fog, State.LampSet, PendingChanges);
        NextReport = Now + 1.0;
        PendingChanges = 0;
    }

    static void RGB(float (&V)[4], const FLinearColor& Color, float Factor)
    {
        V[0] = Color.R * Factor;
        V[1] = Color.G * Factor;
        V[2] = Color.B * Factor;
    }

public:
    void Capture(UWorld* World, const FVector& Eye, float Floor)
    {
        if (SceneWorld.Get() != World || !World)
        {
            Reset();
            if (!World) return;
            SceneWorld = World;
        }
        // Distinguish a lost component (including an expired weak pointer)
        // from an empty slot. Retry once soon after a loss, then resume the
        // normal cadence even on maps with no lights at all.
        const auto Lost = [World](const auto& Ref)
        {
            return !Ref.IsExplicitlyNull() && !Visible(Ref.Get(), World);
        };
        const bool LostSource = Lost(Sun) || Lost(Sky) || Lost(Haze) || Lamps.ContainsByPredicate(Lost);
        if (LostSource || --FramesToScan <= 0)
        {
            Scan(World);
            FramesToScan = LostSource ? 6 : 60;
        }
        WLGForestLight Data{};
        FLightState State;
        const int32 Mode = FMath::Clamp(CWLGMode.GetValueOnGameThread(), 0, 2);
        State.Mode = Mode;
        Data.moon[3] = float(Mode);
        Data.moonColor[3] = FMath::Clamp(CWLGFill.GetValueOnGameThread(), 0.f, 3.f);
        Data.sky[3] = FMath::Clamp(CWLGSnow.GetValueOnGameThread(), 0.f, 2.f);
        // RGB() writes xyz only. Keep the existing frame layout, even with no lamps in range.
        Data.lampColor[0][3] = 1.f - FMath::Clamp(CWLGNeedleSaturation.GetValueOnGameThread(), 0.f, 1.f);
        if (auto* D = Sun.Get(); Visible(D, World))
        {
            State.Moon = D->GetUniqueID();
            const FVector ToSource = -D->GetForwardVector();
            Data.moon[0] = float(ToSource.X);
            Data.moon[1] = float(ToSource.Z);
            Data.moon[2] = float(ToSource.Y);
            RGB(Data.moonColor, D->GetLightColor(), D->Intensity);
        }
        if (auto* S = Sky.Get(); Visible(S, World))
        {
            State.Sky = S->GetUniqueID();
            // The captured cubemap lives on the GPU. Use a twilight hemisphere
            // modulated by the live sky settings, without stalling for readback.
            RGB(Data.sky, S->GetLightColor() * FLinearColor(.075f,.115f,.20f), S->Intensity / 2.2f);
        }

        // Fade towards the ninth light before dropping a slot in dense groups.
        struct FCandidate { UPointLightComponent* Light; float Range; };
        TArray<FCandidate, TInlineAllocator<32>> Nearby;
        for (const auto& Ref : Lamps)
        {
            auto* L = Ref.Get();
            if (!Visible(L, World) || L->Intensity <= 0.f || L->AttenuationRadius <= 0.f) continue;
            const float Range = float(FVector::Distance(Eye, L->GetComponentLocation()) * .01);
            if (Range < 50.f) Nearby.Add(FCandidate{L, Range});
        }
        Nearby.Sort([](const FCandidate& A, const FCandidate& B) {
            return A.Range == B.Range ? A.Light->GetUniqueID() < B.Light->GetUniqueID() : A.Range < B.Range;
        });
        const float Limit = Nearby.Num() > 8 ? Nearby[8].Range : 50.f;
        const int32 Count = FMath::Min(int32(Nearby.Num()), 8);
        for (int32 I = 0; I < Count; ++I)
        {
            auto* L = Nearby[I].Light;
            State.LampSet = HashCombineFast(State.LampSet, L->GetUniqueID());
            const FVector P = L->GetComponentLocation() * .01;
            Data.lamp[I][0] = float(P.X);
            Data.lamp[I][1] = float(P.Z - Floor);
            Data.lamp[I][2] = float(P.Y);
            Data.lamp[I][3] = L->AttenuationRadius * .01f;
            const float Gain = FMath::SmoothStep(0.f, FMath::Max(.1f, .22f * Limit), Limit - Nearby[I].Range);
            const float Cd = L->Intensity * ULocalLightComponent::GetUnitsConversionFactor(
                L->IntensityUnits, ELightUnits::Candelas);
            RGB(Data.lampColor[I], L->GetLightColor(), Cd * Gain);
        }
        State.Count = Count;
        State.Requested = CWLGMist.GetValueOnGameThread() != 0;
        if (auto* Fog = Haze.Get(); Visible(Fog, World))
        {
            State.Fog = Fog->GetUniqueID();
            State.Volumetric = Fog->bEnableVolumetricFog;
        }
        Report(State);
        FScopeLock Lock(&Guard);
        Snapshot = Data;
    }

    WLGForestLight Read()
    {
        FScopeLock Lock(&Guard);
        return Snapshot;
    }

    void UpdateFog(bool Native)
    {
        auto* Fog = Native && CWLGMist.GetValueOnGameThread() != 0 ? Haze.Get() : nullptr;
        if (!Visible(Fog, SceneWorld.Get())) Fog = nullptr;
        if (auto* Old = Changed.Get(); Old && Old != Fog)
        {
            Old->SetVolumetricFog(false);
            Old->SetVolumetricFogDistance(Distance);
            Old->SetVolumetricFogScatteringDistribution(Phase);
            Old->SetVolumetricFogExtinctionScale(Extinction);
            Changed.Reset();
        }
        if (!Fog || Changed.IsValid() || Fog->bEnableVolumetricFog) return;
        Changed = Fog;
        Distance = Fog->VolumetricFogDistance;
        Phase = Fog->VolumetricFogScatteringDistribution;
        Extinction = Fog->VolumetricFogExtinctionScale;
        Fog->SetVolumetricFogDistance(3800.f);
        Fog->SetVolumetricFogScatteringDistribution(.25f);
        Fog->SetVolumetricFogExtinctionScale(.55f);
        Fog->SetVolumetricFog(true);
    }

    void Reset()
    {
        UpdateFog(false);
        Changed.Reset();
        Haze.Reset();
        SceneWorld.Reset();
        Lamps.Reset();
        Sun.Reset();
        Sky.Reset();
        FramesToScan = 0;
        LastState = FLightState{};
        PendingChanges = 0;
        NextReport = 0;
        FScopeLock Lock(&Guard);
        Snapshot = WLGForestLight{};
    }
};
