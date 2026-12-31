#pragma once
#include "WLGRecordings.h"

#include "WLGStream.h"
#include "WLGHuntPanel.h"
#include "WLGForestStops.h"
#include "WLGFieldKit.h"
#include "WLGDuckCall.h"
#include "WLGDuckFriend.h"
#include "WLGDuckFlock.h"
#include "WLGSwarmCarry.h"
#include "WLGSledScene.h"
#include "WLGRangerVoice.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"

// Transient interaction at the lake. No dialogue state lives on a sequence
// camera or on a shared controller. A preview of the cut alone is harmless.
class FWLGHuntScene
{
    using S = FWLGHunt::EStep;
    FWLGHunt Quest;
    FWLGRangerVoice Voice;
    FWLGDuckCall Caller;
    FWLGDuckFriend Companion;
    FWLGDuckFlock Ducks;
    FWLGSwarmCarry Carry;
    FWLGSledScene Ride;
    FVector Ridge=FVector::ZeroVector;
    FTransform Porch=FTransform::Identity;
    bool RanDownhill=false, HasPorch=false;
    TWeakObjectPtr<APlayerController> Locked;
    TWeakObjectPtr<ACameraActor> Camera;
    TWeakObjectPtr<APawn> Walker;
    FVector Meet = FVector::ZeroVector, Bank = FVector::ZeroVector, Cover = FVector::ZeroVector;
    FVector Echo[FWLGHunt::CallCount]{};
    bool AtBend = false, FramingDuck = false;
    FTransform Camp = FTransform::Identity, Dock = FTransform::Identity;
    bool HasCamp = false, UseCamera = false;
    TWeakObjectPtr<APlayerController> ChoiceOwner;
    int32 Hover = -1;
    float VoiceTime = 0.f;

    static void Cut(APlayerController* PC)
    {
        if (PC->PlayerCameraManager)
        {
            PC->PlayerCameraManager->SetGameCameraCutThisFrame();
            PC->PlayerCameraManager->UpdateCamera(0.f);
        }
    }

    void Lock(APlayerController* PC, APawn* Pawn)
    {
        if (Locked.IsValid()) return;
        Locked = PC;
        PC->SetIgnoreMoveInput(true);
        PC->SetIgnoreLookInput(true);
        Pawn->ConsumeMovementInputVector();
        if (auto* C = Cast<ACharacter>(Pawn)) C->GetCharacterMovement()->StopMovementImmediately();
        if (UseCamera && HasCamp)
        {
            FActorSpawnParameters Params;
            Params.ObjectFlags |= RF_Transient;
            auto* Lens = Pawn->GetWorld()->SpawnActor<ACameraActor>(Params);
            if (Lens)
            {
                Camera = Lens;
                // Continue the final angle of LS_Jaeger B with room below the chin.
                const FVector Eye = Camp.TransformPosition(FVector(-68.,262.,134.));
                const FVector Aim = Camp.TransformPosition(FVector(4.,8.,112.));
                Lens->SetActorLocationAndRotation(Eye,(Aim-Eye).Rotation());
                Lens->GetCameraComponent()->bConstrainAspectRatio = false;
                int32 Width=0,Height=0;
                PC->GetViewportSize(Width,Height);
                // Preserve headroom above the cap on wide monitors.
                const double Ratio = Height>0 ? double(Width)/Height : 16./9.;
                const double Fov = 2.*FMath::RadiansToDegrees(FMath::Atan(.205*Ratio));
                Lens->GetCameraComponent()->SetFieldOfView(float(FMath::Clamp(Fov,39.,90.)));
                PC->SetViewTarget(Lens);
                Cut(PC);
            }
        }
        if (!Camera.IsValid())
        {
            const FVector Aim = HasCamp ? Camp.TransformPosition(FVector(0.,20.,132.)) :
                                         Bank+FVector(0.,0.,140.);
            PC->SetControlRotation((Aim-Pawn->GetPawnViewLocation()).Rotation());
        }
    }

    // A skip may reveal the questions while Sequencer still owns the
    // camera. The cursor therefore has a separate, shorter lifetime.
    void EndChoice()
    {
        if (auto* PC=ChoiceOwner.Get(); PC && PC->GetWorld() && !PC->GetWorld()->bIsTearingDown)
        {
            PC->SetShowMouseCursor(false);
            PC->SetInputMode(FInputModeGameOnly());
        }
        ChoiceOwner.Reset();
        Hover=-1;
    }

