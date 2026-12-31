#pragma once

#include "CoreMinimal.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerController.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#if WITH_EDITOR
#include "TextureCompiler.h"
#endif
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "MeshDescription.h"
#include "ProceduralMeshComponent.h"
#include "StaticMeshAttributes.h"
#include "WLGStream.h"
#include "WLGTelevision.h"
#include "WLGFlourBag.h"

// All coordinates in this set are local centimetres. The whole set moves with
// its one transient root. No map packages, shared meshes or materials are edited.
class FWLGLoft
{
    using FPart = UStaticMeshComponent;
    using FPaint = UMaterialInterface;
    TWeakObjectPtr<AActor> Set;
    WLGStream::FDesk Monitors;
    FWLGTelevision Television;
    TWeakObjectPtr<UPointLightComponent> Fire;
    TWeakObjectPtr<FPart> CoalGlow,Lever;
    TWeakObjectPtr<UProceduralMeshComponent> Twig[2];
    float Clock = 0.f;

    static UStaticMesh* Asset(const TCHAR* Key)
    {
        const FString Path = FString::Printf(TEXT("/Game/WLG_Story/Props/%s/SM_WLG_%s/StaticMeshes/SM_WLG_%s.SM_WLG_%s"), Key,Key,Key,Key);
        return LoadObject<UStaticMesh>(nullptr,*Path);
    }

    static FPaint* Slot(UStaticMesh* Mesh, FName Name)
    {
        return Mesh ? Mesh->GetMaterial(Mesh->GetMaterialIndex(Name)) : nullptr;
    }

    static UStaticMesh* Bake(FMeshDescription& Data, const TArray<FStaticMaterial>& Materials)
    {
        auto* Mesh = NewObject<UStaticMesh>(GetTransientPackageAsObject(),NAME_None,RF_Transient);
        Mesh->SetStaticMaterials(Materials);
        // Preserve imported UV densities and seed new procedural slots.
        for (auto& MatSlot : Mesh->GetStaticMaterials())
            if (!MatSlot.UVChannelData.bInitialized) MatSlot.UVChannelData=FMeshUVChannelInfo(1.f);
        UStaticMesh::FBuildMeshDescriptionsParams P;
        P.bMarkPackageDirty = false;
        P.bCommitMeshDescription = false;
        P.bFastBuild = true;
        return Mesh->BuildFromMeshDescriptions({&Data},P) ? Mesh : nullptr;
    }

    // The elliptical hood has an open arch for the toss.
    static double Mouth(double H)
    {
        if (H >= .69) return 0.;
        const double Edge = .84 * FMath::Sqrt(1.-H*H/(.69*.69));
        return FMath::Asin(Edge / FMath::Sqrt(1.-H*H));
    }

    static FVector Shell(double H, double A)
    {
        const double Ring = FMath::Sqrt(1.-H*H);
        return FVector(480.-61.*Ring*FMath::Cos(A),82.*Ring*FMath::Sin(A),67.+78.*H);
    }

    static UStaticMesh* Hood(FPaint* Metal)
    {
        FMeshDescription Data;
        FStaticMeshAttributes Attr(Data);
        Attr.Register();
        auto UV = Attr.GetVertexInstanceUVs();
        UV.SetNumChannels(1);
        auto XYZ = Attr.GetVertexPositions();
        auto Normals = Attr.GetVertexInstanceNormals();
        auto Tangents = Attr.GetVertexInstanceTangents();
        auto Signs = Attr.GetVertexInstanceBinormalSigns();
        auto Colors = Attr.GetVertexInstanceColors();
        TArray<FStaticMaterial> Slots;
        const FName Name(TEXT("StoveMetal"));
        const auto Group = Data.CreatePolygonGroup();
        Attr.GetPolygonGroupMaterialSlotNames()[Group] = Name;
        Slots.Emplace(Metal,Name);
        const int32 Sides = 72;
        const int32 Rows = 32;
        TArray<FVertexInstanceID> Prev;
        for (int32 J=0; J<=Rows; ++J)
        {
            // Bias samples towards the top of the arch to keep its crown smooth.
            const double H = J < 20 ? .69*FMath::Sin(.5*UE_DOUBLE_PI*J/20.) : .69+.29*(J-20)/12.;
            const double Arc = Mouth(H);
            TArray<FVertexInstanceID> Row;
            for (int32 I=0; I<=Sides; ++I)
            {
                const double U = double(I)/Sides;
                const double A = Arc + U*2.*(UE_DOUBLE_PI-Arc);
                const FVector P = Shell(H,A);
                const FVector N = FVector((P.X-480.)/(61.*61.), P.Y/(82.*82.), H/78.).GetSafeNormal();
                const auto V = Data.CreateVertex();
                XYZ[V] = FVector3f(P);
                const auto VI = Data.CreateVertexInstance(V);
                Normals[VI] = FVector3f(N);
                Tangents[VI] = FVector3f(FVector(61.*FMath::Sin(A),82.*FMath::Cos(A),0.).GetSafeNormal());
                Signs[VI] = -1.f;
                Colors[VI] = FVector4f(1,1,1,1);
                UV.Set(VI,0,FVector2f(float(4.*U),float(H)));
                Row.Add(VI);
                if (J && I)
                {
                    const FVertexInstanceID Tri[] = {Prev[I-1],Prev[I],Row[I]};
                    Data.CreateTriangle(Group,Tri);
                    const FVertexInstanceID Other[] = {Prev[I-1],Row[I],Row[I-1]};
                    Data.CreateTriangle(Group,Other);
                    // Inward normals for the continuous cast-iron firebox.
                    auto Lining=[&](const FVertexInstanceID* Face)
                    {
                        FVertexInstanceID Back[3];
                        for (int32 K=0;K<3;++K)
                        {
                            const auto Front=Face[2-K];
                            const auto Id=Data.CreateVertexInstance(Data.GetVertexInstanceVertex(Front));
                            Normals[Id]=-Normals[Front];
                            Tangents[Id]=Tangents[Front];
                            Signs[Id]=1.f;
                            Colors[Id]=FVector4f(.5f,.5f,.5f,1.f);
                            UV.Set(Id,0,UV.Get(Front,0));
                            Back[K]=Id;
                        }
                        Data.CreateTriangle(Group,Back);
                    };
                    Lining(Tri);
                    Lining(Other);
                }
            }
            Prev = MoveTemp(Row);
        }
        return Bake(Data,Slots);
    }

    // Batch the repeated woodwork, bricks, trim, rivets and lamp fittings.
    // Keep the fire and the twig independent of the static batches.
    struct FDecor
    {
        struct FBatch
        {
            UStaticMesh* Shape;
            FPaint* Paint;
            TArray<FTransform> Instances;
        };
        AActor* Owner;
        UStaticMesh *Cube, *Ball, *Tube;
        TArray<FBatch> Groups;
        // Only visual components use Frame. All collisions are defined in Room.
        FTransform Frame = FTransform::Identity;

        template<class T> T* Component()
        {
            T* C = NewObject<T>(Owner,NAME_None,RF_Transient);
            C->SetupAttachment(Owner->GetRootComponent());
            C->SetMobility(EComponentMobility::Movable);
            C->SetCanEverAffectNavigation(false);
            return C;
        }

        void Block(FVector P, FVector Size, bool Interactive=false, double Yaw=0.)
        {
            auto* C = Component<UBoxComponent>();
            C->SetBoxExtent(Size*.5);
            C->SetRelativeLocationAndRotation(P,FRotator(0.,Yaw,0.));
            C->SetGenerateOverlapEvents(false);
            C->SetCollisionProfileName(TEXT("BlockAll"));
            if (Interactive) C->SetCollisionResponseToChannel(ECC_Visibility,ECR_Ignore);
            C->RegisterComponent();
        }

        void Group(UStaticMesh* Shape, FPaint* Paint, const FTransform& Pose)
        {
            if (!Paint) return;
            for (FBatch& Batch : Groups)
                if (Batch.Shape == Shape && Batch.Paint == Paint)
                {
                    Batch.Instances.Add(Pose*Frame);
                    return;
                }
            Groups.Add(FBatch{Shape, Paint, {Pose*Frame}});
        }

        void Box(FPaint* M, FVector P, FVector Size, double Yaw=0.)
        {
            Group(Cube,M,FTransform(FRotator(0.,Yaw,0.),P,Size*.01));
        }

        void Bead(FPaint* M, FVector P, FVector Radii)
        {
            Group(Ball,M,FTransform(FQuat::Identity,P,Radii*.02));
        }

        void Bar(FPaint* M, FVector A, FVector B, double Radius)
        {
            const FVector V = B-A;
            Group(Tube,M,FTransform(FQuat::FindBetweenNormals(FVector::UpVector,V.GetSafeNormal()),
                (A+B)*.5,FVector(Radius*.02,Radius*.02,V.Size()*.01)));
        }

