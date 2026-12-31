#pragma once

#include "CoreMinimal.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "WLGContact.h"
#include "WLGJuiceAudio.h"
#include "WLGStream.h"
#include <cmath>

// The doorway spans y=-75..75, x=420. X below is the signed offset from
// the sill. The right-hand pivot stays fixed. Positive yaw opens outside.
struct FWLGCabinSwing
{
    static constexpr double Span=149., Half=5.75, Swing=95.;
    double Phase=0., Delay=0.;
    int Direction=0;
    bool Closing=false, Requested=false, Crossed=false;

    double Degrees() const { return Direction*Swing*Phase*Phase*(3.-2.*Phase); }
    static double Radians(double Value) { return Value*.017453292519943295; }

    // Distance from the capsule axis to the whole sector swept out by the
    // centre line. Inflating by Half covers the moving box, including both
    // corners, even when a frame is long. X has already been mirrored.
    static double Gap(double X,double Y,double Lo,double Hi)
    {
        const double V=75.-Y;
        const double Angle=std::atan2(X,V);
        if (Angle>=Lo && Angle<=Hi)
            return FMath::Max(0.,std::sqrt(X*X+V*V)-Span);
        auto End=[&](double A)
        {
            const double S=std::sin(A), C=std::cos(A);
            const double D=FMath::Clamp(X*S+V*C,0.,Span);
            const double U=X-S*D, W=V-C*D;
            return std::sqrt(U*U+W*W);
        };
        return FMath::Min(End(Lo),End(Hi));
    }

    // True only on the first accepted movement away from fully shut.
    // A blocked request, resumed swing or mid-close reversal stays silent.
    bool Tick(double Dt,double X,double Y,double Radius,bool Use)
    {
        if (Use)
        {
            if (!Direction) Direction=X>0. ? -1 : 1;
            else if (Closing) Closing=Requested=false;
            else Requested=!Requested;
            Delay=0.;
        }
        if (!Direction) return false;
        Dt=FMath::Clamp(Dt,0.,.1);
        const double U=Direction*X;
        if (U>Radius+10.) Crossed=true;
        const double Angle=Radians(Direction*Degrees());
        const bool Sill=std::abs(X)<Radius+23. && std::abs(Y)<75.+Radius;
        const bool Clear=!Sill && Gap(U,Y,0.,Angle)>Radius+14.;
        if (!Clear)
        {
            // Back out if a player turns around while the door is closing.
            Closing=false;
            Delay=0.;
        }
        else if (!Closing)
        {
            const bool Leaving=X*X+Y*Y>235.*235.;
            if (Phase==1. && (Crossed || Leaving)) Delay+=Dt;
            else Delay=0.;
            Closing=Requested || Delay>=1.15;
        }
        const double Next=FMath::Clamp(Phase+(Closing ? -Dt/.91 : Dt/.71),0.,1.);
        if (Next==Phase) return false;
        if (!Closing)
        {
            const double To=Radians(Swing*Next*Next*(3.-2.*Next));
            // If the player leans against the panel, allow only movement
            // away from them. Never push or teleport the pawn.
            const double Sweep=Gap(U,Y,Angle,To);
            if (Sweep<Radius+Half+1.)
            {
                const double Along=U*std::sin(Angle)+(75.-Y)*std::cos(Angle);
                if (Along<0. || Along>Span || Sweep+.0001<Gap(U,Y,Angle,Angle)) return false;
            }
        }
        const bool Started=Phase==0. && Next>0.;
        Phase=Next;
        if (Phase<=0.) *this=FWLGCabinSwing{};
        return Started;
    }
};

// Separate from the animated bathroom door, its knocks and hand-off.
class FWLGCabinDoor
{
    TWeakObjectPtr<UBoxComponent> Leaf;
    FWLGCabinSwing Motion;
    FWLGJuiceAudio Sound;
    bool Prompt=false;

    static FVector Centre(double Degrees)
    {
        const double A=FWLGCabinSwing::Radians(Degrees), L=FWLGCabinSwing::Span*.5;
        return {420.+L*FMath::Sin(A),75.-L*FMath::Cos(A),107.};
    }

public:
    void Reset()
    {
        Sound.Reset();
        Leaf.Reset();
        Motion={};
        Prompt=false;
    }

