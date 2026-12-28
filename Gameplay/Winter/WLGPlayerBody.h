#pragma once

#include "CoreMinimal.h"
#include "WLGSledRun.h"
#include "Animation/AnimInstance.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"
#include "Math/RotationMatrix.h"
#include "Misc/PackageName.h"

static TAutoConsoleVariable<int32> CWLGPreviewManny(TEXT("wlg.Story.Manny"), 0,
    TEXT("1 previews the UE locomotion driver from external cameras. 0 shows the WLG player."));

// The template drives locomotion. The external camera sees the authored WLG
// skeleton, while FWLGHands supplies the separate close-up outfit and props.
class FWLGPlayerBody
{
    TWeakObjectPtr<USkeletalMeshComponent> Body;
    TWeakObjectPtr<UPoseableMeshComponent> Outfit;
    TWeakObjectPtr<UStaticMeshComponent> Mittens[2];
    int32 HandsSlot = INDEX_NONE, WineSlot = INDEX_NONE;
    bool WearingGloves = false, Covered = false, WasRiding = false;

    struct FJoint
    {
        int32 Parent = INDEX_NONE, Source = INDEX_NONE, Aim = INDEX_NONE;
        FTransform Local, Solved;
        FQuat BindCorrection = FQuat::Identity, Palm = FQuat::Identity;
        FVector Axis = FVector::ZeroVector, Sole = FVector::ZeroVector;
        bool Wrist = false, Shoe = false;
    };
    TArray<FJoint> Joints;
    int32 Pelvis = INDEX_NONE;
    FVector SourceHip = FVector::ZeroVector;
    double HipScale = 1.;

    static TArray<FTransform> RestPose(const FReferenceSkeleton& Rig)
    {
        TArray<FTransform> Rest = Rig.GetRefBonePose();
        for (int32 I=1; I<Rest.Num(); ++I)
            Rest[I] *= Rest[Rig.GetParentIndex(I)];
        return Rest;
    }

    void FitMittens(UPoseableMeshComponent* Model)
    {
        // Derive each socket in the authored hand's bind frame. A glTF hand
        // does not necessarily use a bone axis pointing along the fingers.
        const auto Ref = RestPose(Model->GetSkinnedAsset()->GetRefSkeleton());
        FTransform Mount[2];
        FName Socket[2];
        UStaticMesh* Meshes[2];
        for (int32 I=0; I<2; ++I)
        {
            const TCHAR* Side = I==0 ? TEXT("_l") : TEXT("_r");
            auto Bone = [Model,Side](const TCHAR* Name)
            {
                return Model->GetBoneIndex(FName(*(FString(Name)+Side)));
            };
            const int32 Wrist = Bone(TEXT("hand"));
            const int32 Index = Bone(TEXT("index_01")), Pinky = Bone(TEXT("pinky_01"));
            const int32 Middle = Bone(TEXT("middle_01")), Ring = Bone(TEXT("ring_01"));
            if (Wrist<0 || Index<0 || Pinky<0 || Middle<0 || Ring<0) return;
            const FVector At = Ref[Wrist].GetLocation();
            const FVector Along = ((Ref[Middle].GetLocation()+Ref[Ring].GetLocation())*.5-At).GetSafeNormal();
            const FVector Across = (Ref[Index].GetLocation()-Ref[Pinky].GetLocation())*(I==0 ? -1. : 1.);
            if (FVector::CrossProduct(Along,Across).IsNearlyZero()) return;
            const FQuat Basis = FRotationMatrix::MakeFromZY(Along,Across).ToQuat();
            // 20.1 cm knit, 18.6 cm visible from the wrist. The remaining
            // 1.5 cm tuck under the sleeve. Unit scale is in mesh space.
            Mount[I] = FTransform(Basis,At-Along*1.5).GetRelativeTransform(Ref[Wrist]);
            Socket[I] = Model->GetBoneName(Wrist);
            // BlueHour names refer to the catalogue view. The authored left
            // thumb is at -Y in mitten space and the right thumb at +Y.
            const TCHAR* Key = I==0 ? TEXT("MittenR") : TEXT("MittenL");
            const FString Path = FString::Printf(
                TEXT("/Game/WLG_Story/Props/%s/SM_WLG_%s/StaticMeshes/SM_WLG_%s.SM_WLG_%s"),
                Key, Key, Key, Key);
            Meshes[I] = LoadObject<UStaticMesh>(nullptr,*Path);
            if (!Meshes[I]) return;
        }
        // Publish only after validating both sides. RefreshBoneTransforms
        // drives the socket children, including the first-person shadow.
        for (int32 I=0; I<2; ++I)
        {
            auto* C = NewObject<UStaticMeshComponent>(Model->GetOwner(),NAME_None,RF_Transient);
            C->SetupAttachment(Model,Socket[I]);
            C->SetMobility(EComponentMobility::Movable);
            C->SetRelativeTransform(Mount[I]);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetGenerateOverlapEvents(false);
            C->SetCanEverAffectNavigation(false);
            C->SetOwnerNoSee(true);
            C->SetHiddenInGame(true);
            C->SetCastShadow(false);
            C->SetCastHiddenShadow(true);
            C->SetStaticMesh(Meshes[I]);
            C->RegisterComponent();
            Mittens[I] = C;
        }
    }

