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
            const double Tuck=Left ? Pulse(-.21,-.02,.30,T-Beat::Bonk) : 0.;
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

    FFlyer Learner, Helper;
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

    void Pick(V Grip,const Beat& Lock,double Seat,double Twist)
    {
        const double T=Lock.Time,Since=Lock.SinceSnap();
        const bool Expert=T>=Beat::TakeOver;
        const bool Broken=!Expert && Since>=0. && (Since<.28 || Lock.ChatBroken==Beat::Tries);
        const double Pull=Ease(Beat::Unlock,Beat::Unlock+.33,T);
        V Key(-.55,0.,0.);
        Key+=(Expert ? V(4.,-4.,4.) : V(3.2,3.,-1.1))*(1.-Seat);
        Key+=V(6.,-4.,.7)*Pull;
        // The hook travels with its owner on approach and departure. Once
        // inserted, the brass cylinder conceals the unused shaft length.
        // The short learner has less reach than the helper. Let his pick
        // meet the keyway even at the outermost turn of his wrist.
        Key=Grip+(Key-Grip).GetClampedToMaxSize(Expert ? 11.6 : 13.8);
        const V Direction=(Grip-Key).GetSafeNormal();
        const V Neck=Grip-Direction*2.35;
        const V End=Grip+Direction*1.35;
        Rod(0,Neck,End,.54);
        Rod(1,Neck-.44*Direction,Neck+.24*Direction,.62);
        Rod(2,End,End+.32*Direction,.58);
        if (!Broken)
        {
            Rod(3,Neck,Key,.195);
            Rod(4,Key,Key+V(.34,.61*FMath::Sin(Twist),.61*FMath::Cos(Twist)),.18);
            Rod(5,Key,Key,0.);
        }
        else
        {
            Rod(3,Neck,Neck-1.1*Direction,.20);
            if (Since>.40)
            {
                Rod(4,Neck,Neck,0.);
                Rod(5,Neck,Neck,0.);
                return;
            }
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
        Helper.Create(Cam,TEXT("Ember1001"),11.2);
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

    void Tick(const Beat& Lock)
    {
        const double T=Lock.Time;
        auto* Cam=Camera.Get();
        if (!Cam) return;
        // The camera manager still holds the previous POV on the handoff
        // frame. Don't show the miniature cast from the walking camera.
        if (Learner.Body.IsValid()) Learner.Body->SetVisibility(T>0.);
        if (Helper.Body.IsValid()) Helper.Body->SetVisibility(T>=Beat::Arrival);
        const double Since=Lock.SinceSnap(), Tap=T-Beat::Bonk;
        const bool Trying=Lock.ChatBroken<Beat::Tries;
        const double Start=Lock.ChatBroken ? T-Since : 0.;
        const double Stop=Beat::Snaps[Lock.Attempt()-1];
        const double Seat=Trying ? Ease(Start+(Lock.ChatBroken ? .28 : .20),
                                       Start+(Lock.ChatBroken ? .49 : .80),T) : 1.;
        const double Wind=Pulse(-.59,-.19,0.,Tap);
        const double Snap=Pulse(0.,.085,.36,Since);
        const double Hit=Pulse(.035,.18,.58,Tap);
        const double Away=Ease(.05,.70,Tap);
        const double Look=Pulse(.08,.27,Trying ? .49 : .88,Since);
        const double Exit=Ease(Beat::Unlock+.06,Beat::Finish,T);
        const double Side=Lock.ChatBroken%2 ? -1. : 1.;
        const double Recoil=Lock.ChatBroken ? 1.-Ease(0.,.18,Since) : 0.;
        const double Torque=Side*((Trying ? Ease(Stop-.41,Stop-.04,T) : 0.)-Recoil);
        const double Fuss=Trying ? FMath::Sin((T-Start)*23.)*Seat*(1.-Ease(Stop-.29,Stop,T)) : 0.;
        V A(9.7,12.,.08);
        A+=V(14.,33.,-10.)*(1.-Ease(0.,.66,T))+V(2.,2.6,1.3)*Snap;
        A+=V(.23*Fuss,-.73*Torque,.52*FMath::Sin(5.9*T)+.61*Torque);
        A+=V(-.6,-.9,-2.3)*Hit+V(2.,14.,-4.)*Away+V(6.,26.,7.)*Exit;
        const V Hook=A+V(-3.+.54*Torque,-6.-.56*Fuss,1.15+.66*Fuss+2.6*Snap+1.55*Torque);
        const V Hand=Learner.Animate(Origin,A,FRotator(-8.-17.*Hit,-88.+56.*Look+19.*Away,
            11.*Snap+9.*Hit+9.*Torque),T,7.*Look-6.*Hit,Hook,true,Hit*.55+Snap);

        // A short tap on the crown, then one unhurried turn. Move the
        // whole flyer in the last centimetre to preserve the forearm length.
        const double Arrive=Ease(Beat::Arrival,Beat::Bonk-.21,T);
        const double Cross=Ease(.16,1.07,Tap);
        const double Arc=FMath::Sin(UE_DOUBLE_PI*Cross);
        const double Swing=Ease(-.22,-.01,Tap)*(1.-Ease(.09,.35,Tap));
        const double Turn=Ease(Beat::Unlock-.49,Beat::Unlock-.04,T);
        V B=FMath::Lerp(V(18.,54.,19.),V(11.,23.7,7.5),Arrive);
        B=FMath::Lerp(B,V(9.,-12.6,.24),Cross)+V(6.,0.,9.)*Arc;
        B+=V(.4,-3.9,-3.1)*Swing+V(0.,0.,.39*FMath::Sin(5.1*T))+V(8.,-27.,10.)*Exit;
        const V Strike=Learner.Body.IsValid() ?
            Learner.Frame.TransformPosition(FMath::Lerp(Learner.Joint(TEXT("Head")),
                Learner.Joint(TEXT("Flame")),.62))+V(.9,.45,0.) : A+V(1.38,.67,4.35);
        const V Palm=FMath::Lerp(B+V(3.4,-5.+8.*Wind,2.+5.*Wind),Strike,Swing);
        const V Work=B+V(-3.2,6.,2.2-4.8*Turn);
        const V Hand2=Helper.Animate(Origin,B,FRotator(-9.+7.*Wind-10.*Swing,-71.+157.*Cross,11.*Turn),
            T+.17,-10.*Swing+6.*Turn,FMath::Lerp(Palm,Work,Cross),false,Swing*.5);
        const double Contact=Ease(-.18,-.015,Tap)*(1.-Ease(.10,.24,Tap));
        if (Contact>0. && Helper.Body.IsValid())
            Helper.Body->AddWorldOffset(Origin.TransformVector((Strike-Hand2)*Contact));
        const double Impact=FMath::Clamp((T-Beat::Bonk)/.28,0.,1.);
        for (int I=0;I<5;++I)
        {
            const double R=.56+I*.71;
            const V Dir(.23,FMath::Cos(R),FMath::Sin(R));
            const V Tip=Strike+Dir*(1.3+Impact*3.4);
            Rod(6+I,Tip,Tip+Dir*((1.-Impact)*1.62*Ease(0.,.09,Impact)),.115);
        }
        if (T>=Beat::TakeOver) Pick(Hand2,Lock,Ease(Beat::TakeOver,Beat::TakeOver+.42,T),1.55*Turn);
        else if (T>0.) Pick(Hand,Lock,Seat,Torque);
        else for (auto& Part : Parts) if (Part.IsValid()) Part->SetVisibility(false);
        // Keep the broken stub with the embarrassed flyer until he leaves.
        if (T>=Beat::TakeOver) Rod(5,Hand+V(-.9,-1.7,-.5),Hand+V(.9,1.7,.5),.44);

        const double Wide=Ease(Beat::LastSnap-.24,Beat::Arrival+.60,T);
        const double Close=Ease(.22,1.17,Tap);
        const double Kick=Pulse(0.,.07,.26,Tap);
        V Eye(69.+18.*Wide-23.*Close+24.*Exit,-8.+19.*Close,8.+5.*Wide);
        const V Target(5.,4.+6.*Wide-14.*Close,2.8+1.6*Wide+.35*Kick-7.*Exit);
        Cam->SetActorLocationAndRotation(Origin.TransformPosition(Eye),Origin.TransformRotation((Target-Eye).Rotation().Quaternion()));
        Cam->GetCameraComponent()->SetFieldOfView(float(44.-3.*Ease(.2,Beat::LastSnap-.20,T)+4.*Wide-3.*Close+15.*Exit));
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