        FPart* Model(UStaticMesh* Shape, FVector P, double Yaw=0., FVector Scale=FVector::OneVector, FPaint* M=nullptr)
        {
            if (!Shape) return nullptr;
            auto* C = Component<FPart>();
            C->SetRelativeTransform(FTransform(FRotator(0.,Yaw,0.),P,Scale)*Frame);
            C->SetStaticMesh(Shape);
            if (M) C->SetMaterial(0,M);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetGenerateOverlapEvents(false);
            C->SetVisibleInRayTracing(false);
            C->RegisterComponent();
            return C;
        }

        void Flush()
        {
            for (FBatch& Batch : Groups)
            {
                auto* C = Component<UInstancedStaticMeshComponent>();
                C->SetStaticMesh(Batch.Shape);
                C->SetMaterial(0,Batch.Paint);
                C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                C->SetGenerateOverlapEvents(false);
                C->SetVisibleInRayTracing(false);
                C->SetForceDisableNanite(true);
                C->AddInstances(Batch.Instances,false,false,false);
                C->RegisterComponent();
            }
        }

        UPointLightComponent* Lamp(FVector P, float Cd, float Radius, FLinearColor Color, float Soft=16.f, bool Shadow=false)
        {
            auto* L = Component<UPointLightComponent>();
            L->SetRelativeLocation(Frame.TransformPosition(P));
            L->SetIntensityUnits(ELightUnits::Candelas);
            L->SetLightColor(Color);
            L->SetIntensity(Cd);
            L->SetAttenuationRadius(Radius);
            L->SetCastShadows(Shadow);
            L->SetSourceRadius(Soft);
            L->SetVolumetricScatteringIntensity(0.f);
            L->RegisterComponent();
            return L;
        }
    };

    // The oven looks towards +Y. Left to right on its glass is increasing X.
    // All LEDs share one component. An unlit bar sits inside the opaque bezel.
    struct FOvenDisplay
    {
        TWeakObjectPtr<UInstancedStaticMeshComponent> LEDs;
        uint32 Lit=0;

        static uint32 Display(double Seconds)
        {
            // a..g = top, upper right, lower right, base, lower left,
            // upper left, middle. The last two bits are the blinking colon.
            constexpr uint32 Digits[]={0x3f,0x06,0x5b,0x4f,0x66,0x6d,0x7d,0x07,0x7f,0x6f};
            const int32 HalfSeconds=int32(Seconds*2.);
            const int32 Minute=(18*60+5+HalfSeconds/120)%(24*60);
            const int32 H=Minute/60, M=Minute%60;
            return Digits[H/10] | (Digits[H%10]<<7) | (Digits[M/10]<<14) |
                   (Digits[M%10]<<21) | ((HalfSeconds&1) ? 0u : (3u<<28));
        }

        static FTransform Segment(int32 I,bool On)
        {
            constexpr double X[]={102.7,105.2,108.8,111.3};
            constexpr double DX[]={0.,.81,.81,0.,-.81,-.81,0.};
            constexpr double DZ[]={1.84,.92,-.92,-1.84,-.92,.92,0.};
            const double Y=On ? -383.28 : -383.8;
            if (I>=28)
                return FTransform(FQuat::Identity,FVector(107.,Y,I==28 ? 77.23 : 78.77),
                                  FVector(.0038,.0021,.0038));
            const int32 S=I%7;
            const FVector Size=DX[S]==0. ? FVector(1.43,.21,.31) : FVector(.32,.21,1.51);
            return FTransform(FQuat::Identity,FVector(X[I/7]+DX[S],Y,78.+DZ[S]),Size*.01);
        }

        void Build(FDecor& D,FPaint* Paint)
        {
            if (!Paint) return;
            auto* C=D.Component<UInstancedStaticMeshComponent>();
            C->SetStaticMesh(D.Cube);
            C->SetMaterial(0,Paint);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetGenerateOverlapEvents(false);
            C->SetVisibleInRayTracing(false);
            C->SetCastShadow(false);
            C->SetForceDisableNanite(true);
            TArray<FTransform> Bars;
            Bars.Reserve(30);
            Lit=Display(0.);
            for (int32 I=0;I<30;++I)
                Bars.Add(Segment(I,(Lit & (1u<<I))!=0));
            C->AddInstances(Bars,false,false,false);
            C->RegisterComponent();
            LEDs=C;
        }

        void Update(double Seconds)
        {
            const uint32 Next=Display(Seconds);
            uint32 Changed=Next^Lit;
            if (!Changed) return;
            if (auto* C=LEDs.Get())
            {
                // Dirty the render state only on the last changed instance.
                for (int32 I=0;Changed;++I,Changed>>=1)
                    if (Changed&1u)
                        C->UpdateInstanceTransform(I,Segment(I,(Next & (1u<<I))!=0),false,Changed==1u,true);
                Lit=Next;
            }
        }
    } Oven;

    // The original backdrop is a 19 m cylinder. On L_Story the hill and
    // trail sign stand between it and the desks. Reproject the same panorama
    // just behind both windows, keeping the skyline fixed as the player walks.
    struct FCity
    {
        TWeakObjectPtr<UProceduralMeshComponent> Screen;
        TArray<FVector> Vertices;
        TArray<FVector2D> UV;
        FVector LastEye=FVector::ZeroVector;
        static constexpr int Cols=52, Rows=16;
        void Project(FVector Eye)
        {
            if (Eye.X>=565. || Eye.Z<0. || Eye.Z>410.) Eye=FVector(352.,239.,163.);
            LastEye=Eye;
            for (int I=0; I<=Cols; ++I)
            {
                const int Index=I*(Rows+1);
                const FVector Ray=Vertices[Index]-Eye;
                const FVector Start=Vertices[Index]-FVector(565.,239.,160.);
                const double L2=Ray.SizeSquared2D();
                const double B=Start.X*Ray.X+Start.Y*Ray.Y;
                const double Along=(FMath::Sqrt(B*B+L2*(1900.*1900.-Start.SizeSquared2D()))-B)/L2;
                const double U=.5+.996*FMath::Atan2(Start.Y+Ray.Y*Along,Start.X+Ray.X*Along)/UE_DOUBLE_PI;
                for (int J=0; J<=Rows; ++J)
                {
                    const double Z=Vertices[Index+J].Z;
                    const double H=(Z-160.+(Z-Eye.Z)*Along)/1900.;
                    // The central band stays linear to preserve vertical edges.
                    double V=.18+(.37-H)*(.63/.82);
                    if (H>.37) V=.18/(1.+(H-.37)*3.2);
                    if (H<-.45) V=1.-.19/(1.+(-.45-H)*3.2);
                    UV[Index+J]=FVector2D(U,FMath::Clamp(V,.002,.998));
                }
            }
        }
        void Build(FDecor& D,FPaint* Paint)
        {
            if (!Paint) return;
            auto* C=D.Component<UProceduralMeshComponent>();
            C->SetMaterial(0,Paint);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetGenerateOverlapEvents(false);
            C->SetCastShadow(false);
            C->SetVisibleInRayTracing(false);
            C->SetReceivesDecals(false);
            TArray<int32> Indices;
            for (int I=0; I<=Cols; ++I)
                for (int J=0; J<=Rows; ++J)
                {
                    const int K=Vertices.Emplace(583.,-286.+16.*I,-40.+24.*J);
                    if (I && J) Indices.Append({K-Rows-2,K-1,K,K-Rows-2,K,K-Rows-1});
                }
            UV.SetNumUninitialized(Vertices.Num());
            Project({352.,239.,163.});
            C->CreateMeshSection(0,Vertices,Indices,{},UV,{},{},false);
            C->RegisterComponent();
            Screen=C;
        }
        void Update(AActor* Owner)
        {
            if (!Screen.IsValid()) return;
            auto* PC=Owner->GetWorld()->GetFirstPlayerController();
            if (!PC || !PC->PlayerCameraManager) return;
            const FVector Eye=PC->PlayerCameraManager->GetCameraLocation()-Owner->GetActorLocation();
            if (Eye.Equals(LastEye,.05) || Eye.Z<0. || Eye.Z>410. || Eye.X>=565.) return;
            Project(Eye);
            Screen->UpdateMeshSection(0,Vertices,{},UV,{},{});
        }
    } City;

    TWeakObjectPtr<FPart> Window;
    struct FPalette
    {
        FPaint *Wood, *DarkWood, *Iron, *Black, *Brass, *Ivory, *Ink, *Clay, *Brick, *Coal,
               *Light, *Gold, *Bottle, *Glass, *Steel;
    };

    // Finished ceiling in Blender/Loft/architecture.py plan coordinates.
    static constexpr double RoofSlope = 3./16.;
    static constexpr double RoofHeight(double H) { return 300. + RoofSlope*H; }

