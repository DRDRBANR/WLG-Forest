#pragma once
#include "WLGRecordings.h"
#include "WLGContact.h"

#include "CoreMinimal.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/BoxComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "ProceduralMeshComponent.h"
#include "WLGJuiceAudio.h"
#include "WLGKnock.h"
#include "WLGStream.h"

// The shot uses the room's local centimetres. It never relocates the player
// to a second set. Only the third impact takes control of the camera.
class FWLGJuiceScene
{
    FWLGKnock Beat;
    FWLGJuiceAudio Sound,FallbackVoice;
    TWeakObjectPtr<UAudioComponent> Stinger;
    void EndCue()
    {
        if (auto* C=Stinger.Get()) C->FadeOut(.18f,0.f);
        Stinger.Reset();
    }
    FTransform Room=FTransform::Identity;
    TWeakObjectPtr<UStaticMeshComponent> Door;
    TWeakObjectPtr<UPoseableMeshComponent> Figure;
    TWeakObjectPtr<UProceduralMeshComponent> Ring;
    TWeakObjectPtr<APlayerController> Locked;
    TWeakObjectPtr<APawn> Walker;
    TWeakObjectPtr<ACameraActor> Camera;
    TArray<FTransform> Rest;
    TArray<FQuat> Axes;
    FVector Start=FVector::ZeroVector, StepTo=FVector::ZeroVector;
    FTransform ViewStart=FTransform::Identity;
    FTransform Grip=FTransform::Identity;
    float Fov=90.f;
    bool InShot=false;
    static constexpr double PI2=2.*UE_DOUBLE_PI;

    // One small prop. The bow and the shafts are continuous sweeps, with
    // brass ferrules, three different handle lengths and two hooked tips.
    void MakeRing(AActor* Owner, USkeletalMesh* Mesh)
    {
        auto* M=NewObject<UProceduralMeshComponent>(Owner,NAME_None,RF_Transient);
        M->SetupAttachment(Owner->GetRootComponent());
        M->SetMobility(EComponentMobility::Movable);
        M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        M->SetGenerateOverlapEvents(false);
        M->SetCanEverAffectNavigation(false);
        M->SetVisibility(false);
        M->RegisterComponent();
        Ring=M;
        TArray<FVector> P,N;
        TArray<int32> I;
        TArray<FVector2D> UV;
        auto Rod=[&](FVector A,FVector B,double R,double End)
        {
            constexpr int S=10;
            const FVector Axis=(B-A).GetSafeNormal();
            const FVector Side=FVector::CrossProduct(Axis,FVector::ForwardVector).GetSafeNormal();
            const FVector Up=FVector::CrossProduct(Axis,Side);
            const int Base=P.Num();
            for (int K=0;K<S;++K)
            {
                const double T=PI2*K/S;
                const FVector V=Side*FMath::Cos(T)+Up*FMath::Sin(T);
                P.Add(A+R*V); P.Add(B+End*V);
                N.Add(V); N.Add(V);
                UV.Add({double(K)/S,0}); UV.Add({double(K)/S,1});
                const int A0=Base+2*K, B0=Base+2*((K+1)%S);
                I.Append({A0,A0+1,B0,B0,A0+1,B0+1});
            }
        };
        auto Flush=[&](int Section,FName Material)
        {
            M->CreateMeshSection(Section,P,I,N,UV,TArray<FColor>(),TArray<FProcMeshTangent>(),false);
            const int Index=Mesh->GetMaterials().IndexOfByPredicate(
                [Material](const FSkeletalMaterial& Slot){ return Slot.MaterialSlotName==Material; });
            if (Index!=INDEX_NONE) M->SetMaterial(Section,Mesh->GetMaterials()[Index].MaterialInterface);
            P.Reset(); I.Reset(); N.Reset(); UV.Reset();
        };
        auto Circle=[](int K){return FVector(0.,2.85*FMath::Sin(PI2*K/32.),2.85*FMath::Cos(PI2*K/32.)-2.85);};
        for (int K=0;K<32;++K) Rod(Circle(K),Circle(K+1),.29,.29);
        for (int Part=0;Part<3;++Part)
        {
            for (int S=-1;S<=1;++S)
            {
                const FVector A(0.,1.43*S,-5.24);
                const FVector B(0.,.26*S,-1.);
                const double L=6.9-.81*S;
                if (Part==0)
                {
                    Rod(A-B*.46,A+B*.83,.52,.52);
                    Rod(A+B*(L-.3),A+B*(L+.4),.52,.47);
                    for (int K=0;K<3;++K) Rod(A+B*(1.3+K*.46),A+B*(1.47+K*.46),.52,.52);
                }
                else if (Part==1)
                    Rod(A+B*.78,A+B*L,.48,.46);
                else
                {
                    const FVector Tip=A+B*(L+6.6);
                    Rod(A+B*L,Tip,.23,.145);
                    Rod(Tip,Tip+FVector(0.,S<0 ? -1.05 : .95,S ? -.74 : .12),.15,.095);
                }
            }
            Flush(Part,Part==0?TEXT("M_Juice_Gold"):Part==1?TEXT("M_Juice_Espresso"):TEXT("M_Juice_Citrine"));
        }
    }

