#pragma once

#include "CoreMinimal.h"
#include "WLGJuiceScene.h"
#include "WLGCabinFire.h"
#include "WLGComputer.h"
#include "WLGCabinDoor.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "EngineUtils.h"
#if WITH_EDITOR
#include "TextureCompiler.h"
#endif

// The porch, room and actor share the authored stream-house frame, in cm.
// No camera, controller or movement component changes on either crossing.
class FWLGCabin
{
    TWeakObjectPtr<AActor> Set;
    FWLGJuiceScene Scene;
    FWLGCabinFire Fire;
    FWLGCabinDoor Front;
    FTransform Frame=FTransform::Identity;


    template<typename T>
    T* Part()
    {
        auto* C=NewObject<T>(Set.Get(),NAME_None,RF_Transient);
        C->SetMobility(EComponentMobility::Movable);
        C->SetupAttachment(Set->GetRootComponent());
        return C;
    }

    void Block(FVector P, FVector Size, double Yaw=0.)
    {
        auto* C=Part<UBoxComponent>();
        C->SetRelativeLocationAndRotation(P,FRotator(0.,Yaw,0.));
        C->SetBoxExtent(Size*.5);
        // Room, porch, and both wooden steps. Keep weather outside.
        if (P.Z+Size.Z*.5<=0.) C->ComponentTags.Add(TEXT("WLG_CabinFloor"));
        C->SetGenerateOverlapEvents(false);
        C->SetCollisionProfileName(TEXT("BlockAll"));
        C->SetCanEverAffectNavigation(false);
        C->RegisterComponent();
    }

    UPointLightComponent* Lamp(FVector P, float Cd, float Radius, FLinearColor Color, bool Shadow=false)
    {
        auto* L=Part<UPointLightComponent>();
        L->SetRelativeLocation(P);
        L->SetIntensityUnits(ELightUnits::Candelas);
        L->SetLightColor(Color);
        L->SetIntensity(Cd);
        L->SetAttenuationRadius(Radius);
        L->SetCastShadows(Shadow);
        L->SetSourceRadius(9.f);
        L->RegisterComponent();
        return L;
    }

public:
    FWLGComputer Computer;
    void Reset()
    {
        Computer.Reset();
        Fire=FWLGCabinFire{};
        Front.Reset();
        Scene.Reset();
        if (auto* A=Set.Get(); A && A->GetWorld() && !A->GetWorld()->bIsTearingDown) A->Destroy();
        Set.Reset();
    }

    static void Retire(AActor* A)
    {
        A->SetActorHiddenInGame(true);
        A->SetActorEnableCollision(false);
        if (auto* Light=A->FindComponentByClass<ULightComponent>()) Light->SetVisibility(false);
    }

    void Bind(UWorld* World)
    {
        Reset();
        TArray<AActor*> Original;
        AActor* Anchor=nullptr;
        for (TActorIterator<AActor> It(World); It; ++It)
        {
            if (It->ActorHasTag(TEXT("WLG_Cards"))) Retire(*It);
            if (!It->ActorHasTag(TEXT("WLG_StreamHouse"))) continue;
            Original.Add(*It);
            const auto* M=It->FindComponentByClass<UStaticMeshComponent>();
            if (M && M->GetStaticMesh() && M->GetStaticMesh()->GetFName()==TEXT("SM_WalkableCabin"))
                Anchor=*It;
        }
        if (!Anchor || !BuildAt(World,FTransform(Anchor->GetActorQuat(),Anchor->GetActorLocation()+FVector(0,0,24))))
        {
            UE_LOG(LogTemp,Warning,TEXT("WLG_CABIN missing anchor or packages, keeping original cabin"));
            return;
        }
        for (AActor* A : Original) Retire(A);
        UE_LOG(LogTemp,Display,TEXT("WLG_CABIN ready at %s"),*Frame.GetLocation().ToString());
    }

