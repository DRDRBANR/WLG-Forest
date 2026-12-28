#pragma once

#include "CoreMinimal.h"
#include "WLGLastDoor.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "Math/RotationMatrix.h"

// LS_Lights. One origin in the snow, shared by the descending guests, their
// partners and the ribbons. Looking over a shoulder never turns the path.
class FWLGWaltz
{
    using FMesh = TWeakObjectPtr<UStaticMeshComponent>;
    using FBatch = UInstancedStaticMeshComponent;
    static constexpr int32 Pairs=24, Guests=96, Segments=56, Trail=5, Wisps=26;
    static constexpr double End=10.4;
    TWeakObjectPtr<AActor> Rig;
    TWeakObjectPtr<APlayerController> Viewer;
    TWeakObjectPtr<APawn> Walker;
    TWeakObjectPtr<ACameraActor> Camera;
    FMesh Partners[Pairs][2];
    TWeakObjectPtr<FBatch> Hearts[2], Threads[2];
    TWeakObjectPtr<UPointLightComponent> Lamps[2];
    TArray<FTransform> Points[2], Trails[2];
    FVector Snow[Segments+1]{}, Ahead=FVector::ForwardVector, Right=FVector::RightVector;
    double Clock=0., Distance=0.;
    bool Started=false, Direct=false;
    FVector FirstEye=FVector::ZeroVector;
    FRotator FirstLook=FRotator::ZeroRotator;
    double FirstFov=85.;

    // Zero velocity and acceleration at both ends of a camera move.
    static double Ease(double From,double To,double Time)
    {
        const double U=FMath::Clamp((Time-From)/(To-From),0.,1.);
        return U*U*U*(10.+U*(6.*U-15.));
    }

    static UStaticMesh* Ember(const TCHAR* Kind)
    {
        return LoadObject<UStaticMesh>(nullptr,*FString::Printf(
            TEXT("/Game/WLG_Story/Props/%s/SM_WLG_%s/StaticMeshes/SM_WLG_%s.SM_WLG_%s"),Kind,Kind,Kind,Kind));
    }

    template<class T=UStaticMeshComponent>
    T* Part(UStaticMesh* Mesh, UMaterialInterface* Material=nullptr)
    {
        if (!Mesh) return nullptr;
        AActor* Owner=Rig.Get();
        auto* C=NewObject<T>(Owner,NAME_None,RF_Transient);
        Owner->AddInstanceComponent(C);
        C->SetupAttachment(Owner->GetRootComponent());
        C->SetMobility(EComponentMobility::Movable);
        C->SetStaticMesh(Mesh);
        if (Material) C->SetMaterial(0,Material);
        C->SetForceDisableNanite(true);
        C->SetCanEverAffectNavigation(false);
        C->SetGenerateOverlapEvents(false);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetCastShadow(false);
        C->SetAffectDistanceFieldLighting(false);
        C->SetVisibleInRayTracing(false);
        C->SetReceivesDecals(false);
        C->SetVisibility(false);
        C->RegisterComponent();
        return C;
    }

