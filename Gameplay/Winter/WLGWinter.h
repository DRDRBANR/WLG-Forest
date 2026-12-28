#pragma once

#include "WLGFootprints.h"
#include "WLGWeather.h"
#include "WLGEntrance.h"
#include "Components/CapsuleComponent.h"
#include "Debug/DebugDrawService.h"
#include "Engine/AssetManager.h"
#include "Engine/Canvas.h"
#include "Engine/StreamableManager.h"
#include "Engine/Engine.h"
#include "InputCoreTypes.h"
#include "LevelSequenceActor.h"
#include "LevelSequencePlayer.h"

static TAutoConsoleVariable<int32> CWLGWeatherMode(TEXT("wlg.Snow.Mode"), -1,
    TEXT("-1 story, 0 dry, 1 snowfall, 2 whiteout. Override is visual only."));
static TAutoConsoleVariable<int32> CWLGStoryCuts(TEXT("wlg.Story.Cuts"), 1,
    TEXT("Enable automatic sequence playback. 0 keeps weather and radio active."));
static TAutoConsoleVariable<int32> CWLGStoryShot(TEXT("wlg.Story.Shot"), 0,
    TEXT("Preview the numbered LevelSequenceActor once, independent of mission state."));
static TAutoConsoleVariable<int32> CWLGStoryStorm(TEXT("wlg.Story.Blizzard"), 0,
    TEXT("1: start the lost-in-the-storm mission in L_Story."));

// Only lives during a local walk. Nothing is spawned in the map editor.
// Cues are ordinary LevelSequenceActors. Their transform is the trigger center,
// while the camera transforms and cuts live in the sequence itself.
class FWLGWinter
{
    struct FCue
    {
        TWeakObjectPtr<ALevelSequenceActor> Actor;
        FString Id, Event;
        int32 Index = 0;
        double Radius = 400.;
        bool Fired = false;
    };
    enum class EPhase { Walk, Whiteout, Radio, Merged };
    TArray<FCue> Cues;
    TWeakObjectPtr<UWorld> Scene;
    TWeakObjectPtr<ULevelSequencePlayer> Playing;
    TWeakObjectPtr<APlayerController> Viewer;
    FDelegateHandle DrawHandle;
    FString Current;
    TSharedPtr<FStreamableHandle> OutdoorMaterials;
    FWLGWeather Weather;
    FWLGFootprints Prints;
    FWLGEntrance Entrance;
    EPhase Phase = EPhase::Walk;
    float Time = 0.f, Storm = 0.f, Snow = 0.f;
    bool Loop = false, Preview = false, Released = false;
    FVector LostOrigin = FVector::ZeroVector;

    void Reset()
    {
        if (DrawHandle.IsValid()) UDebugDrawService::Unregister(DrawHandle);
        DrawHandle.Reset();
        Entrance.Reset();
        Weather.Reset();
        Prints.Reset();
        OutdoorMaterials.Reset();
        Cues.Reset();
        Scene.Reset();
        Playing.Reset();
        Viewer.Reset();
        Current.Reset();
        Phase = EPhase::Walk;
        Time = Storm = Snow = 0.f;
        Loop = Preview = Released = false;
    }

