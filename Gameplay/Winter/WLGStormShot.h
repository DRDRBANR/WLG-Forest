#pragma once
#include "WLGRecordings.h"

#include "WLGFoley.h"
#include "WLGStormWalker.h"
#include "WLGStormMusic.h"
#include "WLGStream.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/PointLightComponent.h"
#include "Engine/StaticMesh.h"
#include "Math/Float16.h"
#include "StaticMeshResources.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "ProceduralMeshComponent.h"

// An insulated courier with six individually turning wheels. All painted
// pieces, lights and markings ride on a single rigid shell. +X is its nose.
class FWLGStormRover
{
    TWeakObjectPtr<UProceduralMeshComponent> Chassis;
    TWeakObjectPtr<UProceduralMeshComponent> Wheels[6];
    struct FRing { double Z, X, Y, Radius; };
    struct FPaint
    {
        TArray<FVector> P,N;
        TArray<FProcMeshTangent> Tangent;
        TArray<FVector2D> UV;
        TArray<int32> Tri;

        void Shell(FVector At, std::initializer_list<FRing> Rings, FQuat Q=FQuat::Identity)
        {
            constexpr int32 Corner=8, Row=4*Corner;
            const FRing* R=Rings.begin();
            const int32 Count=int32(Rings.size());
            for (int32 I=0; I<Count; ++I)
            {
                for (int32 J=0; J<Row; ++J)
                {
                    const int32 K=J/Corner;
                    const double A=.5*UE_DOUBLE_PI*(K+double(J%Corner)/(Corner-1));
                    const double C=FMath::Cos(A), S=FMath::Sin(A);
                    auto Point=[&](const FRing& B)
                    {
                        const double Radius=FMath::Min3(B.Radius,B.X,B.Y);
                        return FVector((K==0 || K==3 ? 1. : -1.)*(B.X-Radius)+C*Radius,
                                       (K<2 ? 1. : -1.)*(B.Y-Radius)+S*Radius,B.Z);
                    };
                    const FVector Along=Point(R[FMath::Min(I+1,Count-1)])-Point(R[FMath::Max(I-1,0)]);
                    const FVector Across(-S,C,0.);
                    const int32 V=P.Add(At+Q.RotateVector(Point(R[I])));
                    N.Add(Q.RotateVector(FVector::CrossProduct(Across,Along).GetSafeNormal()));
                    Tangent.Emplace(Q.RotateVector(Across),false);
                    UV.Emplace(double(J)/Row,double(I)/(Count-1));
                    if (I+1<Count)
                    {
                        const int32 Next=V+(J==Row-1 ? 1-Row : 1);
                        Tri.Append({V,V+Row,Next,Next,V+Row,Next+Row});
                    }
                }
            }
        }

        void Block(FVector At,FVector Size,double Round,FQuat Q=FQuat::Identity)
        {
            const double H=Size.Z*.5, X=Size.X*.5, Y=Size.Y*.5;
            const double R=FMath::Min3(Round,X,Y);
            const double B=FMath::Min(R*.4,H*.45);
            Shell(At,{{-H,.01,.01,.01},{-H,X-B,Y-B,R-B},{-H+B,X,Y,R},
                {H-B,X,Y,R},{H,X-B,Y-B,R-B},{H,.01,.01,.01}},Q);
        }

