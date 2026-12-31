#pragma once

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "WLGEntrySet.h"
#include "WLGPortalView.h"
#include "WLGFoley.h"
#include "WLGRecordings.h"
#include "WLGRadioCheck.h"
#include "WLGHands.h"
#include "WLGLoft.h"
#include "WLGPrologue.h"
#include "WLGStream.h"

// The loft and clearing share a physical doorway. Its frame stays put
// while the player walks out and the apartment disappears behind him.
class FWLGEntrance
{
    using EBeat = FWLGPrologue::EBeat;
    using ELine = FWLGPrologue::ELine;
    using FGroup = TArray<TWeakObjectPtr<AActor>>;
    struct FHidden
    {
        TWeakObjectPtr<AActor> Actor;
        bool Hidden, Collision, Lit;
    };
    TArray<FHidden> House;
    FGroup Rack, Laundry, Tools, Finale;
    TWeakObjectPtr<AActor> Receiver, CatCopy, HomeCat;
    FWLGPortalView Window;
    bool HomeReady=false;
    TWeakObjectPtr<APawn> HomePawn;
    TSharedPtr<FStreamableHandle> HomeAssets;
    TWeakObjectPtr<ACameraActor> Camera;
    TWeakObjectPtr<APlayerController> Viewer, Locked;
    FWLGPortal Portal;
    FWLGLoft Loft;
    FWLGHands Hands;
    FWLGFieldKit Inventory;
    uint8 PreviousButtons = 0;
    TWeakObjectPtr<APlayerController> DecisionLock;
    TWeakObjectPtr<APawn> CatchOwner;
    FWLGFoley Foley;
    FWLGPrologue Flow;
    inline static const FVector FireStart{325.,-235.,0.}, Embers{461.,-235.,87.};
    inline static const FVector BasketBase{431.,-133.,0.}, RadioBase{-468.,-110.,98.};
    inline static const FVector StreamSeat = WLGStream::DeskPoint({160.,292.,126.});
    FVector Anchor = FVector::ZeroVector, Origin = FVector::ZeroVector, StartAt = FVector::ZeroVector;
    FRotator From = FRotator::ZeroRotator;
    bool LookLocked = false, Near = false, InHall = false, SawGlobe = false, LookedAway = false, Lit = false;

    static void Show(const FGroup& Group, bool Visible)
    {
        for (const auto& Ref : Group)
            if (AActor* A = Ref.Get())
            {
                A->SetActorHiddenInGame(!Visible);
                if (auto* L = A->FindComponentByClass<ULightComponent>()) L->SetVisibility(Visible);
            }
    }

    static FName MeshName(AActor* A)
    {
        auto* C = A->FindComponentByClass<UStaticMeshComponent>();
        return C && C->GetStaticMesh() ? C->GetStaticMesh()->GetFName() : NAME_None;
    }

    void ClearPorch(UWorld* World)
    {
        for (TActorIterator<AActor> It(World); It; ++It)
        {
            AActor* A = *It;
            const bool Hall = A->ActorHasTag(TEXT("WLG_Threshold"));
            if (!Hall && A->ActorHasTag(TEXT("WLG_Story"))) continue;
            const FVector Offset = A->GetActorLocation()-Anchor;
            if (!Hall && Offset.SizeSquared2D()>1100.*1100.) continue;
            auto* Light = A->FindComponentByClass<ULightComponent>();
            const FName Key = MeshName(A);
            const bool PorchLamp = Light && (Offset.Equals({-213.,0.,241.},20.) ||
                Offset.Equals({-105.,-316.,200.},20.) || Offset.Equals({-273.,235.,168.},20.) ||
                Offset.Equals({-273.,-235.,168.},20.));
            if (!Hall && !PorchLamp && Key != TEXT("SM_WalkableCabin") && Key != TEXT("F_Wreath") &&
                Key != TEXT("F_Garland") && Key != TEXT("TaigaFestive") && Key != TEXT("Sled")) continue;
            if (!Hall) House.Add(FHidden{A,A->IsHidden(),A->GetActorEnableCollision(),Light && Light->IsVisible()});
            A->SetActorHiddenInGame(true);
            A->SetActorEnableCollision(false);
            if (Light) Light->SetVisibility(false);
        }
    }

    static void Destroy(AActor* A)
    {
        if (A && A->GetWorld() && !A->GetWorld()->bIsTearingDown) A->Destroy();
    }

    void Lock(APlayerController* PC, bool Look = true)
    {
        if (Locked.IsValid()) return;
        Locked = PC;
        PC->SetIgnoreMoveInput(true);
        LookLocked = Look;
        if (Look) PC->SetIgnoreLookInput(true);
        if (ACharacter* C = Cast<ACharacter>(PC->GetPawn()))
            C->GetCharacterMovement()->StopMovementImmediately();
    }

    void Unlock()
    {
        if (APlayerController* PC = Locked.Get())
        {
            PC->SetIgnoreMoveInput(false);
            if (LookLocked) PC->SetIgnoreLookInput(false);
        }
        LookLocked=false;
        Locked.Reset();
    }

    // OnWorldPostActorTick runs after the normal camera update. Refresh once
    // on a hard cut so no frame can see the now empty previous location.
    static void Cut(APlayerController* PC)
    {
        if (PC->PlayerCameraManager)
        {
            PC->PlayerCameraManager->SetGameCameraCutThisFrame();
            PC->PlayerCameraManager->UpdateCamera(0.f);
        }
    }

    static void Place(APlayerController* PC, FVector Ground, FRotator Look)
    {
        APawn* Pawn = PC->GetPawn();
        if (!Pawn) return;
        ACharacter* Walker = Cast<ACharacter>(Pawn);
        const double H = Walker ? Walker->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 88.;
        Pawn->ConsumeMovementInputVector();
        Pawn->SetActorLocationAndRotation(Ground + FVector(0.,0.,H+4.),FRotator(0.,Look.Yaw,0.),
                                         false,nullptr,ETeleportType::TeleportPhysics);
        if (Walker)
        {
            Walker->GetCharacterMovement()->StopMovementImmediately();
            Walker->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
        }
        PC->SetControlRotation(Look);
        Cut(PC);
    }

    void RemoveLoft()
    {
        Loft.Reset();
        Destroy(Receiver.Get());
        Receiver.Reset();
        Destroy(Camera.Get());
        Camera.Reset();
    }

    void Transfer(APlayerController* PC)
    {
        // Keep the crossing pose, including lateral offset and free look.
        From = PC->GetControlRotation();
        StartAt = PC->GetPawn()->GetActorLocation();
        RemoveLoft();
        Portal.Transfer();
        UE_LOG(LogTemp,Display,TEXT("WLG_ENTRY crossed pos=%s yaw=%.2f"),*StartAt.ToString(),From.Yaw);
    }

    static FRotator Turn(FRotator A, FRotator B, double Alpha)
    {
        return (A + (B-A).GetNormalized()*Alpha).GetNormalized();
    }