    void Unlock(bool AimAtBank)
    {
        EndChoice();
        bool BlendBack=false;
        if (auto* PC = Locked.Get())
        {
            PC->SetIgnoreMoveInput(false);
            if (!FramingDuck) PC->SetIgnoreLookInput(false);
            if (PC->GetWorld() && !PC->GetWorld()->bIsTearingDown)
            {
                if (APawn* Pawn=PC->GetPawn())
                {
                    if (AimAtBank && !FramingDuck && Pawn==Walker.Get())
                    {
                        auto View = (Echo[0]-Pawn->GetPawnViewLocation()).Rotation();
                        View.Pitch = -8.;
                        PC->SetControlRotation(View);
                    }
                    if (Camera.IsValid() && PC->GetViewTarget()==Camera.Get())
                    {
                        BlendBack=AimAtBank && !FramingDuck;
                        if (BlendBack) PC->SetViewTargetWithBlend(Pawn,.32f,VTBlend_Cubic,0.f,true);
                        else {PC->SetViewTarget(Pawn); Cut(PC);}
                    }
                }
            }
        }
        if (auto* Lens=Camera.Get(); Lens && Lens->GetWorld() && !Lens->GetWorld()->bIsTearingDown)
        {
            if (BlendBack) Lens->SetLifeSpan(.42f);
            else Lens->Destroy();
        }
        Camera.Reset();
        Locked.Reset();
        FramingDuck = false;
    }

    FWLGHunt::FInput Input(APlayerController* PC, bool InCut)
    {
        FWLGHunt::FInput I;
        I.Cut = InCut;
        auto Down=[PC](const FKey& Key) {
            return PC->IsInputKeyDown(Key) || PC->WasInputKeyJustPressed(Key);
        };
        if (!Quest.Talking() && !Quest.Calling() && !Quest.Lesson()) return I;
        I.Use = Down(EKeys::E);
        if (!Quest.Talking()) return I;
        I.Use |= Down(EKeys::Enter);
        I.First = Down(EKeys::One) || Down(EKeys::NumPadOne);
        I.Second = Down(EKeys::Two) || Down(EKeys::NumPadTwo);
        I.Move = Down(EKeys::Up) || Down(EKeys::Down);
        if (Quest.Step==S::Choose)
        {
            if (!PC->ShouldShowMouseCursor() && !ChoiceOwner.IsValid())
            {
                ChoiceOwner = PC;
                PC->SetShowMouseCursor(true);
                PC->SetInputMode(FInputModeGameAndUI().SetHideCursorDuringCapture(false));
            }
            int32 W=0,H=0;
            PC->GetViewportSize(W,H);
            double X,Y;
            const int32 Hit = PC->GetMousePosition(X,Y) ?
                WLGHuntPanel::FLayout(W,H).Pick(X,Y) : -1;
            if (Hit!=Hover) I.Point = Hit;
            Hover = Hit;
            if (Down(EKeys::LeftMouseButton)) I.Click = Hit;
        }
        return I;
    }

    // Keep both the search and the return from the far thicket on the
    // walkable side of the pier, clear of the ranger and his campfire.
    FVector Bend() const { return Bank+FVector(-350.,-5.,0.); }
    FVector ApproachPoint() const
    {
        if (Quest.Calls==1) return Echo[0]+FVector(-50.,195.,0.);
        if (Quest.Calls==2) return Echo[1]+FVector(-32.,194.,0.);
        return Cover;
    }

    void FrameDuck(APlayerController* PC, APawn* Pawn)
    {
        // A short story beat before the attack. Keep free look throughout.
        Locked = PC;
        FramingDuck = true;
        PC->SetIgnoreMoveInput(true);
        Pawn->ConsumeMovementInputVector();
        if (auto* C = Cast<ACharacter>(Pawn)) C->GetCharacterMovement()->StopMovementImmediately();
        FRotator View = (Cover-Pawn->GetPawnViewLocation()).Rotation();
        View.Pitch = -16.;
        PC->SetControlRotation(View);
    }

