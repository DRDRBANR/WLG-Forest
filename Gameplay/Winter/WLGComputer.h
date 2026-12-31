#pragma once

#include "CoreMinimal.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/PawnMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "ImageUtils.h"
#include "Misc/Paths.h"
#include "WLGStream.h"
#include "WLGRetro.h"

// StreamHouse only. Components belong to the same transient actor as the
// log walls, so the desk follows the cabin frame in both story and preview.
class FWLGComputer
{
    FWLGRetro Game;
    TWeakObjectPtr<AActor> Room;
    TWeakObjectPtr<APlayerController> Controller;
    TWeakObjectPtr<APawn> Walker;
    bool Playing=false, Prompt=false, UseHeld=false, JumpHeld=false, RestartHeld=false;

    static FVector Screen() { return {241.,-285.7,112.}; }

    static bool Near(const FVector& P)
    {
        const FVector D=P-Screen();
        return D.Y>24. && FMath::Abs(D.X)<96. && D.SizeSquared2D()<178.*178. &&
               P.Z>12. && P.Z<170.;
    }

    static bool Picture(AActor* Owner,UStaticMesh* Plane)
    {
        auto* Base=LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Engine/EngineMaterials/Widget3DPassThrough_Opaque_OneSided.Widget3DPassThrough_Opaque_OneSided"));
        if (!Plane || !Base) return false;
        FString Root=FPaths::ConvertRelativePathToFull(FPaths::ProjectDir());
        FPaths::NormalizeDirectoryName(Root);
        UTexture2D* Art=nullptr;
        for (int I=0;I<6;++I)
        {
            const FString Path=Root/TEXT("Design/Exports/LS_Apartment/Art/Retro.png");
            if (FPaths::FileExists(Path))
            {
                Art=FImageUtils::ImportFileAsTexture2D(Path);
                break;
            }
            Root=FPaths::GetPath(Root);
        }
        if (!Art || Art->GetSizeX()<=0 || Art->GetSizeY()<=0) return false;
        auto* Glass=NewObject<UStaticMeshComponent>(Owner,NAME_None,RF_Transient);
        auto* Tint=UMaterialInstanceDynamic::Create(Base,Glass);
        if (!Tint) return false;
        Tint->SetTextureParameterValue(TEXT("SlateUI"),Art);
        Tint->SetVectorParameterValue(TEXT("TintColorAndOpacity"),FLinearColor::White);
        Glass->SetupAttachment(Owner->GetRootComponent());
        Glass->SetMobility(EComponentMobility::Movable);
        Glass->SetStaticMesh(Plane);
        Glass->SetMaterial(0,Tint);
        Glass->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Glass->SetCanEverAffectNavigation(false);
        Glass->SetGenerateOverlapEvents(false);
        Glass->SetCastShadow(false);
        Glass->SetVisibleInRayTracing(false);
        const double Scale=FMath::Min(46./Art->GetSizeX(),30./Art->GetSizeY());
        const FQuat Facing=FRotationMatrix::MakeFromXZ(FVector(1.,0.,0.),FVector(0.,1.,0.)).ToQuat();
        Glass->SetRelativeTransform(FTransform(Facing,Screen(),FVector(Scale*Art->GetSizeX()*.01,Scale*Art->GetSizeY()*.01,1.)));
        Glass->RegisterComponent();
        return true;
    }

public:
    bool Active() const { return Playing; }

    void Stop()
    {
        if (Playing)
        {
            if (auto* PC=Controller.Get())
            {
                PC->SetIgnoreLookInput(false);
                PC->SetIgnoreMoveInput(false);
            }
            Game.Reset();
        }
        Controller.Reset();
        Walker.Reset();
        Playing=Prompt=JumpHeld=RestartHeld=false;
    }

    void Reset()
    {
        Stop();
        Room.Reset();
        UseHeld=false;
    }

