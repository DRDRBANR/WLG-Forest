#pragma once
#include "WLGContact.h"
#include "WLGRangerPose.h"

#include "CoreMinimal.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "Misc/PackageName.h"

// The original pier remains the layout anchor. Only the local Play world
// gets this camp. The level sequence actor is also a quest trigger, so its
// transform and its bindings must survive a change of costume or staging.
class FWLGRanger
{
    struct FLens
    {
        TWeakObjectPtr<UCameraComponent> Camera;
        FTransform Applied = FTransform::Identity;
        float FovDelta = 0.f;
        bool Active = false;

        void Clear()
        {
            if (!Active) return;
            Active = false;
            if (auto* C = Camera.Get(); C && C->GetWorld() && !C->GetWorld()->bIsTearingDown)
            {
                FTransform Offset;
                float Fov;
                C->GetAdditiveOffset(Offset,Fov);
                // Leave any replacement offset from another cut alone.
                if (Offset.Equals(Applied) && FMath::IsNearlyEqual(Fov,FovDelta))
                    C->ClearAdditiveOffset();
            }
        }

        void Frame(const FTransform& Pier, const FTransform& Camp, bool Close)
        {
            auto* C = Camera.Get();
            if (!C) return;
            Clear();
            FTransform Other;
            float OtherFov;
            C->GetAdditiveOffset(Other,OtherFov);
            if (!Other.Equals(FTransform::Identity) || !FMath::IsNearlyZero(OtherFov)) return;
            // Read the authored dolly position, rather than a second timer:
            // scrubbing, pausing and replaying LS_Jaeger keep their timing.
            const double X = Pier.InverseTransformPosition(C->GetComponentLocation()).X;
            const double T = FMath::Clamp(Close ? (344.-X)/52. : (624.-X)/60.,0.,1.);
            const FVector Eye = Camp.TransformPosition(Close ?
                FVector(-90.+22.*T,304.-42.*T,139.-5.*T) :
                FVector(-145.+33.*T,464.-18.*T,146.-9.*T));
            const FVector Aim = Camp.TransformPosition(Close ?
                FVector(14.-10.*T,7.+T,111.+10.*T) : FVector(31.-2.*T,0.,72.));
            const FTransform View((Aim-Eye).Rotation(),Eye);
            Applied = View.GetRelativeTransform(C->GetComponentTransform());
            FovDelta = float(Close ? 37.-3.*T : 46.)-C->FieldOfView;
            C->AddAdditiveOffset(Applied,FovDelta);
            Active = true;
        }
    };

    FLens Wide, Portrait;
    FTransform Pier = FTransform::Identity, OldCall = FTransform::Identity;
    TWeakObjectPtr<AActor> Standing, Call;
    TWeakObjectPtr<UPoseableMeshComponent> Keeper;
    TWeakObjectPtr<UPointLightComponent> Light;
    EComponentMobility::Type OldMobility = EComponentMobility::Static;
    FQuat RestHead = FQuat::Identity;
    int32 Head = INDEX_NONE;
    FQuat RestJaw = FQuat::Identity;
    int32 Jaw = INDEX_NONE;
    double Speech = 0., Attention = 0.;
    struct FFlame
    {
        int32 Index = INDEX_NONE;
        FVector Rest = FVector::ZeroVector;
    };
    FFlame Flames[3];
    double Time = 0.;
    double GreetingTime = 0., GreetingWeight = 0.;
    bool Greeting = false;
    bool Tried = false;

    void FindCameras(UWorld* World)
    {
        for (TActorIterator<ACameraActor> It(World); It; ++It)
        {
            // Labels are available in PIE. Without editor data the camera
            // starts are the two fixed offsets from build_sequences.py.
            const FString Label = It->GetActorNameOrLabel();
            if (Label==TEXT("WLG_Cam_Jaeger_A"))
                Wide.Camera = It->GetCameraComponent();
            else if (Label==TEXT("WLG_Cam_Jaeger_B"))
                Portrait.Camera = It->GetCameraComponent();
            else if (!Label.StartsWith(TEXT("WLG_Cam_")))
            {
                const FVector P = Pier.InverseTransformPosition(It->GetActorLocation());
                if (!Wide.Camera.IsValid() && P.Equals(FVector(624.,-240.,161.27),1.))
                    Wide.Camera = It->GetCameraComponent();
                if (!Portrait.Camera.IsValid() && P.Equals(FVector(344.,61.,152.27),1.))
                    Portrait.Camera = It->GetCameraComponent();
            }
        }
    }

