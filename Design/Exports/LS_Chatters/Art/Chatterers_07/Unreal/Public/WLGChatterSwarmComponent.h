#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "WLGChatterSwarmComponent.generated.h"

class AActor;
class UInstancedStaticMeshComponent;
class UMaterialInterface;
class USceneComponent;
class USkeletalMeshComponent;
class UStaticMesh;

DECLARE_DYNAMIC_MULTICAST_DELEGATE(FWLGSwarmPortalEvent);

/** Local story controller. All actors and content are supplied by the level. */
UCLASS(BlueprintType, Blueprintable, ClassGroup=(WLG), meta=(BlueprintSpawnableComponent))
class WLGNATIVEFOREST_API UWLGChatterSwarmComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UWLGChatterSwarmComponent();

    /** Low-poly sphere with 100 cm diameter. One shared mesh for halos and motes. */
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="WLG|Swarm")
    TObjectPtr<UStaticMesh> GlowMesh;

    /** Additive unlit material. PerInstanceCustomData[0] = intensity, [1] = type. */
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="WLG|Swarm")
    TObjectPtr<UMaterialInterface> GlowMaterial;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="WLG|Swarm", meta=(ClampMin="12", ClampMax="80"))
    int32 Count = 32;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="WLG|Swarm", meta=(ClampMin="160", ClampMax="500"))
    float TowDistance = 270.f;

    /** Height of the leader pivot above snow, used if the ground trace misses. */
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="WLG|Swarm")
    float LeaderPivotHeight = 88.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="WLG|Swarm")
    float RunnerOffset = 2.f;

    /** Only supply a dedicated, movable, unattached, collision-free visual sled. */
    UFUNCTION(BlueprintCallable, Category="WLG|Swarm")
    bool Prepare(AActor* InLeader, AActor* InSled);

    /** Call AFTER placing the player in the forest. Idempotent. */
    UFUNCTION(BlueprintCallable, Category="WLG|Swarm")
    bool CrossPortal();

    /** Passing nullptr clears the point of interest. */
    UFUNCTION(BlueprintCallable, Category="WLG|Swarm")
    void SetInterest(USceneComponent* Point);

    UFUNCTION(BlueprintCallable, Category="WLG|Swarm")
    void SetWhiteout(bool bEnabled);

    /** Release the existing sled to the ride controller BEFORE enabling physics. */
    UFUNCTION(BlueprintCallable, Category="WLG|Swarm")
    bool SetRideMode(bool bRiding);

    /** Optional dedicated puppet. Null detaches it without destroying it. */
    UFUNCTION(BlueprintCallable, Category="WLG|Swarm")
    bool AttachHero(int32 Index, USkeletalMeshComponent* Puppet);

    /** World positions for the left/right bridle. No cable simulation. */
    UFUNCTION(BlueprintPure, Category="WLG|Swarm")
    FVector GetTowPoint(int32 Side) const;

    UFUNCTION(BlueprintPure, Category="WLG|Swarm")
    FVector GetTowGrip(int32 Index, bool bRightHand) const;

    UFUNCTION(BlueprintPure, Category="WLG|Swarm")
    float GetPulse(int32 Index) const;

    /** Return Follow, Guide, Tow or None. */
    UFUNCTION(BlueprintPure, Category="WLG|Swarm")
    FName GetSwarmRole(int32 Index) const;

    UFUNCTION(BlueprintPure, Category="WLG|Swarm")
    FVector GetFacingTarget(int32 Index) const;

    /** Return Hover, Guide, Tow or None. Change animation only on transitions. */
    UFUNCTION(BlueprintPure, Category="WLG|Swarm")
    FName GetAnimationRole(int32 Index) const;

    UPROPERTY(BlueprintAssignable, Category="WLG|Swarm")
    FWLGSwarmPortalEvent OnSledAppeared;

    UFUNCTION(BlueprintCallable, Category="WLG|Swarm")
    void StopSwarm();

protected:
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* TickFunction) override;

private:
    struct FMote
    {
        FVector Origin = FVector::ZeroVector;
        FVector Velocity = FVector::ZeroVector;
        float Remaining = 0.f;
    };

    bool CanTow() const;
    void UpdateSled(const FVector& Position, bool bSnap, float Dt);
    void Step(float Dt, bool bSnap);
    void ClearMotes();

    UPROPERTY(Transient)
    TObjectPtr<UInstancedStaticMeshComponent> Lights;

    TWeakObjectPtr<AActor> Leader;
    TWeakObjectPtr<AActor> Sled;
    TWeakObjectPtr<USceneComponent> Interest;
    TArray<TWeakObjectPtr<USkeletalMeshComponent>> Heroes;
    TArray<FVector> Positions;
    TArray<float> Pulses;
    TArray<FName> Roles;
    TArray<FVector> FacingTargets;
    TArray<bool> PreviousVisibility;
    TArray<FVector> Trail;
    TArray<FMote> Motes;
    TArray<FTransform> Transforms;
    FVector LastPosition = FVector::ZeroVector;
    FVector Forward = FVector::ForwardVector;
    float Clock = 0.f;
    float Budget = 0.f;
    int32 NextMote = 0;
    int32 Sequence = 0;
    bool bCrossed = false;
    bool bRide = false;
    bool bWhiteout = false;
    bool bWasHidden = false;
};
