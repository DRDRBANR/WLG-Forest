#pragma once
#include "WLGContact.h"
#include "WLGFirewood.h"
#include "WLGRangerPose.h"

#include "WLGDuckFriend.h"
#include "WLGSwarm.h"
#include "WLGWhiteout.h"
#include "Components/PoseableMeshComponent.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Rendering/SkeletalMeshLODRenderData.h"
#include "ProceduralMeshComponent.h"
#include "Materials/MaterialInstanceDynamic.h"

// All coordinates are centimetres in the prologue loft. The visiting cast
// uses separate play-world components. Nothing ever moves the original camp.
class FWLGHomeGuests
{
    struct FFigure
    {
        TWeakObjectPtr<UPoseableMeshComponent> Mesh;
        TArray<FTransform> Rest;

        bool Build(AActor* Owner,const TCHAR* Key,FVector At,double Yaw)
        {
            const FString Path=FString::Printf(
                TEXT("/Game/WLG_Story/Cast/%s/SK_WLG_%s/SkeletalMeshes/SK_WLG_%s.SK_WLG_%s"),
                Key,Key,Key,Key);
            auto* Skin=LoadObject<USkeletalMesh>(nullptr,*Path);
            if (!Skin) return false;
            auto* C=NewObject<UPoseableMeshComponent>(Owner,NAME_None,RF_Transient);
            C->SetupAttachment(Owner->GetRootComponent());
            C->SetMobility(EComponentMobility::Movable);
            C->SetSkinnedAssetAndUpdate(Skin);
            C->SetRelativeLocationAndRotation(At,FRotator(0.,Yaw,0.));
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetGenerateOverlapEvents(false);
            C->SetCanEverAffectNavigation(false);
            C->SetForcedLOD(1);
            Owner->AddInstanceComponent(C);
            C->RegisterComponent();
            // The lakeside mesh includes a campfire, stump, chest and props
            // weighted to root. These slots are exclusive to the camp.
            for (int32 I=0;I<Skin->GetMaterials().Num();++I)
            {
                const auto* Mat=C->GetMaterial(I);
                if (Skin->GetMaterials()[I].MaterialSlotName.ToString().Contains(TEXT("Ranger_Camp")) ||
                    (Mat && Mat->GetName().Contains(TEXT("Ranger_Camp"))))
                    C->ShowMaterialSection(I,INDEX_NONE,false,0);
            }
            Mesh=C;
            Rest=C->BoneSpaceTransforms;
            const auto& Rig=Skin->GetRefSkeleton();
            for (int32 I=1;I<Rest.Num();++I) Rest[I]*=Rest[Rig.GetParentIndex(I)];
            return true;
        }

        // Desired motion is in the character's +Y-facing frame. Convert it
        // through the actual imported axes rather than assuming a bone roll.
        void Rotate(FName Bone,FRotator R)
        {
            const int32 Id=Mesh->GetBoneIndex(Bone);
            if (!Rest.IsValidIndex(Id)) return;
            const FQuat Basis=Rest[Id].GetRotation();
            const auto& Rig=Mesh->GetSkinnedAsset()->GetRefSkeleton();
            Mesh->BoneSpaceTransforms[Id].SetRotation(Rig.GetRefBonePose()[Id].GetRotation()*
                (Basis.Inverse()*R.Quaternion()*Basis));
        }

        FQuat Aim(FName Bone,FName Tip,FVector Direction,FQuat Parent=FQuat::Identity,double Weight=1.)
        {
            const int32 I=Mesh->GetBoneIndex(Bone), J=Mesh->GetBoneIndex(Tip);
            if (!Rest.IsValidIndex(I) || !Rest.IsValidIndex(J)) return Parent;
            const FQuat Basis=Rest[I].GetRotation();
            const FVector Along=(Rest[J].GetLocation()-Rest[I].GetLocation()).GetSafeNormal();
            const FQuat Delta=FQuat::Slerp(FQuat::Identity,
                FQuat::FindBetweenNormals(Parent.RotateVector(Along),Direction.GetSafeNormal()),Weight);
            const auto& Rig=Mesh->GetSkinnedAsset()->GetRefSkeleton();
            Mesh->BoneSpaceTransforms[I].SetRotation(Rig.GetRefBonePose()[I].GetRotation()*
                (Basis.Inverse()*Parent.Inverse()*Delta*Parent*Basis));
            return Delta*Parent;
        }

