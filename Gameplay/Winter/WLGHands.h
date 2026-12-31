#pragma once

#include "CoreMinimal.h"
#include "WLGGait.h"
#include "Camera/CameraComponent.h"
#include "CollisionQueryParams.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Materials/MaterialInterface.h"
#include "Math/RotationMatrix.h"
#include "MeshDescription.h"
#include "StaticMeshAttributes.h"
#include "WLGGlove.h"
#include "WLGFieldKit.h"
#include "WLGJarLabel.h"
#include "WLGFlyingMitten.h"
#include "WLGPlayerBody.h"
#include "UObject/StrongObjectPtr.h"

// Local, headless first-person rig. World-sized boots/coat follow the capsule.
// The moving arms and tools use the camera's first-person near-depth transform.
// No actor searches, mesh builds or component registration in the pose loop.
class FWLGHands
{
    using FPart = TWeakObjectPtr<UStaticMeshComponent>;
    struct FSide
    {
        FPart Upper, Sleeve, Palm, Tool, Thigh, Shin, Boot;
        FWLGGlove Fingers;
        FWLGFlyingMitten Cloth;
        TWeakObjectPtr<UProceduralMeshComponent> Delivery, BareHand;
        FPart Courier, StaticCopy;
        bool Covered = false;
        FTransform PickupFrom = FTransform::Identity;
        bool FromWorld = false;
        double Lift = 0., Curl = 0.;
    };
    FSide Left, Right;
    FWLGPlayerBody BodyRig;
    TStrongObjectPtr<UStaticMesh> KnitPalm;
    double WelcomeTime = -1., WelcomePose = 0.;
    bool Welcomed = false, Rehearsal = false;
    bool IntroCamera = false;
    FPart Coat, Guest, Pins[2], Jar, Loop, HandJar, Captives[2], Lid, Pen, JarHinge;
    // Two red actors at the notice board and at most five successful gold catches.
    static constexpr int32 RedSlots=2, JarSlots=RedSlots+5;
    FPart Residents[JarSlots];
    double JarHold=0., Shake=0., Recoil=0.;
    FQuat JarTurn=FQuat::Identity;
    FWLGJarLabel Label;
    bool BeltNamed=false;
    double Press=0., Write=0., Letter=0., PresentJar=0.;
    double ShowCatch = 0., TowardJar = 0.;
    double DoorRaise=0., DoorHit=0.;
    bool TakingPicks=false, TakingTwig=false;
    bool Pinching = false;
    TWeakObjectPtr<APawn> Walker;
    TWeakObjectPtr<UCameraComponent> Camera;
    TWeakObjectPtr<UPointLightComponent> HandLight;
    TArray<TWeakObjectPtr<UPrimitiveComponent>> Parts;
    float OldScale = 1.f;
    bool OldEnabled = false, Shown = false, Ready = false;
    double Clock = 0., Step = 0., Pace = 0., Heat = 0., Inspect = 0., SweepTime = 1., NetTime = 0.;
    double CheckCuff = 0.;
    FVector Direction = FVector::ForwardVector;

    struct FRing
    {
        double Z, XRadius, YRadius, XOffset = 0.;
        int32 Fabric = 0; // colour of the band beginning at this ring
    };

    // A repeat of the little stag stitched around each wrist. The grid is
    // part of the sleeve itself, so there is no coplanar decal or alpha mask.
    static bool Stitch(int32 Row, int32 Column)
    {
        static constexpr const char* Rows[] = {
            "##..##..##..##..", "................", "...#.#...#.#....",
            "...#.#...#.#....", "...#########....", "..##########.#..",
            ".###.....#####..", "..#.......##....", ".........#..#...",
            "........##..##..", ".........#..#...", "##..##..##..##.."
        };
        return Rows[Row][Column % 16] == '#';
    }

    // Make each garment once, then instance the same meshes on both sides.
    // Axis +Z runs along the bone, +X points towards the front of the coat.
    static UStaticMesh* Sew(TArray<FRing> Rings, TArray<UMaterialInterface*> Fabric,
                            bool Cuff = false, bool Palm = false, FMeshDescription* PatternCopy = nullptr,
                            bool Closed = false)
    {
        int32 Pattern = -1;
        if (Cuff)
        {
            Pattern = Rings.Num();
            for (int32 I=0; I<=12; ++I)
            {
                const double R = 6.7 - .09*I + (I%2 ? .07 : 0.);
                Rings.Add(FRing{21. + .73*I, R, R+.17});
            }
            Rings.Add(FRing{30.4,5.75,5.9,0.,1});
            Rings.Add(FRing{31.,5.46,5.6,0.,1});
            Rings.Add(FRing{31.16,5.1,5.35});
            Rings.Add(FRing{31.04,4.75,5.03});
            Rings.Add(FRing{30.32,4.18,4.73});
            Rings.Add(FRing{29.64,3.54,4.24});
            Rings.Add(FRing{29.34,.1,.1});
        }
        FMeshDescription M;
        FStaticMeshAttributes A(M);
        A.Register();
        auto UV = A.GetVertexInstanceUVs();
        UV.SetNumChannels(1);
        auto XYZ = M.GetVertexPositions();
        auto Normals = A.GetVertexInstanceNormals();
        auto Tangents = A.GetVertexInstanceTangents();
        auto Signs = A.GetVertexInstanceBinormalSigns();
        auto Colors = A.GetVertexInstanceColors();
        TArray<FStaticMaterial> Slots;
        TArray<FPolygonGroupID> Groups;
        for (auto* Mat : Fabric)
        {
            if (!Mat) return nullptr;
            const auto Id = M.CreatePolygonGroup();
            Groups.Add(Id);
            A.GetPolygonGroupMaterialSlotNames()[Id] = Mat->GetFName();
            Slots.Emplace(Mat, Mat->GetFName());
        }
        const int32 Count = Palm ? 72 : 48;
        M.ReserveNewTriangles(Count * (Rings.Num()-1 + (Closed ? 1 : 0))*2);
        TArray<FVertexID> Vertices;
        auto Point = [&Rings, Count, Palm](int32 Row, int32 Col)
        {
            const FRing& R = Rings[Row];
            const double T = (2.*UE_DOUBLE_PI/Count)*Col;
            const double X = FMath::Cos(T), Y = FMath::Sin(T);
            // Rounded rectangular palm, raised ribs on the elastic cuff.
            const double Rib = Palm && R.Z<3.1 ? 1.+.032*FMath::Cos(T*24.) : 1.;
            const double Pad = Palm && R.Z>=4. ? 1.+.48*Y*Y : 1.;
            return FVector(R.XOffset + Rib*Pad*R.XRadius*X,Rib*R.YRadius*Y,R.Z);
        };
        for (int32 Row=0; Row<Rings.Num(); ++Row)
            for (int32 Col=0; Col<Count; ++Col)
            {
                const FVertexID Id = M.CreateVertex();
                Vertices.Add(Id);
                XYZ[Id] = FVector3f(Point(Row,Col));
            }
        auto Corner = [&](int32 Row, int32 Col)
        {
            const auto Id = M.CreateVertexInstance(Vertices[Row*Count + Col%Count]);
            const FVector Around = (Point(Row,Col+1)-Point(Row,Col-1)).GetSafeNormal();
            const FVector Along = Point(FMath::Min(Row+1,Rings.Num()-1),Col)-Point(FMath::Max(Row-1,0),Col);
            Normals[Id] = FVector3f(FVector::CrossProduct(Around,Along).GetSafeNormal());
            Tangents[Id] = FVector3f(Around);
            Signs[Id] = 1.f;
            Colors[Id] = FVector4f(1.f,1.f,1.f,1.f);
            UV.Set(Id,0,FVector2f(2.f*Col/Count,static_cast<float>(Rings[Row].Z/28.)));
            return Id;
        };
        for (int32 Row=0; Row<Rings.Num()-1; ++Row)
            for (int32 Col=0; Col<Count; ++Col)
            {
                const bool Thread = Cuff && Row>=Pattern && Row<Pattern+12 && Stitch(Row-Pattern,Col);
                const bool Patch = Palm && Rings[Row].Z>=4. && Col>=20 && Col<52;
                const auto Group = Groups[Thread ? 1 : Patch ? 2 : Rings[Row].Fabric];
                const FVertexInstanceID A0[] = {Corner(Row,Col),Corner(Row+1,Col),Corner(Row,Col+1)};
                const FVertexInstanceID A1[] = {Corner(Row,Col+1),Corner(Row+1,Col),Corner(Row+1,Col+1)};
                M.CreateTriangle(Group,A0);
                M.CreateTriangle(Group,A1);
            }
        if (Closed)
        {
            // Share the rim vertices with the side wall, but give each cap
            // its own flat normals and UVs. UE front faces wind clockwise.
            for (int32 Row : {0,Rings.Num()-1})
            {
                const FRing& R=Rings[Row];
                const float Z=Row==0 ? -1.f : 1.f;
                const FVertexID Centre=M.CreateVertex();
                XYZ[Centre]=FVector3f(float(R.XOffset),0.f,float(R.Z));
                auto CapCorner=[&](FVertexID Vertex)
                {
                    const auto Id=M.CreateVertexInstance(Vertex);
                    const FVector3f P=XYZ[Vertex];
                    Normals[Id]=FVector3f(0.f,0.f,Z);
                    Tangents[Id]=FVector3f(1.f,0.f,0.f);
                    Signs[Id]=Z;
                    Colors[Id]=FVector4f(1.f,1.f,1.f,1.f);
                    UV.Set(Id,0,FVector2f(P.X/28.f,P.Y/28.f));
                    return Id;
                };
                for (int32 Col=0; Col<Count; ++Col)
                {
                    const auto L=Vertices[Row*Count+Col];
                    const auto Rgt=Vertices[Row*Count+(Col+1)%Count];
                    const FVertexInstanceID Face[]={CapCorner(Centre),
                        CapCorner(Row==0 ? L : Rgt),CapCorner(Row==0 ? Rgt : L)};
                    M.CreateTriangle(Groups[R.Fabric],Face);
                }
            }
        }
        if (Palm)
        {
            // Blue Hour's raised snowflake and marigold knots follow the
            // curved back of the glove. They share its static mesh and slots.
            auto Surface = [&Rings](FVector2D P)
            {
                int32 I = 1;
                while (I<Rings.Num()-1 && Rings[I].Z<P.Y) ++I;
                const FRing& Lo = Rings[I-1];
                const FRing& Hi = Rings[I];
                const double T = (P.Y-Lo.Z)/(Hi.Z-Lo.Z);
                const double V = P.X/FMath::Lerp(Lo.YRadius,Hi.YRadius,T);
                const double X = FMath::Lerp(Lo.XOffset,Hi.XOffset,T) +
                    FMath::Lerp(Lo.XRadius,Hi.XRadius,T)*FMath::Sqrt(1.-V*V)*(1.+.48*V*V);
                return FVector(X+.04,P.X,P.Y);
            };
            auto Thread = [&](FVector2D From, FVector2D To, double Radius, int32 Material)
            {
                const FVector Start = Surface(From), Finish = Surface(To);
                const FVector Axis = (Finish-Start).GetSafeNormal();
                const FVector Width = FVector::CrossProduct(Axis,FVector::ForwardVector).GetSafeNormal();
                const FVector Out = FVector::CrossProduct(Width,Axis);
                constexpr int32 Steps = 12;
                FVertexInstanceID Ids[2][Steps];
                for (int32 Row=0; Row<8; ++Row)
                {
                    const double Latitude = (Row%4- (Row<4 ? 3 : 0))*(1.56/3.);
                    const FVector Center = Row<4 ? Start : Finish;
                    for (int32 J=0; J<Steps; ++J)
                    {
                        const double Angle = (2.*UE_DOUBLE_PI/Steps)*J;
                        const FVector Radial = Out*FMath::Cos(Angle)+Width*FMath::Sin(Angle);
                        const FVector N = Radial*FMath::Cos(Latitude)+Axis*FMath::Sin(Latitude);
                        const auto V = M.CreateVertex();
                        XYZ[V] = FVector3f(Center+Radius*N);
                        const auto Id = M.CreateVertexInstance(V);
                        Ids[Row%2][J] = Id;
                        Normals[Id] = FVector3f(N);
                        Tangents[Id] = FVector3f(FVector::CrossProduct(Axis,Radial));
                        Signs[Id] = 1.f;
                        Colors[Id] = FVector4f(1.f,1.f,1.f,1.f);
                        UV.Set(Id,0,FVector2f(float(J)/Steps,float(Row)/7.f));
                    }
                    if (Row==0) continue;
                    const auto* Prev = Ids[1-Row%2];
                    const auto* Next = Ids[Row%2];
                    for (int32 J=0; J<Steps; ++J)
                    {
                        const int32 K = (J+1)%Steps;
                        const FVertexInstanceID T0[] = {Prev[J],Next[J],Prev[K]};
                        const FVertexInstanceID T1[] = {Prev[K],Next[J],Next[K]};
                        M.CreateTriangle(Groups[Material],T0);
                        M.CreateTriangle(Groups[Material],T1);
                    }
                }
            };
            const FVector2D Center(0.,7.3);
            for (int32 I=0; I<6; ++I)
            {
                const double T = I*(UE_DOUBLE_PI/3.);
                const FVector2D Dir(FMath::Sin(T),FMath::Cos(T)), Branch(Dir.Y,-Dir.X);
                Thread(Center,Center+Dir*2.22,.136,1);
                for (double Side : {-1.,1.})
                    Thread(Center+Dir*1.16,Center+Dir*1.67+Branch*(Side*.53),.095,1);
            }
            for (double Z : {4.57,10.05})
                for (int32 I=-2; I<=2; ++I)
                    Thread(FVector2D(I*1.13,Z),FVector2D(I*1.13,Z+.055),.172,3);
        }
        auto* Mesh = NewObject<UStaticMesh>(GetTransientPackageAsObject(),NAME_None,RF_Transient);
        // Fast runtime builds skip the editor's texture-density pass.
        for (auto& Slot : Slots)
            if (!Slot.UVChannelData.bInitialized) Slot.UVChannelData=FMeshUVChannelInfo(1.f);
        Mesh->SetStaticMaterials(Slots);
        UStaticMesh::FBuildMeshDescriptionsParams Params;
        Params.bFastBuild = true;
        Params.bMarkPackageDirty = false;
        Params.bCommitMeshDescription = false;
        if (!Mesh->BuildFromMeshDescriptions({&M},Params)) return nullptr;
        if (PatternCopy) *PatternCopy = MoveTemp(M);
        return Mesh;
    }

