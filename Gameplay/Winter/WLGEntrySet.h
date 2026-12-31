#pragma once

#include "Components/PointLightComponent.h"
#include "Components/BoxComponent.h"
#include "Materials/MaterialInterface.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "MeshDescription.h"
#include "Misc/PackageName.h"
#include "MeshElementRemappings.h"
#include "StaticMeshAttributes.h"

// A transient articulated copy, shared by both sides of the doorway.
namespace WLGEntrySet
{
    inline const FVector Hinge(5.9,49.6,2.8);

    inline UStaticMesh* Part(UStaticMesh* Source, bool Moving)
    {
#if WITH_EDITORONLY_DATA
        FMeshDescription Mesh;
        if (!Source || !Source->CloneMeshDescription(0, Mesh)) return nullptr;
        TArray<FPolygonID> Remove;
        const auto Slots = FStaticMeshAttributes(Mesh).GetPolygonGroupMaterialSlotNames();
        for (const FPolygonID Id : Mesh.Polygons().GetElementIDs())
        {
            const FName Slot = Slots[Mesh.GetPolygonPolygonGroup(Id)];
            // Only brass occurs in both meshes. The sill ends at 2.4 cm,
            // below the lowest hinge. Other frame parts are walnut and ash.
            const bool Fixed = Slot == TEXT("M_HmWalnut") || Slot == TEXT("M_Ash") ||
                (Slot == TEXT("M_Brass") && Mesh.GetVertexPosition(Mesh.GetPolygonPerimeterVertices(Id)[0]).Z < 3.f);
            if (Fixed == Moving) Remove.Add(Id);
        }
        if (Remove.IsEmpty() || Remove.Num() == Mesh.Polygons().Num()) return nullptr;
        Mesh.DeletePolygons(Remove);
        FElementIDRemappings Remap;
        Mesh.Compact(Remap);
        if (Moving)
        {
            auto XYZ = Mesh.GetVertexPositions();
            for (const FVertexID Id : Mesh.Vertices().GetElementIDs()) XYZ[Id] -= FVector3f(Hinge);
        }
        UStaticMesh* Result = NewObject<UStaticMesh>(GetTransientPackageAsObject(), NAME_None, RF_Transient);
        Result->SetStaticMaterials(Source->GetStaticMaterials());
        UStaticMesh::FBuildMeshDescriptionsParams Params;
        Params.bFastBuild = true;
        Params.bCommitMeshDescription = false;
        Params.bMarkPackageDirty = false;
        if (Result->BuildFromMeshDescriptions({&Mesh}, Params)) return Result;
#endif
        return nullptr;
    }

    inline AActor* Spawn(UWorld* World, UStaticMesh* Mesh, const FTransform& Pose)
    {
        FActorSpawnParameters Params;
        Params.ObjectFlags |= RF_Transient;
        AActor* Actor = World->SpawnActor<AActor>(Params);
        if (!Actor) return nullptr;
        auto* Root = NewObject<UStaticMeshComponent>(Actor);
        Actor->SetRootComponent(Root);
        Root->SetMobility(EComponentMobility::Movable);
        Root->SetWorldTransform(Pose);
        if (Mesh) Root->SetStaticMesh(Mesh);
        Root->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Root->RegisterComponent();
        return Actor;
    }

}

class FWLGPortal
{
    TWeakObjectPtr<AActor> Frame, Leaf;
    TWeakObjectPtr<UBoxComponent> Barrier;
    TWeakObjectPtr<UPointLightComponent> Light;
    TWeakObjectPtr<UStaticMeshComponent> Seam;
    TArray<TWeakObjectPtr<UStaticMeshComponent>> Motes;
    FTransform RootPose;

