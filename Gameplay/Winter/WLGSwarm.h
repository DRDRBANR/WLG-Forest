#pragma once
#include "WLGContact.h"

#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Animation/AnimSequence.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "Math/RotationMatrix.h"
#include "Components/SplineComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "GameFramework/PlayerController.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "WLGFieldKit.h"
#include "WLGForestLimits.h"
#include "WLGForestStops.h"
#include "WLGHunt.h"
#include "WLGPrologue.h"
#include "WLGSledScene.h"
#include "WLGCabinLights.h"

// One play-world owner. All positions are in world centimetres, independent
// of the view target (including the reverse shot through the portal).
class FWLGSwarm
{
    using FPart = TWeakObjectPtr<UMeshComponent>;
    static constexpr int32 Pullers = 6;
    static constexpr int32 Escorts = 13;
    static constexpr int32 Scouts = 13;
    static constexpr int32 Guests = 6;
    static constexpr int32 Total = Pullers + Escorts + Scouts + Guests;
    static constexpr int32 Samples = 12;
    struct FTrace { FVector Points[Samples+1]{}, Previous{}; bool Ready = false; };
    struct FLamp { FVector Position; double At; };
    TArray<FLamp> Lamps;
    TArray<FVector> RoutePoints, RoutePosts;
    TArray<TWeakObjectPtr<AActor>> SledProps, RedProps;
    FTrace History[Total];
    FWLGCabinLights Windows;
    struct FRed { FPart Mesh; FVector Home; bool Stored; WLGContact::FStream Avoid{}; };
    WLGContact::FStream Avoid[Total];
    FVector PlayerAt=FVector::ZeroVector, PlayerVelocity=FVector::ZeroVector, Right=FVector::RightVector;
    double FrameDt=0.;
    bool ResetFlow=false;
    TWeakObjectPtr<UBoxComponent> Hull[3];
    bool SolidSled=true;