        void Stand()
        {
            if (!Mesh.IsValid()) return;
            // Undo the seated bind pose, keeping the leg lengths and resting
            // each boot flat at the floor under its own hip.
            const int32 Pelvis=Mesh->GetBoneIndex(TEXT("pelvis"));
            if (!Rest.IsValidIndex(Pelvis)) return;
            double Lift=0.;
            for (int32 Side : {-1,1})
            {
                const FName Hip=Side<0 ? TEXT("thigh_r") : TEXT("thigh_l");
                const FName Knee=Side<0 ? TEXT("calf_r") : TEXT("calf_l");
                const FName Foot=Side<0 ? TEXT("foot_r") : TEXT("foot_l");
                const int32 H=Mesh->GetBoneIndex(Hip), K=Mesh->GetBoneIndex(Knee), F=Mesh->GetBoneIndex(Foot);
                if (!Rest.IsValidIndex(H) || !Rest.IsValidIndex(K) || !Rest.IsValidIndex(F)) continue;
                const FQuat A=Aim(Hip,Knee,{.09*Side,.135,-1.});
                const FQuat B=Aim(Knee,Foot,{.015*Side,-.11,-1.},A);
                const FQuat Base=Rest[F].GetRotation();
                auto& Local=Mesh->BoneSpaceTransforms;
                Local[F].SetRotation(Local[F].GetRotation()*(Base.Inverse()*B.Inverse()*Base));
                const FVector Ankle=Rest[H].GetLocation()+A.RotateVector(Rest[K].GetLocation()-Rest[H].GetLocation())
                    +B.RotateVector(Rest[F].GetLocation()-Rest[K].GetLocation());
                const double Delta=Rest[F].GetLocation().Z-Ankle.Z;
                if (Side<0)
                {
                    Lift=Delta;
                    Local[Pelvis].AddToTranslation(Local[0].InverseTransformVector(FVector(0.,0.,Lift)));
                }
                else Local[F].AddToTranslation(Rest[K].InverseTransformVector(
                    B.UnrotateVector(FVector(0.,0.,Delta-Lift))));
            }
            Rotate(TEXT("spine_01"),FRotator(0.,0.,-10.));
            WLGRangerPose::Set(Mesh.Get(),WLGRangerPose::EPosture::Home);
        }

        void Wave(double Clock,double T,bool Keeper)
        {
            if (!Mesh.IsValid()) return;
            const double Local=T-(Keeper ? .78 : .12);
            const double Lift=FMath::SmoothStep(.2,1.08,Local)*(1.-FMath::SmoothStep(4.23,5.08,Local));
            const double Beat=FMath::Sin((Keeper ? 5.2 : 6.7)*Local);
            const double Nod=FMath::SmoothStep(1.05,1.36,Local)-FMath::SmoothStep(1.36,1.8,Local);
            Rotate(TEXT("spine_03"),FRotator(1.8*Lift*Beat,0.,1.15*FMath::Sin(2.4*Clock)));
            Rotate(TEXT("head"),FRotator(-5.*Lift,4.*FMath::Sin(1.7*Clock),6.*Nod+1.4*Beat*Lift));
            // The ranger greets Denis with a nod. Re-aiming his left
            // arm here would restore the sitting pose when Lift reaches zero.
            if (Keeper) { Mesh->MarkRefreshTransformDirty(); return; }
            // Juice holds the wand on his right and waves with his free hand.
            const FQuat Upper=Aim(TEXT("upperarm_l"),TEXT("lowerarm_l"),{.88,.55,-.06},
                FQuat::Identity,Lift);
            const FQuat Lower=Aim(TEXT("lowerarm_l"),TEXT("hand_l"),{-.13+.31*Beat,.29,1.},Upper,Lift);
            Aim(TEXT("hand_l"),TEXT("middle_01_l"),{-.09+.59*Beat,.16,1.},Lower,Lift);
            Mesh->MarkRefreshTransformDirty();
        }
    };

    static constexpr int32 Count=FWLGWhiteout::Count;
    FFigure Irina,Juice,Ranger;
    FWLGDuckFriend Bird;
    TWeakObjectPtr<AActor> Stage,Visitors;
    TWeakObjectPtr<UMeshComponent> Guests[Count];
    FTransform Departure[Count];
    WLGContact::FStream Avoid[Count];
    double LastClock=0.;
    bool Visible=false;