    void Pose(double Angle, double Width, double Height = 1.)
    {
        if (!Frame.IsValid() || !Leaf.IsValid()) return;
        FTransform Transform = RootPose;
        Transform.SetScale3D(FVector(Width,Width,Height));
        Frame->SetActorTransform(Transform);
        Leaf->SetActorTransform(FTransform(FRotator(0.,Angle,0.),WLGEntrySet::Hinge) * Transform);
    }

public:
    bool Build(UWorld* World, UStaticMesh* Portal, UStaticMesh* Hearth, const FVector& Position,
               double SillHeight=0.)
    {
        if (!Hearth) return false;
        UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube"));
        auto* Star = LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Sphere.Sphere"));
        auto* Glow = LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/WLG_Dusk/Materials/M_Bulb.M_Bulb"));
        if (!Cube || !Star || !Glow) return false;
        RootPose = FTransform(Position);
        // The shipping EXE has no editor mesh descriptions. Use the actual
        // articulated meshes, including handle, wreath and brass hardware.
        auto Part=[](const TCHAR* Name)
        {
            const FString Path=FString::Printf(TEXT("/Game/WLG_Story/Props/Portal%s/SM_WLG_Portal%s/StaticMeshes/SM_WLG_Portal%s.SM_WLG_Portal%s"),
                Name,Name,Name,Name);
            return FPackageName::DoesPackageExist(FPackageName::ObjectPathToPackageName(Path))
                ? LoadObject<UStaticMesh>(nullptr,*Path) : nullptr;
        };
        UStaticMesh* Trim=Part(TEXT("Frame"));
        UStaticMesh* Panel=Part(TEXT("Leaf"));
        if (!Trim || !Panel)
        {
            Trim=WLGEntrySet::Part(Portal,false);
            Panel=WLGEntrySet::Part(Portal,true);
        }
        Frame = WLGEntrySet::Spawn(World,Trim,RootPose);
        Leaf = WLGEntrySet::Spawn(World,Panel,FTransform(WLGEntrySet::Hinge)*RootPose);
        if (!Frame.IsValid() || !Leaf.IsValid()) return false;
        auto Piece = [](AActor* Parent,UStaticMesh* Mesh,FVector P,FVector Scale,UMaterialInterface* Material)
        {
            auto* C = NewObject<UStaticMeshComponent>(Parent);
            C->SetupAttachment(Parent->GetRootComponent());
            C->SetMobility(EComponentMobility::Movable);
            C->SetRelativeLocation(P);
            C->SetRelativeScale3D(Scale);
            C->SetStaticMesh(Mesh);
            if (Material) C->SetMaterial(0,Material);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetCastShadow(false);
            C->RegisterComponent();
            return C;
        };
        // Cooked levels may omit source mesh descriptions.
        auto* Wood = Hearth->GetMaterial(Hearth->GetMaterialIndex(TEXT("M_HmWalnut")));
        // The initial doorway remains visible in the snow after the loft
        // vanishes. Extend the trim down to grade, clear of the walking plane.
        if (SillHeight>0.)
            Piece(Frame.Get(),Cube,{0.,0.,-.5*SillHeight-.55},{.245,1.228,.01*(SillHeight+.9)},Wood);
        auto Metal=[&](const TCHAR* Name)
        {
            const int32 Slot=Portal ? Portal->GetMaterialIndex(Name) : INDEX_NONE;
            return Slot==INDEX_NONE ? Wood : Portal->GetMaterial(Slot);
        };
        auto* Brass=Metal(TEXT("M_Brass"));
        auto* Fir=Metal(TEXT("M_HmBalsam"));
        auto* Dark=Metal(TEXT("M_Grip"));
        auto* Cylinder=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
        auto Detail=[&](AActor* A,UStaticMesh* Mesh,FVector P,FVector Cm,UMaterialInterface* Material)
        {
            auto* C=Piece(A,Mesh,P,Cm*.01,Material);
            C->SetCastShadow(true);
            return C;
        };
        if (!Trim)
        {
            for (double S : {-1.,1.})
            {
                Detail(Frame.Get(),Cube,{0.,S*55.6,108.6},{21.5,11.2,217.2},Wood);
                for (double X : {-11.,11.})
                    Detail(Frame.Get(),Cube,{X,S*56.,108.6},{3.,6.,217.},Wood);
                Detail(Frame.Get(),Cube,{0.,S*55.6,9.},{25.,14.,18.},Wood);
            }
            Detail(Frame.Get(),Cube,{0.,0.,216.8},{24.2,122.7,13.6},Wood);
            Detail(Frame.Get(),Cube,{0.,0.,225.},{29.,130.,4.},Wood);
            Detail(Frame.Get(),Cube,{0.,0.,1.2},{22.,100.,2.4},Brass);
        }
        auto* Door=Leaf.Get();
        if (!Panel)
        {
            Detail(Door,Cube,{-4.5,-49.6,103.3},{8.4,98.9,206.1},Fir);
            for (double Z : {24.,99.,183.})
                Detail(Door,Cylinder,{0.,0.,Z},{3.4,3.4,13.},Brass);
            for (double S : {-1.,1.})
            {
                for (double Y : {-70.4,-28.8})
                    for (double Z : {55.,151.})
                    {
                        const double H=Z<100. ? 69. : 77.;
                        Detail(Door,Cube,{-4.5+S*4.8,Y,Z},{3.,34.,H},Fir);
                        Detail(Door,Cube,{-4.5+S*6.4,Y,Z},{1.6,30.,H-4.},Fir);
                        for (double D : {-1.,1.})
                        {
                            Detail(Door,Cube,{-4.5+S*6.5,Y+D*15.3,Z},{1.,.75,H-3.},Brass);
                            Detail(Door,Cube,{-4.5+S*6.5,Y,Z+D*(H-3.)*.5},{1.,31.,.75},Brass);
                        }
                    }
                Detail(Door,Cube,{-4.5+S*5.,-87.,99.},{2.,8.,18.},Brass);
                Detail(Door,Star,{-4.5+S*6.,-87.,95.},{1.,2.,3.},Dark);
                auto* Axle=Detail(Door,Cylinder,{-4.5+S*9.,-87.,102.},{3.5,3.5,8.},Brass);
                Axle->SetRelativeRotation(FRotator(90.,0.,0.));
                Detail(Door,Cube,{-4.5+S*13.,-81.,102.},{3.,15.,2.8},Brass);
                Detail(Door,Star,{-4.5+S*13.,-74.,102.},{3.5,3.5,3.5},Brass);
            }
        }
        // Brushed kick plates on both sides. Everything moves about the
        // same real hinge even when the last portal folds away in the snow.
        for (double S : {-1.,1.})
        {
            Detail(Door,Cube,{-4.5+S*4.45,-49.6,8.},{.6,87.,10.},Brass);
            for (double Y : {-90.,-49.6,-9.2})
                for (double Z : {4.7,11.3})
                    Detail(Door,Star,{-4.5+S*4.83,Y,Z},{.44,.78,.78},Dark);
        }
        auto* Block = NewObject<UBoxComponent>(Frame.Get());
        Block->SetupAttachment(Frame->GetRootComponent());
        Block->SetRelativeLocation({0.,0.,110.});
        Block->SetBoxExtent({9.,58.,110.});
        Block->SetCollisionProfileName(TEXT("BlockAll"));
        Block->RegisterComponent();
        Barrier = Block;
        auto* Lamp = NewObject<UPointLightComponent>(Frame.Get());
        Lamp->SetupAttachment(Frame->GetRootComponent());
        Lamp->SetRelativeLocation({-24.,0.,106.});
        Lamp->SetMobility(EComponentMobility::Movable);
        Lamp->SetIntensityUnits(ELightUnits::Candelas);
        Lamp->SetIntensity(0.f);
        Lamp->SetAttenuationRadius(265.f);
        Lamp->SetLightColor(FLinearColor(1.f,.49f,.165f));
        Lamp->SetCastShadows(false);
        Lamp->RegisterComponent();
        Light = Lamp;
        Seam = Piece(Frame.Get(),Cube,{8.,0.,104.},{.012,.98,2.08},Glow);
        Seam->SetVisibility(false);
        for (int32 I=0; I<20; ++I)
        {
            auto* M = Piece(Frame.Get(),Star,{0.,0.,0.},FVector(.01),Glow);
            M->SetVisibility(false);
            Motes.Add(M);
        }
        return true;
    }