    bool Bind(const FReferenceSkeleton& Source, const FReferenceSkeleton& Target)
    {
        // Both models face +Y in component space. Manny has a different arm
        // spread, local bone rolls and proportions. Never copy his translations.
        const auto From = RestPose(Source);
        const auto To = RestPose(Target);
        Pelvis = Target.FindBoneIndex(TEXT("pelvis"));
        const int32 Hip = Source.FindBoneIndex(TEXT("pelvis"));
        if (Pelvis < 0 || Hip < 0 || From[Hip].GetLocation().Z < 1.) return false;
        SourceHip = From[Hip].GetLocation();
        HipScale = To[Pelvis].GetLocation().Z / SourceHip.Z;
        Joints.SetNum(To.Num());
        for (int32 I=0; I<To.Num(); ++I)
        {
            FJoint& J = Joints[I];
            J.Parent = Target.GetParentIndex(I);
            J.Local = Target.GetRefBonePose()[I];
            J.Source = Source.FindBoneIndex(Target.GetBoneName(I));
            if (J.Source >= 0)
                J.BindCorrection = From[J.Source].GetRotation().Inverse() * To[I].GetRotation();
        }
        for (const TCHAR* Side : {TEXT("_l"), TEXT("_r")})
        {
            auto Bone = [&](const TCHAR* Stem) { return Target.FindBoneIndex(FName(*(FString(Stem)+Side))); };
            const int32 Hand = Bone(TEXT("hand"));
            const int32 Foot = Bone(TEXT("foot"));
            auto Link = [&](int32 I, int32 Child)
            {
                if (I < 0 || Child < 0 || Joints[I].Source < 0 || Joints[Child].Source < 0) return false;
                FJoint& J = Joints[I];
                J.Aim = Joints[Child].Source;
                J.Axis = To[I].InverseTransformPosition(To[Child].GetLocation()).GetSafeNormal();
                return !J.Axis.IsNearlyZero();
            };
            if (!Link(Bone(TEXT("upperarm")), Bone(TEXT("lowerarm"))) ||
                !Link(Bone(TEXT("lowerarm")), Hand) || !Link(Hand, Bone(TEXT("middle_01"))) ||
                !Link(Bone(TEXT("thigh")), Bone(TEXT("calf"))) || !Link(Bone(TEXT("calf")), Foot))
                return false;
            Joints[Hand].Wrist = true;
            for (int32 I : {Foot, Bone(TEXT("ball"))})
            {
                if (I < 0) continue;
                Joints[I].Shoe = true;
                FVector P = To[I].GetLocation();
                P.Z = 0.;
                Joints[I].Sole = To[I].InverseTransformPosition(P);
            }
        }
        return true;
    }