    static AActor* Root(UWorld* W,FVector Floor)
    {
        FActorSpawnParameters S;
        S.ObjectFlags|=RF_Transient;
        AActor* A=W->SpawnActor<AActor>(S);
        if (!A) return nullptr;
        auto* C=NewObject<USceneComponent>(A,NAME_None,RF_Transient);
        A->SetRootComponent(C);
        C->SetMobility(EComponentMobility::Movable);
        C->SetWorldLocation(Floor);
        C->RegisterComponent();
        A->Tags.Add(TEXT("WLG_Homecoming"));
        return A;
    }

    static void Fill(AActor* A,FVector At,float Cd,float Span,FLinearColor Color)
    {
        auto* L=NewObject<UPointLightComponent>(A,NAME_None,RF_Transient);
        L->SetupAttachment(A->GetRootComponent());
        L->SetMobility(EComponentMobility::Movable);
        L->SetRelativeLocation(At);
        L->SetIntensityUnits(ELightUnits::Candelas);
        L->SetIntensity(Cd);
        L->SetLightColor(Color);
        L->SetSourceRadius(34.f);
        L->SetAttenuationRadius(Span);
        L->SetCastShadows(false);
        L->RegisterComponent();
    }

    template<class T> T* Part(AActor* Owner=nullptr)
    {
        if (!Owner) Owner=Visitors.Get();
        auto* C=NewObject<T>(Owner,NAME_None,RF_Transient);
        C->SetupAttachment(Owner->GetRootComponent());
        C->SetMobility(EComponentMobility::Movable);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetGenerateOverlapEvents(false);
        C->SetCanEverAffectNavigation(false);
        C->SetCastShadow(false);
        C->SetVisibleInRayTracing(false);
        Owner->AddInstanceComponent(C);
        return C;
    }

    void MakeGuests()
    {
        auto* Gold=LoadObject<UStaticMesh>(nullptr,
            TEXT("/Game/WLG_Story/Props/EmberGold/SM_WLG_EmberGold/StaticMeshes/SM_WLG_EmberGold.SM_WLG_EmberGold"));
        auto* Violet=LoadObject<UStaticMesh>(nullptr,
            TEXT("/Game/WLG_Story/Props/EmberViolet/SM_WLG_EmberViolet/StaticMeshes/SM_WLG_EmberViolet.SM_WLG_EmberViolet"));
        auto* Body=Cast<USkeletalMesh>(FWLGSwarm::Chatter(TEXT("EmberGold")).TryLoad());
        auto* Wave=Cast<UAnimSequence>(FWLGSwarm::Chatter(TEXT("EmberGold"),TEXT("Gesture")).TryLoad());
        for (int32 I=0;I<Count;++I)
        {
            if (I%3==0 && Body && Wave && Wave->GetPlayLength()>0.f)
            {
                auto* C=Part<USkeletalMeshComponent>(Stage.Get());
                C->SetVisibility(false);
                C->SetSkinnedAssetAndUpdate(Body);
                C->RegisterComponent();
                C->PlayAnimation(Wave,true);
                C->SetPlayRate(.79f+.046f*(I%8));
                C->SetPosition(FMath::Fmod(.19f*I,Wave->GetPlayLength()),false);
                Guests[I]=C;
            }
            else
            {
                auto* C=Part<UStaticMeshComponent>(Stage.Get());
                C->SetVisibility(false);
                C->SetStaticMesh(FWLGWhiteout::VioletGuest(I) && Violet ? Violet : Gold);
                C->RegisterComponent();
                Guests[I]=C;
            }
        }
    }