    void Open(float T)
    {
        Pose(99.*FMath::SmoothStep(.3,1.62,double(T)),1.);
        if (T>=1.55f && Barrier.IsValid()) Barrier->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    }

    // Keep the closed collision box in place while the light draws the
    // outline. The solid door is revealed at its actual size on the flash.
    void Veil(bool Hidden)
    {
        if (Frame.IsValid()) Frame->SetActorHiddenInGame(Hidden);
        if (Leaf.IsValid()) Leaf->SetActorHiddenInGame(Hidden);
    }

    void Arrive(const FTransform& Entrance, float Seconds)
    {
        RootPose = Entrance;
        const double Swing = FMath::SmoothStep(.1,1.22,double(Seconds));
        // The last door opens away from the player, into warm light.
        Pose(-99.*Swing,1.);
        if (Light.IsValid())
        {
            Light->SetRelativeLocation({43.,0.,114.});
            Light->SetIntensity(float(1.3+6.*Swing));
        }
        if (Barrier.IsValid() && Seconds>=1.17f)
            Barrier->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    }

    // The part of the swinging leaf beyond the snow-side aperture belongs
    // in the loft capture. The aperture's near plane cuts both halves at
    // the same depth. Do not put an emissive slab over the room.
    void ThroughGlass(const FTransform& Entrance,float Seconds)
    {
        RootPose=Entrance;
        Pose(-99.*FMath::SmoothStep(.1,1.22,double(Seconds)),1.);
        if (Frame.IsValid()) Frame->SetActorHiddenInGame(true);
    }

