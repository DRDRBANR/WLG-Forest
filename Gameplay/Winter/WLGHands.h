#pragma once

#include "CoreMinimal.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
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

// Local, headless first-person rig. World-sized boots/coat follow the capsule.
// The moving arms and tools use the camera's first-person near-depth transform.
// No actor searches, mesh builds or component registration in the pose loop.
class FWLGHands
{
    using FPart = TWeakObjectPtr<UStaticMeshComponent>;
    struct FSide
    {
        FPart Upper, Sleeve, Mitten, Tool, Thigh, Shin, Boot;
        double Lift = 0.;
    };
    FSide Left, Right;
    FPart Coat, Guest, Pins[2], Jar, Loop;
    TWeakObjectPtr<APawn> Walker;
    TWeakObjectPtr<UCameraComponent> Camera;
    TArray<FPart> Parts;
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
                            bool Cuff = false)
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
            Rings.Add(FRing{31.,5.46,5.6});
            Rings.Add(FRing{31.2,.1,.1});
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
        const int32 Count = Cuff ? 48 : 24;
        M.ReserveNewTriangles(Count * (Rings.Num()-1)*2);
        TArray<FVertexID> Vertices;
        auto Point = [&Rings, Count](int32 Row, int32 Col)
        {
            const FRing& R = Rings[Row];
            const double T = (2.*UE_DOUBLE_PI/Count)*Col;
            return FVector(R.XOffset + R.XRadius*FMath::Cos(T),R.YRadius*FMath::Sin(T),R.Z);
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
                const auto Group = Groups[Thread ? 1 : Rings[Row].Fabric];
                const FVertexInstanceID A0[] = {Corner(Row,Col),Corner(Row+1,Col),Corner(Row,Col+1)};
                const FVertexInstanceID A1[] = {Corner(Row,Col+1),Corner(Row+1,Col),Corner(Row+1,Col+1)};
                M.CreateTriangle(Group,A0);
                M.CreateTriangle(Group,A1);
            }
        auto* Mesh = NewObject<UStaticMesh>(GetTransientPackageAsObject(),NAME_None,RF_Transient);
        Mesh->SetStaticMaterials(Slots);
        UStaticMesh::FBuildMeshDescriptionsParams Params;
        Params.bFastBuild = true;
        Params.bMarkPackageDirty = false;
        Params.bCommitMeshDescription = false;
        return Mesh->BuildFromMeshDescriptions({&M},Params) ? Mesh : nullptr;
    }

    static UStaticMesh* Prop(const TCHAR* Key)
    {
        const FString Path = FString::Printf(TEXT("/Game/WLG_Story/Props/%s/SM_WLG_%s/StaticMeshes/SM_WLG_%s.SM_WLG_%s"),
                                             Key, Key, Key, Key);
        return LoadObject<UStaticMesh>(nullptr,*Path);
    }

    UStaticMeshComponent* Add(UStaticMesh* Mesh, bool Arm = false)
    {
        APawn* P = Walker.Get();
        if (!Mesh || !P) return nullptr;
        auto* C = NewObject<UStaticMeshComponent>(P,NAME_None,RF_Transient);
        C->SetupAttachment(P->GetRootComponent());
        C->SetMobility(EComponentMobility::Movable);
        C->SetStaticMesh(Mesh);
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
        return C;
    }

    static void Bone(const FPart& Piece, FVector Start, FVector End, FVector Front, double Length)
    {
        const FVector Axis = End-Start;
        const FQuat Q = FRotationMatrix::MakeFromZX(Axis,Front).ToQuat();
        Piece->SetWorldTransform(FTransform(Q,Start,FVector(1.,1.,Axis.Size()/Length)));
    }

    void Legs(const FSide& Side, double Sign, const FTransform& Feet, double Stride, FVector Slope)
    {
        // One planted foot throughout the opposite boot's swing. The step
        // lengths match FWLGFootprints at both walking and running speeds.
        const double T = FMath::Fmod(Step + (Sign>0. ? 1. : 0.),2.);
        const double Swing = FMath::Max(0., T-1.);
        const double Travel = T<=1. ? .5-T : FMath::SmoothStep(0.,1.,Swing)-.5;
        const double Lift = FMath::Square(FMath::Sin(UE_DOUBLE_PI*Swing))*Pace;
        const FVector Hip(-14., Sign*10., 88.-Pace*FMath::Abs(FMath::Sin(Step*UE_DOUBLE_PI))*2.);
        FVector Foot = FVector(2., Sign*11.,0.) + Direction*(Stride*Pace*Travel);
        Foot.Z = 11.*Lift - FMath::Clamp(FVector::DotProduct(Foot,Slope)/FMath::Max(.72,Slope.Z),-15.,15.);
        const FVector Ankle = Foot + FVector(0.,0.,9.);
        const FVector Line = Hip-Ankle;
        const FVector Bend = FVector::VectorPlaneProject(FVector::ForwardVector,Line.GetSafeNormal()).GetSafeNormal();
        const FVector Knee = (Hip+Ankle)*.5 + Bend*FMath::Sqrt(FMath::Max(12., 41.*41.-Line.SizeSquared()*.25));
        const FVector Front = Feet.GetRotation().GetForwardVector();
        Bone(Side.Shin, Feet.TransformPosition(Ankle), Feet.TransformPosition(Knee), Front, 41.);
        Bone(Side.Thigh, Feet.TransformPosition(Knee), Feet.TransformPosition(Hip), Front, 41.);
        const FQuat Shoe = FQuat::FindBetweenNormals(FVector::UpVector,Slope) *
                           FRotator(-7.*Lift,Sign*6.,0.).Quaternion();
        Side.Boot->SetWorldTransform(FTransform(Shoe,Foot) * Feet);
    }

    // Each item's pivot is its actual rest-pose socket, in UE centimetres.
    // The handheld set stays clear of the centre of the frame when idle.
    static FTransform Gear(bool Radio, double Raise, double Swing)
    {
        if (Radio)
            return FTransform(FRotator(14.+7.*Raise,156.+14.*Raise,-5.+3.*Raise),
                              FVector(45.-4.*Raise,-17.+7.*Raise,-13.7+10.*Raise));
        return FTransform(FRotator(-67.-13.*Swing,27.-49.*Swing,4.-21.*Swing),
                          FVector(46.+7.*Swing,19.-22.*Swing,-13.5+9.5*Swing));
    }

    // Both contact frames are measured from the pickup, matching the sound cue.
    static double Bounce(double Time)
    {
        return 1.65*FMath::Square(FMath::Sin(UE_DOUBLE_PI*FMath::Clamp((Time-1.315)/.235,0.,1.)));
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

    // The mitten shortens when it curls. Move the pair of FX_Jaw anchors
    // with FX_Peg, but keep the wooden pegs full-size as the cloth stretches.
    static FTransform PinPose(const FTransform& Hand, double Side, double Time)
    {
        const FVector Anchor = Hand.TransformPosition(FVector(3.8,Side*1.1,2.4));
        const FQuat Q = Hand.GetRotation()*PinAngle(Side,Time).Quaternion();
        return FTransform(Q,Anchor-Q.RotateVector(FVector(0.,0.,.8)));
    }

    void Visitor(const FTransform& Hand, const FTransform& View, bool HasPegs)
    {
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
        if (Jar->IsVisible()!=Equipped) Jar->SetVisibility(Equipped);
        if (Loop->IsVisible()!=Equipped) Loop->SetVisibility(Equipped);
        if (!Equipped) return;
        // The leather tab holds the empty jar by its metal lid hinge.
        const FVector Hinge(-4.,-13.,91.);
        const double Sway = Pace*FMath::Sin(UE_DOUBLE_PI*Step-.4);
        const FQuat Q = FRotator(-3.+2.6*Sway,0.,1.4*Sway).Quaternion();
        Loop->SetWorldTransform(FTransform(Hinge)*Feet);
        Jar->SetWorldTransform(FTransform(Q,Hinge-Q.RotateVector(FVector(-5.1,0.,16.1)))*Feet);
    }

    void Arm(FSide& Side, double Sign, const FTransform& View, const FTransform& Body, bool Held, bool HasPegs)
    {
        const bool Radio = Sign<0.;
        const double Swing = Radio ? 0. : Sweep(SweepTime);
        const double Pickup = HasPegs ? FMath::SmoothStep(0.,.27,Side.Lift) : 1.;
        const double Reach = FMath::SmoothStep(HasPegs ? .27 : 0.,1.,Side.Lift);
        const double Lift = Reach * (1.-Reach)*4.;
        const double Strum = FMath::Sin(Step*UE_DOUBLE_PI)*Pace*Sign;
        const double Breath = .45*FMath::Sin(Clock*2.);
        const FVector Bob(.8*Strum,.55*Strum,Breath+.56*Pace*FMath::Cos(Step*UE_DOUBLE_PI*2.));
        FTransform Item = Gear(Radio, Inspect, Swing);
        if (HasPegs && Reach<1.)
            Item.SetRotation(FRotator(0.,58.*(1.-Reach),0.).Quaternion()*Item.GetRotation());
        const FVector Grip = Item.GetTranslation() + Bob +
            FVector(Lift*7.,Sign*Lift*4., -25.*(1.-Reach) + 2.8*Lift);
        const FVector Socket = Radio ? FVector(0.,0.,5.) : FVector(0.,0.,13.5);
        Item.SetTranslation(Grip - Item.GetRotation().RotateVector(Socket));
        const bool Carry = Held && Pickup>=1.;
        if (Carry) Side.Tool->SetWorldTransform(Item * View);
        if (Side.Tool->IsVisible()!=Carry) Side.Tool->SetVisibility(Carry);

        const FVector Fingers = Radio ? FVector(.82,-.16,.41) : FVector(.76,.11,.61);
        const FVector Back = Radio ? FVector(-.4,-1.,.15) : FVector(-.95,.4,.31);
        const FQuat Grasp = FRotationMatrix::MakeFromZX(Fingers,Back).ToQuat();
        const double Curl = Radio ? .75 : .74;
        const FVector HeldWrist = Grip - Grasp.RotateVector(FVector(Radio ? -7.2 : -6.,0.,13.*Curl));
        const double Shiver = Heat*FMath::Sin(Clock*15.+Sign)*.48;
        const FVector AtFire(39.+Shiver,Sign*(13.5+1.6*FMath::Sin(Clock*2.)), -14.5+Breath+Shiver);
        const FQuat Palms = FRotationMatrix::MakeFromZX(
            FVector(.69,-Sign*.23,.68),FVector(-.83,Sign*.15,.38)).ToQuat();
        const FQuat Relax = FRotationMatrix::MakeFromZX(FVector(.27,-Sign*.05,-1.),FVector(0.,Sign,0.)).ToQuat();
        const FVector Hanging(16.+12.*Strum,Sign*27.,-61.+2.*FMath::Abs(Strum));
        // Show the two pegs after removing the shirt, then reach down for the net.
        const double Check = HasPegs ? CheckCuff : 0.;
        const FVector Cuff = FVector(37.,16.,-15.5)+Bob;
        const FTransform Space(Held ? View.GetRotation() :
            FQuat::Slerp(Body.GetRotation(),View.GetRotation(),FMath::Max(Heat,Check)),View.GetTranslation());
        const FVector Wrist = Held ? FMath::Lerp(Cuff,HeldWrist,Pickup) :
            FMath::Lerp(FMath::Lerp(Hanging,AtFire,Heat),Cuff,Check);
        const FQuat Pose = Held ? Grasp : FQuat::Slerp(FQuat::Slerp(Relax,Palms,Heat),Grasp,Check);
        FVector Elbow(13.+2.*Strum,Sign*29.,-42.);
        const FVector Shoulder(-8.,Sign*23.,-21.);
        // Solve in the actual shoulder's frame. When aiming up or down the
        // hands follow the view while the upper sleeves stay at the shoulders.
        const FVector Root = Body.TransformPosition(Shoulder);
        const FVector Tip = Space.TransformPosition(Wrist);
        const FVector Joint = Space.TransformPosition(Elbow);
        const FVector Front = Space.GetRotation().GetUpVector();
        Bone(Side.Upper,Root,Joint,Space.GetRotation().GetForwardVector(),34.);
        Bone(Side.Sleeve,Joint,Tip,Front,31.);
        const FTransform Hand(Pose,Wrist,FVector(1.,1.,Held ? Curl : FMath::Lerp(1.,Curl,Check)));
        Side.Mitten->SetWorldTransform(Hand * Space);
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
    bool RightPalm(FVector& WorldPosition) const
    {
        const auto* Glove = Right.Mitten.Get();
        if (!Ready || !Shown || !Glove || !Glove->IsVisible()) return false;
        WorldPosition = Glove->GetComponentTransform().TransformPosition(FVector(-4.1,0.,13.));
        return true;
    }

    bool Build(UWorld* World, APawn* Pawn)
    {
        Reset();
        if (!Pawn || !World || Pawn->GetWorld()!=World || !World->IsGameWorld()) return false;
        Walker = Pawn;
        Camera = Pawn->FindComponentByClass<UCameraComponent>();
        auto* L = Prop(TEXT("MittenL"));
        auto* R = Prop(TEXT("MittenR"));
        auto* Net = Prop(TEXT("Net"));
        auto* Radio = Prop(TEXT("Radio"));
        auto* Shirt = Prop(TEXT("Shirt"));
        auto* Hearth = Prop(TEXT("Hearth"));
        if (!L || !R || !Net || !Radio || !Shirt || !Hearth) return false;
        auto* Red = L->GetMaterial(L->GetMaterialIndex(TEXT("M_WinterKnit")));
        auto* Cream = L->GetMaterial(L->GetMaterialIndex(TEXT("M_Linen")));
        auto* Check = Shirt->GetMaterial(Shirt->GetMaterialIndex(TEXT("M_Plaid")));
        auto* Ink = Hearth->GetMaterial(Hearth->GetMaterialIndex(TEXT("M_Graphite")));
        auto* Sole = Hearth->GetMaterial(Hearth->GetMaterialIndex(TEXT("M_Grip")));
        auto* Hide = Net->GetMaterial(Net->GetMaterialIndex(TEXT("M_Saddle")));

        Coat = Add(Sew({{0.,.1,.1},{1.,15.,20.},{3.,16.,22.,0.,1},{6.,16.,22.},
            {9.,15.,21.,0.,2},{14.,15.,21.},{19.,16.,22.},{40.,17.,24.},{54.,17.,25.},
            {60.,15.,23.,0.,1},{62.,10.,15.},{62.4,.1,.1}}, {Check,Red,Ink}));
        auto* Upper = Sew({{-4.,.1,.1},{-2.,7.,8.},{1.,10.,11.},{11.,9.2,9.3},
            {24.,8.8,9.},{27.,9.1,9.2},{32.,8.4,8.4},{36.,7.,7.},{39.,.1,.1}}, {Check});
        auto* Sleeve = Sew({{-4.,.1,.1},{-2.,7.,7.},{0.,8.5,8.8},{6.,8.8,8.9},
            {10.,8.,8.},{11.,8.4,8.5},{15.,7.4,7.6},{17.,7.8,7.9},{19.5,7.,7.1,0.,1}},
            {Red,Cream},true);
        auto* Thigh = Sew({{-5.,.1,.1},{-2.,7.,7.},{1.,8.3,8.2},{7.,8.6,8.3},
            {10.,8.,8.3},{27.,11.,10.},{39.,11.8,10.5},{45.,10.,10.},{49.,.1,.1}}, {Ink});
        auto* Shin = Sew({{0.,6.,6.},{10.,7.3,7.},{14.,8.,8.},{17.,7.5,7.7},
            {19.,8.2,8.1},{35.,7.4,7.},{38.,8.,8.},{40.,8.2,7.9},{45.,.1,.1}}, {Ink});
        auto* Boot = Sew({{0.,.1,.1,4.},{.3,15.,6.9,4.},{2.5,15.2,7.1,4.,1},
            {3.1,15.,6.9,4.,2},{4.,14.,6.4,4.,1},{6.8,13.8,6.35,4.},{8.,13.,6.3,3.8},
            {9.8,10.8,6.35,2.},{12.,8.8,6.3,.5},{16.5,7.8,6.6},{18.,8.7,7.4,0.,2},
            {21.,8.7,7.4},{21.3,7.4,6.1}}, {Sole,Hide,Cream});
        for (FSide* Side : {&Left,&Right})
        {
            const bool IsLeft = Side==&Left;
            Side->Upper = Add(Upper,true);
            Side->Sleeve = Add(Sleeve,true);
            Side->Mitten = Add(IsLeft ? L : R,true);
            Side->Tool = Add(IsLeft ? Radio : Net,true);
            Side->Thigh = Add(Thigh);
            Side->Shin = Add(Shin);
            Side->Boot = Add(Boot);
        }
        Guest = Add(Prop(TEXT("Ember1001")),true);
        auto* Peg = Prop(TEXT("Peg"));
        for (auto& Pin : Pins) Pin = Add(Peg,true);
        Jar = Add(Prop(TEXT("Jar")));
        Loop = Add(Sew({{-3.,1.,2.,-3.1},{-1.,1.3,2.,-.3},{1.,1.3,2.,-.3},
                        {2.8,1.,2.,-2.},{4.,1.,2.,-4.}}, {Hide}));
        if (Parts.Num()!=20)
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
        Ready = true;
        return true;
    }

    void Tick(APlayerController* PC, APawn* Pawn, float Dt, bool Visible, bool Warm, bool HasRadio, bool HasNet,
              bool HasPegs)
    {
        if (!Ready || !PC || !Pawn || Dt<=0.f) return;
        if (Walker.Get()!=Pawn && !Build(Pawn->GetWorld(),Pawn)) return;
        if (Visible!=Shown)
        {
            for (const auto& Ref : Parts) if (auto* C = Ref.Get()) C->SetVisibility(Visible);
            Shown = Visible;
        }
        if (!Shown) return;
        const double D = FMath::Min(.1,double(Dt));
        const double Speed = Pawn->GetVelocity().Size2D();
        const double Stride = 64.+23.*FMath::Clamp((Speed-155.)/145.,0.,1.);
        Clock += D;
        Step = FMath::Fmod(Step + Speed*D/Stride, 2.);
        Pace = FMath::FInterpTo(Pace,FMath::Clamp(Speed/150.,0.,1.),D,10.);
        Heat = FMath::FInterpConstantTo(Heat,Warm ? 1. : 0.,D,2.5);
        CheckCuff = FMath::FInterpConstantTo(CheckCuff,HasPegs && !HasNet ? 1. : 0.,D,2.65);
        Left.Lift = HasRadio ? FMath::Min(1.,Left.Lift+D/.62) : 0.;
        Right.Lift = HasNet ? FMath::Min(1.,Right.Lift+D/.58) : 0.;
        Inspect = FMath::FInterpTo(Inspect,HasRadio && PC->IsInputKeyDown(EKeys::RightMouseButton) ?
                                   1. : 0.,D,9.);
        SweepTime += D;
        NetTime = HasNet ? FMath::Min(NetTime+D,4.) : 0.;
        if (HasNet && NetTime>2.25 && SweepTime>=.75 && PC->WasInputKeyJustPressed(EKeys::LeftMouseButton))
            SweepTime = 0.;
        if (!HasNet) SweepTime = 1.;
        const FRotator Look = PC->GetControlRotation();
        const FQuat Yaw = FRotator(0.,Look.Yaw,0.).Quaternion();
        const FVector Eye = Camera.IsValid() ? Camera->GetComponentLocation() : Pawn->GetPawnViewLocation();
        const FTransform View(Look,Eye), Body(Yaw,Eye);
        double Drop = 90.;
        FVector Slope = FVector::UpVector;
        if (const ACharacter* Player = Cast<ACharacter>(Pawn))
        {
            const auto& Floor = Player->GetCharacterMovement()->CurrentFloor;
            Drop = Player->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
            if (Floor.IsWalkableFloor())
            {
                Drop += FMath::Clamp(double(Floor.GetDistanceToFloor()),0.,5.);
                Slope = Yaw.UnrotateVector(Floor.HitResult.ImpactNormal);
            }
        }
        if (Speed>5.) Direction = Yaw.UnrotateVector(Pawn->GetVelocity()).GetSafeNormal2D();
        const FTransform Feet(Yaw,Pawn->GetActorLocation()-FVector(0.,0.,Drop));
        // The eye sits ahead of the chest so the toes remain visible in a
        // downward glance. The garment ends below the neck, clear of the lens.
        Coat->SetWorldTransform(FTransform(FVector(-18.,0.,80.)) * Feet);
        Belt(Feet,HasNet);
        Legs(Left,-1.,Feet,Stride,Slope);
        Legs(Right,1.,Feet,Stride,Slope);
        Arm(Left,-1.,View,Body,HasRadio,false);
        Arm(Right,1.,View,Body,HasNet,HasPegs);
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
        *this = FWLGHands{};
    }
};