    void BasketCamera(APlayerController* PC, APawn* Pawn)
    {
        const double T=Flow.T;
        const double Down=FMath::SmoothStep(0.,1.16,T);
        const double Lift=FMath::SmoothStep(double(FWLGPrologue::GrabAt),2.56,T);
        const double TurnToStove=FMath::SmoothStep(3.96,5.25,T);
        const double Lean=FMath::SmoothStep(5.41,7.18,T);
        const double Rise=FMath::SmoothStep(8.67,double(FWLGPrologue::StandAt),double(Flow.MotionTime()));
        const FVector Eye=Pawn->GetPawnViewLocation()-Origin;
        FVector P=FMath::Lerp(FVector(383.,-145.,77.),FVector(339.,-194.,142.),Lift);
        FVector AimAt=FMath::Lerp(FVector(429.,-134.,24.),FVector(385.,-170.,117.),Lift);
        AimAt.Z-=3.5*FMath::SmoothStep(double(FWLGPrologue::SnapAt),3.22,T);
        P=FMath::Lerp(P,FVector(330.,-228.,143.),TurnToStove);
        AimAt=FMath::Lerp(AimAt,FVector(434.,-234.,92.),TurnToStove);
        P=FMath::Lerp(P,FVector(363.,-231.,113.),Lean);
        AimAt=FMath::Lerp(AimAt,FVector(461.,-235.,92.),Lean);
        P=FMath::Lerp(P,FVector(Eye.X,Eye.Y,160.),Rise);
        const FRotator Look=Turn((AimAt-P).Rotation(),FRotator(-5.,83.,0.),FMath::SmoothStep(9.26,double(FWLGPrologue::StandAt),double(Flow.MotionTime())));
        Camera->SetActorLocationAndRotation(Origin+FMath::Lerp(Eye,P,Down),Turn(From,Look,Down));
        const double Fov=88.-15.*Down-6.*Lift+13.*TurnToStove-23.*Lean+31.*Rise;
        Camera->GetCameraComponent()->SetFieldOfView(float(Fov));
        if (T==0.) PC->SetViewTarget(Camera.Get());
    }

    void ToMicrophone(APawn* Pawn)
    {
        // Walk down the clear aisle beside the two workstations. Sweep the
        // real capsule so the player remains by the chair when the shot ends.
        const double U=Flow.T/FWLGPrologue::WalkTime;
        const double K=FMath::InterpEaseInOut(0.,1.,U,1.42f);
        const FVector End(StreamSeat.X-32.,StreamSeat.Y,StartAt.Z-Origin.Z);
        const FVector Next=FMath::Lerp(StartAt,Origin+End,K);
        const double Before=(Pawn->GetActorLocation()-StartAt).Size2D();
        Pawn->SetActorLocation(Next,true);
        const FVector Pos=Pawn->GetActorLocation();
        const double Travel=(Pos-StartAt).Size2D();
        const auto Step=[](double Cm) { return FMath::FloorToInt(Cm/63.+.5); };
        if (Step(Travel)>Step(Before) && !WLGRecordings::Foot(Pawn->GetWorld(),false,false))
            Foley.Boot(Pawn->GetWorld(),Step(Travel),.62f);
        const double Phase=Travel*UE_DOUBLE_PI/63.;
        const double Settle=FMath::SmoothStep(.68,1.,U);
        const double Amplitude=FMath::Sin(UE_DOUBLE_PI*U);
        FVector Eye(Pos.X-Origin.X,Pos.Y-Origin.Y,160.);
        Eye+=FVector(1.16*FMath::Sin(Phase),0.,-.92*FMath::Cos(2.*Phase))*Amplitude;
        Eye+=FVector(-23.,0.,3.)*Settle;
        const FVector Monitor=WLGStream::DeskPoint({160.,410.,178.});
        const FRotator Look=Turn(FRotator(-5.,83.,0.),(Monitor-Eye).Rotation(),FMath::SmoothStep(.29,1.,U));
        Camera->SetActorLocationAndRotation(Origin+Eye,Look);
        Camera->GetCameraComponent()->SetFieldOfView(float(88.+6.*Settle));
    }

    void StreamCamera(APlayerController* PC)
    {
        if (!Camera.IsValid()) return;
        const double K = FMath::SmoothStep(1.55,3.8,double(Flow.T)) *
                         (1.-FMath::SmoothStep(10.24,13.16,double(Flow.MotionTime())));
        // Establish the sloping roof and the globe at standing eye height
        // before settling into the chair and pushing in on the chat.
        const double Wide = 1.-FMath::SmoothStep(.78,1.95,double(Flow.T));
        const FVector P = FMath::Lerp(StreamSeat,WLGStream::DeskPoint({122.,323.,116.}),K) +
                          FVector(-55.,0.,37.)*Wide;
        const FVector Aim = WLGStream::DeskPoint(FMath::Lerp(FVector(160.,410.,108.),FVector(104.,406.,108.),K)) +
                            FVector(0.,0.,70.)*Wide;
        Camera->SetActorLocationAndRotation(Origin+P,(Aim-P).Rotation());
        Camera->GetCameraComponent()->SetFieldOfView(float(82.-25.*K+12.*Wide));
        if (Flow.T==0.f && PC->GetViewTarget()!=Camera.Get()) PC->SetViewTargetWithBlend(Camera.Get(),.68f,VTBlend_Cubic);
    }

    void Aim(APlayerController* PC, APawn* Pawn)
    {
        const double T = Flow.T;
        const FVector Eye = Pawn->GetPawnViewLocation();
        const auto Toward = [&](FVector P) { return (Origin+P-Eye).Rotation(); };
        switch (Flow.Beat)
        {
        case EBeat::Loft:
        {
            const double K=FMath::SmoothStep(0.,2.85,T);
            // Glide over the sofa from the TV side, below the rafters.
            const FVector At=FMath::Lerp(FVector(-30.,318.,216.),FVector(18.,233.,182.),K);
            const FVector Target=FMath::Lerp(FVector(365.,-92.,167.),FVector(468.,-196.,116.),K);
            Camera->SetActorLocationAndRotation(Origin+At,(Target-At).Rotation());
            Camera->GetCameraComponent()->SetFieldOfView(float(90.-8.*K));
            break;
        }
        case EBeat::Warm:
            PC->SetControlRotation(Turn(Toward(Embers),Toward(BasketBase+FVector(0.,0.,31.)),
                                        FMath::SmoothStep(2.42,3.67,double(Flow.MotionTime()))));
            break;
        case EBeat::Splinter:
            BasketCamera(PC,Pawn);
            break;
        case EBeat::Desk:
            if (Flow.Hold()) ToMicrophone(Pawn);
            break;
        case EBeat::Broadcast:
            StreamCamera(PC);
            break;
        case EBeat::Opening:
        {
            // Clear the inward sweep of the leaf and centre the walking line.
            const double K = FMath::SmoothStep(0.,.52,T);
            FVector End = Origin + FVector(-355.,0.,0.);
            End.Z = StartAt.Z;
            Pawn->SetActorLocation(FMath::Lerp(StartAt,End,K),false);
            PC->SetControlRotation(Turn(From,FRotator(-6.,180.,0.),K));
            Portal.Open(Flow.T);
            break;
        }
        case EBeat::ReturnLook:
        {
            // Continue the step through the jamb before looking back.
            const double Progress = FMath::Clamp(T/.98,0.,1.);
            if (Progress < 1.)
            {
                FVector P = Pawn->GetActorLocation();
                P.X = StartAt.X - 202.*Progress*(2.-Progress);
                Pawn->SetActorLocation(P,true);
            }
            if (T>=1.) Portal.Close(T-1.);
            const FVector DoorCentre = Origin + FVector(-500.,0.,104.);
            const FRotator Door = (DoorCentre-Eye).Rotation();
            const FRotator Back = Turn(From,Door,FMath::SmoothStep(1.13,2.50,T));
            // The doorway folds away at 4.55 s. Ease into a two-shot of the
            // willow bank and the first stretch of road, in the same world.
            const FRotator Clearing = Toward({-25.,346.,103.});
            PC->SetControlRotation(Turn(Back,Clearing,FMath::SmoothStep(4.42,5.91,T)));
            break;
        }
        default: break;
        }
    }