    static UStaticMesh* Prop(const TCHAR* Key)
    {
        const FString Path = FString::Printf(TEXT("/Game/WLG_Story/Props/%s/SM_WLG_%s/StaticMeshes/SM_WLG_%s.SM_WLG_%s"),
                                             Key, Key, Key, Key);
        return LoadObject<UStaticMesh>(nullptr,*Path);
    }

    void Attach(UPrimitiveComponent* C, USceneComponent* Parent, bool Arm)
    {
        C->SetupAttachment(Parent);
        C->SetMobility(EComponentMobility::Movable);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetGenerateOverlapEvents(false);
        C->SetCanEverAffectNavigation(false);
        C->SetCastShadow(false);
        C->SetOnlyOwnerSee(true);
        C->SetHiddenInSceneCapture(true);
        C->SetVisibleInRayTracing(false);
        C->SetVisibility(false);
        if (Arm) C->SetFirstPersonPrimitiveType(EFirstPersonPrimitiveType::FirstPerson);
        C->RegisterComponent();
        Parts.Add(C);
    }

    UStaticMeshComponent* Add(UStaticMesh* Mesh, bool Arm = false)
    {
        APawn* P = Walker.Get();
        if (!Mesh || !P) return nullptr;
        auto* C = NewObject<UStaticMeshComponent>(P,NAME_None,RF_Transient);
        C->SetStaticMesh(Mesh);
        Attach(C,P->GetRootComponent(),Arm);
        return C;
    }

    static void Bone(const FPart& Piece, FVector Start, FVector End, FVector Front, double Length)
    {
        const FVector Axis = End-Start;
        const FQuat Q = FRotationMatrix::MakeFromZX(Axis,Front).ToQuat();
        Piece->SetWorldTransform(FTransform(Q,Start,FVector(1.,1.,Axis.Size()/Length)));
    }

    void Legs(const FSide& Side, double Sign, const FTransform& Feet, double Stride, FVector Slope, APawn* Grounded)
    {
        // One planted foot throughout the opposite boot's swing. The step
        // lengths match FWLGFootprints at both walking and running speeds.
        const double T = FMath::Fmod(Step + (Sign>0. ? 1. : 0.),2.);
        const double Swing = FMath::Max(0., T-1.);
        const double Travel = T<=1. ? .5-T : FMath::SmoothStep(0.,1.,Swing)-.5;
        const double Lift = FMath::Square(FMath::Sin(UE_DOUBLE_PI*Swing))*Pace;
        const FVector Hip(-14., Sign*10., 88.-Pace*FMath::Abs(FMath::Sin(Step*UE_DOUBLE_PI))*2.);
        FVector Foot = FVector(2., Sign*11.,0.) + Direction*(Stride*Pace*Travel);
        // A running boot can be over half a metre from the capsule. Use
        // its own contact on snow and steps, with the floor plane as fallback.
        double GroundZ=-FVector::DotProduct(Foot,Slope)/FMath::Max(.70,Slope.Z);
        if (Grounded)
        {
            const FVector At=Feet.TransformPosition(Foot);
            const FVector Up(0.,0.,72.);
            FHitResult Hit;
            if (Grounded->GetWorld()->LineTraceSingleByChannel(Hit,At+Up,At-Up,ECC_Pawn,
                    FCollisionQueryParams(SCENE_QUERY_STAT(WLGBoot),false,Grounded)) &&
                !Hit.bStartPenetrating && Hit.ImpactNormal.Z>=.71 &&
                FMath::Abs(Hit.ImpactPoint.Z-At.Z-GroundZ)<=35.)
            {
                GroundZ=Hit.ImpactPoint.Z-At.Z;
                Slope=Feet.GetRotation().UnrotateVector(Hit.ImpactNormal);
            }
        }
        Foot.Z=GroundZ+11.*Lift;
        const FQuat Shoe = FQuat::FindBetweenNormals(FVector::UpVector,Slope) *
                           FRotator(-7.*Lift,Sign*6.,0.).Quaternion();
        const FVector Ankle=Foot+Shoe.RotateVector(FVector(0.,0.,9.));
        const FVector Line = Hip-Ankle;
        const FVector Bend = FVector::VectorPlaneProject(FVector::ForwardVector,Line.GetSafeNormal()).GetSafeNormal();
        const FVector Knee = (Hip+Ankle)*.5 + Bend*FMath::Sqrt(FMath::Max(12., 41.*41.-Line.SizeSquared()*.25));
        const FVector Front = Feet.GetRotation().GetForwardVector();
        Bone(Side.Shin, Feet.TransformPosition(Ankle), Feet.TransformPosition(Knee), Front, 41.);
        Bone(Side.Thigh, Feet.TransformPosition(Knee), Feet.TransformPosition(Hip), Front, 41.);
        Side.Boot->SetWorldTransform(FTransform(Shoe,Foot) * Feet);
    }

    // Each item's pivot is its actual rest-pose socket, in UE centimetres.
    // The handheld set stays clear of the centre of the frame when idle.
    static FTransform Gear(bool Radio, double Raise, double Time)
    {
        if (Radio)
        {
            // Read the display by turning the speaker and lifting the grip.
            // Keep the cuff behind the fingers and clear of the near plane.
            const double U=FMath::SmoothStep(0.,1.,Raise);
            return FTransform(FRotator(-12.+34.*U,195.-2.*U,-5.+10.*U),
                              FVector(45.-1.5*U,-17.+6.75*U,-11.+5.35*U));
        }
        // Pivot the grip and ring on one radius. Differentiating the
        // shaft (-sin pitch, 0, cos pitch) for decreasing pitch gives
        // the opening normal (+X). Wind-up and recovery cannot catch.
        const double Lift=SwingWeight(Time);
        const double Cut=FMath::SmoothStep(.16,.42,Time);
        const double A=(51.+48.*Cut)*UE_DOUBLE_PI/180.;
        const double Yaw=-6.*UE_DOUBLE_PI/180.;
        const double Reach=19.*FMath::Sin(A);
        return FTransform(FRotator(-65.+Lift*(14.-48.*Cut),16.-22.*Lift,0.),
                          FVector(46.+Lift*(31.+Reach*FMath::Cos(Yaw)-46.),
                                  24.+Lift*(12.+Reach*FMath::Sin(Yaw)-24.),
                                  -10.+Lift*(19.*FMath::Cos(A))));
    }