    // A single movable stream chair per loft. Park it at the right screen
    // in the prologue, clear of the microphone walk and broadcast camera.
    // In the finale align it with Denis.Build in WLGLastLook, from the start.
    static void StreamChair(FDecor& Decor, UStaticMesh* Loft, bool Prologue)
    {
        const double Yaw=Prologue ? -90. : 152.;
        const FVector Anchor=Prologue ? FVector(433.,324.,0.) : FVector(402.,239.,0.);
        const FTransform Pose(FRotator(0.,Yaw,0.),Anchor);
        // The tall back reaches local Y=-43.5 and the front wheel Y=+37.
        Decor.Block(Pose.TransformPosition(FVector(0.,-3.5,69.)),{74.,81.,138.},false,Yaw);
        auto* C=Decor.Component<UProceduralMeshComponent>();
        C->SetRelativeTransform(Pose);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetGenerateOverlapEvents(false);
        C->SetCastShadow(true);
        enum { Black,Teal,Graphite };
        FProcMeshSection Sections[3];
        auto Pad=[&](int32 Material,FVector Centre,FVector Size,double R,FRotator Rotation=FRotator::ZeroRotator)
        {
            auto& S=Sections[Material];
            const FVector Half=Size*.5,Core=Half-FVector(R);
            const FQuat Q=Rotation.Quaternion();
            // Project a small grid from each side onto rounded edges.
            auto Sample=[&](int32 I,int32 Axis)
            {
                return (I<3 ? -1. : 1.)*(Core[Axis]+R*.5*(I<3 ? 2-I : I-3));
            };
            for (int32 A=0;A<3;++A) for (int32 Side:{-1,1})
            {
                const int32 U=(A+1)%3,V=(A+2)%3;
                for (int32 J=0;J<6;++J) for (int32 I=0;I<6;++I)
                {
                    FVector P;
                    P[A]=Side*Half[A]; P[U]=Sample(I,U); P[V]=Sample(J,V);
                    const FVector Root=P.BoundToBox(-Core,Core);
                    const FVector N=(P-Root).GetSafeNormal();
                    const int32 K=S.ProcVertexBuffer.AddDefaulted();
                    auto& D=S.ProcVertexBuffer[K];
                    D.Position=Centre+Q.RotateVector(Root+R*N);
                    D.Normal=Q.RotateVector(N);
                    D.UV0={P[U]/Size[U]+.5,P[V]/Size[V]+.5};
                    S.SectionLocalBox+=D.Position;
                    if (!I || !J) continue;
                    const int32 H=Side>0 ? K-1 : K-6,W=Side>0 ? K-6 : K-1;
                    S.ProcIndexBuffer.Append({uint32(K-7),uint32(H),uint32(K),
                        uint32(K-7),uint32(K),uint32(W)});
                }
            }
        };
        Pad(Graphite,{0.,0.,25.},{8.,8.,33.},3.9);
        for (int32 I=0;I<5;++I)
        {
            const FRotator R(0.,I*72.,0.);
            Pad(Graphite,R.RotateVector({16.,0.,10.}),{34.,5.,5.},2.4,FRotator(-14.,I*72.,0.));
            Pad(Black,R.RotateVector({32.,0.,5.}),{10.,8.,10.},3.9,R);
        }
        Pad(Black,{0.,-3.,35.},{62.,54.,12.},5.);
        Pad(Teal,{0.,-1.,40.},{56.,51.,8.},3.6);
        Pad(Black,{0.,-30.,83.},{61.,12.,86.},5.4,{0.,0.,-8.});
        Pad(Teal,{0.,-26.,84.},{56.,10.,76.},4.6,{0.,0.,-8.});
        Pad(Black,{0.,-35.,128.},{41.,17.,20.},7.);
        Pad(Teal,{0.,-28.,128.},{34.,7.,14.},3.3);
        for (double Side:{-1.,1.})
        {
            Pad(Graphite,{29.*Side,-8.,48.},{5.,5.,26.},2.4);
            Pad(Black,{30.*Side,-8.,61.5},{9.,25.,7.},3.3);
        }
        const FName Names[]={TEXT("M_Loft_Black"),TEXT("M_Loft_Teal"),TEXT("M_Loft_Graphite")};
        for (int32 I=0;I<3;++I)
        {
            C->SetMaterial(I,Loft->GetMaterial(Loft->GetMaterialIndex(Names[I])));
            C->SetProcMeshSection(I,Sections[I]);
        }
        C->RegisterComponent();
    }

    static void WarmSpot(FDecor& D,FVector Globe,FRotator Aim,float Inner,float Outer,float Soft)
    {
        auto* L = D.Component<USpotLightComponent>();
        L->SetRelativeLocationAndRotation(Globe,Aim);
        L->SetIntensityUnits(ELightUnits::Candelas);
        L->SetIntensity(.54f);
        L->SetLightColor({1.f,.48f,.17f});
        L->SetAttenuationRadius(145.f);
        L->SetOuterConeAngle(Outer);
        L->SetInnerConeAngle(Inner);
        L->SetSourceRadius(Soft);
        L->SetCastShadows(false);
        L->SetSpecularScale(.2f);
        L->SetIndirectLightingIntensity(0.f);
        L->SetVolumetricScatteringIntensity(0.f);
        L->RegisterComponent();
    }

    static void ReadingSconce(FDecor& D, const FPalette& P)
    {
        if (!P.Brass || !P.Gold) return;
        // Chesterfield side of the brick divider. +X points into the lounge.
        // Sink the backplate into the mortar through the raised brick faces.
        const FVector Wall(565.-628.,450.-290.,145.);
        const FVector Elbow = Wall+FVector(13.,0.,0.);
        const FVector Globe = Elbow-FVector(0.,0.,10.5);
        D.Bar(P.Iron,Wall-FVector(.3,0.,0.),Wall+FVector(1.7,0.,0.),7.4);
        D.Bar(P.Brass,Wall+FVector(1.6,0.,0.),Wall+FVector(2.1,0.,0.),6.4);
        D.Bar(P.Iron,Wall+FVector(2.,0.,0.),Wall+FVector(2.5,0.,0.),5.9);
        for (double Z : {-4.5,4.5})
            D.Bead(P.Brass,Wall+FVector(2.5,0.,Z),FVector(.32,.54,.54));
        D.Bar(P.Brass,Wall+FVector(2.4,0.,0.),Elbow,1.05);
        D.Bead(P.Brass,Elbow,FVector(1.45));
        D.Bar(P.Brass,Elbow,Elbow-FVector(0.,0.,4.6),1.05);
        D.Bar(P.Iron,Elbow-FVector(0.,0.,2.8),Elbow-FVector(0.,0.,4.5),2.45);
        D.Bead(P.Iron,Elbow-FVector(0.,0.,5.8),{7.25,7.25,2.2});
        D.Bar(P.Brass,Elbow-FVector(0.,0.,5.9),Elbow-FVector(0.,0.,6.5),7.4);
        D.Bead(P.Gold,Globe,{6.3,6.3,6.6});

        // Rear edge at maximum range stays within the 35 cm to the far face.
        WarmSpot(D,Globe,FRotator(-50.,0.,0.),24.f,52.f,5.f);
    }

    static FVector LeverPivot() { return {-155.,-204.,101.}; }

    static void BathLantern(FDecor& D,const FPalette& P)
    {
        if (!P.Brass || !P.Gold) return;
        // Walnut header in Blender/Loft/architecture.py, h=724.5 facing the hall.
        // The entire lantern fits between the top of the leaf and the ceiling lip.
        const FVector Mount(565.-724.5,450.-690.,222.);
        const FVector Arm=Mount+FVector(9.,0.,0.);
        const FVector Globe=Arm-FVector(0.,0.,4.);
        D.Bar(P.Iron,Mount-FVector(.2,0.,0.),Mount+FVector(1.,0.,0.),4.4);
        D.Bar(P.Brass,Mount+FVector(.92,0.,0.),Mount+FVector(1.42,0.,0.),3.8);
        D.Bar(P.Iron,Mount+FVector(1.38,0.,0.),Arm,.86);
        D.Bead(P.Brass,Arm,{1.14,1.14,1.16});
        D.Bead(P.Iron,Arm-FVector(0.,0.,.86),{5.1,5.1,1.33});
        D.Bar(P.Brass,Arm-FVector(0.,0.,.97),Arm-FVector(0.,0.,1.43),5.03);
        D.Bead(P.Gold,Globe,{3.77,3.77,3.92});
        // Brass foot and four bowed guards follow the diffuser.
        const FVector Foot=Globe-FVector(0.,0.,3.46);
        D.Bar(P.Brass,Foot,Foot+FVector(0.,0.,.46),2.82);
        D.Bead(P.Iron,Foot,{2.22,2.22,.93});
        for (int32 I=0;I<4;++I)
        {
            const double A=(I+.5)*UE_DOUBLE_PI*.5;
            const FVector Side(FMath::Cos(A),FMath::Sin(A),0.);
            const FVector Mid=Globe+Side*4.06;
            D.Bar(P.Iron,Arm+Side*3.67-FVector(0.,0.,1.36),Mid,.17);
            D.Bar(P.Iron,Mid,Foot+Side*2.56+FVector(0.,0.,.32),.17);
        }
        // Illuminate the latch from the underside of the shade.
        const FVector Centre=LeverPivot()+FVector(0.,-7.7,0.);
        WarmSpot(D,Foot,(Centre-Foot).Rotation(),12.f,23.f,3.f);
    }