        void Finish(UProceduralMeshComponent* C,int32 Index,const TCHAR* Color)
        {
            const FString Path=FString::Printf(
                TEXT("/Game/WLG_Story/Props/FT95_Edit/SM_WLG_FT95_Edit/Materials/M_%s.M_%s"),Color,Color);
            if (auto* Mat=LoadObject<UMaterialInterface>(nullptr,*Path)) C->SetMaterial(Index,Mat);
            C->CreateMeshSection(Index,P,Tri,N,UV,{},Tangent,false);
        }
    };

public:
    void Build(AActor* Owner)
    {
        auto Part=[Owner](USceneComponent* Parent)
        {
            auto* C=NewObject<UProceduralMeshComponent>(Owner,NAME_None,RF_Transient);
            C->SetupAttachment(Parent);
            C->SetMobility(EComponentMobility::Movable);
            C->SetCanEverAffectNavigation(false);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetGenerateOverlapEvents(false);
            C->SetVisibleInRayTracing(false);
            Owner->AddInstanceComponent(C);
            return C;
        };
        auto* Car=Part(Owner->GetRootComponent());
        Car->ComponentTags.Add(TEXT("WLG_FoodRover"));
        Chassis=Car;
        FPaint Cream, Ink, Red, Amber;
        Ink.Block({0.,0.,16.},{75.,39.,13.},7.);
        Ink.Block({0.,0.,24.},{82.,52.,5.},9.);
        Cream.Shell(FVector::ZeroVector,{{25.,37.,22.,7.},{27.,40.,25.,8.},{48.,40.,25.,8.},
            {52.,39.,24.,8.},{54.,36.,21.,7.},{54.,.01,.01,.01}});
        Red.Block({0.,0.,27.5},{81.,51.,3.},9.);
        Ink.Block({0.,0.,51.},{80.,49.,2.8},9.);
        Cream.Block({0.,0.,55.},{79.,48.,6.},9.);
        Ink.Block({9.,0.,59.},{17.,17.,5.},8.);
        Amber.Block({9.,0.,61.6},{14.,14.,1.4},7.);
        Ink.Block({9.,0.,63.1},{15.,15.,2.},7.5);
        Ink.Block({-30.,-13.,71.},{1.4,1.4,30.},.68);
        Red.Block({-30.,-13.,60.},{5.,5.,6.},2.4);
        Amber.Block({-30.,-13.,86.},{3.7,3.7,5.},1.7);
        const FQuat Face(FVector::RightVector,.5*UE_DOUBLE_PI);
        Ink.Block({40.,0.,39.},{15.,35.,4.8},6.,Face);
        for (double Sign : {-1.,1.})
        {
            Amber.Block({42.4,Sign*9.,40.},{7.4,3.1,.8},1.4,Face);
            Amber.Block({41.,Sign*13.,25.},{2.,8.,1.1},1.,Face);
            Red.Block({-40.,Sign*14.,37.},{9.,4.,2.},1.8,Face);
            // Screen-printed soup bowl with rising steam and an ЕДА wordmark.
            const FVector Normal(0.,Sign,0.);
            Red.Block({0.,Sign*25.,39.3},{54.,17.,1.},7.6,FRotationMatrix::MakeFromZ(Normal).ToQuat());
            auto Bar=[&](double X1,double Z1,double X2,double Z2,double W)
            {
                const FVector Start(Sign*X1,Sign*25.55,39.3+Z1);
                const FVector Delta(Sign*(X2-X1),0.,Z2-Z1);
                Cream.Block(Start+Delta*.5,{Delta.Size()+.3,W,.32},.16,
                            FRotationMatrix::MakeFromXZ(Delta,Normal).ToQuat());
            };
            Bar(-22.,.2,-9.,.2,1.2);
            Bar(-20.9,-1.7,-10.1,-1.7,2.4);
            Bar(-19.,-3.4,-12.,-3.4,1.7);
            for (double X : {-19.,-15.5,-12.}) Bar(X-.6,2.,X+.3,5.,1.);
            Bar(-5.,-4.4,-5.,4.6,1.8);
            for (double Z : {-3.8,.1,3.9}) Bar(-5.4,Z,.7,Z,1.6);
            Bar(2.4,-3.6,10.5,-3.6,1.6);
            Bar(3.5,-3.7,5.1,4.,1.6);
            Bar(4.7,3.9,9.3,3.9,1.6);
            Bar(9.,4.,9.,-4.,1.7);
            for (double X : {2.8,10.2}) Bar(X,-3.6,X,-5.7,1.4);
            Bar(12.7,-4.3,16.,4.4,1.8);
            Bar(19.9,-4.3,16.7,4.4,1.8);
            Bar(14.,-1.6,18.7,-1.6,1.5);
        }
        Ink.Finish(Car,0,TEXT("Graphite"));
        Cream.Finish(Car,1,TEXT("Ivory"));
        Red.Finish(Car,2,TEXT("Enamel"));
        Amber.Finish(Car,3,TEXT("Amber"));
        Car->RegisterComponent();
        FPaint Rubber, Hub, Cap;
        Rubber.Block(FVector::ZeroVector, {22.,22.,8.4},10.8);
        for (int32 K=0; K<20; ++K)
        {
            const FQuat Q(FVector::UpVector,2.*UE_DOUBLE_PI*K/20.);
            Rubber.Block(Q.RotateVector(FVector(10.9,0.,0.)),{1.25,1.8,6.1},.3,Q);
        }
        Hub.Block(FVector::ZeroVector, {14.,14.,9.2},6.9);
        Cap.Block(FVector::ZeroVector, {7.,7.,9.8},3.4);
        for (int32 I=0; I<6; ++I)
        {
            auto* Wheel=Part(Car);
            Wheel->SetRelativeLocation({(I%3-1)*25.,I<3 ? 24. : -24.,11.1});
            Rubber.Finish(Wheel,0,TEXT("Grip"));
            Hub.Finish(Wheel,1,TEXT("Ivory"));
            Cap.Finish(Wheel,2,TEXT("Enamel"));
            Wheel->RegisterComponent();
            Wheels[I]=Wheel;
        }
        auto* Lamp=NewObject<UPointLightComponent>(Owner,NAME_None,RF_Transient);
        Lamp->SetupAttachment(Car);
        Lamp->SetRelativeLocation({54.,0.,29.});
        Lamp->SetMobility(EComponentMobility::Movable);
        Lamp->SetCastShadows(false);
        Lamp->SetIntensityUnits(ELightUnits::Candelas);
        Lamp->SetLightColor(FLinearColor(1.f,.72f,.42f));
        Lamp->SetAttenuationRadius(154.f);
        Lamp->SetIntensity(1.6f);
        Lamp->RegisterComponent();
    }

