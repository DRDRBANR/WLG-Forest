#pragma once

#include "WLGMillLock.h"
#include "WLGSwarm.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/PoseableMeshComponent.h"

// All blocking is in centimetres from the real keyhole, looking down -X.
// The tools are attached to the animated contact bones, including the slap.
class FWLGPickShot
{
    using Beat=FWLGMillLock;
    using V=FVector;
    static double Ease(double A,double B,double T) { return FMath::SmoothStep(A,B,T); }
    static double Pulse(double A,double B,double C,double T) { return Ease(A,B,T)*(1.-Ease(B,C,T)); }

    struct FFlyer
    {
        TWeakObjectPtr<UPoseableMeshComponent> Body;
        TArray<FTransform> Rest, Bind, Pose;
        TArray<int32> Parents;
        FTransform Frame=FTransform::Identity;
        double Size=1.;

        void Create(ACameraActor* Owner,const TCHAR* Kind,double Height)
        {
            auto* Mesh=Cast<USkeletalMesh>(FWLGSwarm::Chatter(Kind).TryLoad());
            if (!Mesh) return;
            auto* C=NewObject<UPoseableMeshComponent>(Owner,NAME_None,RF_Transient);
            Owner->AddInstanceComponent(C);
            C->SetMobility(EComponentMobility::Movable);
            C->SetSkinnedAssetAndUpdate(Mesh);
            C->SetCanEverAffectNavigation(false);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetGenerateOverlapEvents(false);
            C->SetCastShadow(false);
            C->SetVisibleInRayTracing(false);
            C->RegisterComponent();
            Body=C;
            Rest=C->BoneSpaceTransforms;
            for (int I=0;I<Rest.Num();++I)
            {
                const int Parent=Mesh->GetRefSkeleton().GetParentIndex(I);
                Parents.Add(Parent);
                Bind.Add(Parent<0 ? Rest[I] : Rest[I]*Bind[Parent]);
            }
            Pose=Bind;
            const int H=C->GetBoneIndex(TEXT("Head"));
            if (Bind.IsValidIndex(H)) Size=Height/FMath::Max(.01,Bind[H].GetLocation().Z);
        }

        // Recompute only the subtree after swinging a joint in model space.
        void Rotate(FName Bone,FQuat Q)
        {
            auto* C=Body.Get();
            const int J=C->GetBoneIndex(Bone);
            if (!Pose.IsValidIndex(J)) return;
            auto& L=C->BoneSpaceTransforms;
            Pose[J].SetRotation((Q*Pose[J].GetRotation()).GetNormalized());
            const int P=Parents[J];
            L[J].SetRotation(P<0 ? Pose[J].GetRotation() :
                (Pose[P].GetRotation().Inverse()*Pose[J].GetRotation()).GetNormalized());
            for (int I=J+1;I<Pose.Num();++I)
                if (Parents[I]>=J) Pose[I]=L[I]*Pose[Parents[I]];
        }

        V Joint(FName Name) const
        {
            const int J=Body->GetBoneIndex(Name);
            return Pose.IsValidIndex(J) ? Pose[J].GetLocation() : V::ZeroVector;
        }

        void Aim(FName Bone,FName Tip,V Target)
        {
            const V P=Joint(Bone);
            const V U=Joint(Tip)-P, D=Frame.InverseTransformPosition(Target)-P;
            if (!U.IsNearlyZero() && !D.IsNearlyZero())
                Rotate(Bone,FQuat::FindBetweenNormals(U.GetSafeNormal(),D.GetSafeNormal()));
        }