    void Build(APawn* Pawn, const FVector& Door)
    {
        UWorld* World=Pawn->GetWorld();
        FVector From=Pawn->GetActorLocation();
        From.Z-=Pawn->GetSimpleCollisionHalfHeight();
        Distance=FVector::Dist2D(From,Door);
        if (Distance<180.) return;
        Ahead=(Door-From).GetSafeNormal2D();
        Right=FVector(-Ahead.Y,Ahead.X,0.);
        // A single ground pass before the door appears. The path remains
        // fixed if Denis leaves the road and comes back, or opens the door.
        const FCollisionQueryParams Query(SCENE_QUERY_STAT(WLGWaltzSnow),false,Pawn);
        for (int32 I=0; I<=Segments; ++I)
        {
            FVector& P=Snow[I];
            P=FMath::Lerp(From,Door,double(I)/Segments);
            FHitResult Hit;
            const FVector Z(0.,0.,270.);
            if (World->LineTraceSingleByChannel(Hit,P+Z,P-Z,ECC_Visibility,Query) && Hit.ImpactNormal.Z>.66)
                P.Z=Hit.ImpactPoint.Z;
        }
        auto* Gold=Ember(TEXT("EmberGold"));
        auto* Guest=Ember(TEXT("EmberViolet"));
        auto* Sphere=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Sphere.Sphere"));
        auto* Glow=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/WLG_Story/Materials/M_WLGStormGoldGlow.M_WLGStormGoldGlow"));
        auto* Tail=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/WLG_Story/Materials/M_WLGStormGoldTrail.M_WLGStormGoldTrail"));
        auto* VioletGlow=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/WLG_Story/Materials/M_WLGStormVioletGlow.M_WLGStormVioletGlow"));
        auto* VioletTail=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/WLG_Story/Materials/M_WLGStormVioletTrail.M_WLGStormVioletTrail"));
        FActorSpawnParameters Params;
        Params.ObjectFlags|=RF_Transient;
        AActor* Owner=World->SpawnActor<AActor>(Params);
        if (!Owner) return;
        Rig=Owner;
        Owner->Tags.Add(TEXT("WLG_Waltz"));
        auto* Root=NewObject<USceneComponent>(Owner,NAME_None,RF_Transient);
        Root->SetMobility(EComponentMobility::Movable);
        Owner->SetRootComponent(Root);
        Root->RegisterComponent();
        if (Glow) Hearts[0]=Part<FBatch>(Sphere,Glow);
        if (Tail) Threads[0]=Part<FBatch>(Sphere,Tail);
        if (VioletGlow) Hearts[1]=Part<FBatch>(Sphere,VioletGlow);
        if (VioletTail) Threads[1]=Part<FBatch>(Sphere,VioletTail);
        for (int32 I=0; I<Pairs; ++I)
        {
            Partners[I][0]=Part(Gold);
            Partners[I][1]=Part(Guest);
        }
        for (int32 I=0; I<2; ++I)
        {
            auto* Lamp=NewObject<UPointLightComponent>(Owner,NAME_None,RF_Transient);
            Owner->AddInstanceComponent(Lamp);
            Lamp->SetupAttachment(Root);
            Lamp->SetMobility(EComponentMobility::Movable);
            Lamp->SetCastShadows(false);
            Lamp->SetIntensityUnits(ELightUnits::Candelas);
            Lamp->SetLightColor(I ? FLinearColor(.52f,.14f,1.f) : FLinearColor(1.f,.49f,.095f));
            Lamp->SetAttenuationRadius(345.f);
            Lamp->SetIntensity(0.f);
            Lamp->RegisterComponent();
            Lamps[I]=Lamp;
        }
        UE_LOG(LogTemp,Display,TEXT("WLG_WALTZ pairs=%d sparks=%d path=%.0f lilac=%d"),
               Pairs,Guests,Distance,int32(Hearts[1].IsValid() && Threads[1].IsValid() && Guest));
    }

    FVector Path(double D) const
    {
        const double S=FMath::Clamp(D/Distance,0.,1.)*Segments;
        const int32 I=FMath::Min(int32(S),Segments-1);
        return FMath::Lerp(Snow[I],Snow[I+1],S-I);
    }

    static void Place(UStaticMeshComponent* C,FVector P,FQuat Q,FVector Scale)
    {
        if (!C) return;
        const bool Show=Scale.Y>.0001;
        if (Show) C->SetWorldTransform(FTransform(Q,P,Scale));
        if (C->IsVisible()!=Show) C->SetVisibility(Show);
    }

    static void Upload(FBatch* Batch,const TArray<FTransform>& Instances)
    {
        if (!Batch) return;
        if (Batch->GetInstanceCount()!=Instances.Num())
        {
            if (Batch->GetInstanceCount()) Batch->ClearInstances();
            Batch->AddInstances(Instances,false,true,false);
        }
        else
        {
            Batch->BatchUpdateInstancesTransforms(0,Instances,true,false,true);
            Batch->MarkRenderInstancesDirty();
        }
        if (!Batch->IsVisible()) Batch->SetVisibility(true);
    }

