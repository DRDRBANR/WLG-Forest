#pragma once

#include "CoreMinimal.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/StaticMesh.h"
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
                    Batch.Instances.Add(Pose);
                    return;
                }
            Groups.Add(FBatch{Shape, Paint, {Pose}});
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
            C->SetRelativeTransform(FTransform(FRotator(0.,Yaw,0.),P,Scale));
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
            L->SetRelativeLocation(P);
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

    static void Room(FDecor& D, const FPalette& P)
    {
        // The seam between the door and the wall is buried in the wooden jamb.
        auto Solid = [&](FPaint* M, FVector Center, FVector Size)
        {
            D.Box(M,Center,Size);
            D.Block(Center,Size);
        };
        D.Box(P.DarkWood,{32.5,0.,-7.},{1089.,924.,13.});
        D.Block({32.5,0.,-2.},{1065.,900.,4.});
        for (int32 Row=0; Row<42; ++Row)
        {
            double X=-500.;
            while (X<564.)
            {
                const double Width = FMath::Min(565.-X, X < -499. ? 86.+(Row*73)%162 : 283.);
                D.Box(P.Wood,{X+.5*Width,(Row-20.5)*900./42.,-.28},{Width-.19,900./42.-.15,.56},Row%2?180.:0.);
                X+=Width;
            }
        }
        Solid(P.Coal,{32.5,0.,493.},{1089.,924.,14.});
        Solid(P.Brick,{571.,0.,243.},{12.,900.,486.});
        for (double S : {-1.,1.})
        {
            Solid(P.Ivory,{32.5,S*456.,243.},{1089.,12.,486.});
            Solid(P.Ink,{-506.,S*252.5,243.},{12.,395.,486.});
            D.Box(P.DarkWood,{32.5,S*448.,12.},{1065.,4.,24.});
            D.Box(P.DarkWood,{-498.,S*252.5,12.},{4.,395.,24.});
            D.Box(P.DarkWood,{32.5,S*442.,391.},{1065.,16.,32.});
        }
        Solid(P.Ink,{-506.,0.,352.},{12.,110.,268.});
        for (double X : {-414.,-190.,34.,258.,482.})
        {
            D.Box(P.DarkWood,{X,0.,461.},{29.,900.,50.});
            D.Box(P.Iron,{X,0.,437.},{36.,900.,4.});
            for (double S : {-1.,1.})
            {
                D.Box(P.DarkWood,{X,S*441.,224.},{21.,18.,448.});
                D.Bar(P.DarkWood,{X,S*430.,332.},{X,S*328.,441.},9.);
                D.Box(P.Iron,{X,S*425.,342.},{26.,40.,11.});
                D.Bead(P.Brass,{X,S*404.,342.},FVector(3.));
            }
        }
        for (double Y : {-361.,-302.})
            D.Bar(P.Iron,{-500.,Y,402.},{565.,Y,402.},10.5);
        // Uneven courses of fired brick behind the range.
        for (int32 J=0; J<40; ++J)
            for (int32 K=0; K<27; ++K)
            {
                const double Y = (K-13)*32.+(J%2?8.:-8.);
                D.Box((7*J+K*3)%11 < 3 ? P.Clay : P.Brick,{564.,Y,6.+12.*J},{2.5,31.25,11.25});
            }
        UStaticMesh* Frost = Asset(TEXT("Window"));
        for (double X : {-307.,-82.,143.,370.})
            D.Model(Frost,{X,-437.,75.},90.,{1.,1.08,1.58});
        for (double Y : {-300.,275.})
            D.Model(Frost,{-485.,Y,87.},0.,{1.,1.26,1.42});
        // Wall shelf at the exit. Top is exactly z=98 for the radio.
        D.Box(P.Wood,{-477.,-118.,95.},{46.,108.,6.});
        D.Block({-477.,-118.,49.},{46.,108.,98.},true);
        for (double Y : {-157.,-79.})
            D.Bar(P.Iron,{-496.,Y,51.},{-459.,Y,92.},2.4);
        D.Model(Asset(TEXT("Mat")),{-435.,0.,.2});
        D.Lamp({-389.,-57.,195.},9.f,290.f,{1.f,.50f,.24f});
    }

    void Stove(FDecor& D, const FPalette& P)
    {
        D.Model(Hood(P.Iron,P.Glass),FVector::ZeroVector);
        D.Block({480.,0.,73.},{126.,166.,146.},true);
        D.Bar(P.Iron,{480.,0.,142.},{480.,0.,487.},12.);
        for (double Z : {145.,152.,304.,431.})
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
        D.Block(Basket+FVector(0.,0.,16.),{39.,61.,32.},true);
        for (auto& Weak : Chips)
            Weak = D.Model(D.Cube,Basket,0.,FVector(.026,.017,.041),P.Wood);
    }

    static void Kitchen(FDecor& D, const FPalette& P)
    {
        // Fitted kitchen, dark kickboards, inset panels and brass handles.
        for (double S : {-1.,1.})
        {
            const FVector Center(530.,S*260.,44.);
            D.Box(P.DarkWood,Center,{64.,302.,88.});
            D.Block(Center,{66.,304.,92.});
            D.Box(P.Wood,{526.,S*260.,90.},{74.,306.,4.});
            for (int32 K=0; K<5; ++K)
            {
                const double Y=S*(140.+60.*K);
                D.Box(P.Ivory,{497.,Y,49.},{4.,58.,76.});
                D.Box(P.Ink,{494.,Y,49.},{2.,48.,66.});
                D.Bar(P.Brass,{490.,Y-10.,70.},{490.,Y+10.,70.},1.1);
                if (K==2 || (K==1 && S>0)) continue;
                D.Box(P.DarkWood,{544.,Y,211.},{36.,60.,112.});
                D.Box(P.Ivory,{525.,Y,211.},{4.,58.,110.});
                D.Box(P.Ink,{522.,Y,211.},{2.,48.,99.});
                D.Bar(P.Brass,{519.,Y+19.,165.},{519.,Y+19.,185.},.92);
                D.Box(P.Gold,{535.,Y,154.},{10.,55.,1.});
            }
            D.Lamp({481.,S*248.,142.},5.f,245.f,{1.f,.53f,.21f},14.f);
            for (double Y : {348.,364.,380.})
            {
                D.Bar(P.Ivory,{537.,Y*S,92.},{537.,Y*S,112.},6.6);
                D.Bar(P.Wood,{537.,Y*S,112.},{537.,Y*S,115.},6.9);
            }
        }
        D.Box(P.Iron,{522.,-229.,92.5},{47.,78.,1.});
        for (double X : {510.,535.})
            for (double Y : {-209.,-248.})
                D.Bar(P.Black,{X,Y,93.},{X,Y,94.},10.6);
        D.Box(P.Iron,{503.,-229.,191.},{93.,89.,11.});
        D.Box(P.Steel,{523.,-229.,236.},{58.,42.,79.});
        D.Box(P.Gold,{475.,-229.,185.},{6.,55.,1.});
        // The kitchen neon is bent tube, visible from both the table and desk.
        const FVector Sign(479.,236.,308.);
        FVector Previous=FVector::ZeroVector;
        for (int32 I=0; I<=76; ++I)
        {
            const double T = 2.*UE_DOUBLE_PI*I/76., S=FMath::Sin(T);
            const FVector Q = Sign + FVector(0.,52.*S*S*S,3.*(13.*FMath::Cos(T) -
                5.*FMath::Cos(2.*T)-2.*FMath::Cos(3.*T)-FMath::Cos(4.*T)));
            if (I) D.Bar(P.Light,Previous,Q,1.68);
            Previous=Q;
        }
        D.Bar(P.Gold,Sign+FVector(-1.,-27.,0.),Sign+FVector(-1.,-7.,0.),1.8);
        D.Bar(P.Gold,Sign+FVector(-1.,-17.,-10.),Sign+FVector(-1.,-17.,10.),1.8);
        for (double S : {-1.,1.}) D.Bead(P.Gold,Sign+FVector(-1.,18.+S*6.,S*4.),FVector(3.8));
        D.Lamp(Sign-FVector(37.,0.,0.),78.f,505.f,{1.f,.027f,.009f},35.f);
        // Polar-night table set for two, with mandarins and a half-finished drink.
        const FVector Table(72.,-220.,0.);
        D.Model(Asset(TEXT("Table")),Table,90.,{1.14,1.38,1.});
        D.Block(Table+FVector(0.,0.,38.),{232.,104.,76.});
        auto* Chair=Asset(TEXT("Chair"));
        auto* Plate=Asset(TEXT("Plate"));
        auto* Cup=Asset(TEXT("Cup"));
        for (double S : {-1.,1.})
        {
            for (double X : {-63.,63.})
            {
                const FVector Base=Table+FVector(X,S*79.,0.);
                D.Model(Chair,Base,-S*90.);
                D.Block(Base+FVector(0.,0.,46.),{50.,53.,92.});
            }
            D.Model(Plate,Table+FVector(S*60.,S*33.,77.),-S*90.);
            D.Model(Cup,Table+FVector(S*87.,S*25.,76.6),-S*57.);
        }
        D.Model(Plate,Table+FVector(0.,0.,77.));
        auto* Fruit=Asset(TEXT("Orange"));
        for (int32 I=0; I<4; ++I)
        {
            const double A=2.*UE_DOUBLE_PI*I/3.;
            const FVector Q=I==3 ? FVector(0.,0.,88.4) : FVector(5.*FMath::Cos(A),5.*FMath::Sin(A),81.5);
            D.Model(Fruit,Table+Q,I*42.,FVector(.041));
        }
        for (double X : {19.,125.})
        {
            D.Bar(P.Black,{X,-220.,238.},{X,-220.,481.},.7);
            D.Bar(P.Iron,{X,-220.,222.},{X,-220.,241.},8.);
            D.Bead(P.Iron,{X,-220.,220.},{20.,20.,10.});
            D.Bead(P.Gold,{X,-220.,212.},{16.,16.,5.});
        }
        D.Lamp({69.,-220.,196.},12.f,330.f,{1.f,.52f,.29f},27.f);
    }

    void Broadcast(FDecor& D, const FPalette& P, UStaticMesh* Desk)
    {
        auto* Rig=D.Model(Desk,{160.,397.,0.},-90.);
        // Hide the baked "1001" card behind the live monitor.
        for (int32 I=0; I<Desk->GetStaticMaterials().Num(); ++I)
            if (Desk->GetStaticMaterials()[I].MaterialSlotName.ToString().StartsWith(TEXT("M_Sign_")))
                Rig->SetMaterial(I,Slot(Desk,TEXT("M_HmChat")));
        D.Block({160.,397.,41.},{194.,80.,82.},true);
        D.Model(Asset(TEXT("Cup")),{92.9,369.9,76.6},-90.);
        D.Lamp({157.,340.,138.},2.4f,196.f,{.21f,.54f,1.f},28.f);
        D.Lamp({201.,404.,224.},3.7f,212.f,{1.f,.42f,.17f});
        D.Box(P.Wood,{160.,428.,171.},{242.,41.,6.});
        for (double X : {65.,255.})
            D.Bar(P.Iron,{X,447.,143.},{X,410.,168.},1.6);
        for (double X : {107.,243.})
        {
            D.Box(P.DarkWood,{X,444.,198.},{54.,5.,44.});
            D.Box(P.Ivory,{X,441.,198.},{49.,1.,39.});
            D.Model(Asset(TEXT("Postcard")),{X,439.,198.},-90.,FVector(2.78));
        }
        D.Bar(P.Brass,{190.,448.,190.},{190.,435.,190.},1.);
        D.Bar(P.Brass,{190.,435.,190.},{190.,435.,195.},1.);
        D.Bead(P.Brass,{190.,447.,190.},{3.,1.,3.});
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
    bool Build(UWorld* World, FVector Origin)
    {
        Reset();
        if (!World || !World->IsGameWorld() || World->bIsTearingDown) return false;
        UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube"));
        UStaticMesh* Ball = LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Sphere.Sphere"));
        UStaticMesh* Tube = LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
        UStaticMesh* Hearth=Asset(TEXT("Hearth"));
        UStaticMesh* Desk=Asset(TEXT("Desk"));
        if (!Cube || !Ball || !Tube || !Hearth || !Desk) return false;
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
        Room(D,P);
        Stove(D,P);
        Kitchen(D,P);
        Broadcast(D,P,Desk);
        if (!Monitors.Build(Owner)) UE_LOG(LogTemp,Warning,TEXT("WLG_LOFT monitor setup failed"));
        D.Lamp({-116.,88.,328.},31.f,715.f,{1.f,.41f,.245f},45.f);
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

    void Tick(float Dt, float Coal, float Splinter, FVector Palm = FVector(405.,102.,79.))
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
            const FVector Pos=FMath::Lerp(FVector(431.,102.,21.),Palm,Lift)+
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