    bool InReach(const FVector& P) const
    {
        const FVector Local = P-Origin;
        const auto Close = [&](FVector Base, double R)
        {
            return FVector::DistSquared2D(Local,Base) <= R*R;
        };
        switch (Flow.Beat)
        {
        case EBeat::Basket: return Close(BasketBase,160.);
        case EBeat::Desk: return Close(WLGStream::DeskBase,160.) && FMath::Abs(Local.Y-WLGStream::DeskBase.Y)<58.;
        case EBeat::Radio: return Close(RadioBase,126.) && Local.Y> -165.; // outside the bathroom
        case EBeat::Door: return Close({-500.,0.,0.},177.) && FMath::Abs(Local.Y)<93.;
        default: return false;
        }
    }

    bool Seated=false, SofaPrompt=false, SofaUse=false;
    float SofaAge=0.f, RemoteHint=0.f;
    bool SofaRising=false;
    FTransform SofaStart=FTransform::Identity;
    TWeakObjectPtr<APawn> SofaHidden;

    void ClearSofa()
    {
        if (auto* PC=Viewer.Get(); PC && SofaHidden.IsValid())
            PC->HiddenActors.Remove(SofaHidden.Get());
        SofaHidden.Reset();
        SofaRising=Seated=SofaPrompt=false;
    }

    // The cushion faces +Y. Leave the capsule on the walkable side of the
    // sofa and blend just the eyes, so getting up never traps it in the mesh.
    bool Sofa(APlayerController* PC, APawn* Pawn, FVector Local, bool Use, float Dt)
    {
        constexpr float SeatFov=67.f, RemoteAt=.42f;
        const bool Press=Use && !SofaUse;
        SofaUse=Use;
        const bool Free=Flow.Beat==EBeat::Basket || Flow.Beat==EBeat::Radio || Flow.Beat==EBeat::Door ||
                        (Flow.Beat==EBeat::Desk && !Flow.Hold());
        const bool AtCushion=Local.Y>=178. && Local.Y<=304. && FMath::Abs(Local.X-175.)<138.;
        SofaPrompt=!Seated && Free && AtCushion && Local.Z<160. && !Inventory.Busy() && !Inventory.Open &&
            !InReach(Pawn->GetActorLocation()) && PC->GetViewTarget()==Pawn;
        auto& TV=Loft.TV();
        if (!Seated)
        {
            if (!SofaPrompt || !Press) return false;
            Lock(PC);
            // Cover the whole pawn, including any parts outside the hands rig.
            if (!PC->HiddenActors.Contains(Pawn))
            {
                PC->HiddenActors.Add(Pawn);
                SofaHidden=Pawn;
            }
            Seated=true;
            SofaPrompt=false;
            SofaAge=0.f;
            RemoteHint=4.f;
            const FVector Seat(FMath::Clamp(Local.X,105.,245.),148.,111.);
            Camera->SetActorLocationAndRotation(Origin+Seat,(FVector(173.,423.9,135.)-Seat).Rotation());
            Camera->GetCameraComponent()->SetFieldOfView(SeatFov);
            PC->SetViewTargetWithBlend(Camera.Get(),.72f,VTBlend_Cubic);
            UE_LOG(LogTemp,Display,TEXT("WLG_LOFT sofa seated"));
            return true;
        }
        SofaAge+=Dt;
        if (!SofaRising && ((Press && SofaAge>=RemoteAt) || !Free))
        {
            TV.LeaveSeat();
            SofaRising=true;
            SofaStart=Camera->GetActorTransform();
            SofaAge=0.f;
        }
        if (SofaRising)
        {
            // A pending pawn target can enable the first-person coat before
            // the blend reaches the eyes. Drive the sofa camera all the way
            // back instead, including when E interrupts the incoming blend.
            Flow.Held=Use;
            const float K=FMath::SmoothStep(0.f,.56f,SofaAge);
            FMinimalViewInfo Walk;
            Pawn->CalcCamera(0.f,Walk);
            Camera->SetActorLocationAndRotation(
                FMath::Lerp(SofaStart.GetLocation(),Walk.Location,double(K)),
                Turn(SofaStart.Rotator(),Walk.Rotation,K));
            Camera->GetCameraComponent()->SetFieldOfView(FMath::Lerp(SeatFov,Walk.FOV,K));
            if (K>=1.f) PC->SetViewTarget(Pawn);
            // PostActorTick follows the regular camera update. Refresh the
            // cached view before restoring first-person geometry and input.
            if (PC->PlayerCameraManager) PC->PlayerCameraManager->UpdateCamera(0.f);
            if (K<1.f) return true;
            ClearSofa();
            Unlock();
            UE_LOG(LogTemp,Display,TEXT("WLG_LOFT sofa stand"));
            return true;
        }
        RemoteHint=FMath::Max(0.f,RemoteHint-Dt);
        if (!TV.Ready() || SofaAge<RemoteAt) return true;
        auto Key=[&](FKey K){return PC->WasInputKeyJustPressed(K);};
        if (Key(EKeys::F)) TV.SetFullscreen(!TV.Fullscreen());
        else if (Key(EKeys::T)) TV.TogglePower();
        else if (Key(EKeys::Left) || Key(EKeys::MouseScrollDown)) TV.ChangeChannel(-1);
        else if (Key(EKeys::Right) || Key(EKeys::MouseScrollUp)) TV.ChangeChannel(1);
        else return true;
        RemoteHint=2.5f;
        UE_LOG(LogTemp,Display,TEXT("WLG_LOFT TV power=%d full=%d"),int(TV.Powered()),int(TV.Fullscreen()));
        return true;
    }

    // A fixed leaf in the prologue only. Keep the optional aside independent
    // of Flow so walking away or using a quest object is always possible.
    struct FBathDoor
    {
        bool Prompt=false, Tried=false;
        static constexpr float Length=1.38f;
        FVector Start=FVector::ZeroVector;
        FRotator Angle=FRotator::ZeroRotator;
        float Field=90.f;
        FTransform Grip=FTransform::Identity;

        double Time() const { return double(Length-Delay); }
        static double Pulse(double T,double Hit)
        {
            return FMath::SmoothStep(Hit-.10,Hit,T)*(1.-FMath::SmoothStep(Hit+.018,Hit+.137,T));
        }
        float Delay=0.f, Left=0.f, Retry=0.f;
        TWeakObjectPtr<UAudioComponent> Voice;

        static bool Facing(const FVector& Eye,const FVector& Dir)
        {
            // architecture.py: front boards at h=729.7, v=640..740.
            // Ray hit in the recess only, never across the divider or return.
            if (Eye.X<=-160. || Eye.Y>=-168. || Eye.Y<=-294. || Dir.X>=-.18) return false;
            const double D=(-164.7-Eye.X)/Dir.X;
            const FVector Hit=Eye+Dir*D;
            if (D<=166. && Hit.Y>=-287. && Hit.Y<=-192. && Hit.Z>=12. && Hit.Z<=208.) return true;
            // At a steep angle a ray through the brass lever can miss the leaf.
            const double T=(-155.-Eye.X)/Dir.X;
            if (T<=0. || T>166.) return false;
            const FVector Lever=Eye+Dir*T;
            return Lever.Y>=-221. && Lever.Y<=-202. && Lever.Z>=98. && Lever.Z<=104.;
        }

        void Cancel()
        {
            Prompt=false;
            Delay=Left=0.f;
            if (auto* C=Voice.Get(); C && C==WLGRecordings::Bank().Speech.Get())
                WLGRecordings::StopSpeech();
            Voice.Reset();
        }