    void Drive(FVector P,double Run,double Pitch,double Roll)
    {
        if (auto* C=Chassis.Get())
            C->SetWorldLocationAndRotation(P,FRotator(Pitch+.7*FMath::Sin(Run*.13),90.,Roll+.6*FMath::Sin(Run*.19)));
        const FQuat Turn=FQuat(FVector::RightVector,Run/11.5)*FQuat(FVector::ForwardVector,UE_DOUBLE_PI*.5);
        for (auto& Ref : Wheels) if (auto* W=Ref.Get()) W->SetRelativeRotation(Turn);
    }
};

// LS_Lost and LS_Radio play in place. The same capsule is returned to the
// player on the far side of the tracks, looking along the as-yet unlit path.
class FWLGStormShot
{
    TWeakObjectPtr<APlayerController> Controller;
    TWeakObjectPtr<APawn> Walker;
    TWeakObjectPtr<ACameraActor> Camera;
    TWeakObjectPtr<AActor> Set;
    TWeakObjectPtr<UPoseableMeshComponent> Coat;
    TWeakObjectPtr<UStaticMeshComponent> Radio;
    TWeakObjectPtr<UPointLightComponent> Fill;
    FWLGStormRover Rover;
    FWLGFoley Sound,RadioVoice;
    bool Answered=false;
    EMovementMode PriorMode=MOVE_Walking;
    uint8 PriorCustom=0;
    // The NVIDIA host constructs Winter before /Script/Engine is registered.
    // FMinimalViewInfo initializes reflected post-process settings, so only
    // construct it at the start of the shot, once the world exists.
    struct FStartView
    {
        FVector Location=FVector::ZeroVector;
        FRotator Rotation=FRotator::ZeroRotator;
        float FOV=90.f;
    } From;
    FVector Ground=FVector::ZeroVector;
    bool Tracking=false;
    double T=0.;
    bool Started=false, Cinematic=false;
    static constexpr double Hiss=9.35, End=13.6;