    static double SwingWeight(double Time)
    {
        return FMath::SmoothStep(0.,.16,Time)*(1.-FMath::SmoothStep(.42,.75,Time));
    }

    // Both contact frames are measured from the pickup, matching the sound cue.
    static double Bounce(double Time)
    {
        return 1.65*FMath::Square(FMath::Sin(UE_DOUBLE_PI*FMath::Clamp((Time-1.315)/.235,0.,1.)));
    }

    static double ShowCuff(double Time)
    {
        return FMath::SmoothStep(.47,1.05,Time)*(1.-FMath::SmoothStep(1.95,2.52,Time));
    }

    static FRotator PinAngle(double Side, double Time)
    {
        const auto Tap = [Time](double Contact)
        {
            return FMath::SmoothStep(Contact,Contact+.036,Time) *
                  (1.-FMath::SmoothStep(Contact+.036,Contact+.14,Time));
        };
        const double Dip = Side>0. ? 5.*(Tap(1.315) + .75*Tap(1.55)) : 0.;
        return FRotator(-16.+Dip,0.,Side*8.);
    }

    // Clip onto the outer edge of the cuff so the jaws remain visible when
    // the wrist turns to align with the inclined net.
    static FTransform PinPose(const FTransform& Hand, double Side, double Time)
    {
        const FQuat Edge = FRotator(0.,-48.,0.).Quaternion();
        const FVector Anchor = Hand.TransformPosition(Edge.RotateVector(FVector(5.33,Side*1.1,-.55)));
        const FQuat Q = Hand.GetRotation()*Edge*PinAngle(Side,Time).Quaternion();
        return FTransform(Q,Anchor-Q.RotateVector(FVector(0.,0.,.8)*Hand.GetScale3D()),Hand.GetScale3D());
    }

    void Visitor(const FTransform& Hand, const FTransform& View, bool HasPegs)
    {
        HasPegs = HasPegs && WelcomeTime<0. && !Welcomed;
        const FTransform Inner = PinPose(Hand,1.,NetTime);
        for (auto& Pin : Pins)
            if (Pin->IsVisible()!=HasPegs) Pin->SetVisibility(HasPegs);
        if (HasPegs)
        {
            Pins[0]->SetWorldTransform(Inner*View);
            Pins[1]->SetWorldTransform(PinPose(Hand,-1.,NetTime)*View);
        }
        const bool Flying = HasPegs && NetTime > .40 && NetTime < 3.2;
        if (Guest->IsVisible()!=Flying) Guest->SetVisibility(Flying);
        if (!Flying) return;
        const double Arrival = 1.-FMath::SmoothStep(.4,1.315,NetTime);
        const double Away = FMath::SmoothStep(2.23,3.2,NetTime);
        // The upper corner of the inner peg's marigold handle.
        const FVector Perch = Inner.TransformPosition(FVector(1.28,.54,7.75));
        const FVector Arc(15.*Arrival+65.*Away, 29.*Arrival-42.*Away,
            19.*Arrival+Bounce(NetTime)+42.*Away+Arrival*3.*FMath::Sin(NetTime*14.));
        const double Turn = FMath::SmoothStep(2.05,2.52,NetTime);
        const FRotator Facing(10.-15.*Bounce(NetTime),-147.+138.*Turn,7.*FMath::Sin(NetTime*8.));
        const double Size = 1.-.999*FMath::SmoothStep(2.68,3.20,NetTime);
        Guest->SetWorldTransform(FTransform(Facing,Perch+Arc,FVector(Size))*View);
    }

    void Belt(const FTransform& Feet, bool Equipped)
    {
        const bool OnBelt=Equipped && !Pinching && JarHold<=.015;
        if (Jar->IsVisible()!=OnBelt) Jar->SetVisibility(OnBelt);
        if (Loop->IsVisible()!=Equipped) Loop->SetVisibility(Equipped);
        if (!Equipped) return;
        // The leather tab holds the jar by its metal lid hinge.
        const FVector Hinge(-4.,-13.,91.);
        const double Sway = Pace*FMath::Sin(UE_DOUBLE_PI*Step-.4);
        const FQuat Q = FRotator(-3.+2.6*Sway,0.,1.4*Sway).Quaternion();
        Loop->SetWorldTransform(FTransform(Hinge)*Feet);
        Jar->SetWorldTransform(FTransform(Q,Hinge-Q.RotateVector(FVector(-5.1,0.,16.1)))*Feet);
    }

    // Solve the two rigid links in the same frame as the wrist. Transporting
    // the elbow pole from +X avoids the flip of a projected pole when the
    // player looks down. The extra 1.5 cm reserve keeps the arm off full lock.
    static void SolveArm(double Sign, FVector Shoulder, FVector& Wrist, FVector& Elbow, FVector& Aim,
                         double Open = 0., double Overhand = 0., double Read = 0.)
    {
        FVector Delta = Wrist-Shoulder;
        Delta.X = FMath::Max(2.,Delta.X);
        const double Span = FMath::Clamp(Delta.Size(),26.,63.5);
        const FVector Axis = Delta.GetSafeNormal();
        Wrist = Shoulder+Axis*Span;
        // Open the left elbow as the speaker tilts. Otherwise the wrist limit
        // folds the radio back towards the lens at the end of inspection.
        const FVector CarryPole = Sign<0. ?
            FMath::Lerp(FVector(0.,-.74,-.67),FVector(0.,-1.,.60),Read) : FVector(0.,.95,-.31);
        const FVector RelaxedPole = FMath::Lerp(CarryPole,FVector(0.,Sign*.56,-.83),Open);
        const FVector Pole=FMath::Lerp(RelaxedPole,FVector(0.,1.,-.045),Overhand).GetSafeNormal();
        FVector Bend = Pole-(Axis+FVector::ForwardVector)*(FVector::DotProduct(Axis,Pole)/(1.+Axis.X));
        if (Overhand>0.)
        {
            // Choose the point on the elbow circle closest to a straight
            // continuation of the knuckles. Keep the outside pole on reach.
            const FVector Out = Axis*FVector::DotProduct(Axis,Aim)-Aim;
            const double Follow = Overhand*FMath::SmoothStep(.05,.4,FVector::DotProduct(Bend,Out));
            if (Follow>0.) Bend = FMath::Lerp(Bend,Out.GetSafeNormal(),Follow).GetSafeNormal();
        }
        const double Along = (Span*Span+34.*34.-31.*31.)/(2.*Span);
        Elbow = Shoulder+Axis*Along+Bend*FMath::Sqrt(34.*34.-Along*Along);

        if (Overhand>=1.) return; // Grip already fixed to the shaft.
        const FVector Forearm = (Wrist-Elbow).GetSafeNormal();
        const double Cos = FVector::DotProduct(Aim,Forearm);
        if (Cos<.8660254037844386) // 30 degrees of wrist flexion
        {
            const FVector Offset = (Aim-Forearm*Cos).GetSafeNormal();
            const FVector Limited = Offset.IsNearlyZero() ? Forearm : Forearm*.8660254037844386+Offset*.5;
            Aim = Overhand>0. ? FMath::Lerp(Limited,Aim,Overhand).GetSafeNormal() : Limited;
        }
    }

    // Back of the right hand faces out, thumb above the shaft.
    static double NetRoll(double Time)
    {
        return (49.+5.*SwingWeight(Time))*UE_DOUBLE_PI/180.;
    }

    static FVector NetShoulderOffset(double Cutting)
    {
        return FVector(-9.+3.*Cutting,-2.+Cutting,-3.+14.*Cutting);
    }