    void Lock(APlayerController* PC, APawn* Pawn, FVector P)
    {
        Locked=PC;
        Walker=Pawn;
        PC->SetIgnoreLookInput(true);
        PC->SetIgnoreMoveInput(true);
        if (auto* C=Cast<ACharacter>(Pawn)) C->GetCharacterMovement()->StopMovementImmediately();
        Start=P;
        StepTo=FVector(-39.,78.,P.Z);
        FVector Eye;
        FRotator Rotation;
        PC->GetPlayerViewPoint(Eye,Rotation);
        ViewStart=FTransform(Rotation,Eye).GetRelativeTransform(Room);
        Fov=PC->PlayerCameraManager ? PC->PlayerCameraManager->GetFOVAngle() : 90.f;
        FActorSpawnParameters S;
        S.ObjectFlags|=RF_Transient;
        Camera=Pawn->GetWorld()->SpawnActor<ACameraActor>(S);
        if (Camera.IsValid())
        {
            auto* Lens=Camera->GetCameraComponent();
            Lens->bConstrainAspectRatio=false;
            Lens->SetFieldOfView(Fov);
            Lens->PostProcessBlendWeight=0.f;
        }
    }

    void Unlock()
    {
        if (auto* PC=Locked.Get())
        {
            if (InShot && PC->GetViewTarget()==Camera.Get() && PC->GetPawn())
                PC->SetViewTarget(PC->GetPawn());
            PC->SetIgnoreLookInput(false);
            PC->SetIgnoreMoveInput(false);
        }
        if (auto* Cam=Camera.Get(); Cam && Cam->GetWorld() && !Cam->GetWorld()->bIsTearingDown)
            Cam->Destroy();
        Locked.Reset(); Walker.Reset(); Camera.Reset(); InShot=false;
    }

    void FrameShot(APlayerController* PC, APawn* Pawn, double T)
    {
        using K=FWLGKnock;
        // A short, swept step back keeps both feet and lens clear of the leaf.
        if (T<1.10)
        {
            const FVector To=Room.TransformPosition(FMath::Lerp(Start,StepTo,K::Ease(.26,.75,T)));
            FVector Delta=To-Pawn->GetActorLocation();
            Delta.Z=0.;
            Pawn->AddActorWorldOffset(Delta,true);
        }
        auto* Cam=Camera.Get();
        if (!Cam || T<.26) return;
        const double Settle=K::Ease(.26,1.44,T);
        const double Push=K::Ease(1.40,5.75,T);
        const double Insert=K::Ease(7.10,8.27,T)*(1.-K::Ease(9.32,10.35,T));
        const double Pull=K::Ease(12.05,14.74,T);
        const FVector Dolly(-42.-54.*Push-23.*Insert,47.+26.*Push+9.*Insert,155.+4.*Push-23.*Insert);
        const FVector Target(-253.+48.*Insert,124.-23.*Insert,142.+12.*Push-45.*Insert);
        const FQuat Look=(Target-Dolly).Rotation().Quaternion();
        const FVector Ending=Room.InverseTransformPosition(Pawn->GetActorLocation())+(ViewStart.GetLocation()-Start);
        const FQuat Back=(FVector(-231.,128.,142.)-Ending).Rotation().Quaternion();
        const FVector Position=FMath::Lerp(FMath::Lerp(ViewStart.GetLocation(),Dolly,Settle),Ending,Pull);
        const FQuat Rotation=FQuat::Slerp(FQuat::Slerp(ViewStart.GetRotation(),Look,Settle),Back,Pull);
        const double Lens=FMath::Lerp(double(Fov),67.-18.*Push-2.*Insert,Settle*(1.-Pull));
        Cam->SetActorLocationAndRotation(Room.TransformPosition(Position),Room.TransformRotation(Rotation));
        Cam->GetCameraComponent()->SetFieldOfView(float(Lens));
        if (!InShot) { PC->SetViewTarget(Cam); InShot=true; }
        if (Pull>0.) PC->SetControlRotation(Room.TransformRotation(Back).Rotator());
    }