    void Pose(const USkeletalMeshComponent& Driver, UPoseableMeshComponent& Model)
    {
        const auto& Source = Driver.GetComponentSpaceTransforms();
        auto& Local = Model.BoneSpaceTransforms;
        if (Source.IsEmpty() || Joints.IsEmpty() || Local.Num() != Joints.Num()) return;
        double Ground = DBL_MAX;
        for (int32 I=0; I<Joints.Num(); ++I)
        {
            FJoint& J = Joints[I];
            const FTransform& Parent = J.Parent < 0 ? FTransform::Identity : Joints[J.Parent].Solved;
            J.Palm = J.Parent < 0 ? FQuat::Identity : Joints[J.Parent].Palm;
            Local[I] = J.Local;
            if (Source.IsValidIndex(J.Source))
            {
                const FTransform& Motion = Source[J.Source];
                FQuat Q = J.Palm * Motion.GetRotation() * J.BindCorrection;
                if (Source.IsValidIndex(J.Aim))
                {
                    // Match the animated segment direction, retaining axial
                    // twist. Fingers inherit the palm's change of basis.
                    const FVector Axis = (Source[J.Aim].GetLocation()-Motion.GetLocation()).GetSafeNormal();
                    if (!Axis.IsNearlyZero())
                    {
                        const FQuat Swing = FQuat::FindBetweenNormals(Q.RotateVector(J.Axis), Axis);
                        Q = Swing * Q;
                        if (J.Wrist) J.Palm = Swing;
                    }
                }
                Local[I].SetRotation((Parent.GetRotation().Inverse()*Q).GetNormalized());
                if (I == Pelvis)
                    Local[I].AddToTranslation(Parent.InverseTransformVector((Motion.GetLocation()-SourceHip)*HipScale));
            }
            J.Solved = Local[I] * Parent;
            if (J.Shoe) Ground = FMath::Min(Ground, J.Solved.TransformPosition(J.Sole).Z);
        }
        // Compensate for small differences in leg length at the planted sole.
        const ACharacter* Player = Cast<ACharacter>(Model.GetOwner());
        if (Ground != DBL_MAX && Player && Player->GetCharacterMovement()->IsMovingOnGround())
            Local[0].AddToTranslation(FVector(0.,0.,FMath::Clamp(-Ground,-6.,6.)));
        Model.RefreshBoneTransforms();
    }

