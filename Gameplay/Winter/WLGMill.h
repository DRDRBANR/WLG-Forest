#pragma once

#include "WLGEntrySet.h"
#include "WLGFieldHUD.h"
#include "WLGPickScene.h"
#include "WLGFoley.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"

// Runtime replacement for the one-piece, completely solid mill in the shared
// Dusk level. All positions are relative to its base; local +X faces the road.
class FWLGMill
{
    enum class EStep { Away, Locked, Sliding, Accessible, Taken };
    EStep Step=EStep::Away;
    FWLGPickScene Pick;
    FTransform Base=FTransform::Identity;
    TWeakObjectPtr<AActor> Old, Hall, Grille, Padlock, Load;
    TWeakObjectPtr<UBoxComponent> Barrier;
    TArray<TWeakObjectPtr<AActor>> Loose;
    double Age=0.;
    bool Prompt=false, Held=false, Hidden=false, Collision=false, Entered=false;
    bool HasPicks=false, AwaitingPicks=false, VisitedCabin=false, InsideCabin=false;

    static UStaticMesh* Mesh(const TCHAR* Part)
    {
        const FString Name=FString(TEXT("StoryMill"))+Part;
        return LoadObject<UStaticMesh>(nullptr,*FString::Printf(
            TEXT("/Game/WLG_Story/Forest/%s/%s/StaticMeshes/%s.%s"),*Name,*Name,*Name,*Name));
    }

    FTransform At(double X,double Y,double Z, double Tilt=0.) const
    {
        return FTransform(FRotator(0.,0.,Tilt),FVector(X,Y,Z))*Base;
    }

    void Light(FVector Local, float Power, float Range)
    {
        auto* C=NewObject<UPointLightComponent>(Hall.Get());
        C->SetMobility(EComponentMobility::Movable);
        C->SetupAttachment(Hall->GetRootComponent());
        C->SetRelativeLocation(Local);
        C->SetLightColor(FLinearColor(1.f,.48f,.19f));
        C->SetIntensityUnits(ELightUnits::Candelas);
        C->SetIntensity(Power);
        C->SetAttenuationRadius(Range);
        C->SetCastShadows(false);
        C->SetSourceRadius(15.f);
        C->RegisterComponent();
    }

    void Slide(float Dt)
    {
        Age+=Dt;
        const double Drop=FMath::Clamp(Age/.47,0.,1.);
        const double Travel=FMath::SmoothStep(.24,1.34,Age);
        Padlock->SetActorTransform(At(286.+9.*Drop,-73.+16.*Drop,110.-94.*Drop*Drop,87.*Drop));
        Grille->SetActorTransform(At(273.,183.*Travel,0.));
        if (Travel>=1.)
        {
            Barrier->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Step=EStep::Accessible;
            UE_LOG(LogTemp,Display,TEXT("WLG_MILL grille open"));
        }
    }

public:
    void Reset()
    {
        Pick.Reset();
        for (auto Actor : {Hall,Grille,Padlock,Load})
            if (Actor.IsValid() && !Actor->GetWorld()->bIsTearingDown) Actor->Destroy();
        if (Old.IsValid() && !Old->GetWorld()->bIsTearingDown)
        {
            Old->SetActorHiddenInGame(Hidden);
            Old->SetActorEnableCollision(Collision);
            for (auto Actor : Loose)
                if (Actor.IsValid()) Actor->SetActorHiddenInGame(false);
        }
        *this=FWLGMill{};
    }