    static void Room(FDecor& D, UStaticMesh* Loft)
    {
        D.Model(Loft,FVector::ZeroVector);
        // Same h,v centimetres as Blender/Loft. The exit remains at (-500,0,0).
        auto Solid = [&](FVector P, FVector Size, bool Interactive=false)
        {
            D.Block({565.-P.X,450.-P.Y,P.Z},Size,Interactive);
        };
        Solid({532.5,450.,-2.},{1065.,900.,4.});
        Solid({-6.,450.,150.},{12.,900.,300.});
        Solid({532.5,-6.,250.},{1089.,12.,500.});
        Solid({532.5,906.,250.},{1089.,12.,500.});
        Solid({1071.,197.5,250.},{12.,395.,500.});
        Solid({1071.,702.5,250.},{12.,395.,500.});
        Solid({1071.,450.,359.},{12.,110.,282.});
        // UE +X points towards the windows. The box bottom follows the boards.
        {
            const double Stretch=FMath::Sqrt(1.+RoofSlope*RoofSlope);
            const double Pitch=-FMath::RadiansToDegrees(FMath::Atan(RoofSlope));
            auto* C = D.Component<UBoxComponent>();
            C->SetBoxExtent(FVector(550.5*Stretch,468.,6.));
            C->SetRelativeLocationAndRotation(FVector(32.5,0.,RoofHeight(532.5)+6.*Stretch),FRotator(Pitch,0.,0.));
            C->SetGenerateOverlapEvents(false);
            C->SetCollisionProfileName(TEXT("BlockAll"));
            C->RegisterComponent();
        }
        // Divider, closed bathroom and recessed bathroom door.
        // RoofHeight(650) at the high edge. The low edge overlaps the
        // roof by 4.125 cm, inside its 12 cm thickness. Same walking lanes.
        Solid({639.,424.,210.9375},{22.,382.,421.875});
        Solid({895.,757.5,114.},{340.,285.,228.});
        Solid({665.,822.,114.},{120.,156.,228.});
        // TV, two bookshelves and Chesterfield.
        Solid({392.,27.,100.},{364.,54.,200.});
        Solid({803.5,31.,106.5},{387.,58.,213.});
        Solid({1034.,170.,106.5},{58.,320.,213.});
        Solid({390.,318.,47.},{254.,102.,94.});
        // Kitchen, island, bar counter and stools.
        Solid({403.,867.5,46.},{378.,65.,92.});
        Solid({409.,642.5,46.},{218.,115.,92.});
        // Walking lane at h=171, then v=857 behind the counter (capsule r=32).
        Solid({74.,793.,51.},{108.,42.,102.});
        Solid({50.,849.,38.},{42.,42.,76.});
        // Two workstations. Leave the space at the streaming rig walkable.
        Solid({53.,211.,41.},{80.,194.,82.},true);
        Solid({53.,440.,41.},{80.,194.,82.});
        Solid({120.,452.,70.},{65.,68.,140.});
        Solid({85.,685.,73.},{126.,166.,146.},true);
        Solid({134.,583.,16.},{39.,61.,32.},true);
        Solid({1042.,560.,49.},{46.,90.,98.},true);
        D.Model(Asset(TEXT("Mat")),{-435.,0.,.2});
        // Soft window spill and local pools of warm light. Let the hearth,
        // desk and dining table read independently of the overhead fixtures.
        auto Glow = [&](double H, double V, double Z, float Cd, float Radius)
        {
            D.Lamp({565.-H,450.-V,Z},Cd,Radius,{1.f,.50f,.225f},22.f);
        };
        for (double Y : {239.,10.})
            D.Lamp({538.,Y,160.},7.8f,342.f,{.34f,.56f,1.f},57.f);
        Glow(350.,642.,183.,5.2f,239.f);
        Glow(466.,642.,183.,5.2f,239.f);
        Glow(311.,852.,141.,1.25f,140.f);
        Glow(458.,850.,147.,1.25f,140.f);
        Glow(546.,852.,140.,1.25f,140.f);
        Glow(816.,116.,204.,10.f,310.f);
        Glow(857.,428.,216.,7.5f,358.f);
        Glow(951.,507.,195.,6.5f,277.f);
        // Soft bounce from the fireplace film. No point lights in the speakers.
        D.Lamp({173.,392.,131.},1.42f,207.f,{1.f,.425f,.142f},42.f);
        // The basket is at (431,102,0) in the stove frame, 235 cm south of this origin.
        D.Lamp({391.,-169.,97.},.82f,154.f,{1.f,.51f,.24f},27.f);
        // Local spill from the two lobes and the clasp, also visible without GI.
        for (double X : {201.,263.})
            D.Lamp({X,-423.,303.},1.14f,96.f,{1.f,.004f,.024f},23.f);
        D.Lamp({232.,-426.,259.},.81f,81.f,{1.f,.006f,.03f},20.f);
    }

    // The ribbons, cinders and smoke share the stove's local frame. Their
    // textures and mesh layouts are built once. Only the vertices move.
    struct FPlume
    {
        static constexpr int32 Rows=24;
        TWeakObjectPtr<UProceduralMeshComponent> Mesh;
        TWeakObjectPtr<UMaterialInstanceDynamic> Tint;
        TArray<FVector> P;

        void Build(FDecor& D, FPaint* Shader, bool Mist, bool Cinder=false)
        {
            constexpr int N=96;
            TArray64<uint8> Pixels;
            Pixels.SetNumUninitialized(N*N*4);
            for (int Y=0; Y<N; ++Y)
                for (int X=0; X<N; ++X)
                {
                    const double H=(Y+.5)/N, U=FMath::Abs((X+.5)*2./N-1.);
                    const double Radius2=U*U+(2.*H-1.)*(2.*H-1.);
                    const double Core=Cinder ? 1.-FMath::SmoothStep(.04,.77,Radius2)
                        : 1.-FMath::SmoothStep(.12,.90,H+.78*U*U);
                    // The sides roll from warm white to amber and finally to
                    // a transparent copper rim. The cool ash has no hot core.
                    const double Rim=1.-FMath::SmoothStep(Mist ? 0. : .23,1.,U);
                    const double A=Cinder ? 1.-FMath::SmoothStep(.02,1.,Radius2) :
                        Rim*FMath::SmoothStep(0.,Mist ? .09 : .105,H)*
                        (1.-FMath::SmoothStep(Mist ? .17 : .56,1.,H));
                    const int I=(Y*N+X)*4;
                    // sRGB texels. Keep gold in the thin edges after conversion
                    // to linear light, with a much paler heart at the grate.
                    Pixels[I]=Mist ? 255 : uint8(Cinder ? 5.+118.*Core*Core : 10.+157.*Core*Core);
                    Pixels[I+1]=Mist ? 255 : uint8(Cinder ? 41.+186.*Core : 84.+153.*Core);
                    Pixels[I+2]=Mist ? 255 : uint8(Cinder ? 222.+33.*Core : 240.+15.*Core);
                    Pixels[I+3]=uint8(255.*A);
                }
            auto* Texture=UTexture2D::CreateTransient(N,N,PF_B8G8R8A8,NAME_None,Pixels);
            if (!Texture) return;
            Texture->SRGB=true;
            Texture->UpdateResource();
            auto* C=D.Component<UProceduralMeshComponent>();
            auto* M=UMaterialInstanceDynamic::Create(Shader,C);
            if (!M) return;
            M->SetTextureParameterValue(TEXT("SlateUI"),Texture);
            M->SetScalarParameterValue(TEXT("OpacityFromTexture"),1.f);
            M->SetVectorParameterValue(TEXT("BackColor"),FLinearColor::Transparent);
            C->SetMaterial(0,M);
            C->SetRelativeLocation(D.Frame.TransformPosition(FVector(461.,0.,81.)));
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetGenerateOverlapEvents(false);
            C->SetCastShadow(false);
            C->SetVisibleInRayTracing(false);
            C->SetReceivesDecals(false);
            C->SetVisibility(false);
            C->RegisterComponent();
            Mesh=C;
            Tint=M;
        }

        template<class F>
        void Draw(FLinearColor Color,int Count,F Row,int Steps=Rows,int Columns=2)
        {
            auto* C=Mesh.Get();
            if (!C || !Tint.IsValid()) return;
            const bool Visible=Color.A>.005f;
            if (C->IsVisible()!=Visible) C->SetVisibility(Visible);
            if (!Visible) return;
            Tint->SetVectorParameterValue(TEXT("TintColorAndOpacity"),Color);
            const bool Init=P.IsEmpty();
            P.Reset();
            TArray<FVector2D> UV;
            TArray<int32> Tri;
            for (int K=0; K<Count; ++K)
                for (int I=0; I<=Steps; ++I)
                {
                    const double H=double(I)/Steps;
                    FVector Centre, Edge;
                    Row(K,H,Centre,Edge);
                    // Fold each flame towards the open side of the stove.
                    // Smoke and cinders still use the two original edges.
                    for (int J=0; J<Columns; ++J)
                    {
                        const double V=double(J)/(Columns-1), U=2.*V-1.;
                        const double Bow=.42*Edge.Y*(U*U-1.);
                        const int B=P.Num();
                        P.Add(Centre+Edge*U+FVector(Bow,0.,0.));
                        if (Init)
                        {
                            UV.Emplace(V,H);
                            const int A=B-Columns;
                            if (I && J) Tri.Append({A-1,A,B,A-1,B,B-1});
                        }
                    }
                }
            if (Init) C->CreateMeshSection(0,P,Tri,{},UV,{},{},false);
            else C->UpdateMeshSection(0,P,{},{},{},{});
        }
    } Flame, Smoke, Cinders;