    void Bind(UWorld* World, APlayerController* PC)
    {
        Reset();
        Scene = World;
        Viewer = PC;
        // The first outdoor frame already has to populate new shadow pages.
        // Stream the snowfall and footprint materials during the indoor sequence
        // and retain the handle across garbage collection until this Play ends.
        OutdoorMaterials = UAssetManager::GetStreamableManager().RequestAsyncLoad(
            TArray<FSoftObjectPath>{
                FSoftObjectPath(TEXT("/Game/WLG_Story/Materials/M_WLGSnowfall.M_WLGSnowfall")),
                FSoftObjectPath(TEXT("/Game/WLG_Story/Tracks/M_WLG_Boot.M_WLG_Boot"))
            });
        Entrance.Bind(World, PC, CWLGStoryCuts.GetValueOnGameThread() != 0);
        DrawHandle = UDebugDrawService::Register(TEXT("Game"),
            FDebugDrawDelegate::CreateRaw(this, &FWLGWinter::Draw));
        for (TActorIterator<ALevelSequenceActor> It(World); It; ++It)
        {
            if (!It->ActorHasTag(TEXT("WLG_Cut"))) continue;
            FCue Cue;
            Cue.Actor = *It;
            Cue.Id = It->GetName();
            for (const FName& Tag : It->Tags)
            {
                FString K, V;
                if (!Tag.ToString().Split(TEXT("="), &K, &V)) continue;
                if (K == TEXT("WLG_ID")) Cue.Id = V;
                if (K == TEXT("WLG_Index")) Cue.Index = FCString::Atoi(*V);
                if (K == TEXT("WLG_Event")) Cue.Event = V;
                if (K == TEXT("WLG_Radius")) Cue.Radius = FMath::Clamp(FCString::Atod(*V), 20., 5000.);
            }
            Cues.Add(MoveTemp(Cue));
        }
        Cues.Sort([](const FCue& A, const FCue& B) { return A.Index < B.Index; });
        UE_LOG(LogTemp, Display, TEXT("WLG_STORY cues=%d"), Cues.Num());
    }

    void Draw(UCanvas* Canvas, APlayerController* PC)
    {
        if (!Canvas || !Viewer.IsValid() || (PC && Viewer.Get() != PC) ||
            !GEngine || Preview) return;
        if (Phase != EPhase::Radio)
        {
            if (!Busy()) Entrance.Draw(Canvas);
            return;
        }
        const FString Message = Time < 6.f ? TEXT("Ира по рации   •   Опять один кооп проходишь?") : TEXT("[ E ]   Объединить чаты");
        const double W = Canvas->SizeX, H = Canvas->SizeY;
        WLGStream::Text(Canvas,Message,{W*.5,H*.8},H*.036,W*.9,WLGStream::Snow,true,true);
    }

    FCue* Event(const FString& Name)
    {
        return Cues.FindByPredicate([&](const FCue& C) { return C.Event == Name; });
    }

    bool Busy() const
    {
        const auto* Player = Playing.Get();
        return Player && (Player->IsPlaying() || Player->IsPaused());
    }

    void Play(FCue* Cue, bool Test = false)
    {
        if (!Cue || !Cue->Actor.IsValid() || Busy()) return;
        if (!Test)
        {
            if (Cue->Fired) return;
            Cue->Fired = true;
            if (!CWLGStoryCuts.GetValueOnGameThread()) return;
        }
        if (auto* Player = Cue->Actor->GetSequencePlayer())
        {
            Playing = Player;
            Current = Cue->Id;
            Preview = Test;
            if (Current == TEXT("Dryer") && Test) Entrance.PreviewRack(true);
            if (Current == TEXT("Finale")) Entrance.ShowCat(true);
            Player->Play();
            UE_LOG(LogTemp, Display, TEXT("WLG_CUT %s preview=%d"), *Current, int32(Test));
        }
    }

    // Rejoin a known walkable patch while visibility is still one metre.
    // Always use the current collision surface, even after moving a trigger.
    static void Place(APlayerController* PC, APawn* Pawn, FVector Anchor, double Yaw)
    {
        ACharacter* Walker = Cast<ACharacter>(Pawn);
        if (!Walker) return;
        FHitResult Floor;
        FCollisionQueryParams Params(SCENE_QUERY_STAT(WLGStorySnow), false, Pawn);
        const FVector Vertical(0.,0.,300.);
        if (!Pawn->GetWorld()->LineTraceSingleByChannel(Floor, Anchor+Vertical, Anchor-Vertical,
            ECC_Visibility, Params) || Floor.ImpactNormal.Z < .71 ||
            !Floor.GetComponent() || !Floor.GetComponent()->ComponentHasTag(TEXT("WLG_SnowGround"))) return;
        const FVector P = Floor.ImpactPoint + FVector(0.,0.,Walker->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()+4.);
        const FRotator R(0.,Yaw,0.);
        if (Pawn->TeleportTo(P,R))
        {
            Walker->GetCharacterMovement()->StopMovementImmediately();
            PC->SetControlRotation(R);
        }
    }