    void Pose(double T)
    {
        auto* C=Figure.Get();
        if (!C || C->BoneSpaceTransforms.Num()!=Rest.Num()) return;
        using K=FWLGKnock;
        const double Out=K::Ease(.94,2.52,T)*(1.-K::Ease(12.72,14.04,T));
        const double Side=K::Ease(.93,1.95,T)*(1.-K::Ease(13.12,14.10,T));
        const double Step=FMath::Sin(3.*UE_DOUBLE_PI*Out);
        const double Offer=K::Ease(6.96,8.22,T)*(1.-K::Ease(8.99,10.12,T));
        const double Point=K::Ease(4.85,5.66,T)*(1.-K::Ease(6.1,7.26,T));
        const double Nod=K::Ease(2.26,2.61,T)*(1.-K::Ease(2.61,3.06,T))+
            K::Ease(11.9,12.24,T)*(1.-K::Ease(12.24,12.72,T));
        const double Speak=Beat.Caption()>=0 ? .51+.29*FMath::Sin(T*22.)+.20*FMath::Sin(T*35.) : 0.;
        C->SetRelativeLocationAndRotation({-313.+53.*Out,255.-131.*Side,1.7*Step*Step},
            FRotator(0.,-110.+8.*Side-2.*Point,0.));
        auto Rotate=[&](FName Name,FRotator R)
        {
            const int32 Id=C->GetBoneIndex(Name);
            if (Rest.IsValidIndex(Id))
            {
                const FQuat Basis=Axes[Id];
                C->BoneSpaceTransforms[Id].SetRotation(Rest[Id].GetRotation()*(Basis.Inverse()*R.Quaternion()*Basis));
            }
        };
        Rotate(TEXT("spine_03"),FRotator(3.*Step,5.*Point,4.*Out+2.2*Offer+1.2*FMath::Sin(2.8*T)));
        Rotate(TEXT("head"),FRotator(3.*FMath::Sin(1.7*T),-7.*Point+2.4*FMath::Sin(2.3*T),-4.+Nod*8.+Offer*10.+2.*Speak));
        Rotate(TEXT("jaw"),FRotator(0.,0.,6.*Speak));
        Rotate(TEXT("upperarm_r"),FRotator(0.,-6.*Point,-11.*Point));
        Rotate(TEXT("lowerarm_r"),FRotator(10.*Point,17.*Point+2.*FMath::Sin(2.6*T),5.*Point));
        Rotate(TEXT("hand_r"),FRotator(0.,-7.*Point,5.*Point));
        Rotate(TEXT("upperarm_l"),FRotator(0.,24.*Offer,-32.*Offer));
        Rotate(TEXT("lowerarm_l"),FRotator(0.,9.*Offer,-48.*Offer));
        Rotate(TEXT("hand_l"),FRotator(0.,-6.*Offer,16.*Offer));
        for (FName Finger : {FName(TEXT("middle_01_l")),FName(TEXT("ring_01_l")),FName(TEXT("index_01_l"))})
            Rotate(Finger,FRotator(0.,0.,28.*Offer));
        Rotate(TEXT("thigh_l"),FRotator(11.*Step,0.,-8.*Step));
        Rotate(TEXT("thigh_r"),FRotator(-11.*Step,0.,8.*Step));
        C->MarkRefreshTransformDirty();
        auto* Picks=Ring.Get();
        if (!Picks) return;
        const bool Show=T>=7.0 && T<9.64;
        Picks->SetVisibility(Show);
        if (!Show) return;
        const FVector Hand=Room.InverseTransformPosition(C->GetSocketLocation(TEXT("middle_01_l")))+
            FVector(5.2,2.4,-1.9)*Offer;
        const double Pass=K::Ease(K::Receive+.06,9.64,T);
        const FVector Pos=FMath::Lerp(Hand,FVector(-146.,66.,78.),Pass)+FVector(0.,0.,6.*FMath::Sin(Pass*UE_DOUBLE_PI));
        const FTransform PickPose(FRotator(-7.+5.*FMath::Sin(T*6.),-18.+14.*Pass,13.*Pass),Pos);
        Picks->SetRelativeTransform(PickPose);
        // The gloved hand approaches the handles from below. Once clenched
        // it shares the prop's frame, including the tilt on withdrawal.
        const double Reach=K::Ease(8.10,K::Receive-.08,T);
        const FQuat Palm=FRotationMatrix::MakeFromZX(FVector(-.87,.49,.08),FVector(-.49,-.87,.08)).ToQuat();
        const FVector Handle=PickPose.TransformPosition(FVector(0.,0.,-10.4));
        Grip=FTransform(PickPose.GetRotation()*Palm,Handle+FVector(42.,-32.,-36.)*(1.-Reach))*Room;
    }

public:
    void Init(const FTransform& Frame,UStaticMeshComponent* Leaf,UPoseableMeshComponent* C,USkeletalMesh* Mesh)
    {
        Room=Frame;
        Door=Leaf;
        Figure=C;
        WLGContact::Box(C,{0.,0.,85.},{21.,22.,85.});
        Rest=C->BoneSpaceTransforms;
        Axes.Reset();
        for (int I=0;I<Rest.Num();++I)
        {
            const int Parent=Mesh->GetRefSkeleton().GetParentIndex(I);
            Axes.Add((Parent>=0 ? Axes[Parent] : FQuat::Identity)*Rest[I].GetRotation());
        }
        MakeRing(C->GetOwner(),Mesh);
    }
    void Reset()
    {
        Unlock();
        Sound.Reset();
        FallbackVoice.Reset();
        EndCue();
        *this=FWLGJuiceScene{};
    }
    const FWLGKnock& State() const { return Beat; }
    const FTransform* HandleGrip() const
    {
        return InShot && Beat.Playing() && Beat.Time>8.1 && Ring.IsValid() && Ring->IsVisible() ? &Grip : nullptr;
    }
    bool HasCamera() const { return InShot; }

