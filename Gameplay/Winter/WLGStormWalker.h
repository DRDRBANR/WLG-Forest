#pragma once

#include "CoreMinimal.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"

// The same SK_WLG_Player and mitten sockets used by the chase. Local +Y
// is forward and +X is the left arm. The capsule supplies only the travel.
struct FWLGStormWalker
{
    static constexpr double Stride = 39.;
    static double Steps(double T)
    {
        // Ease the sixth footfall to rest and push off on the other boot.
        // Each segment ends in double support, including the radio stop.
        auto Leg = [](double U)
        {
            U=FMath::Clamp(U,0.,1.);
            return (U<.1 ? U*U*5. : U>.9 ? .9-5.*(1.-U)*(1.-U) : U-.05)/.9;
        };
        return 6.*Leg(T/4.83)+5.*Leg((T-7.92)/4.59);
    }

    static void Pose(UPoseableMeshComponent& Model, UStaticMeshComponent* Radio, double T)
    {
        const auto& Rig=Model.GetSkinnedAsset()->GetRefSkeleton();
        auto& Local=Model.BoneSpaceTransforms;
        Local=Rig.GetRefBonePose();
        const int32 Head=Rig.FindBoneIndex(TEXT("head"));
        if (Local.IsEmpty() || Head<1) return;
        auto Bend=[&](const TCHAR* Name, FVector Axis, double Deg)
        {
            const int32 I=Rig.FindBoneIndex(Name);
            if (I>0) Local[I].ConcatenateRotation(FQuat(Axis,FMath::DegreesToRadians(Deg)));
        };
        auto Joint=[&](int32 I)
        {
            FTransform Out=Local[I];
            for (int32 J=Rig.GetParentIndex(I); J>=0; J=Rig.GetParentIndex(J)) Out*=Local[J];
            return Out;
        };
        auto Aim=[&](int32 A,int32 B,FVector Dir)
        {
            const auto Parent=Joint(Rig.GetParentIndex(A));
            const FQuat Q=Local[A].GetRotation();
            const FVector Axis=Q.RotateVector(Local[B].GetLocation()).GetSafeNormal();
            const FVector Goal=Parent.InverseTransformVectorNoScale(Dir).GetSafeNormal();
            Local[A].SetRotation((FQuat::FindBetweenNormals(Axis,Goal)*Q).GetNormalized());
        };
        auto Reach=[&](int32 A,int32 B,int32 C,FVector End,FVector Pole)
        {
            const FVector Delta=End-Joint(A).GetLocation();
            const double L=Local[B].GetLocation().Size(), R=Local[C].GetLocation().Size();
            const double D=FMath::Clamp(Delta.Size(),FMath::Abs(L-R)+.01,L+R-.01);
            const FVector Dir=Delta.GetSafeNormal();
            const double Along=(L*L+D*D-R*R)/(2.*D);
            const FVector Upper=Dir*Along+FVector::VectorPlaneProject(Pole,Dir).GetSafeNormal()*
                FMath::Sqrt(FMath::Max(0.,L*L-Along*Along));
            Aim(A,B,Upper);
            Aim(B,C,Dir*D-Upper);
        };
        const FVector X=FVector::ForwardVector, Z=FVector::UpVector;
        const double Step=Steps(T), Sway=FMath::Sin(UE_DOUBLE_PI*Step);
        const double Breath=FMath::Sin(T*3.48), Gust=FMath::Sin(T*5.51)+.38*FMath::Sin(T*11.7);
        const double Look=FMath::SmoothStep(3.21,4.32,T)*(1.-FMath::SmoothStep(7.79,8.65,T));
        const double Yaw=Look*FMath::RadiansToDegrees(FMath::Atan2(118.*(T-5.73),405.-Stride*Step));
        const double Startle=FMath::SmoothStep(6.39,6.78,T)*(1.-FMath::SmoothStep(7.02,7.83,T));
        const double Listen=FMath::SmoothStep(9.42,10.36,T);
        const double Shield=FMath::SmoothStep(.13,1.77,T)*(1.-Look)*(1.-Listen);
        const double Lean=16.+7.*Shield+1.9*Breath+2.4*Gust*Shield-12.*Look-8.*Startle-5.*Listen;
        Local[0].AddToTranslation(FVector(-4.3*Sway,-4.*Startle,
            -10.5+3.1*Sway*Sway+.53*Breath+3.*Look+1.4*Startle));
        Bend(TEXT("spine_01"),X,-Lean*.65);
        Bend(TEXT("spine_02"),X,-Lean*.35);
        Bend(TEXT("spine_03"),Z,.28*Yaw+4.*Sway+6.*Shield-6.*Listen);
        Bend(TEXT("neck_01"),X,.61*Lean-12.*Look-9.*Listen);
        Bend(TEXT("neck_02"),Z,.27*Yaw);
        Bend(TEXT("head"),Z,.45*Yaw-10.*Listen-4.*Shield);
        Bend(TEXT("head"),X,-10.*Look+10.*Startle+1.2*Breath);
        Bend(TEXT("head"),FVector::RightVector,-6.*Look-6.*Startle+4.*Listen);
        Bend(TEXT("jaw"),X,-6.*Startle);
        const FVector Skull=Joint(Head).GetLocation();
        for (int32 Side=0; Side<2; ++Side)
        {
            const double Sign=Side ? -1. : 1.;
            const int32 Hip=Rig.FindBoneIndex(Side ? TEXT("thigh_r") : TEXT("thigh_l"));
            const int32 Knee=Rig.FindBoneIndex(Side ? TEXT("calf_r") : TEXT("calf_l"));
            const int32 Boot=Rig.FindBoneIndex(Side ? TEXT("foot_r") : TEXT("foot_l"));
            const int32 Toe=Rig.FindBoneIndex(Side ? TEXT("ball_r") : TEXT("ball_l"));
            if (Hip>0 && Knee>0 && Boot>0 && Toe>0)
            {
                const double Phase=FMath::Fmod(Step+Side,2.);
                // Negative capsule travel exactly cancels the support foot.
                // Pull the toe up out of the powder before extending the leg.
                const double Swing=FMath::SmoothStep(.03,.94,Phase);
                const double Lift=FMath::Sin(UE_DOUBLE_PI*FMath::Min(1.,Phase));
                const double Ahead=Stride*(2.*Swing-Phase-.5);
                Reach(Hip,Knee,Boot,{Sign*(12.+2.7*Lift),Ahead,9.+26.*Lift*Lift},{Sign*.17,1.,.04});
                Aim(Boot,Toe,{Sign*1.6,10.,-6.+(Swing-.59)*13.*Lift});
            }
            const int32 A=Rig.FindBoneIndex(Side ? TEXT("upperarm_r") : TEXT("upperarm_l"));
            const int32 B=Rig.FindBoneIndex(Side ? TEXT("lowerarm_r") : TEXT("lowerarm_l"));
            const int32 H=Rig.FindBoneIndex(Side ? TEXT("hand_r") : TEXT("hand_l"));
            const int32 Index=Rig.FindBoneIndex(Side ? TEXT("middle_01_r") : TEXT("middle_01_l"));
            if (A<1 || B<1 || H<1 || Index<1) continue;
            const FVector Shoulder=Joint(A).GetLocation();
            const double Swing=Sign*FMath::Cos(UE_DOUBLE_PI*Step);
            if (Side)
            {
                const FVector Low=Shoulder+FVector(-8.-12.*Startle,8.+13.*Swing,-49.+9.*Look);
                const FVector Brow=Skull+FVector(-14.,21.+.78*Gust,15.5+1.3*Gust);
                Reach(A,B,H,FMath::Lerp(Low,Brow,Shield),{-.85,-.16,-1.});
                const FVector Dir=(Joint(H).GetLocation()-Joint(B).GetLocation()).GetSafeNormal();
                Aim(H,Index,FMath::Lerp(Dir,FVector(.95,.07,.29),Shield));
            }
            else
            {
                // Keep the receiver seated in the same palm as in first person.
                const FVector Low=Shoulder+FVector(5.,17.+5.*Swing,-42.+2.*Swing);
                const FVector High=Skull+FVector(19.,22.,-18.+Breath);
                Reach(A,B,H,FMath::Lerp(Low,High,Listen),{.83,-.44,-1.});
                const FVector Fingers=FMath::Lerp(FVector(-.13,.96,-.26),FVector(-.49,.62,.62),Listen).GetSafeNormal();
                Aim(H,Index,Fingers);
                if (Radio)
                {
                    const FVector Grip=Joint(H).GetLocation()+Fingers*9.+FVector(-5.4,1.8,0.);
                    const FQuat Rot=FRotator(-6.+19.*Listen,-35.-26.*Listen,3.).Quaternion();
                    Radio->SetWorldTransform(FTransform(Rot,Grip-Rot.RotateVector(Z*5.))*
                                             Model.GetComponentTransform());
                }
            }
        }
        Model.RefreshBoneTransforms();
    }
};