    FVector Snow(double X,double Y) const
    {
        FVector P=Ground+FVector(X,Y,0.);
        const FVector Up(0.,0.,170.);
        FHitResult Hit;
        if (Walker->GetWorld()->LineTraceSingleByChannel(Hit,P+Up,P-Up,ECC_Visibility,
            FCollisionQueryParams(SCENE_QUERY_STAT(WLGStormPath),false,Walker.Get())) &&
            Hit.ImpactNormal.Z>.62) P.Z=Hit.ImpactPoint.Z;
        return P;
    }

    // Long wind ridges with a steep lee face and a spread-out tail.
    // The strips leave a clear crossing at X=405 and a footpath along Y=0.
    static double DriftHeight(double X,double Y)
    {
        const double D=FMath::Abs(Y);
        const double Bend=22.*FMath::Sin(.013*X)+9.*FMath::Sin(.029*X+.8);
        auto Ridge=[](double Offset,double Lee,double Tail)
        {
            return 1.-FMath::SmoothStep(0.,Offset<0. ? Lee : Tail,FMath::Abs(Offset));
        };
        double H;
        if (Y<0.)
            H=(25.+11.*FMath::Sin(.012*X+.8))*Ridge(D-237.-Bend-.14*X,103.,176.)+
              15.*Ridge(D-352.+.3*Bend+.12*X,91.,148.)*Ridge(X+140.,195.,260.);
        else
            H=(19.+8.*FMath::Cos(.011*X+1.))*Ridge(D-274.+.72*Bend+.19*X,116.,165.)+
              11.*Ridge(D-187.+.08*X,67.,104.)*Ridge(X-76.,227.,193.);
        const double Ends=FMath::SmoothStep(-400.,-244.,X)*(1.-FMath::SmoothStep(148.,300.,X));
        const double Rim=FMath::SmoothStep(100.,177.,D)*(1.-FMath::SmoothStep(399.,500.,D));
        return H*Ends*Rim-1.2;
    }

