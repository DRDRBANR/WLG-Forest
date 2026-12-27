#pragma once

#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "MeshDescription.h"
#include "MeshElementRemappings.h"
#include "StaticMeshAttributes.h"

// Compatibility for saved L_Story maps with the original single-piece door.
// Only transient objects in the game world. A newly baked map already
// contains the split parts, hallway and tags and skips this pass entirely.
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

    inline void Build(UWorld* World, AActor* Start, UStaticMesh* Portal, UStaticMesh* Hearth,
                      UStaticMesh* Mat, TWeakObjectPtr<AActor>& Frame, TWeakObjectPtr<AActor>& Leaf)
    {
        if (!Start || !Hearth) return;
        UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
        if (!Cube) return;
        const double Heading = Start->GetActorRotation().Yaw + 63.;
        const FRotator Walk(0., Heading, 0.);
        const FTransform Pose(FRotator(0.,Heading+180.,0.), Start->GetActorLocation() + 155.*Walk.Vector());
        UStaticMesh* Trim = Part(Portal, false);
        UStaticMesh* Panel = Part(Portal, true);
        Frame = Spawn(World, Trim, Pose);
        Leaf = Spawn(World, Panel, FTransform(Hinge) * Pose);
        if (!Frame.IsValid() || !Leaf.IsValid()) return;
        AActor* Owner = Frame.Get();
        Owner->Tags.Add(TEXT("WLG_JambWall"));
        auto Piece = [Owner](UStaticMesh* Shape, FVector P, FVector Scale, bool Solid,
                             UMaterialInterface* Paint, AActor* Parent = nullptr)
        {
            AActor* Host = Parent ? Parent : Owner;
            auto* C = NewObject<UStaticMeshComponent>(Host);
            C->SetupAttachment(Host->GetRootComponent());
            C->SetMobility(EComponentMobility::Movable);
            C->SetRelativeLocation(P);
            C->SetRelativeScale3D(Scale);
            C->SetStaticMesh(Shape);
            if (Paint) C->SetMaterial(0, Paint);
            C->SetCollisionProfileName(Solid ? TEXT("BlockAll") : TEXT("NoCollision"));
            C->SetCastShadow(false);
            C->RegisterComponent();
        };
        auto* Green = Hearth->GetMaterial(Hearth->GetMaterialIndex(TEXT("M_HmBalsam")));
        auto* Wood = Hearth->GetMaterial(Hearth->GetMaterialIndex(TEXT("M_HmWalnut")));
        auto* Cream = Hearth->GetMaterial(Hearth->GetMaterialIndex(TEXT("M_HmBiscuit")));
        // Maps cooked before the articulated portal have no editor mesh
        // descriptions. Keep the same aperture, pivot and timing on those too.
        if (!Trim)
        {
            for (double S : {-1., 1.})
                Piece(Cube, {0.,S*55.6,108.6}, {.215,.112,2.172}, false, Wood);
            Piece(Cube, {0.,0.,216.8}, {.242,1.227,.136}, false, Wood);
        }
        if (!Panel)
        {
            Piece(Cube, {-4.5,-49.6,103.3}, {.084,.989,2.061}, false, Green, Leaf.Get());
            for (double Z : {55.,151.})
                Piece(Cube, {0.,-49.6,Z}, {.026,.84,.74}, false, Wood, Leaf.Get());
            Piece(Cube, {7.,-82.,101.4}, {.14,.15,.035}, false, Cream, Leaf.Get());
        }
        for (double S : {-1., 1.})
        {
            Piece(Cube, {-3.5,S*106.5,140.}, {.12,1.03,2.8}, true, Green);
            Piece(Cube, {5.,S*108.5,37.}, {.06,.94,.74}, false, Wood);
            Piece(Cube, {6.5,S*108.5,76.}, {.077,.94,.045}, false, Cream);
            Piece(Cube, {137.,S*158.,140.}, {2.92,.12,2.8}, true, Green);
        }
        Piece(Cube, {-3.5,0.,248.}, {.12,1.11,.64}, false, Green);
        Piece(Cube, {277.,0.,140.}, {.12,3.10,2.8}, true, Green);
        Piece(Cube, {139.,0.,280.}, {2.93,3.22,.10}, false, Cream);
        Piece(Cube, {139.,0.,-3.8}, {2.78,3.08,.08}, false, Wood);
        if (Mat) Piece(Mat, {50.,0.,.3}, FVector::OneVector, false, nullptr);
        auto* Lamp = NewObject<UPointLightComponent>(Owner);
        Lamp->SetupAttachment(Owner->GetRootComponent());
        Lamp->SetRelativeLocation({130.,-46.,231.});
        Lamp->SetMobility(EComponentMobility::Movable);
        Lamp->SetIntensityUnits(ELightUnits::Candelas);
        Lamp->SetIntensity(10.f);
        Lamp->SetAttenuationRadius(300.f);
        Lamp->SetLightColor(FLinearColor(1.f,.57f,.29f));
        Lamp->SetCastShadows(false);
        Lamp->RegisterComponent();
        UE_LOG(LogTemp, Display, TEXT("WLG_ENTRY hall frame=%d leaf=%d"), int32(Trim != nullptr), int32(Panel != nullptr));
    }
}
