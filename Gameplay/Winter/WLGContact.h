#pragma once
#include "CoreMinimal.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"

// Query bodies stop the capsule only. They must never raise the sled's
// ground probes, hide the sign from a gaze trace or consume net clicks.
namespace WLGContact
{
    inline void Solid(UPrimitiveComponent* C)
    {
        C->SetCanEverAffectNavigation(false);
        C->SetGenerateOverlapEvents(false);
        C->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
        C->SetCollisionObjectType(ECC_WorldDynamic);
        C->SetCollisionResponseToAllChannels(ECR_Ignore);
        C->SetCollisionResponseToChannel(ECC_Pawn,ECR_Block);
        C->ComponentTags.Add(TEXT("WLG_Contact"));
    }

    inline UBoxComponent* Box(USceneComponent* Parent, FVector At, FVector Half, bool Step=false)
    {
        auto* C=NewObject<UBoxComponent>(Parent->GetOwner(),NAME_None,RF_Transient);
        C->SetupAttachment(Parent);
        C->SetMobility(Parent->Mobility);
        C->SetRelativeLocation(At);
        C->SetBoxExtent(Half,false);
        C->CanCharacterStepUpOn=Step ? ECB_Yes : ECB_No;
        Solid(C);
        C->RegisterComponent();
        return C;
    }

    // Deflect around the capsule before contact. Keep a stable passing side
    // through the closest point so a head-on encounter never flips 180°.
    struct FStream
    {
        FVector Offset=FVector::ZeroVector, Side=FVector::ZeroVector, Applied=FVector::ZeroVector;
        FVector Divert(FVector P, const FVector& Body, const FVector& Velocity,
                       const FVector& Right, double Dt, int Index, bool Snap)
        {
            Applied=FVector::ZeroVector;
            if (Snap) { Offset=FVector::ZeroVector; Side=FVector::ZeroVector; }
            const FVector Original=P;
            const FVector Aim=Body+Velocity.GetClampedToMaxSize(380.)*.105;
            FVector D=P-Aim;
            D.Z-=FMath::Clamp(D.Z,-61.,76.);
            const double R=D.Size();
            if (R>134. && Offset.IsNearlyZero(.01)) { Side=FVector::ZeroVector; return P; }
            if (Side.IsNearlyZero() && R<134.)
            {
                const FVector Across=Velocity.SizeSquared2D()>625. ?
                    FVector::CrossProduct(FVector::UpVector,Velocity).GetSafeNormal2D() : Right;
                const double Dot=FVector::DotProduct(D,Across);
                Side=Across*(FMath::Abs(Dot)>6. ? FMath::Sign(Dot) : Index%2 ? 1. : -1.);
            }
            const double Blend=1.-FMath::SmoothStep(26.,134.,R);
            const FVector Desired=(Side*73.+FVector(0.,0.,18.+Index%4*4.))*Blend;
            Offset=FMath::Lerp(Offset,Desired,Snap ? 1. : 1.-FMath::Exp(-(R<85.?18.:9.)*Dt));
            if (R>149.) Side=FVector::ZeroVector;
            P+=Offset;
            FVector Delta=P-Body;
            Delta.Z-=FMath::Clamp(Delta.Z,-60.,77.);
            const double L=Delta.Size();
            if (L<54.) P+=(L>.01 ? Delta/L : Right)*(54.-L);
            Applied=P-Original;
            return P;
        }
    };