        V Animate(const FTransform& Origin,V Centre,FRotator Facing,double T,
                  double Nod,V Reach,bool Left,double Flinch)
        {
            auto* C=Body.Get();
            if (!C) return Reach;
            C->BoneSpaceTransforms=Rest;
            Pose=Bind;
            const FQuat Q=Facing.Quaternion();
            Frame=FTransform(Q,Centre-Q.RotateVector(Joint(TEXT("Chest"))*Size),V(Size));
            C->SetWorldTransform(Frame*Origin);
            Rotate(TEXT("Head"),FRotator(Nod,5.*FMath::Sin(4.3*T),-7.*Flinch).Quaternion());
            Rotate(TEXT("Flame"),FRotator(-19.*Flinch+6.*FMath::Sin(6.*T),0.,0.).Quaternion());
            // Fold the learner's fins back at impact so the hand reads
            // against the hair rather than disappearing behind a wing.
            const double Flutter=FMath::Sin(47.*T);
            const double Tuck=Left ? Pulse(4.79,4.98,5.30,T) : 0.;
            const double Sweep=FMath::Lerp(36.*Flutter,54.,Tuck);
            Rotate(TEXT("Fin_L"),FRotator(0.,Sweep,9.+33.*Tuck).Quaternion());
            Rotate(TEXT("Fin_R"),FRotator(0.,-Sweep,-9.-33.*Tuck).Quaternion());
            Rotate(TEXT("FinLower_L"),FRotator(0.,18.*Flutter,5.).Quaternion());
            Rotate(TEXT("FinLower_R"),FRotator(0.,-18.*Flutter,-5.).Quaternion());
            Rotate(TEXT("Thigh_R"),FRotator(-13.*FMath::Sin(4.*T),0.,0.).Quaternion());
            Rotate(TEXT("Thigh_L"),FRotator(16.*FMath::Sin(4.*T),0.,0.).Quaternion());
            const FName Arm=Left ? TEXT("Arm_L") : TEXT("Arm_R");
            const FName Elbow=Left ? TEXT("Forearm_L") : TEXT("Forearm_R");
            const FName Palm=Left ? TEXT("FX_Contact_L") : TEXT("FX_Contact_R");
            // Reach with a small bend below the wrist. The free arm trails.
            Aim(Arm,Elbow,Reach+V(0.,0.,-1.6));
            Aim(Elbow,Palm,Reach);
            Aim(Left ? TEXT("Arm_R") : TEXT("Arm_L"),Left ? TEXT("Forearm_R") : TEXT("Forearm_L"),
                Centre+Q.RotateVector(V(-.6,Left ? -2. : 2.,-4.+Flinch*3.)));
            C->MarkRefreshTransformDirty();
            return Frame.TransformPosition(Joint(Palm));
        }
    };

    FFlyer Learner, Expert;
    TWeakObjectPtr<ACameraActor> Camera;
    TWeakObjectPtr<APlayerController> Viewer;
    TWeakObjectPtr<UStaticMeshComponent> Parts[11];
    FTransform Origin=FTransform::Identity;

    void Rod(int I,V A,V B,double Radius)
    {
        if (auto* C=Parts[I].Get())
        {
            const V Span=B-A;
            const double Length=Span.Size();
            C->SetVisibility(Length>.001);
            if (Length>.001)
                C->SetWorldTransform(FTransform(FRotationMatrix::MakeFromZ(Span).ToQuat(),(A+B)*.5,
                    V(.02*Radius,.02*Radius,.01*Length))*Origin);
        }
    }