    void BuildBanks(AActor* Owner)
    {
        // Sample only the terrain, once, before spawning the courier. Never
        // project onto a branch or reuse the mitten prop with its round base.
        const FVector Up(0.,0.,190.);
        const FCollisionQueryParams Query(SCENE_QUERY_STAT(WLGStormBank),true,Walker.Get());
        FHitResult Hit;
        if (!Owner->GetWorld()->LineTraceSingleByChannel(Hit,Ground+Up,Ground-Up,ECC_Visibility,Query)) return;
        auto* Floor=Cast<UStaticMeshComponent>(Hit.GetComponent());
        if (!Floor || !Floor->GetStaticMesh() ||
            (!Floor->ComponentHasTag(TEXT("WLG_SnowGround")) &&
             Floor->GetStaticMesh()->GetFName()!=TEXT("Land_Story"))) return;
        auto* Powder=Floor->GetMaterial(0);
        if (!Powder) return;
        bool HalfUV=false;
        if (const auto* Render=Floor->GetStaticMesh()->GetRenderData(); Render && !Render->LODResources.IsEmpty())
            HalfUV=!Render->LODResources[0].VertexBuffers.StaticMeshVertexBuffer.GetUseFullPrecisionUVs();
        auto Stored=[HalfUV](double Coord,double Span)
        {
            const float V=float(.5+Coord/Span);
            return HalfUV ? double(float(FFloat16(V))) : double(V);
        };
        const FVector Base(100.*FMath::RoundToDouble(Ground.X*.01),
                           100.*FMath::RoundToDouble(Ground.Y*.01),Ground.Z);
        constexpr int32 Sub=8, W=7*Sub+1, H=4*Sub+1;
        TArray<FVector> P,N;
        TArray<FVector2D> UV;
        TArray<FProcMeshTangent> Tangent;
        TArray<int32> Faces;
        P.Reserve(2*W*H); UV.Reserve(2*W*H);
        Faces.Reserve(12*(W-1)*(H-1));
        for (int32 South : {-500,100})
        {
            double Z[5][8];
            for (int32 J=0;J<5;++J)
            for (int32 I=0;I<8;++I)
            {
                const FVector At=Base+FVector(-400.+100.*I,South+100.*J,0.);
                FHitResult Land;
                // Retry just inside the triangle if the trace misses a shared vertex.
                const FVector Bias(.12,.08,0.);
                if (!Floor->LineTraceComponent(Land,At+Up,At-Up,Query) &&
                    !Floor->LineTraceComponent(Land,At+Bias+Up,At+Bias-Up,Query)) return;
                Z[J][I]=Land.ImpactPoint.Z-Base.Z;
            }
            // Follow the same one-metre triangles and powder UVs as
            // Land_Story. The outer row ends below the snow on all sides.
            for (int32 J=0;J<H;++J)
            for (int32 I=0;I<W;++I)
            {
                const int32 A=FMath::Min(I/Sub,6),B=FMath::Min(J/Sub,3);
                const double U=double(I)/Sub-A,V=double(J)/Sub-B;
                const double X=-400.+100.*I/Sub,Y=South+100.*J/Sub;
                const double Bed=U+V<=1. ?
                    Z[B][A]*(1.-U-V)+Z[B][A+1]*U+Z[B+1][A]*V :
                    Z[B+1][A+1]*(U+V-1.)+Z[B][A+1]*(1.-V)+Z[B+1][A]*(1.-U);
                const int32 K=P.Emplace(X,Y,Bed+DriftHeight(X,Y));
                const double X0=Base.X-400.+100.*A,Y0=Base.Y+South+100.*B;
                UV.Emplace(FMath::Lerp(Stored(X0,38400.),Stored(X0+100.,38400.),U),
                           FMath::Lerp(Stored(Y0,32000.),Stored(Y0+100.,32000.),V));
                if (I && J) Faces.Append({K-W-1,K-1,K-W,K-W,K-1,K});
            }
        }
        N.Reserve(P.Num()); Tangent.Reserve(P.Num());
        for (int32 K=0;K<P.Num();++K)
        {
            const int32 I=K%W,J=(K/W)%H;
            const FVector X=P[K+int32(I<W-1)]-P[K-int32(I>0)];
            const FVector Y=P[J<H-1 ? K+W : K]-P[J>0 ? K-W : K];
            N.Add(FVector::CrossProduct(X,Y).GetSafeNormal());
            Tangent.Emplace(X.GetSafeNormal(),false);
        }
        auto* Banks=NewObject<UProceduralMeshComponent>(Owner,NAME_None,RF_Transient);
        Banks->SetupAttachment(Owner->GetRootComponent());
        Banks->SetMobility(EComponentMobility::Movable);
        Banks->SetWorldLocation(Base);
        Banks->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Banks->SetGenerateOverlapEvents(false);
        Banks->SetCanEverAffectNavigation(false);
        Banks->SetReceivesDecals(false);
        Banks->SetCastShadow(false);
        Banks->SetMaterial(0,Powder);
        Banks->CreateMeshSection(0,P,Faces,N,UV,{},Tangent,false);
        Owner->AddInstanceComponent(Banks);
        Banks->RegisterComponent();
    }

    void Dress(AActor* Owner)
    {
        auto* Root=NewObject<USceneComponent>(Owner,NAME_None,RF_Transient);
        Owner->SetRootComponent(Root);
        Root->SetMobility(EComponentMobility::Movable);
        Root->RegisterComponent();
        auto Prop=[&](UStaticMesh* Mesh)
        {
            auto* C=NewObject<UStaticMeshComponent>(Owner,NAME_None,RF_Transient);
            C->SetupAttachment(Root);
            C->SetMobility(EComponentMobility::Movable);
            C->SetCanEverAffectNavigation(false);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetGenerateOverlapEvents(false);
            C->SetStaticMesh(Mesh);
            Owner->AddInstanceComponent(C);
            C->RegisterComponent();
            return C;
        };
        BuildBanks(Owner);
        if (auto* Receiver=LoadObject<UStaticMesh>(nullptr,
            TEXT("/Game/WLG_Story/Props/Radio/SM_WLG_Radio/StaticMeshes/SM_WLG_Radio.SM_WLG_Radio")))
        {
            Radio=Prop(Receiver);
            Radio->SetVisibility(false);
        }

        auto* L=NewObject<UPointLightComponent>(Owner,NAME_None,RF_Transient);
        L->SetupAttachment(Root);
        L->SetMobility(EComponentMobility::Movable);
        L->SetLightColor(FLinearColor(.74f,.85f,1.f));
        L->SetIntensityUnits(ELightUnits::Candelas);
        L->SetSourceRadius(42.f);
        L->SetAttenuationRadius(334.f);
        L->SetCastShadows(false);
        L->RegisterComponent();
        Fill=L;
    }