    void ContactFrame(APawn* Pawn, double Dt, bool Snap, bool Solid)
    {
        PlayerAt=Pawn->GetActorLocation();
        PlayerVelocity=Pawn->GetVelocity();
        Right=Pawn->GetActorRightVector();
        FrameDt=Dt;
        ResetFlow=Snap;
        if (SolidSled==Solid) return;
        SolidSled=Solid;
        for (auto& Box : Hull)
            if (Box.IsValid()) Box->SetCollisionEnabled(Solid ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
    }
    TArray<FRed> Reds;
    bool Stored[Total]{};
    bool NetReady=false, FirstBot=false;
    FWLGForestLimits Forest;
    FVector NearestRoad=FVector::ZeroVector;
    FVector HoopFrom=FVector::ZeroVector;
    FPart NoticeBoard;
    TWeakObjectPtr<UStaticMeshComponent> NoticeArm,NoticePin;
    bool Teaching=false;
    double EscortWeight[Total]{};
    double NextSample = 0., Progress = 0., Flight = 0.;
    double FlightFrom = 0., Departure = 0., Duration = 0., Seen = 0.;
    int32 Beacon = INDEX_NONE, PreviousBeacon = INDEX_NONE;
    FVector Velocity[Total]{};
    TWeakObjectPtr<AActor> Rig;
    TArray<TWeakObjectPtr<AActor>> Replaced;
    FTransform Berth = FTransform::Identity;
    double Parking = 0.;
    bool Racing=false, AtBottom=false, Convoy=false, InLoft=false, Unhitched=false;
    TWeakObjectPtr<UPointLightComponent> Lantern, SeatLight;
    TWeakObjectPtr<USplineComponent> Track;
    TWeakObjectPtr<UInstancedStaticMeshComponent> Stars, Ribbons, Powder;
    TArray<FTransform> SnowWake;
    TArray<FTransform> Lights, TailLights;
    FWLGTowPace RailPace;
    FVector SnowGoal=FVector::ZeroVector;
    double SnowPause=0., SnowSpeed=0.;
    bool CrossingSnow=false, LeftBank=false;
    double Travel = 0., Away = 0., Seat = 0., Gather = 0., Reply = 0.;
    bool OnRoad = false, Resting = false, Towing = false, Harnessed = false;
    double Calm = 0., Hook = 0.;
    FTransform Bank, RoadStart;
    FPart Sled, Flyers[Total], Lines[2*Pullers];
    FVector Last = FVector::ZeroVector, Base = FVector::ZeroVector;
    double Clock = 0., Yaw = 0., Speed = 0.;
    bool Failed = false, Joined = false, Lost = false;
    FName Focus;

    static UStaticMesh* Prop(const TCHAR* Id)
    {
        const FString Path = FString::Printf(
            TEXT("/Game/WLG_Story/Props/%s/SM_WLG_%s/StaticMeshes/SM_WLG_%s.SM_WLG_%s"), Id, Id, Id, Id);
        return LoadObject<UStaticMesh>(nullptr, *Path);
    }

    UStaticMeshComponent* Add(UStaticMesh* Mesh, FName Tag, bool Shadow = false, USceneComponent* Parent = nullptr)
    {
        AActor* Owner = Rig.Get();
        auto* C = NewObject<UStaticMeshComponent>(Owner, NAME_None, RF_Transient);
        C->SetupAttachment(Parent ? Parent : Owner->GetRootComponent());
        C->SetMobility(EComponentMobility::Movable);
        C->SetCanEverAffectNavigation(false);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetGenerateOverlapEvents(false);
        C->SetCastShadow(Shadow);
        C->SetAffectDistanceFieldLighting(false);
        C->SetStaticMesh(Mesh);
        C->SetVisibility(false);
        C->ComponentTags.Add(Tag);
        Owner->AddInstanceComponent(C);
        C->RegisterComponent();
        return C;
    }

public:
    static const TCHAR* WillowPath()
    {
        return TEXT("/Game/WLG_Story/Forest/StoryWillowA/StoryWillowA/StaticMeshes/StoryWillowA.StoryWillowA");
    }
    static FSoftObjectPath Chatter(const TCHAR* Kind, const TCHAR* Motion = nullptr)
    {
        FString Name = FString::Printf(TEXT("SK_%s"),Kind);
        if (Motion) Name += FString::Printf(TEXT("%s_%s"),Motion,Kind);
        return FSoftObjectPath(FString::Printf(
            TEXT("/Game/WLG_Story/Chatter07/%s/SK_%s/SkeletalMeshes/%s.%s"),Kind,Kind,*Name,*Name));
    }

private:
    USkeletalMeshComponent* Animated(const TCHAR* Kind, const TCHAR* Motion, FName Role, int32 I)
    {
        auto* Mesh = Cast<USkeletalMesh>(Chatter(Kind).TryLoad());
        auto* Clip = Cast<UAnimSequence>(Chatter(Kind,Motion).TryLoad());
        if (!Mesh || !Clip || Clip->GetPlayLength()<=0.) return nullptr;
        AActor* Owner = Rig.Get();
        auto* C = NewObject<USkeletalMeshComponent>(Owner,NAME_None,RF_Transient);
        C->SetupAttachment(Owner->GetRootComponent());
        C->SetMobility(EComponentMobility::Movable);
        C->SetCanEverAffectNavigation(false);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetGenerateOverlapEvents(false);
        C->SetCastShadow(false);
        C->SetVisibleInRayTracing(false);
        C->SetSkinnedAssetAndUpdate(Mesh);
        C->SetVisibility(false);
        C->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        C->ComponentTags.Add(Role);
        Owner->AddInstanceComponent(C);
        C->RegisterComponent();
        C->PlayAnimation(Clip,true);
        C->SetPosition(FMath::Fmod(.21f*I,Clip->GetPlayLength()),false);
        C->SetPlayRate(.92f+.036f*(I%5));
        return C;
    }

    bool Spawn(UWorld* World)
    {
        auto* Chassis = Prop(TEXT("FT95_Frame"));
        auto* Toy = Prop(TEXT("FT95_Hare"));
        auto* Key = Prop(TEXT("FT95_Key"));
        const bool Split = Chassis && Toy && Key;
        auto* Body = Split ? Chassis : Prop(TEXT("FT95_Edit"));
        auto* Amber = Prop(TEXT("EmberGold"));
        auto* Violet = Prop(TEXT("EmberViolet"));
        auto* Cord = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
        if (!Body || !Amber || !Violet || !Cord) return false;
        FActorSpawnParameters Params;
        Params.ObjectFlags |= RF_Transient;
        AActor* Owner = World->SpawnActor<AActor>(Params);
        if (!Owner) return false;
        Rig = Owner;
        Owner->Tags.Add(TEXT("WLG_Swarm"));
        auto* Root = NewObject<USceneComponent>(Owner, NAME_None, RF_Transient);
        Owner->SetRootComponent(Root);
        Root->RegisterComponent();
        BuildTrack(Owner);
        PrepareReds();
        FWLGForestStops::Fold(Owner,Prop(TEXT("Dryer")));
        if (auto* Ad=Prop(TEXT("Ad")))
        {
            NoticeBoard=Add(Ad,TEXT("WLG_Notice"));
            NoticeArm=Add(Cord,TEXT("WLG_NoticeArm"));
            NoticePin=Add(Cord,TEXT("WLG_NoticePin"));
            NoticeArm->SetMaterial(0,Ad->GetMaterial(Ad->GetMaterialIndex(TEXT("M_Birch"))));
            NoticePin->SetMaterial(0,Ad->GetMaterial(Ad->GetMaterialIndex(TEXT("M_Brass"))));
        }
        Sled = Add(Body, TEXT("WLG_Sled"), true);
        if (Split)
        {
            Hare=Add(Toy,TEXT("WLG_Hare"),true,Sled.Get());
            WindKey=Add(Key,TEXT("WLG_WindKey"),true,Hare.Get());
            WindKey->SetRelativeLocation(FVector(0.,4.5,6.));
        }
        // Local centimetres on FT95. Scale and slope come from the chassis.
        // The nose, seat and rack must not act as three shallow steps
        // on a downhill approach. Include the headlamp and handlebar.
        Hull[0]=WLGContact::Box(Sled.Get(),{-6.,0.,32.},{82.,42.,32.});
        Hull[1]=WLGContact::Box(Sled.Get(),{-77.,0.,62.},{11.,39.,19.});
        Hull[2]=WLGContact::Box(Sled.Get(),{85.,0.,35.},{18.,34.,35.});
        auto* Spark = LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Sphere.Sphere"));
        auto* Glow = LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/WLG_Story/Materials/M_WLGSwarmGlow.M_WLGSwarmGlow"));
        auto* Trail = LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/WLG_Story/Materials/M_WLGSwarmTrail.M_WLGSwarmTrail"));
        auto MakeBatch = [&](UMaterialInterface* Material,FName Tag,UStaticMesh* Shape) -> UInstancedStaticMeshComponent*
        {
            if (!Shape || !Material) return nullptr;
            auto* Batch = NewObject<UInstancedStaticMeshComponent>(Owner,NAME_None,RF_Transient);
            Owner->AddInstanceComponent(Batch);
            Batch->SetupAttachment(Root);
            Batch->SetMobility(EComponentMobility::Movable);
            Batch->SetStaticMesh(Shape);
            Batch->SetMaterial(0,Material);
            Batch->SetForceDisableNanite(true);
            Batch->SetCanEverAffectNavigation(false);
            Batch->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Batch->SetGenerateOverlapEvents(false);
            Batch->SetCastShadow(false);
            Batch->SetAffectDistanceFieldLighting(false);
            Batch->SetVisibleInRayTracing(false);
            Batch->ComponentTags.Add(Tag);
            Batch->RegisterComponent();
            return Batch;
        };
        Stars = MakeBatch(Glow,TEXT("WLG_Glow"),Spark);
        Ribbons = MakeBatch(Trail,TEXT("WLG_Trails"),Spark);
        Powder = MakeBatch(LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Game/WLG_Story/Materials/M_WLGSnowfall.M_WLGSnowfall")),TEXT("WLG_RunnerSnow"),
            LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Plane.Plane")));
        if (Powder.IsValid()) Powder->SetVisibility(false);
        // One small pool of reflected light for the whole team. No
        // per-flyer lights or additional shadow maps.
        auto* Lamp = NewObject<UPointLightComponent>(Owner, NAME_None, RF_Transient);
        Lamp->SetupAttachment(Sled.Get());
        Lamp->SetRelativeLocation(FVector(131.,0.,91.));
        Lamp->SetMobility(EComponentMobility::Movable);
        Lamp->SetIntensityUnits(ELightUnits::Candelas);
        Lamp->SetIntensity(.62f);
        Lamp->SetAttenuationRadius(183.f);
        Lamp->SetLightColor(FLinearColor(1.f,.52f,.19f));
        Lamp->SetCastShadows(false);
        Lamp->RegisterComponent();
        Lantern = Lamp;
        // A short-lived reflection on the cushion and 1001's face.
        // Leave the actual headlamp fixed to the chassis.
        auto* Bounce = NewObject<UPointLightComponent>(Owner, NAME_None, RF_Transient);
        Bounce->SetupAttachment(Root);
        Bounce->SetMobility(EComponentMobility::Movable);
        Bounce->SetIntensityUnits(ELightUnits::Candelas);
        Bounce->SetAttenuationRadius(54.f);
        Bounce->SetLightColor(FLinearColor(1.f,.55f,.21f));
        Bounce->SetCastShadows(false);
        Bounce->SetVisibility(false);
        Bounce->RegisterComponent();
        SeatLight = Bounce;
        for (int32 I = 0; I < Total; ++I)
        {
            const bool Guest = I >= Total - Guests;
            const FName Role = I < Pullers ? TEXT("WLG_Puller") : I < Pullers + Escorts ?
                TEXT("WLG_Escort") : Guest ? TEXT("WLG_Violet") : TEXT("WLG_Scout");
            if (I<Pullers) Flyers[I] = Animated(TEXT("EmberGold"),TEXT("Hover"),Role,I);
            else if (I==Pullers) Flyers[I] = Animated(TEXT("Ember1001"),TEXT("Hover"),Role,I);
            else if (I==Pullers+Escorts) Flyers[I] = Animated(TEXT("EmberGold"),TEXT("Guide"),Role,I);
            if (!Flyers[I].IsValid()) Flyers[I] = Add(Guest ? Violet : Amber, Role);
        }
        Flyers[Pullers]->ComponentTags.Add(TEXT("WLG_Rider"));
        auto* Thread = Amber->GetMaterial(Amber->GetMaterialIndex(TEXT("M_Wisp_Gold_Thread")));
        for (int32 I=0; I<2*Pullers; ++I)
        {
            FPart& Line = Lines[I];
            Line = Add(Cord, I<Pullers ? TEXT("WLG_Tether") : TEXT("WLG_SecondGrip"));
            if (Thread) Line->SetMaterial(0, Thread);
        }
        // The level mock-up still provides the parking transform. Hide only
        // its chassis and fittings once the travelling rig really exists.
        for (const auto& Ref : SledProps)
        {
            AActor* It=Ref.Get();
            if (!It || It->IsHidden()) continue;
            const auto* Mesh = It->FindComponentByClass<UStaticMeshComponent>();
            if (!Mesh || !Mesh->GetStaticMesh()) continue;
            const FName Id = Mesh->GetStaticMesh()->GetFName();
            if (Id!=TEXT("SM_WLG_FT95_Edit") && Id!=TEXT("SM_WLG_Mirror") && Id!=TEXT("SM_WLG_StartRope") &&
                Id!=TEXT("SM_WLG_Duck") && Id!=TEXT("SM_WLG_DuckNet")) continue;
            Replaced.Add(It);
            It->SetActorHiddenInGame(true);
        }
        UE_LOG(LogTemp, Display, TEXT("WLG_SWARM spawn pullers=%d escorts=%d scouts=%d"), Pullers, Escorts, Scouts);
        return true;
    }

    static void Pose(UMeshComponent* C, const FVector& P, const FQuat& Q, FVector Scale)
    {
        C->SetWorldTransform(FTransform(Q, P, Scale));
        if (!C->IsVisible()) C->SetVisibility(true);
    }

    // The plate and the key are rigid meshes with the authored FT95 pivots.
    // Drive them from chassis travel, including the escape, snow tow and loft.
    FPart Hare, WindKey;
    struct FWindup
    {
        double Drive=0., Phase=0., Turn=0., Height=0., Pitch=0.;
        void Advance(double CmPerSecond, double Dt, bool Snap)
        {
            if (Snap) { Drive=Phase=Height=Pitch=0.; return; }
            if (Dt<=0.) return;
            const double Target=FMath::SmoothStep(6.,145.,CmPerSecond);
            Drive+=(Target-Drive)*(1.-FMath::Exp(-Dt*(Target>Drive ? 10. : 17.)));
            if (Drive<.002 && Target==0.) { Drive=Phase=Height=Pitch=0.; return; }
            const double Fast=FMath::SmoothStep(110.,550.,CmPerSecond);
            Phase=FMath::Fmod(Phase+Dt*(1.55+.67*Fast),1.);
            // Short rest on the skis between hops. The pitch envelope is
            // smaller than the clearance even at the tips of the runners.
            const double U=FMath::Min(1.,Phase/.72);
            const double Pulse=FMath::Square(FMath::Sin(UE_DOUBLE_PI*U));
            Height=(1.34+.68*Fast)*Drive*Pulse;
            Pitch=Height*2.35*FMath::Cos(UE_DOUBLE_PI*U);
            Turn=FMath::Fmod(Turn+Dt*Drive*(174.+106.*Fast)*(1.+.22*Pulse),360.);
        }
    } Spring;

    void MoveSled(const FTransform& Frame,double Dt,bool Snap=false)
    {
        auto* Chassis=Sled.Get();
        const double Delta=FVector::Dist2D(Chassis->GetComponentLocation(),Frame.GetLocation());
        Snap=Snap || !Chassis->IsVisible() || Delta>180.;
        Pose(Chassis,Frame.GetLocation(),Frame.GetRotation(),Frame.GetScale3D());
        if (!Hare.IsValid() || !WindKey.IsValid()) return;
        Spring.Advance(Dt>0. ? Delta/Dt : 0.,Dt,Snap);
        Hare->SetRelativeLocationAndRotation(FVector(58.8,24.2,43.9+Spring.Height),
                                             FRotator(Spring.Pitch,0.,0.));
        WindKey->SetRelativeRotation(FRotator(-Spring.Turn,0.,0.));
        if (!Hare->IsVisible()) Hare->SetVisibility(true,true);
    }

    static double Surface(APawn* Pawn, const FVector& P)
    {
        FHitResult Hit;
        const FCollisionQueryParams Params(SCENE_QUERY_STAT(WLGSwarmGround), false, Pawn);
        if (Pawn->GetWorld()->LineTraceSingleByChannel(Hit, P + FVector(0.,0.,130.),
            P - FVector(0.,0.,360.), ECC_Visibility, Params) && Hit.ImpactNormal.Z > .5)
            return Hit.ImpactPoint.Z;
        return P.Z;
    }

    // The exported route uses the same centimetre coordinates as L_Story.
    // Exclude the abandoned road and the section beyond the whiteout.
public:
    // Read the small route and index the authored props during level setup.
    // No actor is spawned or hidden before Denis crosses the threshold.
    void Prepare(UWorld* World)
    {
        for (TActorIterator<AActor> It(World); It; ++It)
        {
            if (It->ActorHasTag(TEXT("WLG_Jar"))) RedProps.Add(*It);
            if (const auto* Ground=Cast<UStaticMeshComponent>(It->GetRootComponent()))
            {
                const UStaticMesh* Mesh=Ground->GetStaticMesh();
                if (Mesh && Mesh->GetFName()==TEXT("SM_WLG_Ad")) RedProps.AddUnique(*It);
                if (Mesh && Mesh->GetName().Contains(TEXT("Land_Story")))
                {
                    const FBox Box=Ground->Bounds.GetBox();
                    if (Box.GetSize().X>25000. && Box.GetSize().Y>20000.)
                        Forest={Box.Min.X,Box.Max.X,Box.Min.Y,Box.Max.Y};
                }
            }
            if (It->ActorHasTag(TEXT("WLG_Sleds"))) SledProps.Add(*It);
        }
        TArray<FString> Rows;
        FString Path = FPaths::ProjectContentDir()/TEXT("WLG/SwarmRoute.txt");
        if (!FPaths::FileExists(Path)) Path = FPaths::ProjectSavedDir()/TEXT("WLG/SwarmRoute.txt");
        FFileHelper::LoadFileToStringArray(Rows,*Path);
        RoutePoints.Reserve(Rows.Num());
        for (const FString& Row : Rows)
        {
            FVector P;
            if (!P.InitFromString(Row) || P.ContainsNaN()) { RoutePoints.Reset(); break; }
            if (Row.StartsWith(TEXT("Lamp "))) RoutePosts.Add(P);
            else RoutePoints.Add(P);
        }
        Lamps.Reserve(RoutePosts.Num());
        Lights.Reserve(288+Total);
        TailLights.Reserve(Total*(Samples+Samples/3));
    }

private:
    void BuildTrack(AActor* Owner)
    {
        if (RoutePoints.Num()<2)
        {
            UE_LOG(LogTemp,Warning,TEXT("WLG_SWARM missing road, reinstall Story"));
            return;
        }
        auto* PathComponent = NewObject<USplineComponent>(Owner,NAME_None,RF_Transient);
        PathComponent->SetupAttachment(Owner->GetRootComponent());
        PathComponent->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        PathComponent->SetCanEverAffectNavigation(false);
        PathComponent->SetHiddenInGame(true);
        Owner->AddInstanceComponent(PathComponent);
        PathComponent->RegisterComponent();
        PathComponent->SetSplinePoints(RoutePoints,ESplineCoordinateSpace::World);
        Track = PathComponent;
        for (const FVector& Post : RoutePosts)
        {
            const FVector Foot = Post-FVector(0.,0.,216.);
            const float Key = Track->FindInputKeyClosestToWorldLocation(Foot);
            const float Distance = Track->GetDistanceAlongSplineAtSplineInputKey(Key);
            const FVector Close = Track->GetLocationAtDistanceAlongSpline(Distance,ESplineCoordinateSpace::World);
            if (FVector::DistSquared2D(Close,Foot)<440.*440. && Distance<Track->GetSplineLength()-1.f)
                Lamps.Add(FLamp{Post,Distance});
        }
        Lamps.Sort([](const FLamp& A,const FLamp& B){ return A.At<B.At; });
        UE_LOG(LogTemp,Display,TEXT("WLG_SWARM track=%d length=%.0f"),RoutePoints.Num(),PathComponent->GetSplineLength());
    }

    // Stage the actual travelling sled on the snowy verge. Anchor the willows
    // to the first spline point, independently of the camera and the cart.
    FTransform Clearing(APawn* Pawn, const FVector& Foot, double Time, bool Start)
    {
        if (Start)
        {
            RoadStart = Follow(Pawn,Foot,.01,true,true,nullptr);
            const FRotator Heading(0.,RoadStart.Rotator().Yaw,0.);
            FVector P = RoadStart.GetLocation()+Heading.RotateVector(FVector(-155.,312.,0.));
            P.Z = Surface(Pawn,P)+1.;
            Bank = FTransform(FRotator(0.,Heading.Yaw-71.,0.),P,RoadStart.GetScale3D());
            if (auto* Willow=LoadObject<UStaticMesh>(nullptr,WillowPath()))
            {
                const FVector Plants[]={{-115.,25.,.86},{-65.,126.,1.05},{42.,114.,.82},
                                        {112.,70.,.72},{-108.,-64.,.47}};
                for (const FVector& Plant:Plants)
                {
                    FVector At=P+Heading.RotateVector(FVector(Plant.X,Plant.Y,0.));
                    At.Z=Surface(Pawn,At)-4.;
                    Pose(Add(Willow,TEXT("WLG_Willow")),At,FRotator(0.,Plant.X*2.,0.).Quaternion(),
                         FVector(Plant.Z));
                }
            }
            UE_LOG(LogTemp,Display,TEXT("WLG_SWARM parked bank=%s"),*P.ToString());
        }
        Last=Foot;
        const double U=FMath::SmoothStep(double(FWLGPrologue::PullAt),double(FWLGPrologue::OnRoadAt),Time);
        const FVector A=Bank.GetLocation(), B=RoadStart.GetLocation();
        const FVector TangentA=Bank.GetUnitAxis(EAxis::X)*410.;
        const FVector TangentB=RoadStart.GetUnitAxis(EAxis::X)*245.;
        Base=FMath::CubicInterp(A,TangentA,B,TangentB,U);
        const FVector Forward=FMath::CubicInterpDerivative(A,TangentA,B,TangentB,U);
        Yaw=Forward.Rotation().Yaw;
        Speed=U*(1.-U)*2.7;
        if (U>0.) Base.Z=FMath::Lerp(Base.Z,Surface(Pawn,Base)+2.,U*(1.-U)*4.);
        return FTransform(FRotator(RoadStart.Rotator().Pitch*U,Yaw,0.),Base,Bank.GetScale3D());
    }

    FTransform Follow(APawn* Pawn, FVector Foot, double Dt, bool Start, bool Snap, const FTransform* Dock)
    {
        const FVector Previous = Base;
        const bool Rail = !Lost && !Joined;
        if (Dock) Berth = *Dock;
        double Approach = 0.;
        USplineComponent* Road = Track.Get();
        if (Rail && Road)
        {
            const float Key = Road->FindInputKeyClosestToWorldLocation(Foot);
            const double Along = Road->GetDistanceAlongSplineAtSplineInputKey(Key);
            const auto World = ESplineCoordinateSpace::World;
            // Refresh even after the sled parks. Rescue distance is measured
            // from the road beside Denis, not the runners left behind.
            NearestRoad = Road->GetLocationAtDistanceAlongSpline(float(Along),World);
            const double SideSquared = FVector::DistSquared2D(Foot,NearestRoad);
            // Hysteresis keeps a footstep on the verge from toggling the brake.
            const bool On = FWLGForestLimits::Follows(SideSquared,OnRoad);
            if (On != OnRoad) UE_LOG(LogTemp,Display,TEXT("WLG_SWARM onroad=%d s=%.1f"),int32(On),Travel);
            OnRoad = On;
            if (On || (Snap && !Dock)) Progress = Along;
            // Drive ahead along the actual road, then pull off onto the
            // snow pad. Stay there until Denis steps back onto the trail.
            if (AtBottom && (Dock || Snap || (On && (Along>Travel+463. || Along<Travel-285.)))) AtBottom=false;
            const bool Park = Dock || ((!On || AtBottom) && Parking>=1.);
            double Goal = FMath::Max(0., Along - 463.);
            if (Start || Snap || Park || !On || AtBottom) RailPace={};
            if (AtBottom) Goal=Travel;
            if (Park)
                Goal = Road->GetDistanceAlongSplineAtSplineInputKey(
                    Road->FindInputKeyClosestToWorldLocation(Berth.GetLocation()));
            // Play From Here may start on the mill apron, outside the trail.
            // Seed from the closest road point instead of sending the load
            // back to the forest entrance. Normal off-road stops keep braking.
            if (Start || (Snap && On && !Park && !AtBottom)) Travel = Goal;
            else if ((On && !AtBottom) || Park)
            {
                const double Drive=Park ? FMath::Clamp((Goal-Travel)*(1.-FMath::Exp(-5.5*Dt)),-600.*Dt,600.*Dt)
                                        : RailPace.Step(Along-Travel,Dt);
                // Park may send the sled past Denis during the ranger scene.
                // Brake on the rail and resume once he steps off its path.
                Travel += SolidSled ? FWLGForestLimits::Brake(Drive,Along-Travel,SideSquared) : Drive;
            }
            if (Park)
            {
                if (FMath::Abs(Goal-Travel)<1.) Travel = Goal;
                Approach = FMath::Clamp(1.-FMath::Abs(Goal-Travel)/780.,0.,1.);
            }
            Base = Road->GetLocationAtDistanceAlongSpline(float(Travel),World);
            Yaw = Road->GetDirectionAtDistanceAlongSpline(float(Travel),World).Rotation().Yaw;
        }
        else if (Rail)
        {
            if (Start) Base = Foot + FVector(-390.,0.,0.);
            if (Dock)
            {
                Base += (Berth.GetLocation()-Base).GetClampedToMaxSize(600.*Dt);
                if (FVector::Dist2D(Base,Berth.GetLocation())<200.) Approach = 1.;
            }
        }
        else
        {
            TowOnSnow(Pawn,Foot,Dt,Snap);
        }
        if (!Rail) Parking = 0.;
        if (Approach>0. || Parking>0.)
        {
            Parking += FMath::Clamp(Approach-Parking,-Dt/1.3,Dt/1.3);
            const double Turn = FMath::SmoothStep(0.,1.,Parking);
            Base = FMath::Lerp(Base,Berth.GetLocation(),Turn);
            Yaw += FMath::FindDeltaAngleDegrees(Yaw,Berth.Rotator().Yaw)*Turn;
        }
        const double Motion = FVector::Dist2D(Previous, Base);
        Speed = FMath::Lerp(Speed, Start ? 0. : FMath::Min(1.,Motion/(Dt*260.)),1.-FMath::Exp(-5.*Dt));
        Last = Foot;
        if (Parking>=1.) return Berth;
        if (!Start && !Snap && Motion < .001)
        {
            Base = Previous;
            return Sled->GetComponentTransform();
        }
        const FVector Direction = FRotator(0.,Yaw,0.).Vector();
        const FVector Probe(Base.X, Base.Y, Rail ? Base.Z : Foot.Z);
        const double Front = Surface(Pawn, Probe + Direction * 94.);
        const double Rear = Surface(Pawn, Probe - Direction * 94.);
        Base.Z = FMath::Lerp(Previous.Z, (Front+Rear)*.5 + 2., Snap ? 1. : 1.-FMath::Exp(-21.*Dt));
        const double Slope = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(Front - Rear,188.)), -28.,28.);
        return FTransform(FRotator(Slope, Yaw, 0.), Base, FVector(1.32));
    }