    // Each lobe sits at a fixed point along the world-space strand. Orient
    // its long axis along the visible part of that segment. This keeps the
    // additive rim lit even when the path points directly away from Denis.
    void Stroke(int32 K,FVector A,FVector B,double Width,const FVector& Eye,bool Road)
    {
        const FVector Mid=(A+B)*.5, Ray=(Mid-Eye).GetSafeNormal();
        const FVector Screen=FVector::VectorPlaneProject(B-A,Ray);
        const double Length=Screen.Size();
        const FQuat Q=Length>.05 ? FRotationMatrix::MakeFromZ(Screen).ToQuat() : FQuat::Identity;
        const double W=Width*.01;
        Trails[K].Emplace(Q,Mid,Width>.01 ? FVector(W,W,.024*Length+.42*W) : FVector(.00001));
        if (Road)
        {
            // A fine luminous core beneath the broader, dimmer trail.
            Points[K].Emplace(Q,Mid,Width>.01 ? FVector(.38*W,.38*W,.027*Length+.25*W) : FVector(.00001));
        }
    }

    // The pair shares a centre, but each couple has a slightly different
    // tempo, bank, stride and starting side. The two partners stay opposite
    // each other even when the wind lifts the whole figure over the path.
    void Duet(int32 I,double Time,FVector (&Pos)[2]) const
    {
        const double Seed=I*2.399963;
        const double Side=FMath::Sin(2.07*I-.72)>0. ? 1. : -1.;
        const double U=(I+.55+.27*FMath::Sin(I*.38))/Pairs;
        const double Start=Time-.7*U-.13*(I%4);
        const double Join=FMath::SmoothStep(1.6,4.3,Start);
        const double Settle=FMath::SmoothStep(4.32+.36*FMath::Sin(Seed),7.8+.43*FMath::Sin(Seed*1.73),Start);
        const double Beat=Start*(UE_DOUBLE_PI/(1.88+.21*FMath::Sin(Seed*.72)))-U*4.4;
        const double Angle=Side*(Beat-.21*FMath::Sin(2.*Beat))+Seed;
        const double Radius=31.+6.*FMath::Sin(Beat)+10.*(1.-Settle);
        const double Drift=Time*(.51+.115*FMath::Cos(Seed))+Seed;
        // Neighbours share the same slow longitudinal gust. Their banking
        // and vertical drift are independent, with room for both orbits.
        const double Target=145.+U*(Distance-282.)+43.*FMath::Sin(.53*Time+U*5.7);
        const double Meeting=I==0 ? 276. : 285.+U*FMath::Min(Distance*.65,1120.)+68.*FMath::Cos(Seed);
        const double D=FMath::Lerp(Meeting,Target,Settle);
        const double Lane=FMath::Lerp(72.+224.*FMath::Square(FMath::Sin(Seed)),
            113.+18.*FMath::Cos(Seed*1.72)+24.*FMath::Sin(.92*Drift),Settle);
        const double Z=FMath::Lerp(263.+114.*FMath::Sin(Seed*1.3),
            131.+38.*FMath::Cos(I*1.51)+27.*FMath::Sin(1.37*Drift),Settle);
        const double Lift=13.*FMath::Sin(Drift+.33*Beat)-11.*FMath::Cos(2.*Beat);
        const FVector Centre=Path(D)+Right*(Side*Lane+12.*FMath::Sin(Seed+.6*Drift))+
            Ahead*(17.*FMath::Sin(Beat*.5))+FVector::UpVector*(Z+Lift);
        const FVector Orbit=Ahead*(Radius*FMath::Cos(Angle))+
            Right*(Radius*(.8+.16*FMath::Cos(Drift))*FMath::Sin(Angle))+
            FVector::UpVector*(Radius*(.35+.24*FMath::Sin(Drift))*FMath::Sin(Angle+.9));
        Pos[0]=Centre-Orbit;
        Pos[1]=Centre+Orbit;
        if (Join>=1.) return;
        const double T=Seed+Time*1.45;
        const FVector Gold=Snow[0]+Right*(Side*(104.+47.*FMath::Cos(T)))+
            Ahead*(67.+53.*FMath::Sin(T))+FVector::UpVector*(123.+41.*FMath::Sin(Seed+Time));
        const FVector Guest=Path(Meeting)+Right*(Side*(112.+202.*FMath::Square(FMath::Sin(Seed)))+
            65.*FMath::Sin(Seed+Time*1.2))+Ahead*(41.*FMath::Cos(Seed+Time*1.4))+
            FVector::UpVector*(601.+139.*FMath::Sin(Seed*1.3)-48.*Time);
        const FVector Arc=FVector::UpVector*FMath::Sin(Join*UE_DOUBLE_PI);
        Pos[0]=FMath::Lerp(Gold,Pos[0],Join)+Arc*91.;
        Pos[1]=FMath::Lerp(Guest,Pos[1],Join)-Arc*16.;
    }