    void Begin(APlayerController* PC,APawn* Pawn,bool Cuts)
    {
        Started=true;
        Walker=Pawn;
        Controller=PC;
        auto* World=Pawn->GetWorld();
        Ground=Pawn->GetActorLocation()-FVector(0.,0.,Pawn->GetSimpleCollisionHalfHeight()+2.15);
        FActorSpawnParameters Params;
        Params.ObjectFlags|=RF_Transient;
        if (Cuts)
        {
            Camera=World->SpawnActor<ACameraActor>(Params);
            Set=World->SpawnActor<AActor>(Params);
            TInlineComponentArray<UPoseableMeshComponent*> Models(Pawn);
            for (auto* C : Models)
                if (auto* Mesh=C->GetSkinnedAsset(); Mesh && Mesh->GetFName()==TEXT("SK_WLG_Player"))
                {
                    Coat=C;
                    break;
                }
            Cinematic=Camera.IsValid() && Set.IsValid() && Coat.IsValid();
        }
        UE_LOG(LogTemp,Display,TEXT("WLG_STORM shot begin cuts=%d body=%d ground=%s"),
            int32(Cinematic),int32(Coat.IsValid()),*Ground.ToString());
        if (!Cinematic)
        {
            // No camera in cuts-off mode. The radio and the objective still play.
            T=Hiss;
            Music.Reset();
            Sound.Radio(World);
            return;
        }
        Camera->GetCameraComponent()->bConstrainAspectRatio=false;
        // The camera manager can still cache the last frame before the
        // opaque gust. Stay on the newly placed capsule from frame one.
        FMinimalViewInfo StartView;
        Pawn->CalcCamera(0.f,StartView);
        From.Location=StartView.Location;
        From.Rotation=StartView.Rotation;
        From.FOV=PC->PlayerCameraManager ? PC->PlayerCameraManager->GetFOVAngle() : StartView.FOV;
        PC->SetIgnoreMoveInput(true);
        PC->SetIgnoreLookInput(true);
        Pawn->ConsumeMovementInputVector();
        if (auto* Character=Cast<ACharacter>(Pawn))
        {
            auto* Move=Character->GetCharacterMovement();
            PriorMode=Move->MovementMode;
            PriorCustom=Move->CustomMovementMode;
            Move->StopMovementImmediately();
            Move->DisableMovement();
        }
        Dress(Set.Get());
    }