    void Build(AActor* Owner,UStaticMesh* Cabin)
    {
        Reset();
        auto* Cube=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube"));
        auto* Rod=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
        if (!Cube || !Rod || !Cabin || !Owner || !Owner->GetRootComponent()) return;
        auto Slot=[&](const TCHAR* Name)
        {
            return Cabin->GetMaterial(Cabin->GetMaterialIndex(FName(Name)));
        };
        auto* Boards=Slot(TEXT("M_Cabin_Rafter"));
        auto* FrameWood=Slot(TEXT("M_Cabin_Walnut"));
        auto* Straps=Slot(TEXT("M_Cabin_Graphite"));
        auto* Handles=Slot(TEXT("M_Cabin_Brass"));
        // A missing visual must not leave an invisible wall in the story path.
        if (!Boards || !FrameWood || !Straps || !Handles) return;
        auto* Body=WLGContact::Box(Owner->GetRootComponent(),Centre(0.),
            {FWLGCabinSwing::Half,FWLGCabinSwing::Span*.5,105.});
        Leaf=Body;
        auto Batch=[&](UStaticMesh* Mesh,UMaterialInterface* Material)
        {
            auto* C=NewObject<UInstancedStaticMeshComponent>(Owner,NAME_None,RF_Transient);
            C->SetupAttachment(Body);
            C->SetMobility(EComponentMobility::Movable);
            C->SetStaticMesh(Mesh);
            C->SetMaterial(0,Material);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetCanEverAffectNavigation(false);
            C->SetGenerateOverlapEvents(false);
            C->SetForceDisableNanite(true);
            C->RegisterComponent();
            return C;
        };
        auto* Oak=Batch(Cube,Boards);
        auto* Trim=Batch(Cube,FrameWood);
        auto* Iron=Batch(Cube,Straps);
        auto* Brass=Batch(Rod,Handles);
        auto Piece=[](UInstancedStaticMeshComponent* C,FVector P,FVector Size,FRotator R=FRotator::ZeroRotator)
        {
            C->AddInstance(FTransform(R,P,Size*.01),false);
        };
        // One solid core behind the nine boards. No bright seams from the snow.
        Piece(Trim,{0.,0.,0.},{5.,149.,210.});
        for (int I=0;I<9;++I)
            Piece(Oak,{0.,16.55*(I-4),0.},{7.4,16.35,209.8});
        for (double Face:{-1.,1.})
        {
            for (double Z:{-77.,68.})
            {
                Piece(Trim,{4.48*Face,0.,Z},{1.6,146.,13.});
                Piece(Iron,{5.5*Face,30.,Z},{.54,89.,5.});
                for (int K=0;K<4;++K)
                    Piece(Brass,{5.87*Face,-8.+25.*K,Z},{1.9,1.9,.75},FRotator(90.,0.,0.));
            }
            Piece(Trim,{4.45*Face,0.,-4.5},{1.4,188.,9.},FRotator(0.,0.,45.));
            Piece(Iron,{4.*Face,-57.,-5.},{.9,8.,19.});
            Piece(Brass,{7.2*Face,-57.,-2.},{3.6,3.6,6.},FRotator(90.,0.,0.));
            Piece(Brass,{10.*Face,-49.,-2.},{3.1,3.1,18.},FRotator(0.,0.,90.));
        }
        for (double Z:{-77.,68.}) Piece(Brass,{0.,74.5,Z},{3.,3.,15.});
    }

    bool Tick(const FTransform& Frame,APlayerController* PC,APawn* Pawn,float Dt,bool Free,bool Pressed)
    {
        Prompt=false;
        auto* Body=Leaf.Get();
        if (!Body) return false;
        const FVector P=Frame.InverseTransformPosition(Pawn->GetActorLocation());
        const double X=P.X-420.;
        const bool Near=X*X+P.Y*P.Y<186.*186. && FMath::Abs(P.Y)<90. && P.Z>12. && P.Z<185.;
        if (!Motion.Direction && (!Free || !Near)) return false;
        if (Free && Near && !PC->IsMoveInputIgnored() && !PC->IsLookInputIgnored())
        {
            FVector Eye;
            FRotator View;
            PC->GetPlayerViewPoint(Eye,View);
            auto Facing=[&](FVector Point)
            {
                const FVector Aim=Frame.TransformPosition(Point)-Eye;
                return FVector::DotProduct(View.Vector(),Aim.GetSafeNormal())>.60;
            };
            Prompt=Facing({420.,FMath::Clamp(P.Y,-51.,51.),136.}) || Facing(Centre(Motion.Degrees()));
        }
        const bool Used=Prompt && Pressed;
        const auto* Capsule=Pawn->FindComponentByClass<UCapsuleComponent>();
        const double Radius=Capsule ? Capsule->GetScaledCapsuleRadius() : 42.;
        const double Before=Motion.Degrees();
        const bool Started=Motion.Tick(Dt,X,P.Y,Radius,Used);
        const double After=Motion.Degrees();
        if (After!=Before)
        {
            Body->SetRelativeLocationAndRotation(Centre(After),FRotator(0.,After,0.));
            if (Started) Sound.FrontDoor(Body->GetWorld());
        }
        return Used;
    }

    bool Draw(UCanvas* Canvas) const
    {
        if (!Prompt) return false;
        const TCHAR* Text=!Motion.Direction || Motion.Closing ? TEXT("[ E ]   Открыть дверь") :
            Motion.Requested ? TEXT("Отойди от двери") : TEXT("[ E ]   Закрыть дверь");
        WLGStream::Text(Canvas,Text,{Canvas->SizeX*.5,Canvas->SizeY*.81},Canvas->SizeY*.037,
                        Canvas->SizeX*.86,WLGStream::Snow,true,true);
        return true;
    }
};