    void Dance(const FVector& Eye)
    {
        for (int32 I=0; I<Pairs; ++I)
        {
            // Fixed seconds, not frames. The crossed paths remain suspended
            // in the snow while a pair slowly turns away from Denis.
            FVector P[Trail+1][2];
            for (int32 J=0; J<=Trail; ++J) Duet(I,Clock-.128*J,P[J]);
            for (int32 K=0; K<2; ++K)
            {
                const double Timing=Clock-.13*(I%4)-.7*(I+.55)/Pairs;
                const double Arrive=FMath::SmoothStep(0.,.86,Timing-(K ? 0. : 1.23));
                const double T=Clock*3.1+I+K*UE_DOUBLE_PI;
                const FVector At=P[0][K];
                const double Range=FVector::Dist(At,Eye);
                const double Weight=Arrive*FMath::SmoothStep(49.,147.,Range);
                const double Size=(10.8+.77*(I%3))*Weight;
                FRotator R=(P[0][1-K]-At).Rotation();
                R.Pitch=FMath::Clamp(R.Pitch,-14.,16.)+6.*FMath::Sin(T);
                R.Roll=13.*FMath::Cos(T*.81);
                const FQuat Q=R.Quaternion();
                Place(Partners[I][K].Get(),At-Q.GetUpVector()*Size,Q,FVector(Size));
                const FVector Halo=At+(At-Eye).GetSafeNormal()*31.;
                const double Pulse=1.+.085*FMath::Sin(T*.63);
                const double Diameter=.17+.18*FMath::SmoothStep(255.,740.,Range);
                Points[K].Emplace(FQuat::Identity,Halo,FVector(FMath::Max(.00001,Diameter*Pulse*Weight)));
                for (int32 J=0; J<Trail; ++J)
                    Stroke(K,P[J][K],P[J+1][K],5.9*Weight*(1.-double(J)/Trail),Eye,false);
            }
        }
        for (int32 I=0; I<Guests; ++I)
        {
            const double Seed=I*2.399963;
            const double U=FMath::Frac(.55+I*.618034);
            const double D=215.+U*FMath::Min(Distance-225.,1920.);
            const double Life=FMath::Frac(.52+I*.414214+Clock*(.061+.003*(I%9)));
            const double Drift=Clock*.67+Seed;
            const FVector P=Path(D)+Right*(381.*FMath::Sin(Seed*.84)+67.*FMath::Sin(Drift))+
                Ahead*(66.*FMath::Cos(Drift*1.37))+FVector::UpVector*(902.-812.*Life);
            const double Fade=FMath::SmoothStep(.0,.13,Life)*(1.-FMath::SmoothStep(.77,1.,Life))*
                FMath::SmoothStep(.0,1.5,Clock-.8*U)*(1.-.77*FMath::SmoothStep(4.,8.,Clock));
            const double Diameter=(.24+.051*(I%7))*(1.+.13*FMath::Cos(1.6*Drift))*Fade;
            Points[1].Emplace(FQuat::Identity,P,FVector(FMath::Max(.00001,Diameter)));
        }
    }