    void UpdateHearth(float Heat, float SecondsSinceImpact, float Fuel)
    {
        const double T=Clock;
        // Keep the coal bed much steadier than the wisps above it. A common
        // low-frequency draft links their movement to the spill in the room.
        const double Draft=.56*FMath::Sin(2.23*T)+.31*FMath::Sin(3.71*T+.8)+.13*FMath::Sin(6.11*T);
        const float Pulse=float(1.+.093*Draft+.052*FMath::Sin(6.37*T)+.026*FMath::Cos(12.4*T+.7));
        const double Size=FMath::Sqrt(double(Heat));
        if (auto* L=Fire.Get()) L->SetIntensity(Heat*Pulse*(8.4f+3.1f*Fuel));
        if (auto* C=CoalGlow.Get())
        {
            C->SetVisibility(Heat>.014f);
            C->SetRelativeScale3D(FVector(.18,.24,.021)*Size);
        }

        // When the real load reaches the grate the nearer bank curls around
        // its front, while the rear bank burns higher behind the upper billet.
        // The prologue keeps Fuel at zero and the falling twig in front.
        // Narrow tips peel away from the rising fold in a short updraft.
        struct FRoot { double X,Y,Reach,Width,Yaw; };
        static constexpr FRoot Roots[]={
            {14.,-14.,21.,7.1,-.54},{18.,-4.,33.,8.4,.26},{13.,7.,28.,7.2,-.38},{17.,16.,18.,5.9,.32},
            {8.,-17.,15.,5.5,.38},{9.,-7.,24.,6.6,-.44},{8.,3.,19.,6.4,.48},{9.,13.,20.,6.2,-.31}
        };
        const double Quench=FMath::SmoothStep(-.16,.19,double(SecondsSinceImpact))*
            (1.-FMath::SmoothStep(.57,.98,double(SecondsSinceImpact)));
        Flame.Draw({5.25f*Pulse,2.85f*Pulse,1.42f*Pulse,.95f*FMath::SmoothStep(.01f,.19f,Heat)},
            UE_ARRAY_COUNT(Roots),[&](int K,double H,FVector& Centre,FVector& Edge)
        {
            const FRoot& R=Roots[K];
            const double Wave=T*(5.03+.31*K)+K*2.39;
            const double Phase=Wave-7.9*H;
            const double Curl=FMath::Sin(Phase)+.37*FMath::Cos(1.69*Phase+.7*K);
            const double Sweep=H*(3.45*Draft+2.35*Curl);
            const double Reach=(R.Reach+(K<4 ? 6. : 13.)*Fuel)*Size*(.95+.16*FMath::Sin(Wave)+.08*FMath::Sin(1.59*Wave))*
                (1.-Quench*(K<4 ? .35 : .65));
            const double Crest=FMath::Sin(Phase*1.35+.8*K);
            const double Taper=FMath::Sqrt(1.-.996*H)*(1.-.34*H);
            const double Width=R.Width*Size*Taper*(.96+.22*Crest+.10*Curl);
            const double Lean=R.Yaw+.25*H*Crest;
            Centre={R.X-(K<4 ? 0. : 17.8)*Fuel+H*(1.9*FMath::Cos(Phase)+.95*Draft),
                    R.Y*(1.-.37*H)+Sweep,-4.+3.3*Fuel+Reach*H};
            Edge=FVector(Lean,1.,H*.18*Curl)*Width;
        },FPlume::Rows,5);

        // Low red seams cross the charred wood. A few pinpricks of ash
        // curve up and cool. Each spark dies before its next cycle begins.
        constexpr int Banks=15;
        Cinders.Draw({3.1f*Pulse,.53f,.12f,.89f*FMath::SmoothStep(.004f,.17f,Heat)},Banks+6,
            [&](int K,double H,FVector& Centre,FVector& Edge)
        {
            if (K<Banks)
            {
                const double Glow=Size*(.88+.12*FMath::Sin(T*(1.13+.037*K)+K*2.37));
                Centre={-8.+(K*13)%31,-22.+(K*17)%45,-3.9+.38*(K%3)+(H-.5)*1.72*Glow};
                // Relative to (461,-235,81). Follow the bark of the 0.56x
                // bundle at (470,-235,77), brightening by the two lashings.
                if (Fuel>0.f)
                {
                    const bool Top=K%3==0;
                    const double DZ=1.65*FMath::Sin(2.27*K)+1.4*(H-.5);
                    const FVector Bark((Top ? 2.26 : -3.94)+.068*DZ*DZ,
                        -18.+(K*17)%37,(Top ? 12.02 : 1.82)+DZ);
                    Centre=FMath::Lerp(Centre,Bark,double(Fuel));
                }
                Edge=FVector(.28*FMath::Cos(4.1*K),1.,.12*FMath::Sin(2.2*K))*((2.+.55*(K%4))*Glow);
                return;
            }
            const int I=K-Banks;
            const double Cycle=T*(.37+.029*I)+.381*I;
            const double U=FMath::Min(1.,FMath::Frac(Cycle)*2.65);
            const double Seed=FMath::Sin(13.71*I+4.57*FMath::FloorToDouble(Cycle));
            const double Fade=FMath::SmoothStep(.03,.24,U)*(1.-FMath::SmoothStep(.51,1.,U))*Size;
            const double Z=(24.+6.*Seed)*U*(1.45-.45*U);
            Centre={7.+I*1.62+2.*Seed-13.*Fuel,-14.+I*5.+Seed*4.+U*(4.8*Draft+Seed*3.),
                    -2.6+10.*Fuel+Z+(H-.5)*Fade*2.15};
            Edge=FVector(.015,.21,0.)*Fade;
        },6);
        // A single wavering thread appears as the glow vanishes. Motion
        // travels upward from the twig, thinning out beneath the chimney.
        const double Age=SecondsSinceImpact;
        const double Rise=FMath::SmoothStep(.38,1.82,Age);
        const float Fade=float(FMath::SmoothStep(.38,.87,Age)*(1.-FMath::SmoothStep(6.,11.,Age)));
        Smoke.Draw({.68f,.78f,.91f,.46f*Fade},1,[&](int,double H,FVector& Centre,FVector& Edge)
        {
            const double Z=24.*H*Rise;
            const double W=Age*3.3-Z*.19;
            const double Curl=Z*(.13*FMath::Sin(W)+.064*FMath::Cos(W*1.83));
            Centre={-.08*Z*FMath::Cos(W),Curl,-.55+Z};
            Edge=FVector(.28,1.,0.)*((.63+H*2.5)*(.88+.21*FMath::Cos(W*2.3)));
        });
    }

