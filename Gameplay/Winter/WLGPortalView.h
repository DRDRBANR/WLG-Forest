#pragma once

#include "WLGEntrySet.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"

// A window into the playable room. The winter door faces -X. Its local
// image axes as seen on approach are world +Y and +Z. Clip the capture at
// the far lip of the jamb, including the moving part of the panel behind it.
class FWLGPortalView
{
    static constexpr double HalfW=50.4, HalfH=105., Depth=11., Centre=106.;
    TWeakObjectPtr<AActor> Panel;
    TWeakObjectPtr<USceneCaptureComponent2D> Lens;
    TWeakObjectPtr<UInstancedStaticMeshComponent> Snow;
    TArray<FTransform> Flakes;

    static UMaterialInterface* Screen()
    {
        return LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Engine/EngineMaterials/Widget3DPassThrough_Opaque_OneSided.Widget3DPassThrough_Opaque_OneSided"));
    }

    bool Build(UWorld* W,FVector Sill)
    {
        auto* Plane=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Plane.Plane"));
        auto* Paint=Screen();
        if (!Plane || !Paint) return false;
        const FQuat Facing=FRotationMatrix::MakeFromXZ(FVector::RightVector,-FVector::ForwardVector).ToQuat();
        Panel=WLGEntrySet::Spawn(W,Plane,FTransform(Facing,Sill+FVector(Depth,0.,Centre),
            FVector(HalfW*.02,HalfH*.02,1.)));
        if (!Panel.IsValid()) return false;
        auto* Surface=CastChecked<UStaticMeshComponent>(Panel->GetRootComponent());
        Surface->SetCastShadow(false);
        Surface->SetHiddenInSceneCapture(true);
        Surface->SetVisibleInRayTracing(false);
        auto* Image=UKismetRenderingLibrary::CreateRenderTarget2D(Panel.Get(),512,1056,RTF_RGBA16f,
            FLinearColor(.24f,.13f,.06f,1.f));
        auto* Material=UMaterialInstanceDynamic::Create(Paint,Surface);
        if (!Image || !Material) { Reset(); return false; }
        Material->SetTextureParameterValue(TEXT("SlateUI"),Image);
        Material->SetVectorParameterValue(TEXT("TintColorAndOpacity"),FLinearColor::White);
        Surface->SetMaterial(0,Material);

        auto* C=NewObject<USceneCaptureComponent2D>(Panel.Get(),NAME_None,RF_Transient);
        C->bCaptureEveryFrame=false;
        C->bCaptureOnMovement=false;
        C->bUseCustomProjectionMatrix=true;
        C->CaptureSource=ESceneCaptureSource::SCS_SceneColorHDRNoAlpha;
        C->MaxViewDistanceOverride=2250.f;
        C->TextureTarget=Image;
        // USceneCaptureComponent::OnRegister reloads flags from the archetype.
        // Persist these overrides on this view only, including re-registration.
        C->SetShowFlagSettings({{TEXT("Fog"),false},{TEXT("VolumetricFog"),false},
                                {TEXT("MotionBlur"),false},{TEXT("TemporalAA"),false}});
        C->FOVAngle=115.f;
        Panel->AddInstanceComponent(C);
        C->RegisterComponent();
        Lens=C;
        UE_LOG(LogTemp,Display,TEXT("WLG_ENTRY loft window ready"));
        return true;
    }

public:
    void Reset()
    {
        if (auto* A=Panel.Get(); A && A->GetWorld() && !A->GetWorld()->bIsTearingDown) A->Destroy();
        Panel.Reset();
        Lens.Reset();
        Snow.Reset();
        Flakes.Reset();
    }