    void Tick(APlayerController* PC,APawn* Pawn,float Dt,bool Free,bool Down,bool Pressed)
    {
        if (Beat.Done) return;
        if (Beat.Playing() && (PC!=Locked.Get() || Pawn!=Walker.Get() || !Door.IsValid() || !Figure.IsValid()))
        {
            Unlock(); Sound.Reset(); FallbackVoice.Reset(); EndCue(); Beat.Interrupt();
            if (Door.IsValid()) Door->SetRelativeRotation(FRotator::ZeroRotator);
            if (Ring.IsValid()) Ring->SetVisibility(false);
            Pose(0.);
            return;
        }
        if (!Door.IsValid() || !Figure.IsValid()) return;
        const FVector P=Room.InverseTransformPosition(Pawn->GetActorLocation());
        const bool Near=Free && P.X>=-210. && P.X<=-89. && P.Y>29. && P.Y<225. && P.Z>12. && P.Z<190.;
        FVector Eye;
        FRotator Look;
        PC->GetPlayerViewPoint(Eye,Look);
        const FVector Aim=Room.TransformPosition({-230.,129.,139.})-Eye;
        const bool Facing=FVector::DotProduct(Look.Vector(),Aim.GetSafeNormal())>.70;
        const bool Next=WLGRecordings::Bank().Advance && Beat.Caption()>=0;
        if (Next) FallbackVoice.Reset();
        const auto Event=Beat.Tick(Dt,Near,Facing,Down,Pressed,Next);
        UWorld* W=Pawn->GetWorld();
        if (Event.Knock)
        {
            Sound.Knock(W,Event.Knock);
            UE_LOG(LogTemp,Display,TEXT("WLG_JUICE knock=%d"),Event.Knock);
            if (Event.Knock==3) Lock(PC,Pawn,P);
        }
        if (!Beat.Playing() && !Event.Finish) return;
        if (Event.Open)
        {
            Sound.Open(W);
            // The recording's pickup coincides with the half-open door.
            // Unlike the dialogue, this single cue follows the physical hinge.
            Stinger=WLGRecordings::Play(W,TEXT("MX_Juice_Appearance"),WLGSoundMix::Music);
        }
        if (Event.Line>=0 && !WLGRecordings::Say(W,44+Event.Line)) FallbackVoice.Line(W,Event.Line);
        if (Event.Keys)
        {
            Sound.Keys(W);
            UE_LOG(LogTemp,Display,TEXT("WLG_JUICE received picks"));
        }
        if (Event.Fade) { Sound.Finish(); EndCue(); }
        Door->SetRelativeRotation(FRotator(0.,Beat.Angle(),0.));
        Pose(Beat.Time);
        FrameShot(PC,Pawn,Beat.Time);
        if (Event.Finish)
        {
            Unlock();
            UE_LOG(LogTemp,Display,TEXT("WLG_JUICE control returned"));
        }
    }

    bool Draw(UCanvas* Canvas) const
    {
        const double W=Canvas->SizeX,H=Canvas->SizeY;
        if (Beat.Prompt)
        {
            WLGStream::Text(Canvas,FString::Printf(TEXT("[ E ]   Постучать    %d / 3"),Beat.Hits),
                {W*.5,H*.811},H*.036,W*.45,WLGStream::Snow,true,true);
            return true;
        }
        if (!Beat.Playing()) return false;
        static const TCHAR* Lines[]={
            TEXT("Денис, я сейчас занят."),
            TEXT("Ты пока сходи в амбар, возьми дров."),
            TEXT("Вот тебе отмычки."),
            TEXT("Я сейчас сделаю свои магические дела и приду.")
        };
        const int I=Beat.Caption();
        if (I>=0)
        {
            WLGStream::Text(Canvas,TEXT("ДЖУС"),{W*.5,H*.824},H*.029,W*.3,FLinearColor(.75f,.91f,1.f),true,true);
            WLGStream::Text(Canvas,Lines[I],{W*.5,H*.903},H*.042,W*.86,WLGStream::Snow,true,true);
        }
        return true;
    }
};