    void BeginStorm(APawn* Pawn)
    {
        Entrance.Skip();
        for (TActorIterator<AActor> It(Pawn->GetWorld()); It; ++It)
            if (It->ActorHasTag(TEXT("WLG_Merge"))) It->SetActorHiddenInGame(true);
        Phase = EPhase::Whiteout;
        Time = 0.f;
        Loop = Released = false;
        LostOrigin = Pawn->GetActorLocation();
        for (auto& Cue : Cues)
            if (Cue.Event == TEXT("storm") || Cue.Event == TEXT("loop") ||
                Cue.Event == TEXT("call") || Cue.Event == TEXT("merge")) Cue.Fired = false;
        Play(Event(TEXT("storm")));
        UE_LOG(LogTemp, Display, TEXT("WLG_STORM entered"));
    }

    void Story(UWorld* World, APlayerController* PC, APawn* Pawn, float Dt)
    {
        if (!Busy() && !Current.IsEmpty())
        {
            const FString Next = TEXT("after:") + Current;
            if (Preview && Current == TEXT("Dryer")) Entrance.PreviewRack(false);
            if (Preview && Current == TEXT("Finale")) Entrance.ShowCat(false);
            Current.Reset();
            Playing.Reset();
            if (!Preview) Play(Event(Next));
            Preview = false;
        }
        if (!Busy() && !Entrance.UsingCamera() && CWLGStoryShot.GetValueOnGameThread() > 0)
        {
            const int32 Index = CWLGStoryShot.GetValueOnGameThread();
            CWLGStoryShot->Set(0, ECVF_SetByConsole);
            Play(Cues.FindByPredicate([Index](const FCue& C) { return C.Index == Index; }), true);
            return;
        }
        if (Preview) return;
        if (!Busy() && CWLGStoryStorm.GetValueOnGameThread() == 1)
        {
            CWLGStoryStorm->Set(0, ECVF_SetByConsole);
            BeginStorm(Pawn);
        }
        Time += Dt;
        if (Phase == EPhase::Whiteout)
        {
            // Let the player take a few steps before crossing their own trail.
            // No directional objective. The clock runs even when standing still.
            if (!Loop && Time >= 10.f && !Busy())
            {
                Loop = true;
                Play(Event(TEXT("loop")));
                Place(PC, Pawn, LostOrigin, PC->GetControlRotation().Yaw + 180.);
            }
            if (Time >= 21.f && !Busy())
            {
                Phase = EPhase::Radio;
                Time = 0.f;
                FCue* Call = Event(TEXT("call"));
                if (Call && Call->Actor.IsValid())
                {
                    const FRotator Facing = Call->Actor->GetActorRotation();
                    Place(PC, Pawn, Call->Actor->GetActorLocation(), Facing.Yaw);
                    PC->SetControlRotation(Facing);
                }
                Play(Call);
            }
            return;
        }
        if (Phase == EPhase::Radio)
        {
            const bool Down = PC->IsInputKeyDown(EKeys::E);
            if (Time >= 6.f && !Down) Released = true;
            if (Released && Down)
            {
                if (Busy()) Playing->Stop();
                Phase = EPhase::Merged;
                Entrance.RestoreHouse();
                Time = 0.f;
                for (TActorIterator<AActor> It(World); It; ++It)
                    if (It->ActorHasTag(TEXT("WLG_Merge"))) It->SetActorHiddenInGame(false);
                Play(Event(TEXT("merge")));
                UE_LOG(LogTemp, Display, TEXT("WLG_STORM merged"));
            }
            return;
        }
        if (Busy()) return;
        if (Phase == EPhase::Walk)
        {
            Entrance.Tick(PC,Pawn,Dt,CWLGStoryCuts.GetValueOnGameThread() != 0);
            if (Entrance.Active()) return;
        }
        for (FCue& Cue : Cues)
        {
            if (Cue.Fired || !Cue.Actor.IsValid() || Cue.Id == TEXT("Dryer")) continue;
            const bool Squall = Cue.Event == TEXT("storm") && Phase == EPhase::Walk;
            const bool Home = Cue.Event == TEXT("return") && Phase == EPhase::Merged;
            if (!Cue.Event.IsEmpty() && !Squall && !Home) continue;
            if (FVector::DistSquared2D(Pawn->GetActorLocation(), Cue.Actor->GetActorLocation()) >
                Cue.Radius*Cue.Radius) continue;
            if (Squall) BeginStorm(Pawn);
            else Play(&Cue);
            break;
        }
    }