    void Lens(FVector Feet,FVector Car)
    {
        auto* PC=Controller.Get();
        // Track the courier in one continuous move. Blend positions and
        // points of interest together so the lens never cuts on a footfall.
        const double Look=FMath::SmoothStep(3.21,4.61,T);
        FVector Eye=Feet+FVector(247.-164.*Look,178.+89.*Look,106.-5.*T);
        FVector Aim=Feet+FVector(29.+79.*Look,-32.*Look,87.-6.*Look);
        double Fov=69.+3.*Look;
        auto Follow=[&](double A,double B,FVector Next,FVector Focus,double Field)
        {
            const double Mix=FMath::SmoothStep(A,B,T);
            Eye=FMath::Lerp(Eye,Next,Mix);
            Aim=FMath::Lerp(Aim,Focus,Mix);
            Fov=FMath::Lerp(Fov,Field,Mix);
        };
        const double Slide=FMath::SmoothStep(4.58,6.87,T);
        Follow(3.68,5.48,Car+FVector(206.,109.-79.*Slide,45.+5.*Slide),
               Car+FVector(-8.,13.-19.*Slide,51.),65.);
        const double Back=FMath::SmoothStep(7.21,9.54,T);
        Follow(6.09,7.88,Feet+FVector(132.+39.*Back,97.-39.*Back,149.-30.*Back),
               Feet+FVector(6.+19.*Back,6.,148.-29.*Back),45.+17.*Back);
        const double Listen=FMath::SmoothStep(Hiss,10.76,T);
        Follow(8.44,10.13,Feet+FVector(107.,-112.+15.*Listen,122.+26.*Listen),
               Feet+FVector(26.,-11.,118.+22.*Listen),54.-5.*Listen);
        FRotator View=(Aim-Eye).Rotation();
        if (T<2.31)
        {
            Eye=FMath::Lerp(From.Location+Feet-Ground,Eye,FMath::SmoothStep(0.,1.98,T));
            View=FQuat::Slerp(From.Rotation.Quaternion(),View.Quaternion(),
                              FMath::SmoothStep(.52,2.31,T)).Rotator();
            Fov=FMath::Lerp(double(From.FOV),Fov,FMath::SmoothStep(0.,2.31,T));
        }
        if (T>11.32)
        {
            FMinimalViewInfo Walk;
            Walker->CalcCamera(0.f,Walk);
            const double U=FMath::SmoothStep(11.53,13.47,T);
            Eye=FMath::Lerp(Eye,Walk.Location,U)+FVector(-52.,-28.,12.)*(4.*U*(1.-U));
            View=FQuat::Slerp(View.Quaternion(),Walk.Rotation.Quaternion(),
                              FMath::SmoothStep(11.32,13.15,T)).Rotator();
            Fov=FMath::Lerp(Fov,double(Walk.FOV),U);
        }
        Camera->SetActorLocationAndRotation(Eye,View);
        Camera->GetCameraComponent()->SetFieldOfView(float(Fov));
        if (!Tracking) { PC->SetViewTarget(Camera.Get()); Tracking=true; }
        if (PC->PlayerCameraManager) PC->PlayerCameraManager->UpdateCamera(0.f);
    }

public:
    bool Speaking() const { return Started && !Answered && T>=Hiss+.41 && T<End-.13; }
    FWLGStormMusic Music;
    void Reset()
    {
        Music.Reset();
        if (Cinematic)
        {
            if (auto* PC=Controller.Get())
            {
                PC->SetIgnoreMoveInput(false);
                PC->SetIgnoreLookInput(false);
                if (PC->GetPawn() && PC->GetViewTarget()==Camera.Get() &&
                    PC->GetWorld() && !PC->GetWorld()->bIsTearingDown)
                {
                    PC->SetViewTarget(PC->GetPawn());
                    if (PC->PlayerCameraManager) PC->PlayerCameraManager->UpdateCamera(0.f);
                }
            }
            if (auto* Character=Cast<ACharacter>(Walker.Get()); Character && Character->GetWorld() &&
                !Character->GetWorld()->bIsTearingDown)
            {
                auto* Move=Character->GetCharacterMovement();
                if (Move->MovementMode==MOVE_None) Move->SetMovementMode(PriorMode,PriorCustom);
            }
        }
        if (auto* C=Camera.Get(); C && C->GetWorld() && !C->GetWorld()->bIsTearingDown) C->Destroy();
        if (auto* A=Set.Get(); A && A->GetWorld() && !A->GetWorld()->bIsTearingDown) A->Destroy();
        Sound.Reset();
        RadioVoice.Reset();
        *this=FWLGStormShot{};
    }