        void Tick(UWorld* World,FWLGFoley& Fx,float Dt,const FVector& Eye,const FVector& Dir,
                  bool Free,bool Press)
        {
            Prompt=false;
            Retry=FMath::Max(0.f,Retry-Dt);
            if (FVector::DistSquared2D(Eye,FVector(-165.,-240.,0.))>205.*205.) Tried=false;
            auto* Other=WLGRecordings::Bank().Speech.Get();
            if (!Free || (Other && Other!=Voice.Get() && Other->IsPlaying()))
            {
                Cancel();
                return;
            }
            if (Delay>0.f)
            {
                const double Previous=Time();
                Delay=FMath::Max(0.f,Delay-FMath::Min(.08f,Dt));
                for (double Hit : {.55,.86})
                    if (Previous<Hit && Time()>=Hit)
                        if (!WLGRecordings::Fx(World,TEXT("PickClick"),5,Hit<.7 ? .48f : .59f))
                            Fx.FrozenTap(World,0);
                if (Delay==0.f)
                {
                    Voice=WLGRecordings::Play(World,TEXT("VO_12h"),WLGSoundMix::Voice);
                    Left=3.f;
                    if (auto* C=Voice.Get(); C && C->GetSound())
                        Left=FMath::Clamp(C->GetSound()->GetDuration()+.18f,1.8f,3.f);
                }
                return;
            }
            Left=FMath::Max(0.f,Left-Dt);
            if (Tried || Retry>0.f || Left>0.f || !Facing(Eye,Dir)) return;
            Prompt=!Press;
            if (!Press) return;
            Tried=true;
            Retry=6.f;
            Delay=Length;
        }
    };
    FBathDoor Bath;

    // Lean in using the current view, without moving the collision capsule.
    // Reuse the bare hand rig and its world-space grip from the basket shot.
    void TryLever(APlayerController* PC,APawn* Pawn,bool Begin)
    {
        if (Begin)
        {
            PC->GetPlayerViewPoint(Bath.Start,Bath.Angle);
            Bath.Field=PC->PlayerCameraManager ? PC->PlayerCameraManager->GetFOVAngle() : 90.f;
            Lock(PC);
        }
        const double T=Bath.Time();
        const double Pressure=.86*Bath.Pulse(T,.55)+Bath.Pulse(T,.86);
        Bath.Grip=Loft.PressLever(Pressure)*FTransform(Origin);
        const double Lean=FMath::SmoothStep(0.,.425,T)*(1.-FMath::SmoothStep(.98,1.38,T));
        if (Bath.Delay>0.f)
        {
            const FVector Seat=Origin+FVector(-101.+1.45*Pressure,-210.,140.-1.05*Pressure);
            const FVector Target=Origin+FVector(-155.,-214.,105.);
            Camera->SetActorLocationAndRotation(FMath::Lerp(Bath.Start,Seat,Lean),
                Turn(Bath.Angle,(Target-Seat).Rotation(),Lean));
            Camera->GetCameraComponent()->SetFieldOfView(FMath::Lerp(Bath.Field,74.f,float(Lean)));
            if (Begin) PC->SetViewTarget(Camera.Get());
        }
        else
        {
            PC->SetViewTarget(Pawn);
            Unlock();
        }
        if (PC->PlayerCameraManager) PC->PlayerCameraManager->UpdateCamera(0.f);
    }

    void ObserveGlobe(FVector Eye, FRotator View)
    {
        const FVector V = Origin+WLGStream::DeskPoint({160.,425.,191.})-Eye;
        const double Align = FVector::DotProduct(View.Vector(),V.GetSafeNormal());
        if (SawGlobe && Align<.83) LookedAway = true;
        if (Align>.982 && V.SizeSquared()<325.*325.)
        {
            SawGlobe = true;
            if (LookedAway && !Lit) { Loft.SetWindowLit(true); Lit=true; }
        }
    }

    void Speak(UWorld* World, ELine Line)
    {
        if (Line==ELine::Logs && WLGRecordings::Play(World,TEXT("VO_02b"),WLGSoundMix::Voice)) return;
        // 04b was added between the original 04 and 05 in the second take.
        if (Line==ELine::Funny)
        {
            if (WLGRecordings::Play(World,TEXT("VO_04b"),WLGSoundMix::Voice)) return;
        }
        else if (Line!=ELine::None && WLGRecordings::Say(World,int32(Line)-(Line>ELine::Funny ? 1 : 0))) return;
        switch (Line)
        {
        case ELine::Cold:
        case ELine::Logs:
        case ELine::Warn:
        case ELine::Bots:
        case ELine::Funny:
        case ELine::Bye: break;
        case ELine::Where: Foley.Murmur(World,2.51f,1); break;
        case ELine::Recognized: Foley.Murmur(World,1.74f,3); break;
        case ELine::Mill: Foley.Murmur(World,2.30f,2); break;
        case ELine::Chorus:
        case ELine::Gift:
        case ELine::Mittens:
        case ELine::Together: Foley.Chime(World); break;
        case ELine::None: break;
        }
    }

    const TCHAR* Caption() const
    {
        switch (Flow.Line())
        {
        case ELine::Cold: return TEXT("Бр-р… Что-то холодно стало.");
        case ELine::Logs: return TEXT("Пора сходить за дровами в «Десяточку».");
        case ELine::Warn: return TEXT("Чат, я за дровами отойду.");
        case ELine::Bots: return TEXT("Чёрт, опять боты сидят.");
        case ELine::Funny: return TEXT("Очень смешно, чат…");
        case ELine::Bye: return TEXT("Ладно, сидите, скоро вернусь.");
        case ELine::Where: return TEXT("Где я? Лес? А это ещё что такое?");
        case ELine::Chorus: return TEXT("Мы не что! Мы кто! Мы твои чатерсы!");
        case ELine::Recognized: return TEXT("Сразу и не признал…");
        case ELine::Mill: return TEXT("Мне нужно на лесопилку за дровами.");
        case ELine::Gift: return TEXT("Мы пойдём с тобой!");
        case ELine::Mittens: return TEXT("Вот, возьми варежки, чтобы согреться.");
        case ELine::Together: return TEXT("Мы с тобой!");
        default: break;
        }
        return TEXT("");
    }

