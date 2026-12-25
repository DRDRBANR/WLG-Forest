#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/PlayerController.h"
#include "WLGForest.generated.h"

UCLASS()
class WLGFOREST_API AWLGWalker : public ACharacter
{
    GENERATED_BODY()

public:
    AWLGWalker();
};

UCLASS()
class WLGFOREST_API AWLGWalkController : public APlayerController
{
    GENERATED_BODY()

protected:
    virtual void BeginPlay() override;
    virtual void PostProcessInput(const float DeltaTime, const bool bGamePaused) override;

private:
    bool FindStartFloor(AWLGWalker& Walker);
    void ReturnToPorch(AWLGWalker& Walker);

    TWeakObjectPtr<AWLGWalker> InitializedWalker;
    FVector Porch = FVector::ZeroVector;
    FRotator PorchView = FRotator::ZeroRotator;
    bool bPorchReady = false;
};

UCLASS()
class WLGFOREST_API AWLGWalkMode : public AGameModeBase
{
    GENERATED_BODY()

public:
    AWLGWalkMode();
};