    void RestoreCall()
    {
        if (auto* A = Call.Get(); A && A->GetWorld() && !A->GetWorld()->bIsTearingDown && A->GetRootComponent())
        {
            A->SetActorTransform(OldCall);
            A->GetRootComponent()->SetMobility(OldMobility);
        }
        Call.Reset();
    }

    void Build(APawn* Pawn)
    {
        UWorld* World = Pawn->GetWorld();
        Tried = true;
        const FString Package(TEXT("/Game/WLG_Story/Cast/Ranger/SK_WLG_Ranger/SkeletalMeshes/SK_WLG_Ranger"));
        if (!FPackageName::DoesPackageExist(Package)) return;

        AActor *Deck = nullptr, *Old = nullptr, *Whistle = nullptr;
        for (TActorIterator<AActor> It(World); It; ++It)
        {
            if (!It->ActorHasTag(TEXT("WLG_Jaeger"))) continue;
            auto* C = It->FindComponentByClass<UStaticMeshComponent>();
            if (!C || !C->GetStaticMesh()) continue;
            const FName Key = C->GetStaticMesh()->GetFName();
            if (Key==TEXT("SM_WLG_Pier")) Deck = *It;
            else if (Key==TEXT("SM_WLG_Ranger")) Old = *It;
            else if (Key==TEXT("SM_WLG_Call")) Whistle = *It;
        }
        if (!Deck || !Old || Old->IsHidden() || !Whistle || !Whistle->GetRootComponent()) return;
        Pier = Deck->GetActorTransform();
        auto* Mesh = LoadObject<USkeletalMesh>(nullptr,*(Package+TEXT(".SK_WLG_Ranger")));
        if (!Mesh || !Mesh->GetSkeleton() || Mesh->GetMaterials().IsEmpty() || Mesh->GetLODNum()<1) return;
        for (const auto& Slot : Mesh->GetMaterials())
            if (!Slot.MaterialInterface) return;

        // The pier is 94 cm lakeward of the prop anchor, +X towards shore.
        // The seated mesh faces +Y, and its nearest edge clears the decking.
        FVector Bank = Pier.TransformPosition(FVector(170.,-217.,16.27));
        FHitResult Hit;
        const FCollisionQueryParams Query(SCENE_QUERY_STAT(WLGRangerBank),false,Pawn);
        const FVector Up(0.,0.,24.);
        if (World->LineTraceSingleByChannel(Hit,Bank+Up,Bank-Up,ECC_Visibility,Query)
            && Hit.GetComponent() && Hit.GetComponent()->ComponentHasTag(TEXT("WLG_SnowGround")))
            Bank.Z = Hit.ImpactPoint.Z;
        Bank.Z -= 1.5; // sink the log, stones and soles slightly into the powder
        const FTransform Camp(FRotator(0.,Pier.Rotator().Yaw-63.,0.),Bank);
        FActorSpawnParameters Params;
        Params.ObjectFlags |= RF_Transient;
        auto* Owner = World->SpawnActor<AActor>(Params);
        if (!Owner) return;
        auto* C = NewObject<UPoseableMeshComponent>(Owner,NAME_None,RF_Transient);
        Owner->SetRootComponent(C);
        C->SetMobility(EComponentMobility::Movable);
        C->SetSkinnedAssetAndUpdate(Mesh);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetGenerateOverlapEvents(false);
        C->SetCanEverAffectNavigation(false);
        C->SetCullDistance(9400.f);
        C->SetWorldTransform(Camp);
        C->RegisterComponent();
        Head = C->GetBoneIndex(TEXT("head"));
        if (!C->IsRegistered() || !C->BoneSpaceTransforms.IsValidIndex(Head) ||
            C->GetBoneIndex(TEXT("hand_l"))==INDEX_NONE || C->GetBoneIndex(TEXT("hand_r"))==INDEX_NONE)
        {
            Owner->Destroy();
            return;
        }
        RestHead = C->BoneSpaceTransforms[Head].GetRotation();
        WLGContact::Box(C,{0.,0.,22.},{44.,21.,22.});
        WLGContact::Box(C,{0.,12.,76.},{24.,28.,62.});
        WLGContact::Box(C,{68.,51.,21.},{25.,24.,21.});
        Jaw = C->GetBoneIndex(TEXT("jaw"));
        if (C->BoneSpaceTransforms.IsValidIndex(Jaw))
            RestJaw = C->BoneSpaceTransforms[Jaw].GetRotation();
        const FName Hearth[] = {TEXT("hearth_a"),TEXT("hearth_b"),TEXT("hearth_c")};
        for (int32 I=0; I<3; ++I)
        {
            Flames[I].Index = C->GetBoneIndex(Hearth[I]);
            if (C->BoneSpaceTransforms.IsValidIndex(Flames[I].Index))
                Flames[I].Rest = C->BoneSpaceTransforms[Flames[I].Index].GetTranslation();
        }

        // Keep the original actor and its materials. Roll the hanging
        // 18 cm lanyard onto the lid and rest the 2.36 cm brass rim on it.
        Call = Whistle;
        OldCall = Whistle->GetActorTransform();
        OldMobility = Whistle->GetRootComponent()->Mobility;
        Whistle->GetRootComponent()->SetMobility(EComponentMobility::Movable);
        const FTransform OnLid(FRotator(0.,0.,90.),FVector(95.,24.,57.+2.36));
        if (!Whistle->SetActorTransform(OnLid*Camp))
        {
            RestoreCall();
            Owner->Destroy();
            return;
        }
        Standing = Old;
        Old->SetActorHiddenInGame(true);
        Keeper = C;
        WLGRangerPose::Set(C,WLGRangerPose::EPosture::Lake);
        auto* L = NewObject<UPointLightComponent>(Owner,NAME_None,RF_Transient);
        L->SetupAttachment(C);
        L->SetMobility(EComponentMobility::Movable);
        L->SetRelativeLocation(FVector(68.,-51.,54.));
        L->SetIntensityUnits(ELightUnits::Candelas);
        L->SetLightColor(FLinearColor(1.f,.31f,.079f));
        L->SetIntensity(2.4f);
        L->SetAttenuationRadius(345.f);
        L->SetSourceRadius(19.f);
        L->SetCastShadows(false);
        L->SetVolumetricScatteringIntensity(.055f);
        L->RegisterComponent();
        Light = L;
        // Soft reflected firelight from the camera side of the cheek.
        auto* Bounce=NewObject<UPointLightComponent>(Owner,NAME_None,RF_Transient);
        Bounce->SetupAttachment(C);
        Bounce->SetMobility(EComponentMobility::Movable);
        Bounce->SetRelativeLocation(FVector(-26.,62.,141.));
        Bounce->SetIntensityUnits(ELightUnits::Candelas);
        Bounce->SetIntensity(1.05f);
        Bounce->SetLightColor(FLinearColor(1.f,.69f,.49f));
        Bounce->SetSourceRadius(26.f);
        Bounce->SetAttenuationRadius(129.f);
        Bounce->SetCastShadows(false);
        Bounce->SetVolumetricScatteringIntensity(0.f);
        Bounce->RegisterComponent();
        FindCameras(World);
        UE_LOG(LogTemp,Display,TEXT("WLG_CAST Ranger camp %s"),*Bank.ToString());
    }

public:
    bool Seat(APawn* Pawn, FTransform& Out)
    {
        // Play From Here at the lake can start the encounter on the first tick.
        if (!Tried) Build(Pawn);
        if (!Keeper.IsValid()) return false;
        Out = Keeper->GetComponentTransform();
        return true;
    }

