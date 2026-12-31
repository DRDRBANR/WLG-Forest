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
#include "CollisionShape.h"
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
    TWeakObjectPtr<APawn> Walker;
    FVector Meet = FVector::ZeroVector, Bank = FVector::ZeroVector, Cover = FVector::ZeroVector;
    FRotator MeetView=FRotator::ZeroRotator, ReturnFrom=FRotator::ZeroRotator;
    FVector Echo[FWLGHunt::CallCount]{};
    bool AtBend = false, FramingDuck = false;
    FTransform Camp = FTransform::Identity, Dock = FTransform::Identity;
    bool HasCamp = false;
    double FaceTime=0.;
    TWeakObjectPtr<APlayerController> ChoiceOwner;
    int32 Hover = -1;
    float VoiceTime = 0.f;

    static void Stop(APawn* Pawn)
    {
        Pawn->ConsumeMovementInputVector();
        if (auto* C = Cast<ACharacter>(Pawn)) C->GetCharacterMovement()->StopMovementImmediately();
    }

    void Hold(APlayerController* PC, APawn* Pawn)
    {
        if (Locked.IsValid()) return;
        Locked = PC;
        PC->SetIgnoreMoveInput(true);
        PC->SetIgnoreLookInput(true);
        Stop(Pawn);
    }

    // Look from the existing eyes, even if E was pressed off to one side.
    // Once aligned, keep the same pawn and FOV throughout both answers.
    void FaceRanger(APlayerController* PC,APawn* Pawn,float Dt)
    {
        const FVector Aim=HasCamp ? Camp.TransformPosition(FVector(0.,10.,122.)) :
                                    Bank+FVector(0.,0.,125.);
        const FRotator To=(Aim-Pawn->GetPawnViewLocation()).Rotation();
        const double Span=.36+.0035*FMath::Abs((To-MeetView).GetNormalized().Yaw);
        FaceTime+=FMath::Min(.1,double(Dt));
        PC->SetControlRotation(Pan(MeetView,To,FaceTime/Span));
    }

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

    void Unlock()
    {
        EndChoice();
        if (auto* PC = Locked.Get())
        {
            PC->SetIgnoreMoveInput(false);
            if (!FramingDuck) PC->SetIgnoreLookInput(false);
        }
        Locked.Reset();
        FramingDuck = false;
    }

    static FRotator Pan(FRotator From,FRotator To,double Fraction)
    {
        const double U=FMath::SmoothStep(0.,1.,Fraction);
        return From+(To-From).GetNormalized()*U;
    }

    void ReturnToMeet(APlayerController* PC,APawn* Pawn)
    {
        Hold(PC,Pawn);
        Stop(Pawn);
        if (!Pawn->GetActorLocation().Equals(Meet,.1))
            Pawn->SetActorLocation(Meet,false,nullptr,ETeleportType::TeleportPhysics);
        // Lift the gaze for the call. Starting the turn to Red from here
        // avoids a second half-turn if E was pressed facing away from camp.
        ReturnFrom=PC->GetControlRotation().GetNormalized();
        MeetView=FRotator(FMath::Clamp(ReturnFrom.Pitch,-12.,0.),ReturnFrom.Yaw,0.);
    }

    void FindRed(APawn* Pawn)
    {
        // Start on the way to the notice. Leave a clear flight lane if
        // the player spoke to the ranger from the other side of the pier.
        const FVector Eye=Pawn->GetPawnViewLocation();
        const double Route=(FWLGForestStops::Notice()-Eye).Rotation().Yaw;
        const double Ranger=(Camp.TransformPosition(FVector(0.,12.,112.))-Eye).Rotation().Yaw;
        FCollisionQueryParams Sight(SCENE_QUERY_STAT(WLGRedFlight),false,Pawn);
        double Best=-1.;
        for (const double Offset : {0.,36.,-36.,72.,-72.,108.,-108.,144.,-144.,180.})
        {
            const double Yaw=Route+Offset;
            const double Angle=FMath::Abs(FRotator::NormalizeAxis(Yaw-MeetView.Yaw));
            if (Angle<31. || (HasCamp && FMath::Abs(FRotator::NormalizeAxis(Yaw-Ranger))<49.)) continue;
            const FRotator Facing(0.,Yaw,0.);
            const FVector Start=Eye+Facing.RotateVector(FVector(62.,0.,0.));
            const FVector End=Eye+Facing.RotateVector(FVector(340.,8.,12.));
            FHitResult Hit;
            // WLGContact stem, pier and actor volumes only block the Pawn channel.
            const bool Blocked=Pawn->GetWorld()->SweepSingleByChannel(Hit,Start,End,FQuat::Identity,
                ECC_Pawn,FCollisionShape::MakeSphere(36.f),Sight);
            const double Clear=Blocked ? Hit.Distance : 340.;
            if (Clear>Best)
            {
                Best=Clear;
                Quest.RedYaw=Yaw;
                Quest.TurnSeconds=float(FMath::Clamp(.62+.0055*Angle,.88,1.62));
            }
            if (!Blocked) break;
        }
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
    bool Presenting() const { return Quest.Presenting(); }
    bool LowerTools() const { return Presenting() || Quest.Step==S::Encounter || Quest.Pursuit() || Carrying() || Riding(); }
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
        Unlock();
        Ride.End(false);
        Carry.Release();
        Caller.Reset();
        Companion.Reset();
        Voice.Reset();
        Ducks.Reset();
        *this = FWLGHuntScene{};
    }

    void Begin(APlayerController* PC, APawn* Pawn, const FVector& Shore, const FVector& Exit,
               const FTransform* Seat, const FVector& Bottom, const FTransform* CabinStop)
    {
        if (Active() || Finished()) return;
        Walker = Pawn;
        Meet = Pawn->GetActorLocation();
        MeetView = Pawn->GetViewRotation().GetNormalized();
        Hold(PC,Pawn);
        Caller.Prepare(Pawn);
        FaceTime=0.;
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
            ((Talking() || Presenting()) && FVector::DistSquared2D(Pawn->GetActorLocation(),Meet)>500.*500.) ||
            (!Quest.Lesson() && Pawn->GetActorLocation().X < Meet.X-4800.));
    }

    void Tick(APlayerController* PC, APawn* Pawn, bool InCut, float Dt, USplineComponent* Track, bool Cuts, const FWLGFieldKit& Kit)
    {
        if (!Active() && Quest.Step!=S::Safe) return;
        UWorld* World = Pawn->GetWorld();
        const FVector P = Pawn->GetActorLocation();
        const S Before = Quest.Step;
        const bool Advance=WLGRecordings::Bank().Advance && Quest.Dialogue();
        if (Talking() && !InCut) FaceRanger(PC,Pawn,Dt);
        if (Before==S::ReturnView && !InCut && Quest.Age==0.f) ReturnToMeet(PC,Pawn);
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
        if (Before==S::ReturnView && !InCut)
            PC->SetControlRotation(Pan(ReturnFrom,MeetView,
                Quest.Step==Before ? Quest.Age/FWLGHunt::ReturnSeconds : 1.));
        if (Before==S::TurnToRed)
            PC->SetControlRotation(Pan(MeetView,FRotator(0.,Quest.RedYaw,0.),
                Quest.Step==Before ? Quest.Age/Quest.TurnSeconds : 1.));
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
            if (!Talking() && !Presenting() && Locked.IsValid()) Unlock();
            if (Quest.Step==S::Gift) Caller.Give(Pawn);
            if (Quest.Step==S::TurnToRed) FindRed(Pawn);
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
        if (Quest.Transition()) return true; // Reserve HUD space without a stale task or subtitle.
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
            const double Range=Quest.Pursuit() ? FVector::Dist2D(Dock.GetLocation(),Walker->GetActorLocation()) : Delta.Size2D();
            WLGStream::Destination(C,Pt,FMath::Min(L.W/1024.,L.H/720.),
                                   Quest.Step==S::Follow && Quest.Age<1.38 ? 0. : Range);
        }
        return true;
    }
};

