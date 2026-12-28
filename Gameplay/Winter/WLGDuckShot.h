#pragma once

#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "Materials/MaterialInterface.h"

// One short volley at a time. Every pellet has a world-space path fixed
// on discharge. No projectile actors, physics, hit events or damage.
class FWLGDuckShot
{
    static constexpr int32 Count = 7;
    using FBatch = TWeakObjectPtr<UInstancedStaticMeshComponent>;
    FBatch Sparks, Streaks;
    TArray<FTransform> Instances, Trails;
    FVector Origin = FVector::ZeroVector, Paths[Count]{};
    double Age = 0., Pass = 0.;
    bool Live = false;

    static UInstancedStaticMeshComponent* Batch(APawn* Pawn,const TCHAR* Mesh,const TCHAR* Material,FName Tag)
    {
        auto* Shape = LoadObject<UStaticMesh>(nullptr,Mesh);
        auto* Light = LoadObject<UMaterialInterface>(nullptr,Material);
        if (!Shape || !Light) return nullptr;
        auto* C = NewObject<UInstancedStaticMeshComponent>(Pawn,NAME_None,RF_Transient);
        C->SetMobility(EComponentMobility::Movable);
        C->SetAbsolute(true,true,true);
        C->SetStaticMesh(Shape);
        C->SetMaterial(0,Light);
        C->SetForceDisableNanite(true);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetCanEverAffectNavigation(false);
        C->SetGenerateOverlapEvents(false);
        C->SetCastShadow(false);
        C->SetVisibleInRayTracing(false);
        C->SetVisibility(false);
        C->ComponentTags.Add(Tag);
        C->RegisterComponent();
        return C;
    }

    static void Upload(UInstancedStaticMeshComponent* C,const TArray<FTransform>& Data)
    {
        if (!C) return;
        if (!C->GetInstanceCount()) C->AddInstances(Data,false,true,false);
        else
        {
            C->BatchUpdateInstancesTransforms(0,Data,true,false,true);
            C->MarkRenderInstancesDirty();
        }
        if (!C->IsVisible()) C->SetVisibility(true);
    }

public:
    void Prepare(APawn* Pawn)
    {
        Sparks = Batch(Pawn,TEXT("/Engine/BasicShapes/Sphere.Sphere"),
            TEXT("/Game/WLG_Story/Materials/M_WLGSwarmGlow.M_WLGSwarmGlow"),TEXT("WLG_DuckShot"));
        Streaks = Batch(Pawn,TEXT("/Engine/BasicShapes/Plane.Plane"),
            TEXT("/Game/WLG_Story/Materials/M_WLGSnowfall.M_WLGSnowfall"),TEXT("WLG_PelletTrails"));
    }

    void Reset()
    {
        for (auto* C : {Sparks.Get(),Streaks.Get()})
            if (C && C->GetWorld() && !C->GetWorld()->bIsTearingDown) C->DestroyComponent();
        Sparks.Reset();
        Streaks.Reset();
        Live = false;
    }

    float Fire(const FVector& Muzzle, const FVector& Eyes, double Side)
    {
        Origin = Muzzle;
        const FVector Aim = Eyes-Muzzle;
        const FVector Right = FVector::CrossProduct(FVector::UpVector,Aim).GetSafeNormal();
        Pass = FMath::Clamp(Aim.Size2D()/1500.,.26,.45);
        for (int32 J=0; J<Count; ++J)
        {
            const double A = J*2.399963;
            const double R = J ? 16.+J*2. : 0.;
            Paths[J] = Aim + Right*(Side*116.+R*FMath::Cos(A)) +
                FVector(0.,0.,R*FMath::Sin(A)-8.);
        }
        Age = 0.;
        Live = true;
        return float(Pass);
    }

    void Tick(APawn* Pawn, double Dt)
    {
        auto* C = Sparks.Get();
        if (!C || !Live) return;
        const double U = Age/Pass;
        if (U>=1.78)
        {
            C->SetVisibility(false);
            if (auto* Streak = Streaks.Get()) Streak->SetVisibility(false);
            Live = false;
            return;
        }
        Instances.Reset(Count+1);
        Trails.Reset(Count);
        const double Flash = .45*(1.-FMath::SmoothStep(0.,.085,Age));
        Instances.Emplace(FQuat::Identity,Origin,FVector(FMath::Max(.00001,Flash)));
        const FVector Player = Pawn->GetActorLocation();
        const double Clearance = Pawn->GetSimpleCollisionRadius()+30.;
        for (int32 J=0; J<Count; ++J)
        {
            const double T = U*(.94+.02*J);
            FVector P = Origin + Paths[J]*T;
            P.Z += 19.*T*(1.-T);
            // Suppress a streak if Denis strafes right into its fixed path.
            // Test the whole rendered interval, including a slow frame.
            const FVector Axis = Paths[J].GetSafeNormal();
            const FVector Tail = P-Axis*FMath::Max(72.,Paths[J].Size()*Dt/Pass*1.1);
            const FVector2D Nearest = FMath::ClosestPointOnSegment2D(
                FVector2D(Player),FVector2D(Tail),FVector2D(P));
            const double Fade = 1.-FMath::SmoothStep(1.43,1.67,T);
            const bool Clear = (FVector2D(Player)-Nearest).SizeSquared()>Clearance*Clearance;
            const double Width = Clear ? .053*Fade : 0.;
            Instances.Emplace(FQuat::Identity,P,FVector(FMath::Max(Width,.00001)));
            // Cool silver trails separate the volley from the warm swarm.
            const FQuat Q = FRotationMatrix::MakeFromXZ(Axis,Pawn->GetPawnViewLocation()-P).ToQuat();
            const double Length = FMath::Min(72.,T*Paths[J].Size());
            const FVector Size = Width>0. && Length>0. ? FVector(.01*Length,Width,1.) : FVector(.00001);
            Trails.Emplace(Q,P-Axis*(Length*.46),Size);
        }
        Upload(C,Instances);
        Upload(Streaks.Get(),Trails);
        Age += Dt;
    }
};