    struct FPainter
    {
        UCanvas* C;
        static FLinearColor Color(unsigned V)
        {
            return FLinearColor::FromSRGBColor(FColor(uint8(V>>24),uint8(V>>16),uint8(V>>8),uint8(V)));
        }
        void Rect(double X,double Y,double W,double H,unsigned V) const
        {
            FWLGIceRim::Wash(C,{X,Y},{W,H},Color(V),W>10.*H ? .065 : .13);
        }
        void Label(const TCHAR* T,double X,double Y,double H,double W,unsigned V,bool Center,bool Back=false) const
        {
            WLGStream::Text(C,T,{X,Y},H,W,Color(V),Center,Back);
        }
        double PrefixEnd(const TCHAR* Prefix,double X,double H) const
        {
            // Match WLGStream::Text's pixel snapping and font for the unwrapped title.
            const float DPI = C->Canvas->GetDPIScale();
            const int32 Points = FMath::Max(1,FMath::RoundToInt(H*.64));
            const FSlateFontInfo Font=WLGStream::CaptionFont(Points);
            const FString Translated=WLGWords::Game(Prefix);
            const WLGStream::FLine Line(FVector2D::ZeroVector,FStringView(Translated),Font,FLinearColor::White);
            return (FMath::RoundToDouble(X*DPI)+Line.GetTextSize(DPI).X)/DPI;
        }
        void Rule(double X,double Y,double U,double B,double Thickness,unsigned V) const
        {
            C->K2_DrawLine({X,Y},{U,B},float(Thickness),Color(V));
        }
    };

public:
    bool Riding() const { return Quest.Step==S::Ride; }
    bool Descended() const { return RanDownhill; }
    bool AtCabin() const { return RanDownhill && HasPorch; }
    const FWLGSledScene* Descent() const { return Riding() ? &Ride : nullptr; }
    const FWLGHunt& Progress() const { return Quest; }
    bool Talking() const { return Quest.Talking(); }
    bool LowerTools() const { return Quest.Step==S::Encounter || Quest.Pursuit() || Carrying() || Riding(); }
    bool Speaking() const { return VoiceTime>0.f; }
    bool Active() const { return Quest.Active(); }
    bool Finished() const { return Quest.Step==S::Safe || Quest.Step==S::Done; }
    bool Carrying() const { return Quest.Step==S::Carry; }
    const FTransform* Parking(bool InSledCut) const
    {
        return !RanDownhill && (Active() || Quest.Step==S::Safe || (Finished() && InSledCut)) ? &Dock : nullptr;
    }
    bool Objective(FVector& Point) const
    {
        if (Quest.Pursuit())
        {
            // The straight line from the west bush to the sled crosses the fire.
            const bool ByCamp = Walker.IsValid() && Walker->GetActorLocation().X<Bank.X-50.;
            Point = ByCamp ? Bank+FVector(100.,50.,105.) : Dock.GetLocation()+FVector(0.,0.,105.);
        }
        else if (Quest.Step==S::Lead) Point=FWLGForestStops::Notice();
        else if (Quest.Step==S::Follow)
            Point = (Quest.Calls==3 && !AtBend ? Bend() : ApproachPoint())+FVector(0.,0.,92.);
        else return false;
        return true;
    }

    void Reset()
    {
        Unlock(false);
        Ride.End(false);
        Carry.Release();
        Caller.Reset();
        Companion.Reset();
        Voice.Reset();
        Ducks.Reset();
        *this = FWLGHuntScene{};
    }

    void Begin(APawn* Pawn, const FVector& Shore, const FVector& Exit,
               const FTransform* Seat, bool ShowCamera, const FVector& Bottom, const FTransform* CabinStop)
    {
        if (Active() || Finished()) return;
        Walker = Pawn;
        Caller.Prepare(Pawn);
        Meet = Pawn->GetActorLocation();
        UseCamera = ShowCamera;
        HasCamp = Seat!=nullptr;
        if (Seat) Camp = *Seat;
        Bank = Shore;
        Ridge = Bottom;
        HasPorch = CabinStop!=nullptr;
        if (CabinStop) Porch = *CabinStop;
        Dock.SetLocation(Exit);
        // The camp may have moved during art review. Read the actual props in Play.
        for (TActorIterator<AActor> It(Pawn->GetWorld()); It; ++It)
        {
            if (!It->ActorHasTag(TEXT("WLG_Sleds"))) continue;
            const auto* C = It->FindComponentByClass<UStaticMeshComponent>();
            if (!C || !C->GetStaticMesh()) continue;
            const FName Id = C->GetStaticMesh()->GetFName();
            if (Id==TEXT("SM_WLG_FT95_Edit")) { Dock = It->GetActorTransform(); break; }
        }
        Dock.SetScale3D(FVector(1.32));
        FWLGDuckFlock::FindCovers(Pawn->GetWorld(),Bank,Echo);
        Cover = Echo[2];
        Quest.Begin();
        UE_LOG(LogTemp,Display,TEXT("WLG_HUNT begin cover=%s sled=%s"),*Cover.ToString(),*Dock.GetLocation().ToString());
    }

