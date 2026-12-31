#pragma once

#include "WLGRecordings.h"
#include "WLGFootprints.h"
#include "WLGWalkView.h"
#include "WLGIceHole.h"
#include "WLGContact.h"
#include "WLGWeather.h"
#include "WLGWhiteout.h"
#include "WLGLastDoor.h"
#include "WLGSwarm.h"
#include "WLGEntrance.h"
#include "WLGCast.h"
#include "WLGCabin.h"
#include "WLGHuntScene.h"
#include "WLGFieldHUD.h"
#include "WLGMill.h"
#include "WLGRaid.h"
#include "WLGForestAudio.h"
#include "WLGStormWalk.h"
#include "WLGStormShot.h"
#include "WLGWaltz.h"
#include "WLGHomeFinale.h"
#include "WLGCursor.h"
#include "WLGMenu.h"
#include "WLGTrailShot.h"
#include "WLGSnowAngel.h"
#include "CanvasTypes.h"
#include "Math/ScaleMatrix.h"
#include "Components/CapsuleComponent.h"
#include "Debug/DebugDrawService.h"
#include "Engine/AssetManager.h"
#include "Engine/Canvas.h"
#include "Engine/StreamableManager.h"
#include "Engine/Engine.h"
#include "InputCoreTypes.h"
#include "LevelSequenceActor.h"
#include "LevelSequencePlayer.h"