    const TCHAR* Hint() const
    {
        switch (Flow.Beat)
        {
        case EBeat::Basket: return Near ? TEXT("[ E ]   Взять веточку") : TEXT("Корзина справа от камина");
        case EBeat::Desk: return Flow.Hold() ? TEXT("") : TEXT("Подойти к микрофону у дальнего компьютера");
        case EBeat::Radio: return Near ? TEXT("[ E ]   Взять рацию") : InHall ?
            TEXT("Рация на полке у входной двери") : TEXT("К рации — между диваном и телевизором, затем налево");
        case EBeat::Door: return Near && Flow.T>.7f ? TEXT("[ E ]   Открыть дверь") : TEXT("Подойти к двери рядом с полкой");
        case EBeat::Crossing: return TEXT("[ W ]   Шагнуть за порог");
        case EBeat::Free: return TEXT("");
        default: return TEXT("");
        }
    }

public:
    FWLGRadioCheck RadioCheck;
    bool Inspecting() const { return Loft.Flour.Motion.Active(); }
    bool PickupPoint(FVector& Goal) const
    {
        if (Flow.Beat!=EBeat::Radio || !Receiver.IsValid() || Seated || Inspecting()) return false;
        if (Bath.Prompt || Bath.Delay>0.f || Bath.Left>0.f) return false;
        Goal=Receiver->GetActorLocation()+FVector(0.,0.,27.);
        return true;
    }
    bool Inside() const { return Flow.Inside(); }
    bool Active() const { return Flow.Active(); }
    const FWLGPrologue& Progress() const { return Flow; }
    FWLGFieldKit& Kit() { return Inventory; }
    void Knock(double Raise,double Hit) { Hands.Knock(Raise,Hit); }
    void TakePicks(const FTransform* Grip,double Curl,float Dt) { Hands.TakePicks(Grip,Curl,Dt); }
    FTransform NetPose() const { return Hands.NetPose(); }
    void Decision(APlayerController* PC, bool Lock)
    {
        if (DecisionLock.IsValid() && (!Lock || DecisionLock.Get()!=PC))
        {
            DecisionLock->SetIgnoreLookInput(false);
            DecisionLock.Reset();
        }
        if (Lock && PC && !DecisionLock.IsValid())
        {
            PC->SetIgnoreLookInput(true);
            DecisionLock=PC;
        }
    }
    void MarkCatch(APawn* Pawn)
    {
        if (CatchOwner.Get()==Pawn) return;
        if (CatchOwner.IsValid()) CatchOwner->Tags.Remove(TEXT("WLG_Decision"));
        CatchOwner=Pawn;
        if (Pawn) Pawn->Tags.AddUnique(TEXT("WLG_Decision"));
    }
    bool SwarmReply() const
    {
        const ELine Line=Flow.Line();
        return Line==ELine::Chorus || Line==ELine::Gift || Line==ELine::Mittens || Line==ELine::Together;
    }
    void RangerGift()
    {
        if (Flow.HasNet) return;
        Flow.RangerGift();
        Inventory.Radio=false;
        Inventory.AutoRadio=0.;
        Inventory.Open=false;
        UE_LOG(LogTemp,Display,TEXT("WLG_ENTRY ranger handed over net"));
    }
    void Welcome(bool Preview) { Hands.Welcome(Preview); }
    bool Welcoming() const { return Hands.Welcoming(); }
    bool UsingCamera() const
    {
        return Bath.Delay>0.f || Seated || Inspecting() || Flow.PlayingShot() || Flow.Beat==EBeat::Loft || Flow.Beat==EBeat::Splinter ||
               (Flow.Beat==EBeat::Desk && Flow.Hold());
    }
    void ShowCat(bool Enabled) { Show(Finale, Enabled && !HomePawn.IsValid()); }
    void PreviewRack(bool Enabled)
    {
        // The unfolded prop is retained for the isolated legacy shot only.
        Show(Rack,Enabled);
        Show(Laundry,false);
        Show(Tools,false);
    }

    // Retain the prologue shell across garbage collection on the trail. For
    // Play From Here, start loading the three atlases well before the door.
    void WarmHome()
    {
        if (HomeAssets.IsValid()) return;
        HomeAssets=UAssetManager::GetStreamableManager().RequestAsyncLoad(
            TArray<FSoftObjectPath>{
                FSoftObjectPath(TEXT("/Game/WLG_Story/Props/Loft/SM_WLG_Loft/StaticMeshes/SM_WLG_Loft.SM_WLG_Loft")),
                FSoftObjectPath(TEXT("/Game/WLG_Story/Props/Loft/SM_WLG_Loft/Textures/T_Loft_Brick.T_Loft_Brick")),
                FSoftObjectPath(TEXT("/Game/WLG_Story/Props/Loft/SM_WLG_Loft/Textures/T_Loft_Dusk.T_Loft_Dusk")),
                FSoftObjectPath(TEXT("/Game/WLG_Story/Props/Loft/SM_WLG_Loft/Textures/T_Loft_Grain.T_Loft_Grain"))
            });
    }

    void RestoreHouse(int32 First=0)
    {
        for (int32 I=House.Num()-1; I>=First; --I)
        {
            const FHidden& State=House[I];
            if (AActor* A=State.Actor.Get(); A && A->GetWorld() && !A->GetWorld()->bIsTearingDown)
            {
                A->SetActorHiddenInGame(State.Hidden);
                A->SetActorEnableCollision(State.Collision);
                if (auto* L = A->FindComponentByClass<ULightComponent>()) L->SetVisibility(State.Lit);
            }
        }
        House.SetNum(First);
    }

    // The eye on the far side is on the same axis as Denis at landing.
    // Hide the original apartment only once, then keep the exact set
    // rendered through the window for the whole return sequence.
    static FTransform LandingView()
    {
        const FVector Floor(0.,0.,-6000.);
        const FVector Landing=Floor+FVector(-24.,320.,0.);
        const FVector Aim=Floor+FVector(365.,-92.,105.);
        return FTransform(FRotator(0.,(Aim-Landing).Rotation().Yaw,0.),Landing);
    }

    bool ReturnHome(APlayerController* PC, APawn* Pawn)
    {
        if (!IsValid(PC) || !IsValid(Pawn) || PC->GetPawn()!=Pawn || Inside()) return false;
        if (HomePawn.IsValid()) return HomePawn.Get()==Pawn;
        UWorld* World=Pawn->GetWorld();
        if (!PrepareHome(World)) return false;
        const FTransform View=LandingView();
        const auto* Capsule=Pawn->FindComponentByClass<UCapsuleComponent>();
        const double H=Capsule ? Capsule->GetScaledCapsuleHalfHeight() : 90.;
        // The extra half-leaf and blocker used for the off-axis view must
        // leave the landing before TeleportTo tests the player's capsule.
        Portal.Receive({-500.,0.,-6000.},0.);
        if (!Pawn->TeleportTo(View.GetLocation()+FVector(0.,0.,H+5.),View.Rotator())) return false;
        HomePawn=Pawn;
        Window.Outside(World,{-500.,0.,-6000.});
        Pawn->Tags.AddUnique(TEXT("WLG_FinaleRoom"));
        Pawn->ConsumeMovementInputVector();
        if (auto* Walker=Cast<ACharacter>(Pawn))
        {
            Walker->GetCharacterMovement()->StopMovementImmediately();
            Walker->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
        }
        ShowCat(false);
        TickHome(0.f,0.f);
        PC->SetViewTarget(Pawn);
        PC->SetControlRotation((FVector(365.,-92.,-5895.)-Pawn->GetPawnViewLocation()).Rotation());
        Cut(PC);
        UE_LOG(LogTemp,Display,TEXT("WLG_ENTRY returned to loft at %s"),*Pawn->GetActorLocation().ToString());
        return true;
    }

    bool PrepareHome(UWorld* World)
    {
        if (!World || World->bIsTearingDown || Inside()) return false;
        if (HomeReady) return true;
        const FVector Floor(0.,0.,-6000.);
        const int32 Saved=House.Num();
        UStaticMesh *Door=nullptr, *Cat=nullptr, *Hearth=nullptr;
        for (TActorIterator<AActor> It(World); It; ++It)
        {
            AActor* A=*It;
            const bool Stage=A->ActorHasTag(TEXT("WLG_Apartment")) || A->ActorHasTag(TEXT("WLG_Finale"));
            if (!Stage && !A->ActorHasTag(TEXT("WLG_Dryer")) && !A->ActorHasTag(TEXT("WLG_Home"))) continue;
            if (const auto* C=A->FindComponentByClass<UStaticMeshComponent>())
                if (UStaticMesh* M=C->GetStaticMesh())
                {
                    if (M->GetFName()==TEXT("SM_WLG_Portal")) Door=M;
                    if (M->GetFName()==TEXT("SM_WLG_Cat")) Cat=M;
                    if (M->GetFName()==TEXT("SM_WLG_Hearth")) Hearth=M;
                }
            if (!Stage) continue;
            auto* Light=A->FindComponentByClass<ULightComponent>();
            House.Add(FHidden{A,A->IsHidden(),A->GetActorEnableCollision(),Light && Light->IsVisible()});
            A->SetActorHiddenInGame(true);
            A->SetActorEnableCollision(false);
            if (Light) Light->SetVisibility(false);
        }
        if (!Door || !Loft.Build(World,Floor,/*bVisibleImmediately=*/false) || !Portal.Build(World,Door,Hearth,Floor+FVector(-500.,0.,0.)))
        {
            Portal.Reset();
            Loft.Reset();
            RestoreHouse(Saved);
            UE_LOG(LogTemp,Warning,TEXT("WLG_ENTRY return cancelled before the crossing"));
            return false;
        }
        if (Cat) HomeCat=WLGEntrySet::Spawn(World,Cat,FTransform(FRotator(0.,128.,0.),Floor+FVector(377.,-200.,0.)));
        if (!HomeCat.IsValid()) UE_LOG(LogTemp,Warning,TEXT("WLG_ENTRY missing cat at the stove"));
        Loft.SetWindowLit(true);
        Loft.Tick(0.f,1.f);
        Loft.UpdateMonitors(Flow);
        HomeReady=true;
        return true;
    }

