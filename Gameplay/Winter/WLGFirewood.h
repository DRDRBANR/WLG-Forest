#pragma once

#include "CoreMinimal.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"

// One bundle, from the mill through the storm, on the FT95 and into the grate.
// The mill keeps ownership. During the evening we only take over its motion.
class FWLGFirewood
{
    TWeakObjectPtr<AActor> Bundle;
    TWeakObjectPtr<UStaticMeshComponent> Lines[8];
    FTransform Bed=FTransform::Identity;
    bool Staged=false, InTransit=false;
    double Last=0.;
    static constexpr double Pickup=11.82, ThrowAt=16.71, Land=17.00;

    // Position and velocity in loft cm and cm/s. The full-height divider
    // ends at Y=219.5 including its metal return. Lead the turn into the
    // gap before the shelving (Y=390) and clear the end with the rear pair
    // of carriers before banking over the sofa towards the island.
    static FVector Route(double T,const FVector& Rack)
    {
        struct FKnot { double At; FVector P,V; };
        const FKnot Knots[]={
            {Pickup,Rack,{0,0,0}},
            {12.50,{-224,176,145},{57,143,157}},
            {13.18,{-144,279,194},{180,100,28}},
            {13.52,{-72,295,202},{244,-2,17}},
            {14.05,{74,254,208},{290,-158,16}},
            {14.93,{282,42,214},{136,-264,-37}},
            {15.67,{335,-131,152},{67,-205,-113}},
            {16.24,{360,-228,82},{19,-41,-48}},
            {16.48,{382,-235,76},{132,0,9}},
            {ThrowAt,{411,-235,82},{59./(Land-ThrowAt),0,490.*(Land-ThrowAt)-5./(Land-ThrowAt)}}
        };
        if (T<=Pickup) return Rack;
        for (int I=1;I<int(UE_ARRAY_COUNT(Knots));++I)
        {
            const auto& A=Knots[I-1];
            const auto& B=Knots[I];
            if (T>B.At) continue;
            const double D=B.At-A.At,U=(T-A.At)/D,W=1.-U;
            return FMath::Lerp(A.P,B.P,U*U*(3.-2.*U))+D*U*W*(W*A.V-U*B.V);
        }
        // A short swing into the grate, ballistic only from hand release.
        const double D=Land-ThrowAt,U=FMath::Clamp((T-ThrowAt)/D,0.,1.);
        const double Settle=FMath::Clamp((T-Land)/.115,0.,1.);
        return {411.+59.*U,-235.,82.-5.*U+490.*D*D*U*(1.-U)+2.4*Settle*(1.-Settle)};
    }

    static void View(double T,const FVector& P,FVector& Eye,FVector& Aim,double& Field,int32& Index)
    {
        // Keep the camera on the same side of the flight at both cuts. It
        // looks back through the same gap from the lounge, then arcs past
        // the sofa and stays on the window side of both pendant shades.
        if (T<12.83)
        {
            const double U=FMath::SmoothStep(11.18,12.83,T);
            Eye=FMath::Lerp(FVector(-143.,-28.,112.),FVector(-140.,35.,243.),U);
            Aim=P+FVector(0,0,21);
            Field=56.+6.*U;
            Index=6;
        }
        else if (T<15.89)
        {
            const double U=(T-12.83)/(15.89-12.83);
            const double A=FMath::DegreesToRadians(27.-132.*U*(2.-U));
            Eye=P+FVector(178.*FMath::Cos(A),178.*FMath::Sin(A),24.+34.*U);
            Aim=P+FVector(0.,0.,25.);
            Field=66.;
            Index=7;
        }
        else
        {
            const double U=FMath::SmoothStep(15.89,18.48,T);
            Eye=FMath::Lerp(FVector(241.,-309.,138.),FVector(336.,-264.,108.),U);
            const double Focus=FMath::SmoothStep(16.42,17.21,T);
            Aim=FMath::Lerp(P+FVector(13.,0.,14.),FVector(458.,-235.,91.),Focus);
            Field=71.-23.*U;
            Index=8;
        }
    }

    void Stage(AActor* Owner)
    {
        Staged=true;
        Bed=Bundle->GetActorTransform().GetRelativeTransform(Owner->GetActorTransform());
        auto* Log=Bundle->FindComponentByClass<UStaticMeshComponent>();
        auto* Tube=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
        const int32 Slot=Log ? Log->GetMaterialIndex(TEXT("Cord")) : INDEX_NONE;
        UMaterialInterface* Twine=Slot!=INDEX_NONE ? Log->GetMaterial(Slot) : nullptr;
        if (!Tube || !Twine) return;
        for (auto& Weak:Lines)
        {
            auto* C=NewObject<UStaticMeshComponent>(Owner,NAME_None,RF_Transient);
            C->SetupAttachment(Owner->GetRootComponent());
            C->SetMobility(EComponentMobility::Movable);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetGenerateOverlapEvents(false);
            C->SetCanEverAffectNavigation(false);
            C->SetCastShadow(false);
            C->SetStaticMesh(Tube);
            C->SetMaterial(0,Twine);
            C->SetVisibility(false);
            Owner->AddInstanceComponent(C);
            C->RegisterComponent();
            Weak=C;
        }
    }