    // Leave the runners in world space while Denis circles the team.
    // The camera is only used to stage the first frame after a teleport.
    void TowOnSnow(APawn* Pawn,const FVector& Foot,double Dt,bool Snap)
    {
        if (Snap)
        {
            CrossingSnow=false;
            SnowSpeed=Speed=0.;
            SnowPause=1.35;
            Yaw=Pawn->GetActorRotation().Yaw;
            Base=Foot+FRotator(0.,Yaw,0.).RotateVector(FVector(-389.,141.,0.));
            return;
        }

        // Pick a spot in the snow just once per leg. Neither the camera
        // nor Denis's subsequent zigzags can steer the moving runners.
        const FVector Delta=Foot-Base;
        const double Distance=Delta.Size2D();
        if (!CrossingSnow)
        {
            SnowPause=FMath::Max(0.,SnowPause-Dt);
            if (Distance<=610. || (SnowPause>0. && Distance<920.)) return;
            const FVector Along=Delta.GetSafeNormal2D();
            const FVector Across(-Along.Y,Along.X,0.);
            SnowGoal=Foot-Along*370.+Across*(LeftBank ? -64. : 64.);
            LeftBank=!LeftBank;
            CrossingSnow=true;
            UE_LOG(LogTemp,Verbose,TEXT("WLG_SWARM snow start base=%s goal=%s"),*Base.ToString(),*SnowGoal.ToString());
        }
        const FVector Remain=SnowGoal-Base;
        const double DistanceLeft=Remain.Size2D();
        // Yield if Denis doubles back or crosses the route. He can walk
        // up to a parked sled and its collision stays in the same place.
        if (DistanceLeft<1. || Distance<=320. || FVector::DotProduct(Remain.GetSafeNormal2D(),Delta)<=0.)
        {
            CrossingSnow=false;
            SnowSpeed=0.;
            SnowPause=1.8;
            UE_LOG(LogTemp,Verbose,TEXT("WLG_SWARM snow stop base=%s gap=%.1f"),*Base.ToString(),Distance);
            return;
        }
        const double Turn=FMath::FindDeltaAngleDegrees(Yaw,Remain.Rotation().Yaw);
        Yaw+=FMath::Clamp(Turn*(1.-FMath::Exp(-5.*Dt)),-96.*Dt,96.*Dt);
        const double Facing=FMath::SmoothStep(.38,.96,FMath::Cos(FMath::DegreesToRadians(Turn)));
        const double Pace=FMath::Min(495.,FMath::Sqrt(2.*520.*DistanceLeft))*Facing;
        SnowSpeed+=FMath::Clamp(Pace-SnowSpeed,-680.*Dt,420.*Dt);
        const double Step=FMath::Min3(SnowSpeed*Dt,DistanceLeft,Distance-320.);
        Base+=FRotator(0.,Yaw,0.).Vector()*Step;
    }