    void Glimpse(APlayerController* PC,const FVector& Sill,float T,float Dt)
    {
        if (!HomeReady || HomePawn.IsValid()) return;
        const FTransform Landing=LandingView();
        // Copy the winter hinge into the room until the crossing.
        Portal.ThroughGlass(FTransform(FRotator(0.,180.,0.))*Landing,T);
        Loft.Tick(Dt,1.f);
        Window.Draw(PC,Sill,Landing);
    }

    AActor* CatAtHome() const { return HomeCat.Get(); }

    void TickHome(float Dt,float Time,float Fuel=0.f)
    {
        if (!HomePawn.IsValid()) return;
        if (Time-Dt<6.f) Portal.Receive({-500.,0.,-6000.},Time);
        Window.Gust(Time);
        Flow.Live+=Dt;
        Loft.Tick(Dt,1.f,100.f,Fuel);
        Loft.UpdateMonitors(Flow);
    }

    void Reset()
    {
        Bath.Cancel();
        ClearSofa();
        Unlock();
        Foley.Reset();
        RadioCheck.Cancel();
        Decision(nullptr,false);
        MarkCatch(nullptr);
        Hands.Reset();
        Portal.Reset();
        RemoveLoft();
        if (HomePawn.IsValid()) HomePawn->Tags.Remove(TEXT("WLG_FinaleRoom"));
        Window.Reset();
        Destroy(HomeCat.Get());
        Destroy(CatCopy.Get());
        RestoreHouse();
        *this = FWLGEntrance{};
    }

    void Skip()
    {
        Bath.Cancel();
        Unlock();
        if (APlayerController* PC = Viewer.Get(); PC && Inside() && PC->GetPawn())
        {
            if (UsingCamera()) PC->SetViewTarget(PC->GetPawn());
            Transfer(PC);
            Place(PC,Origin+FVector(-705.,0.,0.),FRotator(-5.,180.,0.));
        }
        ClearSofa();
        Portal.Reset();
        Foley.Reset();
        Flow.To(EBeat::Free);
        Flow.T=10.f;
        Flow.HasRadio=true;
        PreviewRack(false);
    }

    void Bind(UWorld* World, APlayerController* PC, bool Guide)
    {
        AActor *Start=nullptr, *Fireplace=nullptr;
        UStaticMesh *Door=nullptr, *Hearth=nullptr, *Radio=nullptr, *Cat=nullptr;
        for (TActorIterator<AActor> It(World); It; ++It)
        {
            AActor* A = *It;
            if (A->ActorHasTag(TEXT("WLG_Event=intro"))) Start=A;
            if (A->ActorHasTag(TEXT("WLG_Finale"))) { Finale.Add(A); continue; }
            const bool OnRack = A->ActorHasTag(TEXT("WLG_Dryer"));
            if (!OnRack && !A->ActorHasTag(TEXT("WLG_Apartment"))) continue;
            const FName Key=MeshName(A);
            auto* C=A->FindComponentByClass<UStaticMeshComponent>();
            UStaticMesh* Mesh = C ? C->GetStaticMesh() : nullptr;
            if (!OnRack)
            {
                if (Key==TEXT("SM_WLG_Portal")) Door=Mesh;
                if (Key==TEXT("SM_WLG_Hearth")) { Hearth=Mesh; Fireplace=A; }
                continue;
            }
            A->SetActorHiddenInGame(true);
            A->SetActorEnableCollision(false);
            if (Key==TEXT("SM_WLG_Cat")) Cat=Mesh; // older maps
            else if (Key==TEXT("SM_WLG_Radio")) Radio=Mesh;
            else if (Key==TEXT("SM_WLG_Net")) Tools.Add(A);
            else if (Key==TEXT("SM_WLG_Shirt") || Key==TEXT("SM_WLG_Peg") || Key==TEXT("SM_WLG_Pocket"))
                Laundry.Add(A);
            else
            {
                Rack.Add(A);
            }
        }
        if (Cat && Fireplace && Finale.IsEmpty())
        {
            const FTransform Rug(FRotator(0.,-27.,0.), FVector(147.,74.,1.9));
            CatCopy=WLGEntrySet::Spawn(World,Cat,Rug*Fireplace->GetActorTransform());
            Finale.Add(CatCopy);
        }
        ShowCat(false);
        if (!Hands.Build(World,PC->GetPawn()))
            UE_LOG(LogTemp,Warning,TEXT("WLG_ENTRY missing first-person assets"));
        if (!Start || !Radio || !Hearth)
        {
            UE_LOG(LogTemp,Error,TEXT("WLG_ENTRY incomplete story props, check L_Story"));
            Skip();
            return;
        }
        Anchor=Start->GetActorLocation();
        // Land_Story reaches 14.4 cm above the marker under the bar.
        // Lift the whole set together, keeping the exit on the same path.
        constexpr double FloorHeight=18.;
        Origin=Anchor+FVector(0.,-180.,FloorHeight);
        ClearPorch(World);
        if (FVector::DistSquared2D(PC->GetPawn()->GetActorLocation(),Anchor)>300.*300.)
        {
            Skip(); // Play From Here elsewhere on the map
            return;
        }
        Viewer=PC;
        PreviewRack(false);
        FActorSpawnParameters Params;
        Params.ObjectFlags |= RF_Transient;
        Camera=World->SpawnActor<ACameraActor>(Params);
        Receiver=WLGEntrySet::Spawn(World,Radio,FTransform(Origin+RadioBase));
        if (!Camera.IsValid() || !Receiver.IsValid() || !Loft.Build(World,Origin) ||
            !Portal.Build(World,Door,Hearth,Origin+FVector(-500.,0.,0.),FloorHeight))
        {
            UE_LOG(LogTemp,Error,TEXT("WLG_ENTRY failed to build loft or doorway"));
            Skip();
            return;
        }
        Camera->GetCameraComponent()->bConstrainAspectRatio=false;
        Lock(PC);
        Place(PC,Origin+FireStart,FRotator(-26.,0.,0.));
        if (Guide)
        {
            Aim(PC,PC->GetPawn());
            PC->SetViewTarget(Camera.Get());
            Cut(PC);
        }
        else Flow.To(EBeat::Warm);
        UE_LOG(LogTemp,Display,TEXT("WLG_ENTRY loft"));
    }