    void Arm(FSide& Side, double Sign, const FTransform& View, const FTransform& Body, bool Held, bool HasPegs)
    {
        const bool Radio = Sign<0.;
        const double Swing = Radio ? 0. : Sweep(SweepTime);
        const double Reach = FMath::SmoothStep(0.,.37,Side.Lift);
        const double Contact = FMath::SmoothStep(.25,.39,Side.Lift);
        const double Close = FMath::SmoothStep(.30,.81,Side.Lift)*(1.-FMath::SmoothStep(.45,.82,WelcomePose));
        const double Raise = FMath::SmoothStep(.39,1.,Side.Lift);
        Side.Curl = Held && Side.Covered && !Pinching ?
            (Side.FromWorld ? FMath::SmoothStep(.25,.45,Side.Lift) : FMath::SmoothStep(.06,.34,Side.Lift))
            *(1.-FMath::SmoothStep(.45,.82,WelcomePose)) : 0.;
        const double Lift = Raise*(1.-Raise)*4.;
        const double Strum = FMath::Sin(Step*UE_DOUBLE_PI)*Pace*Sign;
        const double Breath = .45*FMath::Sin(Clock*2.);
        const FVector Bob=FVector(.8*Strum,.55*Strum,Breath+.56*Pace*FMath::Cos(Step*UE_DOUBLE_PI*2.))*
                          (Radio ? 1.-.78*Inspect : 1.-SwingWeight(SweepTime));
        FTransform Item = Gear(Radio, Inspect, SweepTime);
        FVector Grip = Item.GetTranslation() + Bob;
        const FVector Socket = Radio ? FVector(0.,0.,5.) : FVector(0.,0.,HasPegs ? 13.5 : 10.5);
        double Scale = 1.;
        FQuat StartRotation = Item.GetRotation();
        if (Held && !Side.FromWorld)
        {
            const double Draw = FMath::SmoothStep(0.,1.,Side.Lift);
            const FQuat Stowed = (Radio ? FRotator(-6.,209.,-14.) : FRotator(-48.,72.,11.)).Quaternion();
            Item.SetRotation(FQuat::Slerp(Stowed,Item.GetRotation(),Draw));
            Grip=FMath::Lerp(FVector(22.,Sign*36.,-70.),Grip,Draw);
            StartRotation=Item.GetRotation();
        }
        else if (Held && Raise<1.)
        {
            // The first sample matches the world prop. Keep the arm at full
            // scale and roll the prop into a comfortable grip as we reach it.
            FVector Source(46.,Sign*17.,-24.);
            const FQuat Pickup = (Radio ? FRotator(-5.,185.,-4.) : FRotator(-18.,51.,-7.)).Quaternion();
            StartRotation = Pickup;
            if (Side.FromWorld)
            {
                const FVector Start = View.InverseTransformPosition(Side.PickupFrom.TransformPosition(Socket));
                const double Distance = FMath::Max(1.,Start.Size());
                const double Ratio = FMath::Min(1.,56./Distance);
                const double InFront = FMath::SmoothStep(.18,.67,Start.X/Distance)*FMath::SmoothStep(8.,30.,Start.X);
                Source = FMath::Lerp(Source,Start*Ratio,InFront);
                // Match the apparent size on the rack until the fingers
                // reach the handle. Bring the hoop forward only on lift.
                Scale = FMath::Lerp(1.,Ratio,InFront*(1.-(Radio ? Reach : Raise)));
                StartRotation = FQuat::Slerp(Pickup,View.GetRotation().Inverse()*Side.PickupFrom.GetRotation(),InFront);
            }
            Item.SetRotation(FQuat::Slerp(Radio ? Pickup : StartRotation,Item.GetRotation(),Raise));
            Grip = FMath::Lerp(Source,Grip,Raise)+FVector(3.*Lift,-Sign*6.*Lift,10.*Lift);
        }
        // The shaft points down from the wrist. Lift the entire grip for
        // both taps so the visitor's perch stays on screen at 21:9.
        if (HasPegs) Grip += FVector(1.,-7.5,10.)*ShowCuff(NetTime);
        // The finger row follows the long axis of each prop. The measured
        // offsets seat the 47 mm net grip and the rectangular radio separately.
        FQuat Align = FRotationMatrix::MakeFromXY(
            Radio ? FVector(0.,1.,0.) : FVector::ForwardVector,FVector(0.,0.,Sign)).ToQuat();
        const bool HoldingNet=Held && !Radio && !HasPegs;
        if (HoldingNet)
        {
            Align=FQuat(FVector::UpVector,NetRoll(SweepTime))*Align;
            if (Side.Covered) Align=Align*FQuat(FVector::ForwardVector,-FWLGFlyingMitten::Cant());
        }
        const FQuat Grasp = Item.GetRotation()*Align;
        // Centre the fist on the leather with the thumb resting along its
        // final winding, below the brass collar at 19.9 cm from the butt.
        const FVector SocketInHand = Radio ?
            (Side.Covered ? FWLGFlyingMitten::RadioSocket() : FVector(-6.1,0.,8.35)) :
            (HoldingNet && Side.Covered ? FWLGFlyingMitten::SaberSocket() :
            Side.Covered ? FWLGFlyingMitten::NetSocket()+FVector(0.,3.8,0.) : FVector(-4.85,0.,8.39));
        const FVector HeldWrist = Grip-Grasp.RotateVector(SocketInHand);
        const double Shiver = Heat*FMath::Sin(Clock*15.+Sign)*.48;
        const FVector AtFire(39.+Shiver,Sign*(13.5+1.6*FMath::Sin(Clock*2.)), -14.5+Breath+Shiver);
        const FQuat Palms = FRotationMatrix::MakeFromZX(
            FVector(.69,-Sign*.23,.68),FVector(-.83,Sign*.15,.38)).ToQuat();
        const FQuat Relax = FRotationMatrix::MakeFromZX(FVector(.27,-Sign*.05,-1.),FVector(0.,Sign,0.)).ToQuat();
        // Keep the cuff pose available for the peg animation.
        const double Check = HasPegs ? CheckCuff : 0.;
        const FVector Cuff = FVector(37.,16.,-15.5)+Bob;
        const FQuat Examine = FRotationMatrix::MakeFromZX(FVector(.76,.11,.61),FVector(-.95,.4,.31)).ToQuat();
        // A pickup starts in world space. Complete the turn into view space
        // before Contact starts transferring the tool to the fingers.
        const double Rap=Radio ? 0. : DoorRaise;
        const double Turn=Held ? (HasPegs ? 1. : FMath::SmoothStep(0.,.25,Side.Lift)) : FMath::Max(Heat,Check);
        const double Offer=FMath::SmoothStep(.45,1.,WelcomePose);
        const double BottleLift=Radio ? JarHold : 0.;
        const double Follow=FMath::Max(FMath::Max(ShowCatch,Rap),FMath::Max(Turn,FMath::Max(Offer,BottleLift)));
        const FTransform Space(FQuat::Slerp(Body.GetRotation(),View.GetRotation(),Follow),View.GetTranslation());
        // Relative pitch leaves a raised grip in its authored camera frame.
        // Tuck both ends of a relaxed arm beside the coat before solving IK.
        const double PitchDown=-FVector::DotProduct(View.GetRotation().GetForwardVector(),Space.GetRotation().GetUpVector());
        const double Tuck=FMath::SmoothStep(.16,.96,PitchDown);
        const FVector Hanging=FMath::Lerp(FVector(12.+10.*Strum,Sign*27.,-78.+2.*FMath::Abs(Strum)),
            FVector(-11.+3.*Strum,Sign*32.,-74.+FMath::Abs(Strum)),Tuck);
        FVector Wrist = Held ? FMath::Lerp(HasPegs ? Cuff : Hanging,HeldWrist,Reach) :
            FMath::Lerp(FMath::Lerp(Hanging,AtFire,Heat),Cuff,Check);
        FQuat Pose = Held ? FQuat::Slerp(HasPegs ? Examine : Relax,Grasp,Reach) :
            FQuat::Slerp(FQuat::Slerp(Relax,Palms,Heat),Examine,Check);
        if (WelcomePose>0.)
        {
            // Tools go below the lower edge before the hands come back open.
            const double Lower = FMath::SmoothStep(0.,.45,WelcomePose);
            const FVector Down(26.,Sign*23.,-69.);
            const FQuat Park = FRotationMatrix::MakeFromYZ(FVector(.15*Sign,.12,-Sign),FVector(1.,-Sign*.25,0.)).ToQuat();
            const FQuat Open = FRotationMatrix::MakeFromZX(
                FVector(.74,-Sign*.16,.67),FVector(-.67,Sign*.17,.74)).ToQuat();
            Wrist = FMath::Lerp(FMath::Lerp(Wrist,Down,Lower),FVector(39.,Sign*13.,-12.),Offer);
            Pose = FQuat::Slerp(FQuat::Slerp(Pose,Park,Lower),Open,Offer);
        }
        if (BottleLift>0.)
        {
            // Rotate about the centre of the closed jar, with the wrist
            // under its left edge. Keep the free hand at the side of the coat.
            const FVector Pivot(-.8,8.5,3.05);
            const FVector HeldAt(43.+.32*Recoil,-14.75+2.55*Shake,-3.1+.36*Recoil);
            const FQuat Cradle=FRotationMatrix::MakeFromZX(FVector(.7,.57,.45),FVector(0.,-1.,.1)).ToQuat();
            Wrist=FMath::Lerp(Wrist,HeldAt+Bob*.18+Pivot-JarTurn.RotateVector(Pivot),BottleLift);
            Pose=FQuat::Slerp(Pose,JarTurn*Cradle,BottleLift);
        }
        if (ShowCatch>0.)
        {
            FVector Target = Radio ? FVector(40.,-18.,-7.3)+FVector(-1.,5.,.8)*PresentJar :
                FVector(40.,16.,3.) + FVector(-3.,-9.,5.)*TowardJar;
            if (!Radio)
            {
                Target=FMath::Lerp(Target,FVector(40.,27.,-18.),PresentJar);
                Target=FMath::Lerp(Target,FVector(32.,7.+5.*(1.-Press),.65),Press);
                const FVector Tip=FWLGJarLabel::Tip(Letter);
                Target=FMath::Lerp(Target,FVector(29.,15.+Tip.Y,-6.+Tip.Z),Write);
            }
            const FQuat Bend = Radio ?
                FRotationMatrix::MakeFromZX(FVector(.7,.57,.45),FVector(0.,-1.,.1)).ToQuat() :
                FRotationMatrix::MakeFromZX(FVector(.24,-.96,.14),FVector(-.13,.14,1.)).ToQuat();
            Wrist=FMath::Lerp(Wrist,Target+Bob*.28,ShowCatch);
            Pose=FQuat::Slerp(Pose,Bend,ShowCatch);
        }
        if (Rap>0.)
        {
            // Lead with the knuckles. The shoulder, elbow and stitched mitten
            // still follow the same two-link solve as the rest of the game.
            const FQuat Fist=FRotationMatrix::MakeFromZX(
                FVector(.70,-.16,.69),FVector(.55,.38,-.55)).ToQuat();
            Wrist=FMath::Lerp(Wrist,FVector(32.+15.*DoorHit,13.-4.*DoorHit,-13.+5.*DoorHit),Rap);
            Pose=FQuat::Slerp(Pose,Fist,Rap);
            Side.Curl=FMath::Max(Side.Curl,.94*Rap);
        }
        // Solve once from the seated hand. The wrist follows the shaft,
        // never the reverse, so elbow flexion cannot roll the mouth sideways.
        const double Overhand=HoldingNet ?
            Reach*(1.-FMath::SmoothStep(.20,.45,WelcomePose))*(1.-ShowCatch)*(1.-Rap) : 0.;
        const double Cutting=HoldingNet ? SwingWeight(SweepTime)*Raise : 0.;
        FVector Shoulder(-8.-21.*Tuck,Sign*(23.+2.*Tuck),-21.-Tuck);
        if (Radio && Side.FromWorld)
            Shoulder+=FVector(6.,-9.,5.)*Reach*(1.-FMath::SmoothStep(.56,1.,Raise));
        if (Overhand>0.)
        {
            Shoulder+=NetShoulderOffset(Cutting)*Overhand;
            // Keep the original reach stop for the bare grip. The sleeve
            // can then clear the lens without extending the catch arc.
            if (!Side.Covered)
            {
                Wrist=Shoulder+(Wrist-Shoulder).GetClampedToMaxSize(63.5);
                Shoulder+=FVector(6.,4.,1.)*Overhand;
            }
            Shoulder+=FVector(0.,5.,-1.)*(Cutting*Overhand);
        }
        FVector Elbow, Aim=Pose.GetUpVector();
        const double Read=Radio && Held ? FMath::Lerp(Side.FromWorld ? .52*Reach : 0.,
            FMath::SmoothStep(0.,1.,Inspect),Raise)*(1.-ShowCatch) : 0.;
        SolveArm(Sign,Shoulder,Wrist,Elbow,Aim,Offer,Overhand,Read);
        if (Overhand<1.) Pose=FQuat::FindBetweenNormals(Pose.GetUpVector(),Aim)*Pose;
        const FTransform Carrier(Pose,Wrist);
        const bool ShowTool = Held && WelcomePose<=.45 && !Pinching && Rap==0.;
        if (ShowTool)
        {
            // Transfer to the corrected wrist without separating the shaft
            // from the fingers during swing, inspection or stowing.
            const FQuat Rest=FQuat::Slerp(FQuat::Slerp(StartRotation,Item.GetRotation(),Reach),
                                            Pose*Align.Inverse(),Contact);
            const FQuat ToolRotation=FQuat::Slerp(Rest,Item.GetRotation(),Cutting);
            const FVector Seat = FMath::Lerp(Grip,Carrier.TransformPosition(SocketInHand),Contact);
            Item = FTransform(ToolRotation,Seat-ToolRotation.RotateVector(Socket*Scale),FVector(Scale));
            Side.Tool->SetWorldTransform(Item * View);
        }
        const FVector Tip = Space.TransformPosition(Wrist);
        const FVector Joint = Space.TransformPosition(Elbow);
        const FVector Front = Space.GetRotation().GetUpVector();
        const FVector Root = Space.TransformPosition(Shoulder);
        Bone(Side.Upper,Root,Joint,Space.GetRotation().GetForwardVector(),34.);
        Bone(Side.Sleeve,Joint,Tip,Front,31.);
        const FTransform Hand(Pose,Wrist);
        Side.Palm->SetWorldTransform(Hand * Space);
        if (Side.Tool->IsVisible()!=ShowTool) Side.Tool->SetVisibility(ShowTool);
        const double Flex = Held ? .75*(1.-Reach)+.22*Offer :
            FMath::Lerp(.75,.18+.13*FMath::Sin(Clock*5.+Sign),Heat+Check-Heat*Check);
        if (Pinching && !Radio) Side.Fingers.Pose(Sign,.65,.1,0.,false,true);
        else if (!Side.Covered) Side.Fingers.Pose(Sign,FMath::Max(Close,Rap),Flex,Radio ? Inspect : Swing,
                                                false,false,false,HoldingNet && Rap==0.);
        if (!Radio) Visitor(Hand,Space,HasPegs);
    }