    // Wisps left by the dance. Each small curl sheds a few motes, lifting
    // and scattering to one side as the walker approaches. No repeating rails.
    void Ribbons(const FVector& Eye,const FVector& Foot,double DoorAge)
    {
        const double Front=Direct ? FMath::SmoothStep(.0,1.9,Clock) : FMath::SmoothStep(4.6,8.35,Clock);
        const double Reveal=Ease(.0,.91,DoorAge);
        for (int32 I=0; I<Wisps; ++I)
        {
            const double Seed=I*2.399963;
            const int32 K=FMath::Sin(Seed+.74)>0. ? 0 : 1;
            const double U=(I+.48+.28*FMath::Sin(Seed*1.42))/Wisps;
            const double D=U*Distance;
            const double Sway=Seed+Clock*(.51+.09*FMath::Cos(Seed));
            const double Wind=.0061*D-.57*Clock;
            const double Offset=33.*FMath::Sin(Wind)+28.*FMath::Cos(Sway)+18.*FMath::Sin(Seed*1.19);
            const FVector Root=Path(D)+Right*Offset;
            const double Clear=1.-FMath::SmoothStep(112.,390.,FVector::Dist2D(Foot,Root));
            const double Wave=FMath::SmoothStep(U-.06,U+.085,Front*1.17-.08);
            const double Pulse=.75+.16*FMath::Sin(Sway*1.36)+.09*FMath::Cos(.008*D-.92*Clock);
            const double Light=Wave*Pulse*(1.-Clear)*(1.-Reveal*FMath::SmoothStep(Distance-915.,Distance,D));
            const double Curl=FMath::Cos(Seed*1.73);
            const double Span=34.+17.*FMath::Sin(Sway*.77);
            const FVector Centre=Root+Right*(52.*Clear*Curl)+Ahead*(17.*FMath::Sin(Sway))+
                FVector::UpVector*(29.+13.*FMath::Cos(Sway*1.23)+Clear*42.);
            const FVector Axis=Ahead*Span+Right*(19.*FMath::Cos(Sway))+FVector::UpVector*(6.*Curl);
            const FVector Bend=Right*(12.*FMath::Sin(Sway))+FVector::UpVector*(9.*Curl);
            // The broad trail material has a much gentler peak than the point
            // emitters. Let a few short disconnected strokes suggest the route.
            for (int32 J=0; J<3; ++J)
            {
                const double X=(J-1)*.62;
                const FVector P=Centre+Axis*X+Bend*(1.-X*X);
                const FVector Tangent=(Axis-Bend*(2.*X))*(.23*Light);
                Stroke(K,P-Tangent,P+Tangent,(4.8-2.6*X*X)*Light,Eye,false);
            }
            for (int32 J=0; J<5; ++J)
            {
                const double T=Sway+.72*J+1.27*Seed;
                const double X=.46*(J-2)+.18*FMath::Sin(T);
                const FVector P=Centre+Axis*X+Bend*(1.-X*X)+Right*((9.+24.*Clear)*FMath::Cos(T))+
                    FVector::UpVector*(8.+14.*FMath::Sin(T*1.53));
                const double Size=(.063+.029*FMath::Sin(T+1.7*J))*Light;
                Points[J==3 ? 1-K : K].Emplace(FQuat::Identity,P,FVector(FMath::Max(.00001,Size)));
            }
        }
        const double Lead=FVector::DotProduct(Foot-Snow[0],Ahead)+228.;
        for (int32 K=0; K<2; ++K)
        {
            if (auto* L=Lamps[K].Get())
            {
                const double D=FMath::Min(Front*Distance,Lead+72.*K);
                const double Side=69.*FMath::Sin(.59*Clock+K*2.41);
                L->SetWorldLocation(Path(D)+Right*Side+FVector::UpVector*48.);
                L->SetIntensity(float((.32+.065*FMath::Cos(Clock*.87+K))*FMath::SmoothStep(0.,.28,Front)*(1.-Reveal)));
            }
        }
    }