    void Bind(UWorld* World)
    {
        for (TActorIterator<AActor> It(World); It; ++It)
        {
            const auto* C=It->FindComponentByClass<UStaticMeshComponent>();
            if (!C || !C->GetStaticMesh()) continue;
            const FName Id=C->GetStaticMesh()->GetFName();
            if (Id==TEXT("SM_WalkableMill")) Old=*It;
            if (!It->IsHidden() && (It->ActorHasTag(TEXT("WLG_Escape")) ||
                (It->ActorHasTag(TEXT("WLG_Raid")) && (Id==TEXT("SM_WLG_Log") || Id==TEXT("SM_WLG_Orange")))))
                Loose.Add(*It);
        }
        if (!Old.IsValid()) { UE_LOG(LogTemp,Error,TEXT("WLG_MILL missing anchor")); return; }
        Base=Old->GetActorTransform();
        Hidden=Old->IsHidden();
        Collision=Old->GetActorEnableCollision();
        auto* Shell=Mesh(TEXT("Hall"));
        auto* Gate=Mesh(TEXT("Grille"));
        auto* LockMesh=Mesh(TEXT("Lock"));
        auto* Timber=Mesh(TEXT("Logs"));
        if (!Shell || !Gate || !LockMesh || !Timber)
        {
            UE_LOG(LogTemp,Error,TEXT("WLG_MILL missing assets, reinstall Story"));
            return;
        }
        Hall=WLGEntrySet::Spawn(World,Shell,Base);
        Grille=WLGEntrySet::Spawn(World,Gate,At(273.,0.,0.));
        Padlock=WLGEntrySet::Spawn(World,LockMesh,At(286.,-73.,110.));
        Load=WLGEntrySet::Spawn(World,Timber,At(183.,0.,67.));
        if (!Hall.IsValid() || !Grille.IsValid() || !Padlock.IsValid() || !Load.IsValid())
        {
            Reset();
            return;
        }
        Old->SetActorEnableCollision(false);
        Old->SetActorHiddenInGame(true);
        for (auto Actor : Loose) if (Actor.IsValid()) Actor->SetActorHiddenInGame(true);
        Hall->Tags.Add(TEXT("WLG_OpenMill"));
        Hall->GetRootComponent()->ComponentTags.Add(TEXT("WLG_MillFloor"));
        Hall->FindComponentByClass<UStaticMeshComponent>()->SetCollisionProfileName(TEXT("BlockAll"));
        // Keep a single stationary blocker until the leaf is fully clear.
        // Moving the collider with the grille could push a player into the wall.
        auto* Box=NewObject<UBoxComponent>(Hall.Get());
        Box->SetupAttachment(Hall->GetRootComponent());
        Box->SetRelativeLocation({273.,0.,132.});
        Box->SetBoxExtent({5.,84.,119.});
        Box->SetCollisionProfileName(TEXT("BlockAll"));
        Box->RegisterComponent();
        Barrier=Box;
        Light({376.,0.,378.},48.f,586.f);
        Light({-220.,0.,378.},24.f,524.f);
        for (double Side : {-243.,243.}) Light({760.,Side,376.},23.f,497.f);
        UE_LOG(LogTemp,Display,TEXT("WLG_MILL ready at %s"),*Base.GetLocation().ToString());
    }

    const FTransform* RoomFrame() const { return Hall.IsValid() ? &Base : nullptr; }
    bool Required() const { return Hall.IsValid() && Step!=EStep::Taken; }
    bool Caption() const { return Pick.Caption(); }
    bool Picking() const { return Pick.Active() || Step==EStep::Sliding; }
    bool Opened() const { return Step==EStep::Accessible; }
    FVector Yard() const { return At(800.,0.,0.).GetLocation(); }
    FVector Timber() const { return Load.IsValid() ? Load->GetActorLocation() : At(183.,0.,67.).GetLocation(); }

    void Lift(double Seconds)
    {
        if (!Opened() && Step!=EStep::Taken) return;
        Step=EStep::Taken;
        Age=Seconds;
        Prompt=false;
    }
    void SetPicks(bool CabinReady, bool Received, bool AtCabin, bool Inside)
    {
        // A missing cabin must not make a standalone mill map unwinnable.
        // The cutscene owns the pickup. There is no separate equip action.
        HasPicks=Received;
        AwaitingPicks=CabinReady && !Received;
        VisitedCabin|=AtCabin || Inside;
        InsideCabin=Inside;
    }

    bool NeedsPicks() const
    {
        return AwaitingPicks && (VisitedCabin || Step!=EStep::Away);
    }

    FWLGMillTask Task() const
    {
        using S=FWLGMillTask::EStage;
        if (NeedsPicks()) return {S::Cabin,InsideCabin ? 1 : 0,false};
        if (Step==EStep::Away && !HasPicks) return {};
        if (Step==EStep::Taken && Age>=3.) return {S::Escape,1,HasPicks};
        const int Checks=Step==EStep::Taken ? 7 : Step==EStep::Accessible ? 3 : Entered ? 1 : 0;
        return {S::Barn,Checks,HasPicks};
    }

    bool Objective(FVector& Point) const
    {
        if (!Required() || Step==EStep::Away || NeedsPicks()) return false;
        Point=Step==EStep::Accessible ? At(212.,0.,103.).GetLocation() : At(312.,-73.,137.).GetLocation();
        return true;
    }