    // The WLG glTF faces +Y, has straight reference axes and its pelvis at 88 cm.
    // Work in local bone space, preserving lengths and the mitten sockets.
    static void RidePose(UPoseableMeshComponent& Model, const FWLGSledRun& Run)
    {
        auto& Local = Model.BoneSpaceTransforms;
        const auto& Rig = Model.GetSkinnedAsset()->GetRefSkeleton();
        Local = Rig.GetRefBonePose();
        auto Bend = [&](const TCHAR* Name, const FVector& Axis, double Degrees)
        {
            const int32 I=Rig.FindBoneIndex(Name);
            if (Local.IsValidIndex(I))
                Local[I].ConcatenateRotation(FQuat(Axis,FMath::DegreesToRadians(Degrees)));
        };
        auto Joint=[&](int32 I) {
            FTransform Out=Local[I];
            for (int32 J=Rig.GetParentIndex(I); J>=0; J=Rig.GetParentIndex(J)) Out*=Local[J];
            return Out;
        };
        // Choose a component-space direction while preserving bind roll and
        // all segment lengths. No bone scale or wrist translation is animated.
        auto Aim=[&](int32 I,int32 Child,FVector Direction,double Weight)
        {
            const FTransform Parent=Joint(Rig.GetParentIndex(I));
            const FQuat Q=Local[I].GetRotation();
            const FVector Axis=Q.RotateVector(Local[Child].GetLocation()).GetSafeNormal();
            const FVector Goal=Parent.InverseTransformVectorNoScale(Direction).GetSafeNormal();
            const FQuat Next=FQuat::FindBetweenNormals(Axis,Goal)*Q;
            Local[I].SetRotation(FQuat::Slerp(Q,Next,Weight).GetNormalized());
        };
        auto Reach=[&](int32 A,int32 B,int32 H,const FVector& Target,const FVector& Outward,double Weight)
        {
            const FVector Root=Joint(A).GetLocation();
            const FVector Dir=(Target-Root).GetSafeNormal();
            const double L1=Local[B].GetLocation().Size(), L2=Local[H].GetLocation().Size();
            const double D=FMath::Clamp((Target-Root).Size(),FMath::Abs(L1-L2)+.01,L1+L2-.01);
            const double Along=(L1*L1+D*D-L2*L2)/(2.*D);
            const FVector Pole=FVector::VectorPlaneProject(Outward,Dir).GetSafeNormal();
            const FVector Upper=Dir*Along+Pole*FMath::Sqrt(FMath::Max(0.,L1*L1-Along*Along));
            Aim(A,B,Upper,Weight);
            Aim(B,H,Dir*D-Upper,Weight);
        };
        const double Half=Model.GetOwner()->GetSimpleCollisionHalfHeight(), SeatHeight=Half-10.;
        const double T=Run.Time, Sit=Run.Tuck(), U=Run.Leap(), Land=Run.Settle();
        const double Stand=Run.Stand(), Step=Run.SideStep();
        const double Drive=FMath::SmoothStep(0.,Run.Takeoff,T);
        const double Load=Run.Assisted ? 0. : 1.-FMath::SmoothStep(Run.Takeoff*.38,Run.Takeoff,T);
        const double Spring=FMath::SmoothStep(0.,.31,U);
        const double Float=FMath::SmoothStep(.3,.64,U);
        const double Spread=FMath::SmoothStep(.44,.84,U);
        const double Lean=Run.Speed()*(8.+2.5*FMath::Sin(T*6.));
        const double Check=FMath::SmoothStep(2.2,2.7,T)*(1.-FMath::SmoothStep(3.35,3.8,T));
        const FVector X=FVector::ForwardVector, Z=FVector::UpVector;
        // In the player's bind space +Y is forward and -X is the sled's
        // right side. Undo the capsule motion for planted hands and boots.
        const FQuat Unturn(Z,-.5*UE_DOUBLE_PI*Run.Turn());
        const double Rise=(Half+44.-(53.7*1.32+12.))*Stand-36.*Run.StepDown();
        const FVector SeatOrigin(120.*Step,-20.*Step,-Rise);
        const double Brace=Stand*(1.-FMath::SmoothStep(.12,.85,Step));
        const double Compress=FMath::SmoothStep(.44,.71,Step)*(1.-FMath::SmoothStep(.71,1.,Step));
        // Load the left boot, drive up and keep the torso pitched into the
        // jump. The pelvis compresses on contact, never at the apex.
        const double Crouch=Load*(8.+6.*FMath::SmoothStep(0.,.06,T));
        const double Drop=Crouch+4.*Land+15.*Brace+14.*Compress+2.*Step;
        const FVector Weight=Unturn.RotateVector(FVector(-13.,16.,0.)*Brace);
        Local[0].AddToTranslation(Weight-Z*Drop);
        const double Pitch=FMath::Lerp(20.+10.*Load+6.*Spring,10.,Sit)+
            13.*Land+Lean+13.*Brace+7.*Compress-6.*Step;
        const double Twist=(2.*Drive-1.)*(1.-FMath::SmoothStep(.48,.91,U));
        Bend(TEXT("spine_01"),X,-Pitch*.7);
        Bend(TEXT("spine_02"),X,-Pitch*.3);
        Bend(TEXT("spine_03"),Z,11.*Twist-12.*Check+16.*Brace);
        Bend(TEXT("neck_01"),X,.66*Pitch);
        Bend(TEXT("head"),Z,-64.*Check-8.*Twist+25.*Brace);
        for (int32 I=0; I<2; ++I)
        {
            const double Side=I==0 ? 1. : -1.;
            const int32 Hip=Rig.FindBoneIndex(I ? TEXT("thigh_r") : TEXT("thigh_l"));
            const int32 Knee=Rig.FindBoneIndex(I ? TEXT("calf_r") : TEXT("calf_l"));
            const int32 Foot=Rig.FindBoneIndex(I ? TEXT("foot_r") : TEXT("foot_l"));
            const int32 Toe=Rig.FindBoneIndex(I ? TEXT("ball_r") : TEXT("ball_l"));
            if (Hip>0 && Knee>0 && Foot>0 && Toe>0)
            {
                // Right knee leads. The other heel folds behind the pelvis.
                // Open the legs around the rack before reaching the stirrups.
                const double Push=FMath::SmoothStep(.11,Run.Takeoff,T);
                const double Y=I ? -33.+49.*Drive+17.*Spring+6.*Float :
                    36.-64.*FMath::Clamp(T/Run.Takeoff,0.,1.)-23.*Spring+6.*Float;
                const double FootZ=I ? 37.-11.*Drive+21.*Spring-8.*Float :
                    10.+6.*Push+19.*Spring+8.*Float;
                const FVector Flight(Side*(12.+5.*Spring+37.*Spread),Y,FootZ+10.*Spread);
                const FVector Rest(Side*39.5*1.32,31.,SeatHeight+(31.75-53.7)*1.32+10.);
                FVector Ankle=FMath::Lerp(Flight,Rest,Sit);
                // Step over the saddle with the left foot. The right boot
                // stays on its runner until the other sole takes the load.
                const double Swing=I ? FMath::SmoothStep(.68,1.,Step) : FMath::SmoothStep(0.,.73,Step);
                const double Clear=I ? 18.*FMath::Sin(UE_DOUBLE_PI*Swing) :
                    47.*FMath::SmoothStep(.52,.98,Stand)*(1.-FMath::SmoothStep(.38,.73,Step));
                const FVector Snow(I ? -128. : -107.,I ? 9. : 31.,SeatHeight-53.7*1.32+16.);
                if (Stand>0.)
                    Ankle=Unturn.RotateVector(SeatOrigin+FMath::Lerp(Rest,Snow,Swing)+Z*Clear);
                const double Open=Spread*(1.-Step);
                Reach(Hip,Knee,Foot,Ankle,FVector(Side*(.08+.26*Open),1.-.43*Open,.15+.85*Open),1.);
                const double ToePitch=(I ? -32.+21.*Drive : -32.*Push-11.*Spring)*(1.-Sit);
                const FQuat Sole=FQuat::Slerp(Unturn,FQuat::Identity,Swing)*
                    FQuat(X,FMath::DegreesToRadians(ToePitch));
                Aim(Foot,Toe,Sole.RotateVector(FVector(0.,10.,-6.)),1.);
            }

            const int32 A=Rig.FindBoneIndex(I ? TEXT("upperarm_r") : TEXT("upperarm_l"));
            const int32 B=Rig.FindBoneIndex(I ? TEXT("lowerarm_r") : TEXT("lowerarm_l"));
            const int32 H=Rig.FindBoneIndex(I ? TEXT("hand_r") : TEXT("hand_l"));
            const int32 Finger=Rig.FindBoneIndex(I ? TEXT("middle_01_r") : TEXT("middle_01_l"));
            if (A<1 || B<1 || H<1 || Finger<1) continue;
            const FVector Shoulder=Joint(A).GetLocation();
            // FX_Hand_L/R on Steer, transformed into the player's axes relative
            // to FX_Rider. The palm extends another 9 cm ahead of the wrist.
            const FVector Grip(Side*28.4*1.32,(37.25+4.5)*1.32,
                SeatHeight+(79.1-53.7)*1.32);
            const FVector HandDir=Unturn.RotateVector(FVector(0.,.97,-.24));
            const FVector Wrist=Unturn.RotateVector(Grip+SeatOrigin)-HandDir*9.;
            // Pump opposite the knees. Both hands reach the bar only during
            // descent. The near hand releases first when turning to get off.
            const double Pump=I ? 1.-Drive : Drive;
            const FVector Swing=Shoulder+FVector(Side*11.,-37.+72.*Pump,-25.+37.*Pump);
            const double Release=I ? FMath::SmoothStep(.22,.96,Stand) :
                FMath::SmoothStep(.80,1.,Stand);
            const FVector Balance=Shoulder+FVector(Side*(10.+16.*Brace),9.+19.*Brace,-50.+13.*Brace);
            const double Hold=FMath::SmoothStep(I ? .53 : .61,.975,U)*(1.-Release);
            const FVector Target=FMath::Lerp(FMath::Lerp(Swing,Balance,Release),Wrist,Hold);
            Reach(A,B,H,Target,FVector(Side*(.46+.38*Hold),-.84+.70*Hold,-.97),1.);
            const FVector Forearm=(Joint(H).GetLocation()-Joint(B).GetLocation()).GetSafeNormal();
            Aim(H,Finger,FMath::Lerp(Forearm,HandDir,Hold),1.);
        }
        const FQuat Tilt(X,FMath::DegreesToRadians(Run.Slope*(1.-Step)));
        const FVector Pivot(0.,0.,SeatHeight);
        Local[0].AddToTranslation(Pivot-Tilt.RotateVector(Pivot));
        Local[0].ConcatenateRotation(Tilt);
        Model.RefreshBoneTransforms();
    }