    // The shared Basket asset includes a baked splinter. Reuse its willow
    // colours only. The loft needs one empty basket in both cooked and PIE.
    static void MakeBasket(FDecor& D,const FPalette& P,const FVector& Position)
    {
        UStaticMesh* Source=Asset(TEXT("Basket"));
        FPaint* Willow=Slot(Source,TEXT("M_HmWillow"));
        FPaint* Cord=Slot(Source,TEXT("M_HmKnotted"));
        FPaint* Paint[]={P.DarkWood ? P.DarkWood : P.Wood,Willow ? Willow : P.Wood,Cord ? Cord : P.Wood};
        auto* Basket=D.Component<UProceduralMeshComponent>();
        Basket->SetRelativeTransform(FTransform(Position)*D.Frame);
        Basket->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Basket->SetGenerateOverlapEvents(false);
        Basket->SetVisibleInRayTracing(false);
        struct FBraid
        {
            TArray<FVector> V,N;
            TArray<FVector2D> UV;
            TArray<int32> I;
        };
        FBraid Reeds[3];
        // The major axis of a flattened weaver follows the fixed guide.
        // Duplicate the circumference seam for stable UVs and smooth normals.
        TArray<FVector> Path;
        auto Strand=[&](int Material,const FVector& Guide,double Depth,double Width,bool Loop)
        {
            FBraid& S=Reeds[Material];
            constexpr int Sides=6;
            const int Count=Path.Num();
            double Length=0.;
            for (int K=0;K<Count+int(Loop);++K)
            {
                const int Index=K%Count;
                const int Prev=Index ? Index-1 : Loop ? Count-1 : 0;
                const int Next=Index+1<Count ? Index+1 : Loop ? 0 : Count-1;
                const FVector Axis=(Path[Next]-Path[Prev]).GetSafeNormal();
                const FVector A=FVector::CrossProduct(Axis,Guide).GetSafeNormal();
                const FVector B=FVector::CrossProduct(Axis,A);
                if (K) Length+=FVector::Distance(Path[Index],Path[Prev]);
                for (int J=0;J<=Sides;++J)
                {
                    const double Angle=J*(2.*UE_DOUBLE_PI/Sides);
                    const FVector U=A*FMath::Cos(Angle),W=B*FMath::Sin(Angle);
                    const int Q=S.V.Add(Path[Index]+U*Depth+W*Width);
                    S.N.Add((U/Depth+W/Width).GetSafeNormal());
                    S.UV.Emplace(double(J)/Sides,Length*.12);
                    if (K && J) S.I.Append({Q-Sides-2,Q-1,Q,Q-Sides-2,Q,Q-Sides-1});
                }
            }
            Path.Reset();
        };
        constexpr int Stakes=28;
        auto Wall=[](double Angle,double Height,double Offset)
        {
            const double Scale=.76+.24*Height/31.;
            return FVector((18.2*Scale+Offset)*FMath::Cos(Angle),
                           (28.8*Scale+Offset)*FMath::Sin(Angle),Height);
        };
        // Willow uprights terminate inside the foot and top binding.
        for (int J=0;J<Stakes;++J)
        {
            const double Angle=J*(2.*UE_DOUBLE_PI/Stakes);
            for (double H : {1.5,15.,30.6}) Path.Add(Wall(Angle,H,0.));
            Strand(0,FVector::ForwardVector,.42,.42,false);
        }
        for (int Row=0;Row<17;++Row)
        {
            for (int J=0;J<2*Stakes;++J)
            {
                const double Angle=J*(UE_DOUBLE_PI/Stakes);
                const double H=2.72+1.62*Row+.095*FMath::Sin(3.*Angle+Row*.71);
                const double Wave=.92*FMath::Cos(.5*UE_DOUBLE_PI*J)*(Row%2 ? -1. : 1.);
                Path.Add(Wall(Angle,H,Wave));
            }
            Strand(Row==2 || Row==14 ? 0 : Row%4==0 ? 2 : 1,FVector::UpVector,.43,.98,true);
        }
        // A low oval bottom, concentric coils inside and a double rolled lip.
        D.Bead(Paint[0],Position+FVector(0.,0.,1.24),{14.,22.5,1.24});
        for (int J=1;J<=9;++J)
        {
            for (int K=0;K<32;++K)
            {
                const double A=K*(2.*UE_DOUBLE_PI/32.);
                Path.Emplace(1.48*J*FMath::Cos(A),2.36*J*FMath::Sin(A),2.32);
            }
            Strand(J%2 ? 1 : 2,FVector::UpVector,1.24,.47,true);
        }
        for (double H : {1.35,29.8,31.2})
        {
            for (int J=0;J<2*Stakes;++J)
                Path.Add(Wall(J*(UE_DOUBLE_PI/Stakes),H,0.));
            Strand(H<31. ? 0 : 1,FVector::UpVector,1.35,1.35,true);
        }
        // A pair of arched handholds at the narrow ends. Two willow
        // strands twist around one another and disappear into the rim.
        for (double Side : {-1.,1.})
        {
            for (double Twist : {-1.,1.})
            {
                for (int K=0;K<=40;++K)
                {
                    const double A=K*(UE_DOUBLE_PI/40.);
                    const double R=11.2+.65*Twist*FMath::Cos(10.*A);
                    Path.Emplace(R*FMath::Cos(A),
                                 Side*(22.3+6.6*FMath::Sin(A)+.65*Twist*FMath::Sin(10.*A)),
                                 29.8+R*FMath::Sin(A));
                }
                Strand(Twist<0. ? 0 : 1,FVector::RightVector,.81,.81,false);
            }
            for (double End : {-1.,1.})
                for (int J=0;J<3;++J)
                {
                    const double A=.17+.061*J;
                    const FVector Centre(End*11.2*FMath::Cos(A),Side*(22.3+6.6*FMath::Sin(A)),29.8+11.2*FMath::Sin(A));
                    for (int K=0;K<12;++K)
                    {
                        const double T=K*(2.*UE_DOUBLE_PI/12.);
                        Path.Add(Centre+FVector(1.53*FMath::Cos(T),1.33*FMath::Sin(T),-.78*Side*FMath::Sin(T)));
                    }
                    Strand(2,FVector::UpVector,.34,.34,true);
                }
        }
        for (int J=0;J<3;++J)
        {
            const auto& S=Reeds[J];
            Basket->CreateMeshSection(J,S.V,S.I,S.N,S.UV,{},{},false);
            Basket->SetMaterial(J,Paint[J]);
        }
        Basket->RegisterComponent();
    }

    // Two tapered pieces share one strip of bark on the underside of the
    // break. The grip section stays straight over the full width of the palm.
    void MakeTwig(FDecor& D,const FPalette& P)
    {
        for (int Half=0; Half<2; ++Half)
        {
            auto* C=D.Component<UProceduralMeshComponent>();
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetGenerateOverlapEvents(false);
            C->SetVisibleInRayTracing(false);
            struct FSurface
            {
                TArray<FVector> V,N;
                TArray<FVector2D> UV;
                TArray<int32> I;
            };
            FSurface Sections[3];
            struct FKnot { FVector At; double R; };
            auto Shoot=[&](int Material,std::initializer_list<FKnot> Path)
            {
                auto& S=Sections[Material];
                constexpr int Sides=12;
                for (auto It=Path.begin(); It!=Path.end(); ++It)
                {
                    const bool First=It==Path.begin(), Last=It+1==Path.end();
                    const auto& A=First ? *It : *(It-1);
                    const auto& B=Last ? *It : *(It+1);
                    const FVector Along=(B.At-A.At).GetSafeNormal();
                    const FVector U=FVector::CrossProduct(Along,FVector::UpVector).GetSafeNormal();
                    const FVector V=FVector::CrossProduct(Along,U);
                    for (int J=0; J<=Sides; ++J)
                    {
                        const double T=J*2.*UE_DOUBLE_PI/Sides;
                        const FVector Out=U*FMath::Cos(T)+V*FMath::Sin(T);
                        const double Radius=It->R*(1.+.045*FMath::Sin(3.*T+It->At.Y)+.06*FMath::Cos(5.*T));
                        // Matching jagged ends fit together until the snap.
                        FVector Pt=It->At+Radius*Out;
                        if (FMath::Abs(It->At.Y+8.)<.08 && It->R>.6)
                            Pt.Y+=.19*FMath::Sin(5.*T)+.11*FMath::Cos(3.*T);
                        const int K=S.V.Add(Pt);
                        S.N.Add((Out-Along*((B.R-A.R)/FVector::Distance(B.At,A.At))).GetSafeNormal());
                        S.UV.Emplace(double(J)/Sides,It->At.Y*.14);
                        if (!First && J) S.I.Append({K-Sides-2,K-1,K,K-Sides-2,K,K-Sides-1});
                    }
                }
            };
            if (!Half)
            {
                Shoot(0,{{{0,-8.04,0},.69},{{-.13,-6.8,.07},.76},{{0,-5,0},.73},{{0,1,0},.8},
                         {{0,5,0},.84},{{-.35,6.6,.18},.98},{{-.22,7.3,.28},.87},{{.18,10.,.87},.91}});
                Shoot(1,{{{0,-8.09,0},.01},{{0,-8.04,0},.695}});
                Shoot(2,{{{-.69,-7.18,.12},.04},{{-.87,-6.78,.2},.093},{{-.75,-6.61,.39},.03}});
                Shoot(2,{{{-1.14,6.52,.38},.075},{{-1.24,6.94,.45},.12},{{-1.,7.53,.61},.04}});
                Shoot(1,{{{.18,10.,.87},.91},{{.2,10.05,.87},.01}});
                Shoot(0,{{{-.2,6.3,.15},.53},{{-.85,7.3,1.4},.31},{{-1.6,8.35,1.89},.09}});
                Shoot(2,{{{0,-7.35,-.52},.16},{{0,-8.,-.67},.13},{{0,-8.43,-.65},.095}});
                Shoot(1,{{{-.34,-7.55,.14},.14},{{-.3,-8.5,.28},.02}});
            }
            else
            {
                Shoot(0,{{{0,-8.,0},.69},{{-.21,-10.7,.1},.63},{{.06,-14.,.18},.56},
                    {{.18,-16.1,.5},.64},{{.33,-18.,.54},.42},{{.84,-22.3,.4},.34},
                    {{1.76,-25.1,1.1},.21},{{1.94,-29.,1.62},.055}});
                Shoot(1,{{{0,-8.,0},.69},{{0,-7.94,0},.01}});
                Shoot(2,{{{-.51,-9.,.25},.03},{{-.79,-10.2,.35},.09},{{-.71,-11.8,.14},.025}});
                Shoot(2,{{{-.44,-13.,.58},.05},{{-.51,-13.68,.37},.12},{{-.42,-14.22,.33},.04}});
                Shoot(2,{{{-.3,-15.73,.69},.05},{{-.4,-16.2,.72},.15},{{-.27,-17.,.98},.06}});
                Shoot(0,{{{.14,-15.8,.48},.43},{{-.34,-18.3,2.1},.28},{{-.7,-22.,3.4},.15},{{-.11,-23.7,4.55},.04}});
                Shoot(0,{{{.7,-21.5,.4},.26},{{1.45,-23.1,-.72},.15},{{1.85,-25.4,-1.62},.04}});
                Shoot(2,{{{.06,-8.04,-.66},.14},{{.06,-8.67,-.56},.19},{{0,-9.6,-.46},.12}});
                Shoot(1,{{{-.51,-9.4,.05},.08},{{-.38,-7.72,.23},.025}});
            }
            FPaint* Paint[]={P.DarkWood,P.Wood,P.Clay};
            for (int J=0;J<3;++J)
            {
                const auto& S=Sections[J];
                C->CreateMeshSection(J,S.V,S.I,S.N,S.UV,{},{},false);
                C->SetMaterial(J,Paint[J]);
            }
            C->SetVisibility(false);
            C->RegisterComponent();
            Twig[Half]=C;
        }
    }