    void Tick(UWorld* World, ELevelTick Type, float Dt)
    {
        if (!World || !World->IsGameWorld() || Type != LEVELTICK_All || Dt <= 0.f ||
            !World->HasBegunPlay() || World->GetNetMode() != NM_Standalone) return;
        APlayerController* PC = World->GetFirstPlayerController();
        APawn* Pawn = PC ? PC->GetPawn() : nullptr;
        if (!Pawn) return;
        if (Scene.Get() != World || PC != Viewer.Get())
        {
            if (!World->GetMapName().EndsWith(TEXT("L_Story"))) return;
            Bind(World, PC);
        }
        Story(World, PC, Pawn, Dt);
        Entrance.Present(PC,Pawn,Dt,!Busy() && !Preview);
        FVector Eye;
        FRotator Rotation;
        PC->GetPlayerViewPoint(Eye, Rotation);
        const int32 Mode = CWLGWeatherMode.GetValueOnGameThread();
        const bool Indoor = Eye.Z < -4500. || (Entrance.Inside() && !Preview);
        const bool White = Mode == 2 || (Mode < 0 && (Phase == EPhase::Whiteout || Phase == EPhase::Radio));
        // The first voice on the radio breaks the whiteout. Hold a little
        // contrast on the receiver until E. Manual mode 2 stays at full density.
        const float Goal = White ? ((Mode < 0 && Phase == EPhase::Radio) ? .78f : 1.f) : 0.f;
        Storm = FMath::FInterpConstantTo(Storm, Goal, Dt, Goal > Storm ? 1.f/7.f : 1.f/4.f);
        Snow = FMath::FInterpConstantTo(Snow, Mode == 0 ? 0.f : .78f, Dt, .6f);
        Weather.Tick(World, Pawn, Dt, Indoor ? 0.f : Snow, Indoor ? 0.f : Storm);
        if (!Entrance.Inside()) Prints.Tick(World, Pawn, Dt, Storm);
    }

    void Cleanup(UWorld* World, bool, bool)
    {
        if (Scene.Get(true) == World) Reset();
    }

    // Older maps serialize the whole laundry group as visible. Hide it in
    // the play world before the first viewport draw, even before possession.
    void PrepareView(const FActorsInitializedParams& Params)
    {
        UWorld* World = Params.World;
        if (!World || !World->IsGameWorld() || World->GetNetMode() != NM_Standalone ||
            !World->GetMapName().EndsWith(TEXT("L_Story"))) return;
        for (TActorIterator<AActor> It(World); It; ++It)
            if (It->ActorHasTag(TEXT("WLG_Dryer")) || It->ActorHasTag(TEXT("WLG_Threshold")) ||
                It->ActorHasTag(TEXT("WLG_Finale")))
                It->SetActorHiddenInGame(true);
    }
public:
    void Start()
    {
        FWorldDelegates::OnWorldInitializedActors.AddRaw(this, &FWLGWinter::PrepareView);
        FWorldDelegates::OnWorldPostActorTick.AddRaw(this, &FWLGWinter::Tick);
        FWorldDelegates::OnWorldCleanup.AddRaw(this, &FWLGWinter::Cleanup);
    }
    void Stop()
    {
        FWorldDelegates::OnWorldInitializedActors.RemoveAll(this);
        FWorldDelegates::OnWorldPostActorTick.RemoveAll(this);
        FWorldDelegates::OnWorldCleanup.RemoveAll(this);
        Reset();
    }
};