    // On the return shot the real runners have to pass *through* the
    // opening. Extend the snow under them, behind the wall of the loft.
    // A cold backdrop beyond the rear rack hides the underground horizon.
    void Outside(UWorld* W,FVector Sill)
    {
        Reset();
        auto* Cube=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube"));
        auto* Plane=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Plane.Plane"));
        auto* Paint=Screen();
        if (!Cube || !Plane || !Paint) return;
        Panel=WLGEntrySet::Spawn(W,nullptr,FTransform(Sill));
        if (!Panel.IsValid()) return;
        auto* White=UKismetRenderingLibrary::CreateRenderTarget2D(Panel.Get(),4,4,RTF_RGBA8,FLinearColor::White);
        if (!White) return;
        UKismetRenderingLibrary::ClearRenderTarget2D(Panel.Get(),White,FLinearColor::White);
        auto Bank=[&](FVector Pos,FVector Scale,FLinearColor Tint)
        {
            auto* C=NewObject<UStaticMeshComponent>(Panel.Get(),NAME_None,RF_Transient);
            C->SetupAttachment(Panel->GetRootComponent());
            C->SetMobility(EComponentMobility::Movable);
            C->SetRelativeLocation(Pos);
            C->SetRelativeScale3D(Scale);
            C->SetStaticMesh(Cube);
            C->SetCastShadow(false);
            C->SetVisibleInRayTracing(false);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            auto* M=UMaterialInstanceDynamic::Create(Paint,C);
            M->SetTextureParameterValue(TEXT("SlateUI"),White);
            M->SetVectorParameterValue(TEXT("TintColorAndOpacity"),Tint);
            C->SetMaterial(0,M);
            C->RegisterComponent();
        };
        Bank({-444.,0.,254.},{.1,28.,14.},{.31f,.41f,.59f,1.f});
        Bank({-228.,0.,-5.},{4.46,28.,.10},{.42f,.52f,.68f,1.f});
        auto* M=LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Game/WLG_Story/Materials/M_WLGSnowfall.M_WLGSnowfall"));
        if (!M) return;
        auto* C=NewObject<UInstancedStaticMeshComponent>(Panel.Get(),NAME_None,RF_Transient);
        C->SetupAttachment(Panel->GetRootComponent());
        C->SetMobility(EComponentMobility::Movable);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetForceDisableNanite(true);
        C->SetStaticMesh(Plane);
        C->SetMaterial(0,M);
        C->SetCastShadow(false);
        C->SetVisibleInRayTracing(false);
        C->RegisterComponent();
        Snow=C;
        Flakes.SetNum(740);
    }

    void Gust(double T)
    {
        if (T>=6.)
        {
            if (Panel.IsValid()) Reset();
            return;
        }
        auto* Batch=Snow.Get();
        if (!Batch) return;
        const auto Face=FRotationMatrix::MakeFromXZ({-.23,.9,-.51},{1.,.91,0.}).ToQuat();
        for (int32 I=0;I<Flakes.Num();++I)
        {
            const double Sweep=T*(.37+.24*FMath::Frac(.618*I));
            const double DepthCm=24.+390.*FMath::Frac(.41421356*I);
            const double Y=920.*FMath::Frac(.31987*I+Sweep)-725.;
            const double Z=328.*(1.-FMath::Frac(.72135*I+Sweep*.84))-23.;
            const double R=.016+.019*FMath::Frac(.123457*I);
            Flakes[I]=FTransform(Face,FVector(-DepthCm,Y,Z),FVector(6.7*R,R,R));
        }
        if (!Batch->GetInstanceCount()) Batch->AddInstances(Flakes,false,false,false);
        else Batch->BatchUpdateInstancesTransforms(0,Flakes,false,true,true);
    }

    void Draw(APlayerController* PC,const FVector& Sill,const FTransform& Landing)
    {
        if (!Lens.IsValid() && !Build(PC->GetWorld(),Sill)) return;
        auto* C=Lens.Get();
        FVector Eye;
        FRotator Rotation;
        PC->GetPlayerViewPoint(Eye,Rotation);
        const FVector Local=Eye-Sill;
        const FVector CentrePoint=Sill+FVector(Depth,0.,Centre);
        // Keep the last valid texture when the player looks away. A frozen
        // view is never shown on re-entry because capture precedes the draw.
        if (Local.X>Depth || Local.SizeSquared2D()>1200.*1200. ||
            FVector::DotProduct(Rotation.Vector(),CentrePoint-Eye)<-116.) return;
        const double D=FMath::Max(Depth-Local.X,8.);
        C->SetWorldLocationAndRotation(Landing.TransformPosition(Local),Landing.GetRotation());
        // Reversed Z, asymmetric perspective. A ray from the eye to any
        // corner of the physical rectangle hits exactly the same UV even
        // if the player sidesteps or looks down on the way through.
        C->CustomProjectionMatrix=FMatrix(
            FPlane(D/HalfW,0.,0.,0.),
            FPlane(0.,D/HalfH,0.,0.),
            FPlane(Local.Y/HalfW,(Local.Z-Centre)/HalfH,0.,1.),
            FPlane(0.,0.,D,0.));
        C->CaptureSceneDeferred();
    }
};