    // The camera is now inside. Keep the player barrier and the open
    // frame while the six pullers clear the sill with the rear runners.
    void Receive(const FVector& Sill,double Time)
    {
        if (!Frame.IsValid()) return;
        RootPose=FTransform(Sill);
        Frame->SetActorHiddenInGame(false);
        const double Open=1.-FMath::SmoothStep(4.5,6.,Time);
        Pose(-99.*Open,1.);
        if (Light.IsValid())
        {
            Light->SetRelativeLocation({-46.,0.,139.});
            Light->SetLightColor(FLinearColor(.53f,.7f,1.f));
            Light->SetIntensity(float(24.*Open));
        }
    }

    void Transfer()
    {
        Pose(99.,1.);
        if (Light.IsValid()) Light->SetIntensity(6.f);
        if (Seam.IsValid()) Seam->SetVisibility(true);
        for (const auto& Ref : Motes) if (auto* C = Ref.Get()) C->SetVisibility(true);
    }

    void Close(double Time)
    {
        if (!Frame.IsValid()) return;
        if (Time >= 3.55) { Reset(); return; }
        // The panel swings shut, then the jamb draws into a line of embers.
        const double Swing = FMath::SmoothStep(1.48,2.44,Time);
        const double Fold = FMath::SmoothStep(2.38,3.33,Time);
        const double Drop = FMath::SmoothStep(3.12,3.55,Time);
        Pose(99.*(1.-Swing),1.-.997*Fold,1.-.995*Drop);
        if (Light.IsValid()) Light->SetIntensity(float((6.+4.*Fold)*(1.-Drop)));
        if (Seam.IsValid())
        {
            Seam->SetRelativeScale3D({.012, .98-.94*Swing, 2.08});
            Seam->SetRelativeLocation({Swing>.88 ? -11. : 8., -46.*Swing*(1.-Fold),104.});
        }
        for (int32 I=0; I<Motes.Num(); ++I)
        {
            auto* C = Motes[I].Get();
            if (!C) continue;
            const double Phi=I*2.39996, U=FMath::Frac(Time*.55+I*.193);
            const FVector Offset(-8.-38.*U, (I%2?1.:-1.)*(50.*(1.-Fold)+U*28.)+6.*FMath::Sin(Phi+Time*3.),
                                 12.+U*197.);
            C->SetWorldLocation(RootPose.TransformPosition(Offset));
            C->SetWorldScale3D(FVector(.001+.015*FMath::Sin(U*UE_PI)*(1.-Drop)));
        }
    }

    void Reset()
    {
        for (auto Ref : {Frame,Leaf})
            if (AActor* A=Ref.Get(); A && A->GetWorld() && !A->GetWorld()->bIsTearingDown) A->Destroy();
        Frame.Reset(); Leaf.Reset(); Light.Reset(); Seam.Reset(); Barrier.Reset(); Motes.Reset();
    }
};