    bool BuildAt(UWorld* World, const FTransform& Pose)
    {
        auto* Cabin=LoadObject<UStaticMesh>(nullptr,TEXT("/Game/WLG_Story/Props/Cabin/SM_WLG_Cabin/StaticMeshes/SM_WLG_Cabin.SM_WLG_Cabin"));
        auto* Mesh=LoadObject<USkeletalMesh>(nullptr,TEXT("/Game/WLG_Story/Cast/Juice/SK_WLG_Juice/SkeletalMeshes/SK_WLG_Juice.SK_WLG_Juice"));
        auto* Panel=LoadObject<UStaticMesh>(nullptr,TEXT("/Game/WLG_Story/Props/CabinDoor/SM_WLG_CabinDoor/StaticMeshes/SM_WLG_CabinDoor.SM_WLG_CabinDoor"));
        if (!World || !Cabin || !Mesh || !Panel) return false;
#if WITH_EDITOR
        TArray<UTexture*> Images;
        for (const TCHAR* Name : {TEXT("T_Cabin_Timber"),TEXT("T_Loft_Grain"),TEXT("T_Cabin_Floor"),
                                  TEXT("T_Cabin_Oak"),TEXT("T_Cabin_Walnut")})
        {
            const FString Path=FString::Printf(TEXT("/Game/WLG_Story/Props/Cabin/SM_WLG_Cabin/Textures/%s.%s"),Name,Name);
            if (auto* Image=LoadObject<UTexture2D>(nullptr,*Path)) Images.Add(Image);
        }
        FTextureCompilingManager::Get().FinishCompilation(Images);
#endif
        FActorSpawnParameters Params;
        Params.ObjectFlags|=RF_Transient;
        AActor* A=World->SpawnActor<AActor>(Params);
        if (!A) return false;
        Set=A;
        A->Tags.Add(TEXT("WLG_LogCabin"));
        auto* Root=NewObject<USceneComponent>(A,NAME_None,RF_Transient);
        A->SetRootComponent(Root);
        Root->SetMobility(EComponentMobility::Movable);
        Frame=Pose;
        Root->SetWorldTransform(Frame);
        Root->RegisterComponent();
        auto* Shell=Part<UStaticMeshComponent>();
        Shell->SetStaticMesh(Cabin);
        Shell->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Shell->SetGenerateOverlapEvents(false);
        Shell->SetCanEverAffectNavigation(false);
        Shell->RegisterComponent();

        // Continuous porch, flush sill, 150 x 214 cm clear opening.
        Block({0,0,-11},{854,710,22});
        Block({504,0,-11},{168,548,22});
        Block({610,0,-16},{44,248,16});
        Block({654,0,-20},{44,260,8});
        Block({-420,0,144},{28,738,288});
        Block({420,0,251},{28,150,74});
        Block({0,0,344},{868,738,112});
        for (double S : {-1.,1.})
        {
            Block({0,S*355,144},{868,28,288});
            Block({420,S*215,144},{28,280,288});
            Block({504,S*248,107},{157,24,214});
        }
        Front.Build(A,Cabin);
        // Stove, screened WC, shelves, bench, skis. Keep the runner flat.
        Block({-320,182.5,118},{168,281,236});
        auto* Leaf=Part<UStaticMeshComponent>();
        Leaf->SetStaticMesh(Panel);
        Leaf->SetRelativeLocation({-228.,201.6,0.});
        Leaf->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Leaf->SetGenerateOverlapEvents(false);
        Leaf->RegisterComponent();
        auto* Stop=NewObject<UBoxComponent>(A,NAME_None,RF_Transient);
        Stop->SetupAttachment(Leaf);
        Stop->SetMobility(EComponentMobility::Movable);
        Stop->SetRelativeLocation({-3.,-70.2,106.});
        Stop->SetBoxExtent({4.5,70.5,103.5});
        Stop->SetGenerateOverlapEvents(false);
        Stop->SetCollisionProfileName(TEXT("BlockAll"));
        Stop->SetCanEverAffectNavigation(false);
        Stop->RegisterComponent();
        Block({-336,-110,65},{96,106,130});
        Block({-376,-258,94},{55,136,188});
        Block({44,-302,47},{206,73,94});
        Block({-96,-292,29},{55,55,58});
        Block({345,272,95},{109,125,190});
        Block({94,316,37},{136,48,74});

        const FLinearColor Gold(1.f,.51f,.215f);
        const FLinearColor Frost(.38f,.58f,1.f);
        // Keep the shadow-casting light just below the pendant's iron base.
        Lamp({101,0,201},30,530,Gold,true);
        for (double S : {-1.,1.})
        {
            Lamp({545,S*193,223},13,390,Gold);
            Lamp({4,S*308,172},10,410,Frost);
        }
        Lamp({-218,54,199},6,310,Gold);
        Fire.Build(A,Lamp({-310,-110,69},8,206,{1.f,.28f,.062f}));
        Lamp({-96,-292,73},5,235,Gold);
        Lamp({91,310,85.4},4,195,Gold);
        Lamp({-323,119,164},3,175,Gold);
        Lamp({-123,60,175},6,270,{1.f,.78f,.58f});

        auto* C=Part<UPoseableMeshComponent>();
        C->SetSkinnedAssetAndUpdate(Mesh);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetGenerateOverlapEvents(false);
        C->SetCanEverAffectNavigation(false);
        C->SetRelativeLocationAndRotation({-313,255,0},FRotator(0.,-110.,0.));
        C->RegisterComponent();
        Scene.Init(Frame,Leaf,C,Mesh);
        Computer.Build(A,Cabin);
        return true;
    }