    FTransform SnowTow(APawn* Pawn, const FVector& Foot, double Dt, bool Snap)
    {
        const FVector Previous=Base;
        TowOnSnow(Pawn,Foot,Dt,Snap);
        if (!Snap && !CrossingSnow && Previous.Equals(Base,.001))
        {
            Last=Foot;
            Speed*=FMath::Exp(-5.*Dt);
            return Sled->GetComponentTransform();
        }
        const double Gap=FVector::Dist2D(Foot,Base);
        const FVector Ahead=FRotator(0.,Yaw,0.).Vector();
        const double Front=Surface(Pawn,Base+Ahead*94.);
        const double Rear=Surface(Pawn,Base-Ahead*94.);
        const double Ease=Snap ? 1. : 1.-FMath::Exp(-19.*Dt);
        Base.Z=FMath::Lerp(Previous.Z,(Front+Rear)*.5+2.,Ease);
        const double Slope=FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(Front-Rear,188.)),-28.,28.);
        const double Pitch=FMath::Lerp(Sled->GetComponentRotation().Pitch,Slope,Ease);
        if (!Snap)
        {
            const double Pace=FMath::Min(1.,FVector::Dist2D(Previous,Base)/(Dt*260.));
            Speed=FMath::Lerp(Speed,Pace,1.-FMath::Exp(-5.*Dt));
        }
        Last=Foot;
        if (Snap)
            UE_LOG(LogTemp,Display,TEXT("WLG_SWARM snow convoy pullers=%d base=%s yaw=%.1f gap=%.0f"),
                   Pullers,*Base.ToString(),Yaw,Gap);
        return FTransform(FRotator(Pitch,Yaw,0.),Base,FVector(1.32));
    }

    void Hitch(const FTransform& Frame, double Eyes, const FVector& Centre, double HomeTime=-1., double Fire=-1.)
    {
        if (!Towing && Hook>=.7)
        {
            Towing=true;
            auto* Clip=Cast<UAnimSequence>(Chatter(TEXT("EmberGold"),TEXT("Tow")).TryLoad());
            for (int32 I=0; I<Pullers && Clip; ++I)
                if (auto* C=Cast<USkeletalMeshComponent>(Flyers[I].Get()))
                {
                    C->PlayAnimation(Clip,true);
                    C->SetPosition(FMath::Fmod(.21f*I,Clip->GetPlayLength()),false);
                    C->SetPlayRate(.92f+.036f*(I%5));
                }
            UE_LOG(LogTemp,Display,TEXT("WLG_SWARM taking harness"));
        }
        if (!Harnessed && Hook>=1.)
        {
            Harnessed=true;
            Rig->Tags.AddUnique(TEXT("WLG_Harnessed"));
            UE_LOG(LogTemp,Display,TEXT("WLG_SWARM harness ready, drawing sled to road"));
        }
        // BlueHour FT95 FX_Tow. Each pair flies backwards with its face
        // towards the drawbar. Keep each cord attached during bob and yaw.
        const FVector Eye = Frame.TransformPosition(FVector(103.3, 0., 21.7));
        for (int32 I = 0; I < Pullers; ++I)
        {
            const int32 Row = I / 2;
            const double Side = I % 2 ? 1. : -1.;
            const double Phase = Clock * (3.4 + I*.12) + I * 2.4;
            // Shorten the lines in the storm. Even the nearest pair stays
            // over half a metre from the capsule centre on a tight turn.
            FVector Offset=Convoy ? FVector(23.+Row*18.+Speed*3.+2.*FMath::Sin(Phase),
                Side*(Row==0 ? 56. : Row==1 ? 34. : 15.)+2.*FMath::Cos(Phase),0.) :
                FVector(54. + Row*54. + Speed*9. + 4.*FMath::Sin(Phase),
                Side*(73. - Row*25. + 3.*FMath::Cos(Phase)), 0.);
            // Fold into three narrow pairs before the jamb. Spread out only
            // once the drawbar has cleared it, so even the cords fit through.
            if (HomeTime>=0.)
            {
                const double Clear=FMath::SmoothStep(-490.,-433.,Eye.X);
                const double Span=FMath::Lerp(26.-5.*Row,43.-13.*Row,Clear);
                Offset.Y=Side*Span+2.*FMath::Cos(Phase);
            }
            Offset.X+=Tug*(33.+Row*6.);
            FVector Chest = Eye + Frame.TransformVectorNoScale(Offset);
            Chest.Z = Frame.GetLocation().Z + Eyes - 5. + Row*16. + 7.*FMath::Sin(Phase)-Tug*(14.+Row*3.);
            FRotator Back = (Eye-Chest).Rotation();
            Back.Pitch = -7. + Speed * 15.+Tug*26.;
            Back.Roll = 6.*FMath::Sin(Phase);
            const double Join=FMath::SmoothStep(.055*I,.68+.05*I,Hook);
            if (Join<1.)
            {
                const double Angle=I*UE_PI/3.+Clock*.48;
                const FVector Wait=Base+FVector(129.*FMath::Cos(Angle),102.*FMath::Sin(Angle),
                                                135.+39.*FMath::Sin(Angle*1.87+I));
                Chest=FMath::Lerp(Wait,Chest,Join)+FVector(0.,0.,56.*FMath::Sin(UE_PI*Join));
            }
            FQuat Face = Join>=1. ? Back.Quaternion() : FQuat::Slerp(
                (Centre-Chest).Rotation().Quaternion(),Back.Quaternion(),Join);
            // Release each pair in turn. The same six mesh components stay
            // visible, peel off over the runners and circle the parked load.
            const double Release=FMath::SmoothStep(5.94+.08*I,6.64+.08*I,HomeTime);
            if (Release>0.)
            {
                const double Fly=FMath::SmoothStep(6.14+.08*I,7.94+.08*I,HomeTime);
                const double A=Clock*(.58+.027*I)+I*2.39996;
                const FVector Rest=Base+FVector((59.+4.*Row)*FMath::Sin(A),
                    83.*FMath::Cos(A)+13.*FMath::Cos(.81*A),115.+24.*FMath::Sin(A*1.73)+8.*Row);
                Chest=FMath::Lerp(Chest,Rest,Fly)+FVector(Side*18.,0.,48.)*FMath::Sin(Fly*UE_DOUBLE_PI);
                const FRotator Hover(7.*FMath::Sin(A*2.),-86.+93.*FMath::Sin(A),14.*FMath::Cos(A*2.4));
                Face=FQuat::Slerp(Face,Hover.Quaternion(),Fly);
                if (Fire>0. && Fly>=1.)
                {
                    // Same six pullers. Clear the end of the partition via
                    // the aisle before crossing the sofa towards the fire.
                    const double Leave=Fire-.074*I;
                    const double Turn=FMath::SmoothStep(.38,2.,Leave);
                    const double U=FMath::SmoothStep(1.48,4.52,Leave);
                    const FVector Corner(22.+18.*Row,292.+Side*29.,Base.Z+192.+10.*FMath::Sin(A));
                    const FVector Firelight(357.+12.*FMath::Sin(A),-278.+28.*FMath::Cos(A),
                        Base.Z+129.+15.*FMath::Sin(A*1.52));
                    Chest.Y=FMath::Lerp(Chest.Y,Corner.Y,FMath::SmoothStep(0.,1.11,Leave));
                    Chest=FMath::Lerp(FMath::Lerp(Chest,Corner,Turn),Firelight,U)+
                        FVector(0.,0.,68.*FMath::Sin(UE_DOUBLE_PI*U));
                }
            }
            if (!Racing) Chest=Avoid[I].Divert(Chest,PlayerAt,PlayerVelocity,Right,FrameDt,I,ResetFlow);
            Pose(Flyers[I].Get(), Chest - Face.RotateVector(FVector(0.,0.,5.8)), Face, FVector(3.7+.8*Join));
            for (int32 Hand=0; Hand<2; ++Hand)
            {
                const double Thread=FMath::SmoothStep(.73+.03*I,.85+.03*I,Hook)*(1.-Release);
                auto* Cord=Lines[I+Hand*Pullers].Get();
                if (Thread<=.00001)
                {
                    if (Cord->IsVisible()) Cord->SetVisibility(false);
                    continue;
                }
                static const FName Grips[] = { TEXT("FX_Contact_L"), TEXT("FX_Contact_R") };
                const FVector Grip = Flyers[I]->DoesSocketExist(Grips[Hand]) ?
                    Flyers[I]->GetSocketLocation(Grips[Hand]) :
                    Chest + Face.RotateVector(FVector(1.7,Hand ? 2. : -2.,0.));
                const FVector Span = (Grip-Eye)*Thread;
                Pose(Cord, Release>0. ? Eye+Span*.5 : Grip-Span*.5, FRotationMatrix::MakeFromZ(Span).ToQuat(),
                     FVector(.0023,.0023,Span.Size()*.01));
            }
        }
    }

    // The six pullers keep working. Wait for the rider to be framed in
    // the actual viewport before the player catches him taking a break.
    void Ride(const FTransform& Frame, APawn* Pawn, const FVector& Centre, double Dt)
    {
        // FT95 FX_Glow_1001 on the rear edge, clear of the steering bar.
        const FVector Cushion = Frame.TransformPosition(FVector(-16.,-22.8,55.8));
        const FVector ToSeat = Cushion+Frame.GetUnitAxis(EAxis::Z)*9.-Centre;
        const double Facing = FVector::DotProduct(Pawn->GetViewRotation().Vector(),ToSeat.GetSafeNormal());
        const bool AwayNow = Facing<.12 && Hook>=1. && !Lost;
        Away = AwayNow ? Away+Dt : 0.;
        bool Framed = false;
        if (Resting && Facing>.6 && ToSeat.SizeSquared()<1200.*1200.)
        {
            if (auto* PC = Cast<APlayerController>(Pawn->GetController()))
            {
                int32 W = 0, H = 0;
                PC->GetViewportSize(W,H);
                FVector2D At;
                Framed = PC->ProjectWorldLocationToScreen(Centre+ToSeat,At) &&
                    At.X>.13*W && At.X<.87*W && At.Y>.12*H && At.Y<.88*H;
            }
        }
        Seen = Framed && Seat>=1. ? Seen+Dt : 0.;
        const bool Sit = !Racing && !Lost && Gather>=1. && (Resting ? Seen<.58 : Away>.65);
        if (Sit!=Resting)
            UE_LOG(LogTemp,Display,TEXT("WLG_SWARM rider=%s"),Sit ? TEXT("seat") : TEXT("hitch"));
        Resting = Sit;
        Seat = FMath::Clamp(Seat + Dt*(Sit ? 1. : -1./1.26),0.,1.);
        const double U = FMath::SmoothStep(0.,1.,Seat);
        const double Arc = FMath::Sin(UE_PI*U);
        const double Peek = FMath::Sin(UE_PI*FMath::Min(Seen/.58,1.));
        const FVector Bow = Frame.TransformPosition(FVector(106.,-32.,99.+4.*FMath::Sin(Clock*2.7)));
        FVector P = FMath::Lerp(Bow,Cushion,U);
        P += Frame.TransformVectorNoScale(FVector(0.,-48.*Arc,78.*Arc+5.*Peek));
        if (!Racing) P=Avoid[Pullers].Divert(P,PlayerAt,PlayerVelocity,Right,Dt,Pullers,ResetFlow);
        const FRotator Lean(12.*U+14.*Peek,-142.+132.*U+18.*Peek,21.*Arc-9.*Peek);
        // Borrow the seat light for the warm reflection on the willow bank.
        const bool BankLight=Hook<1. && !Lost;
        const bool Lit = BankLight || (Seat>0. && !Lost && ToSeat.SizeSquared()<1500.*1500.);
        if (BankLight)
        {
            SeatLight->SetWorldLocation(Base+FVector(-68.,-66.,143.));
            SeatLight->SetAttenuationRadius(262.f);
            SeatLight->SetIntensity(float((2.75+Reply*.45)*(1.-FMath::SmoothStep(.52,1.,Hook))));
        }
        else if (Lit)
        {
            SeatLight->SetAttenuationRadius(54.f);
            SeatLight->SetWorldLocation(P+Frame.TransformVectorNoScale(FVector(18.,-7.,14.)));
            SeatLight->SetIntensity(float(.28*U*(1.+.45*Peek)));
        }
        if (SeatLight->IsVisible()!=Lit) SeatLight->SetVisibility(Lit);
        FQuat Rotation=Frame.GetRotation()*Lean.Quaternion();
        if (Hook<1.)
        {
            const double T=Clock*1.15;
            const FVector Mid=FMath::Lerp(Centre,Base+FVector(0.,0.,158.),.39);
            const FVector Hello=Mid+FVector(32.*FMath::Cos(T),72.*FMath::Sin(T),24.*FMath::Sin(2.*T));
            const double Go=FMath::SmoothStep(0.,1.,FMath::Max(Calm*.68,Hook));
            P=FMath::Lerp(Hello,Bow,Go)+FVector(0.,0.,88.*FMath::Sin(Go*UE_PI));
            Rotation=FQuat::Slerp((Centre-P).Rotation().Quaternion(),Rotation,Go);
        }
        Pose(Flyers[Pullers].Get(),P,Rotation,FVector(6.6));
    }

    // Integrate a trapezoidal speed profile. The end velocity is zero at
    // both lamps. Each scout keeps its own phase while waiting to take off.
    double AlongFlight(double End, double Delay) const
    {
        const double T = FMath::Clamp((Clock-Departure-Delay)/Duration,0.,1.);
        constexpr double Ramp = .14;
        const double X = T<Ramp ? T*T/(2.*Ramp) : T>1.-Ramp ?
            (1.-Ramp)-FMath::Square(1.-T)/(2.*Ramp) : T-.5*Ramp;
        return FMath::Lerp(FlightFrom,End,X/(1.-Ramp));
    }

    void Relay(bool Enable, bool Snap)
    {
        if (!Enable || !Track.IsValid() || Lost || Joined || Lamps.IsEmpty())
        {
            if (Beacon!=INDEX_NONE) UE_LOG(LogTemp,Display,TEXT("WLG_SWARM lamp=off"));
            Beacon = INDEX_NONE;
            return;
        }
        if (Snap) Beacon = INDEX_NONE;
        int32 Next = Beacon==INDEX_NONE ? 0 : Beacon;
        while (Next<Lamps.Num() && Progress >= Lamps[Next].At-225.) ++Next;
        const double End = Lamps.IsValidIndex(Next) ? Lamps[Next].At : Track->GetSplineLength();
        if (Next!=Beacon)
        {
            PreviousBeacon = Beacon;
            FlightFrom = Lamps.IsValidIndex(PreviousBeacon) ? Lamps[PreviousBeacon].At : Progress;
            Flight = FlightFrom;
            Departure = Clock;
            Duration = FMath::Max(.85,(End-FlightFrom)/375.);
            Beacon = Next;
            UE_LOG(LogTemp,Display,TEXT("WLG_SWARM lamp=%d of=%d"),Beacon+1,Lamps.Num());
        }
        const double Before = Flight;
        Flight = AlongFlight(End,0.);
        if (Before<End && Flight>=End && Lamps.IsValidIndex(Beacon))
            UE_LOG(LogTemp,Display,TEXT("WLG_SWARM circling=%d"),Beacon+1);
    }

    FVector RelayPoint(int32 J) const
    {
        const bool Anchor = Lamps.IsValidIndex(Beacon);
        const double End = Anchor ? Lamps[Beacon].At : Track->GetSplineLength();
        const double Phase = J*2.39996+Clock*(1.12+.071*J);
        const double Route = AlongFlight(End,.112*(J%7));
        const double S = J<7 ? Route : FMath::Min(Route,Progress+215.+(J-7)*129.+36.*FMath::Sin(Phase));
        FVector P = Track->GetLocationAtDistanceAlongSpline(float(S), ESplineCoordinateSpace::World);
        P.Z += 163.+17.*FMath::Sin(Phase*1.6);
        // Trace the same orbit at both sides of the handoff. Leaving a
        // lamp used to teleport the destination to the middle of the road.
        const double Release = FMath::SmoothStep(0.,620.,S-FlightFrom);
        const double Approach = FMath::SmoothStep(0.,620.,End-S);
        if (Lamps.IsValidIndex(PreviousBeacon))
            P = FMath::Lerp(Lamps[PreviousBeacon].Position,P,Release);
        if (Anchor) P = FMath::Lerp(Lamps[Beacon].Position,P,Approach);
        P.Z += Release*Approach*(28.+21.*FMath::Sin(Phase*.75));
        const double Radius = 43.+4.*J+8.*FMath::Sin(Phase*1.9);
        return P + FVector(Radius*FMath::Cos(Phase),Radius*FMath::Sin(Phase),
                           32.*FMath::Sin(Phase*1.4)+6.*J-25.);
    }

    // Fixed-time world samples keep the same trail length at 30 and 120 fps.
    // A turn leaves the old arc in the air. Teleports and fog clear it.
    void Trails(bool Clear, double Dt)
    {
        constexpr double Interval = .49/Samples;
        if (Clear) NextSample = Clock;
        const double First = NextSample;
        while (NextSample<=Clock) NextSample += Interval;
        const double Fraction = FMath::Clamp(1.-(NextSample-Clock)/Interval,0.,1.);
        TailLights.Reset(Total*(Samples+Samples/3));
        for (int32 I=0; I<(Convoy ? Pullers : Total); ++I)
        {
            auto* C = Flyers[I].Get();
            const FVector Head = C->GetComponentLocation()+C->GetUpVector()*C->GetComponentScale().Z;
            FTrace& Tail = History[I];
            const bool Visible = C->IsVisible();
            if (Clear || !Visible || !Tail.Ready || FVector::DistSquared(Head,Tail.Points[0])>300.*300.)
            {
                for (FVector& P : Tail.Points) P = Head;
                Tail.Ready = Visible;
                Tail.Previous = Head;
            }
            for (double Time=First; Time<=Clock; Time+=Interval)
            {
                for (int32 J=Samples; J>0; --J) Tail.Points[J]=Tail.Points[J-1];
                Tail.Points[0]=FMath::Lerp(Tail.Previous,Head,FMath::Clamp(1.-(Clock-Time)/Dt,0.,1.));
            }
            Tail.Previous = Head;
            FVector A = Head;
            for (int32 J=0; J<Samples; ++J)
            {
                const double Life = 1.-double(J)/Samples;
                const FVector B = FMath::Lerp(Tail.Points[J+1],Tail.Points[J],Fraction);
                const FVector Axis = A-B;
                const double Length = Axis.Size();
                const bool Draw = Visible && (!Lost || Convoy) && Length>.1;
                // Stretched pearls form a tapered streak. Every third point
                // sheds a slower mote that curls sideways and falls behind.
                const double Fade=I<=Pullers ? 1. : EscortWeight[I];
                const double Width = Draw ? (I>=Total-Guests-Scouts ? .034 : .022)*Life*Fade*(1.-.36*Calm) : .00001;
                const FQuat Q = Draw ? FRotationMatrix::MakeFromZ(Axis).ToQuat() : FQuat::Identity;
                TailLights.Emplace(Q,(A+B)*.5,FVector(Width,Width,Draw ? .014*Length+Width : .00001));
                if (J%3==2)
                {
                    const double Spin = I*1.7 + Clock*3.1 + J;
                    const FVector Drift = FVector(8.*FMath::Sin(Spin),8.*FMath::Cos(Spin),-17.)*(1.-Life);
                    TailLights.Emplace(FQuat::Identity,B+Drift,FVector(Draw ? .036*Life*Fade*(1.-.6*Calm) : .00001));
                }
                A = B;
            }
        }
    }

    static void Upload(UInstancedStaticMeshComponent* Batch, const TArray<FTransform>& Instances)
    {
        if (!Batch) return;
        // The storm keeps the existing rig but retires the escort sparks.
        if (Batch->GetInstanceCount() && Batch->GetInstanceCount()!=Instances.Num()) Batch->ClearInstances();
        if (!Batch->GetInstanceCount()) Batch->AddInstances(Instances,false,true,false);
        else
        {
            Batch->BatchUpdateInstancesTransforms(0,Instances,true,false,true);
            Batch->MarkRenderInstancesDirty();
        }
    }

    // Two short fans of snow kicked from the runner tails. Use the same
    // flake material as the weather and one fixed instance buffer per rig.
    void Spray(APawn* Pawn, const FTransform& Frame)
    {
        auto* Cloud=Powder.Get();
        if (!Cloud) return;
        const bool Show=(Racing || Convoy) && Speed>.03;
        if (Cloud->IsVisible()!=Show) Cloud->SetVisibility(Show);
        if (!Show) return;
        FVector Eye;
        FRotator View;
        if (auto* PC=Cast<APlayerController>(Pawn->GetController())) PC->GetPlayerViewPoint(Eye,View);
        else return;
        const FQuat Face=FRotationMatrix::MakeFromZ(-View.Vector()).ToQuat();
        SnowWake.Reset(96);
        for (int32 I=0; I<96; ++I)
        {
            const double Life=.31+.026*(I%9);
            const double U=FMath::Frac(Clock/Life+I*.618034);
            const double Side=I%2 ? 1. : -1.;
            const double Pace=Convoy ? .34 : 1.;
            const FVector Offset(-78.-Pace*Speed*Life*U*(530.+I%7*47.),
                Side*(39.+Pace*U*(28.+(I%11)*4.)),6.+Pace*490.*Life*Life*U*(1.-U));
            const double Size=(.019+.004*(I%7))*Speed*(1.-U*U);
            SnowWake.Emplace(Face,Frame.TransformPositionNoScale(Offset),FVector(Size*1.6,Size,Size));
        }
        Upload(Cloud,SnowWake);
    }

    // Separate the faint afterglow from the bright core. Both instance
    // arrays have constant sizes, even when some lights are hidden.
    void Glitter(const FVector& Centre, bool Clear, double Dt, bool Carrying)
    {
        Trails(Clear,Dt);
        Upload(Ribbons.Get(),TailLights);
        Lights.Reset(288+Total);
        // Keep a soft envelope around each winged mesh, including the pullers.
        for (int32 I=0; I<(Convoy ? Pullers : Total); ++I)
        {
            auto* C = Flyers[I].Get();
            const FVector P = C->GetComponentLocation()+C->GetUpVector()*(1.16*C->GetComponentScale().Z);
            const double Pulse = .84+.1*FMath::Sin(Clock*3.1+I)+.06*FMath::Sin(I*2.39996+Clock*7.7);
            const double Near = FMath::SmoothStep(58.,190.,FVector::Dist(P,Centre));
            const double Size = C->IsVisible() ? (.028+.042*Near)*C->GetComponentScale().Z*
                Pulse*(1.+Reply*.38)*(Lost && !Convoy ? .4 : 1.) : .00001;
            // Shift the halo just behind the face, preserving its features.
            Lights.Emplace(FQuat::Identity,P+(P-Centre).GetSafeNormal()*Size*53.,FVector(Size));
        }
        for (int32 I=0; !Convoy && I<288; ++I)
        {
            // Reuse the same batch for 48 satellites, 24 at the bow
            // and three fireflies around each of the eight lamp guides.
            const bool LanternFly=I%12==1;
            const bool Keep=I%4==0 || LanternFly;
            if (!Keep && Calm>=1.)
            {
                Lights.Emplace(FQuat::Identity,Base,FVector(.00001));
                continue;
            }
            const double Seed = I*2.399963;
            const double T = Seed + Clock*(.36+.031*(I%13))*(I%4 ? 1. : -1.);
            const double Pulse = .5+.5*FMath::Sin(Clock*(3.7+.23*(I%11))+Seed*5.);
            const double R = (138.+(I%27)*19.+28.*FMath::Sin(T*2.3))*(Lost ? .58 : 1.);
            FVector P = Centre + FVector(R*FMath::Cos(T),R*FMath::Sin(T),
                82.*FMath::Sin(Seed*3.1+T*1.6)+28.*FMath::Cos(Seed*4.8+Clock*2.3));
            // A smaller set swirls around the actual carriers and companions.
            const int32 Friend = I%3 == 0 ? (I/3)%(Pullers+Escorts) : -1;
            double Amount = Gather;
            if (Friend>=0 && Flyers[Friend]->IsVisible())
            {
                const double A = T*4.1;
                P = Flyers[Friend]->GetComponentLocation() +
                    FVector(20.*FMath::Cos(A),19.*FMath::Sin(A),9.+19.*FMath::Sin(A*1.7));
                if (Friend<Pullers) Amount = 1.;
                if (Friend==Pullers) Amount *= 1.-.84*Seat;
            }
            else P = FMath::Lerp(Base + FVector(0.,0.,174.),P,Gather);
            if (!Keep) Amount*=1.-Calm;
            else
            {
                const double A=Seed+.22*Clock;
                FVector Drift=I%3 ? Centre+FVector((238.+I%11*19.)*FMath::Cos(A),(212.+I%13*16.)*FMath::Sin(A),
                        110.+38.*FMath::Cos(1.8*A)+8.*(I%7)) :
                    Base+FVector(109.+59.*FMath::Sin(A),68.*FMath::Cos(A),132.+27.*FMath::Sin(2.*A));
                if (LanternFly)
                {
                    const auto* Guide=Flyers[Pullers+Escorts+(I/12)%8].Get();
                    if (Guide && Guide->IsVisible() && !Lost && !Joined)
                        Drift=Guide->GetComponentLocation()+FVector(31.*FMath::Cos(T),38.*FMath::Sin(T),
                            16.+30.*FMath::Sin(2.*T));
                }
                P=FMath::Lerp(P,Drift,Calm);
                Amount*=1.-.26*Calm;
            }
            if (Carrying) Amount *= .54*FMath::SmoothStep(48.,140.,FVector::Dist(P,Centre));
            const double Diameter = (3.+Pulse*6.4+(I%9==0 ? 4. : 0.))*(1.+Reply*.56)*(Lost ? .24 : 1.);
            Lights.Emplace(FQuat::Identity,P,FVector(FMath::Max(.00001,Diameter*Amount*.01)));
        }
        Upload(Stars.Get(),Lights);
    }

    void Fly(APawn* Pawn, const FVector& Centre, const FVector& Goal, double Dt, bool Snap,
             bool Carrying, const FVector& CarryStep)
    {
        const FVector Lead = Goal - Centre;
        int32 Companion=0;
        const FQuat View = (Carrying || NetReady) ? Pawn->GetViewRotation().Quaternion() : FQuat::Identity;
        for (int32 I = Pullers+1; I < Total; ++I)
        {
            auto* C = Flyers[I].Get();
            const bool Guest = I >= Total - Guests;
            if (Stored[I] || (Guest && !Joined) || Gather <= 0.)
            {
                if (C->IsVisible()) C->SetVisibility(false);
                continue;
            }
            const int32 Slot = I - Pullers;
            const int32 J = Slot - Escorts;
            const bool Scout = J>=0 && !Guest;
            const int32 Rank=(!Scout && !Guest) ? ++Companion : 0;
            const bool Carrier=Carrying && Rank>=1 && Rank<=8;
            const bool Curious=NetReady && !FirstBot && Rank==1;
            const bool RelayActive = Scout && Beacon!=INDEX_NONE;
            const bool Guide = Scout && !Focus.IsNone() && (!RelayActive || (J<2 && Lead.Size()<970.));
            const bool Guiding = RelayActive || Guide;
            const bool Keep=Guest || Carrier || (Rank>0 && Rank<=10) || (Guiding && J<(RelayActive ? 8 : 3));
            double& Weight=EscortWeight[I];
            const double Desired=Keep ? 1. : 1.-Calm;
            Weight=Snap ? Desired : FMath::FInterpConstantTo(Weight,Desired,Dt,Carrier ? 5. : 1.8);
            if (Weight<=0.)
            {
                if (C->IsVisible()) C->SetVisibility(false);
                continue;
            }
            const double T = Clock*(.39+.033*(Slot%11)) + Slot*2.39996;
            const double Radius = Lost ? 84.+12.*FMath::Cos(T) : 146.+(Slot%8)*36.+22.*FMath::Sin(T*1.7);
            FVector P = Centre + FVector(Radius*FMath::Cos(T), Radius*FMath::Sin(T),
                43.*FMath::Sin(T*1.72) + 16.*FMath::Cos(T*3.1) + (Guest ? 24. : 0.));
            // Slow, high arcs on either side of the player. These are world
            // orbits, so looking up still reveals the travelling companions.
            if (Calm>0.)
            {
                const double A=Slot*2.39996+Clock*(.19+.014*(Slot%4));
                const double R=222.+33.*(Slot%5);
                const FVector Overhead=Centre+FVector(R*FMath::Cos(A),R*FMath::Sin(A),
                    103.+26.*FMath::Sin(A*2.4)+18.*(Slot%3));
                P=FMath::Lerp(P,Overhead,Calm);
            }
            if (Carrier)
            {
                // Four on each side, from the shoulder to the raised cuff.
                // Keep the centre of the first-person view open.
                const int32 Row = (Rank-1)/2;
                const double Side = Rank%2 ? -1. : 1.;
                const double Beat = FMath::Sin(Clock*7.+Row*1.7);
                P = Centre + View.RotateVector(FVector(20.+12.*Row,Side*(26.+3.*Row+Beat),
                    -21.+Row*3.+3.*Beat));
            }
            else if (Curious)
            {
                // A curious escort passes across the net's reach. Delay
                // and steering still come from the normal flight solver.
                P=Centre+View.RotateVector(FVector(113.+6.*FMath::Cos(T*2.),
                    19.*FMath::Sin(Clock*1.08),10.*FMath::Sin(Clock*1.72)-5.));
            }
            else if (Guide)
            {
                const double Reach = FMath::Min(1., 870. / FMath::Max(Lead.Size(), 1.));
                const double A = Clock*(.83+.07*J)+J*2.39996;
                const double R = 39.+6.*(J%5);
                P = Centre + Lead * Reach + FVector(R*FMath::Cos(A),
                    R*FMath::Sin(A),32.*FMath::Sin(A*1.6));
                if (Reach < 1.) P.Z = FMath::Max(P.Z,Surface(Pawn,P-FVector(0.,0.,112.))+104.);
            }
            else if (RelayActive)
            {
                P=RelayPoint(J);
                // Rise above the sightline between posts, ease down at a lamp.
                P.Z+=78.*(1.-FMath::SmoothStep(240.,660.,FVector::Dist2D(P,Centre)));
            }
            if (Gather<1.) P = FMath::Lerp(Base+FVector(0.,0.,187.),P,Gather);
            // Turning a corner, changing interest or taking off must never
            // turn a large change in target into a single-frame jump.
            const bool Continue = !Snap && C->IsVisible();
            if (Continue && (Carrier || Racing || Curious))
            {
                // Advect with the lift itself. A follower limited to 425 cm/s
                // would drop behind the player during the 800 cm/s rescue.
                const FVector At = C->GetComponentLocation()-Avoid[I].Applied+CarryStep;
                P = At + ((P-At)*(1.-FMath::Exp(-16.*Dt))).GetClampedToMaxSize(1150.*Dt);
                Velocity[I] = FVector::ZeroVector;
            }
            else if (Continue)
            {
                const FVector At = C->GetComponentLocation()-Avoid[I].Applied;
                const double Limit = Gather<1. ? 605. : RelayActive ? 485. : 425.;
                const FVector Wanted = ((P-At)*5.2).GetClampedToMaxSize(Limit);
                Velocity[I] = FMath::Lerp(Velocity[I],Wanted,1.-FMath::Exp(-11.*Dt));
                P = At + Velocity[I]*Dt;
            }
            else Velocity[I] = FVector::ZeroVector;
            if (!Carrier && !Racing)
                P=Avoid[I].Divert(P,PlayerAt,PlayerVelocity,Right,Dt,I,!Continue);
            else Avoid[I]={};
            FRotator Face = (Centre-P).Rotation();
            Face.Pitch = FMath::Clamp(Face.Pitch, -12., 12.);
            Face.Roll = 16.*FMath::Sin(T*4.);
            if (!Carrier) Face.Yaw += 54.*FMath::Sin(T*1.43) + 26.*FMath::Cos(T*3.);
            const double Size = (Guiding ? 4.55 : Carrier || Curious ? 3.1 : 3.45+.35*(Slot%4)) * Gather * Weight * (1.+Reply*.23);
            const FQuat Q = Continue ? FQuat::Slerp(C->GetComponentQuat(),Face.Quaternion(),
                1.-FMath::Exp(-7.*Dt)) : Face.Quaternion();
            Pose(C, P, Q, FVector(Size));
        }
    }

    // Retire the jar display, including the pre-labelled jar and stand.
    // The original level actors come back when the play world is reset.
    void PrepareReds()
    {
        for (const auto& Ref : RedProps)
        {
            AActor* It=Ref.Get();
            if (!It || It->IsHidden()) continue;
            const auto* C=It->FindComponentByClass<UStaticMeshComponent>();
            UStaticMesh* Mesh=C ? C->GetStaticMesh() : nullptr;
            if (Mesh && Mesh->GetFName()==TEXT("SM_WLG_BotRed"))
                Reds.Add({Add(Mesh,TEXT("WLG_Red")),FVector::ZeroVector,false});
            Replaced.Add(It);
            It->SetActorHiddenInGame(true);
        }
        if (Reds.IsEmpty())
            if (auto* Bot=Prop(TEXT("BotRed")))
                Reds.Add({Add(Bot,TEXT("WLG_Red")),FVector::ZeroVector,false});
        for (int32 I=0; I<Reds.Num(); ++I)
            Reds[I].Home=FWLGForestStops::Notice()+FWLGForestStops::Normal()*47.+
                         FVector(78.,-97.,36.)*(I%2 ? 1. : -1.);
        UE_LOG(LogTemp,Display,TEXT("WLG_NET red=%d"),Reds.Num());
    }

    void RedFlight(const FVector& Eye,const FQuat& View,double Dt,bool Snap,const FVector& Shift,
                   const FWLGHunt& Quest)
    {
        using H=FWLGHunt::EStep;
        const FVector Sign=FWLGForestStops::Notice();
        const FVector Out=FWLGForestStops::Normal();
        const bool Speak=Quest.Step==H::Question || Quest.Step==H::Yes || Quest.Step==H::Invite;
        const bool Guide=Quest.Step==H::Lead;
        Teaching=Quest.Step==H::Bait;
        const bool Met=Quest.Asked==3 && !Quest.Talking();
        if (Met && NoticeBoard.IsValid() && !NoticeBoard->IsVisible())
        {
            FWLGForestStops::Hang(NoticeArm.Get(),NoticePin.Get());
            // Ad is authored from the nail, 42 cm above its bottom edge.
            Pose(NoticeBoard.Get(),Sign+FVector(0.,0.,44.),Out.Rotation().Quaternion(),FVector(2.1));
            WLGContact::Box(NoticeBoard.Get(),{0.,0.,-20.},{1.5,26.,22.});
            FWLGForestStops::Light(Rig.Get(),Sign+Out*86.+FVector(0.,0.,24.),1.8f);
            UE_LOG(LogTemp,Display,TEXT("WLG_TRAIL notice at %s"),*Sign.ToString());
        }
        for (int32 I=0; I<Reds.Num(); ++I)
        {
            FRed& R=Reds[I];
            const bool Visit=I==0 && (Speak || Guide || Teaching);
            const bool Local=Met && (!Quest.Lesson() || Quest.Step==H::Practice) &&
                             FVector::DistSquared(Eye,R.Home)<FMath::Square(2000.);
            const bool Show=!R.Stored && !Lost && !Joined && Gather>=1. && (Visit || Local);
            if (!Show)
            {
                if (R.Mesh->IsVisible()) R.Mesh->SetVisibility(false);
                continue;
            }
            const double A=Clock*1.6+I*UE_PI;
            FVector P=R.Home+FVector(24.*FMath::Cos(A),35.*FMath::Sin(A),16.*FMath::Sin(A*1.55));
            if (Speak)
                P=Eye+View.RotateVector(FVector(137.+9.*FMath::Cos(A),24.+12.*FMath::Sin(A),7.*FMath::Sin(A*1.55)));
            else if (Guide)
            {
                // Keep the guide within a few steps, then clear the print.
                const FVector Target=Sign+Out*42.+FVector(-48.,39.,36.);
                const FVector Ahead=(Target-Eye).GetClampedToMaxSize(285.);
                P=Eye+Ahead+FVector(-Ahead.Y,Ahead.X,0.).GetSafeNormal()*17.*FMath::Sin(A)
                           +FVector(0.,0.,12.*FMath::Cos(1.7*A));
            }
            else if (Teaching)
                P=Eye+View.RotateVector(FVector(111.+3.*FMath::Cos(A),-23.+5.*FMath::Sin(A),6.*FMath::Sin(A*1.55)-5.));
            const bool Flying=R.Mesh->IsVisible() && !Snap;
            const FVector From=Flying ? R.Mesh->GetComponentLocation()-R.Avoid.Applied :
                Visit && Speak ? Eye+View.RotateVector(FVector(165.,195.,84.)) : P;
            const FVector Lead=Visit && Flying ? Shift : FVector::ZeroVector;
            const double Rate=Speak || Guide ? 5. : 10.;
            P=From+Lead+((P-From-Lead)*(1.-FMath::Exp(-Rate*Dt))).GetClampedToMaxSize(485.*Dt);
            P=R.Avoid.Divert(P,PlayerAt,PlayerVelocity,Right,Dt,I,!Flying);
            Pose(R.Mesh.Get(),P,FRotator(3.,(Eye-P).Rotation().Yaw,13.*FMath::Sin(A)).Quaternion(),FVector(Visit ? 4.3 : 5.));
        }
    }

