#include "WLGForest.h"

#include "Camera/CameraComponent.h"
#include "CollisionQueryParams.h"
#include "Components/CapsuleComponent.h"
#include "Engine/Engine.h"
#include "Engine/HitResult.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "InputCoreTypes.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Modules/ModuleManager.h"

IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, WLGForest, "WLGForest");

namespace WLGWalk
{
    constexpr float WalkSpeed = 155.0f;
    constexpr float BriskSpeed = 300.0f;
    // The 384 m by 320 m ground is centred on the origin. Leave a safety margin.
    constexpr double LimitX = 18800.0;
    constexpr double LimitY = 15600.0;
    constexpr double SlowZone = 150.0;

    double LimitStep(double Position, double Direction, double Edge)
    {
        if (Position * Direction <= 0.0)
        {
            return Direction;
        }
        return Direction * FMath::Clamp((Edge - FMath::Abs(Position)) / SlowZone, 0.0, 1.0);
    }
}

AWLGWalkMode::AWLGWalkMode()
{
    DefaultPawnClass = AWLGWalker::StaticClass();
    PlayerControllerClass = AWLGWalkController::StaticClass();
}

AWLGWalker::AWLGWalker()
{
    GetCapsuleComponent()->InitCapsuleSize(32.0f, 88.0f);
    BaseEyeHeight = 72.0f;
    bUseControllerRotationYaw = true;
    bUseControllerRotationPitch = false;
    bUseControllerRotationRoll = false;

    UCameraComponent* Eye = CreateDefaultSubobject<UCameraComponent>(TEXT("WalkingCamera"));
    Eye->SetupAttachment(GetCapsuleComponent());
    Eye->SetRelativeLocation(FVector(0, 0, BaseEyeHeight));
    Eye->bUsePawnControlRotation = true;
    Eye->SetFieldOfView(85.0f);

    UCharacterMovementComponent* Move = GetCharacterMovement();
    Move->bOrientRotationToMovement = false;
    Move->MaxWalkSpeed = WLGWalk::WalkSpeed;
    Move->MaxAcceleration = 730.0f;
    Move->GroundFriction = 5.0f;
    Move->BrakingDecelerationWalking = 820.0f;
    Move->MaxStepHeight = 35.0f;
    Move->SetWalkableFloorAngle(45.0f);
    Move->AirControl = 0.11f;
}

void AWLGWalkController::BeginPlay()
{
    Super::BeginPlay();
    if (IsLocalController())
    {
        bShowMouseCursor = false;
        SetInputMode(FInputModeGameOnly());
    }
}

bool AWLGWalkController::FindStartFloor(AWLGWalker& Walker)
{
    const FVector Origin = Walker.GetActorLocation();
    const FCollisionQueryParams Params(SCENE_QUERY_STAT(WLGWalkFloor), true, &Walker);
    FHitResult Hit;
    if (!GetWorld()->LineTraceSingleByChannel(Hit, Origin + FVector(0, 0, 50),
        Origin - FVector(0, 0, 600), ECC_Visibility, Params) || Hit.ImpactNormal.Z < 0.71)
    {
        Walker.GetCharacterMovement()->DisableMovement();
        UE_LOG(LogTemp, Error, TEXT("WLG: no walkable ground at PlayerStart. Check Ground collision."));
        if (GEngine)
        {
            GEngine->AddOnScreenDebugMessage(-1, 25.0f, FColor::Orange,
                TEXT("WLG: Check Ground collision and PlayerStart. R retries. Esc exits."));
        }
        return false;
    }

    Porch = Hit.ImpactPoint + FVector(0, 0, Walker.GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 4.0f);
    PorchView = FRotator(0, Walker.GetActorRotation().Yaw, 0);
    ReturnToPorch(Walker);
    UE_LOG(LogTemp, Display, TEXT("WLG: walk ready at %s"), *Porch.ToString());
    return true;
}

void AWLGWalkController::ReturnToPorch(AWLGWalker& Walker)
{
    UCharacterMovementComponent* Move = Walker.GetCharacterMovement();
    Move->StopMovementImmediately();
    Walker.ConsumeMovementInputVector();
    Walker.SetActorLocationAndRotation(Porch, PorchView, false, nullptr, ETeleportType::TeleportPhysics);
    Move->SetMovementMode(MOVE_Walking);
    SetControlRotation(PorchView);
}

void AWLGWalkController::PostProcessInput(const float DeltaTime, const bool bGamePaused)
{
    Super::PostProcessInput(DeltaTime, bGamePaused);
    if (!IsLocalController() || bGamePaused)
    {
        return;
    }
    if (WasInputKeyJustPressed(EKeys::Escape))
    {
        UKismetSystemLibrary::QuitGame(this, this, EQuitPreference::Quit, false);
        return;
    }
    AWLGWalker* Walker = GetPawn<AWLGWalker>();
    if (!Walker)
    {
        return;
    }

    const bool bReset = WasInputKeyJustPressed(EKeys::R);
    if (InitializedWalker.Get() != Walker || (!bPorchReady && bReset))
    {
        InitializedWalker = Walker;
        bPorchReady = FindStartFloor(*Walker);
        return;
    }
    if (!bPorchReady)
    {
        return;
    }

    const FVector At = Walker->GetActorLocation();
    if (bReset || At.Z < -300.0 || FMath::Abs(At.X) > WLGWalk::LimitX + 200.0 ||
        FMath::Abs(At.Y) > WLGWalk::LimitY + 200.0)
    {
        ReturnToPorch(*Walker);
        return;
    }

    FRotator View = GetControlRotation().GetNormalized();
    if (!IsLookInputIgnored())
    {
        float DX = 0.0f;
        float DY = 0.0f;
        // GetInputMouseDelta already integrates device movement over this frame.
        GetInputMouseDelta(DX, DY);
        View.Yaw = FRotator::NormalizeAxis(View.Yaw + DX * 1.75);
        View.Pitch = FMath::Clamp(View.Pitch + DY * 1.75, -82.0, 82.0);
        View.Roll = 0.0;
        SetControlRotation(View);
    }

    const bool bBrisk = IsInputKeyDown(EKeys::LeftShift) || IsInputKeyDown(EKeys::RightShift);
    UCharacterMovementComponent* Move = Walker->GetCharacterMovement();
    Move->MaxWalkSpeed = FMath::FInterpTo(Move->MaxWalkSpeed,
        bBrisk ? WLGWalk::BriskSpeed : WLGWalk::WalkSpeed, DeltaTime, 6.0f);

    const double Ahead = (IsInputKeyDown(EKeys::W) || IsInputKeyDown(EKeys::Up)) -
                         (IsInputKeyDown(EKeys::S) || IsInputKeyDown(EKeys::Down));
    const double Side = (IsInputKeyDown(EKeys::D) || IsInputKeyDown(EKeys::Right)) -
                        (IsInputKeyDown(EKeys::A) || IsInputKeyDown(EKeys::Left));
    FVector Direction = FRotator(0, View.Yaw, 0).RotateVector(FVector(Ahead, Side, 0).GetSafeNormal());
    Direction.X = WLGWalk::LimitStep(At.X, Direction.X, WLGWalk::LimitX);
    Direction.Y = WLGWalk::LimitStep(At.Y, Direction.Y, WLGWalk::LimitY);
    Walker->AddMovementInput(Direction, 1.0f);
}