    void Line(int I,const FVector& Grip,const FVector& Knot,double T)
    {
        auto* C=Lines[I].Get();
        if (!C) return;
        const double Amount=FMath::SmoothStep(11.24,11.67,T)*(1.-FMath::SmoothStep(ThrowAt,ThrowAt+.065,T));
        if (Amount<=.0001)
        {
            C->SetVisibility(false);
            return;
        }
        const FVector Span=(Knot-Grip)*Amount;
        C->SetRelativeTransform(FTransform(FRotationMatrix::MakeFromZ(Span).ToQuat(),
            Grip+Span*.5,FVector(.0038,.0038,Span.Size()*.01)));
        C->SetVisibility(true);
    }

public:
    void Bind(AActor* Load) { Bundle=Load; }
    bool Claimed() const { return Bundle.IsValid() && InTransit; }
    double Space() const
    {
        return Staged && Bundle.IsValid() ?
            FMath::SmoothStep(14.55,15.64,Last)*(1.-FMath::SmoothStep(17.2,18.38,Last)) : 0.;
    }
    float Fuel() const { return Claimed() ? float(FMath::SmoothStep(Land-.02,Land+.61,Last)) : 0.f; }

    void Shot(double T,FVector& Eye,FVector& Aim,double& Field,int32& Index) const
    {
        if (Staged && Bundle.IsValid() && T>=11.18 && T<18.5)
            View(T,Route(T,Bed.GetLocation()),Eye,Aim,Field,Index);
    }

    void Carry(double T,AActor* Owner,TWeakObjectPtr<UMeshComponent>* Guests)
    {
        Last=T;
        if (!IsValid(Owner) || !Bundle.IsValid() || Bundle->IsHidden()) return;
        if (!Staged) Stage(Owner);
        const FTransform Room=Owner->GetActorTransform();
        FTransform Load=Bed;
        const double Flight=FMath::SmoothStep(Pickup,12.59,T)*(1.-FMath::SmoothStep(15.72,16.56,T));
        Load.SetLocation(Route(T,Bed.GetLocation()));
        const FQuat Swing=FRotator(3.2*Flight*FMath::Sin(T*4.83),0.,4.1*Flight*FMath::Sin(T*3.1)).Quaternion();
        Load.SetRotation(Bed.GetRotation()*Swing);
        if (T>=Pickup)
        {
            InTransit=true;
            Bundle->SetActorTransform(Load*Room);
        }
        if (T>18.48)
        {
            for (auto& LinePart:Lines) if (LinePart.IsValid()) LinePart->SetVisibility(false);
            return;
        }
        // Four existing Tow performers, two at each of the authored ropes.
        // A second transform from Hearth() supplies their seats on release.
        for (int I=0;I<4;++I)
        {
            UMeshComponent* Guest=Guests[3*I].Get();
            if (!Guest) continue;
            const double S=I%2 ? 1. : -1., End=I<2 ? -1. : 1.;
            const double Gather=1.-FMath::SmoothStep(10.47,11.67,T);
            const double SwingIn=FMath::SmoothStep(16.14,ThrowAt,T);
            const double Away=FMath::SmoothStep(ThrowAt+.02,17.64+.07*I,T);
            const double B=T*4.31+I*2.39;
            FVector Centre=Load.GetLocation();
            Centre.X=FMath::Min(Centre.X,411.);
            const FVector Side((21.+8.*Gather)*S+2.*FMath::Cos(B),
                               End*(23.+10.*Gather)+2.*FMath::Sin(B),42.+3.*FMath::Sin(B)+14.*Gather);
            const FVector Toss(-18.+11.*S,End*(33.+3.*S),21.+S*9.);
            const FVector Chest=Centre+FMath::Lerp(Side,Toss,SwingIn);
            const FVector Target=Load.TransformPosition({24.6*End+1.3,-10.306*S,34.55});
            FRotator Face=(Target-Chest).Rotation();
            Face.Pitch=FMath::Clamp(Face.Pitch,-31.,19.);
            Face.Roll=8.*FMath::Sin(B);
            const FTransform Flying(Face,Chest-Face.RotateVector(FVector(0,0,6.6)),FVector(5.2));
            const FTransform Seat=Guest->GetRelativeTransform();
            FTransform Pose;
            Pose.Blend(Flying,Seat,Away);
            Pose.AddToTranslation(FVector(-11.,End*9.,19.)*FMath::Sin(Away*UE_DOUBLE_PI));
            Guest->SetRelativeTransform(Pose);
            for (int Hand=0;Hand<2;++Hand)
            {
                const FName Socket=Hand ? TEXT("FX_Contact_R") : TEXT("FX_Contact_L");
                const FVector Grip=Guest->DoesSocketExist(Socket) ?
                    Room.InverseTransformPosition(Guest->GetSocketLocation(Socket)) :
                    Pose.TransformPosition({.48,Hand ? .47 : -.47,1.31});
                const FVector Knot=Load.TransformPosition({24.6*End+2.6*Hand,-10.306*S,34.55});
                Line(2*I+Hand,Grip,Knot,T);
            }
        }
    }
};