    void Dress(ACharacter* Player, double H)
    {
        const FString Path = TEXT("/Game/WLG_Story/Cast/Player/SK_WLG_Player/SkeletalMeshes/SK_WLG_Player");
        if (!FPackageName::DoesPackageExist(Path)) return;
        auto* Mesh = LoadObject<USkeletalMesh>(nullptr, *(Path + TEXT(".SK_WLG_Player")));
        if (!Mesh) return;
        auto* Model = NewObject<UPoseableMeshComponent>(Player, NAME_None, RF_Transient);
        Model->SetupAttachment(Player->GetCapsuleComponent());
        Model->SetRelativeTransform(FTransform(FRotator(0.,-90.,0.), FVector(0.,0.,-H-2.)));
        Model->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Model->SetGenerateOverlapEvents(false);
        Model->SetCanEverAffectNavigation(false);
        Model->SetOwnerNoSee(true);
        Model->SetHiddenInGame(true);
        Model->SetCastHiddenShadow(true);
        Model->SetCastShadow(true);
        Model->SetSkinnedAssetAndUpdate(Mesh);
        Model->SetForcedLOD(1);
        Model->RegisterComponent();
        Outfit = Model;
        auto Slot = [Model](const TCHAR* Name) -> int32
        {
            const int32 Index = Model->GetMaterialIndex(FName(Name));
            if (Index >= 0) return Index;
            // Some Interchange presets assign a generated slot label.
            for (int32 I=0; I<Model->GetNumMaterials(); ++I)
                if (auto* Mat = Model->GetMaterial(I); Mat && Mat->GetName().Contains(Name)) return I;
            return INDEX_NONE;
        };
        HandsSlot = Slot(TEXT("M_Player_Hands"));
        WineSlot = Slot(TEXT("M_Player_Wine"));
        if (HandsSlot >= 0) FitMittens(Model);
        if (HandsSlot < 0 || WineSlot < 0)
        {
            UE_LOG(LogTemp, Warning, TEXT("WLG_BODY missing M_Player_Hands or M_Player_Wine slot"));
        }
    }

public:
    void SetGloves(bool Enabled)
    {
        auto* Model = Outfit.Get();
        if (!Model || HandsSlot < 0) return;
        const bool UseMeshes = Enabled && Mittens[0].IsValid() && Mittens[1].IsValid();
        if (WearingGloves == Enabled && Covered == UseMeshes) return;
        // Only hide the dedicated hand material on this component. INDEX_NONE
        // skips section remapping, since HandsSlot is already a material ID.
        // Bone transforms, skin elsewhere and attached sockets remain intact.
        Model->ShowMaterialSection(HandsSlot,INDEX_NONE,!UseMeshes,0);
        Covered = UseMeshes && !Model->IsMaterialSectionShown(HandsSlot,0);
        if (WineSlot >= 0)
            Model->SetMaterial(HandsSlot,Enabled && !Covered ? Model->GetMaterial(WineSlot) : nullptr);
        WearingGloves = Enabled;
    }