    bool Tick(APlayerController* PC, APawn* Pawn, float Dt, bool Cuts)
    {
        if (!Started) Begin(PC,Pawn,Cuts);
        if (Controller.Get()!=PC || Walker.Get()!=Pawn || (Cinematic && !Camera.IsValid()))
        {
            Reset();
            return true;
        }
        const double Prev=T;
        if (WLGRecordings::Bank().Advance && Speaking())
        {
            Answered=true;
            RadioVoice.Reset();
        }
        T+=FMath::Min(.1,double(Dt));
        Sound.Tick(Dt);
        RadioVoice.Tick(Dt);
        auto* World=Pawn->GetWorld();
        if (Prev<Hiss) Music.Fade(T/(Hiss-.20));
        if (Prev<Hiss && T>=Hiss) Sound.Radio(World);
        if (!Answered && Prev<Hiss+.47 && T>=Hiss+.47 && !WLGRecordings::Say(World,56)) RadioVoice.Question(World);
        if (!Answered && T<End && Prev<Hiss+2.03 && T>=Hiss+2.03 &&
            !WLGRecordings::Bank().Paths.Contains(TEXT("VO_56"))) RadioVoice.Question(World);
        if (Prev<Hiss+3.68 && T>=Hiss+3.68) Sound.Radio(World);
        if (Cinematic)
        {
            const double Steps=FWLGStormWalker::Steps(T);
            const int32 Landing=FMath::FloorToInt(Steps+.00001);
            if (Landing>FMath::FloorToInt(FWLGStormWalker::Steps(Prev)+.00001))
                if (!WLGRecordings::Foot(World,true,false)) Sound.Boot(World,Landing);
            const FVector Feet=Snow(Steps*FWLGStormWalker::Stride,0.);
            PC->SetControlRotation(FRotator(-5.,0.,0.));
            Pawn->SetActorLocationAndRotation(Feet+FVector(0.,0.,Pawn->GetSimpleCollisionHalfHeight()+2.15),
                                              FRotator::ZeroRotator,false);
            const double Run=118.*(T-5.73);
            const FVector Car=Snow(405.,Run);
            const double Slope=(Snow(405.,Run+24.)-Snow(405.,Run-24.)).Rotation().Pitch;
            // The whole courier, including wheels and its headlamp, first
            // exists when the camera starts following the crossing.
            constexpr double Arrival=3.68;
            if (Prev<Arrival && T>=Arrival && Set.IsValid())
            {
                Rover.Build(Set.Get());
                UE_LOG(LogTemp,Display,TEXT("WLG_ROVER reveal t=%.2f"),T);
            }
            if (T>=Arrival)
            {
                // Local right points along -X. Both tyre rows follow the
                // crossfall rather than burying the uphill wheels in snow.
                const double Roll=(Snow(429.,Run)-Snow(381.,Run)).Rotation().Pitch;
                Rover.Drive(Car,Run,Slope,Roll);
            }
            if (auto* L=Fill.Get())
            {
                L->SetWorldLocation(Feet+FVector(113.,29.-66.*FMath::SmoothStep(8.7,10.,T),198.));
                L->SetIntensity(float(4.2*FMath::SmoothStep(0.,1.42,T)*(1.-FMath::SmoothStep(11.8,13.56,T))));
            }
            Lens(Feet,Car);
        }
        if (T<End) return false;
        UE_LOG(LogTemp,Display,TEXT("WLG_STORM shot end pawn=%s"),*Pawn->GetActorLocation().ToString());
        Reset();
        return true;
    }

    // Called after the normal first-person presentation has resolved camera
    // visibility and the usual animation driver has written this frame.
    void Pose()
    {
        if (!Cinematic || !Coat.IsValid() || !Coat->GetSkinnedAsset()) return;
        if (auto* R=Radio.Get()) R->SetVisibility(!Coat->bHiddenInGame);
        FWLGStormWalker::Pose(*Coat,Radio.Get(),T);
    }

    void Draw(UCanvas* Canvas) const
    {
        if (!Canvas || !Speaking()) return;
        const double W=Canvas->SizeX,H=Canvas->SizeY;
        WLGStream::Text(Canvas,TEXT("Ира   •   Денис, ты опять в кооп один пошёл?"),
                        {W*.5,H*.878},H*.036,W*.88,WLGStream::Snow,true,true);
    }
};