    void Pick(V Grip,double T)
    {
        const double Since=T-(T>=4. ? 4. : 2.);
        const bool Broken=Since>=0. && (Since<.56 || (T>=4. && T<5.72));
        const double Pull=Ease(Beat::Unlock,7.03,T);
        V Key=V(-.55,0.,0.);
        Key+=V(3.2,3.,-1.1)*(1.-Ease(.20,.80,T));
        Key+=V(4.,-4.,4.)*(1.-Ease(5.72,6.14,T))*double(T>=5.72);
        Key+=V(6.,-4.,.7)*Pull;
        // The hook travels with its owner on approach and departure. Once
        // inserted, the brass cylinder conceals the unused shaft length.
        Key=Grip+(Key-Grip).GetClampedToMaxSize(11.6);
        const V Direction=(Grip-Key).GetSafeNormal();
        const V Neck=Grip-Direction*2.35;
        const V End=Grip+Direction*1.35;
        Rod(0,Neck,End,.54);
        Rod(1,Neck-.44*Direction,Neck+.24*Direction,.62);
        Rod(2,End,End+.32*Direction,.58);
        if (!Broken)
        {
            Rod(3,Neck,Key,.195);
            Rod(4,Key,Key+V(.34,0.,.61),.18);
            Rod(5,Key,Key,0.);
        }
        else
        {
            Rod(3,Neck,Neck-1.1*Direction,.20);
            const V Falling(1.+Since*7.,Since*9.,2.*Since-185.*Since*Since);
            const V Shard(2.4*FMath::Cos(23.*Since),1.1,2.4*FMath::Sin(23.*Since));
            Rod(4,Falling,Falling+Shard,.2);
            Rod(5,Falling,Falling+V(-.6,0.,.54),.18);
        }
    }

public:
    void Begin(APlayerController* PC,AActor* Lock)
    {
        Viewer=PC;
        Origin=FTransform(V(5.7,0.,.55))*Lock->GetActorTransform();
        FActorSpawnParameters Params;
        Params.ObjectFlags|=RF_Transient;
        ACameraActor* Cam=PC->GetWorld()->SpawnActor<ACameraActor>(Params);
        if (!Cam) return;
        Camera=Cam;
        Cam->GetCameraComponent()->bConstrainAspectRatio=false;
        Cam->GetCameraComponent()->PostProcessBlendWeight=0.f;
        Learner.Create(Cam,TEXT("EmberGold"),9.6);
        Expert.Create(Cam,TEXT("Ember1001"),11.2);
        auto* Metal=Lock->FindComponentByClass<UStaticMeshComponent>();
        auto* Tube=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
        for (int I=0;I<11;++I)
        {
            auto* C=NewObject<UStaticMeshComponent>(Cam,NAME_None,RF_Transient);
            Cam->AddInstanceComponent(C);
            C->SetMobility(EComponentMobility::Movable);
            C->SetCanEverAffectNavigation(false);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetGenerateOverlapEvents(false);
            C->SetCastShadow(false);
            C->SetStaticMesh(Tube);
            if (Metal)
            {
                const FName Slot=I==0 ? TEXT("Keyhole") : I<3 || I>=6 ? TEXT("Brass") : TEXT("Plated");
                const int Index=Metal->GetMaterialIndex(Slot);
                if (Index!=INDEX_NONE) C->SetMaterial(0,Metal->GetMaterial(Index));
            }
            C->RegisterComponent();
            Parts[I]=C;
        }
        auto* Fill=NewObject<UPointLightComponent>(Cam,NAME_None,RF_Transient);
        Cam->AddInstanceComponent(Fill);
        Fill->SetMobility(EComponentMobility::Movable);
        Fill->SetWorldLocation(Origin.TransformPosition(V(26.,-14.,19.)));
        Fill->SetIntensityUnits(ELightUnits::Candelas);
        Fill->SetLightColor(FLinearColor(1.f,.72f,.42f));
        Fill->SetIntensity(.42f);
        Fill->SetSourceRadius(5.f);
        Fill->SetAttenuationRadius(69.f);
        Fill->SetCastShadows(false);
        Fill->RegisterComponent();
        PC->SetViewTarget(Cam);
    }

