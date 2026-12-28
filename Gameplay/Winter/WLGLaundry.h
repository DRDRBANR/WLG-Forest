#pragma once

#include "CoreMinimal.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"

// Local centimetres on the existing rack. The playable plaid shirt, its pegs
// and the net remain separate map actors, free to disappear on pickup.
class FWLGLaundry
{
    TArray<TWeakObjectPtr<UStaticMeshComponent>> Parts;
    using FCloth = UMaterialInterface;

    static FCloth* Fabric(const TCHAR* Folder, const TCHAR* Name)
    {
        const FString Path = FString::Printf(TEXT("/Game/WLG_Story/Props/%s/SM_WLG_%s/Materials/%s.%s"),
                                               Folder,Folder,Name,Name);
        return LoadObject<FCloth>(nullptr,*Path);
    }

    template<typename T>
    T* Piece(AActor* Dryer, UStaticMesh* Mesh)
    {
        auto* C = NewObject<T>(Dryer,NAME_None,RF_Transient);
        C->SetupAttachment(Dryer->GetRootComponent());
        C->SetMobility(EComponentMobility::Movable);
        C->SetCanEverAffectNavigation(false);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetGenerateOverlapEvents(false);
        C->SetVisibleInRayTracing(false);
        C->SetVisibility(false);
        C->SetStaticMesh(Mesh);
        C->SetCullDistance(2600.f);
        Parts.Add(C);
        return C;
    }

