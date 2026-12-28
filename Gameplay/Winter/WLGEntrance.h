#pragma once

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "WLGEntrySet.h"
#include "WLGFoley.h"
#include "WLGHands.h"
#include "WLGLoft.h"
#include "WLGLaundry.h"
#include "WLGPrologue.h"
#include "WLGStream.h"

// The playable apartment lives on the flat patch of snow behind PlayerStart.
// Only the two moving door parts cross into the clearing with the player.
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
    TWeakObjectPtr<AActor> Dryer, Receiver, CatCopy;
    TWeakObjectPtr<ACameraActor> Camera;
    TWeakObjectPtr<APlayerController> Viewer, Locked;
    FWLGPortal Portal;
    FWLGLoft Loft;
    FWLGLaundry ExtraShirts;
    FWLGHands Hands;
    FWLGFoley Foley;
    FWLGPrologue Flow;
    FVector Anchor = FVector::ZeroVector, Origin = FVector::ZeroVector, StartAt = FVector::ZeroVector;
    FRotator From = FRotator::ZeroRotator;
    double Heading = 0.;
    bool Near = false, SawGlobe = false, LookedAway = false, Lit = false;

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

    void Lock(APlayerController* PC)
    {
        if (Locked.IsValid()) return;
        Locked = PC;
        PC->SetIgnoreMoveInput(true);
        PC->SetIgnoreLookInput(true);
        if (ACharacter* C = Cast<ACharacter>(PC->GetPawn()))
            C->GetCharacterMovement()->StopMovementImmediately();
    }

    void Unlock()
    {
        if (APlayerController* PC = Locked.Get())
        {
            PC->SetIgnoreMoveInput(false);
            PC->SetIgnoreLookInput(false);
        }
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
        const FRotator Look(-5., Heading, 0.);
        const FVector Forward = FRotator(0.,Heading,0.).Vector();
        RemoveLoft();
        Portal.Transfer(FTransform(FRotator(0.,Heading+180.,0.),Anchor + Forward*30.));
        Place(PC,Anchor+Forward*240.,Look);
        From = Look;
        UE_LOG(LogTemp,Display,TEXT("WLG_ENTRY crossed"));
    }

    static FRotator Turn(FRotator A, FRotator B, double Alpha)
    {
        return (A + (B-A).GetNormalized()*Alpha).GetNormalized();
    }

    void StreamCamera(APlayerController* PC)
    {
        if (!Camera.IsValid()) return;
        const double K = FMath::SmoothStep(1.55,3.8,double(Flow.T)) *
                         (1.-FMath::SmoothStep(7.5,9.95,double(Flow.T)));
        const FVector P = FMath::Lerp(FVector(160.,292.,126.),FVector(122.,323.,116.),K);
        const FVector Aim = FMath::Lerp(FVector(160.,410.,108.),FVector(104.,406.,108.),K);
        Camera->SetActorLocationAndRotation(Origin+P,(Aim-P).Rotation());
        Camera->GetCameraComponent()->SetFieldOfView(float(82.-25.*K));
        if (Flow.T==0.f) PC->SetViewTargetWithBlend(Camera.Get(),.68f,VTBlend_Cubic);
    }

    void Aim(APlayerController* PC, APawn* Pawn, bool Guide)
    {
        const double T = Flow.T;
        const FVector Eye = Pawn->GetPawnViewLocation();
        const auto Toward = [&](FVector P) { return (Origin+P-Eye).Rotation(); };
        switch (Flow.Beat)
        {
        case EBeat::Loft:
        {
            const double K=FMath::SmoothStep(0.,2.85,T);
            // Start beyond the table, with both kitchen and broadcasting desk in view.
            const FVector At=FMath::Lerp(FVector(-334.,-98.,176.),FVector(-229.,-87.,159.),K);
            const FVector Target=FMath::Lerp(FVector(446.,38.,132.),FVector(466.,0.,86.),K);
            Camera->SetActorLocationAndRotation(Origin+At,(Target-At).Rotation());
            Camera->GetCameraComponent()->SetFieldOfView(float(84.-6.*K));
            break;
        }
        case EBeat::Warm:
            PC->SetControlRotation(Turn(Toward({461.,0.,87.}),Toward({431.,102.,31.}),
                                        FMath::SmoothStep(2.42,3.67,T)));
            break;
        case EBeat::Splinter:
        {
            const FRotator Basket = Toward({421.,102.,34.+42.*FMath::SmoothStep(.18,.95,T)});
            const FRotator Lift = Turn(From,Basket,FMath::SmoothStep(0.,.42,T));
            PC->SetControlRotation(Turn(Lift,Toward({160.,406.,110.}),FMath::SmoothStep(5.1,6.8,T)));
            break;
        }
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
            Portal.Close(T);
            const FRotator Door(-13.,Heading-180.,0.);
            const FRotator Back = Turn(From,Door,FMath::SmoothStep(.31,1.53,T));
            const FRotator RackView = (Dryer->GetActorLocation()+FVector(0.,0.,84.)-Eye).Rotation();
            PC->SetControlRotation(Guide ? Turn(Back,RackView,FMath::SmoothStep(3.68,4.94,T)) : Back);
            break;
        }
        default: break;
        }
    }

    bool InReach(const FVector& P) const
    {
        const auto Close = [&](double X, double Y, double R)
        {
            return FVector::DistSquared2D(P,Origin+FVector(X,Y,0.)) <= R*R;
        };
        switch (Flow.Beat)
        {
        case EBeat::Basket: return Close(431.,102.,190.);
        case EBeat::Desk: return Close(160.,397.,211.) && P.Y>Origin.Y+180.;
        case EBeat::Radio: return Close(-468.,-113.,151.);
        case EBeat::Door: return Close(-500.,0.,177.) && FMath::Abs(P.Y-Origin.Y)<93.;
        case EBeat::Shirt:
        case EBeat::Net: return Dryer.IsValid() && FVector::DistSquared2D(P,Dryer->GetActorLocation())<172.*172.;
        default: return false;
        }
    }

    void ObserveGlobe(FVector Eye, FRotator View)
    {
        const FVector V = Origin+FVector(160.,425.,191.)-Eye;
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
        switch (Line)
        {
        case ELine::Cold: Foley.Murmur(World,1.85f,0); break;
        case ELine::Empty: Foley.Murmur(World,2.1f,2); break;
        case ELine::Warn: Foley.Murmur(World,1.72f,3); break;
        case ELine::Here: Foley.Murmur(World,1.24f,1); break;
        case ELine::Logs: Foley.Murmur(World,3.53f,4); break;
        case ELine::Found: Foley.Murmur(World,1.22f,2); break;
        case ELine::Bought: Foley.Murmur(World,1.53f,3); break;
        case ELine::None: break;
        }
    }

    const TCHAR* Caption() const
    {
        switch (Flow.Line())
        {
        case ELine::Cold: return TEXT("Бр-р… Что-то холодно стало.");
        case ELine::Empty: return TEXT("Дрова кончились. Даже щепки не осталось.");
        case ELine::Warn: return TEXT("Надо за дровами. Сейчас чат предупрежу.");
        case ELine::Here: return TEXT("Чат, вы тут?");
        case ELine::Logs: return TEXT("Ну, боты, посидите пока. Я на минутку. За дровами.");
        case ELine::Found: return TEXT("Ах, вот где она!");
        case ELine::Bought: return TEXT("А я ещё одну купил.");
        default: break;
        }
        if (Flow.PlayingShot() && Flow.Answer && Flow.T<5.8f) return TEXT("В чате   •   1001");
        return TEXT("");
    }

    const TCHAR* Hint() const
    {
        switch (Flow.Beat)
        {
        case EBeat::Basket: return Near ? TEXT("[ E ]   Проверить корзину") : TEXT("Корзина справа от камина");
        case EBeat::Desk: return Near ? TEXT("[ E ]   Вернуться к стриму") : TEXT("Подойти к компьютеру справа от камина");
        case EBeat::Radio: return Near ? TEXT("[ E ]   Взять рацию") : TEXT("Рация на полке у выхода");
        case EBeat::Door: return Near && Flow.T>.7f ? TEXT("[ E ]   Открыть дверь") : TEXT("Подойти к двери напротив камина");
        case EBeat::Crossing: return TEXT("[ W ]   Шагнуть за порог");
        case EBeat::Notice: return Flow.T>1.5f ? TEXT("Осмотреться у тропы") : TEXT("");
        case EBeat::Shirt: return Flow.T<5.25f ? TEXT("") : Near ? TEXT("[ E ]   Снять клетчатую рубашку") : TEXT("Подойти к сушилке");
        case EBeat::Net: return Flow.T<.52f ? TEXT("") : Near ? TEXT("[ E ]   Взять сачок") : TEXT("Забрать сачок с сушилки");
        case EBeat::Equipped: return Flow.T<1.2f ? TEXT("Автосохранение   •   Не та хата") :
            Flow.T>2.25f ? TEXT("ЛКМ   Взмах сачком      ПКМ   Поднять рацию") : TEXT("");
        case EBeat::Free: return Flow.T<6.f ? TEXT("ЛКМ   Взмах сачком      ПКМ   Поднять рацию") : TEXT("");
        default: return TEXT("");
        }
    }

