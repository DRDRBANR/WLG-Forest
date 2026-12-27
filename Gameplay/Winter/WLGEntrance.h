#pragma once

#include "Components/LightComponent.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "WLGEntrySet.h"

// In the apartment shot only the camera is underground. The player starts on
// the real snow, in a matching hallway looking through a working door.
class FWLGEntrance
{
    using FGroup = TArray<TWeakObjectPtr<AActor>>;
    FGroup Hall, Rack, Finale;
    TWeakObjectPtr<AActor> Frame, Leaf, Dryer;
    TWeakObjectPtr<APlayerController> Locked;
    enum class EStep { Done, Apartment, Opening, Walk, Outside, Turn };
    EStep Step = EStep::Done;
    FRotator Facing = FRotator::ZeroRotator, TurnFrom = FRotator::ZeroRotator;
    float Elapsed = 0.f, Focus = 0.f, Caption = 0.f;
    bool Through = false, Guided = false, RackReady = false;

    static void Show(const FGroup& Group, bool Visible)
    {
        for (const auto& Ref : Group)
            if (AActor* A = Ref.Get())
            {
                A->SetActorHiddenInGame(!Visible);
                if (A->ActorHasTag(TEXT("WLG_JambWall"))) A->SetActorEnableCollision(Visible);
                if (auto* Light = A->FindComponentByClass<ULightComponent>()) Light->SetVisibility(Visible);
            }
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

    void Advance(EStep Next)
    {
        Step = Next;
        Elapsed = 0.f;
    }

    // Frame local +X points back into the apartment. Arm in the actual
    // opening, then wait until the entire 32 cm capsule has cleared it.
    static bool Crossed(FVector P, bool& Armed)
    {
        if (P.X > 0.) Armed = false;
        if (P.X <= 0. && FMath::Abs(P.Y) < 50. && P.Z > 0. && P.Z < 210.) Armed = true;
        return Armed && P.X <= -45.;
    }

    static double Swing(double Seconds)
    {
        return 99. * FMath::SmoothStep(.08, 1.24, Seconds);
    }

public:
    void Reset()
    {
        Unlock();
        *this = FWLGEntrance{};
    }

    void Bind(UWorld* World, APlayerController* PC)
    {
        AActor* Start = nullptr;
        AActor* Fireplace = nullptr;
        UStaticMesh *Portal = nullptr, *Hearth = nullptr, *Mat = nullptr, *Cat = nullptr;
        for (TActorIterator<AActor> It(World); It; ++It)
        {
            AActor* A = *It;
            if (A->ActorHasTag(TEXT("WLG_Event=intro"))) Start = A;
            if (A->ActorHasTag(TEXT("WLG_Apartment")) || A->ActorHasTag(TEXT("WLG_Dryer")))
            {
                auto* Comp = A->FindComponentByClass<UStaticMeshComponent>();
                UStaticMesh* Mesh = Comp ? Comp->GetStaticMesh() : nullptr;
                if (Mesh)
                {
                    const FName Key = Mesh->GetFName();
                    if (Key == TEXT("SM_WLG_Portal")) Portal = Mesh;
                    if (Key == TEXT("SM_WLG_Hearth")) { Hearth = Mesh; Fireplace = A; }
                    if (Key == TEXT("SM_WLG_Mat")) Mat = Mesh;
                    if (Key == TEXT("SM_WLG_Dryer")) Dryer = A;
                    if (Key == TEXT("SM_WLG_Cat"))
                    {
                        Cat = Mesh;
                        A->SetActorHiddenInGame(true);
                        continue; // Old maps grouped the cat with the laundry.
                    }
                }
            }
            if (A->ActorHasTag(TEXT("WLG_Threshold"))) Hall.Add(A);
            else if (A->ActorHasTag(TEXT("WLG_Dryer"))) Rack.Add(A);
            else if (A->ActorHasTag(TEXT("WLG_Finale"))) Finale.Add(A);
            else continue;
            if (A->ActorHasTag(TEXT("WLG_Prop=PortalFrame"))) Frame = A;
            if (A->ActorHasTag(TEXT("WLG_Prop=PortalLeaf"))) Leaf = A;
            if (A->ActorHasTag(TEXT("WLG_Prop=Dryer"))) Dryer = A;
        }
        if (Cat && Fireplace && Finale.IsEmpty())
        {
            const FTransform Rug(FRotator(0.,-27.,0.), FVector(147.,74.,1.9));
            if (auto* A = WLGEntrySet::Spawn(World, Cat, Rug * Fireplace->GetActorTransform())) Finale.Add(A);
        }
        if (Hall.IsEmpty())
        {
            WLGEntrySet::Build(World, Start, Portal, Hearth, Mat, Frame, Leaf);
            if (Frame.IsValid()) Hall.Add(Frame);
            if (Leaf.IsValid()) Hall.Add(Leaf);
        }
        Show(Finale, false);
        if (!Frame.IsValid() || !Leaf.IsValid() || !Dryer.IsValid())
        {
            Skip();
            return;
        }
        const FVector Local = Frame->GetActorTransform().InverseTransformPosition(PC->GetPawn()->GetActorLocation());
        if (Local.X <= 0. || Local.X > 270. || FMath::Abs(Local.Y) > 150.)
        {
            Skip(); // Play From Here away from the porch
            return;
        }
        Facing = FRotator(-7., Frame->GetActorRotation().Yaw + 180., 0.).GetNormalized();
        Show(Rack, false);
        Show(Hall, true);
        PC->SetControlRotation(Facing);
        Advance(EStep::Apartment);
    }

    void Skip()
    {
        Unlock();
        Advance(EStep::Done);
        Caption = 0.f;
        RackReady = true;
        Show(Hall, false);
        Show(Rack, true);
    }

    bool Inside() const
    {
        return Step == EStep::Apartment || Step == EStep::Opening || Step == EStep::Walk;
    }

    void PreviewRack(bool Enabled) { Show(Rack, Enabled || RackReady); }
    void ShowCat(bool Enabled) { Show(Finale, Enabled); }
    bool HasCaption() const { return Caption > 0.f && Caption <= 2.55f; }
    void TickCaption(float Dt) { Caption = FMath::Max(0.f, Caption - Dt); }

    // Called after the apartment cameras release control. Return true once,
    // when the rack has actually been held in the centre of the player's view.
    bool Tick(APlayerController* PC, APawn* Pawn, float Dt, bool Guide)
    {
        if (Step == EStep::Done) return false;
        if (!Frame.IsValid() || !Leaf.IsValid() || !Dryer.IsValid())
        {
            Skip();
            return false;
        }
        if (Step == EStep::Apartment)
        {
            PC->SetControlRotation(Facing);
            Lock(PC);
            Advance(EStep::Opening);
        }
        Elapsed += Dt;
        if (Step == EStep::Opening)
        {
            FRotator R = Frame->GetActorRotation();
            R.Yaw += Swing(Elapsed);
            Leaf->SetActorRotation(R);
            if (Elapsed >= 1.24f)
            {
                Unlock();
                Advance(EStep::Walk);
            }
            return false;
        }
        if (Step == EStep::Walk)
        {
            const FVector Local = Frame->GetActorTransform().InverseTransformPosition(Pawn->GetActorLocation());
            if (!Crossed(Local, Through)) return false;
            Show(Hall, false);
            Advance(EStep::Outside);
            UE_LOG(LogTemp, Display, TEXT("WLG_ENTRY crossed"));
            return false;
        }
        // Leave a clean beat of forest even if the player backs out through
        // the door or looks sideways before crossing the sill.
        if (!RackReady)
        {
            if (Elapsed < .45f) return false;
            Show(Rack, true);
            RackReady = true;
        }

        FVector Eye;
        FRotator View;
        PC->GetPlayerViewPoint(Eye, View);
        const FVector Aim = Dryer->GetActorLocation() + FVector(0.,0.,84.);
        const FVector Delta = Aim - Eye;
        const double Alignment = FVector::DotProduct(View.Vector(), Delta.GetSafeNormal());
        if (Step == EStep::Outside && Guide && !Guided && Elapsed >= .65f && Alignment < .96 &&
            Delta.SizeSquared() < 850.*850.)
        {
            Guided = true;
            TurnFrom = PC->GetControlRotation();
            Lock(PC);
            Advance(EStep::Turn);
        }
        if (Step == EStep::Turn)
        {
            const double T = FMath::SmoothStep(0., 1.18, double(Elapsed));
            const FRotator Arc = (Delta.Rotation() - TurnFrom).GetNormalized();
            PC->SetControlRotation((TurnFrom + Arc*T).GetNormalized());
            if (T < 1.) return false;
            Unlock();
            Advance(EStep::Outside);
        }
        const bool Looking = Alignment >= .96 && Delta.SizeSquared() < 850.*850. &&
            !Pawn->GetWorld()->LineTraceTestByChannel(Eye, Aim, ECC_Visibility,
                FCollisionQueryParams(SCENE_QUERY_STAT(WLGRackLook), false, Pawn));
        Focus = Looking ? Focus + FMath::Min(Dt, .1f) : 0.f;
        if (Focus < .32f) return false;
        Advance(EStep::Done);
        Caption = 2.85f;
        UE_LOG(LogTemp, Display, TEXT("WLG_ENTRY noticed"));
        return true;
    }
};