    void Tick(double T)
    {
        auto* Cam=Camera.Get();
        if (!Cam) return;
        // The camera manager still holds the previous POV on the handoff
        // frame. Don't show the miniature cast from the walking camera.
        if (Learner.Body.IsValid()) Learner.Body->SetVisibility(T>0.);
        if (Expert.Body.IsValid()) Expert.Body->SetVisibility(T>0.);
        const double Snap=Pulse(2.,2.105,2.57,T)+Pulse(4.,4.10,4.59,T);
        const double Wind=Pulse(4.41,4.81,Beat::Bonk,T);
        const double Hit=Pulse(5.045,5.20,5.77,T);
        const double Away=Ease(5.02,5.68,T);
        const double Look=Pulse(2.08,2.39,2.76,T)+Pulse(4.09,4.42,4.92,T);
        const double Exit=Ease(6.76,7.50,T);
        const double Fuss=FMath::Sin(T*19.)*(1.-Ease(3.95,4.,T));
        V A(9.7,12.,.08);
        A+=V(14.,33.,-10.)*(1.-Ease(0.,.66,T))+V(2.,2.6,1.3)*Snap;
        A+=V(.33*Fuss,0.,.55*FMath::Sin(5.9*T));
        A+=V(-1.1,-2.,-5.3)*Hit+V(2.,14.,-4.)*Away+V(6.,26.,7.)*Exit;
        const V Hook=A+V(-3.,-6.,1.15+.66*Fuss+3.4*Snap);
        const V Hand=Learner.Animate(Origin,A,FRotator(-8.-37.*Hit,-88.+77.*Look+19.*Away,10.*Snap+18.*Hit),
            T,7.*Look-10.*Hit,Hook,true,Hit+Snap);

        const double Arrive=Ease(Beat::Arrival,4.79,T);
        const double Cross=Ease(5.16,6.07,T);
        const double Arc=FMath::Sin(UE_DOUBLE_PI*Cross);
        const double Swing=Ease(4.78,4.99,T)*(1.-Ease(5.09,5.35,T));
        const double Turn=Ease(6.21,6.66,T);
        V B=FMath::Lerp(V(18.,54.,19.),V(11.,23.7,7.5),Arrive);
        B=FMath::Lerp(B,V(9.,-12.6,.24),Cross)+V(6.,0.,9.)*Arc;
        B+=V(.4,-3.9,-3.1)*Swing+V(0.,0.,.39*FMath::Sin(5.1*T))+V(8.,-27.,10.)*Exit;
        const V Strike=A+V(1.38,.67,4.35);
        const V Palm=FMath::Lerp(B+V(3.4,-5.+8.*Wind,2.+7.*Wind),Strike,Swing);
        const V Work=B+V(-3.2,6.,2.2-4.8*Turn);
        const V Hand2=Expert.Animate(Origin,B,FRotator(-9.+7.*Wind-10.*Swing,-71.+157.*Cross,11.*Turn),
            T+.17,-14.*Swing+6.*Turn,FMath::Lerp(Palm,Work,Cross),false,Swing);
        // Move the flying body into the stroke instead of stretching the
        // forearm. Keep the fingertip in contact for the first reaction frames.
        const double Contact=Ease(4.82,4.985,T)*(1.-Ease(5.065,5.21,T));
        if (Contact>0. && Expert.Body.IsValid())
            Expert.Body->AddWorldOffset(Origin.TransformVector((Strike-Hand2)*Contact));
        const double Impact=FMath::Clamp((T-Beat::Bonk)/.28,0.,1.);
        for (int I=0;I<5;++I)
        {
            const double R=.56+I*.71;
            const V Dir(.23,FMath::Cos(R),FMath::Sin(R));
            const V Tip=V(13.5,12.95,4.55)+Dir*(1.9+Impact*4.85);
            Rod(6+I,Tip,Tip+Dir*((1.-Impact)*1.62*Ease(0.,.09,Impact)),.115);
        }
        if (T>0.) Pick(T<5.72 ? Hand : Hand2,T);
        else for (auto& Part : Parts) if (Part.IsValid()) Part->SetVisibility(false);
        // Keep the broken stub with the embarrassed flyer until he leaves.
        if (T>=5.72) Rod(5,Hand+V(-.9,-1.7,-.5),Hand+V(.9,1.7,.5),.44);

        const double Wide=Ease(3.76,4.70,T);
        const double Close=Ease(5.22,6.17,T);
        const double Kick=Pulse(5.,5.055,5.26,T);
        V Eye(69.+18.*Wide-23.*Close+24.*Exit,-8.+19.*Close,8.+5.*Wide);
        const V Target(5.,4.+6.*Wide-14.*Close,2.8+1.6*Wide+1.1*Kick-7.*Exit);
        Cam->SetActorLocationAndRotation(Origin.TransformPosition(Eye),Origin.TransformRotation((Target-Eye).Rotation().Quaternion()));
        Cam->GetCameraComponent()->SetFieldOfView(float(44.-3.*Ease(.2,3.8,T)+4.*Wide-3.*Close+15.*Exit));
    }

    void Reset()
    {
        auto* Cam=Camera.Get();
        if (Cam && Cam->GetWorld() && !Cam->GetWorld()->bIsTearingDown)
        {
            if (auto* PC=Viewer.Get(); PC && PC->GetViewTarget()==Cam)
            {
                if (APawn* Pawn=PC->GetPawn()) PC->SetViewTarget(Pawn);
            }
            Cam->Destroy();
        }
        *this=FWLGPickShot{};
    }
};
