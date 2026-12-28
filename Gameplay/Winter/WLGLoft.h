#pragma once

#include "CoreMinimal.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#if WITH_EDITOR
#include "TextureCompiler.h"
#endif
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "MeshDescription.h"
#include "MeshElementRemappings.h"
#include "StaticMeshAttributes.h"
#include "WLGStream.h"

// All coordinates in this set are local centimetres. The whole set moves with
// its one transient root. No map packages, shared meshes or materials are edited.
class FWLGLoft
{
    using FPart = UStaticMeshComponent;
    using FPaint = UMaterialInterface;
    TWeakObjectPtr<AActor> Set;
    WLGStream::FDesk Monitors;
    TWeakObjectPtr<UPointLightComponent> Fire;
    TWeakObjectPtr<FPart> CoalGlow;
    static constexpr int32 ChipCount = 7;
    TWeakObjectPtr<FPart> Chips[ChipCount];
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
        UStaticMesh::FBuildMeshDescriptionsParams P;
        P.bMarkPackageDirty = false;
        P.bCommitMeshDescription = false;
        P.bFastBuild = true;
        return Mesh->BuildFromMeshDescriptions({&Data},P) ? Mesh : nullptr;
    }

    // The exported basket was frozen in its rest pose with the last chip
    // inside it. Remove only the two chip sections from a temporary copy.
    static UStaticMesh* EmptyBasket(UStaticMesh* Basket)
    {
#if WITH_EDITORONLY_DATA
        FMeshDescription Data;
        if (Basket && Basket->CloneMeshDescription(0, Data))
        {
            const auto Names = FStaticMeshAttributes(Data).GetPolygonGroupMaterialSlotNames();
            TArray<FPolygonID> Remove;
            for (const FPolygonID Id : Data.Polygons().GetElementIDs())
            {
                const FName Name = Names[Data.GetPolygonPolygonGroup(Id)];
                if (Name == TEXT("M_Ash") || Name == TEXT("M_HmBiscuit")) Remove.Add(Id);
            }
            if (Remove.Num() > 0 && Remove.Num() < Data.Polygons().Num())
            {
                Data.DeletePolygons(Remove);
                FElementIDRemappings Remap;
                Data.Compact(Remap);
                if (UStaticMesh* Empty = Bake(Data,Basket->GetStaticMaterials())) return Empty;
            }
        }
#endif
        return Basket;
    }

    // Spherical stove with an arched opening. The window follows the same
    // ellipsoid and boundary as the metal, instead of cutting through the grate.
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

    static UStaticMesh* Hood(FPaint* Metal, FPaint* Glass)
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
        auto Skin = [&](bool Pane, FPaint* M)
        {
            const FName Name(Pane ? TEXT("StoveGlass") : TEXT("StoveMetal"));
            const auto Group = Data.CreatePolygonGroup();
            Attr.GetPolygonGroupMaterialSlotNames()[Group] = Name;
            Slots.Emplace(M,Name);
            const int32 Sides = Pane ? 26 : 72;
            const int32 Rows = Pane ? 20 : 32;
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
                    const double A = Pane ? Arc*(2.*U-1.) : Arc + U*2.*(UE_DOUBLE_PI-Arc);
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
                        if (!Pane || J != Rows)
                        {
                            const FVertexInstanceID Other[] = {Prev[I-1],Row[I],Row[I-1]};
                            Data.CreateTriangle(Group,Other);
                        }
                    }
                }
                Prev = MoveTemp(Row);
            }
        };
        Skin(false,Metal);
        if (Glass && Glass->GetBlendMode() == BLEND_Translucent) Skin(true,Glass);
        return Bake(Data,Slots);
    }

    // Batch the repeated woodwork, bricks, trim, rivets and lamp fittings.
    // The only moving pieces are the last ember and the seven small splinters.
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

        void Block(FVector P, FVector Size, bool Interactive=false)
        {
            auto* C = Component<UBoxComponent>();
            C->SetBoxExtent(Size*.5);
            C->SetRelativeLocation(P);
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

    TWeakObjectPtr<FPart> Window;
    struct FPalette
    {
        FPaint *Wood, *DarkWood, *Iron, *Black, *Brass, *Ivory, *Ink, *Clay, *Brick, *Coal,
               *Light, *Gold, *Bottle, *Glass, *Steel;
    };

    static void Room(FDecor& D, UStaticMesh* Loft)
    {
        D.Model(Loft,FVector::ZeroVector);
        // Same h,v centimetres as Blender/Loft. The exit remains at (-500,0,0).
        auto Solid = [&](FVector P, FVector Size, bool Interactive=false)
        {
            D.Block({565.-P.X,450.-P.Y,P.Z},Size,Interactive);
        };
        Solid({532.5,450.,-2.},{1065.,900.,4.});
        Solid({-6.,450.,117.},{12.,900.,234.});
        Solid({532.5,-6.,250.},{1089.,12.,500.});
        Solid({532.5,906.,250.},{1089.,12.,500.});
        Solid({1071.,197.5,117.},{12.,395.,234.});
        Solid({1071.,702.5,117.},{12.,395.,234.});
        Solid({1071.,450.,226.},{12.,110.,16.});
        // Block only the two actual roof slopes. The ridge stays high and open.
        for (double S : {-1.,1.})
        {
            auto* C = D.Component<UBoxComponent>();
            C->SetBoxExtent(FVector(300.,450.,6.));
            C->SetRelativeLocationAndRotation(FVector(32.5+S*266.25,0.,372.),FRotator(-S*26.565,0.,0.));
            C->SetGenerateOverlapEvents(false);
            C->SetCollisionProfileName(TEXT("BlockAll"));
            C->RegisterComponent();
        }
        // Divider, closed bathroom and recessed bathroom door.
        Solid({639.,424.,147.},{22.,382.,294.});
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
        Solid({116.5,796.,51.},{193.,48.,102.});
        Solid({69.,849.,38.},{42.,42.,76.});
        Solid({158.,849.,38.},{42.,42.,76.});
        // Two workstations. Leave the space at the streaming rig walkable.
        Solid({53.,211.,41.},{80.,194.,82.},true);
        Solid({53.,440.,41.},{80.,194.,82.});
        Solid({120.,452.,70.},{65.,68.,140.});
        Solid({85.,685.,73.},{126.,166.,146.},true);
        Solid({134.,583.,16.},{39.,61.,32.},true);
        Solid({1042.,560.,49.},{46.,90.,98.},true);
        D.Model(Asset(TEXT("Mat")),{-435.,0.,.2});
        // Winter fill, practicals and warm pools under the pendants.
        auto Glow = [&](double H, double V, double Z, float Cd, float Radius)
        {
            D.Lamp({565.-H,450.-V,Z},Cd,Radius,{1.f,.57f,.29f},16.f);
        };
        for (double Y : {239.,10.})
            D.Lamp({538.,Y,166.},14.f,382.f,{.31f,.57f,1.f},47.f);
        Glow(350.,642.,189.,10.f,304.f);
        Glow(466.,642.,189.,10.f,304.f);
        Glow(311.,852.,141.,2.8f,160.f);
        Glow(458.,850.,147.,2.8f,160.f);
        Glow(546.,852.,140.,2.8f,160.f);
        Glow(816.,116.,204.,16.f,334.f);
        Glow(857.,428.,216.,12.f,381.f);
        Glow(951.,507.,195.,9.f,290.f);
        Glow(369.,158.,317.,22.f,518.f);
        Glow(369.,459.,317.,24.f,488.f);
        Glow(369.,778.,317.,18.f,437.f);
        D.Lamp({173.,392.,131.},4.f,224.f,{.25f,.53f,1.f},42.f);
        D.Lamp({165.,-428.,292.},6.f,203.f,{1.f,.086f,.021f},29.f);
    }

    void Stove(FDecor& D, const FPalette& P)
    {
        D.Model(Hood(P.Iron,P.Glass),FVector::ZeroVector);
        D.Bar(P.Iron,{480.,0.,142.},{480.,0.,292.},12.);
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
        // Empty log cradle, exposed grate and a single cooling ember.
        D.Box(P.Black,{503.,0.,92.},{4.,99.,45.});
        for (int32 J=0; J<5; ++J)
            for (int32 I=0; I<7; ++I)
                D.Box((I+2*J)%3 ? P.Coal : P.DarkWood,
                      {499.,(I-3)*13.2+(J%2?2.:-2.),74.+8.9*J},{4.,12.7,8.35});
        for (int32 I=-7; I<=7; ++I)
            D.Bar(P.Black,{447.,I*5.,74.},{507.,I*5.,74.},1.05);
        for (int32 I=0; I<35; ++I)
            D.Bead(I%4?P.Coal:P.Black,{450.+(I*17)%40,-32.+(I*11)%63,75.+I%4},{4.8,3.8,2.8});
        CoalGlow = D.Model(D.Ball,{461.,0.,81.},0.,FVector(.11,.072,.054),P.Light);
        Fire = D.Lamp({461.,0.,87.},2.9f,218.f,{1.f,.175f,.028f},6.f);
        D.Lamp({337.,-134.,286.},21.f,470.f,{1.f,.54f,.25f},29.f,true);
        const FVector Basket(431.,102.,0.);
        D.Model(EmptyBasket(Asset(TEXT("Basket"))),Basket,180.);
        for (auto& Weak : Chips)
            Weak = D.Model(D.Cube,Basket,0.,FVector(.026,.017,.041),P.Wood);
    }

    void Broadcast(FDecor& D, const FPalette& P, UStaticMesh* Desk)
    {
        auto* Rig=D.Model(Desk,{160.,397.,0.},-90.);
        // Hide the baked "1001" card behind the live monitor.
        for (int32 I=0; I<Desk->GetStaticMaterials().Num(); ++I)
            if (Desk->GetStaticMaterials()[I].MaterialSlotName.ToString().StartsWith(TEXT("M_Sign_")))
                Rig->SetMaterial(I,Slot(Desk,TEXT("M_HmChat")));
        D.Model(Asset(TEXT("Cup")),{92.9,369.9,76.6},-90.);
        D.Lamp({157.,340.,138.},2.4f,196.f,{.21f,.54f,1.f},28.f);
        D.Lamp({201.,404.,224.},3.7f,212.f,{1.f,.42f,.17f});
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
        D.Model(Desk,{512.,10.,0.},-180.);
        D.Frame=FTransform(FVector(0.,-235.,0.));
        Stove(D,P);
        // Rotate the rig and all its detailed sockets about the same pivot as FPanel.
        D.Frame=FTransform(FRotator(0.,-90.,0.),WLGStream::DeskPoint(FVector::ZeroVector));
        Broadcast(D,P,Desk);
        D.Frame=FTransform::Identity;
        if (!Monitors.Build(Owner)) UE_LOG(LogTemp,Warning,TEXT("WLG_LOFT monitor setup failed"));
        D.Lamp({124.,19.,356.},34.f,751.f,{1.f,.68f,.45f},61.f);
        D.Flush();
        Tick(0.f,1.f,0.f);
        UE_LOG(LogTemp,Display,TEXT("WLG_LOFT ready groups=%d"),D.Groups.Num());
        return true;
    }

    void UpdateMonitors(const FWLGPrologue& Flow)
    {
        if (AActor* Owner=Set.Get()) Monitors.Update(Owner,Flow);
    }

    void SetWindowLit(bool Lit)
    {
        if (auto* C = Window.Get()) C->SetVisibility(Lit);
    }

    void Tick(float Dt, float Coal, float Splinter, FVector Palm = FVector(405.,-133.,79.))
    {
        if (!Set.IsValid()) return;
        Clock+=Dt;
        const float Heat=FMath::Clamp(Coal,0.f,1.f);
        if (UPointLightComponent* L=Fire.Get())
            L->SetIntensity(Heat*(2.62f+.21f*FMath::Sin(Clock*5.7f)+.12f*FMath::Sin(Clock*9.1f)));
        if (auto* C=CoalGlow.Get())
        {
            C->SetVisibility(Heat>.014f);
            C->SetRelativeScale3D(FVector(.11,.072,.054)*FMath::Max(.01f,Heat));
        }
        const double Lift=FMath::SmoothStep(0.,.49,double(Splinter));
        const double T=FMath::Clamp((double(Splinter)-.51)/.49,0.,1.);
        for (int32 I=0; I<ChipCount; ++I)
        {
            auto* C=Chips[I].Get();
            if (!C) continue;
            const double K=I-3.;
            // Match the projected size as the chip reaches the near-depth hand.
            const double Scale=1.-.64*Lift;
            const FVector Burst(K*1.95*T,(-17.+6.*I)*T,10.*K*T-88.*T*T);
            const FVector Pos=FMath::Lerp(FVector(431.,-133.,21.),Palm,Lift)+
                (FVector(-K*1.9,0.,K*3.)+Burst)*Scale;
            C->SetVisibility(T<.94);
            C->SetRelativeLocationAndRotation(Pos,FRotator(32.+K*89.*T,9.*K*T,277.*T));
            C->SetRelativeScale3D(FVector(.024,.018,.041)*(Scale*(1.-.98*T)));
        }
    }

    void Reset()
    {
        if (AActor* Owner=Set.Get())
            if (UWorld* World=Owner->GetWorld(); World && !World->bIsTearingDown)
                Owner->Destroy();
        Set.Reset();
        Monitors = {};
        Fire.Reset();
        Window.Reset();
        CoalGlow.Reset();
        for (auto& Weak : Chips) Weak.Reset();
        Clock=0.f;
    }
};