    // Two sparks find the jambs. Their soft pools of light meet above the
    // lintel at the instant the actual door appears in the blowing snow.
    void ThresholdLight(const FVector& Eye,const FVector& Door,double T)
    {
        // Keep both instance buffers stable when the door comes into view.
        if (T<0. || T>=4.8)
        {
            const FTransform Dim(FQuat::Identity,Door,FVector(.00001));
            for (int32 K=0; K<2; ++K)
            {
                for (int32 J=0; J<68; ++J) Points[K].Add(Dim);
                for (int32 J=0; J<32; ++J) Trails[K].Add(Dim);
            }
            return;
        }
        const double Join=FWLGLastDoor::Flash;
        auto At=[&](double X,double Y,double Z)
        {
            return Door+Ahead*X+Right*Y+FVector::UpVector*Z;
        };
        auto Spark=[&](int32 K,FVector P,double Cm)
        {
            Points[K].Emplace(FQuat::Identity,P,FVector(FMath::Max(.00001,.01*Cm)));
        };
        const double Fill=Ease(.0,.62,T);
        const double Flash=Ease(Join-.82,Join,T)*(1.-Ease(Join,Join+1.18,T));
        const double Fade=1.-Ease(2.05,4.62,T);
        const double Front=FMath::SmoothStep(0.,Join,T);
        for (int32 K=0; K<2; ++K)
        {
            const double Side=K ? 1. : -1.;
            auto Edge=[&](double S)
            {
                const double Root=FMath::SmoothStep(.0,.16,S);
                const double Curl=FMath::SmoothStep(.76,1.,S);
                const double Wave=FMath::Sin(11.*S+1.75*T);
                return At(-19.*Root,Side*(19.+47.*Root+3.*Wave*Root)*(1.-Curl),
                          6.+220.*FMath::Min(1.,S/.79)+4.*Curl);
            };
            FVector P=Edge(0.);
            for (int32 J=1; J<=28; ++J)
            {
                const double S=J/28.;
                const FVector Q=Edge(S);
                Stroke(K,P,Q,(7.7+2.6*Flash)*Fade*FMath::SmoothStep(S-.045,S,Front),Eye,true);
                P=Q;
            }
            Spark(K,Edge(Front),(34.+14.*Flash)*Fill*(1.-Ease(Join,2.52,T)));
            // A diffuse bloom smooths the appearance of the wood. No full
            // screen flash, and the centre of the door stays readable.
            Trails[K].Emplace(FQuat::Identity,At(-28.,Side*24.,119.),FVector(FMath::Max(.00001,1.52*Flash)));
            const double Star=Ease(.78,Join,T)*(1.-Ease(1.86,3.54,T));
            const FVector Crown=At(-22.,0.,230.+17.*Ease(Join,2.22,T));
            for (int32 J=0; J<3; ++J)
            {
                const double A=UE_DOUBLE_PI*(2.*J+K)/3.+.24*(T-Join);
                const FVector Axis=Right*FMath::Sin(A)+FVector::UpVector*FMath::Cos(A);
                const FVector Tip=Crown+Axis*((21.+16.*Flash)*Star);
                Stroke(K,Crown,Tip,(3.+3.3*Flash)*Star,Eye,true);
                Spark(K,Tip,7.*Star);
            }
            for (int32 I=0; I<33; ++I)
            {
                const double Seed=I*2.399963+K*1.7;
                const double Life=FMath::Clamp((T-.85*FMath::Frac(I*.61803)-.09)/3.83,0.,1.);
                const double Lift=1.-FMath::Square(1.-Life);
                const double Spin=Seed+Lift*5.2;
                const double Radius=(45.+36.*FMath::Sin(Seed)+78.*Lift);
                const double X=FMath::Cos(Spin)*Radius-14.-64.*Lift;
                const double Y=FMath::Sin(Spin)*Radius+Side*27.+36.*Life;
                const double H=Lift*(222.+160.*FMath::Sin(Seed*1.76));
                const double Amp=FMath::Square(FMath::Sin(Life*UE_DOUBLE_PI))*(.83+.17*FMath::Cos(Seed*5.+T*1.92));
                Spark(K,At(X,Y,H),Amp*(10.+3.*(I%4)+5.*Flash));
            }
        }
    }

    void Release()
    {
        if (auto* PC=Viewer.Get())
        {
            PC->SetIgnoreMoveInput(false);
            PC->SetIgnoreLookInput(false);
            if (PC->GetPawn() && PC->GetViewTarget()==Camera.Get() && PC->GetWorld() && !PC->GetWorld()->bIsTearingDown)
            {
                PC->SetViewTarget(PC->GetPawn());
                if (PC->PlayerCameraManager) PC->PlayerCameraManager->UpdateCamera(0.f);
            }
        }
        if (auto* C=Camera.Get(); C && C->GetWorld() && !C->GetWorld()->bIsTearingDown) C->Destroy();
        Camera.Reset();
        Viewer.Reset();
    }