static TAutoConsoleVariable<float> CWLGReturnMetres(TEXT("wlg.Swarm.ReturnMetres"), 9.f,
    TEXT("Fallback snow-edge margin in metres (minimum 3), in addition to the road midpoint. 0 disables both."));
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
    enum class EPhase { Walk, Whiteout, Rover, Link, Panorama, Merged, Opening, Crossing, Inside };
    TArray<FCue> Cues;
    FVector RidgeAnchor=FVector::ZeroVector;
    TWeakObjectPtr<UWorld> Scene;
    TWeakObjectPtr<ULevelSequencePlayer> Playing;
    TWeakObjectPtr<APlayerController> Viewer;
    FDelegateHandle DrawHandle;
    FString Current;
    TSharedPtr<FStreamableHandle> OutdoorMaterials;
    FWLGWeather Weather;
    FWLGSwarm Swarm;
    FWLGFootprints Prints;
    FWLGWalkView WalkView;
    FWLGCursor Cursor;
    FWLGMenu Menu;
    FWLGTrailShot Trail;
    FWLGSnowAngel Angel;
    bool SpaceHeld=false, SeatHeld=false, SkipLine=false;
    TWeakObjectPtr<AActor> Contacts;
    FWLGWhiteout Guides;
    FWLGFoley Reply;
    FWLGStormWalk Blizzard;
    FWLGStormShot Shot;
    FWLGWaltz Waltz;
    FWLGHomeFinale Finale;
    FWLGLastDoor LastDoor;
    FVector Threshold = FVector::ZeroVector;
    double DoorDistance = 0.;
    FWLGEntrance Entrance;
    FWLGCast CastMembers;
    FWLGCabin Cabin;
    FWLGHuntScene Hunt;
    FWLGFieldHUD Field;
    FWLGMill Mill;
    FWLGRaid Raid;
    FWLGForestAudio Forest;
    FWLGSwarmCarry Rescue;
    FWLGIceHole IceHole;
    TWeakObjectPtr<APawn> Passenger;
    double FarTime=0., Grace=0.;
    EPhase Phase = EPhase::Walk;
    float Time = 0.f, Storm = 0.f, Snow = 0.f;
    bool Preview = false, Released = false, NearDoor = false;

    void Reset()
    {
        if (DrawHandle.IsValid()) UDebugDrawService::Unregister(DrawHandle);
        DrawHandle.Reset();
        WLGRecordings::Reset();
        Menu.Reset();
        Cursor.Reset();
        Angel.Reset();
        Trail.End();
        Trail.Tried=Trail.Offered=SpaceHeld=SeatHeld=SkipLine=false;
        WalkView.Reset();
        if (auto* A=Contacts.Get(); A && A->GetWorld() && !A->GetWorld()->bIsTearingDown) A->Destroy();
        Contacts.Reset();
        Finale.Reset();
        Waltz.Reset();
        Shot.Reset();
        Blizzard.Reset();
        IceHole.Reset();
        Rescue.Release();
        Passenger.Reset();
        Field=FWLGFieldHUD{};
        Forest.Reset();
        Raid.Reset();
        Mill.Reset();
        FarTime=Grace=0.;
        Hunt.Reset();
        CastMembers.Reset();
        Cabin.Reset();
        Entrance.Reset();
        Swarm.Reset();
        Weather.Reset();
        Prints.Reset();
        OutdoorMaterials.Reset();
        Cues.Reset();
        RidgeAnchor=FVector::ZeroVector;
        Scene.Reset();
        Playing.Reset();
        Viewer.Reset();
        Current.Reset();
        Phase = EPhase::Walk;
        Time = Storm = Snow = 0.f;
        Preview = Released = NearDoor = false;
        Guides.Reset();
        Reply.Reset();
        LastDoor.Reset();
    }

    void Bind(UWorld* World, APlayerController* PC)
    {
        Reset();
        Scene = World;
        Viewer = PC;
        Cursor.Bind(World->GetGameViewport());
        Menu.Bind(PC);
        WLGRecordings::Index(World);
        // The first outdoor frame already has to populate new shadow pages.
        // Stream the snowfall and footprint materials during the indoor sequence
        // and retain the handle across garbage collection until this Play ends.
        OutdoorMaterials = UAssetManager::GetStreamableManager().RequestAsyncLoad(
            TArray<FSoftObjectPath>{
                FSoftObjectPath(TEXT("/Game/WLG_Story/Materials/M_WLGSnowfall.M_WLGSnowfall")),
                FSoftObjectPath(TEXT("/Game/WLG_Story/Tracks/M_WLG_Boot.M_WLG_Boot")),
                FSoftObjectPath(TEXT("/Game/WLG_Story/Materials/M_WLGSwarmGlow.M_WLGSwarmGlow")),
                FSoftObjectPath(TEXT("/Game/WLG_Story/Materials/M_WLGSwarmTrail.M_WLGSwarmTrail")),
                FSoftObjectPath(TEXT("/Game/WLG_Story/Materials/M_WLGStormGoldGlow.M_WLGStormGoldGlow")),
                FSoftObjectPath(TEXT("/Game/WLG_Story/Materials/M_WLGStormGoldTrail.M_WLGStormGoldTrail")),
                FSoftObjectPath(TEXT("/Game/WLG_Story/Materials/M_WLGStormVioletGlow.M_WLGStormVioletGlow")),
                FSoftObjectPath(TEXT("/Game/WLG_Story/Materials/M_WLGStormVioletTrail.M_WLGStormVioletTrail")),
                FSoftObjectPath(TEXT("/Engine/BasicShapes/Cylinder.Cylinder")),
                FSoftObjectPath(TEXT("/Engine/BasicShapes/Sphere.Sphere")),
                FSoftObjectPath(TEXT("/Game/WLG_Story/Props/EmberViolet/SM_WLG_EmberViolet/StaticMeshes/SM_WLG_EmberViolet.SM_WLG_EmberViolet")),
                FWLGSwarm::Chatter(TEXT("EmberGold")),
                FWLGSwarm::Chatter(TEXT("EmberGold"),TEXT("Tow")),
                FWLGSwarm::Chatter(TEXT("EmberGold"),TEXT("Hover")),
                FSoftObjectPath(FWLGSwarm::WillowPath()),
                FWLGSwarm::Chatter(TEXT("EmberGold"),TEXT("Guide")),
                FWLGSwarm::Chatter(TEXT("Ember1001")),
                FWLGSwarm::Chatter(TEXT("Ember1001"),TEXT("Hover")),
                FSoftObjectPath(TEXT("/Game/WLG_Story/Props/FT95_Frame/SM_WLG_FT95_Frame/StaticMeshes/SM_WLG_FT95_Frame.SM_WLG_FT95_Frame")),
                FSoftObjectPath(TEXT("/Game/WLG_Story/Props/FT95_Hare/SM_WLG_FT95_Hare/StaticMeshes/SM_WLG_FT95_Hare.SM_WLG_FT95_Hare")),
                FSoftObjectPath(TEXT("/Game/WLG_Story/Props/FT95_Key/SM_WLG_FT95_Key/StaticMeshes/SM_WLG_FT95_Key.SM_WLG_FT95_Key"))
            });
        Swarm.Prepare(World);
        Cabin.Bind(World);
        Mill.Bind(World);
        Forest.Bind();
        Shot.Music.Bind();
        Entrance.Bind(World, PC, CWLGStoryCuts.GetValueOnGameThread() != 0);
        Entrance.WarmHome();
        if (Entrance.Inside() || Menu.Title())
            if (auto* Loop=WLGRecordings::Play(World,TEXT("MX_Loft_Loop"),WLGSoundMix::Music,true))
                Loop->bIsUISound=Menu.Title();
        Contacts=WLGContact::Landscape(World);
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
            // Older maps retain the two retired studio shots and an apartment
            // camera. The last threshold now keeps the player's view in the loft.
            // Retain the sled route's fallback waypoint, without playing the alpha shot.
            if (Cue.Id==TEXT("SouthRidge")) { RidgeAnchor=It->GetActorLocation(); continue; }
            if (Cue.Id==TEXT("Cards") || Cue.Id==TEXT("Flipendo") || Cue.Id==TEXT("Finale")) continue;
            Cues.Add(MoveTemp(Cue));
        }
        Cues.Sort([](const FCue& A, const FCue& B) { return A.Index < B.Index; });
        UE_LOG(LogTemp, Display, TEXT("WLG_STORY cues=%d"), Cues.Num());
    }

    FIntPoint LastHUDSize=FIntPoint::ZeroValue;
    float LastHUDScale=0.f;

    void Draw(UCanvas* Canvas, APlayerController* PC)
    {
        if (!Canvas || !Canvas->Canvas || !Viewer.IsValid() || (PC && Viewer.Get() != PC) ||
            !GEngine) return;
        // DebugDraw supplies physical SizeX/Y, like GetMousePosition and
        // ProjectWorldLocationToScreen. Its FCanvas already scales by window
        // DPI. Cancel just that factor while painting the WLG overlays.
        FCanvas* Surface=Canvas->Canvas;
        const float DPI=Surface->GetDPIScale();
        if (!(DPI>0.f) || Canvas->SizeX<=0 || Canvas->SizeY<=0) return;
        if (DPI!=1.f) Surface->PushRelativeTransform(FScaleMatrix(FVector(1./DPI,1./DPI,1.)));
        const FIntPoint Size(Canvas->SizeX,Canvas->SizeY);
        if (Size!=LastHUDSize || LastHUDScale!=DPI)
        {
            LastHUDSize=Size;
            LastHUDScale=DPI;
            FIntPoint Input=FIntPoint::ZeroValue;
            Viewer->GetViewportSize(Input.X,Input.Y);
            const FVector4 Corner=Surface->GetFullTransform().TransformPosition(FVector(Size.X,Size.Y,0.));
            UE_LOG(LogTemp,Display,TEXT("WLG_UI canvas=%dx%d input=%dx%d dpi=%.3f corner=%.4f,%.4f"),
                   Size.X,Size.Y,Input.X,Input.Y,DPI,Corner.X,Corner.Y);
        }
        DrawPixels(Canvas);
        if (!Menu.Visible()) Entrance.RadioCheck.Draw(Canvas);
        if (!Menu.Visible() && Dialogue())
        {
            const WLGHuntPanel::FLayout L(Size.X,Size.Y);
            const bool Ranger=Hunt.Talking();
            const FVector2D Hint=Ranger ? FVector2D(L.X+652.*L.K,L.TalkY(Hunt.Progress())+30.*L.K) :
                                         FVector2D(63.*L.K,Size.Y-29.*L.K);
            if (Ranger) FWLGKeycap::DialogueSpace(Canvas,Hint,.69*L.K);
            else FWLGKeycap::Space(Canvas,Hint,.69*L.K);
            WLGStream::Text(Canvas,TEXT("Дальше"),Hint+FVector2D(47.*L.K,0.),
                            17.*L.K,74.*L.K,WLGStream::Snow,false);
        }
        Menu.DrawArrival(Canvas);
        if (DPI!=1.f) Surface->PopTransform();
    }

    bool Dialogue() const { return Entrance.RadioCheck.Speaking() || StoryDialogue(); }

    bool StoryDialogue() const
    {
        const auto& Quest=Hunt.Progress();
        return Trail.Line() || Field.Dryer.Left>0. || Field.Voice>0. ||
            Entrance.Progress().Line()!=FWLGPrologue::ELine::None ||
            Quest.Dialogue() ||
            Cabin.Action().Caption()>=0 || Mill.Caption() || Raid.Progress().Caption()>=0 ||
            Shot.Speaking() || Finale.Speaking();
    }

    FVector RangerPosition(APawn* Pawn,const FCue& Cue)
    {
        FTransform Seat;
        return CastMembers.RangerSeat(Pawn,Seat) ? Seat.GetLocation() : Cue.Actor->GetActorLocation();
    }
    bool RangerInReach(APlayerController* PC,APawn* Pawn,const FCue& Cue)
    {
        if (Cue.Fired || !Cue.Actor.IsValid() || PC->GetViewTarget()!=Pawn ||
            Entrance.Active() || Entrance.Kit().Open || Dialogue() || Hunt.Active() || Rescue.Holding() ||
            Trail.Offered || Trail.Active() || Preview || Busy()) return false;
        if (const auto* C=Cast<ACharacter>(Pawn); C && (!C->GetCharacterMovement() ||
            !C->GetCharacterMovement()->IsMovingOnGround())) return false;
        const FVector Here=Pawn->GetActorLocation();
        const FVector Delta=RangerPosition(Pawn,Cue)-Here;
        return Delta.SizeSquared2D()<=185.*185. && FMath::Abs(Delta.Z)<185. &&
               FVector::DistSquared2D(Here,Cue.Actor->GetActorLocation())<=Cue.Radius*Cue.Radius;
    }

    void GuideLight(UCanvas* Canvas)
    {
        auto* PC=Viewer.Get();
        APawn* Pawn=PC ? PC->GetPawn() : nullptr;
        if (!Pawn || PC->GetViewTarget()!=Pawn || Entrance.Kit().Open || Dialogue() || Rescue.Holding()) return;
        const double W=Canvas->SizeX,H=Canvas->SizeY,K=FMath::Min(W/1024.,H/720.);
        FVector Goal;
        const bool Radio=Entrance.PickupPoint(Goal);
        bool Lock=false;
        if (!Radio)
        {
            if (Field.Page==FWLGFieldHUD::EPage::Trail)
            {
                const FCue* Ranger=Cues.FindByPredicate([](const FCue& Item){return Item.Id==TEXT("Jaeger");});
                if (!Ranger || Ranger->Fired || !Ranger->Actor.IsValid() || Hunt.Active() || Hunt.Finished()) return;
                if (RangerInReach(PC,Pawn,*Ranger))
                {
                    WLGStream::Text(Canvas,TEXT("[ E ]   Поговорить с Егерем"),{W*.5,H*.91},22.*K,W*.52,WLGStream::Snow,true,true);
                    return;
                }
                if ((Field.Checks&3)!=3 || (Field.Checks&4)) return;
                Goal=RangerPosition(Pawn,*Ranger)+FVector(0.,0.,119.);
            }
            else if (Field.Page==FWLGFieldHUD::EPage::Mill)
            {
                if (!Mill.RoomFrame() || Field.Checks>1 || !Mill.Required() || Mill.NeedsPicks() ||
                    Cabin.Inside(Pawn->GetActorLocation())) return;
                Lock=Field.Checks==1;
                Goal=Lock ? Mill.LockPoint() : Mill.DoorPoint();
            }
            else return;
        }
        const FVector Delta=Goal-Pawn->GetActorLocation();
        const double D=Delta.Size2D();
        if (!Radio && D<(Lock ? 54. : 105.)) return;
        FVector2D P;
        if (!PC->ProjectWorldLocationToScreen(Goal,P,true))
        {
            const FVector Side=FRotationMatrix(PC->GetControlRotation()).GetUnitAxis(EAxis::Y);
            P={FVector::DotProduct(Delta,Side)<0. ? 0. : W,H*.5};
        }
        P.X=FMath::Clamp(P.X,W*.06,W*.94);
        P.Y=FMath::Clamp(P.Y,H*.11,H*.74);
        if (P.X<430.*K) P.Y=FMath::Max(P.Y,H*.27);
        const float A=Radio ? 1.f : float(Lock ? FMath::SmoothStep(54.,159.,D) : FMath::SmoothStep(105.,260.,D));
        WLGStream::Destination(Canvas,P,K,Radio || (Lock && D<170.) ? 0. : D,A);
    }

    void DrawPixels(UCanvas* Canvas)
    {
        if (Menu.Visible()) { Angel.Suppress(); Menu.Draw(Canvas); return; }
        if (Entrance.Inspecting()) { Entrance.Draw(Canvas); return; }
        if (Cabin.Computer.Draw(Canvas))
        {
            if (!Cabin.Computer.Active()) Field.Equipment(Canvas,Entrance.Kit());
            return;
        }
        if (Trail.Active()) { Trail.Draw(Canvas); return; }
        if (Preview) return;
        if (Angel.Draw(Canvas,Viewer.Get())) return;
        if (Raid.Active()) { Raid.Draw(Canvas); return; }
        if (Hunt.Riding()) return;
        WalkView.Draw(Canvas,Viewer.Get());
        if (Trail.Offered) Trail.Draw(Canvas);
        if (Phase==EPhase::Whiteout)
        {
            if (!Blizzard.Ending) FWLGFieldHUD::Single(Canvas,TEXT("Метель"),TEXT("Продолжай идти"),Time);
            FWLGStormWalk::Fade(Canvas,Blizzard.SnowVeil,false);
            return;
        }
        if (Phase==EPhase::Rover)
        {
            Shot.Draw(Canvas);
            FWLGStormWalk::Fade(Canvas,1.-Time/.91,false);
            return;
        }
        if (Phase==EPhase::Link)
        {
            Blizzard.Prompt(Canvas);
            FWLGFieldHUD::Single(Canvas,TEXT("Метель"),TEXT("Объединить чаты"),Time);
            return;
        }
        if (Phase==EPhase::Panorama) return;
        if (Phase==EPhase::Crossing) { FWLGStormWalk::Fade(Canvas,Time/1.14); return; }
        if (Phase==EPhase::Inside)
        {
            Finale.Draw(Canvas);
            FWLGStormWalk::Fade(Canvas,1.-(Time-.16)/1.16);
            return;
        }
        if (Rescue.Holding())
        {
            WLGStream::Text(Canvas,TEXT("Чатерсы   •   Денис, ты играть не умеешь!"),
                {Canvas->SizeX*.5,Canvas->SizeY*.88},Canvas->SizeY*.034,Canvas->SizeX*.85,WLGStream::Snow,true,true);
            return;
        }
        if (Mill.Picking()) { Mill.Draw(Canvas,Cursor); Field.Task(Canvas,false); return; }
        if (Phase==EPhase::Walk && !Busy() && Cabin.Draw(Canvas))
        {
            if (Cabin.Action().Prompt)
            {
                Field.Task(Canvas,Entrance.Kit().Open);
                Field.Equipment(Canvas,Entrance.Kit());
            }
            return;
        }
        if (Phase==EPhase::Opening)
        {
            if (Time>1.25f) FWLGFieldHUD::Single(Canvas,TEXT("Вместе домой"),TEXT("Войти в дом"),Time-1.25);
            return;
        }
        const bool Hunting=Phase==EPhase::Walk && !Entrance.Kit().Busy() && Hunt.Draw(Canvas);
        if (!Busy() && !Entrance.UsingCamera() && !Entrance.Welcoming() && !Hunt.Talking() && !Hunt.Presenting() &&
            !Hunt.Carrying())
        {
            const auto& Kit=Entrance.Kit();
            if (!Hunting && !Kit.Busy() && !Entrance.Progress().Hold())
            {
                Field.Task(Canvas,Kit.Open);
                if (Phase==EPhase::Walk) GuideLight(Canvas);
            }
            const auto Stage=Entrance.Progress().Beat;
            const bool OnFoot=Stage==FWLGPrologue::EBeat::Free;
            if (Phase==EPhase::Walk && (Kit.Busy() || (OnFoot && !StoryDialogue())))
                Field.Equipment(Canvas,Kit);
            if (!Hunting && Phase==EPhase::Walk && !Kit.Busy()) Mill.Draw(Canvas,Cursor);
        }
        if (Hunting || Entrance.Kit().Busy()) return;
        FString Message;
        if (Phase == EPhase::Merged && NearDoor)
            Message = TEXT("[ E ]   Открыть дверь");
        else
        {
            if (Phase == EPhase::Walk && !Busy())
            {
                if (Field.Dryer.Left>0. && !Entrance.Kit().Open)
                {
                    const double Width=Canvas->SizeX,Height=Canvas->SizeY;
                    WLGStream::Text(Canvas,TEXT("Ах, вот где она!"),{Width*.5,Height*.878},
                                    Height*.036,Width*.88,WLGStream::Snow,true,true);
                }
                else Entrance.Draw(Canvas);
            }
            return;
        }
        const double W = Canvas->SizeX, H = Canvas->SizeY;
        WLGStream::Text(Canvas,Message,{W*.5,H*.866},H*.036,W*.9,WLGStream::Snow,true,true);
    }

    FCue* Event(const FString& Name)
    {
        return Cues.FindByPredicate([&](const FCue& C) { return C.Event == Name; });
    }

    bool Busy() const
    {
        const auto* Player = Playing.Get();
        return Trail.Active() || (Player && (Player->IsPlaying() || Player->IsPaused()));
    }

    void Play(FCue* Cue, bool Test = false)
    {
        if (!Cue || !Cue->Actor.IsValid() || Busy() || Cue->Id==TEXT("StreamHouse")) return;
        if (!Test)
        {
            if (Cue->Fired) return;
            Cue->Fired = true;
        }
        // The meeting belongs to the walking camera, including cuts-off mode.
        if (Cue->Id == TEXT("Chatters"))
        {
            Entrance.Welcome(Test);
            return;
        }
        // The lake conversation owns the player's look, never the view target.
        // Leave the authored LS_Jaeger shot available to the preview command.
        if (!Test && (Cue->Id==TEXT("Jaeger") || !CWLGStoryCuts.GetValueOnGameThread())) return;
        if (Cue->Id==TEXT("Raid") || Cue->Id==TEXT("Dryer"))
        {
            auto* PC=Viewer.Get();
            if (!PC || !PC->GetPawn()) return;
            if (Cue->Id==TEXT("Dryer"))
                Trail.Begin(PC,PC->GetPawn(),FWLGTrailShot::EKind::Dryer,FTransform(FWLGForestStops::Rack()));
            else if (const auto* Room=Mill.RoomFrame())
                Trail.Begin(PC,PC->GetPawn(),FWLGTrailShot::EKind::Mill,*Room);
            return;
        }
        if (auto* Player = Cue->Actor->GetSequencePlayer())
        {
            Playing = Player;
            Current = Cue->Id;
            Preview = Test;
            Player->Play();
            UE_LOG(LogTemp, Display, TEXT("WLG_CUT %s preview=%d"), *Current, int32(Test));
        }
    }

    void BeginStorm(APawn* Pawn)
    {
        if (Phase != EPhase::Walk) return;
        FCue* Exit = Event(TEXT("door"));
        if (!Exit || !Exit->Actor.IsValid()) return;
        Forest.Reset();
        Hunt.Reset();
        Entrance.Skip();
        Threshold = LastDoor.Prepare(Pawn->GetWorld(),Exit->Actor->GetActorLocation());
        const auto* Lost=Cues.FindByPredicate([](const FCue& C){ return C.Id==TEXT("Lost"); });
        Blizzard.Begin(Pawn,Lost && Lost->Actor.IsValid() ?
            Lost->Actor->GetActorLocation() : Threshold-FVector(4000.,0.,0.));
        // Retire the stationary radio vignette. Denis carries the new one.
        for (TActorIterator<AActor> It(Pawn->GetWorld()); It; ++It)
            if (It->ActorHasTag(TEXT("WLG_Radio")))
            {
                It->SetActorHiddenInGame(true);
                It->SetActorEnableCollision(false);
            }
        Entrance.Kit().Net=Entrance.Kit().Radio=false;
        Entrance.Kit().AutoNet=Entrance.Kit().AutoRadio=0.;
        Phase = EPhase::Whiteout;
        Time = 0.f;
        NearDoor = Released = false;
        UE_LOG(LogTemp, Display, TEXT("WLG_STORM guiding at %s"),*Pawn->GetActorLocation().ToString());
    }

    void FinishWalk(UWorld* World, APlayerController* PC, APawn* Pawn, float Dt)
    {
        const bool Cuts=CWLGStoryCuts.GetValueOnGameThread()!=0;
        if (Phase==EPhase::Inside)
        {
            auto& Wood=Finale.Firewood();
            Wood.Bind(Mill.Bundle());
            Entrance.TickHome(Dt,Time,Wood.Fuel());
            if (Time>=4.86f && Time-Dt<4.86f) Reply.Portal(World);
            Finale.Tick(PC,Pawn,Dt,Cuts,Entrance.CatAtHome());
            if (Finale.Finished()) Menu.AfterCredits(PC);
            return;
        }
        // After the reunion the wind stays far behind the melody.
        Blizzard.Air(World,Dt,Phase!=EPhase::Crossing);
        if (Phase==EPhase::Merged || Phase==EPhase::Opening) Blizzard.Trail(Pawn,Dt,Threshold,Reply);
        if (Phase==EPhase::Whiteout)
        {
            const bool Arrived=Blizzard.Walk(PC,Pawn,Dt);
            Shot.Music.Walk(World,Dt,Blizzard.Progress.Walking,Blizzard.Ending,Blizzard.SnowVeil,Cuts);
            if (!Arrived) return;
            // Build during the opaque gust so the reveal has no loading cut.
            if (Entrance.PrepareHome(World)) Finale.Prepare(PC,Pawn);
            Phase=EPhase::Rover;
            Time=0.f;
        }
        if (Phase==EPhase::Rover)
        {
            if (!Shot.Tick(PC,Pawn,Dt,Cuts)) return;
            Blizzard.Arm(PC);
            Phase=EPhase::Link;
            Time=0.f;
            UE_LOG(LogTemp,Display,TEXT("WLG_STORM QTE ready"));
            return;
        }
        if (Phase==EPhase::Link)
        {
            if (!Blizzard.Join(PC,Dt)) return;
            Blizzard.Reunite(World);
            Waltz.TakeHelpers(Blizzard.Helpers);
            Phase=EPhase::Panorama;
            Reply.StormBell(World,WLGFoleyDSP::EStormBell::Join);
            Time=0.f;
            UE_LOG(LogTemp, Display, TEXT("WLG_STORM joined"));
        }
        if (Phase==EPhase::Panorama &&
            ((Time>=3.75f && Time-Dt<3.75f) || (Time>=8.f && Time-Dt<8.f)))
            Reply.StormBell(World,Time>=8.f ? WLGFoleyDSP::EStormBell::Trail : WLGFoleyDSP::EStormBell::Sweep);
        const FVector Delta=Threshold-Pawn->GetActorLocation();
        const double Before=LastDoor.Age();
        const bool Visible=LastDoor.Reveal(World,Phase==EPhase::Merged || Phase==EPhase::Opening,Delta,Dt);
        const double Magic=LastDoor.Age();
        if (Before<0. && Magic>=0.) Reply.StormBell(World,WLGFoleyDSP::EStormBell::Door);
        if (Before<FWLGLastDoor::Flash && Magic>=FWLGLastDoor::Flash) Reply.Glass(World,.65f);
        if (Waltz.Tick(PC,Pawn,Threshold,Dt,Cuts,Magic)) return;
        if (Phase==EPhase::Panorama)
        {
            Blizzard.Previous=Pawn->GetActorLocation();
            Phase=EPhase::Merged;
            Time=0.f;
            UE_LOG(LogTemp,Display,TEXT("WLG_STORM trail open"));
        }
        if (Phase==EPhase::Crossing)
        {
            if (Time<1.14f) return;
            // Keep the frame white through the level change. If the set is
            // unavailable, release the player at the still-open door.
            Blizzard.Unlock();
            Phase=EPhase::Opening;
            Time=1.3f;
            if (!Entrance.ReturnHome(PC,Pawn)) return;
            Waltz.Reset();
            LastDoor.Reset();
            Phase=EPhase::Inside;
            Time=Storm=0.f;
            Finale.Tick(PC,Pawn,Dt,Cuts,Entrance.CatAtHome());
            UE_LOG(LogTemp, Display, TEXT("WLG_STORM returned to loft"));
            return;
        }
        NearDoor = Visible && Delta.SizeSquared2D() < 235.*235. && FMath::Abs(Delta.Z)<205.;
        const bool Down = PC->IsInputKeyDown(EKeys::E) || PC->WasInputKeyJustPressed(EKeys::E);
        if (!Down) Released = true;
        if (Phase == EPhase::Merged && NearDoor && Released && Down)
        {
            UE_LOG(LogTemp,Display,TEXT("WLG_STORM door opening"));
            Reply.Portal(World);
            DoorDistance = Delta.X;
            Phase = EPhase::Opening;
            Time = 0.f;
        }
        if (Phase != EPhase::Opening) return;
        LastDoor.Open(Time);
        Entrance.Glimpse(PC,Threshold,Time,Dt);
        // A closed door stops the capsule about 45 cm before the threshold.
        // Wait for a step through the opening, including a fast frame straddling it.
        const bool Crossing = FMath::Abs(Delta.X)<=14. || DoorDistance*Delta.X<0.;
        DoorDistance = Delta.X;
        if (Time<1.17f || !NearDoor || !Crossing || FMath::Abs(Delta.Y)>43.) return;
        Blizzard.Lock(PC);
        for (auto& Air:Blizzard.Breath) Air.FadeWind();
        Phase=EPhase::Crossing;
        Time=0.f;
        UE_LOG(LogTemp,Display,TEXT("WLG_STORM crossing"));
    }

    void Story(UWorld* World, APlayerController* PC, APawn* Pawn, float Dt, bool Interact)
    {
        if (Trail.Active()) return;
        // The live gift is part of the conversation. Only a separate
        // rehearsal pauses story time until the hand animation is done.
        if ((Entrance.Welcoming() && Entrance.Progress().Beat!=FWLGPrologue::EBeat::Meeting)
            || Rescue.Holding() || Entrance.Kit().Busy()) return;
        if (!Busy() && !Current.IsEmpty())
        {
            const FString Next = TEXT("after:") + Current;
            Current.Reset();
            Playing.Reset();
            if (!Preview) Play(Event(Next));
            Preview = false;
        }
        if (Hunt.Interrupted(Pawn))
        {
            Hunt.Reset();
            for (auto& Cue : Cues)
                if (Cue.Id==TEXT("Jaeger")) Cue.Fired = false;
        }
        if (Phase==EPhase::Walk && !Hunt.Active() && !Busy() && !Entrance.UsingCamera() && CWLGStoryShot.GetValueOnGameThread() > 0)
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
            if (Phase==EPhase::Whiteout) Mill.PreviewCargo();
        }
        Time += Dt;
        if (Phase != EPhase::Walk)
        {
            FinishWalk(World,PC,Pawn,Dt);
            return;
        }
        // Only a real conversation continues into the hunt.
        if (Hunt.Active() || Hunt.Finished())
        {
            const bool PlayingHunt = Hunt.Active();
            const bool WasCarrying = Hunt.Carrying();
            const bool OnBoard=Hunt.Riding();
            const auto Before=Hunt.Progress().Step;
            Hunt.Tick(PC,Pawn,Busy(),Dt,Swarm.RoadSpline(),CWLGStoryCuts.GetValueOnGameThread()!=0,Entrance.Kit());
            const auto After=Hunt.Progress().Step;
            if (Before!=After)
            {
                using H=FWLGHunt::EStep;
                if (After==H::Gift) Entrance.RangerGift();
                if ((After==H::Question || After==H::Invite) && !WLGRecordings::Bank().Speech.IsValid()) Reply.Chime(World);
                if (After==H::Practice) Entrance.Kit().AutoNet=6.;
                if (After==H::Listen) Entrance.Kit().AutoNet=0.;
            }
            if (!OnBoard && Hunt.Riding()) Reply.Chime(World);
            if (!WasCarrying && Hunt.Carrying()) Reply.Chime(World);
            if (PlayingHunt && Hunt.Finished())
            {
                auto* SledCue=Cues.FindByPredicate([](const FCue& C){ return C.Id==TEXT("Sleds"); });
                if (Hunt.Descended())
                {
                    if (SledCue) SledCue->Fired=true;
                    // We passed the ridge in the sled. Do not send the guides
                    // back up the hill or start a second camera on the steps.
                    if (Hunt.AtCabin())
                        for (auto& Cue : Cues)
                            if (Cue.Id==TEXT("StreamHouse")) Cue.Fired=true;
                    Grace=2.5;
                }
                else Play(SledCue);
                return;
            }
            if (Hunt.Active()) return;
        }
        if (Busy()) return;
        if (Phase == EPhase::Walk)
        {
            const bool InPrologue = Entrance.Active();
            Entrance.Tick(PC,Pawn,Dt);
            Menu.InspectingItem=Entrance.Inspecting();
            if (Entrance.Active()) return;
            if (InPrologue)
            {
                // The swarm has already delivered the mittens after the greeting.
                if (auto* Meeting = Cues.FindByPredicate([](const FCue& C) { return C.Id==TEXT("Chatters"); }))
                    Meeting->Fired = true;
                return;
            }
        }
        for (FCue& Cue : Cues)
        {
            if (Cue.Fired || !Cue.Actor.IsValid() || Cue.Id==TEXT("Dryer") || Cue.Id==TEXT("Jar") ||
                Cue.Id==TEXT("Chatters") || (Cue.Id==TEXT("Sleds") && !Hunt.Finished())) continue;
            if (Cue.Id==TEXT("Raid"))
            {
                if (!Mill.AtThreshold() || Entrance.Kit().Open || PC->GetViewTarget()!=Pawn) continue;
                Play(&Cue);
                break;
            }
            // A route marker only. Visitors can enter, leave or pass by.
            if (Cue.Id==TEXT("StreamHouse"))
            {
                const FVector P=Pawn->GetActorLocation();
                Cue.Fired=Cabin.Visiting(P) ||
                    FVector::DistSquared2D(P,Cue.Actor->GetActorLocation())<=Cue.Radius*Cue.Radius;
                continue;
            }
            const bool Squall = Cue.Event == TEXT("storm");
            if (Mill.Required() && (Squall || Cue.Id==TEXT("Escape"))) continue;
            if (!Cue.Event.IsEmpty() && !Squall) continue;
            const FVector Offset = Pawn->GetActorLocation()-Cue.Actor->GetActorLocation();
            if (Squall ? (Offset.X < -Cue.Radius || FMath::Abs(Offset.Y)>1800.) :
                Offset.SizeSquared2D()>Cue.Radius*Cue.Radius) continue;
            if (Cue.Id==TEXT("Jaeger") && (!Interact || !RangerInReach(PC,Pawn,Cue))) continue;
            if (Squall) BeginStorm(Pawn);
            else
            {
                Play(&Cue);
                if (Cue.Id==TEXT("Jaeger"))
                {
                    const FCue* Sleds = Cues.FindByPredicate([](const FCue& C) { return C.Id==TEXT("Sleds"); });
                    if (Sleds && Sleds->Actor.IsValid() && !Sleds->Fired)
                    {
                        FTransform Seat;
                        FTransform Stop;
                        Hunt.Begin(PC,Pawn,Cue.Actor->GetActorLocation(),Sleds->Actor->GetActorLocation(),
                                   CastMembers.RangerSeat(Pawn,Seat) ? &Seat : nullptr,
                                   RidgeAnchor,
                                   Cabin.SledStop(Stop) ? &Stop : nullptr);
                    }
                }
            }
            break;
        }
    }

    void UpdateSwarm(APawn* Pawn, float Dt, int32 WeatherMode)
    {
        const bool Indoors=Phase==EPhase::Walk && !Raid.Active() && !Entrance.Inside() &&
            !Entrance.Kit().Busy() && Cabin.Inside(Pawn->GetActorLocation());
        if (!Indoors) Swarm.LeaveCabin();
        if (Raid.Active()) return;
        // One travelling rig carries the mill load through both sides of
        // the portal. The waltzing pairs are free to lead the way.
        if (Phase!=EPhase::Walk)
        {
            const bool ReturningHome=Phase==EPhase::Merged;
            Field.Tick(Entrance.Progress(),Entrance.Kit(),Dt,!ReturningHome,ReturningHome,NearDoor,false,false);
            if (Phase==EPhase::Inside)
            {
                Guides.Enter(Pawn,Dt,Finale.RoomTime(),Finale.FireTime(),Finale.Firewood().Space());
                Swarm.Home(Pawn,Dt,Time,Finale.FireTime());
            }
            else Swarm.Storm(Pawn,Dt,Phase==EPhase::Rover && Time==0.f);
            return;
        }
        if (Entrance.Inside())
        {
            Field.Tick(Entrance.Progress(),Entrance.Kit(),Dt,false,false,false,false,false);
            return;
        }
        // Keep the tow team parked. Give the free escorts a separate,
        // inexpensive flight loop outdoors, even during a long visit.
        if (Cabin.Visiting(Pawn->GetActorLocation()))
        {
            Grace=2.5;
            FarTime=0.;
            if (Indoors)
            {
                const auto& Visit=Cabin.Action();
                const auto* Voice=WLGRecordings::Bank().Speech.Get();
                Swarm.AtWindows(Viewer.Get(),Cabin.RoomFrame(),Dt,
                    Dialogue() || Busy() || Preview || Visit.Tapping() || Visit.Playing() ||
                    Visit.Pending || Visit.Prompt || Entrance.Kit().Open || (Voice && Voice->IsPlaying()));
                Field.Tick(Entrance.Progress(),Entrance.Kit(),Dt,false,false,false,Hunt.Finished(),false,Mill.Task());
                return;
            }
        }
        const bool Lost = WeatherMode == 2 || Current == TEXT("Blizzard") || Current == TEXT("Lost") || Current == TEXT("Radio");

        const FVector Walk=Pawn->GetActorLocation();
        const double RackDistance=FVector::DistSquared2D(Walk,FWLGForestStops::Rack());
        if (!Entrance.Active() && !Preview)
        {
            Field.HasClimbed |= Walk.X>=-10700. || Walk.Y>=-3300.;
            Field.PassedRack |= Walk.Y>=-1770. || FWLGDryerCue::Near(RackDistance);
        }
        const bool CanNoticeRack=!Entrance.Active() && !Entrance.Welcoming() && !Preview &&
            !Busy() && !Lost && !Hunt.Active() && !Rescue.Holding() && !Mill.Picking() &&
            !Entrance.Kit().Open && !Entrance.Kit().Busy();
        if (Field.Dryer.Tick(Dt,RackDistance,CanNoticeRack))
        {
            if (auto* PC=Viewer.Get(); PC && CWLGStoryCuts.GetValueOnGameThread())
                Trail.Begin(PC,Pawn,FWLGTrailShot::EKind::Dryer,FTransform(FWLGForestStops::Rack()));
            const bool Voiced=WLGRecordings::Play(Pawn->GetWorld(),TEXT("VO_12b"),WLGSoundMix::Voice)!=nullptr;
            UE_LOG(LogTemp,Display,TEXT("WLG_DRYER speaker=Denis line=VO_12b voiced=%d"),int32(Voiced));
        }
        FName Hint = NAME_None;
        FVector Goal = FVector::ZeroVector;
        if (!Lost && !Busy() && !Preview && !Hunt.Talking())
        {
            if (!Hunt.Progress().Lesson() && Hunt.Objective(Goal))
            {
                Hint = FName(TEXT("Hunt"));
            }
            else if (Mill.NeedsPicks() && Cabin.Ready() && Phase==EPhase::Walk)
            {
                Hint=TEXT("StreamHouse");
                Goal=Cabin.Porch();
            }
            else if (Mill.Objective(Goal))
            {
                Hint = TEXT("MillLock");
            }
            else if (!Entrance.Active() && !Hunt.Active() && !Field.PassedRack && RackDistance<1400.*1400.)
            {
                Hint = TEXT("Dryer");
                Goal = FWLGForestStops::Rack();
            }
            else if (!Entrance.Active() && !Hunt.Active())
            {
                for (const FCue& Cue : Cues)
                {
                    if (Cue.Fired || !Cue.Actor.IsValid()) continue;
                    if ((!Cue.Event.IsEmpty() && Cue.Event!=TEXT("storm")) ||
                        Cue.Id==TEXT("Dryer") || Cue.Id==TEXT("Chatters") || Cue.Id==TEXT("Jar")) continue;
                    Hint = FName(*Cue.Id);
                    Goal = Cue.Actor->GetActorLocation() + FVector(0.,0.,127.);
                    break;
                }
            }
        }
        auto& Kit=Entrance.Kit();
        const bool Returning=Rescue.Holding();
        const bool Roam=!Entrance.Active() && !Preview && !Busy() && (!Hunt.Active() || Hunt.Progress().CanCatch()) &&
            !Mill.Picking() &&
            !Returning && !Lost && !Entrance.Welcoming();
        if (Kit.Busy() || Returning || Mill.Picking()) Hint=NAME_None;
        Swarm.SeatFrame=Trail.Seated() ? &Trail.Cart() : nullptr;
        Swarm.Tug=Trail.Effort();
        Swarm.Tick(Pawn, Dt, Lost, false, Hint, Goal, Entrance.Progress(),
                   Entrance.SwarmReply() || Hunt.Carrying() || Returning,
                   Roam && !Kit.Busy(), Hunt.Parking(Current==TEXT("Sleds")),
                   Hunt.Carrying() || Returning, Returning, Roam && Kit.ShowNet(), Hunt.Descent(), Hunt.Progress(), !Kit.HandledRed);
        if (Kit.Busy() && (!Roam || Kit.Done()))
        {
            Swarm.ResolveNet(Pawn,Kit,Roam);
            Entrance.MarkCatch(nullptr);
            Entrance.Decision(nullptr,false);
        }
        else if (Roam && !Kit.Busy() && Kit.Swing<=.50)
        {
            Swarm.TryNet(Pawn,Kit,Entrance.NetPose());
            if (Kit.Busy())
            {
                Entrance.MarkCatch(Pawn);
                Reply.Chime(Pawn->GetWorld());
            }
        }
        if (Field.Tick(Entrance.Progress(),Kit,Dt,Lost,false,false,Hunt.Finished(),Roam,Mill.Task()) &&
            !WLGRecordings::Say(Pawn->GetWorld(),(Kit.Red ? 25 : 33)+Field.Line))
            Reply.Chime(Pawn->GetWorld());
        Grace=FMath::Max(0.,Grace-Dt);
        const double Limit=CWLGReturnMetres.GetValueOnGameThread();
        const bool Border=!Returning && !Preview && Swarm.AtEdge(Pawn,Limit);
        const bool Hunting=Hunt.Active() && !Hunt.Talking() && !Hunt.Presenting() && !Hunt.Carrying() && !Hunt.Riding();
        if (Border && (Roam || Hunting) && !Busy() && Grace<=0. && !Kit.Busy()) FarTime+=FMath::Min(.1f,Dt);
        else FarTime=0.;
        if (FarTime>=.6 && Viewer.IsValid())
        {
            Passenger=Pawn;
            FarTime=0.;
            Rescue.Begin(Viewer.Get(),Pawn,Swarm.Cart(),true);
            WLGRecordings::Say(Pawn->GetWorld(),43);
            Reply.Chime(Pawn->GetWorld());
            UE_LOG(LogTemp,Display,TEXT("WLG_RESCUE start location=%s edgeMargin=%.1fm"),*Walk.ToString(),Limit);
        }
    }

    void Tick(UWorld* World, ELevelTick Type, float Dt)
    {
        if (!World || !World->IsGameWorld() || Type != LEVELTICK_All || Dt <= 0.f ||
            !World->HasBegunPlay() || World->GetNetMode() != NM_Standalone) return;
        APlayerController* PC = World->GetFirstPlayerController();
        APawn* Pawn = PC ? PC->GetPawn() : nullptr;
        if (!Pawn) { if (Scene.Get()==World) { Cabin.Computer.Stop(); Angel.Reset(); Forest.Pause(); } return; }
        if (Scene.Get() != World || PC != Viewer.Get())
        {
            if (!World->GetMapName().EndsWith(TEXT("L_Story"))) return;
            Bind(World, PC);
        }
        WLGRecordings::Tick(Menu.Visible() && !Menu.Title());
        Finale.Pause(Menu.Visible());
        Entrance.RadioCheck.Sample(PC->IsInputKeyDown(EKeys::RightMouseButton) ||
                                   PC->WasInputKeyJustPressed(EKeys::RightMouseButton));
        if (Menu.Visible()) return;
        const bool Space=PC->IsInputKeyDown(EKeys::SpaceBar) || PC->WasInputKeyJustPressed(EKeys::SpaceBar);
        const bool Use=PC->IsInputKeyDown(EKeys::E) || PC->WasInputKeyJustPressed(EKeys::E);
        // Run the cabinet before any story edge, including the skip key.
        const auto& Visit=Cabin.Action();
        const bool CabinFree=Phase==EPhase::Walk &&
            !Visit.Tapping() && !Visit.Playing() && !Visit.Pending && !Visit.Prompt &&
            !Busy() && !Preview && !Hunt.Active() && !Rescue.Holding() &&
            !Raid.Active() && !Mill.Picking() && !Mill.Opened() &&
            !Entrance.Active() && !Entrance.UsingCamera() && !Entrance.Welcoming() &&
            !Entrance.Kit().Busy() && !Entrance.Kit().Open && !Entrance.Kit().Pending &&
            Entrance.Kit().Swing>=.75 && !Dialogue();
        const bool ComputerFree=CabinFree && Cabin.Inside(Pawn->GetActorLocation());
        if (Cabin.Computer.Tick(PC,Pawn,Dt,ComputerFree))
        {
            if (ComputerFree) Swarm.AtWindows(PC,Cabin.RoomFrame(),Dt,true);
            SeatHeld=Use;
            SpaceHeld=Space;
            SkipLine=WLGRecordings::Bank().Advance=false;
            WalkView.Tick(PC,Pawn,Dt,false,false,false,false);
            return;
        }
        SkipLine=Space && !SpaceHeld && Dialogue();
        SpaceHeld=Space;
        const bool SkipCheck=SkipLine && Entrance.RadioCheck.Speaking() && !StoryDialogue();
        WLGRecordings::Bank().Advance=SkipLine && !SkipCheck;
        if (SkipLine)
        {
            WLGRecordings::StopSpeech();
            if (Field.Dryer.Left>0.) Field.Dryer.Left=0.;
            if (Entrance.Kit().Busy()) { Field.Voice=0.; Field.Next=0.; }
            UE_LOG(LogTemp,Display,TEXT("WLG_DIALOG advance"));
        }
        Trail.Tick(PC,Pawn,Dt,SkipLine);
        const auto* Bed=Swarm.CargoBed();
        Trail.Offered=!Trail.Tried && !Entrance.Active() && Phase==EPhase::Walk && Bed &&
            !Entrance.Welcoming() && !Entrance.Kit().Busy() && !Entrance.Kit().Open &&
            !Field.PassedRack && Field.Dryer.Left<=0. && !Hunt.Active() && !Hunt.Finished() &&
            !Rescue.Holding() && !Busy() && !Raid.Active() && !Mill.Picking() &&
            PC->GetViewTarget()==Pawn && Pawn->GetVelocity().Z<1. && Pawn->GetVelocity().Z> -1. &&
            FVector::DistSquared2D(Bed->GetComponentLocation(),Pawn->GetActorLocation())<245.*245. &&
            FMath::Abs(Bed->GetComponentLocation().Z-Pawn->GetActorLocation().Z)<170.;
        const bool FrontEdge=Use && !SeatHeld && !Trail.Offered;
        const bool SnowFree=Phase==EPhase::Walk && !Preview && !Busy() && !Dialogue() &&
            !SkipLine && !Trail.Offered && !Entrance.Active() && !Entrance.UsingCamera() &&
            !Entrance.Welcoming() && !Entrance.Kit().Busy() && !Entrance.Kit().Open &&
            !Entrance.Kit().Pending && !Entrance.Kit().Inspect && Entrance.Kit().Swing>=.75 &&
            !Hunt.Active() && !Hunt.Finished() && !Hunt.Riding() && !Rescue.Holding() &&
            !Cabin.Action().Tapping() && !Cabin.Action().Playing() && !Mill.Picking() &&
            !Mill.Opened() && !Raid.Active() && !Finale.Playing() && !CWLGPreviewManny.GetValueOnGameThread() &&
            CWLGStoryStorm.GetValueOnGameThread()!=1 && CWLGStoryShot.GetValueOnGameThread()<=0;
        if (Angel.Tick(PC,Pawn,Dt,SnowFree,Space,Use))
        {
            SeatHeld=Use;
            Reply.Tick(Dt);
            Entrance.Present(PC,Pawn,Dt,false);
            Angel.Pose();
            WalkView.Tick(PC,Pawn,Dt,false,true,false,false);
            Weather.Tick(World,Pawn,Dt,Snow,Storm);
            Prints.Tick(World,Pawn,Dt,Storm);
            UpdateSwarm(Pawn,Dt,CWLGWeatherMode.GetValueOnGameThread());
            return;
        }
        if (Trail.Offered && Use && !SeatHeld)
            Trail.Begin(PC,Pawn,FWLGTrailShot::EKind::Seat,Swarm.Cart());
        SeatHeld=Use;
        // Free movement includes the poster, net lesson and first call.
        // Story() pauses quest timers for the entire lift back to shore.
        const auto Step=Hunt.Progress().Step;
        const bool Explore=!Hunt.Active() || Step==FWLGHunt::S::Search || Step==FWLGHunt::S::Follow ||
            Step==FWLGHunt::S::Lead || Step==FWLGHunt::S::Bait || Step==FWLGHunt::S::Practice ||
            Step==FWLGHunt::S::Listen || Step==FWLGHunt::S::Chase;
        const bool IceFree=Explore && Phase==EPhase::Walk && Grace<=0. && !Rescue.Holding() &&
            !Preview && !Busy() && !Dialogue() && !SkipLine && !Trail.Offered && !Trail.Active() &&
            !Entrance.Active() && !Entrance.Inside() && !Entrance.UsingCamera() && !Entrance.Welcoming() &&
            !Entrance.Kit().Busy() && !Entrance.Kit().Open && !Visit.Tapping() && !Visit.Playing() &&
            !Mill.Picking() && !Raid.Active() && !Finale.Playing() &&
            !PC->IsMoveInputIgnored() && PC->GetViewTarget()==Pawn &&
            !CWLGPreviewManny.GetValueOnGameThread() && CWLGStoryStorm.GetValueOnGameThread()!=1 &&
            CWLGStoryShot.GetValueOnGameThread()<=0 && CWLGWeatherMode.GetValueOnGameThread()!=2;
        if (IceFree && Rescue.BeginIce(PC,Pawn))
        {
            Passenger=Pawn;
            FarTime=0.;
            Reply.LakeSplit(World);
            WLGRecordings::Say(World,43);
            UE_LOG(LogTemp,Display,TEXT("WLG_RESCUE ice location=%s step=%d"),*Rescue.IcePoint().ToString(),int32(Step));
        }
        if (Rescue.Holding())
        {
            const bool Same=Passenger.Get()==Pawn;
            if (!Same || Rescue.Tick(Dt))
            {
                const bool Arrived=Same && (!Rescue.InIce() || Rescue.ReachedBank());
                Rescue.Release(Same);
                Passenger.Reset();
                Grace=2.5;
                if (Arrived)
                {
                    UE_LOG(LogTemp,Display,TEXT("WLG_RESCUE landed location=%s"),*Pawn->GetActorLocation().ToString());
                }
                else
                {
                    UE_LOG(LogTemp,Warning,TEXT("WLG_RESCUE interrupted location=%s"),*Pawn->GetActorLocation().ToString());
                }
            }
        }
        Reply.Tick(Dt);
        const bool CanKnock=!Raid.Active() && Phase==EPhase::Walk && !Entrance.Active() && !Busy() && !Preview &&
            !Hunt.Active() && !Hunt.Riding() && !Rescue.Holding() && !Entrance.Kit().Busy() &&
            !Entrance.Kit().Open && Entrance.Kit().Swing>=.75 && !Mill.Picking() &&
            PC->GetViewTarget()==Pawn;
        Cabin.Tick(PC,Pawn,Dt,CanKnock,PC->IsInputKeyDown(EKeys::E),PC->WasInputKeyJustPressed(EKeys::E),
                   CanKnock && CabinFree && !Trail.Active() && !Trail.Offered,FrontEdge);
        const FVector Position=Pawn->GetActorLocation();
        Mill.SetPicks(Cabin.Ready(),Visit.Given,Hunt.AtCabin() || Cabin.Visiting(Position),Cabin.Inside(Position));
        if (Phase==EPhase::Walk && !Raid.Active() && !Visit.Playing())
            Mill.Tick(PC,Pawn,Dt,!Entrance.Active() && !Busy() && !Preview && !Hunt.Active() &&
                      !Rescue.Holding() && !Entrance.Kit().Busy() && !Entrance.Kit().Open);
        if (Phase==EPhase::Walk && (Raid.Active() || Mill.Opened()))
        {
            if (Raid.Tick(PC,Pawn,Dt,Mill,Swarm)) BeginStorm(Pawn);
        }
        else if (!Visit.Playing() && !Visit.Tapping() && !Mill.Picking()) Story(World, PC, Pawn, Dt,FrontEdge && CabinFree);
        CastMembers.Tick(PC,Pawn,Current,Busy() || Entrance.UsingCamera() || Hunt.Talking(),Dt,
                         Hunt.Talking(),Hunt.Speaking());
        const bool Linking=Phase==EPhase::Link && Blizzard.Progress.Broken<.24;
        if (Linking) Entrance.Kit().AutoRadio=.24;
        Entrance.Kit().Lowered=(!Linking && Phase!=EPhase::Walk) || Hunt.LowerTools() || Visit.Tapping() || Visit.Playing();
        const auto& Lesson=Hunt.Progress();
        Entrance.Kit().BlockSwing=Hunt.Active() && !Lesson.CanCatch();
        if (Lesson.Step==FWLGHunt::S::Bait && !Entrance.Kit().Busy()) Entrance.Kit().AutoNet=.8;
        Entrance.Knock(Visit.Raise(),Visit.Contact());
        Entrance.Present(PC,Pawn,Dt,!Raid.Active() && !Finale.Playing() && !Mill.Picking() && !Busy() && !Preview && !Hunt.Talking() && !Hunt.Presenting() && !Hunt.Carrying() &&
                         !Rescue.Holding() && !Hunt.Riding(), Trail.Seated() ? &Trail.Pose :
                         Hunt.Riding() ? &Hunt.Descent()->Run : nullptr, Raid.Active(),
                         Phase==EPhase::Walk && !StoryDialogue(),SkipCheck);
        Entrance.TakePicks(Cabin.HandleGrip(),Visit.Grasp(),Dt);
        if (Phase==EPhase::Rover) Shot.Pose();
        FVector Eye;
        FRotator Rotation;
        PC->GetPlayerViewPoint(Eye, Rotation);
        Forest.Tick(World,Dt,Phase==EPhase::Walk && !Entrance.Inside() && !Preview,
                    Pawn->GetActorLocation(),Eye,Cabin.RoomFrame(),Mill.RoomFrame(),Raid.Progress());
        const int32 Mode = CWLGWeatherMode.GetValueOnGameThread();
        const bool Indoor = Eye.Z < -4500. || Cabin.Inside(Eye) || (Entrance.Inside() && !Preview);
        const bool OnFoot=(Phase==EPhase::Walk || Phase==EPhase::Whiteout ||
            Phase==EPhase::Merged || Phase==EPhase::Opening || Phase==EPhase::Inside) &&
            !Preview && !Busy() && !Raid.Active() && !Finale.Playing() && !Visit.Playing() &&
            !Visit.Tapping() && !Mill.Picking() && !Entrance.UsingCamera() && !Entrance.Welcoming() &&
            !Hunt.Riding() && !Hunt.Talking() && !Hunt.Presenting() && !Hunt.Carrying() && !Rescue.Holding() &&
            !Entrance.Kit().Busy() && !Entrance.Kit().Open;
        WalkView.Tick(PC,Pawn,Dt,OnFoot,!Indoor,Phase==EPhase::Walk || Phase==EPhase::Inside,!SkipLine && !Dialogue());
        Rescue.DipEye();
        IceHole.Tick(World,Rescue.InIce(),Rescue.IcePoint(),Rescue.IceAge());
        const bool InStorm=Phase>=EPhase::Whiteout && Phase<EPhase::Inside;
        float Goal=InStorm ? Blizzard.Density() : 0.f;
        if (Mode>=0) Goal=Mode==2 ? 1.f : 0.f;
        const float Rate=Goal>Storm ? 1.f/7.f : 1.f/4.f;
        Storm = FMath::FInterpConstantTo(Storm,Goal,Dt,Rate);
        if (Raid.Active() && Mode<0) Storm=Raid.Snow();
        const bool HeavySnow=((InStorm || Storm>.3f) && Mode<0) || Mode==2;
        const float Flakes=Mode==0 ? 0.f : HeavySnow ? 1.f : .78f;
        Snow=FMath::FInterpConstantTo(Snow,Flakes,Dt,.6f);
        Weather.Tick(World, Pawn, Dt, Indoor ? 0.f : Snow, Indoor ? 0.f : Storm);
        UpdateSwarm(Pawn, Dt, Mode);
        if (StoryDialogue() || Entrance.Kit().Busy()) Entrance.RadioCheck.Cancel();
        if (!Raid.Active() && !Finale.Firewood().Claimed()) Mill.FollowSled(Dt,Swarm.CargoBed());
        if (!Raid.Active() && !Entrance.Inside() && Phase!=EPhase::Inside && !Hunt.Riding() && !Cabin.Inside(Pawn->GetActorLocation())) Prints.Tick(World, Pawn, Dt, Storm);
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
        {
            FWLGLastDoor::Conceal(*It);
            if (It->ActorHasTag(TEXT("WLG_Cards")) || It->ActorHasTag(TEXT("WLG_SouthRidge")))
                FWLGCabin::Retire(*It);
            if (It->ActorHasTag(TEXT("WLG_Jaeger")))
                if (auto* C = It->FindComponentByClass<UStaticMeshComponent>(); C && C->GetStaticMesh()
                    && (C->GetStaticMesh()->GetFName()==TEXT("SM_WLG_Duck") ||
                        C->GetStaticMesh()->GetFName()==TEXT("SM_WLG_Journal")))
                {
                    It->SetActorHiddenInGame(true);
                    It->SetActorEnableCollision(false);
                }
            // Older authored maps still have the gate and the display plinth.
            // Preserve the live swarm and its meeting trigger.
            if (It->ActorHasTag(TEXT("WLG_Chatters")))
                if (auto* C = It->FindComponentByClass<UStaticMeshComponent>(); C && C->GetStaticMesh())
                {
                    const FName Key = C->GetStaticMesh()->GetFName();
                    if (Key==TEXT("SM_WLG_Gate") || Key==TEXT("Cube") ||
                        Key==TEXT("SM_WLG_MittenL") || Key==TEXT("SM_WLG_MittenR") ||
                        Key==TEXT("SM_WLG_Ember1001"))
                    {
                        It->SetActorHiddenInGame(true);
                        It->SetActorEnableCollision(false);
                    }
                }
            if (It->ActorHasTag(TEXT("WLG_Dryer")) || It->ActorHasTag(TEXT("WLG_Threshold")) ||
                It->ActorHasTag(TEXT("WLG_Finale")))
                It->SetActorHiddenInGame(true);
        }
    }
public:
    void Start()
    {
        FWorldDelegates::OnWorldInitializedActors.AddRaw(this, &FWLGWinter::PrepareView);
        FWorldDelegates::OnWorldTickStart.AddRaw(&Menu,&FWLGMenu::Tick);
        FWorldDelegates::OnWorldPostActorTick.AddRaw(this, &FWLGWinter::Tick);
        FWorldDelegates::OnWorldCleanup.AddRaw(this, &FWLGWinter::Cleanup);
    }
    void Stop()
    {
        FWorldDelegates::OnWorldInitializedActors.RemoveAll(this);
        FWorldDelegates::OnWorldTickStart.RemoveAll(&Menu);
        FWorldDelegates::OnWorldPostActorTick.RemoveAll(this);
        FWorldDelegates::OnWorldCleanup.RemoveAll(this);
        Reset();
    }
};