    void Mingle(double Talk,double Clock,APawn* Pawn)
    {
        const double T=FMath::Max(0.,Talk-8.91);
        const double Dt=Clock-LastClock;
        LastClock=Clock;
        const FVector Player=Pawn->GetActorLocation()-Floor();
        // Independent, seeded loops leave breathing room around the faces.
        // The larger gestures answer the duck in a loose ripple, then fade
        // back into the idle motion. The actual cargo stays on the FT95.
        for (int32 I=0;I<Count;++I)
        {
            UMeshComponent* C=Guests[I].Get();
            if (!C) continue;
            double Scale;
            const FVector Wait=FWLGWhiteout::Hall(I,-1.,Clock,Player,Scale);
            if (Scale<=0.) continue;
            const double Join=FMath::SmoothStep(6.45,9.78,Talk-.029*I);
            const double Seed=I*2.399963;
            const double A=Clock*(.49+.036*((I*7)%11))+Seed;
            const double B=Clock*(1.17+.083*((I*3)%7))+Seed*1.76;
            const double Phase=T-.16*((I*5)%9);
            const double Lift=FMath::SmoothStep(.18,1.34,Phase)-FMath::SmoothStep(1.34,3.54,Phase);
            const double Rise=12.*FMath::Sin(B)+5.*FMath::Cos(1.39*A)+Lift*(12.+5.*FMath::Cos(Seed));
            FVector P;
            if (I<13)
            {
                // A few linger above the sofa, others dart past the island.
                const double Side=I%2 ? -1. : 1.;
                P={91.+29.*FMath::Sin(Seed)+24.*FMath::Cos(A),
                   -40.+Side*(122.+17.*FMath::Cos(Seed)+19.*FMath::Sin(A)+6.*FMath::Cos(B)),
                   116.+double((I*31)%66)+Rise};
            }
            else if (I<18)
            {
                // The high row can cross behind the tips of the hats.
                P={19.+21.*FMath::Cos(A),-44.+78.*FMath::Sin(A*.78)+17.*FMath::Cos(B),211.+Rise};
            }
            else
            {
                // At the front, leave the little bird and both feet clear.
                P={118.+27.*FMath::Sin(A)+13.*FMath::Cos(Seed),
                   -74.+28.*FMath::Cos(A*.94)+9.*FMath::Sin(B),
                   44.+double((I*17)%47)+Rise};
            }
            const double Size=(I%3==0 ? 4.9 : 3.8)+.61*FMath::Cos(Seed);
            const FRotator R(7.*FMath::Cos(B),-12.+28.*FMath::Cos(A)+13.*FMath::Sin(B),
                              13.*FMath::Sin(B)+8.*Lift);
            if (Join>0.)
            {
                P=Avoid[I].Divert(P,Player,Pawn->GetVelocity(),Pawn->GetActorRightVector(),Dt,I,Dt>.2);
                // Bend around the end of the partition and above the sofa.
                const FVector Corner(96.+23.*FMath::Cos(Seed),256.+9.*FMath::Sin(Seed),205.);
                const FVector From=FMath::Lerp(Wait,Corner,FMath::SmoothStep(0.,.28,Join));
                P=FMath::Lerp(From,P,FMath::SmoothStep(.18,1.,Join))+
                    FVector(0.,0.,42.*FMath::Sin(UE_DOUBLE_PI*Join));
            }
            else P=Wait;
            C->SetRelativeTransform(FTransform(R,P,FVector(Size*Scale)));
            if (!C->IsVisible()) C->SetVisibility(true);
        }
    }

#include "WLGTea.h"
#include "WLGPets.h"
#include "WLGLastLook.h"

    TWeakObjectPtr<AActor> Pet;
    FTransform Basket=FTransform::Identity;
    bool Night=false, Warming=false;

    void Gesture(const TCHAR* Name)
    {
        auto* Clip=Cast<UAnimSequence>(FWLGSwarm::Chatter(TEXT("EmberGold"),Name).TryLoad());
        if (!Clip || Clip->GetPlayLength()<=0.) return;
        for (int I=0;I<Count;++I)
            if (auto* C=Cast<USkeletalMeshComponent>(Guests[I].Get()))
            {
                C->PlayAnimation(Clip,true);
                C->SetPlayRate(.86f+.037f*(I%7));
                C->SetPosition(FMath::Fmod(.27f*I,Clip->GetPlayLength()),false);
            }
    }

    void Hearth(double T)
    {
        if (!Warming)
        {
            // The camera cut must not teleport the guests to the stove.
            for (int I=0;I<Count;++I)
                if (auto* C=Guests[I].Get()) Departure[I]=C->GetRelativeTransform();
            Warming=true;
            // Both palms out, with the wings continuing to beat.
            Gesture(TEXT("Tow"));
            Fill(Visitors.Get(),{386.,-257.,78.},1.6f,118.f,{1.f,.46f,.19f});
        }
        // Keep the fire visible between two clusters. The guides from
        // the storm have their own higher orbit above the cat.
        for (int I=0;I<Count;++I)
        {
            auto* C=Guests[I].Get();
            if (!C) continue;
            const int Id=I%3==0 ? I/3 : 8+I-I/3-1;
            const int Row=Id/8, Seat=(Id/2)%4;
            const double Side=I%2 ? 1. : -1., Seed=I*2.399963;
            const double A=Seed+T*(1.34+.055*(I%7));
            const double Reach=FMath::Cos(A*.65);
            const FVector P(395.-10.*Row+3.*Seat+3.*Reach,
                -235.+Side*(17.+15.*Seat+4.*FMath::Cos(A)+4.*Row+31.*Wood.Space()),
                (Row==0 ? 72. : Row==1 ? 58. : 97.)+6.*FMath::Sin(Seed)+3.6*FMath::Sin(A));
            const FRotator R(4.*Reach-3.*Row,-Side*(26.+13.*Seat+9.*FMath::Sin(A*.62)),6.*FMath::Sin(A));
            const FTransform Goal(R,P,FVector((Row==0 ? 6.7 : 4.1)+.57*FMath::Cos(Seed)));
            const double U=FMath::SmoothStep(0.,3.59,T-.036*I);
            FTransform Flight;
            Flight.Blend(Departure[I],Goal,U);
            Flight.AddToTranslation(FVector(0.,0.,112.*FMath::Sin(UE_DOUBLE_PI*U)));
            C->SetRelativeTransform(Flight);
        }
    }