    void Pan(APlayerController* PC, APawn* Pawn)
    {
        auto* C=Camera.Get();
        if (!C || PC!=Viewer.Get() || Clock>=End) { Release(); return; }
        FMinimalViewInfo Walk;
        Pawn->CalcCamera(0.f,Walk);
        // Look up into the descending lights, follow the first pair and
        // finally crane over the ribbons before coming back to eye level.
        const double Rise=Ease(.0,2.52,Clock);
        const double Sweep=Ease(1.83,8.25,Clock);
        const double Down=Ease(1.5,5.75,Clock);
        const double Return=Ease(7.46,End-.21,Clock);
        const FVector Eye=Snow[0]+Ahead*(57.+72.*Sweep)+Right*(-61.+95.*Sweep)+
            FVector::UpVector*(178.+213.*Ease(3.12,7.79,Clock));
        const FVector Aim=Path(674.+367.*Sweep)+FVector::UpVector*(470.-249.*Down-123.*Sweep);
        const FQuat Q=FQuat::Slerp(FirstLook.Quaternion(),(Aim-Eye).Rotation().Quaternion(),Rise);
        const FVector From=FMath::Lerp(FirstEye,Eye,Rise);
        const double Fov=FMath::Lerp(FirstFov,79.+6.*Sweep,Rise);
        C->SetActorLocationAndRotation(FMath::Lerp(From,Walk.Location,Return),
            FQuat::Slerp(Q,Walk.Rotation.Quaternion(),Return));
        C->GetCameraComponent()->SetFieldOfView(float(FMath::Lerp(Fov,double(Walk.FOV),Return)));
        if (PC->GetViewTarget()!=C) PC->SetViewTarget(C);
        if (PC->PlayerCameraManager) PC->PlayerCameraManager->UpdateCamera(0.f);
    }

public:
    bool Playing() const { return Viewer.IsValid(); }

    void Reset()
    {
        Release();
        if (auto* A=Rig.Get(); A && A->GetWorld() && !A->GetWorld()->bIsTearingDown) A->Destroy();
        *this=FWLGWaltz{};
    }

    bool Tick(APlayerController* PC,APawn* Pawn,FVector Door,float Dt,bool Cuts,double DoorAge)
    {
        if (!IsValid(PC) || !IsValid(Pawn) || !Pawn->GetWorld()) { Reset(); return false; }
        if (Started && Walker.Get()!=Pawn) Reset();
        if (!Started)
        {
            Started=true;
            Walker=Pawn;
            Build(Pawn,Door);
            FActorSpawnParameters Params;
            Params.ObjectFlags|=RF_Transient;
            if (Cuts && Rig.IsValid()) Camera=Pawn->GetWorld()->SpawnActor<ACameraActor>(Params);
            Direct=!Camera.IsValid();
            if (!Direct)
            {
                Camera->GetCameraComponent()->bConstrainAspectRatio=false;
                PC->GetPlayerViewPoint(FirstEye,FirstLook);
                if (PC->PlayerCameraManager) FirstFov=PC->PlayerCameraManager->GetFOVAngle();
                Viewer=PC;
                PC->SetIgnoreMoveInput(true);
                PC->SetIgnoreLookInput(true);
                Pawn->ConsumeMovementInputVector();
                if (auto* Character=Cast<ACharacter>(Pawn))
                    Character->GetCharacterMovement()->StopMovementImmediately();
            }
        }
        if (!Rig.IsValid()) { Release(); return false; }
        Clock+=FMath::Clamp(double(Dt),0.,.2);
        if (Playing()) Pan(PC,Pawn);
        FVector Eye;
        FRotator View;
        PC->GetPlayerViewPoint(Eye,View);
        for (int32 K=0; K<2; ++K)
        {
            Points[K].Reset(Pairs+5*Wisps+(K ? Guests : 0)+68);
            Trails[K].Reset(Pairs*Trail+3*Wisps+32);
        }
        Dance(Eye);
        Ribbons(Eye,Pawn->GetActorLocation(),DoorAge);
        ThresholdLight(Eye,Door,DoorAge);
        for (int32 K=0; K<2; ++K)
        {
            Upload(Hearts[K].Get(),Points[K]);
            Upload(Threads[K].Get(),Trails[K]);
        }
        return Playing();
    }
};