    static double Sweep(double Time)
    {
        // A small pull-back, quick pass through the centre, then settle.
        return -.14*FMath::SmoothStep(0.,.11,Time)
             + 1.14*FMath::SmoothStep(.11,.37,Time)
             - FMath::SmoothStep(.37,.75,Time);
    }

public:
    void Knock(double Raise,double Hit) { DoorRaise=Raise; DoorHit=Hit; }

    // The branch and the basket belong to the room. Keep this cutaway at
    // world depth so the fingers can pass both in front of and behind them.
    void HoldTwig(const FTransform& Grip, double Reach, double Curl, const FTransform& View=FTransform::Identity)
    {
        const bool Show=Reach>0. && !Shown && !Right.Covered;
        if (!Ready || (!Show && !TakingTwig) || !Right.BareHand.IsValid() || !Right.Upper.IsValid() ||
            !Right.Sleeve.IsValid() || !Right.Palm.IsValid()) return;
        if (TakingTwig!=Show)
        {
            TakingTwig=Show;
            UPrimitiveComponent* PartsInShot[]={Right.BareHand.Get(),Right.Sleeve.Get(),Right.Upper.Get()};
            for (auto* C : PartsInShot)
            {
                C->SetFirstPersonPrimitiveType(Show ? EFirstPersonPrimitiveType::None : EFirstPersonPrimitiveType::FirstPerson);
                C->SetOnlyOwnerSee(!Show);
                C->SetVisibility(Shown || Show);
            }
        }
        if (!Show) return;

        // Keep the finger row parallel to the stem and turn the hand about
        // it, so the knitted cuff stays below the fingers in the close-up.
        const FTransform Local=Grip.GetRelativeTransform(View);
        const FVector Across=-Local.GetRotation().GetRightVector();
        FVector Dorsal=FVector::CrossProduct(Across,Local.GetLocation()).GetSafeNormal();
        if (Dorsal.IsNearlyZero()) Dorsal=Local.GetRotation().GetUpVector();
        const FVector Forward=FVector::CrossProduct(Dorsal,Across);
        const FQuat Grasp=FRotationMatrix::MakeFromYZ(Across,.5*Forward+.8660254*Dorsal).ToQuat();
        // The final tangent of this cubic leads palm first into contact.
        // The extended fingertips clear the branch before they close.
        const FVector Arc=FMath::Lerp(FVector(-2.,-4.,22.),Grasp.GetForwardVector()*13.,Reach);
        const FVector Seat=FMath::Lerp(FVector(30.,36.,-43.),Local.GetLocation(),FMath::SmoothStep(0.,1.,Reach))
            + Arc*(3.*Reach*(1.-Reach));
        const FQuat Rest=FRotationMatrix::MakeFromZX(FVector(.83,-.31,.27),FVector::UpVector).ToQuat();
        const FQuat Pose=FQuat::Slerp(Rest,Grasp,Reach);
        const FVector Wrist=Seat-Pose.RotateVector(FVector(-3.9,0.,10.5));
        const FVector Forearm=FMath::Lerp(Pose.GetUpVector(),
            (Wrist-FVector(0.,22.,-22.)).GetSafeNormal(),.63).GetSafeNormal();
        const FVector Elbow=Wrist-31.*Forearm;
        // The elbow crosses the lower edge when Denis leans over the basket.
        const FVector Shoulder=Elbow-34.*(Elbow-FVector(-10.,26.,-26.)).GetSafeNormal();
        Bone(Right.Upper,View.TransformPosition(Shoulder),View.TransformPosition(Elbow),
             View.GetRotation().GetUpVector(),34.);
        Bone(Right.Sleeve,View.TransformPosition(Elbow),View.TransformPosition(Wrist),
             View.TransformVectorNoScale(Pose.GetForwardVector()),31.);
        Right.Palm->SetWorldTransform(FTransform(Pose,Wrist)*View);
        Right.Fingers.Pose(1.,Curl,.85,0.,false,false,true);
    }

    // Called after the normal first-person visibility pass. The cutaway
    // camera only needs the receiving forearm, at world scale.
    void TakePicks(const FTransform* Grip,double Curl,float Dt)
    {
        if (!Ready || (!Grip && !TakingPicks)) return;
        auto* Soft=Right.Delivery.Get();
        UPrimitiveComponent* Glove=Soft ? static_cast<UPrimitiveComponent*>(Soft) : Right.StaticCopy.Get();
        UPrimitiveComponent* Hand=Right.Covered ? Glove : Right.BareHand.Get();
        if (!Hand || !Right.Sleeve.IsValid() || !Right.Palm.IsValid()) return;
        const bool Show=Grip && !Shown;
        if (TakingPicks!=Show)
        {
            TakingPicks=Show;
            for (auto* C : {Hand,static_cast<UPrimitiveComponent*>(Right.Sleeve.Get())})
            {
                C->SetOnlyOwnerSee(!Show);
                C->SetVisibility(Shown || Show);
            }
        }
        if (!Show) return;
        const FVector Wrist=Grip->TransformPosition(-FWLGFlyingMitten::NetSocket());
        const FTransform Pose(Grip->GetRotation(),Wrist);
        const FVector Elbow=Wrist+Grip->TransformVectorNoScale(FVector(1.,-12.,-28.6));
        Bone(Right.Sleeve,Elbow,Wrist,FVector::UpVector,31.);
        Right.Palm->SetWorldTransform(Pose);
        if (!Right.Covered) Right.Fingers.Pose(1.,Curl,.1,0.);
        // The three handles fan out below the ring, wider than the net shaft.
        else if (Soft) Right.Cloth.Tick(Pose,FTransform::Identity,Dt,1.,.79*Curl);
        else Glove->SetWorldTransform(Pose);
    }
    void SetIntroCamera(bool Enabled) { IntroCamera = Enabled; }

    void Welcome(bool Preview)
    {
        if (Ready && (Preview || !Welcomed) && WelcomeTime<0.)
        {
            WelcomeTime = 0.;
            Rehearsal = Preview;
        }
    }

    bool Welcoming() const { return WelcomeTime>=0.; }

    void BeginPickup(bool Radio, const FTransform& Source)
    {
        FSide& Side = Radio ? Left : Right;
        Side.PickupFrom = Source;
        Side.FromWorld = true;
        Side.Lift = 0.;
    }