    void Build(AActor* Owner,UStaticMesh* Cabin)
    {
        Reset();
        if (!IsValid(Owner) || !Cabin || !Owner->GetRootComponent()) return;
        auto* Cube=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube"));
        auto* Tube=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
        auto* Ball=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Sphere.Sphere"));
        if (!Cube || !Tube || !Ball) return;
        // Reuse the cabin atlas and batch the keyboard, vents and timber.
        auto Slot=[&](const TCHAR* Name)
        {
            return Cabin->GetMaterial(Cabin->GetMaterialIndex(FName(Name)));
        };
        auto* Oak=Slot(TEXT("M_Cabin_Oak"));
        auto* Wood=Slot(TEXT("M_Cabin_Walnut"));
        auto* Cream=Slot(TEXT("M_Cabin_Cream"));
        auto* Black=Slot(TEXT("M_Cabin_Black"));
        auto* Metal=Slot(TEXT("M_Cabin_Graphite"));
        auto* Jade=Slot(TEXT("M_Cabin_Teal"));
        auto* Amber=Slot(TEXT("M_Cabin_Amber"));
        if (!Oak || !Wood || !Cream || !Black || !Metal || !Jade || !Amber) return;
        struct FBatch
        {
            UStaticMesh* Shape;
            UMaterialInterface* Ink;
            TArray<FTransform> Pieces;
        };
        TArray<FBatch> Groups;
        auto Part=[&](UStaticMesh* Mesh,UMaterialInterface* Material,FVector P,FVector Size,FRotator Rot=FRotator::ZeroRotator)
        {
            const FTransform Pose(Rot,P,Size*.01);
            for (auto& Group:Groups)
                if (Group.Shape==Mesh && Group.Ink==Material) {Group.Pieces.Add(Pose); return;}
            Groups.Add(FBatch{Mesh,Material,{Pose}});
        };
        // A writing desk just beyond the end of the bench. Nothing projects
        // into the runner, the doorway or the knock interaction on the west wall.
        Part(Cube,Oak,{246.,-296.,73.5},{132.,78.,5.});
        Part(Cube,Wood,{246.,-296.,69.5},{128.,74.,3.});
        for (double X:{188.,304.})
        {
            for (double Y:{-327.,-265.}) Part(Cube,Wood,{X,Y,34.},{8.,8.,68.});
            Part(Cube,Oak,{X,-296.,19.},{7.,62.,5.});
        }
        Part(Cube,Wood,{246.,-325.,19.},{116.,6.,6.});
        // Low horizontal case, floppy slot, power switch and status light.
        Part(Cube,Cream,{241.,-306.,81.},{59.,43.,10.});
        Part(Cube,Metal,{241.,-284.3,81.},{56.,.7,7.});
        Part(Cube,Black,{254.,-283.8,82.},{21.,.55,1.5});
        Part(Cube,Cream,{262.,-283.4,79.7},{4.,1.,1.4});
        Part(Cube,Jade,{217.,-283.4,81.},{5.,1.,4.});
        Part(Ball,Amber,{223.,-283.5,81.},{1.4,1.1,1.4});
        // Tapered CRT cabinet, inset black bezel and moulded ivory lip.
        Part(Tube,Metal,{241.,-307.,87.},{32.,32.,2.});
        Part(Cube,Cream,{241.,-316.,110.},{46.,29.,35.});
        Part(Cube,Metal,{241.,-302.,110.},{53.,2.,41.});
        Part(Cube,Cream,{241.,-295.,110.},{57.,16.,44.});
        Part(Cube,Black,{241.,-286.5,112.},{50.,1.2,33.});
        for (double Sign:{-1.,1.})
        {
            Part(Cube,Metal,{241.+Sign*24.6,-285.9,112.},{1.5,.9,33.});
            Part(Cube,Metal,{241.,-285.9,112.+Sign*16.1},{49.,.9,1.2});
            Part(Tube,Metal,{259.+Sign*3.,-286.,92.},{3.6,3.6,2.2},FRotator(0.,0.,90.));
            for (int I=0;I<9;++I)
                Part(Cube,Metal,{241.+Sign*23.1,-325.+2.35*I,120.},{.34,1.1,8.});
        }
        for (int I=0;I<12;++I)
            Part(Cube,Metal,{218.+1.45*I,-286.8,92.},{.7,.5,2.9});
        Part(Cube,Jade,{241.,-286.6,92.},{8.,.65,2.1});
        // Individual keycaps, a long space bar and a wired joystick.
        Part(Cube,Cream,{241.,-270.,77.2},{54.,17.,2.4});
        Part(Cube,Metal,{241.,-270.,78.5},{51.,15.,.6});
        for (int Row=0;Row<4;++Row)
            for (int K=0;K<15;++K)
            {
                if (Row==3 && K>=4 && K<=10) continue;
                auto* Key=(K==14 && Row==2) ? Jade : (K==0 || K==14) ? Metal : Cream;
                Part(Cube,Key,{218.6+3.18*K,-275.2+3.45*Row,79.2},{2.84,3.,1.2});
            }
        Part(Cube,Cream,{241.,-264.85,79.2},{22.,3.,1.2});
        Part(Cube,Black,{286.,-276.,77.8},{17.,15.,3.6});
        Part(Cube,Jade,{286.,-276.,79.8},{15.,13.,1.5});
        Part(Tube,Metal,{284.,-276.,84.5},{1.9,1.9,9.});
        Part(Ball,Amber,{284.,-276.,89.},{6.,6.,6.});
        Part(Tube,Amber,{291.,-273.,81.},{3.5,3.5,1.6});
        Part(Cube,Black,{286.,-289.,76.4},{.65,12.,.7});
        Part(Cube,Black,{278.,-295.,76.4},{16.,.65,.7});
        for (const auto& Group:Groups)
        {
            auto* C=NewObject<UInstancedStaticMeshComponent>(Owner,NAME_None,RF_Transient);
            C->SetupAttachment(Owner->GetRootComponent());
            C->SetMobility(EComponentMobility::Movable);
            C->SetStaticMesh(Group.Shape);
            C->SetMaterial(0,Group.Ink);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetCanEverAffectNavigation(false);
            C->SetGenerateOverlapEvents(false);
            C->SetVisibleInRayTracing(false);
            C->SetForceDisableNanite(true);
            C->AddInstances(Group.Pieces,false,false,false);
            C->RegisterComponent();
        }
        auto* Stopper=NewObject<UBoxComponent>(Owner,NAME_None,RF_Transient);
        Stopper->SetupAttachment(Owner->GetRootComponent());
        Stopper->SetMobility(EComponentMobility::Movable);
        Stopper->SetRelativeLocation({246.,-296.,42.});
        Stopper->SetBoxExtent({66.,39.,42.});
        Stopper->SetCollisionProfileName(TEXT("BlockAll"));
        Stopper->SetCanEverAffectNavigation(false);
        Stopper->SetGenerateOverlapEvents(false);
        Stopper->RegisterComponent();
        auto* Plane=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Plane.Plane"));
        if (Picture(Owner,Plane))
        {
            auto* Light=NewObject<UPointLightComponent>(Owner,NAME_None,RF_Transient);
            Light->SetupAttachment(Owner->GetRootComponent());
            Light->SetMobility(EComponentMobility::Movable);
            Light->SetRelativeLocation({241.,-269.,108.});
            Light->SetIntensityUnits(ELightUnits::Candelas);
            Light->SetLightColor({.27f,.61f,1.f});
            Light->SetIntensity(.43f);
            Light->SetAttenuationRadius(92.f);
            Light->SetCastShadows(false);
            Light->RegisterComponent();
        }
        else UE_LOG(LogTemp,Warning,TEXT("WLG_COMPUTER Retro.png missing, cabinet still playable"));
        Room=Owner;
    }