    void Build(APawn* Pawn)
    {
        Reset();
        ACharacter* Player = Cast<ACharacter>(Pawn);
        if (!Player || !Player->GetCapsuleComponent()) return;
        // A custom pawn with an authored body already owns its world mesh.
        if (Player->GetMesh() && Player->GetMesh()->GetSkeletalMeshAsset()) return;
        const double H = Player->GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight();
        Dress(Player, H);

        const FString MeshPath = TEXT("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple");
        const FString AnimPath = TEXT("/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed");
        if (!FPackageName::DoesPackageExist(MeshPath) || !FPackageName::DoesPackageExist(AnimPath))
        {
            UE_LOG(LogTemp, Warning, TEXT("WLG_BODY UE template unavailable, external model uses authored pose"));
            return;
        }
        auto* Mesh = LoadObject<USkeletalMesh>(nullptr, *(MeshPath + TEXT(".SKM_Manny_Simple")));
        auto* Anim = LoadClass<UAnimInstance>(nullptr, *(AnimPath + TEXT(".ABP_Unarmed_C")));
        if (!Mesh || !Anim)
        {
            UE_LOG(LogTemp, Warning, TEXT("WLG_BODY missing Manny mesh or locomotion graph"));
            return;
        }

        // Use the template's 96 cm capsule half-height as a reference, without
        // changing the walk controller, eye height, collision or spawn point.
        auto* C = NewObject<USkeletalMeshComponent>(Player, NAME_None, RF_Transient);
        C->SetupAttachment(Player->GetCapsuleComponent());
        C->SetRelativeTransform(FTransform(FRotator(0., -90., 0.), FVector(0., 0., -H-2.), FVector(H/96.)));
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetGenerateOverlapEvents(false);
        C->SetCanEverAffectNavigation(false);
        // WorldSpaceRepresentation forcibly disables hidden shadows in UE 5.9.
        // Keep this a regular, hidden shadow caster to exclude it from cutaways.
        C->SetOwnerNoSee(true);
        C->SetHiddenInGame(true);
        C->SetHiddenInSceneCapture(true);
        C->SetCastHiddenShadow(true);
        C->SetCastShadow(!Outfit.IsValid());
        C->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        C->SetSkeletalMeshAsset(Mesh);
        C->SetForcedLOD(1); // UE is one-based here. 1 selects the original LOD0.
        C->SetAnimInstanceClass(Anim);
        C->RegisterComponent();
        C->AddTickPrerequisiteComponent(Player->GetCharacterMovement());
        Body = C;
        UE_LOG(LogTemp, Display, TEXT("WLG_BODY Manny LOD0 ABP_Unarmed"));
        if (auto* Model = Outfit.Get())
        {
            if (Bind(Mesh->GetRefSkeleton(), Model->GetSkinnedAsset()->GetRefSkeleton()))
            {
                UE_LOG(LogTemp, Display, TEXT("WLG_BODY SK_WLG_Player linked, %d joints"), Joints.Num());
            }
            else
            {
                Joints.Reset();
                UE_LOG(LogTemp, Warning, TEXT("WLG_BODY missing limb chain, using authored pose"));
            }
        }
    }