    bool Build(UWorld* World, APawn* Pawn)
    {
        Reset();
        if (!Pawn || !World || Pawn->GetWorld()!=World || !World->IsGameWorld()) return false;
        Walker = Pawn;
        Camera = Pawn->FindComponentByClass<UCameraComponent>();
        auto* L = Prop(TEXT("MittenL"));
        auto* R = Prop(TEXT("MittenR"));
        auto* Ranger = Prop(TEXT("Ranger"));
        auto* Net = Prop(TEXT("Net"));
        auto* Radio = Prop(TEXT("Radio"));
        auto* Shirt = Prop(TEXT("Shirt"));
        auto* Hearth = Prop(TEXT("Hearth"));
        if (!L || !R || !Ranger || !Net || !Radio || !Shirt || !Hearth) return false;
        auto* Skin = Ranger->GetMaterial(Ranger->GetMaterialIndex(TEXT("M_Fa_Skin")));
        auto* Nail = Ranger->GetMaterial(Ranger->GetMaterialIndex(TEXT("M_Fa_Chest")));
        if (!Skin || !Nail) return false;
        auto* Red = L->GetMaterial(L->GetMaterialIndex(TEXT("M_WinterKnit")));
        auto* Cream = L->GetMaterial(L->GetMaterialIndex(TEXT("M_Linen")));
        auto* Gold = L->GetMaterial(L->GetMaterialIndex(TEXT("M_Marigold")));
        auto* Check = Shirt->GetMaterial(Shirt->GetMaterialIndex(TEXT("M_Plaid")));
        auto* Ink = Hearth->GetMaterial(Hearth->GetMaterialIndex(TEXT("M_Graphite")));
        auto* Sole = Hearth->GetMaterial(Hearth->GetMaterialIndex(TEXT("M_Grip")));
        auto* Hide = Net->GetMaterial(Net->GetMaterialIndex(TEXT("M_Saddle")));

        // Keep clothing at world depth for sole contact and leave the
        // footprint projector on the ground, off the moving fabric.
        auto Garment=[](TArray<FRing> Rings,TArray<UMaterialInterface*> Fabric)
        {
            return Sew(MoveTemp(Rings),MoveTemp(Fabric),false,false,nullptr,true);
        };
        auto Wear=[this](UStaticMesh* Mesh)
        {
            auto* Piece=Add(Mesh);
            if (Piece) Piece->SetReceivesDecals(false);
            return Piece;
        };
        Coat = Wear(Garment({{0.,.1,.1},{1.,15.,20.},{3.,16.,22.,0.,1},{6.,16.,22.},
            {9.,15.,21.,0.,2},{14.,15.,21.},{19.,16.,22.},{40.,17.,24.},{54.,17.,25.},
            {60.,15.,23.,0.,1},{62.,10.,15.},{62.4,.1,.1}}, {Check,Red,Ink}));
        auto* Upper = Sew({{-4.,.1,.1},{-2.,7.,8.},{1.,10.,11.},{11.,9.2,9.3},
            {24.,8.8,9.},{27.,9.1,9.2},{32.,8.4,8.4},{36.,7.,7.},{39.,.1,.1}}, {Check});
        auto* Sleeve = Sew({{-4.,.1,.1},{-2.,7.,7.},{0.,8.5,8.8},{6.,8.8,8.9},
            {10.,8.,8.},{11.,8.4,8.5},{15.,7.4,7.6},{17.,7.8,7.9},{19.5,7.,7.1,0.,1}},
            {Red,Cream},true);
        FMeshDescription PatternCopy;
        KnitPalm.Reset(Sew({{-2.,.1,.1,0.,1},{-1.,3.55,4.2,0.,1},{-.2,3.8,4.55,0.,1},
            {.25,3.88,4.64,0.,1},{.65,3.85,4.6,0.,1},{1.4,3.74,4.55,0.,1},{2.5,3.65,4.48,0.,1},
            {2.8,3.67,4.51,0.,1},{3.1,3.6,4.37,0.,1},{3.45,3.1,4.04},{4.,2.55,4.06},
            {4.75,2.4,4.18,-.07},{5.45,2.31,4.3,-.12},{6.7,2.29,4.52,-.13},
            {7.8,2.26,4.64,-.14},{8.9,2.18,4.68,-.14},{9.5,2.07,4.59,-.13},
            {10.,1.95,4.4,-.08},{10.55,1.77,4.08},{11.,1.48,3.87},{11.35,1.21,3.37},
            {11.6,.68,2.76},{11.73,.1,.1}}, {Red,Cream,Hide,Gold},false,true,&PatternCopy));
        if (!KnitPalm.IsValid()) return false;
        auto* Thigh = Garment({{-5.,.1,.1},{-2.,7.,7.},{1.,8.3,8.2},{7.,8.6,8.3},
            {10.,8.,8.3},{27.,11.,10.},{39.,11.8,10.5},{45.,10.,10.},{49.,.1,.1}}, {Ink});
        auto* Shin = Garment({{0.,6.,6.},{10.,7.3,7.},{14.,8.,8.},{17.,7.5,7.7},
            {19.,8.2,8.1},{35.,7.4,7.},{38.,8.,8.},{40.,8.2,7.9},{45.,.1,.1}}, {Ink});
        auto* Boot = Garment({{0.,.1,.1,4.},{.3,15.,6.9,4.},{2.5,15.2,7.1,4.,1},
            {3.1,15.,6.9,4.,2},{4.,14.,6.4,4.,1},{6.8,13.8,6.35,4.},{8.,13.,6.3,3.8},
            {9.8,10.8,6.35,2.},{12.,8.8,6.3,.5},{16.5,7.8,6.6},{18.,8.7,7.4,0.,2},
            {21.,8.7,7.4},{21.3,7.4,6.1,0.,1},{19.8,7.1,5.9,0.,3}}, {Sole,Hide,Cream,Ink});
        for (FSide* Side : {&Left,&Right})
        {
            const bool IsLeft = Side==&Left;
            Side->Upper = Add(Upper,true);
            Side->Sleeve = Add(Sleeve,true);
            Side->Palm = Add(KnitPalm.Get(),true);
            const FProcMeshSection* Pocket = nullptr;
            if (Side->Palm.IsValid())
            {
                Side->Palm->SetStaticMesh(nullptr);
                Side->Palm->ComponentTags.Add(TEXT("WLG_Wrist"));
                auto* Fingers = NewObject<UProceduralMeshComponent>(Pawn,NAME_None,RF_Transient);
                Side->Fingers.Build(Fingers,IsLeft ? -1. : 1.,Skin,Nail);
                Side->BareHand = Fingers;
                Fingers->ComponentTags.Add(TEXT("WLG_BareHand"));
                Pocket = Fingers->GetProcMeshSection(3);
                Attach(Fingers,Side->Palm.Get(),true);
            }
            Side->Courier = Add(Prop(IsLeft ? TEXT("EmberGold") : TEXT("Ember1001")),true);
            auto* Fabric = NewObject<UProceduralMeshComponent>(Pawn,NAME_None,RF_Transient);
            // BlueHour names the mittens as viewed in the catalogue. In
            // wrist space the right thumb sits at +Y (the MittenL mesh).
            if (Side->Cloth.Build(Fabric,IsLeft ? R : L,KnitPalm.Get(),PatternCopy,Pocket,!IsLeft))
            {
                if (!IsLeft && Side->BareHand.IsValid())
                {
                    Side->Fingers.Wear(Red);
                    Side->Fingers.Pose(1.,1.,0.,0.,false,false,false,true);
                    Side->Cloth.FitNet(Side->BareHand->GetProcMeshSection(3),FWLGGlove::ThumbStart());
                    Side->Fingers.Wear(nullptr);
                    Side->Fingers.Pose(1.,0.,.75,0.);
                }
                Side->Delivery = Fabric;
                Fabric->ComponentTags.Add(TEXT("WLG_WornMitten"));
                Attach(Fabric,Pawn->GetRootComponent(),true);
            }
            else
            {
                Side->StaticCopy = Add(IsLeft ? R : L,true);
                if (Side->StaticCopy.IsValid()) Side->StaticCopy->ComponentTags.Add(TEXT("WLG_WornMitten"));
            }
            Side->Tool = Add(IsLeft ? Radio : Net,true);
            if (Side->Tool.IsValid()) Side->Tool->ComponentTags.Add(IsLeft ? TEXT("WLG_RadioHand") : TEXT("WLG_NetHand"));
            Side->Thigh = Wear(Thigh);
            Side->Shin = Wear(Shin);
            Side->Boot = Wear(Boot);
        }
        Guest = Add(Prop(TEXT("Ember1001")),true);
        auto* Peg = Prop(TEXT("Peg"));
        for (auto& Pin : Pins) Pin = Add(Peg,true);
        // The original prop has a closed lid and printed kraft paper. Keep
        // the belt model, and articulate the matching 11 cm jar in close-up.
        auto* Bottle=Prop(TEXT("Jar"));
        if (!Bottle) return false;
        auto* Glass=Bottle->GetMaterial(Bottle->GetMaterialIndex(TEXT("M_Jar_SodaLime")));
        auto* Rim=Bottle->GetMaterial(Bottle->GetMaterialIndex(TEXT("M_Jar_Nickel")));
        auto* Seal=Bottle->GetMaterial(Bottle->GetMaterialIndex(TEXT("M_Jar_Seal")));
        Jar=Add(Bottle);
        if (Jar.IsValid()) Jar->SetMaterial(Bottle->GetMaterialIndex(TEXT("M_Jar_Kraft")),Glass);
        HandJar=Add(Sew({{0.,.1,.1},{.12,4.9,4.9},{.6,5.45,5.45},{1.,5.5,5.5},
            {12.,5.5,5.5},{13.,5.24,5.24},{13.95,4.5,4.5},{14.2,4.5,4.5,0.,1},
            {14.4,4.65,4.65},{14.95,4.5,4.5},{15.15,4.83,4.83},{15.55,4.83,4.83},
            {15.65,4.3,4.3},{15.35,4.19,4.19}}, {Glass,Rim}),true);
        Lid=Add(Sew({{-.5,.1,.1},{-.45,4.8,4.8},{-.12,4.92,4.92,0.,1},
            {.12,4.95,4.95},{.32,4.8,4.8},{.6,4.72,4.72,0.,2},{1.35,4.46,4.46},
            {1.52,4.1,4.1},{1.53,.1,.1}}, {Seal,Rim,Glass}),true);
        Pen=Add(Sew({{0.,.065,.065},{.4,.15,.15},{.6,.32,.32,0.,1},
            {1.4,.49,.49},{1.65,.53,.53,0.,0},{9.,.53,.53,0.,2},
            {9.25,.58,.58},{12.7,.58,.58},{12.9,.05,.05}}, {Ink,Cream,Red}),true);
        auto* Decal=NewObject<UProceduralMeshComponent>(Pawn,NAME_None,RF_Transient);
        Label.Build(Decal,Cream,Ink);
        Attach(Decal,Pawn->GetRootComponent(),true);
        JarHinge=Add(Sew({{-1.65,.12,.12},{-1.6,.41,.41},{1.6,.41,.41},{1.65,.12,.12}},{Rim}),true);
        auto* RedFlyer=Prop(TEXT("BotRed"));
        auto* GoldFlyer=Prop(TEXT("EmberGold"));
        for (int32 I=0;I<JarSlots;++I)
            Residents[I]=Add(I<RedSlots ? RedFlyer : GoldFlyer,true);
        Captives[0]=Add(GoldFlyer,true);
        Captives[1]=Add(RedFlyer,true);
        if (HandJar.IsValid()) HandJar->ComponentTags.Add(TEXT("WLG_JarHand"));
        for (auto& Captive : Captives)
            if (Captive.IsValid()) Captive->ComponentTags.Add(TEXT("WLG_Captive"));
        Loop = Add(Sew({{-3.,1.,2.,-3.1},{-1.,1.3,2.,-.3},{1.,1.3,2.,-.3},
                        {2.8,1.,2.,-2.},{4.,1.,2.,-4.}}, {Hide}));
        if (Parts.Num()!=33+JarSlots)
        {
            UE_LOG(LogTemp,Warning,TEXT("WLG_HANDS incomplete outfit"));
            Reset();
            return false;
        }
        if (auto* Eye = Camera.Get())
        {
            OldScale = Eye->FirstPersonScale;
            OldEnabled = Eye->bEnableFirstPersonScale;
            Eye->SetFirstPersonScale(.46f);
            Eye->SetEnableFirstPersonScale(true);
        }
        // Local bounce on the first-person knit. Keep it off the environment
        // beyond arm's reach and out of the shadow atlas.
        auto* Soft=NewObject<UPointLightComponent>(Pawn,NAME_None,RF_Transient);
        Soft->SetupAttachment(Pawn->GetRootComponent());
        Soft->SetMobility(EComponentMobility::Movable);
        Soft->SetIntensityUnits(ELightUnits::Candelas);
        Soft->SetIntensity(.043f);
        Soft->SetAttenuationRadius(68.f);
        Soft->SetLightColor(FLinearColor(1.f,.83f,.64f));
        Soft->SetCastShadows(false);
        Soft->SetVisibility(false);
        Soft->RegisterComponent();
        HandLight=Soft;
        BodyRig.Build(Pawn);
        Ready = true;
        return true;
    }