    void Draw(UCanvas* Canvas) const
    {
        if (Picking()) { Pick.Draw(Canvas); return; }
        if (!Prompt) return;
        const TCHAR* Hint=NeedsPicks() ? TEXT("Отмычки у Джуса. Постучи в дверь туалета в его доме") :
            TEXT("[ E ]   Взломать замок");
        WLGStream::Text(Canvas, Hint,
                        {Canvas->SizeX*.5,Canvas->SizeY*.79},Canvas->SizeY*.034,Canvas->SizeX*.83,WLGStream::Snow,true,true);
    }

    void Tick(APlayerController* PC, APawn* Pawn, float Dt, bool Free)
    {
        const bool Down=PC->IsInputKeyDown(EKeys::E);
        const bool Pressed=!Held && (Down || PC->WasInputKeyJustPressed(EKeys::E));
        Held=Down;
        Prompt=false;
        if (!Required() || !Load.IsValid()) return;
        const FVector Here=Base.InverseTransformPosition(Pawn->GetActorLocation());
        if (Step==EStep::Sliding)
        {
            Pick.Tick(PC,Pawn,Dt,false,false,false,Padlock.Get());
            // Even a long stall must leave the shot time to release input.
            Slide(FMath::Min(Dt,FWLGMillLock::MaxStep));
            return;
        }
        if (Step==EStep::Away && Free && Here.Y>=-1160. && FMath::Abs(Here.Z)<480.)
            Step=EStep::Locked;
        if (Step==EStep::Away) return;
        if (Free && !NeedsPicks() && Here.X>0. && Here.X<704. && FMath::Abs(Here.Y)<435. && FMath::Abs(Here.Z)<290.)
            Entered=true;
        const FVector Target(286.,-73.,110.);
        const FVector D=Here-Target;
        if (Free && D.X>0. && D.SizeSquared()<195.*195. && FMath::Abs(D.Y)<125. &&
            Here.X>275.)
        {
            FVector Eye;
            FRotator Look;
            PC->GetPlayerViewPoint(Eye,Look);
            const FVector Aim=(Base.TransformPosition(Target)-Eye).GetSafeNormal();
            Prompt=FVector::DotProduct(Aim,Look.Vector())>.68;
        }
        const bool Open=Pick.Tick(PC,Pawn,Dt,Prompt && !NeedsPicks() && Pressed,Pressed,Down,Padlock.Get());
        if (Open)
        {
            Age=0.;
            Step=EStep::Sliding;
            Prompt=false;
        }
    }

    // The standalone blizzard command starts beyond the mill. Use the same
    // bundle and rack as a normal pickup instead of duplicating the prop.
    void PreviewCargo()
    {
        if (!Load.IsValid() || Step==EStep::Taken) return;
        Step=EStep::Taken;
        Prompt=false;
        Age=3.;
    }

    void FollowSled(float Dt, const USceneComponent* Sled)
    {
        if (Step!=EStep::Taken || !Load.IsValid()) return;
        Age+=Dt;
        const bool HiddenBed=!Sled || !Sled->IsVisible();
        if (Load->IsHidden()!=HiddenBed) Load->SetActorHiddenInGame(HiddenBed);
        if (HiddenBed) return;
        // FT95's rear rack spans X=-77..-32 cm. Its boards end at Z=43,
        // and the empty passenger socket sits at 44.4. Keep both lower
        // billets above that bed, clear of the seat and the rear player.
        const FTransform Goal=FTransform(FQuat::Identity,FVector(-54.5,0.,45.1),FVector(.56))*Sled->GetComponentTransform();
        // Clear the bars on the centreline before turning towards the parked
        // sled. A straight flight can cut through the left half of the barn.
        const FTransform Mouth=At(722.,0.,183.);
        FTransform Pose;
        if (Age<.91)
        {
            const double T=FMath::SmoothStep(0.,.91,Age);
            Pose.Blend(At(183.,0.,67.),Mouth,T);
            Pose.AddToTranslation(FVector(0.,0.,4.*T*(1.-T)*76.));
        }
        else
        {
            const double T=FMath::SmoothStep(.91,1.72,Age);
            Pose.Blend(Mouth,Goal,T);
            Pose.AddToTranslation(FVector(0.,0.,4.*T*(1.-T)*67.));
        }
        Load->SetActorTransform(Pose);
    }
};