    // Return true for a consumed frame, including entry and exit. The caller
    // must not run story input, walk, a jump or the knock FSM on those frames.
    bool Tick(APlayerController* PC,APawn* Pawn,float Dt,bool Free)
    {
        const auto Down=[PC](const FKey& K)
        {
            return PC->IsInputKeyDown(K) || PC->WasInputKeyJustPressed(K);
        };
        const bool Use=Down(EKeys::E), Jump=Down(EKeys::SpaceBar), Again=Down(EKeys::Enter);
        const bool EnterOrExit=Use && !UseHeld;
        const bool Hop=Jump && !JumpHeld;
        const bool Restart=Again && !RestartHeld;
        UseHeld=Use; JumpHeld=Jump; RestartHeld=Again;
        Prompt=false;
        auto* Owner=Room.Get();
        const bool Nearby=Free && Owner && PC->GetViewTarget()==Pawn &&
            Near(Owner->GetActorTransform().InverseTransformPosition(Pawn->GetActorLocation()));
        if (Playing)
        {
            if (!Nearby || PC!=Controller.Get() || Pawn!=Walker.Get() || EnterOrExit)
            {
                Stop();
                UE_LOG(LogTemp,Display,TEXT("WLG_COMPUTER release"));
                return true;
            }
            Game.Tick(Dt,Down(EKeys::A) || Down(EKeys::Left),Down(EKeys::D) || Down(EKeys::Right),Hop,Restart);
            return true;
        }
        if (!Nearby || PC->IsMoveInputIgnored() || PC->IsLookInputIgnored()) return false;
        auto* Move=Pawn->GetMovementComponent();
        if (!Move || !Move->IsMovingOnGround()) return false;
        FVector Eye;
        FRotator View;
        PC->GetPlayerViewPoint(Eye,View);
        const FVector Aim=Owner->GetActorTransform().TransformPosition(Screen())-Eye;
        if (FVector::DotProduct(View.Vector(),Aim.GetSafeNormal())<.68) return false;
        Prompt=true;
        if (!EnterOrExit) return false;
        if (!Game.Start())
        {
            Game.Reset();
            UE_LOG(LogTemp,Warning,TEXT("WLG_COMPUTER could not start"));
            return true;
        }
        Controller=PC;
        Walker=Pawn;
        Prompt=false;
        Playing=true;
        PC->SetIgnoreMoveInput(true);
        PC->SetIgnoreLookInput(true);
        Pawn->ConsumeMovementInputVector();
        Move->StopMovementImmediately();
        UE_LOG(LogTemp,Display,TEXT("WLG_COMPUTER start"));
        return true;
    }

    bool Draw(UCanvas* C) const
    {
        if (Playing) { Game.Draw(C); return true; }
        if (!Prompt) return false;
        WLGStream::Text(C,TEXT("[ E ]   Сыграть в «Зимнюю искру»"),
                        {C->SizeX*.5,C->SizeY*.81},C->SizeY*.037,C->SizeX*.86,WLGStream::Snow,true,true);
        return true;
    }
};