    void Tick(APlayerController* PC, bool IntroCamera, const FWLGSledRun* Ride = nullptr)
    {
        auto* C = Body.Get();
        auto* Model = Outfit.Get();
        if ((!C && !Model) || !PC) return;
        // A blend to the desk can cross the player's head before reaching
        // the external camera. OwnerNoSee alone doesn't cover that segment.
        const AActor* Walker = C ? C->GetOwner() : Model->GetOwner();
        const bool Walking = PC->GetViewTarget() == Walker;
        const bool DebugManny = C && CWLGPreviewManny.GetValueOnGameThread() != 0;
        bool External = !Walking && !IntroCamera;
        if (External)
        {
            FVector Eye;
            FRotator Look;
            PC->GetPlayerViewPoint(Eye, Look);
            const FVector Offset = Eye - Walker->GetActorLocation();
            External = Offset.SizeSquared2D() > 45.*45. || FMath::Abs(Offset.Z) > 110.;
            if (Ride && Ride->FirstPerson()>0.)
            {
                // Let the shoulder leave the frame before switching back
                // to the separate first-person hands. Guard the near plane.
                const FVector Head=Walker->GetActorLocation()+FVector(0.,0.,71.);
                const FVector ToHead=Head-Eye;
                const double Depth=FVector::DotProduct(ToHead,Look.Vector());
                const double Across=FVector::DotProduct(ToHead,FRotationMatrix(Look).GetUnitAxis(EAxis::Y));
                const auto* Camera=PC->PlayerCameraManager.Get();
                const double HalfFov=Camera ? .5*Camera->GetFOVAngle() : 45.;
                if (Depth<22. || Across+38.<-Depth*FMath::Tan(FMath::DegreesToRadians(HalfFov))
                    || Ride->FirstPerson()>.975) External=false;
            }
        }
        if (Model)
        {
            if (Ride) RidePose(*Model,*Ride);
            else if (C && !DebugManny) Pose(*C, *Model);
            else if (WasRiding)
            {
                Model->BoneSpaceTransforms = Model->GetSkinnedAsset()->GetRefSkeleton().GetRefBonePose();
                Model->RefreshBoneTransforms();
            }
            WasRiding = Ride!=nullptr;
            Model->SetHiddenInGame(!External || DebugManny);
            Model->SetCastShadow((Walking || External) && !DebugManny);
            for (const auto& Ref : Mittens)
            {
                if (auto* Mitten = Ref.Get())
                {
                    Mitten->SetHiddenInGame(!Covered || !External || DebugManny);
                    Mitten->SetCastShadow(Covered && (Walking || External) && !DebugManny);
                }
            }
        }
        if (C)
        {
            C->SetHiddenInGame(!External || !DebugManny);
            C->SetCastShadow((Walking && !Model) || ((Walking || External) && DebugManny));
        }
    }

    void Reset()
    {
        for (auto& Ref : Mittens)
        {
            if (auto* C = Ref.Get(); C && C->GetWorld() && !C->GetWorld()->bIsTearingDown)
                C->DestroyComponent();
            Ref.Reset();
        }
        if (auto* Model = Outfit.Get(); Model && Model->GetWorld() && !Model->GetWorld()->bIsTearingDown)
            Model->DestroyComponent();
        Outfit.Reset();
        HandsSlot = WineSlot = INDEX_NONE;
        WearingGloves = Covered = WasRiding = false;
        Joints.Reset();
        if (auto* C = Body.Get(); C && C->GetWorld() && !C->GetWorld()->bIsTearingDown)
            C->DestroyComponent();
        Body.Reset();
    }
};