    void Stove(FDecor& D, const FPalette& P)
    {
        D.Model(Hood(P.Iron),FVector::ZeroVector);
        D.Bar(P.Iron,{480.,0.,142.},{480.,0.,RoofHeight(85.)+7.},12.);
        for (double Z : {145.,152.,214.,261.})
            D.Bar(P.Black,{480.,0.,Z-2.},{480.,0.,Z+2.},14.);
        D.Bar(P.Steel,{480.,0.,144.},{480.,0.,145.5},14.8);
        for (double S : {-1.,1.})
        {
            FVector Last=FVector::ZeroVector;
            for (int32 K=0; K<=36; ++K)
            {
                const double H=.69*FMath::Sin(.5*UE_DOUBLE_PI*K/36.);
                const FVector Here=Shell(H,S*Mouth(H));
                if (K) D.Bar(P.Black,Last,Here,1.72);
                Last=Here;
                if (K%3==0)
                {
                    const FVector Bolt=Shell(H,S*(Mouth(H)+.102));
                    D.Bead(P.Brass,Bolt,FVector(.95));
                }
            }
        }
        for (int32 J=0; J<72; ++J)
        {
            const double A=2.*UE_DOUBLE_PI*J/72.;
            const FVector V=Shell(0.,A), W=Shell(0.,A+2.*UE_DOUBLE_PI/72.);
            D.Bar(P.Black,V,W,2.4);
            D.Bar(P.Steel,V-FVector(0,0,3.),W-FVector(0,0,3.),.75);
        }
        D.Bead(P.Iron,{480.,0.,64.},{61.,82.,6.});
        D.Bead(P.Coal,{480.,0.,15.},{56.,77.,5.});
        for (double Y : {-58.,58.})
            D.Bar(P.Iron,{480.,Y,12.},{480.,Y,63.},8.);
        D.Box(P.Black,{507.,0.,39.},{8.,118.,47.});
        // The inside is the reverse face of the steel hood, open to the grate.
        for (int32 I=-7; I<=7; ++I)
            D.Bar(P.Black,{447.,I*5.,74.},{507.,I*5.,74.},1.05);
        // Broken charred ends and flakes, with a low pocket for the twig.
        FRandomStream Ash(913);
        for (int I=0; I<58; ++I)
        {
            const double X=Ash.FRandRange(450.f,490.f), Y=Ash.FRandRange(-33.f,33.f);
            const double Z=Ash.FRandRange(75.1f,76.8f);
            const FVector Size(Ash.FRandRange(3.f,10.f),Ash.FRandRange(2.f,6.f),Ash.FRandRange(1.f,4.2f));
            const FRotator R(Ash.FRandRange(-23.f,23.f),Ash.FRandRange(-90.f,90.f),Ash.FRandRange(-25.f,25.f));
            D.Group(I%3 ? D.Cube : D.Ball,I%4 ? P.Coal : P.Black,FTransform(R,FVector(X,Y,Z),Size*.01));
            D.Group(D.Cube,P.Coal,FTransform(R+FRotator(-9.,29.,18.),FVector(X-1.,Y+.5,Z+.6),Size*.008));
        }
        CoalGlow = D.Model(D.Ball,{468.,0.,76.1},0.,FVector(.18,.24,.021),P.Light);
        CoalGlow->SetCastShadow(false);
        if (auto* Shader=LoadObject<FPaint>(nullptr,TEXT("/Engine/EngineMaterials/Widget3DPassThrough_Translucent.Widget3DPassThrough_Translucent")))
        {
            Flame.Build(D,Shader,false);
            Smoke.Build(D,Shader,true);
            Cinders.Build(D,Shader,false,true);
        }
        Fire = D.Lamp({462.,0.,94.},0.f,224.f,{1.f,.365f,.095f},12.f);
        D.Lamp({337.,-134.,271.},11.f,420.f,{1.f,.485f,.21f},37.f,true);
        MakeBasket(D,P,{431.,102.,0.});
        MakeTwig(D,P);
    }

    void Broadcast(FDecor& D, const FPalette& P, UStaticMesh* Desk,FPart* Spare)
    {
        auto* Rig=D.Model(Desk,{160.,397.,0.},-90.);
        // Both desks share the prop. Neither should show the baked reply.
        for (int32 I=0; I<Desk->GetStaticMaterials().Num(); ++I)
            if (Desk->GetStaticMaterials()[I].MaterialSlotName.ToString().StartsWith(TEXT("M_Sign_")))
                for (auto* PC : {Rig,Spare}) PC->SetMaterial(I,Slot(Desk,TEXT("M_HmChat")));
        if (auto* Mug=D.Model(Asset(TEXT("Cup")),{92.9,369.9,76.6},-90.))
        {
            const int32 Liquid=Mug->GetMaterialIndex(TEXT("M_HmTea"));
            if (Liquid!=INDEX_NONE)
                if (auto* Coffee=Slot(Asset(TEXT("Loft")),TEXT("M_Loft_Coffee")))
                    Mug->SetMaterial(Liquid,Coffee);
        }
        D.Lamp({157.,340.,138.},1.7f,184.f,{.21f,.54f,1.f},28.f);
        D.Lamp({201.,404.,224.},2.4f,192.f,{1.f,.42f,.17f});
        D.Bar(P.Wood,{160.,425.,174.},{160.,425.,180.},13.);
        D.Bar(P.Brass,{160.,425.,176.},{160.,425.,177.},13.2);
        D.Bead(P.Ivory,{160.,425.,180.},{10.,10.,2.});
        for (double X : {153.,166.})
        {
            D.Bar(P.Ink,{X,427.,180.},{X,427.,185.},2.7);
            D.Bar(P.Bottle,{X,427.,185.},{X,427.,189.},2.);
            D.Bar(P.Bottle,{X,427.,189.},{X,427.,192.},1.1);
        }
        D.Box(P.DarkWood,{160.,423.,185.},{7.,6.,7.});
        for (double S : {-1.,1.})
            D.Bar(P.Brick,{160.,423.,192.},{160.+S*4.,423.,188.},2.9);
        D.Box(P.Black,{160.,419.89,185.},{3.1,.2,3.8});
        Window = D.Model(D.Cube,{160.,419.7,185.},0.,{.024,.002,.029},P.Gold);
        if (P.Glass && P.Glass->GetBlendMode()==BLEND_Translucent)
            D.Bead(P.Glass,{160.,425.,191.},FVector(15.));
        SetWindowLit(false);
    }

public:
    FWLGFlourBag Flour;

    // The oak grip fits over the brass core in Blender/Loft/architecture.py.
    // The bolt is locked. Its spindle only has three degrees of free play.
    FTransform PressLever(double Amount)
    {
        const FVector Pivot=LeverPivot();
        const FQuat Dip(FVector::ForwardVector,FMath::DegreesToRadians(3.1*Amount));
        const FVector Axis=Dip.RotateVector(FVector(0.,-1.,0.));
        if (auto* C=Lever.Get())
            C->SetRelativeLocationAndRotation(Pivot+Axis*7.7,FQuat::FindBetweenNormals(FVector::UpVector,Axis));
        return FTransform(Dip*FRotator(0.,180.,0.).Quaternion(),Pivot+Axis*9.3);
    }

