#pragma once

#include "CoreMinimal.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"

// One rigid, non-colliding prop per shore bird. Duck.glb faces +X. The outer
// feathers reach Y=14.7 cm. Pivot the stock under the wing, clear of the bill.
class FWLGDuckProp
{
    TWeakObjectPtr<AActor> Bird;
    TWeakObjectPtr<UProceduralMeshComponent> Mesh;
    FTransform Local = FTransform::Identity;
    static constexpr double Tip = 40.3;

    struct FRing { double X, Z, Width, Height; };
    struct FSurface
    {
        TArray<FVector> P, N;
        TArray<FVector2D> UV;
        TArray<FProcMeshTangent> T;
        TArray<int32> Indices;

        // Sweep elliptical sections, doubling the seam for the cedar grain.
        // Reversing the profile at the front gives each barrel a recessed lip.
        void Sweep(double Y, std::initializer_list<FRing> Rings)
        {
            constexpr int32 Sides = 16, Row = Sides+1;
            const FRing* R = Rings.begin();
            const int32 Count = int32(Rings.size());
            for (int32 I=0; I<Count; ++I)
            {
                const FRing& A = R[FMath::Max(I-1,0)];
                const FRing& B = R[FMath::Min(I+1,Count-1)];
                for (int32 J=0; J<=Sides; ++J)
                {
                    const double U = double(J)/Sides;
                    const double C = FMath::Cos(2.*UE_DOUBLE_PI*U), S = FMath::Sin(2.*UE_DOUBLE_PI*U);
                    const FVector Along(B.X-A.X,(B.Width-A.Width)*C,B.Z-A.Z+(B.Height-A.Height)*S);
                    const FVector Across(0.,-R[I].Width*S,R[I].Height*C);
                    const int32 K = P.Emplace(R[I].X,Y+R[I].Width*C,R[I].Z+R[I].Height*S);
                    N.Add(FVector::CrossProduct(Across,Along).GetSafeNormal());
                    T.Emplace(Along.GetSafeNormal(),false);
                    UV.Emplace(R[I].X*.035,U);
                    if (I+1<Count && J<Sides)
                        Indices.Append({K,K+Row,K+1,K+1,K+Row,K+Row+1});
                }
            }
        }

        void Finish(UProceduralMeshComponent* Part, int32 Section, const TCHAR* Name)
        {
            // The call is already in the Jaeger set, with matching wood and metal.
            const FString Path = FString::Printf(
                TEXT("/Game/WLG_Story/Props/Call/SM_WLG_Call/Materials/%s.%s"),Name,Name);
            if (auto* Mat = LoadObject<UMaterialInterface>(nullptr,*Path))
                Part->SetMaterial(Section,Mat);
            Part->CreateMeshSection(Section,P,Indices,N,UV,{},T,false);
        }
    };

public:
    void Attach(AActor* Owner)
    {
        Reset();
        if (!IsValid(Owner) || !Owner->GetRootComponent() || !Owner->GetWorld() ||
            Owner->GetWorld()->bIsTearingDown) return;
        Bird = Owner;
        auto* Part = NewObject<UProceduralMeshComponent>(Owner,NAME_None,RF_Transient);
        Mesh = Part;
        Part->SetupAttachment(Owner->GetRootComponent());
        Part->SetMobility(EComponentMobility::Movable);
        Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Part->SetGenerateOverlapEvents(false);
        Part->SetCanEverAffectNavigation(false);
        Part->SetVisibleInRayTracing(false);
        Part->ComponentTags.Add(TEXT("WLG_DuckProp"));

        FSurface Cedar, Blue, Brass;
        Cedar.Sweep(0.,{{-20.,-2.6,1.56,3.54},{-18.9,-2.5,1.95,3.68},{-14.,-2.,1.9,3.37},
                         {-10.,-1.6,1.63,2.4},{-7.7,-1.7,1.35,1.74},{-5.3,-1.3,1.43,1.71},
                         {-3.,-.4,1.55,1.64},{-.4,-.23,1.82,1.8}});
        Cedar.Sweep(0.,{{4.,-1.,2.,1.5},{7.,-1.,2.46,1.6},{14.,-.97,2.28,1.43},
                         {17.,-.85,1.86,1.12},{18.,-.61,.03,.03}});
        Blue.Sweep(0.,{{-20.7,-2.6,.02,.02},{-20.7,-2.6,1.54,3.4},{-20.4,-2.6,1.83,3.66},
                        {-19.8,-2.6,1.8,3.68}});
        Blue.Sweep(0.,{{-2.,-.4,.03,.03},{-1.8,-.4,2.,2.},{-.5,-.4,2.7,2.47},
                        {4.7,-.4,2.89,2.4},{5.45,-.26,2.47,2.12},{5.5,-.26,.03,.03}});
        for (double Side : {-1.,1.})
        {
            const double Y = Side*1.36;
            Blue.Sweep(Y,{{3.,.57,1.48,1.48},{10.,.57,1.42,1.42},{39.7,.57,1.34,1.34},
                          {Tip,.57,1.36,1.36},{Tip,.57,.97,.97},{39.8,.57,.94,.94},
                          {35.,.57,.89,.89},{34.9,.57,.02,.02}});
            Brass.Sweep(Y,{{37.5,.57,1.33,1.33},{37.6,.57,1.42,1.42},
                           {38.42,.57,1.42,1.42},{38.52,.57,1.33,1.33}});
        }
        Brass.Sweep(0.,{{-.2,-.4,2.65,2.35},{0.,-.4,2.87,2.54},
                        {1.6,-.4,2.95,2.55},{1.78,-.4,2.7,2.33}});
        Brass.Sweep(0.,{{36.2,1.72,.05,.05},{36.7,1.74,.7,.7},{37.2,1.72,.05,.05}});
        Cedar.Finish(Part,0,TEXT("M_OtCedar"));
        Blue.Finish(Part,1,TEXT("M_Graphite"));
        Brass.Finish(Part,2,TEXT("M_Brass"));
        Pose(0.,0.);
        Part->RegisterComponent();
    }

    void Pose(double PitchDegrees, double Kick)
    {
        const double Recoil = FMath::Clamp(Kick,0.,1.);
        const FQuat Q = FRotator(PitchDegrees+5.*Recoil,0.,0.).Quaternion();
        const FVector Pivot(-10.,14.95,13.4);
        Local = FTransform(Q,Pivot+Q.RotateVector(FVector(9.-2.3*Recoil,0.,0.)));
        if (auto* Part = Mesh.Get()) Part->SetRelativeTransform(Local);
    }

    FVector Muzzle() const
    {
        const FVector End(Tip,0.,.57);
        if (auto* Part = Mesh.Get()) return Part->GetComponentTransform().TransformPosition(End);
        if (auto* Owner = Bird.Get()) return Owner->GetActorTransform().TransformPosition(Local.TransformPosition(End));
        return FVector::ZeroVector;
    }

    void Reset()
    {
        if (auto* Part = Mesh.Get(); Part && Part->GetWorld() && !Part->GetWorld()->bIsTearingDown)
            Part->DestroyComponent();
        Mesh.Reset();
        Bird.Reset();
    }
};