    void PutOn(FSide& Side, bool Wear = true)
    {
        Side.Covered = Wear;
    }

    void Deliver(FSide& Side, double Sign, const FTransform& View, double D)
    {
        // The small companion arrives first, followed by 1001. The cuff
        // clears the fingertips, then slides down the hand to the wrist.
        const double T = WelcomeTime - (Sign>0. ? .62 : 0.);
        const bool Flying = WelcomeTime>=0. && T>=0. && T<3.96;
        const bool Carry = Flying && T<2.77;
        auto* Soft = Side.Delivery.Get();
        UPrimitiveComponent* Item = Soft ? static_cast<UPrimitiveComponent*>(Soft) : Side.StaticCopy.Get();
        const bool Worn = Side.Covered && !(Sign>0. && Pinching);
        const bool Show = Carry || Worn;
        if (Item->IsVisible()!=Show) Item->SetVisibility(Show);
        if (Side.BareHand->IsVisible()==Worn) Side.BareHand->SetVisibility(!Worn);
        if (Side.Courier->IsVisible()!=Flying) Side.Courier->SetVisibility(Flying);
        if (!Flying && !Show) return;
        const FTransform Hand = Side.Palm->GetComponentTransform().GetRelativeTransform(View);
        // Keep the courier's actual fabric, thumb and embroidery. Once fitted
        // the cuff stays seated while the fingers can curl around a tool.
        if (Worn && !Carry)
        {
            if (Soft) Side.Cloth.Tick(Hand,View,D,1.,Side.Curl,Sign<0.,Sign>0. && Side.Lift>0. && DoorRaise==0.);
            else Item->SetWorldTransform(Side.Palm->GetComponentTransform());
        }
        if (!Flying) return;
        const double Travel = FMath::SmoothStep(.04,1.63,T);
        const double Align = FMath::SmoothStep(1.34,2.18,T);
        const double Slide = FMath::SmoothStep(2.18,2.77,T);
        const double Entry = 1.-FMath::SmoothStep(0.,1.16,T);
        const FVector Hover(62.+(1.-Travel)*179.,Sign*(19.+68.*(1.-Travel)+205.*Entry+5.*FMath::Sin(T*4.)),
                            12.+(1.-Travel)*25.+2.4*FMath::Sin(T*5.2));
        const FQuat Down = FRotationMatrix::MakeFromZX(FVector(.16,-Sign*.13,-1.),FVector(-1.,0.,0.)).ToQuat();
        const FQuat Rot = FQuat::Slerp(Down,Hand.GetRotation(),Align);
        const FVector Wrist = Hand.TransformPosition(FVector(0.,0.,19.*(1.-Slide)));
        const FTransform Cuff(Rot,FMath::Lerp(Hover,Wrist,Align));
        if (Carry)
        {
            if (Soft) Side.Cloth.Tick(Cuff,View,D,Slide);
            else Item->SetWorldTransform(Cuff*View);
        }
        const double Leave = FMath::SmoothStep(2.78,3.96,T);
        const FVector Peg = Cuff.TransformPosition(FVector(3.8,0.,2.4));
        const FVector P = Peg + FVector(104.*Leave,Sign*56.*Leave,62.*Leave);
        Side.Courier->SetWorldTransform(FTransform(FRotator(4.*FMath::Sin(12.*T),180.-Sign*23.,Sign*8.),
                                                  P,FVector(1.-.999*Leave))*View);
    }

    FTransform NetPose() const
    {
        return Right.Tool.IsValid() ? Right.Tool->GetComponentTransform() : FTransform::Identity;
    }

    void JarMotion(const FWLGFieldKit& Kit)
    {
        JarHold=FWLGFieldKit::Ease(Kit.JarLift);
        const double A=Kit.ShakePhase*UE_DOUBLE_PI;
        const double Envelope=Kit.ShakePhase<1. ? JarHold*FMath::Square(FMath::Sin(A)) : 0.;
        Shake=Envelope*FMath::Sin(5.*A);
        Recoil=Envelope*FMath::Cos(5.*A);
        JarTurn=FRotator(-2.*Recoil,3.*Shake,7.*Shake).Quaternion();
    }

    // Only committed catches belong in the jar. Incoming wings still use
    // Captives until ResolveNet commits the player's decision.
    void Contents(const FWLGFieldKit& Kit,bool Show,const FTransform& Bottle)
    {
        const int32 Reds=FMath::Clamp(Kit.Reds,0,RedSlots);
        const int32 Gold=FMath::Clamp(Kit.Stored-Kit.Reds,0,JarSlots-RedSlots);
        const int32 Top=(Reds+Gold+1)/2;
        for (int32 I=0;I<JarSlots;++I)
        {
            auto* C=Residents[I].Get();
            if (!C) continue;
            const bool Red=I<RedSlots;
            const bool Visible=Show && (Red ? I<Reds : I-RedSlots<Gold);
            if (C->IsVisible()!=Visible) C->SetVisibility(Visible);
            if (!Visible) continue;
            // Keep two clear windows above and below the paper band.
            // Smaller groups use more of the glass. The larger red mesh
            // has a different pivot and wingspan from the gold one.
            const int32 Index=Red ? I : Reds+I-RedSlots;
            const bool High=Index<Top;
            const int32 Count=High ? Top : Reds+Gold-Top;
            const int32 Column=High ? Index : Index-Top;
            const double Width=FMath::Min(3.12,6.6/Count);
            const double Size=Width/(Red ? 2.52 : 2.136);
            const double A=Clock*(2.15+.18*Index)+2.4*Index;
            const double Drift=.13*FMath::Sin(A)-.31*Recoil-.16*Shake;
            const double Y=(Column+.5-.5*Count)*(8./Count)+Drift;
            const double Z=(High ? 11.42 : 3.03)+.14*FMath::Cos(1.37*A)+.21*Shake;
            const FQuat Face=FRotator(4.*FMath::Sin(A),173.+12.*FMath::Cos(A),
                5.*FMath::Sin(2.*A)-9.*Recoil).Quaternion();
            const FVector Centre(.42+.24*FMath::Cos(A),Y,Z);
            const FVector Base=Centre-Face.RotateVector(FVector(0.,0.,(Red ? 1.26 : 1.065)*Size));
            C->SetWorldTransform(FTransform(Face,Base,FVector(Size))*Bottle);
        }
    }

    void DisplayCatch(const FWLGFieldKit& Kit, const FTransform& View)
    {
        const bool Catching=Pinching && ShowCatch>.015;
        const bool Show=Catching || JarHold>.015;
        if (HandJar->IsVisible()!=Show) HandJar->SetVisibility(Show);
        if (Lid->IsVisible()!=Show) Lid->SetVisibility(Show);
        if (JarHinge->IsVisible()!=Show) JarHinge->SetVisibility(Show);
        const bool Draw=Catching && Write>.01;
        if (Pen->IsVisible()!=Draw) Pen->SetVisibility(Draw);
        if (BeltNamed!=(Kit.Stored>0))
        {
            BeltNamed=Kit.Stored>0;
            const int32 Paper=Jar->GetMaterialIndex(TEXT("M_Jar_Kraft"));
            const int32 Glass=Jar->GetMaterialIndex(TEXT("M_Jar_SodaLime"));
            Jar->SetMaterial(Paper,Jar->GetStaticMesh()->GetMaterial(BeltNamed ? Paper : Glass));
        }
        for (int32 I=0; I<2; ++I)
            if (Captives[I]->IsVisible()!=(Catching && int32(Kit.Red)==I))
                Captives[I]->SetVisibility(Catching && int32(Kit.Red)==I);
        if (!Show)
        {
            Contents(Kit,false,FTransform::Identity);
            Label.Tick(false,FTransform::Identity,0.,0.);
            return;
        }
        // The belt hinge starts below frame. The jar rises with the left
        // mitten. The opposite hand holds only the tips of the wings.
        const FVector L = View.InverseTransformPosition(Left.Palm->GetComponentLocation());
        const FVector JarBase=L+JarTurn.RotateVector(FVector(-.8,8.5,-5.7));
        const FTransform Bottle=FTransform(JarTurn,JarBase)*View;
        Contents(Kit,true,Bottle);
        HandJar->SetWorldTransform(Bottle);
        Label.Tick(true,Bottle,Kit.Sticker(),Kit.Ink());
        const double Open=Catching ? FMath::SmoothStep(.44,.8,Kit.Age)*(1.-FMath::SmoothStep(.67,.95,Kit.Resolve)) : 0.;
        const FQuat Tilt=FRotator(-116.*Open,0.,0.).Quaternion();
        JarHinge->SetWorldTransform(FTransform(FRotator(0.,0.,90.),FVector(4.78,0.,15.64))*Bottle);
        Lid->SetWorldTransform(FTransform(Tilt,FVector(4.78,0.,15.98)-Tilt.RotateVector(FVector(4.78,0.,0.)))*Bottle);
        if (!Catching) return;
        const FVector Pin = View.InverseTransformPosition(
            Right.Palm->GetComponentTransform().TransformPosition(FVector(-5.96,3.26,9.66)));
        if (Draw)
        {
            const FVector Tip=FMath::Lerp(Pin+FVector(2.,-3.,-4.),JarBase+FWLGJarLabel::Tip(Letter),Write);
            const FVector Axis=(Pin-Tip).GetSafeNormal();
            Pen->SetWorldTransform(FTransform(FRotationMatrix::MakeFromZ(Axis).ToQuat(),Tip)*View);
        }
        const bool Store = Kit.Choice==FWLGFieldKit::EChoice::Jar;
        const double Go = FMath::SmoothStep(Store ? .33 : .04,.72,Kit.Resolve);
        const double T = Kit.Age;
        const FQuat Twist = FRotator(14.*FMath::Sin(T*22.),177.+26.*FMath::Sin(T*14.),
                                      21.*FMath::Cos(T*19.)).Quaternion();
        const double Size = (Kit.Red ? 2.45 : 2.85)*(Store ? 1.-Go*.31 : 1.);
        const FVector Root = Pin-Twist.RotateVector(FVector(0.,-.97,1.23)*Size);
        const FVector End = Store ? JarBase+FVector(-2.2,Kit.Reds>0 ? -1.9 : 0.,9.45) : Pin+FVector(128.,154.,74.);
        FVector Pos = FMath::Lerp(Root,End,Go);
        if (Store)
        {
            // Pass the open mouth before lowering the captive. Never slide
            // through the side wall or the label.
            const double Over=FMath::SmoothStep(0.,.59,Go);
            Pos=FMath::Lerp(Root,JarBase+FVector(0.,0.,19.),Over);
            Pos=FMath::Lerp(Pos,End,FMath::SmoothStep(.59,1.,Go));
            Pos.Z+=Go*.45*FMath::Sin(T*11.);
        }
        else Pos.Z+=17.*FMath::Sin(UE_PI*Go);
        Captives[int32(Kit.Red)]->SetWorldTransform(FTransform(Twist,Pos,FVector(Size))*View);
    }