public:
    bool Inside() const { return Flow.Inside(); }
    bool Active() const { return Flow.Active(); }
    bool UsingCamera() const { return Flow.PlayingShot() || Flow.Beat==EBeat::Loft; }
    void ShowCat(bool Enabled) { Show(Finale, Enabled); }
    void PreviewRack(bool Enabled)
    {
        const bool Visible = Enabled || Flow.VisibleRack();
        Show(Rack,Visible);
        ExtraShirts.Show(Visible);
        Show(Laundry,Visible && (Enabled || Flow.Beat<EBeat::Net));
        Show(Tools,!Enabled && Visible && Flow.Beat==EBeat::Net);
    }

    void RestoreHouse()
    {
        for (const FHidden& State : House)
            if (AActor* A=State.Actor.Get(); A && A->GetWorld() && !A->GetWorld()->bIsTearingDown)
            {
                A->SetActorHiddenInGame(State.Hidden);
                A->SetActorEnableCollision(State.Collision);
                if (auto* L = A->FindComponentByClass<ULightComponent>()) L->SetVisibility(State.Lit);
            }
        House.Reset();
    }

    void Reset()
    {
        Unlock();
        Foley.Reset();
        Hands.Reset();
        ExtraShirts.Reset();
        Portal.Reset();
        RemoveLoft();
        Destroy(CatCopy.Get());
        RestoreHouse();
        *this = FWLGEntrance{};
    }

    void Skip()
    {
        Unlock();
        if (APlayerController* PC = Viewer.Get(); PC && Inside() && PC->GetPawn())
        {
            if (UsingCamera()) PC->SetViewTarget(PC->GetPawn());
            Transfer(PC);
        }
        Portal.Reset();
        Foley.Reset();
        Flow.To(EBeat::Free);
        Flow.T=10.f;
        Flow.HasNet=Flow.HasRadio=true;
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
                if (Key==TEXT("SM_WLG_Dryer")) Dryer=A;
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
        if (!Start || !Dryer.IsValid() || !Radio || Tools.IsEmpty() || Laundry.IsEmpty() || !Hearth)
        {
            UE_LOG(LogTemp,Error,TEXT("WLG_ENTRY incomplete story props, check L_Story"));
            Skip();
            return;
        }
        Anchor=Start->GetActorLocation();
        Origin=Anchor+FVector(-635.,0.,6.);
        Heading=Start->GetActorRotation().Yaw+63.;
        ClearPorch(World);
        if (!ExtraShirts.Build(World,Dryer.Get()))
            UE_LOG(LogTemp,Warning,TEXT("WLG_ENTRY extra laundry unavailable"));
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
        Receiver=WLGEntrySet::Spawn(World,Radio,FTransform(Origin+FVector(-468.,-113.,98.)));
        if (!Camera.IsValid() || !Receiver.IsValid() || !Loft.Build(World,Origin) ||
            !Portal.Build(World,Door,Hearth,Origin+FVector(-500.,0.,0.)))
        {
            UE_LOG(LogTemp,Error,TEXT("WLG_ENTRY failed to build loft or doorway"));
            Skip();
            return;
        }
        Camera->GetCameraComponent()->bConstrainAspectRatio=false;
        Lock(PC);
        Place(PC,Origin+FVector(325.,0.,0.),FRotator(-26.,0.,0.));
        if (Guide)
        {
            Aim(PC,PC->GetPawn(),Guide);
            PC->SetViewTarget(Camera.Get());
            Cut(PC);
        }
        else Flow.To(EBeat::Warm);
        UE_LOG(LogTemp,Display,TEXT("WLG_ENTRY loft"));
    }

    void Present(APlayerController* PC, APawn* Pawn, float Dt, bool View)
    {
        Foley.Tick(Dt);
        const bool Warm=(Flow.Beat==EBeat::Splinter && Flow.T<1.6f) ||
            (Flow.Beat<=EBeat::Basket && FVector::DistSquared2D(
                Pawn->GetActorLocation(),Origin+FVector(461.,0.,0.))<208.*208.);
        Hands.Tick(PC,Pawn,Dt,View && !UsingCamera() && PC->GetViewTarget()==Pawn,
                   Warm,Flow.HasRadio,Flow.HasNet,Flow.Beat>=EBeat::Net);
        if (View && Inside())
        {
            const float Heat=Flow.Beat==EBeat::Loft ? 1.f : Flow.Beat==EBeat::Warm ? 1.f-.78f*FMath::SmoothStep(.65f,3.55f,Flow.T) :
                Flow.Beat==EBeat::Basket ? .22f :
                Flow.Beat==EBeat::Splinter ? .22f*(1.f-FMath::SmoothStep(.05f,1.3f,Flow.T)) : 0.f;
            const float Chip=Flow.Beat<EBeat::Splinter ? 0.f : Flow.Beat==EBeat::Splinter ?
                FMath::Clamp((Flow.T-.18f)/1.44f,0.f,1.f) : 1.f;
            const FVector Eye=Pawn->GetPawnViewLocation();
            FVector Palm;
            if (Flow.Beat==EBeat::Splinter && Hands.RightPalm(Palm))
                Loft.Tick(Dt,Heat,Chip,Eye+(Palm-Eye)*.425-Origin);
            else Loft.Tick(Dt,Heat,Chip);
        }
    }

    void Tick(APlayerController* PC, APawn* Pawn, float Dt, bool Guide)
    {
        if (!Active()) { Flow.T=FMath::Min(10.f,Flow.T+Dt); return; }
        if (!Dryer.IsValid() || (Inside() && !Camera.IsValid())) { Skip(); return; }
        UWorld* World=Pawn->GetWorld();
        FVector P=Pawn->GetActorLocation();
        FVector Local=P-Origin;
        if (Inside() && (Local.X>565. || Local.X< -610. || FMath::Abs(Local.Y)>455. || Local.Z<0.))
        {
            // R on the walk controller resets to the old exterior PlayerStart.
            const bool ExitSide=Flow.Beat>=EBeat::Radio;
            Place(PC,Origin+FVector(ExitSide ? -355. : 325.,0.,0.),FRotator(-15.,ExitSide ? 180. : 0.,0.));
            P=Pawn->GetActorLocation();
            Local=P-Origin;
        }
        FVector Eye;
        FRotator View;
        PC->GetPlayerViewPoint(Eye,View);
        if (Inside() && !UsingCamera()) ObserveGlobe(Eye,View);
        bool Looking=false;
        if (Flow.Beat==EBeat::Notice)
        {
            const FVector Aim=Dryer->GetActorLocation()+FVector(0.,0.,84.);
            const FVector Delta=Aim-Eye;
            Looking=FVector::DotProduct(View.Vector(),Delta.GetSafeNormal())>=.96 &&
                Delta.SizeSquared()<850.*850. && !World->LineTraceTestByChannel(Eye,Aim,ECC_Visibility,
                    FCollisionQueryParams(SCENE_QUERY_STAT(WLGRackLook),false,Pawn));
        }
        const EBeat Previous=Flow.Beat;
        const ELine Before=Flow.Line();
        const float Old=Flow.T;
        const bool Answer=Flow.Answer, RackVisible=Flow.VisibleRack();
        const bool Crossed=Local.X<=-500. && FMath::Abs(Local.Y)<55. && Local.Z<212.;
        const bool Use=PC->IsInputKeyDown(EKeys::E) || PC->WasInputKeyJustPressed(EKeys::E);
        Flow.Tick(Dt,{Use,InReach(P),Crossed,Looking});
        Near=InReach(P);
        if (Previous!=Flow.Beat)
        {
            From=PC->GetControlRotation();
            StartAt=P;
            if (Flow.Hold()) Lock(PC); else Unlock();
            switch (Flow.Beat)
            {
            case EBeat::Warm:
                PC->SetViewTarget(Pawn);
                Cut(PC);
                break;
            case EBeat::Radio:
                PC->SetControlRotation((Origin+FVector(-468.,-113.,106.)-Pawn->GetPawnViewLocation()).Rotation());
                PC->SetViewTargetWithBlend(Pawn,.74f,VTBlend_Cubic);
                break;
            case EBeat::Door:
                Destroy(Receiver.Get());
                Receiver.Reset();
                Foley.Radio(World);
                break;
            case EBeat::Crossing: Portal.Open(1.65f); break;
            case EBeat::ReturnLook: Transfer(PC); break;
            case EBeat::Shirt: UE_LOG(LogTemp,Display,TEXT("WLG_ENTRY noticed")); break;
            case EBeat::Net:
            case EBeat::Equipped: PreviewRack(false); break;
            default: break;
            }
            UE_LOG(LogTemp,Display,TEXT("WLG_ENTRY beat=%d"),int32(Flow.Beat));
        }
        if (Flow.VisibleRack()!=RackVisible) PreviewRack(false);
        Aim(PC,Pawn,Guide);
        if (Before!=Flow.Line()) Speak(World,Flow.Line());
        if (!Answer && Flow.Answer) Foley.Glass(World);
        if (Previous==Flow.Beat)
        {
            if (Flow.Beat==EBeat::Splinter && Old<.94f && Flow.T>=.94f) Foley.Crack(World);
            if (Flow.Beat==EBeat::ReturnLook && Old<2.24f && Flow.T>=2.24f) Foley.Portal(World);
            if (Flow.Beat==EBeat::Equipped && Old<1.30f && Flow.T>=1.30f) Foley.Glass(World);
        }
    }

    void Draw(UCanvas* Canvas, APlayerController* PC) const
    {
        if (Inside() && Flow.Beat!=EBeat::Loft) WLGStream::Draw(Canvas,PC,Origin,Flow);
        const double W=Canvas->SizeX, H=Canvas->SizeY;
        const FString Line=Caption();
        if (!Line.IsEmpty())
        {
            const bool Reply=Flow.PlayingShot() && Flow.Line()==ELine::None;
            WLGStream::Text(Canvas,Line,{W*.5,H*.808},H*.036,W*.88,
                            Reply ? WLGStream::Mint : WLGStream::Snow,true,true);
        }
        WLGStream::Text(Canvas,Hint(),{W*.5,H*.912},H*.027,W*.84,FLinearColor(1.f,.82f,.55f),true,true);
    }
};