    bool Midnight()
    {
        auto* Plane=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Plane.Plane"));
        auto* Ink=LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Engine/EngineMaterials/Widget3DPassThrough_Opaque_OneSided.Widget3DPassThrough_Opaque_OneSided"));
        if (!Plane || !Ink) return false;
        auto* Sky=Part<UStaticMeshComponent>();
        auto* M=UMaterialInstanceDynamic::Create(Ink,Sky);
        if (!M) return false;
        M->SetVectorParameterValue(TEXT("TintColorAndOpacity"),FLinearColor::Black);
        Sky->SetStaticMesh(Plane);
        Sky->SetMaterial(0,M);
        Sky->SetRelativeTransform(FTransform(FRotator(90.,0.,0.),Theatre()+FVector(395.,0.,0.),FVector(25.)));
        Sky->RegisterComponent();
        Fill(Visitors.Get(),Theatre()+FVector(74.,-100.,96.),36.f,410.f,{1.f,.72f,.42f});
        Fill(Visitors.Get(),Theatre()+FVector(89.,120.,15.),32.f,420.f,{.67f,.54f,1.f});
        return true;
    }

public:
    FWLGFirewood Wood;
    static FVector Theatre() { return FVector(0.,0.,-960.); }
    void Evening(double T,AActor* Cat)
    {
        if (!Stage.IsValid() || !Visitors.IsValid()) return;
        if (IsValid(Cat) && !Pet.IsValid()) { Pet=Cat; Basket=Cat->GetActorTransform(); }
        Tea(T);
        PetAnimals(T,Cat);
        LastLook(T);
        Hearth(T);
        Wood.Carry(T,Visitors.Get(),Guests);
    }

    bool Fly(double T,double Aspect)
    {
        if (!Visitors.IsValid()) return false;
        if (Warming)
        {
            Warming=false;
            Gesture(TEXT("Gesture"));
            Night=Midnight();
        }
        if (!Night) return false;
        // Orbit the message in screen space, using the same waving meshes
        // that just gathered at the fire. Scale depth and size together.
        for (int I=0;I<Count;++I)
        {
            auto* C=Guests[I].Get();
            if (!C) continue;
            const double Seed=I*2.39996, Wave=1.86*T+Seed;
            const double A=I*(2.*UE_DOUBLE_PI/Count)+.166*T+.078*FMath::Sin(Wave*.39);
            const double R=.834+.070*FMath::Sin(Wave*.7)+.042*FMath::Cos(Seed);
            const double X=211.+48.*FMath::Sin(A*2.+Seed);
            const double Y=R*FMath::Cos(A), Z=R*FMath::Sin(A);
            const double Scale=1./FMath::Pow(FMath::Pow(Y,6.)+FMath::Pow(Z,6.),1./6.)*R;
            const FVector P=Theatre()+FVector(X,X*Y*Scale,X*Z*Scale/Aspect);
            const FRotator Rot(9.*FMath::Cos(Wave),180.+39.*FMath::Sin(A)+14.*FMath::Cos(Wave),15.*FMath::Sin(Wave));
            C->SetRelativeTransform(FTransform(Rot,P,FVector((5.95+2.06*FMath::Cos(Seed))*X/(120.*Aspect))));
        }
        return true;
    }

    static FVector Floor() { return FVector(0.,0.,-6000.); }
    static FVector Host() { return FVector(362.,-92.,0.); }