    void Reset()
    {
        Wide.Clear();
        Portrait.Clear();
        RestoreCall();
        if (auto* A = Standing.Get(); A && A->GetWorld() && !A->GetWorld()->bIsTearingDown)
            A->SetActorHiddenInGame(false);
        if (auto* C = Keeper.Get(); C && C->GetWorld() && !C->GetWorld()->bIsTearingDown)
            C->GetOwner()->Destroy();
        *this = FWLGRanger{};
    }

    void Tick(APawn* Pawn, bool Jaeger, float Dt, bool Conversation, bool Speaking)
    {
        if (!Tried) Build(Pawn);
        auto* C = Keeper.Get();
        if (!C || !C->IsRegistered())
        {
            if (Standing.IsValid() || Call.IsValid() || Wide.Active || Portrait.Active) Reset();
            return;
        }
        if (Jaeger)
        {
            if (!Greeting) GreetingTime = 0.;
            Greeting = true;
            GreetingTime += Dt;
            GreetingWeight = FMath::Min(1.,GreetingWeight+Dt/.58);
            Wide.Frame(Pier,C->GetComponentTransform(),false);
            Portrait.Frame(Pier,C->GetComponentTransform(),true);
        }
        else
        {
            Wide.Clear();
            Portrait.Clear();
            Greeting = false;
            if (GreetingWeight<=0. && FVector::DistSquared(Pawn->GetActorLocation(),C->GetComponentLocation())>4200.*4200.) return;
            // Fade from the last sampled pose even if the cut was skipped.
            GreetingWeight = FMath::Max(0.,GreetingWeight-Dt/.65);
        }
        Time += FMath::Min(.1,double(Dt));
        if (auto* L = Light.Get())
            L->SetIntensity(float(2.4+.12*FMath::Sin(6.7*Time)+.057*FMath::Sin(14.3*Time+.8)));
        // All three tips lean in the same breeze. Different heat pulses
        // stretch them independently, with the largest tied to the light.
        // The base vertices are weighted to the stationary root.
        const double Breeze = 2.4*FMath::Sin(3.17*Time);
        for (int32 I=0; I<3; ++I)
        {
            const FFlame& Flame = Flames[I];
            if (!C->BoneSpaceTransforms.IsValidIndex(Flame.Index)) continue;
            const double Phase = I*2.09;
            const double Lean = Breeze+1.6*FMath::Sin((5.15+.49*I)*Time+Phase);
            const double Lift = (8.8-1.65*I)*(.7*FMath::Sin((6.7+.83*I)*Time+Phase)
                +.3*FMath::Sin((14.3-1.13*I)*Time+.8-Phase));
            C->BoneSpaceTransforms[Flame.Index].SetTranslation(Flame.Rest+FVector(Lean,0.,Lift));
        }
        // The keeper faces +Y. Positive yaw turns towards camera (-X),
        // positive roll tips the gaze down. The greeting is a single pulse
        // on the close shot, independent of the continuous flame clock.
        const double Turn = FMath::SmoothStep(.85,2.52,GreetingTime);
        const double Nod = FMath::SmoothStep(3.8,4.08,GreetingTime)
                         - FMath::SmoothStep(4.08,4.4,GreetingTime);
        const double Blend = FMath::SmoothStep(0.,1.,GreetingWeight)
                           * (1.-FMath::SmoothStep(5.31,6.,GreetingTime));
        FRotator Look(0.,
            FMath::Lerp(2.8*FMath::Sin(1.13*Time),-9.+23.*Turn,Blend),
            FMath::Lerp(.86*FMath::Sin(2.1*Time),4.*(1.-Turn)+5.*Nod,Blend));
        Attention = FMath::FInterpTo(Attention,Conversation && !Jaeger ? 1. : 0.,Dt,6.);
        Speech = FMath::FInterpTo(Speech,Speaking ? 1. : 0.,Dt,14.);
        // The walking camera can approach from either side of the fire.
        const FVector Listener=C->GetComponentTransform().InverseTransformPosition(Pawn->GetPawnViewLocation());
        const double Toward=FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(-Listener.X,FMath::Max(1.,Listener.Y-10.))),-42.,42.);
        Look.Yaw = FMath::Lerp(Look.Yaw,Toward+1.8*FMath::Sin(1.6*Time),Attention);
        Look.Roll += Speech*.8*FMath::Sin(5.1*Time);
        C->BoneSpaceTransforms[Head].SetRotation(RestHead*Look.Quaternion());
        if (C->BoneSpaceTransforms.IsValidIndex(Jaw))
        {
            const double Open=Speech*(1.+.66*FMath::Sin(22.*Time)+.34*FMath::Cos(38.5*Time));
            C->BoneSpaceTransforms[Jaw].SetRotation(RestJaw*FRotator(0.,0.,Open).Quaternion());
        }
        C->MarkRefreshTransformDirty();
    }
};
