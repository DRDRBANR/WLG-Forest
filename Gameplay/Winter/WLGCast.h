#pragma once

#include "WLGRanger.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Misc/PackageName.h"

static TAutoConsoleVariable<int32> CWLGCastView(TEXT("wlg.Story.Cast"), 0,
    TEXT("Place a temporary figure ahead of the player: 1 Juice, 2 Irina, 3 Denis. 0 removes it."));

// Preview is deliberately separate from mission state. Irina is heard over
// the radio; the player must never meet her in the cabin or on the trail.
class FWLGCast
{
    FWLGRanger Ranger;
    TWeakObjectPtr<UPoseableMeshComponent> Figure;
    TArray<FTransform> Rest;
    int32 Mode = 0;
    double Clock = 0.;

    bool Create(UWorld* World, int32 Choice, const FTransform& Pose)
    {
        const TCHAR* Key = Choice==2 ? TEXT("Irina") : Choice==3 ? TEXT("Player") : TEXT("Juice");
        const FString Id = FString(TEXT("SK_WLG_"))+Key;
        const FString Package = FString::Printf(TEXT("/Game/WLG_Story/Cast/%s/%s/SkeletalMeshes/%s"),Key,*Id,*Id);
        auto* Mesh = FPackageName::DoesPackageExist(Package) ?
            LoadObject<USkeletalMesh>(nullptr,*(Package+TEXT(".")+Id)) : nullptr;
        if (!Mesh)
        {
            UE_LOG(LogTemp,Warning,TEXT("WLG_CAST %s missing; run Gameplay/Winter/import_cast.py in the editor"), Key);
            return false;
        }
        FActorSpawnParameters Params;
        Params.ObjectFlags |= RF_Transient;
        AActor* Actor = World->SpawnActor<AActor>(Params);
        if (!Actor) return false;
        auto* C = NewObject<UPoseableMeshComponent>(Actor,NAME_None,RF_Transient);
        Actor->SetRootComponent(C);
        C->SetMobility(EComponentMobility::Movable);
        C->SetSkinnedAssetAndUpdate(Mesh);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetGenerateOverlapEvents(false);
        C->SetCanEverAffectNavigation(false);
        C->SetWorldTransform(Pose);
        C->RegisterComponent();
        Rest = C->BoneSpaceTransforms;
        Figure = C;
        return true;
    }

    void Preview(APawn* Pawn, APlayerController* PC, int32 Choice)
    {
        const FRotator Yaw(0.,PC->GetControlRotation().Yaw,0.);
        FVector Pos = Pawn->GetActorLocation()+Yaw.Vector()*340.;
        FHitResult Hit;
        const FCollisionQueryParams Query(SCENE_QUERY_STAT(WLGCast),false,Pawn);
        if (Pawn->GetWorld()->LineTraceSingleByChannel(Hit,Pos+FVector(0.,0.,70.),
              Pos-FVector(0.,0.,310.),ECC_Visibility,Query))
            Pos = Hit.ImpactPoint;
        else Pos.Z -= Pawn->GetSimpleCollisionHalfHeight();
        Create(Pawn->GetWorld(),Choice,FTransform(FRotator(0.,Yaw.Yaw+90.,0.),Pos));
    }

    void ResetFigure()
    {
        if (auto* C = Figure.Get(); C && C->GetWorld() && !C->GetWorld()->bIsTearingDown)
            C->GetOwner()->Destroy();
        Figure.Reset();
        Rest.Reset();
        Mode = 0;
        Clock = 0.;
    }

public:
    bool RangerSeat(APawn* Pawn, FTransform& Out) { return Ranger.Seat(Pawn,Out); }

    void Reset()
    {
        Ranger.Reset();
        ResetFigure();
    }

    void Tick(APlayerController* PC, APawn* Pawn, const FString& Shot, bool InCut, float Dt,
              bool Talking=false, bool Speaking=false)
    {
        Ranger.Tick(Pawn,Shot==TEXT("Jaeger"),Dt,Talking,Speaking);
        const int32 Requested = CWLGCastView.GetValueOnGameThread();
        const int32 Next = (!InCut && PC->GetViewTarget()==Pawn && Requested>=1 && Requested<=3 ? Requested : 0);
        if (Next!=Mode)
        {
            ResetFigure();
            Mode = Next;
            if (Mode) Preview(Pawn,PC,Mode);
        }
        auto* C = Figure.Get();
        if (!C || C->BoneSpaceTransforms.Num()!=Rest.Num()) return;
        Clock += FMath::Min(.1,double(Dt));
        auto Rotate = [&](FName Bone, FRotator R)
        {
            const int32 I = C->GetBoneIndex(Bone);
            if (Rest.IsValidIndex(I)) C->BoneSpaceTransforms[I].SetRotation(Rest[I].GetRotation()*R.Quaternion());
        };
        const double Wave = (Mode==1) ?
            FMath::SmoothStep(.3,1.22,Clock)*(1.-FMath::SmoothStep(1.34,1.68,Clock)) : 0.;
        Rotate(TEXT("spine_03"),FRotator(0.,0.,1.25*FMath::Sin(2.5*Clock)));
        Rotate(TEXT("head"),FRotator(2.*FMath::Cos(1.5*Clock),4.*FMath::Sin(1.7*Clock),3.*Wave));
        if (Mode==1)
        {
            Rotate(TEXT("lowerarm_r"),FRotator(0.,8.*Wave,-15.*Wave));
            Rotate(TEXT("hand_r"),FRotator(0.,0.,-9.*Wave+2.*FMath::Sin(3.*Clock)));
        }
        C->MarkRefreshTransformDirty();
    }
};