    void Tick(APlayerController* PC, APawn* Pawn, float Dt, bool Visible, bool Warm, FWLGFieldKit& Kit, const FWLGSledRun* Ride = nullptr)
    {
        if (!Ready || !PC || !Pawn || Dt<=0.f) return;
        const bool HideExternal = IntroCamera; // Rebuilding for a replacement pawn resets state.
        if (Walker.Get()!=Pawn)
        {
            const bool Equipped = Welcomed || (Welcoming() && !Rehearsal);
            if (!Build(Pawn->GetWorld(),Pawn)) return;
            if (Equipped) { PutOn(Left); PutOn(Right); Welcomed = true; }
        }
        BodyRig.SetGloves(Welcomed || Ride!=nullptr);
        BodyRig.Tick(PC, HideExternal, Ride);
        if (Visible!=Shown)
        {
            for (const auto& Ref : Parts) if (auto* C = Ref.Get()) C->SetVisibility(Visible);
            Shown = Visible;
        }
        const bool Lit=Shown && !HideExternal && (DoorRaise>0. || Welcoming() || Kit.Busy() || Kit.ShowNet() ||
            Kit.ShowRadio() || Kit.ShowJar() || Kit.JarLift>0. || Right.Lift>0. || Left.Lift>0.);
        if (HandLight.IsValid() && HandLight->IsVisible()!=Lit) HandLight->SetVisibility(Lit);
        if (!Shown) return;
        const double D = FMath::Min(.1,double(Dt));
        const double Speed = Pawn->GetVelocity().Size2D();
        const double Stride = FWLGGait::Stride(Speed);
        const auto* MovingBody=Cast<ACharacter>(Pawn);
        const bool Airborne=MovingBody && MovingBody->GetCharacterMovement()->IsFalling();
        Clock += D;
        if (!Airborne) Step = FMath::Fmod(Step + Speed*D/Stride, 2.);
        Pace = FMath::FInterpTo(Pace,Airborne ? 0. : FMath::Clamp(Speed/150.,0.,1.),D,10.);
        Heat = FMath::FInterpConstantTo(Heat,Warm ? 1. : 0.,D,2.5);
        const bool HasNet = Kit.HasNet;
        const double End=Kit.EndTime()-.03;
        Pinching = Kit.Busy() && Kit.Age>=.29 && Kit.Resolve<End;
        ShowCatch = FMath::SmoothStep(.29,.76,Kit.Age)*(1.-FMath::SmoothStep(End-.22,End,Kit.Resolve));
        const double Naming=Kit.Labelling() ? Kit.Resolve : 0.;
        PresentJar=FMath::SmoothStep(.72,1.1,Naming);
        Press=FMath::SmoothStep(.88,1.4,Naming)*(1.-FMath::SmoothStep(1.51,1.82,Naming));
        Write=FMath::SmoothStep(1.51,1.88,Naming)*(1.-FMath::SmoothStep(3.50,3.94,Naming));
        Letter=Kit.Ink();
        TowardJar = Kit.Choice==FWLGFieldKit::EChoice::Jar ? FMath::SmoothStep(0.,.36,Kit.Resolve) : 0.;
        auto LiftTool = [D](FSide& Side,bool Show,double Pickup)
        {
            Side.Lift=FMath::Clamp(Side.Lift+(Show ? D/(Side.FromWorld ? Pickup : .36) : -D/.28),0.,1.);
            if (Side.Lift>=1. || !Show) Side.FromWorld=false;
        };
        const bool Clear=Kit.JarLift<=0.;
        LiftTool(Left,Clear && Kit.ShowRadio(),.84);
        LiftTool(Right,Clear && Kit.ShowNet(),.88);
        Kit.MoveJar(D,Left.Lift<=0. && Right.Lift<=0.);
        JarMotion(Kit);
        // A wide lens includes the sides of the sleeves. Guard the near
        // plane in first-person depth only, preserving size and world grips.
        if (auto* Cam=Camera.Get())
        {
            const float Wide=FMath::Clamp((Cam->FieldOfView-76.f)/34.f,0.f,1.f);
            const float Raised=FMath::SmoothStep(0.f,.24f,float(FMath::Max(Left.Lift,Right.Lift)));
            const float Guard=.28f*Wide*FMath::Max(Raised,float(FMath::Max(DoorRaise,WelcomePose)));
            const float Depth=.46f+FMath::Max(Guard,FMath::Max(.34f*float(FMath::Max(ShowCatch,JarHold)),.14f*float(Heat)));
            if (!FMath::IsNearlyEqual(Cam->FirstPersonScale,Depth))
            {
                Cam->SetFirstPersonScale(Depth);
                if (auto* Soft=HandLight.Get())
                    Soft->SetIntensity(.043f*FMath::Square(Depth/.46f));
            }
        }
        Inspect = FMath::FInterpConstantTo(Inspect,Kit.Inspect && !Kit.Busy() ? 1. : 0.,D,3.8);
        Kit.StartStroke(Right.Lift>=1.);
        SweepTime = Kit.Swing+Kit.Age;
        NetTime = HasNet ? FMath::Min(NetTime+D,4.) : 0.;
        const FRotator Look = PC->GetControlRotation();
        const FQuat Yaw = FRotator(0.,Look.Yaw,0.).Quaternion();
        const FVector Eye = Camera.IsValid() ? Camera->GetComponentLocation() : Pawn->GetPawnViewLocation();
        const FTransform View(Look,Eye), Body(Yaw,Eye);
        if (Lit && HandLight.IsValid()) HandLight->SetWorldLocation(View.TransformPosition(FVector(5.,0.,9.)));
        APawn* Grounded=nullptr;
        double Drop = 90.;
        FVector Slope = FVector::UpVector;
        if (const ACharacter* Player = Cast<ACharacter>(Pawn))
        {
            const auto& Floor = Player->GetCharacterMovement()->CurrentFloor;
            Drop = Player->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
            if (Floor.IsWalkableFloor())
            {
                if (!HideExternal && !Ride && !Airborne) Grounded=Pawn;
                Drop += FMath::Clamp(double(Floor.GetDistanceToFloor()),0.,5.);
                Slope = Yaw.UnrotateVector(Floor.HitResult.ImpactNormal);
            }
        }
        if (Speed>5.) Direction = Yaw.UnrotateVector(Pawn->GetVelocity()).GetSafeNormal2D();
        const FTransform Feet(Yaw,Pawn->GetActorLocation()-FVector(0.,0.,Drop));
        if (WelcomeTime>=0.)
        {
            WelcomeTime += D;
            WelcomePose = FMath::SmoothStep(.08,1.32,WelcomeTime)*
                          (1.-FMath::SmoothStep(3.94,5.16,WelcomeTime));
            // Replaying shot 3 restores the prior inventory while both
            // wrists are below frame, without consuming the real meeting.
            if (Rehearsal && WelcomeTime>=.64 && WelcomeTime<1.)
            {
                PutOn(Left,false);
                PutOn(Right,false);
            }
            if (WelcomeTime>=2.77 && WelcomeTime<4.55) PutOn(Left);
            if (WelcomeTime>=3.39 && WelcomeTime<4.55) PutOn(Right);
            if (Rehearsal && WelcomeTime>=4.55)
            {
                PutOn(Left,Welcomed);
                PutOn(Right,Welcomed);
            }
            if (WelcomeTime>=5.16)
            {
                if (!Rehearsal) Welcomed = true;
                WelcomeTime = -1.;
            }
        }
        // The eye sits ahead of the chest so the toes remain visible in a
        // downward glance. The garment ends below the neck, clear of the lens.
        Coat->SetWorldTransform(FTransform(FVector(-18.,0.,80.)) * Feet);
        Belt(Feet,HasNet && !HideExternal && !Kit.Lowered);
        Legs(Left,-1.,Feet,Stride,Slope,Grounded);
        Legs(Right,1.,Feet,Stride,Slope,Grounded);
        Arm(Left,-1.,View,Body,Left.Lift>0.,false);
        Arm(Right,1.,View,Body,Right.Lift>0.,false);
        DisplayCatch(Kit,View);
        Deliver(Left,-1.,View,D);
        Deliver(Right,1.,View,D);
    }

    void Reset()
    {
        if (Ready && Camera.IsValid())
        {
            Camera->SetFirstPersonScale(OldScale);
            Camera->SetEnableFirstPersonScale(OldEnabled);
        }
        for (const auto& Ref : Parts)
            if (auto* C = Ref.Get(); C && C->GetWorld() && !C->GetWorld()->bIsTearingDown)
                C->DestroyComponent();
        if (auto* Light=HandLight.Get(); Light && Light->GetWorld() && !Light->GetWorld()->bIsTearingDown)
            Light->DestroyComponent();
        BodyRig.Reset();
        *this = FWLGHands{};
    }
};