    bool Interrupted(APawn* Pawn) const
    {
        return (Active() || Carry.Holding()) && (Pawn!=Walker.Get() ||
            (Talking() && FVector::DistSquared2D(Pawn->GetActorLocation(),Meet)>500.*500.) ||
            (!Quest.Lesson() && Pawn->GetActorLocation().X < Meet.X-4800.));
    }

    void Tick(APlayerController* PC, APawn* Pawn, bool InCut, float Dt, USplineComponent* Track, bool Cuts, const FWLGFieldKit& Kit)
    {
        if (!Active() && Quest.Step!=S::Safe) return;
        UWorld* World = Pawn->GetWorld();
        const FVector P = Pawn->GetActorLocation();
        const S Before = Quest.Step;
        const bool Advance=WLGRecordings::Bank().Advance && Quest.Dialogue();
        if (Talking() && !InCut && !(Advance && Before==S::Instructions)) Lock(PC,Pawn);
        VoiceTime = FMath::Max(0.f,VoiceTime-Dt);
        auto I = Input(PC,InCut);
        if (Before==S::Lead) I.ReadPoster=FWLGForestStops::Reading(Pawn);
        I.CaughtRed=Kit.HandledRed;
        I.CanCall=!Kit.Open && !Kit.Pending && Kit.Swing>=.75 && !PC->IsInputKeyDown(EKeys::LeftMouseButton);
        if (Before==S::Follow)
        {
            const FVector Offset = P-ApproachPoint();
            if (Quest.Calls==3 && (P.X<Bend().X+130. || Offset.SizeSquared2D()<735.*735.))
                AtBend = true;
            const double Reach = Quest.Calls==3 ? 524. : 140.;
            I.Crossed = FMath::Abs(Offset.Z)<260. && (Offset.SizeSquared2D()<=Reach*Reach ||
                FVector::DistSquared2D(P,Echo[Quest.Calls-1])<=205.*205.);
        }
        if (Before==S::Chase)
        {
            const FVector Delta = P-Dock.GetLocation();
            I.AtSled = Delta.SizeSquared2D()<=375.*375. && FMath::Abs(Delta.Z)<205.;
            I.Moving = Pawn->GetVelocity().SizeSquared2D()>45.*45.;
            I.Watching = !I.Moving && Ducks.Watched(PC,Pawn);
        }
        if (Carrying())
        {
            I.Landed=Carry.Tick(Dt);
            if (Cuts) Ducks.Downhill(Pawn,Dt,Voice,Dock,Ride.Run,true);
        }
        if (Cuts && (I.AtSled || I.Landed) && Track && (HasPorch || !Ridge.IsNearlyZero()))
        {
            if (I.Landed) Carry.Release();
            I.Board=Ride.Begin(PC,Pawn,Track,Dock,Ridge,HasPorch ? &Porch : nullptr,I.Landed);
            if (I.Board)
            {
                RanDownhill=true;
                Ducks.Resume(Pawn,I.Landed);
                Ride.Step(0.,0.,Ducks.Centre());
            }
        }
        if (Before==S::Ride)
        {
            const double BeforeStep=Ride.Run.Time;
            I.Stopped=Ride.Step(Dt,Ducks.Nearest(Ride.Frame.GetLocation()),Ducks.Centre());
            if (BeforeStep<FWLGSledRun::Landing && Ride.Run.Time>=FWLGSledRun::Landing &&
                !WLGRecordings::Fx(World,TEXT("RunnerRide")))
                Voice.Slide(World,int32(1000.*(FWLGSledRun::Stop-FWLGSledRun::Landing)),
                            float(FWLGSledRun::Rise),float(FWLGSledRun::Brake));
            Ducks.Downhill(Pawn,Dt,Voice,Ride.Frame,Ride.Run);
            if (I.Stopped)
            {
                Ride.End(true);
                UE_LOG(LogTemp,Display,TEXT("WLG_DESCENT finished player=%s lock=%d"),
                       *Pawn->GetActorLocation().ToString(),int32(PC->IsMoveInputIgnored()));
            }
        }
        I.Advance=Advance;
        if (Advance)
        {
            Voice.StopSpeech(); // The procedural fallback is outside the WAV bank.
            VoiceTime=0.f;
        }
        Quest.Tick(Dt,I);
        if (Before!=Quest.Step)
        {
            if (Before==S::Choose)
            {
                EndChoice();
                if (VoiceTime>0.f) WLGRecordings::StopSpeech();
            }
            const int32 Line = Quest.Line();
            if (Line>=0)
            {
                constexpr int32 Takes[]={13,15,18,19,20,21};
                if (!WLGRecordings::Say(World,Takes[Line])) Voice.Speak(World,Line);
                VoiceTime = FWLGRangerVoice::Duration(Line);
            }
            if (Quest.Step==S::Choose && Quest.Asked!=0 && WLGRecordings::Say(World,16))
                VoiceTime=FWLGHunt::PromptSeconds;
            if (Quest.Step==S::Question) WLGRecordings::Say(World,22);
            if (Quest.Step==S::Yes) WLGRecordings::Say(World,23);
            if (Quest.Step==S::Invite) WLGRecordings::Say(World,24);
            if (Quest.Step==S::Carry) WLGRecordings::Say(World,42);
            if (!Talking() && Locked.IsValid()) Unlock(true);
            if (Quest.Step==S::Gift) Caller.Give(Pawn);
            if (Quest.Step==S::Search || Quest.Step==S::Practice)
                UE_LOG(LogTemp,Display,TEXT("WLG_HUNT ready=%d"),Quest.Calls+1);
            if (Quest.Step==S::Listen) Caller.Blow(Pawn);
            if (Quest.Step==S::Follow)
            {
                Caller.Answer(Pawn,Echo[Quest.Calls-1]+FVector(0.,0.,56.));
                UE_LOG(LogTemp,Display,TEXT("WLG_HUNT answer=%d point=%s"),Quest.Calls,*ApproachPoint().ToString());
            }
            if (Quest.Step==S::Encounter)
            {
                FrameDuck(PC,Pawn);
                Companion.Begin(Pawn,Cover,Dock.GetLocation());
                UE_LOG(LogTemp,Display,TEXT("WLG_HUNT friend cover=%s"),*Cover.ToString());
            }
            if (Quest.Step==S::Reversal)
            {
                Voice.Flock(World);
                Ducks.Start(Pawn,Cover,Dock.GetLocation());
            }
            if (Carrying())
            {
                Ducks.CeaseFire();
                Carry.Begin(PC,Pawn,Dock);
            }
            if (Quest.Step==S::Safe || Riding()) Companion.Reset();
            if (Quest.Step==S::Safe) Ducks.Finish();
            UE_LOG(LogTemp,Display,TEXT("WLG_HUNT step=%d line=%d asked=%d carry=%d"),
                   int32(Quest.Step),Line,Quest.Asked,int32(Carry.Holding()));
        }
        if (Quest.Calling() || Quest.Lesson()) Caller.Tick(Pawn,Dt);
        if (Quest.Step==S::Encounter || Quest.Pursuit() || Carrying())
            Companion.Tick(Pawn,Dt,Quest.Step!=S::Encounter,Carrying());
        if (Quest.Pursuit())
        {
            const FVector Feet = Companion.Location();
            Ducks.Tick(Pawn,Dt,Voice,Companion.Visible() ? &Feet : nullptr);
        }
        if (Before==S::Safe && Carry.Holding() && (InCut || Quest.Age>=1.55f || Quest.Step==S::Done))
            Carry.Release(true);
    }