    // The map already has authored collision for the ground, mature trunks,
    // stumps, rocks and fallen trees. Add the smaller woody stems in a single
    // hidden instance batch. Leave soft snow, grass and foliage permeable.
    inline AActor* Landscape(UWorld* W)
    {
        TArray<FTransform> Stems, Boxes;
        auto Add=[&](const FTransform& Frame,FVector Centre,FVector Half)
        {
            Boxes.Emplace(Frame.GetRotation(),Frame.TransformPosition(Centre),
                          Frame.GetScale3D().GetAbs()*Half*.02);
        };
        for (TActorIterator<AActor> It(W); It; ++It)
        {
            // Landscape groups have a scene root with an instanced child.
            auto* C=It->FindComponentByClass<UStaticMeshComponent>();
            if (!C || !C->GetStaticMesh()) continue;
            const FName Id=C->GetStaticMesh()->GetFName();
            const bool Young=Id==TEXT("TaigaYoung");
            const bool Wood=Young || Id==TEXT("StoryRowanA") || Id==TEXT("StoryRowanB") ||
                            Id==TEXT("StoryWillowA") || Id==TEXT("StoryWillowB");
            const bool Fence=Id==TEXT("D_Fence");
            // Older cooked levels keep an instanced rim of first-pass shards.
            // Retire both the mesh and its collision before building obstacles.
            if (Id==TEXT("IceShards"))
            {
                C->SetVisibility(false,true);
                C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                continue;
            }
            const bool Pier=Id==TEXT("SM_WLG_Pier");
            const bool Drift=Id==TEXT("SM_WLG_Drift");
            if (!(Wood || Fence || Pier || Drift)) continue;
            if (!Wood && It->IsHidden()) continue;
            auto* Instances=Cast<UInstancedStaticMeshComponent>(C);
            const int32 Count=Instances ? Instances->GetInstanceCount() : 1;
            for (int32 I=0; I<Count; ++I)
            {
                FTransform T=C->GetComponentTransform();
                if (Instances && !Instances->GetInstanceTransform(I,T,true)) continue;
                if (Wood)
                {
                    const double Radius=(Young ? 9. : 5.)*T.GetScale3D().GetAbsMax();
                    Stems.Emplace(T.GetRotation(),T.TransformPosition({0.,0.,68.}),
                        FVector(Radius*.02,Radius*.02,1.76*FMath::Abs(T.GetScale3D().Z)));
                }
                else if (Fence) Add(T,{0.,0.,49.},{176.,9.,62.});
                else if (Drift)
                {
                    Add(T,{0.,0.,12.},{124.,144.,12.});
                    Add(T,{0.,0.,32.},{78.,93.,19.});
                }
                else if (Pier)
                {
                    Add(T,{0.,0.,22.},{198.,90.,21.25});
                    for (double S : {-1.,1.})
                    {
                        Add(T,{0.,S*97.,90.},{176.,3.,7.});
                        for (double X : {-168.,0.,168.}) Add(T,{X,S*97.,58.},{10.,10.,61.});
                    }
                }
            }
        }
        FActorSpawnParameters Params;
        Params.ObjectFlags|=RF_Transient;
        AActor* Owner=W->SpawnActor<AActor>(Params);
        if (!Owner) return nullptr;
        Owner->Tags.Add(TEXT("WLG_TrailCollision"));
        auto* Root=NewObject<USceneComponent>(Owner,NAME_None,RF_Transient);
        Owner->SetRootComponent(Root);
        Root->SetMobility(EComponentMobility::Static);
        Root->RegisterComponent();
        auto Batch=[&](const TCHAR* Asset,const TArray<FTransform>& Instances)
        {
            if (Instances.IsEmpty()) return;
            auto* Mesh=LoadObject<UStaticMesh>(nullptr,Asset);
            if (!Mesh) return;
            auto* C=NewObject<UInstancedStaticMeshComponent>(Owner,NAME_None,RF_Transient);
            C->SetupAttachment(Root);
            C->SetMobility(EComponentMobility::Static);
            C->SetStaticMesh(Mesh);
            C->SetVisibility(false);
            C->SetHiddenInGame(true);
            C->SetCastShadow(false);
            C->SetVisibleInRayTracing(false);
            Solid(C);
            C->AddInstances(Instances,false,true,false);
            C->RegisterComponent();
        };
        Batch(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"),Stems);
        Batch(TEXT("/Engine/BasicShapes/Cube.Cube"),Boxes);
        UE_LOG(LogTemp,Display,TEXT("WLG_CONTACT stems=%d shapes=%d"),Stems.Num(),Boxes.Num());
        return Owner;
    }
}
