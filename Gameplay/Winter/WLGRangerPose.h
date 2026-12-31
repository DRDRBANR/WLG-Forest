#pragma once

#include "Components/PoseableMeshComponent.h"
#include "Engine/SkeletalMesh.h"

// Both roles use the same +Y-facing seated SK_WLG_Ranger. These corrections
// are component-space offsets from the authored bind pose, BEFORE the spine
// straightens. They leave the supplied lengths, finger curl and sleeve skin
// weights intact. Apply once per actor. The arms then follow the breathing.
namespace WLGRangerPose
{
    enum class EPosture { Lake, Home };

    inline void Set(UPoseableMeshComponent* C,EPosture Posture)
    {
        if (!C || !C->GetSkinnedAsset()) return;
        const auto& Rig=C->GetSkinnedAsset()->GetRefSkeleton();
        const auto& Bind=Rig.GetRefBonePose();
        auto& Bones=C->BoneSpaceTransforms;
        auto Arm=[&](FName Upper,FName Lower,FName Hand,FRotator Shoulder,FRotator Elbow,FRotator Wrist)
        {
            const int32 Id[]={C->GetBoneIndex(Upper),C->GetBoneIndex(Lower),C->GetBoneIndex(Hand)};
            for (int32 I : Id)
                if (!Bind.IsValidIndex(I) || !Bones.IsValidIndex(I)) return;
            const FQuat Goal[]={Shoulder.Quaternion(),Elbow.Quaternion(),Wrist.Quaternion()};
            FQuat Parent=FQuat::Identity;
            for (int K=0;K<3;++K)
            {
                // Remove the parent's correction exactly once, then express
                // the remaining rotation in this imported joint's own basis.
                const int32 I=Id[K];
                FQuat Basis=Bind[I].GetRotation();
                for (int32 P=Rig.GetParentIndex(I);P>=0;P=Rig.GetParentIndex(P))
                    Basis=Bind[P].GetRotation()*Basis;
                const FQuat Delta=Basis.Inverse()*Parent.Inverse()*Goal[K]*Basis;
                Bones[I].SetRotation((Bind[I].GetRotation()*Delta).GetNormalized());
                Parent=Goal[K];
            }
        };
        if (Posture==EPosture::Lake)
        {
            // Sleeves meet the trousers just above each knee. Fingers drape
            // forward over the slightly staggered left and right kneecaps.
            Arm(TEXT("upperarm_r"),TEXT("lowerarm_r"),TEXT("hand_r"),
                {-5.,-.08,1.62},{4.81,-.79,-6.19},{-.13,-.79,10.07});
            Arm(TEXT("upperarm_l"),TEXT("lowerarm_l"),TEXT("hand_l"),
                {4.22,-.25,2.02},{-3.58,1.22,-7.23},{.16,.06,9.98});
        }
        else
        {
            // Clear the thick parka. Elbows slightly bent, soft wrists,
            // thumbs turned forward and fingers down beside the thighs.
            Arm(TEXT("upperarm_r"),TEXT("lowerarm_r"),TEXT("hand_r"),
                {-11.23,-1.29,6.95},{-11.46,51.3,57.04},{-2.10,69.90,77.59});
            Arm(TEXT("upperarm_l"),TEXT("lowerarm_l"),TEXT("hand_l"),
                {11.62,-.97,11.03},{9.69,-53.41,52.48},{-.08,-70.15,76.74});
        }
        C->MarkRefreshTransformDirty();
    }
}