    void Reset()
    {
        if (Pet.IsValid() && Pet->GetWorld() && !Pet->GetWorld()->bIsTearingDown) Pet->SetActorTransform(Basket);
        Bird.Reset();
        for (auto A : {Stage,Visitors})
            if (A.IsValid() && A->GetWorld() && !A->GetWorld()->bIsTearingDown) A->Destroy();
        *this=FWLGHomeGuests{};
    }

    void Build(APawn* Pawn)
    {
        auto* W=Pawn->GetWorld();
        Stage=Root(W,Floor());
        Visitors=Root(W,Floor());
        if (!Stage.IsValid() || !Visitors.IsValid()) return;
        const bool HostReady=Irina.Build(Stage.Get(),TEXT("Irina"),Host(),24.);
        if (HostReady) WLGContact::Box(Stage->GetRootComponent(),Host()+FVector(0,0,84),{21,22,84});
        Fill(Stage.Get(),{304.,17.,186.},10.f,260.f,{1.f,.72f,.55f});
        // Load during the threshold whiteout, reveal only on Ira's glance.
        Visitors->SetActorHiddenInGame(true);
        const bool Wizard=Juice.Build(Visitors.Get(),TEXT("Juice"),{16.,13.,0.},-98.);
        const bool Keeper=Ranger.Build(Visitors.Get(),TEXT("Ranger"),{12.,-101.,0.},-79.);
        Ranger.Stand();
        Fill(Visitors.Get(),{162.,-13.,195.},18.f,356.f,{1.f,.72f,.48f});
        Fill(Visitors.Get(),{-41.,-49.,178.},11.f,248.f,{.54f,.34f,1.f});
        Fill(Visitors.Get(),{138.,-91.,69.},3.f,185.f,{1.f,.54f,.17f});
        MakeGuests();
        UE_LOG(LogTemp,Display,TEXT("WLG_HOME ready Irina=%d Juice=%d Ranger=%d guests=%d"),
            int32(HostReady),int32(Wizard),int32(Keeper),Count);
    }

    void Tick(APawn* Pawn,double Clock,double T,double Fire)
    {
        if (Irina.Mesh.IsValid())
        {
            const double Look=FMath::SmoothStep(5.79,6.51,T);
            const double Wonder=FMath::SmoothStep(6.11,6.79,T)-FMath::SmoothStep(7.81,8.35,T);
            const double Nod=FMath::SmoothStep(2.32,2.67,T)-FMath::SmoothStep(2.67,3.06,T);
            const double Speak=FMath::SmoothStep(6.19,6.34,T)*(1.-FMath::SmoothStep(7.55,7.77,T));
            const double Breathe=FMath::Sin(Clock*2.65);
            Irina.Rotate(TEXT("spine_03"),FRotator(0.,8.*Look,.91*Breathe));
            Irina.Rotate(TEXT("head"),FRotator(6.*Wonder,36.*Look+2.*Breathe,
                8.*Nod-3.*Wonder+1.2*FMath::Sin(Clock*2.1)));
            Irina.Rotate(TEXT("jaw"),FRotator(0.,0.,Speak*(4.+2.45*FMath::Sin(T*22.)+1.6*FMath::Cos(T*31.))));
            Irina.Rotate(TEXT("lowerarm_l"),FRotator(0.,5.*Wonder,-31.*Wonder));
            Irina.Rotate(TEXT("hand_l"),FRotator(0.,-16.*Wonder,-9.*Wonder));
            Irina.Mesh->MarkRefreshTransformDirty();
        }
        if (!Visitors.IsValid()) return;
        // Portal preview builds hidden wings. Only an actual entry ticks them.
        if (Fire>=0.) Hearth(Fire);
        else Mingle(T,Clock,Pawn);
        if (T<6.45) return;
        const FVector At=Floor()+FVector(109.,15.,0.);
        if (!Visible)
        {
            Visitors->SetActorHiddenInGame(false);
            if (Juice.Mesh.IsValid()) WLGContact::Box(Visitors->GetRootComponent(),{16,13,87},{22,23,87});
            if (Ranger.Mesh.IsValid()) WLGContact::Box(Visitors->GetRootComponent(),{12,-101,87},{25,23,87});
            Bird.Begin(Pawn,At,At);
            Visible=true;
            UE_LOG(LogTemp,Display,TEXT("WLG_HOME visitors duck=%d"),int32(Bird.Visible()));
        }
        const double Greet=FMath::Max(0.,T-8.91);
        Juice.Wave(Clock,Greet,false);
        Ranger.Wave(Clock,Greet,true);
        Bird.Welcome(At,Greet);
    }
};