    void Present(APlayerController* PC, APawn* Pawn, float Dt, bool View, const FWLGSledRun* Ride = nullptr, bool HideBody=false,
                 bool CanCheck=false, bool AdvanceCheck=false)
    {
        Foley.Tick(Dt);
        const bool Warm=Flow.Beat<=EBeat::Warm && FVector::DistSquared2D(
            Pawn->GetActorLocation(),Origin+Embers)<208.*208.;
        Hands.SetIntroCamera(HideBody || Inside() || UsingCamera());
        const bool Show=View && !UsingCamera() && PC->GetViewTarget()==Pawn;
        const bool Control=Show && !Hands.Welcoming() && !Flow.Hold() &&
            Flow.Beat==EBeat::Free;
        FWLGFieldKit::FInput Input;
        // A held key can produce a stream of pressed events in PIE. Read
        // rising edges even when dialogue owns the keys to prevent leakage.
        uint8 Buttons=0;
        auto Pressed=[&](const FKey& Key,uint8 Bit)
        {
            if (PC->IsInputKeyDown(Key) || PC->WasInputKeyJustPressed(Key)) Buttons|=Bit;
            return (Buttons&Bit)!=0 && (PreviousButtons&Bit)==0;
        };
        Input.Net=Pressed(EKeys::One,1);
        Input.Radio=Pressed(EKeys::Two,2);
        Input.Stow=Pressed(EKeys::X,4);
        Input.Bag=Pressed(EKeys::I,8);
        Input.Swing=Pressed(EKeys::LeftMouseButton,16);
        // Consume edges during dialogue and cutaways too. The choice keys
        // never turn into a delayed jar request when control comes back.
        Input.CanJar=Control && CanCheck && !Inside() && !Ride && Flow.HasNet && !Inventory.Lowered;
        Input.Jar=Pressed(EKeys::Three,32) && Input.CanJar;
        PreviousButtons=Buttons;
        if (Control)
        {
            Input.Decide=PC->IsInputKeyDown(EKeys::R);
            float DX=0.f,DY=0.f;
            if (Input.Decide) PC->GetInputMouseDelta(DX,DY);
            Input.Mouse=DX;
        }
        const bool Listening=Control && CanCheck && Inventory.ShowRadio() && Flow.HasRadio && !Input.Net && !Input.Jar &&
            !Inventory.Lowered && !Inventory.Busy() && !Inventory.Open && !Inventory.Pending &&
            Inventory.Swing>=.75 && !Input.Stow && !Input.Radio && !Input.Bag && !Input.Swing;
        Input.Inspect=RadioCheck.Tick(Pawn->GetWorld(),Dt,Listening,AdvanceCheck,Inventory.AutoRadio>.8);
        const double AgeBefore=Inventory.Age, ResolveBefore=Inventory.Resolve;
        Inventory.Tick(Dt,Flow.HasNet,Flow.HasRadio && Flow.Beat==EBeat::Free,Control,Input);
        if (Inventory.Stroke) WLGRecordings::Fx(Pawn->GetWorld(),TEXT("NetSwing"),3);
        if (Inventory.Busy())
        {
            auto* W=Pawn->GetWorld();
            if (AgeBefore<.29 && Inventory.Age>=.29) WLGRecordings::Fx(W,TEXT("JarLift"),2);
            if (AgeBefore<.44 && Inventory.Age>=.44) WLGRecordings::Fx(W,TEXT("JarOpen"),2);
            auto Hit=[&](double T){return ResolveBefore<T && Inventory.Resolve>=T;};
            if (Inventory.Choice==FWLGFieldKit::EChoice::Free && Hit(.04)) WLGRecordings::Fx(W,TEXT("Release"),3);
            if (Inventory.Choice==FWLGFieldKit::EChoice::Jar && Hit(.67)) WLGRecordings::Fx(W,TEXT("JarClose"),2);
            if (Inventory.Labelling() && Hit(1.10)) WLGRecordings::Fx(W,TEXT("JarLabel"));
            if (Inventory.Labelling() && Hit(1.88)) WLGRecordings::Fx(W,TEXT("JarWrite"));
        }
        Decision(PC,Control && Inventory.Busy() && Input.Decide);
        Hands.Tick(PC,Pawn,Dt,Show,Warm,Inventory,Ride);
        if (Control && (Input.Net || Input.Radio || Input.Stow || Input.Bag || Inventory.Stroke))
            UE_LOG(LogTemp,Display,TEXT("WLG_KIT net=%d radio=%d open=%d stroke=%d"),
                int32(Inventory.ShowNet()),int32(Inventory.ShowRadio()),int32(Inventory.Open),int32(Inventory.Stroke));
        const float Time=Flow.TwigTime();
        if (View && Inside())
        {
            const float Start=Flow.Beat==EBeat::Loft ? 1.f : Flow.Beat==EBeat::Warm ?
                1.f-.54f*FMath::SmoothStep(.65f,3.55f,Flow.T) : .46f;
            const float Heat=Start*(1.f-FMath::SmoothStep(0.f,.57f,Time-FWLGPrologue::ImpactAt));
            Loft.Tick(Dt,Heat,Time);
        }
        if (View && Bath.Delay>0.f && Camera.IsValid())
        {
            const double T=Bath.Time();
            const double Reach=FMath::SmoothStep(.17,.43,T)*(1.-FMath::SmoothStep(1.015,1.28,T));
            const double Close=FMath::SmoothStep(.35,.47,T)*(1.-FMath::SmoothStep(.95,1.08,T));
            Hands.HoldTwig(Bath.Grip,Reach,Close,Camera->GetActorTransform());
        }
        else if (View && Flow.Beat==EBeat::Splinter && Camera.IsValid())
        {
            const double Reach=FMath::SmoothStep(.43,1.13,double(Time))*(1.-FMath::SmoothStep(5.59,6.11,double(Time)));
            const double Curl=FMath::SmoothStep(1.08f,FWLGPrologue::GrabAt,Time)*
                (1.-FMath::SmoothStep(FWLGPrologue::ReleaseAt-.1f,FWLGPrologue::ReleaseAt+.065f,Time));
            Hands.HoldTwig(Loft.TwigGrip(Time)*FTransform(Origin),Reach,Curl,Camera->GetActorTransform());
        }
        else Hands.HoldTwig(FTransform::Identity,0.,0.);
    }