    bool Build(UWorld* World, FVector Origin, bool bVisibleImmediately=true)
    {
        Reset();
        if (!World || !World->IsGameWorld() || World->bIsTearingDown) return false;
        UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube"));
        UStaticMesh* Ball = LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Sphere.Sphere"));
        UStaticMesh* Tube = LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
        UStaticMesh* Hearth=Asset(TEXT("Hearth"));
        UStaticMesh* Desk=Asset(TEXT("Desk"));
        UStaticMesh* Loft=Asset(TEXT("Loft"));
        if (!Cube || !Ball || !Tube || !Hearth || !Desk || !Loft) return false;
        // On first PIE these images can still be building when the camera starts.
        // Finish only this set, leaving unrelated landscape streaming alone.
        TArray<UTexture*> Images;
        for (const TCHAR* Name : {TEXT("Brick"),TEXT("Grain"),TEXT("Dusk")})
        {
            const FString Path=FString::Printf(
                TEXT("/Game/WLG_Story/Props/Loft/SM_WLG_Loft/Textures/T_Loft_%s.T_Loft_%s"),Name,Name);
            if (auto* Image=LoadObject<UTexture2D>(nullptr,*Path)) Images.Add(Image);
        }
#if WITH_EDITOR
        if (bVisibleImmediately) FTextureCompilingManager::Get().FinishCompilation(Images);
#endif
        for (UTexture* Image : Images) Image->SetForceMipLevelsToBeResident(6.f);
        FActorSpawnParameters Params;
        Params.ObjectFlags |= RF_Transient;
        AActor* Owner = World->SpawnActor<AActor>(Params);
        if (!Owner) return false;
        Set = Owner;
        Owner->Tags.Add(TEXT("WLG_Loft"));
        auto* Root = NewObject<USceneComponent>(Owner,NAME_None,RF_Transient);
        Owner->SetRootComponent(Root);
        Root->SetMobility(EComponentMobility::Movable);
        Root->SetWorldLocation(Origin);
        Root->RegisterComponent();
        FDecor D{Owner,Cube,Ball,Tube,{}};
        FPalette P{
            Slot(Hearth,TEXT("M_Ash")),Slot(Hearth,TEXT("M_HmWalnut")),
            Slot(Hearth,TEXT("M_Graphite")),Slot(Hearth,TEXT("M_Grip")),
            Slot(Hearth,TEXT("M_Brass")),Slot(Hearth,TEXT("M_Ivory")),
            Slot(Hearth,TEXT("M_HmBalsam")),Slot(Hearth,TEXT("M_HmTile")),
            Slot(Hearth,TEXT("M_HmBrick")),Slot(Hearth,TEXT("M_HmCinder")),
            Slot(Hearth,TEXT("M_HmHot")),Slot(Hearth,TEXT("M_Amber")),
            Slot(Desk,TEXT("M_HmGame")),Slot(Asset(TEXT("Jar")),TEXT("M_Jar_SodaLime")),
            Slot(Desk,TEXT("M_Nickel"))
        };
        if (!P.Wood || !P.Iron || !P.Light) { Reset(); return false; }
        // The glass and the city use different shaders. The texture being
        // resident alone doesn't guarantee a lit skyline in the first shot.
        // The prologue opens on the room. When preparing it under the storm,
        // let the compiler work during the rover shot and the walk to the door.
        if (bVisibleImmediately)
        {
            if (P.Glass) P.Glass->EnsureIsComplete();
            if (auto* Skyline=Slot(Loft,TEXT("M_Loft_Dusk"))) Skyline->EnsureIsComplete();
        }
        Room(D,Loft);
        ReadingSconce(D,P);
        BathLantern(D,P);
        Lever=D.Model(D.Tube,{},0.,{.047,.047,.165},P.Wood);
        PressLever(0.);
        D.Bead(P.Brass,LeverPivot(),FVector(2.6));
        Flour.Build(Owner);
        StreamChair(D,Loft,bVisibleImmediately);
        Oven.Build(D,Slot(Loft,TEXT("M_Loft_Amber")));
        if (!Television.Build(Owner)) UE_LOG(LogTemp,Warning,TEXT("WLG_LOFT television unavailable"));
        City.Build(D,Slot(Loft,TEXT("M_Loft_Dusk")));
        auto* Spare=D.Model(Desk,{512.,10.,0.},-180.);
        D.Frame=FTransform(FVector(0.,-235.,0.));
        Stove(D,P);
        // Rotate the rig and all its detailed sockets about the same pivot as FPanel.
        D.Frame=FTransform(FRotator(0.,-90.,0.),WLGStream::DeskPoint(FVector::ZeroVector));
        Broadcast(D,P,Desk,Spare);
        D.Frame=FTransform::Identity;
        if (!Monitors.Build(Owner)) UE_LOG(LogTemp,Warning,TEXT("WLG_LOFT monitor setup failed"));
        // Leave the ceiling above the seating area free of the unmounted fill.
        D.Flush();
        Tick(0.f,bVisibleImmediately ? 1.f : 0.f,bVisibleImmediately ? 0.f : 100.f);
        UE_LOG(LogTemp,Display,TEXT("WLG_LOFT ready groups=%d"),D.Groups.Num());
        return true;
    }

    FWLGTelevision& TV() { return Television; }
    const FWLGTelevision& TV() const { return Television; }
    void DrawChat(UCanvas* Canvas) const { Monitors.DrawChat(Canvas); }

    void UpdateMonitors(const FWLGPrologue& Flow)
    {
        if (AActor* Owner=Set.Get()) Monitors.Update(Owner,Flow);
    }

    void SetWindowLit(bool Lit)
    {
        if (auto* C = Window.Get()) C->SetVisibility(Lit);
    }

    // The branch and the bare hand sample exactly the same grip transform.
    // After release the wrist follows through, independently of the flight.
    static FTransform TwigGrip(double T)
    {
        const double Lift=FMath::SmoothStep(double(FWLGPrologue::GrabAt),2.56,T);
        const double Out=FMath::SmoothStep(4.,5.12,T);
        const double Flick=FMath::SmoothStep(5.15,5.63,T);
        const double Jolt=FMath::Max(0.,T-FWLGPrologue::SnapAt);
        const double Kick=FMath::Sin(17.*Jolt)*FMath::Exp(-5.*Jolt);
        const double Arc=Lift*(1.-Lift);
        FVector At=FMath::Lerp(FVector(429.,-126.,24.),FVector(381.,-161.,122.),Lift);
        At+=FVector(27.,12.,44.)*Arc;
        At=FMath::Lerp(At,FVector(367.,-214.,112.),Out);
        At+=FVector(28.,-11.,2.)*Flick+FVector(-.5,0.,1.4)*Kick;
        FRotator R=FMath::Lerp(FRotator(-32.,8.,-47.),FRotator(-14.,28.,-6.),Lift);
        R=FMath::Lerp(R,FRotator(-10.,0.,-8.),Out);
        R.Pitch+=12.*Flick;
        R.Roll+=2.6*Kick;
        return FTransform(R,At);
    }

    void Tick(float Dt,float Coal,float TwigTime=100.f,float Fuel=0.f)
    {
        if (!Set.IsValid()) return;
        Clock+=Dt;
        Oven.Update(Clock);
        City.Update(Set.Get());
        Television.Tick(Dt);
        const float Age=TwigTime-FWLGPrologue::ImpactAt;
        // The prologue drives the quench. After the player stands up the
        // grate stays cold, including the view through the returning door,
        // until the carried firewood actually lands.
        const float Load=FMath::Clamp(Fuel,0.f,1.f);
        const float Heat=FMath::Clamp(Coal,0.f,1.f)*(TwigTime>=FWLGPrologue::StandAt ? Load : 1.f);
        UpdateHearth(Heat,Age,Load);
        if (!Twig[0].IsValid() || !Twig[1].IsValid()) return;
        // The basket holds the actual pickup until the hand closes on it.
        const bool ShowTwig=TwigTime>=0.f && Age<.8f;
        for (auto& Piece:Twig) if (Piece->IsVisible()!=ShowTwig) Piece->SetVisibility(ShowTwig);
        if (!ShowTwig) return;
        const double T=TwigTime, Release=FWLGPrologue::ReleaseAt;
        const double D=FMath::Max(0.,T-FWLGPrologue::SnapAt);
        double Bend=96.*(1.-FMath::Exp(-4.65*D)*(FMath::Cos(10.*D)+.465*FMath::Sin(10.*D)));
        Bend+=16.*FMath::Sin(UE_DOUBLE_PI*FMath::SmoothStep(4.05,5.08,T));
        FTransform Stem=TwigGrip(FMath::Min(T,Release));
        if (T>=Release)
        {
            const double Duration=FWLGPrologue::ImpactAt-Release;
            const double U=FMath::Clamp((T-Release)/Duration,0.,1.);
            const double Bounce=FMath::Max(0.,double(Age));
            const double Hop=FMath::Abs(FMath::Sin(26.*Bounce))*FMath::Exp(-13.*Bounce);
            FVector At=FMath::Lerp(Stem.GetLocation(),FVector(461.,-227.,81.),U);
            At.Z+=490.*Duration*Duration*U*(1.-U)+3.6*Hop;
            FRotator R=FMath::Lerp(Stem.Rotator(),FRotator(4.,-14.,0.),U);
            R.Roll+=6.*Hop;
            Stem=FTransform(R,At);
            // The dangling end trails the toss and folds sideways onto the grate.
            Bend=FMath::Lerp(Bend,176.,FMath::SmoothStep(.18,.98,U))-5.*Hop;
        }
        const FVector Hinge(0.,-8.,-.67);
        const FQuat Swing(FVector::ForwardVector,FMath::DegreesToRadians(Bend));
        const FTransform Fold(Swing,Hinge-Swing.RotateVector(Hinge));
        Twig[0]->SetRelativeTransform(Stem);
        Twig[1]->SetRelativeTransform(Fold*Stem);
    }

    void Reset()
    {
        Lever.Reset();
        Flour=FWLGFlourBag{};
        Television.Reset();
        if (AActor* Owner=Set.Get())
            if (UWorld* World=Owner->GetWorld(); World && !World->bIsTearingDown)
                Owner->Destroy();
        Set.Reset();
        Monitors = {};
        City = {};
        Oven={};
        Fire.Reset();
        Window.Reset();
        CoalGlow.Reset();
        Flame={};
        Smoke={};
        Cinders={};
        for (auto& Piece:Twig) Piece.Reset();
        Clock=0.f;
    }
};