public:
    bool AtEdge(APawn* Pawn, double Metres) const
    {
        if (Metres<=0. || !Rig.IsValid() || !Sled.IsValid() || Gather<1. || Racing) return false;
        const FVector P=Pawn->GetActorLocation();
        const bool Halfway=Track.IsValid() && Forest.HalfwayToEdge(P.X,P.Y,NearestRoad.X,NearestRoad.Y);
        if (!Halfway && !Forest.AtEdge(P.X,P.Y,Metres)) return false;
        // Hold the final two metres even during a catch, a cut, or the
        // debounce. The capsule must stay over snow until the escort arrives.
        const FVector Safe(FMath::Clamp(P.X,Forest.MinX+200.,Forest.MaxX-200.),
                           FMath::Clamp(P.Y,Forest.MinY+200.,Forest.MaxY-200.),P.Z);
        if (!Safe.Equals(P)) Pawn->SetActorLocation(Safe,false);
        return !Lost && !Joined;
    }
    USplineComponent* RoadSpline() const { return Sled.IsValid() ? Track.Get() : nullptr; }
    double Tug=0.;
    const FTransform* SeatFrame=nullptr;
    FTransform Cart() const { return Sled->GetComponentTransform(); }
    const USceneComponent* CargoBed() const { return Sled.Get(); }

    // One roll per sweep, and only for a visible, reachable target. The
    // tow team, 1001 and the violet story guides keep their assigned roles.
    void TryNet(APawn* Pawn, FWLGFieldKit& Kit, const FTransform& Net)
    {
        if (!Rig.IsValid() || Lost || Joined || Gather<1.) return;
        // The GLB hoop is centred at +80.6 cm along local Z, with the
        // pocket extending down -X. Sweep between *rendered* poses.
        const FVector Centre=Net.TransformPosition(FVector(0.,0.,80.6));
        const FVector From=Kit.Stroke ? Centre : HoopFrom;
        HoopFrom=Centre;
        if (!Kit.Window()) return;
        const FVector Eye=Pawn->GetPawnViewLocation();
        const FVector Normal=Net.GetRotation().GetForwardVector();
        if (FVector::DotProduct(Centre-From,Normal)<=0.) return;
        double Best=0.;
        int32 Pick=INDEX_NONE;
        auto Consider=[&](UMeshComponent* M,int32 Index,bool Red)
        {
            if (!M || !M->IsVisible()) return;
            const FVector P=M->GetComponentLocation()+M->GetUpVector()*M->GetComponentScale().Z;
            const FVector Nearest=FMath::ClosestPointOnSegment(P,From,Centre);
            const FVector Gap=P-Nearest;
            const double Depth=FVector::DotProduct(Gap,Normal);
            const double Radial=(Gap-Normal*Depth).Size();
            if (FMath::Abs(Depth)>6. || Radial>20.+M->GetComponentScale().Z) return;
            const double Score=40.-Radial;
            if (Score<=Best || Pawn->GetWorld()->LineTraceTestByChannel(Eye,P,ECC_Visibility,
                FCollisionQueryParams(SCENE_QUERY_STAT(WLGNetSight),false,Pawn))) return;
            Pick=Index;
            Best=Score;
        };
        for (int32 I=0; I<Reds.Num(); ++I) Consider(Reds[I].Mesh.Get(),Total+I,true);
        // Keep the first lesson forgiving during a quick camera turn.
        // The real downswing still has to reach the guide's depth.
        if (Teaching && Pick==INDEX_NONE && Kit.Swing>=.27 && !Reds.IsEmpty() &&
            !Reds[0].Stored && Reds[0].Mesh->IsVisible()) Pick=Total;
        if (Pick==INDEX_NONE && Kit.HandledRed)
            for (int32 I=Pullers+1; I<Total-Guests; ++I) Consider(Flyers[I].Get(),I,false);
        if (Pick==INDEX_NONE) return;
        const bool Red=Pick>=Total;
        const double Chance=Kit.Chance(Red);
        const bool Got=Kit.Catch(Pick,Red,FMath::FRand());
        UE_LOG(LogTemp,Display,TEXT("WLG_NET hit=%d red=%d chance=%.2f caught=%d"),Pick,int32(Red),Chance,int32(Got));
        if (!Got) return;
        if (Red)
        {
            Reds[Pick-Total].Stored=true;
            Reds[Pick-Total].Mesh->SetVisibility(false);
        }
        else
        {
            Stored[Pick]=true;
            Flyers[Pick]->SetVisibility(false);
            History[Pick].Ready=false;
        }
    }

    void ResolveNet(APawn* Pawn, FWLGFieldKit& Kit, bool Commit)
    {
        const int32 Pick=Kit.Target;
        if (Pick<0) return;
        const bool Keep=Commit && Kit.Done() && Kit.Choice==FWLGFieldKit::EChoice::Jar;
        if (!Keep && Reds.IsValidIndex(Pick-Total)) Reds[Pick-Total].Stored=false;
        if (!Keep && Pick<Total)
        {
            Stored[Pick]=false;
            if (auto* C=Flyers[Pick].Get())
            {
                const FRotator View=Pawn->GetViewRotation();
                const FVector P=Pawn->GetPawnViewLocation()+View.RotateVector(FVector(166.,155.,72.));
                Pose(C,P,(Pawn->GetPawnViewLocation()-P).Rotation().Quaternion(),FVector(3.));
                Velocity[Pick]=View.RotateVector(FVector(42.,111.,44.));
            }
        }
        Kit.Finish(Commit);
        UE_LOG(LogTemp,Display,TEXT("WLG_NET result=%s stored=%d reds=%d"),Keep ? TEXT("jar") : TEXT("free"),Kit.Stored,Kit.Reds);
    }

    // Window time never advances the sled, relay, net or route solver.
    void LeaveCabin()
    {
        if (!Windows.Active()) return;
        Windows.Leave();
        if (Ribbons.IsValid()) Ribbons->SetVisibility(true);
        for (auto& Trace : History) Trace.Ready=false;
    }

    void AtWindows(APlayerController* PC,const FTransform* Room,float Dt,bool Quiet)
    {
        if (!Room || !PC || !Rig.IsValid() || Gather<=0. || Joined || Convoy) { LeaveCabin(); return; }
        auto* Source=Cast<USkeletalMeshComponent>(Flyers[0].Get());
        int Free=0;
        for (int I=Pullers+1;I<Total-Guests;++I) if (!Stored[I]) ++Free;
        FVector Eye;
        FRotator Rotation;
        PC->GetPlayerViewPoint(Eye,Rotation);
        const bool Start=!Windows.Active();
        Lights.Reset(48);
        if (!Windows.Tick(Rig.Get(),Source ? Source->GetSkeletalMeshAsset() : nullptr,
                Powder.IsValid() ? Powder->GetMaterial(0) : nullptr,Free,*Room,Eye,Rotation.Vector(),
                FMath::Clamp(double(Dt),0.,.10),Quiet,Lights)) { LeaveCabin(); return; }
        if (Start)
        {
            // Reserve the six pullers and 1001. Only free gold escorts take
            // the close-up poses. Never reveal a guest, red bot or stored fly.
            for (int I=Pullers+1;I<Total;++I)
                if (auto* C=Flyers[I].Get()) C->SetVisibility(false);
            if (Ribbons.IsValid()) Ribbons->SetVisibility(false);
            if (Powder.IsValid()) Powder->SetVisibility(false);
        }
        for (int I=0;I<=Pullers;++I)
            if (auto* C=Flyers[I].Get(); C && C->IsVisible())
                Lights.Emplace(FQuat::Identity,C->GetComponentLocation()+C->GetUpVector()*4.,FVector(.11));
        Upload(Stars.Get(),Lights);
    }

    void Reset()
    {
        Windows.Leave();
        for (auto& Weak : Replaced)
            if (auto* A = Weak.Get(); A && A->GetWorld() && !A->GetWorld()->bIsTearingDown)
                A->SetActorHiddenInGame(false);
        if (auto* A = Rig.Get(); A && A->GetWorld() && !A->GetWorld()->bIsTearingDown) A->Destroy();
        *this = FWLGSwarm{};
    }

    // The same tow team works through the jump and settles into SnowTow on landing.
    void Escape(APawn* Pawn, float DeltaTime, const FTransform& Frame, double T)
    {
        if (Failed || (!Rig.IsValid() && !Spawn(Pawn->GetWorld()))) return;
        const double Dt=FMath::Clamp(double(DeltaTime),0.,.1);
        Clock+=Dt;
        Gather=Calm=Hook=1.;
        Lost=Joined=Convoy=NetReady=false;
        Racing=true;
        ContactFrame(Pawn,Dt,true,false);
        Speed=FMath::SmoothStep(16.05,16.9,T)*(1.-FMath::SmoothStep(21.,21.65,T));
        const double Lift=FMath::SmoothStep(15.42,16.58,T)*(1.-FMath::SmoothStep(20.3,21.,T));
        Base=Frame.GetLocation();
        const FVector Centre=Base+FVector(0.,0.,95.);
        MoveSled(Frame,Dt);
        Hitch(Frame,117.+Lift*116.,Centre);
        for (int32 I=Pullers; I<Total; ++I)
        {
            if (Stored[I] || I>=Pullers+10)
            {
                Flyers[I]->SetVisibility(false);
                continue;
            }
            const double Side=I%2 ? 1. : -1.;
            const double A=Clock*3.1+I*2.39;
            const double Row=(I-Pullers)/2;
            const FVector Offset(-108.+Row*61.+9.*FMath::Cos(A),
                Side*(108.-Lift*42.+8.*FMath::Sin(A)),93.+35.*FMath::Sin(A*.73)+Lift*(18.+Row*8.));
            const FVector Pos=Base+Frame.TransformVectorNoScale(Offset);
            Pose(Flyers[I].Get(),Pos,(Centre-Pos).Rotation().Quaternion(),FVector(4.8));
            EscortWeight[I]=1.;
        }
        for (const FRed& R:Reds) R.Mesh->SetVisibility(false);
        SeatLight->SetVisibility(false);
        Lantern->SetVisibility(true);
        Spray(Pawn,Frame);
        Glitter(Centre,T<=.1,Dt,true);
    }

    // Keep the FT95 and the attached firewood alive across the white cut.
    // This is a story beat, independent of the debug weather override.
    void Storm(APawn* Pawn,float DeltaTime,bool Reposition=false)
    {
        if (Failed || !Pawn || DeltaTime<=0.f) return;
        if (!Rig.IsValid() && !Spawn(Pawn->GetWorld()))
        {
            Failed=true;
            UE_LOG(LogTemp,Warning,TEXT("WLG_SWARM missing storm sled"));
            return;
        }
        const double Dt=FMath::Min(double(DeltaTime),.1);
        Clock+=Dt;
        const FVector Foot=Pawn->GetActorLocation()-FVector::UpVector*Pawn->GetSimpleCollisionHalfHeight();
        const bool Snap=!Convoy || Reposition || FVector::DistSquared2D(Last,Foot)>165.*165.;
        if (!Convoy)
        {
            Convoy=Lost=true;
            // In the storm the logs fill the entire bed. Cover the cargo
            // and the handlebar with one continuous side, including on
            // slopes where three stepped boxes let the capsule ride up.
            if (Hull[0].IsValid())
            {
                Hull[0]->SetRelativeLocation(FVector(4.,0.,43.));
                Hull[0]->SetBoxExtent(FVector(93.,42.,43.));
            }
            Joined=Racing=NetReady=false;
            Focus=NAME_None;
            Hook=Gather=1.;
            Calm=Reply=Parking=0.;
            for (int32 I=Pullers; I<Total; ++I) Flyers[I]->SetVisibility(false);
            for (const FRed& R:Reds) R.Mesh->SetVisibility(false);
            SeatLight->SetVisibility(false);
            Lantern->SetVisibility(true);
            Lantern->SetIntensity(1.85f);
            Lantern->SetAttenuationRadius(236.f);
        }
        const FTransform Frame=SnowTow(Pawn,Foot,Dt,Snap);
        ContactFrame(Pawn,Dt,Snap,true);
        MoveSled(Frame,Dt,Snap);
        const FVector Centre=Pawn->GetPawnViewLocation();
        Hitch(Frame,121.,Centre);
        Spray(Pawn,Frame);
        Glitter(Centre,Snap,Dt,false);
    }