    void Tick(APlayerController* PC, APawn* Pawn, float Dt)
    {
        if (!Active()) { Flow.T=FMath::Min(10.f,Flow.T+Dt); return; }
        if (Inside() && !Camera.IsValid()) { Skip(); return; }
        UWorld* World=Pawn->GetWorld();
        FVector P=Pawn->GetActorLocation();
        FVector Local=P-Origin;
        if (Inside() && (Local.X>565. || Local.X< -610. || FMath::Abs(Local.Y)>455. || Local.Z<0.))
        {
            // Recover a misplaced controller without leaving the loft.
            const bool ExitSide=Flow.Beat>=EBeat::Radio;
            Place(PC,Origin+(ExitSide ? FVector(-355.,0.,0.) : FireStart),FRotator(-15.,ExitSide ? 180. : 0.,0.));
            P=Pawn->GetActorLocation();
            Local=P-Origin;
        }
        FVector Eye;
        FRotator View;
        PC->GetPlayerViewPoint(Eye,View);
        if (Inside() && !UsingCamera()) ObserveGlobe(Eye,View);
        const EBeat Previous=Flow.Beat;
        const ELine Before=Flow.Line();
        const float Old=Flow.T;
        const bool Answer=Flow.Answer, RackVisible=Flow.VisibleRack();
        const bool Crossed=Local.X<=-500. && FMath::Abs(Local.Y)<55. && Local.Z<212.;
        const bool Use=PC->IsInputKeyDown(EKeys::E) || PC->WasInputKeyJustPressed(EKeys::E);
        if (Bath.Delay>0.f)
        {
            Flow.Held=SofaUse=Use;
            Bath.Tick(World,Foley,Dt,Eye-Origin,View.Vector(),true,false);
            TryLever(PC,Pawn,false);
            return;
        }
        const bool BathPress=Use && !SofaUse && !Flow.Held;
        const bool WasLooking=Inspecting();
        const bool Explore=Inside() && !Seated && !Flow.Hold() && PC->GetViewTarget()==Pawn &&
            (Flow.Beat==EBeat::Basket || Flow.Beat==EBeat::Desk || Flow.Beat==EBeat::Radio || Flow.Beat==EBeat::Door);
        if (Loft.Flour.Tick(PC,Eye,View,Dt,Explore,Use))
        {
            if (!WasLooking && Inspecting()) Lock(PC);
            if (WasLooking && !Inspecting()) Unlock();
            Bath.Cancel();
            Flow.Held=SofaUse=Use;
            Near=SofaPrompt=false;
            return;
        }
        if (Inside() && Sofa(PC,Pawn,Local,Use,Dt)) { Bath.Cancel(); return; }
        // A slow first outdoor frame must not propel Denis through the doorway.
        const float Step = Flow.Beat==EBeat::ReturnLook && Flow.T<1.f ? FMath::Min(Dt,1.f/30.f) : Dt;
        if (WLGRecordings::Bank().Advance && Before!=ELine::None)
        {
            if (Previous==EBeat::Meeting) Foley.StopGreeting();
            Flow.Advance();
        }
        Flow.Tick(Step,{Use,InReach(P),Crossed});
        if (Inside()) Loft.UpdateMonitors(Flow);
        InHall=Local.X< -85.;
        Near=InReach(P);
        const bool BathFree=Explore && Previous==Flow.Beat && Flow.Line()==ELine::None &&
            !Near && !SofaPrompt && !Loft.Flour.Prompt && !Hands.Welcoming() &&
            !Inventory.Open && !Inventory.Busy() && Inventory.Toast<=0. && !RadioCheck.Speaking() &&
            !PC->IsMoveInputIgnored() && !PC->IsLookInputIgnored();
        Bath.Tick(World,Foley,Dt,Eye-Origin,View.Vector(),BathFree,BathPress);
        if (Bath.Delay>0.f)
        {
            TryLever(PC,Pawn,true);
            return;
        }
        if (Flow.Beat==EBeat::Desk && Old<FWLGPrologue::WalkTime && !Flow.Hold())
        {
            Unlock();
            PC->SetControlRotation((Origin+StreamSeat-Pawn->GetPawnViewLocation()).Rotation());
            PC->SetViewTargetWithBlend(Pawn,.38f,VTBlend_Cubic);
        }
        if (Previous!=Flow.Beat)
        {
            From=PC->GetControlRotation();
            StartAt=P;
            if (Flow.Hold()) Lock(PC);
            else
            {
                Unlock();
                // Keep the player on the clearing while the sled crosses onto
                // the path. Free look stays available throughout the exchange.
                if (Flow.Beat==EBeat::Notice || Flow.Beat==EBeat::Meeting) Lock(PC,false);
            }
            switch (Flow.Beat)
            {
            case EBeat::Warm:
                PC->SetViewTarget(Pawn);
                Cut(PC);
                break;
            case EBeat::Radio:
            {
                // The divider hides the shelf. Turn into the aisle in front
                // of the TV instead of facing the back of the sofa.
                const FVector Aisle = Local.Y<225. ? FVector(240.,313.,128.) : FVector(-186.,304.,128.);
                PC->SetControlRotation((Origin+Aisle-Pawn->GetPawnViewLocation()).Rotation());
                PC->SetViewTargetWithBlend(Pawn,.74f,VTBlend_Cubic);
                break;
            }
            case EBeat::Door:
                Destroy(Receiver.Get());
                Receiver.Reset();
                break;
            case EBeat::Opening: WLGRecordings::FadeMusic(1.65f); break;
            case EBeat::Crossing: Portal.Open(1.65f); break;
            case EBeat::ReturnLook: Transfer(PC); break;
            case EBeat::Meeting: UE_LOG(LogTemp,Display,TEXT("WLG_ENTRY noticed")); break;
            default: break;
            }
            UE_LOG(LogTemp,Display,TEXT("WLG_ENTRY beat=%d"),int32(Flow.Beat));
        }
        if (Flow.VisibleRack()!=RackVisible) PreviewRack(false);
        Aim(PC,Pawn);
        if (Flow.Line()==ELine::Gift && Before!=ELine::Gift) Welcome(false);
        if (Before!=Flow.Line() && Flow.Line()!=ELine::None)
        {
            UE_LOG(LogTemp,Display,TEXT("WLG_ENTRY line=%s"),Caption());
            Speak(World,Flow.Line());
        }
        if (!Answer && Flow.Answer) Foley.Glass(World);
        if (Previous==Flow.Beat)
        {
            if (Flow.Beat==EBeat::Splinter)
            {
                if (Old<FWLGPrologue::SnapAt && Flow.T>=FWLGPrologue::SnapAt) Foley.Crack(World);
                if (Old<FWLGPrologue::ImpactAt && Flow.T>=FWLGPrologue::ImpactAt) Foley.Quench(World);
            }
            if (Flow.Beat==EBeat::ReturnLook && Old<3.24f && Flow.T>=3.24f) Foley.Portal(World);
        }
    }

    void Draw(UCanvas* Canvas) const
    {
        if (Seated)
        {
            if (SofaRising) return;
            const auto& TV=Loft.TV();
            const bool Full=TV.DrawFullscreen(Canvas);
            const double Width=Canvas->SizeX,Height=Canvas->SizeY;
            if (Full && RemoteHint<=0.f) return;
            if (TV.Ready() && RemoteHint>0.f)
                WLGStream::RawText(Canvas,TV.ChannelName(),{Width*.5,Height*.838},Height*.03,Width*.72,WLGStream::Snow,true,true);
            const TCHAR* Help=!TV.Ready() ? TEXT("[ E ]   Встать") :
                Full ? TEXT("← →   Канал       F   К дивану       E   Встать") :
                TEXT("← →   Канал       T   Вкл. / выкл.       F   На весь экран       E   Встать");
            WLGStream::Text(Canvas,Help,{Width*.5,Height*.91},Height*.029,Width*.89,WLGStream::Snow,true,true);
            return;
        }
        if (Loft.Flour.Draw(Canvas)) return;
        if (Flow.PlayingShot()) Loft.DrawChat(Canvas);
        if ((Hands.Welcoming() && Flow.Beat!=EBeat::Meeting) || Inventory.Busy() || Inventory.Open) return;
        const double W=Canvas->SizeX, H=Canvas->SizeY;
        const bool Aside=Bath.Left>0.f && Flow.Line()==ELine::None;
        const FString Line=Aside ? TEXT("Ой, кто-то заперся внутри") : Caption();
        if (!Line.IsEmpty())
        {
            const bool Reply=SwarmReply();
            WLGStream::Text(Canvas,Line,{W*.5,H*.867},H*.036,W*.88,
                            Reply ? FLinearColor(.74f,.95f,1.f) : WLGStream::Snow,true,true);
        }
        if (Aside || Bath.Delay>0.f || Inventory.Toast>0. || RadioCheck.Speaking()) return;
        const TCHAR* Help=SofaPrompt ? TEXT("[ E ]   Сесть на диван") :
            Bath.Prompt ? TEXT("[ E ]   Попытаться открыть") : Hint();
        WLGStream::Text(Canvas,Help,{W*.5,H*.942},H*.027,W*(Inventory.HasRadio ? .48 : .79),WLGStream::Snow,true,true);
    }
};