    // A tiny knitted pullover hanging outside the raised left wing. Batch
    // the yarn, hanger and label by mesh/material, including every stitch.
    bool Sweater(AActor* Dryer)
    {
        auto* Tube = LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
        auto* Ball = LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Sphere.Sphere"));
        auto* Box = LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube"));
        auto* Red = Fabric(TEXT("MittenR"),TEXT("M_WinterKnit"));
        auto* Cream = Fabric(TEXT("MittenR"),TEXT("M_Linen"));
        auto* Ink = Fabric(TEXT("Cat"),TEXT("M_Fa_Ink"));
        auto* Brass = Fabric(TEXT("Shirt"),TEXT("M_Brass"));
        if (!Tube || !Ball || !Box || !Red || !Cream || !Ink || !Brass) return false;

        const FVector Center(16.,95.65,105.6);
        TArray<FTransform> Batch;
        auto Flush = [&](UStaticMesh* Shape, FCloth* Color)
        {
            auto* C = Piece<UInstancedStaticMeshComponent>(Dryer, Shape);
            C->SetMaterial(0, Color);
            C->SetForceDisableNanite(true);
            C->SetCastShadow(false);
            C->AddInstances(Batch,false,false,false);
            C->RegisterComponent();
            Batch.Reset();
        };
        auto Form = [&](FVector P, FVector Size)
        {
            Batch.Emplace(FQuat::Identity,Center+P,Size*.01);
        };
        auto Line = [&](FVector A, FVector B, double D)
        {
            const FVector V = B-A;
            Batch.Emplace(FQuat::FindBetweenNormals(FVector::UpVector,V.GetSafeNormal()),
                          Center+(A+B)*.5,FVector(D,D,V.Size())*.01);
        };
        // Top of the wing rail is at Z=116.5, centre Y=92.1.
        Line({0.,0.,7.},{0.,0.,9.85},.31);
        Line({0.,0.,9.85},{0.,-2.,11.08},.31);
        Line({0.,-2.,11.08},{0.,-4.9,11.08},.31);
        Line({0.,-4.9,11.08},{0.,-5.3,9.3},.31);
        Flush(Tube,Brass);

        Form({0.,0.,0.},{13.6,3.8,12.});
        Form({0.,0.,-6.55},{13.2,3.55,1.35});
        Form({0.,0.,7.55},{5.45,3.45,1.6});
        for (double S : {-1.,1.})
        {
            Line({S*5.,0.,5.6},{S*8.15,0.,1.85},3.45);
            Line({S*8.15,0.,1.85},{S*9.7,.45,-3.65},3.15);
            Line({S*9.7,.45,-3.65},{S*9.95,.52,-4.75},2.68);
        }
        Flush(Tube,Red);
        Form({0.,0.,5.67},{13.7,3.84,4.35});
        for (double S : {-1.,1.}) Form({S*8.15,0.,1.85},{3.42,3.42,3.42});
        Flush(Ball,Red);

        Form({0.,0.,-5.76},{13.7,3.9,.45});
        Form({0.,0.,7.87},{5.55,3.55,.35});
        for (double S : {-1.,1.})
            Line({S*9.53,.4,-3.06},{S*9.65,.45,-3.5},3.22);
        Flush(Tube,Cream);
        // Same motif and orientation as the playable cuffs, hem upwards.
        static constexpr const char* Rows[] = {
            "##..##..##..##..", "................", "...#.#...#.#....",
            "...#.#...#.#....", "...#########....", "..##########.#..",
            ".###.....#####..", "..#.......##....", ".........#..#...",
            "........##..##..", ".........#..#...", "##..##..##..##.."
        };
        for (int32 J=0; J<12; ++J)
            for (int32 I=0; I<16; ++I)
            {
                if (Rows[J][I]!='#') continue;
                const double X = (I-7.5)*.695;
                const double Y = 1.9*FMath::Sqrt(1.-X*X/(6.8*6.8));
                Form({X,Y,(J-5.5)*.835},{.73,.41,.88});
            }
        Flush(Ball,Cream);

        // A stitched size label. The letter uses thread, not a HUD font.
        Form({5.95,1.4,-5.7},{3.4,.28,4.3});
        Flush(Box,Cream);
        for (double S : {-1.,1.})
        {
            const double X = 5.95+S*1.03;
            Line({X,1.66,-7.},{X,1.66,-4.47},.32);
            Line({X,1.66,-4.47},{5.95,1.66,-5.9},.32);
        }
        Flush(Tube,Ink);
        return true;
    }

public:
    bool Build(UWorld* World, AActor* Dryer)
    {
        Reset();
        if (!World || !IsValid(Dryer) || Dryer->GetWorld()!=World || !Dryer->GetRootComponent()) return false;
        auto* Shirt = LoadObject<UStaticMesh>(nullptr,
            TEXT("/Game/WLG_Story/Props/Shirt/SM_WLG_Shirt/StaticMeshes/SM_WLG_Shirt.SM_WLG_Shirt"));
        if (!Shirt) return false;
        const int32 Body = Shirt->GetMaterialIndex(TEXT("M_Plaid"));
        const int32 Trim = Shirt->GetMaterialIndex(TEXT("M_HmStocking"));
        if (Body<0 || Trim<0) return false;

        // Leave every second wire empty. Scale only the depth of the folded
        // cloth to fit between the wires, keeping the drape and GLB buttons.
        struct FDrape { double X,Y,Z,Yaw,Depth; const TCHAR* Source; const TCHAR* Dye; };
        static constexpr FDrape Folds[] = {
            {-31.8,  6.,  100.8, 180., 1.,  TEXT("Ranger"),TEXT("M_Fa_Sage")},
            {-18.6, -6.,  100.01,  0., .56, TEXT("Ranger"),TEXT("M_Fa_Mink")},
            { -6.2,  2.,  100.01,  0., .52, TEXT("Cat"),   TEXT("M_Fa_Smoke")},
            {  6.2, -3.,  100.01,  0., .53, TEXT("Ranger"),TEXT("M_Fa_Truffle")},
            { 18.6, -9.,  100.01,  0., .46, TEXT("Ranger"),TEXT("M_Fa_Loden")}
        };
        for (const FDrape& Fold : Folds)
        {
            auto* Cloth = Fabric(Fold.Source,Fold.Dye);
            if (!Cloth) { Reset(); return false; }
            auto* C = Piece<UStaticMeshComponent>(Dryer,Shirt);
            C->SetRelativeTransform(FTransform(FRotator(0.,Fold.Yaw,0.),
                FVector(Fold.X,Fold.Y,Fold.Z),FVector(Fold.Depth,1.,1.)));
            C->SetMaterial(Body,Cloth);
            C->SetMaterial(Trim,Cloth);
            C->RegisterComponent();
        }
        if (!Sweater(Dryer)) { Reset(); return false; }
        return true;
    }

    void Show(bool Visible)
    {
        for (auto Ref : Parts)
            if (auto* C=Ref.Get()) C->SetVisibility(Visible);
    }

    void Reset()
    {
        for (auto Ref : Parts)
            if (auto* C=Ref.Get(); C && C->GetWorld() && !C->GetWorld()->bIsTearingDown)
                C->DestroyComponent();
        Parts.Reset();
    }
};