private:
    // At its original GLB scale the FT95 is 196 x 91.2 cm. It fits the
    // 99 cm opening but must clear the sill completely before turning.
    // Integral of smoothstep acceleration and deceleration, in centimetres.
    static FTransform HallPose(double Time)
    {
        constexpr double Radius=129., Bend=Radius*UE_DOUBLE_PI*.5;
        constexpr double Length=319.+Bend+52.;
        constexpr double Pace=Length/(6.30-1.60-.20-.55);
        auto Ramp=[](double T,double Duration)
        {
            const double U=FMath::Clamp(T/Duration,0.,1.);
            return Duration*U*U*U*(1.-.5*U);
        };
        const double Distance=Time<2. ? Pace*Ramp(Time-1.60,.40) :
            Time<5.20 ? Pace*(Time-1.80) : Length-Pace*Ramp(6.30-Time,1.10);
        double X=-684.+Distance,Y=0.,Heading=0.;
        if (Distance>319.)
        {
            // End derivatives match the two straight runs and curvature is
            // zero at both ends, including the last frame before parking.
            constexpr double K=UE_DOUBLE_PI*.5;
            auto Arc=[](double U)
            {
                return U*(K+U*U*(10.-6.*K+U*(8.*K-15.+U*(6.-3.*K))));
            };
            auto Slope=[](double U)
            {
                return K+U*U*(3.*(10.-6.*K)+U*(4.*(8.*K-15.)+5.*U*(6.-3.*K)));
            };
            const double U=FMath::Clamp((Distance-319.)/Bend,0.,1.);
            X=-365.+Radius*Arc(U);
            Y=Radius*(1.-Arc(1.-U))+FMath::Max(0.,Distance-319.-Bend);
            Heading=FMath::RadiansToDegrees(FMath::Atan2(Slope(1.-U),Slope(U)));
        }
        const double Lift=2.8*FMath::SmoothStep(1.86,2.29,Time)*(1.-FMath::SmoothStep(3.83,4.27,Time));
        return FTransform(FRotator(0.,Heading,0.),FVector(X,Y,-6000.+.21+Lift));
    }