    bool Draw(UCanvas* C) const
    {
        if (!Active() && Quest.Step!=S::Safe) return false;
        const WLGHuntPanel::FLayout L(C->SizeX,C->SizeY);
        FPainter Painter{C};
        WLGHuntPanel::Paint(Painter,L,Quest);
        if (Quest.Step==S::Reversal) return true;
        FVector Goal;
        if (Objective(Goal) && Walker.IsValid())
        {
            const auto* PC = Cast<APlayerController>(Walker->GetController());
            const FVector Delta = Goal-Walker->GetActorLocation();
            FVector2D Pt;
            bool Offscreen = true;
            if (PC && PC->ProjectWorldLocationToScreen(Goal,Pt,true))
            {
                Offscreen = Pt.X<0. || Pt.X>L.W;
                Pt.X = FMath::Clamp(Pt.X,L.W*.08,L.W*.92);
                Pt.Y = FMath::Clamp(Pt.Y,Pt.X<L.W*.47 ? L.H*.27 : L.H*.19,L.H*.79);
            }
            else
            {
                const FVector Side = FRotationMatrix(PC ? PC->GetControlRotation() :
                                                      Walker->GetActorRotation()).GetUnitAxis(EAxis::Y);
                Pt = FVector2D(L.W*(FVector::DotProduct(Delta,Side)>0. ? .92 : .08),L.H*.52);
            }
            if (Quest.Step==S::Lead && !Offscreen && Delta.Size2D()<420.) return true;
            const double R=7.*L.K;
            const auto Accent=Quest.Pursuit() ? WLGHuntPanel::Alarm : WLGHuntPanel::Gold;
            if (Offscreen) Pt.Y=L.H*.52;
            // The reply is at the bush itself. On the way back the light swarm
            // can guide around the pier while the rings stay at the sound source.
            if (Quest.Step==S::Follow)
            {
                FVector2D At=Pt;
                // Lift the first cue above the thicket, clear of the ranger's
                // head when the player is still looking past the pier.
                const FVector Source=Echo[Quest.Calls-1]+
                    (Quest.Calls==1 ? FVector(-85.,-55.,184.) : FVector(0.,0.,114.));
                const bool On=PC && PC->ProjectWorldLocationToScreen(Source,At,true) &&
                    At.X>L.W*.07 && At.X<L.W*.93 && At.Y>L.H*(At.X<L.W*.47 ? .29 : .12) && At.Y<L.H*(At.X>L.W*.64 ? .79 : .88);
                if (!On) At=Pt;
                const double Pulse=FMath::Fmod(double(Quest.Age),3.3);
                for (int I=0; I<3; ++I)
                {
                    const double U=(Pulse-.22*I)/1.14;
                    if (U<0. || U>1.) continue;
                    const double Radius=(10.+U*34.)*L.K;
                    const unsigned Color=(Accent&0xffffff00u)|unsigned(220.*(1.-U));
                    for (int Side : {-1,1})
                    {
                        FVector2D Start=At+FVector2D(Side*.8,-.6)*Radius;
                        for (int J=1; J<=9; ++J)
                        {
                            const double Angle=.6435011*(2.*J/9.-1.);
                            const FVector2D To=At+FVector2D(Side*FMath::Cos(Angle),FMath::Sin(Angle))*Radius;
                            Painter.Rule(Start.X,Start.Y,To.X,To.Y,2.*L.K,Color);
                            Start=To;
                        }
                    }
                }
                if (Quest.Age<1.38)
                    Painter.Label(TEXT("Кря!"),At.X,At.Y-31.*L.K,21.*L.K,122.*L.K,Accent,true,true);
            }
            if (Offscreen)
            {
                // Point into the turn until the destination enters the view.
                const double Side=Pt.X>L.W*.5 ? 1. : -1.;
                for (int J : {-1,1})
                    Painter.Rule(Pt.X-Side*R,Pt.Y+J*R*1.35,Pt.X+Side*R*.65,Pt.Y,3.*L.K,Accent);
            }
            else
                for (int I : {-1,1})
                    for (int J : {-1,1})
                        Painter.Rule(Pt.X+I*R,Pt.Y,Pt.X,Pt.Y+J*R,2.*L.K,Accent);
            const double Meters = Quest.Pursuit() ? FVector::Dist2D(Dock.GetLocation(),Walker->GetActorLocation())/100. :
                                                    Delta.Size2D()/100.;
            const FString Range = FString::Printf(TEXT("%d м"),FMath::CeilToInt32(Meters));
            if (Quest.Step!=S::Follow || Quest.Age>=1.38)
                Painter.Label(*Range,Pt.X,Pt.Y-25.*L.K,18.*L.K,135.*L.K,WLGHuntPanel::Cream,true,true);
        }
        return true;
    }
};

