#pragma once
#include "WLGContact.h"

#include "ProceduralMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"

// L_Story. The FirA and FirB stem positions in Layout_Story are shared
// by Boreal and NVIDIA. Use the same contacts with either renderer.
struct FWLGForestStops
{
    static FVector RackTree() { return FVector(-10234.,-2009.,1680.); }
    static FVector AdTree() { return FVector(-3747.,4824.,1988.); }
    static FVector Normal() { return FRotator(0.,-141.,0.).Vector(); }
    static FVector Notice() { return AdTree()+Normal()*148.+FVector(0.,0.,136.); }
    static FVector Rack() { return RackTree()+FVector(-39.,-18.,67.); }
    // The short fir has a 1.4 m skirt of low, snowy branches. Hang the
    // notice from a projecting wooden arm so the full headline stays clear.
    static void Hang(UStaticMeshComponent* Arm,UStaticMeshComponent* Pin)
    {
        const FVector Top=Notice()+FVector(0.,0.,44.);
        const FVector Tip=Top+FVector(0.,0.,28.);
        const FVector Base=AdTree()+FVector(0.,0.,192.);
        auto Rod=[](UStaticMeshComponent* C,FVector A,FVector B,double Radius)
        {
            const FVector Axis=B-A;
            C->SetWorldTransform(FTransform(FRotationMatrix::MakeFromZ(Axis).ToQuat(),(A+B)*.5,
                FVector(Radius*.02,Radius*.02,Axis.Size()*.01)));
            C->SetVisibility(true);
        };
        Rod(Arm,Base,Tip+Normal()*3.,2.8);
        Rod(Pin,Tip,Top,.65);
    }

    static bool Reading(APawn* Pawn)
    {
        const FVector Delta=Notice()-Pawn->GetPawnViewLocation();
        return Delta.Size2D()<255. && FVector::DotProduct(Delta,Normal())<0. &&
            FVector::DotProduct(Delta.GetSafeNormal(),Pawn->GetViewRotation().Vector())>.79;
    }

    static UPointLightComponent* Light(AActor* Owner, FVector At, float Strength)
    {
        auto* Lamp=NewObject<UPointLightComponent>(Owner,NAME_None,RF_Transient);
        Lamp->SetupAttachment(Owner->GetRootComponent());
        Lamp->SetMobility(EComponentMobility::Movable);
        Lamp->SetCastShadows(false);
        Lamp->SetIntensityUnits(ELightUnits::Candelas);
        Lamp->SetAttenuationRadius(214.f);
        Lamp->SetIntensity(Strength);
        Lamp->SetLightColor(FLinearColor(1.f,.82f,.62f));
        Lamp->SetWorldLocation(At);
        Lamp->RegisterComponent();
        return Lamp;
    }

    // Match the ivory rails, nine wires and green hinges of BlueHour Dryer.
    // The feet run parallel to the rails. Both wings fold onto the inner face.
    static void Fold(AActor* Owner,UStaticMesh* Source)
    {
        if (!Source) return;
        const FRotator Tilt(15.,-145.,0.);
        FVector Foot=RackTree()+FRotator(0.,Tilt.Yaw,0.).Vector()*65.;
        FHitResult Hit;
        if (Owner->GetWorld()->LineTraceSingleByChannel(Hit,Foot+FVector(0.,0.,250.),
                Foot-FVector(0.,0.,300.),ECC_Visibility))
            Foot.Z=Hit.ImpactPoint.Z-3.;
        const FTransform Stand(Tilt,Foot);
        // The original materials do not support ISM. Batch the rods into two
        // small static sections using the imported materials as they are.
        auto* Frame=NewObject<UProceduralMeshComponent>(Owner,NAME_None,RF_Transient);
        Frame->SetupAttachment(Owner->GetRootComponent());
        Frame->SetMobility(EComponentMobility::Movable);
        Frame->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Frame->SetCanEverAffectNavigation(false);
        Frame->SetWorldTransform(Stand);
        Frame->ComponentTags.Add(TEXT("WLG_FoldedDryer"));
        Frame->RegisterComponent();
        WLGContact::Box(Frame,{0.,0.,63.},{5.,33.,63.});
        struct FSurface
        {
            TArray<FVector> P,N;
            TArray<FVector2D> UV;
            TArray<int32> Faces;
        } Ivory,Green;
        auto Bar=[](FSurface& Section,FVector A,FVector B,double Radius)
        {
            const FQuat Axis=FRotationMatrix::MakeFromZ(B-A).ToQuat();
            constexpr int Sides=10;
            for (int I=0;I<=Sides;++I)
            {
                const double U=double(I)/Sides, T=2.*UE_DOUBLE_PI*U;
                const FVector V=Axis.RotateVector(FVector(FMath::Cos(T),FMath::Sin(T),0.));
                const int32 K=Section.P.Add(A+Radius*V);
                Section.P.Add(B+Radius*V);
                Section.N.Add(V);
                Section.N.Add(V);
                Section.UV.Emplace(U,0.);
                Section.UV.Emplace(U,1.);
                if (I<Sides) Section.Faces.Append({K,K+1,K+2,K+2,K+1,K+3});
            }
        };
        for (double S : {-1.,1.})
        {
            const double Edge=S*32.;
            Bar(Ivory,{0.,Edge,3.},{0.,Edge,125.},1.25);
            Bar(Ivory,{-3.,Edge,3.},{-3.,Edge,119.},1.38);
            Bar(Green,{-3.,Edge,0.},{-3.,Edge,7.},1.85);
            Bar(Green,{0.,Edge,121.},{0.,Edge,126.},1.55);
            Bar(Green,{-5.,Edge,62.},{2.,Edge,62.},2.48);
            const double End=63.+58.*S;
            Bar(Ivory,{0.,-32.,End},{0.,32.,End},1.15);
            Bar(Ivory,{2.,-30.,End-38.*S},{2.,30.,End-38.*S},1.05);
            for (int I=-4;I<=4;++I)
            {
                const double Y=7.5*I;
                Bar(Ivory,{2.,Y,End},{2.,Y,End-38.*S},FMath::Abs(I)==4 ? .93 : .39);
            }
            Bar(Green,{2.,-33.,End},{2.,-29.,End},2.);
            Bar(Green,{2.,29.,End},{2.,33.,End},2.);
        }
        for (int I=-4;I<=4;++I)
            Bar(Ivory,{0.,I*6.2,5.},{0.,I*6.2,121.},.42);
        auto Upload=[&](FSurface& Data,int32 Index,FName Slot)
        {
            Frame->SetMaterial(Index,Source->GetMaterial(Source->GetMaterialIndex(Slot)));
            Frame->CreateMeshSection(Index,Data.P,Data.Faces,Data.N,Data.UV,{},{},false);
        };
        Upload(Ivory,0,TEXT("M_Ivory"));
        Upload(Green,1,TEXT("M_Jade"));
        Light(Owner,Stand.TransformPosition(FVector(86.,-18.,81.)),3.6f);
        UE_LOG(LogTemp,Display,TEXT("WLG_TRAIL folded foot=%s"),*Foot.ToString());
    }
};