public:
    void Home(APawn* Pawn,float DeltaTime,float Time,double Fire)
    {
        if (Failed || !Pawn || DeltaTime<=0.f) return;
        if (!Rig.IsValid() && !Spawn(Pawn->GetWorld())) { Failed=true; return; }
        const double Dt=FMath::Min(double(DeltaTime),.1);
        const bool Start=!InLoft;
        if (Start)
        {
            InLoft=Convoy=Lost=true;
            Joined=Racing=NetReady=false;
            Hook=Gather=1.;
            Reply=0.;
            for (int32 I=Pullers;I<Total;++I) Flyers[I]->SetVisibility(false);
            for (const FRed& R:Reds) R.Mesh->SetVisibility(false);
            if (Powder.IsValid()) Powder->SetVisibility(false);
            Lantern->SetVisibility(true);
            Lantern->SetAttenuationRadius(212.f);
            SeatLight->SetVisibility(true);
            SeatLight->SetAttenuationRadius(210.f);
            SeatLight->SetSourceRadius(33.f);
            SeatLight->SetLightColor(FLinearColor(.61f,.69f,1.f));
            UE_LOG(LogTemp,Display,TEXT("WLG_HOME FT95 entering pullers=%d"),Pullers);
        }
        const double T=FMath::Max(0.,double(Time));
        Clock+=Dt;
        Speed=.56*FMath::SmoothStep(1.6,2.,T)*(1.-FMath::SmoothStep(5.2,6.3,T));
        Calm=FMath::SmoothStep(5.,6.6,T);
        const FTransform Frame=HallPose(T);
        ContactFrame(Pawn,Dt,Start,T>=6.3);
        Base=Frame.GetLocation();
        MoveSled(Frame,Dt,Start);
        SeatLight->SetWorldLocation(Frame.TransformPosition(FVector(-52.,59.,131.)));
        SeatLight->SetIntensity(float(4.5-2.8*Calm));
        Lantern->SetIntensity(float(2.42-1.32*Calm));
        FVector Eye=Pawn->GetPawnViewLocation();
        FRotator Look;
        if (auto* PC=Cast<APlayerController>(Pawn->GetController())) PC->GetPlayerViewPoint(Eye,Look);
        Hitch(Frame,94.+12.*Speed,Eye,T,Fire);
        if (T>=7.05 && !Unhitched)
        {
            Unhitched=true;
            Rig->Tags.Remove(TEXT("WLG_Harnessed"));
            auto* Clip=Cast<UAnimSequence>(Chatter(TEXT("EmberGold"),TEXT("Hover")).TryLoad());
            for (int32 I=0;I<Pullers && Clip && Clip->GetPlayLength()>0.f;++I)
                if (auto* C=Cast<USkeletalMeshComponent>(Flyers[I].Get()))
                {
                    C->PlayAnimation(Clip,true);
                    C->SetPosition(FMath::Fmod(.21f*I,Clip->GetPlayLength()),false);
                    C->SetPlayRate(.88f+.035f*I);
                }
            UE_LOG(LogTemp,Display,TEXT("WLG_HOME FT95 parked %s"),*Base.ToString());
        }
        Glitter(Eye,Start,Dt,false);
    }

    void Tick(APawn* Pawn, float DeltaTime, bool Whiteout, bool Merged, FName Hint, const FVector& Goal,
              const FWLGPrologue& Flow, bool Speaking, bool LeadWalk, const FTransform* Dock = nullptr, bool Carrying = false, bool Frozen = false, bool Lure = false,
              const FWLGSledScene* Descent = nullptr, const FWLGHunt& Quest = {}, bool NeedBot = false)
    {
        if (Failed || !Pawn || DeltaTime <= 0.f) return;
        const bool Start = !Rig.IsValid();
        if (Start && !Spawn(Pawn->GetWorld()))
        {
            Failed = true;
            UE_LOG(LogTemp, Warning, TEXT("WLG_SWARM missing FT95 or chatters"));
            return;
        }
        const double Dt = FMath::Min(double(DeltaTime), .1);
        Clock += Dt;
        FVector Foot = Pawn->GetActorLocation();
        const auto* Capsule = Pawn->FindComponentByClass<UCapsuleComponent>();
        Foot.Z -= Capsule ? Capsule->GetScaledCapsuleHalfHeight() : 90.;
        const bool Snap = Start || FVector::DistSquared(Last, Foot) > 800.*800.;
        if (Whiteout) Hint = NAME_None;
        const bool Clear = Whiteout && !Lost;
        if (Start || Focus != Hint || Whiteout != Lost || Merged != Joined)
            UE_LOG(LogTemp, Display, TEXT("WLG_SWARM lost=%d merged=%d poi=%s"),
                int32(Whiteout), int32(Merged), *Hint.ToString());
        Focus = Hint;
        Lost = Whiteout;
        Joined = Merged;
        const double Intro=Flow.ClearingTime();
        Gather=FMath::SmoothStep(.1,2.94,Intro);
        Calm=FMath::SmoothStep(8.7,12.8,Intro);
        Hook=FMath::Clamp((Intro-FWLGPrologue::HitchAt)/(FWLGPrologue::PullAt-FWLGPrologue::HitchAt),0.,1.);
        Reply = FMath::FInterpTo(Reply,Speaking ? .7+.3*FMath::Sin(Clock*16.) : 0.,Dt,12.);
        const FVector CarryStep = Foot-Last;
        Racing=Descent!=nullptr;
        const bool PullingOut=Intro>=FWLGPrologue::PullAt && Intro<FWLGPrologue::OnRoadAt;
        ContactFrame(Pawn,Dt,Snap,!Racing && !Carrying && !Frozen && !PullingOut && !SeatFrame);
        if (Racing)
        {
            Base=Descent->Frame.GetLocation();
            Yaw=Descent->Frame.Rotator().Yaw;
            Speed=Descent->Run.Speed();
            RailPace={};
            Travel=Progress=Descent->Travel;
            // Hand the actual stopped frame to Follow. Keep the runners by
            // the steps until Denis walks back out onto the road.
            Parking=Descent->ParkedAtPorch() ? 1. : 0.;
            if (Parking>=1.) Berth=Descent->Frame;
            Last=Foot;
            OnRoad=AtBottom=true;
        }
        const FTransform Frame = SeatFrame ? *SeatFrame : Racing ? Descent->Frame : Intro<FWLGPrologue::OnRoadAt ? Clearing(Pawn,Foot,Intro,Start) :
            Frozen && !Start ? Sled->GetComponentTransform() :
            Follow(Pawn, Foot, Dt, Start, Snap, Dock);
        if (SeatFrame) { Last=Foot; Speed=0.; }
        if (Frozen) { Last=Foot; Speed=0.; AtBottom=true; }
        NetReady=Lure && !Lost && !Joined;
        FirstBot=NeedBot && !Reds.IsEmpty();
        MoveSled(Frame,Dt,Snap);
        const FVector Centre = Pawn->GetPawnViewLocation();
        RedFlight(Centre,Pawn->GetViewRotation().Quaternion(),Dt,Snap,CarryStep,Quest);
        Hitch(Frame,FMath::Clamp(Centre.Z-Foot.Z,130.,195.),Centre);
        Ride(Frame,Pawn,Centre,Dt);
        Spray(Pawn,Frame);
        if (Lantern->IsVisible() == Lost) Lantern->SetVisibility(!Lost);
        Relay(LeadWalk,Snap);
        Fly(Pawn, Centre, Goal, Dt, Snap || Clear, Carrying && !Lost && !Joined, CarryStep);
        Glitter(Centre,Snap || Clear,Dt,Carrying);
    }
};