    // Park parallel to the facade. The rider's hip is 5.94 cm aft of the
    // sled pivot and the last step lands at (653,0) on the bottom tread.
    bool SledStop(FTransform& Out) const
    {
        if (!Set.IsValid()) return false;
        Out=FTransform(FRotator(0.,Frame.Rotator().Yaw+90.,0.),
                       Frame.TransformPosition({773.,-14.06,-22.}),FVector(1.32));
        return true;
    }

    bool Inside(const FVector& Position) const
    {
        if (!Set.IsValid()) return false;
        const FVector P=Frame.InverseTransformPosition(Position);
        return FMath::Abs(P.X)<420. && FMath::Abs(P.Y)<355. && P.Z>=-5. && P.Z<420.;
    }

    bool Visiting(const FVector& Position) const
    {
        if (!Set.IsValid()) return false;
        const FVector P=Frame.InverseTransformPosition(Position);
        return P.X>=-500. && P.X<=790. && FMath::Abs(P.Y)<425. && P.Z>=-70. && P.Z<430.;
    }

    const FTransform* RoomFrame() const { return Set.IsValid() ? &Frame : nullptr; }
    bool Ready() const { return Set.IsValid(); }
    const FWLGKnock& Action() const { return Scene.State(); }
    const FTransform* HandleGrip() const { return Scene.HandleGrip(); }
    FVector Porch() const { return Frame.TransformPosition({589.,0.,120.}); }
    bool Draw(UCanvas* Canvas) const { return Scene.Draw(Canvas) || Front.Draw(Canvas); }
    void Tick(APlayerController* PC,APawn* Pawn,float Dt,bool Free,bool Down,bool Pressed,
              bool FrontFree=false,bool FrontEdge=false)
    {
        if (Pawn) Fire.Tick(Dt,Pawn->GetActorLocation());
        const bool Used=Front.Tick(Frame,PC,Pawn,Dt,FrontFree,FrontEdge);
        if (Ready() || Scene.State().Playing())
            Scene.Tick(PC,Pawn,Dt,Free && !Used,Down && !Used,Pressed && !Used);
    }
};
