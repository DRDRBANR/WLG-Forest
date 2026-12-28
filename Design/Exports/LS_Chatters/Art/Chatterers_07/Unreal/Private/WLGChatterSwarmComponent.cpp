#include "WLGChatterSwarmComponent.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "GameFramework/Pawn.h"
#include "Materials/MaterialInterface.h"
#include "CollisionQueryParams.h"

namespace WLGSwarm
{
    constexpr int32 MoteCount = 40;
    constexpr int32 Links = 8;
    const FName HookLeft(TEXT("TowHook_L"));
    const FName HookRight(TEXT("TowHook_R"));
    const FName RoleFollow(TEXT("Follow"));
    const FName RoleHover(TEXT("Hover"));
    const FName RoleTow(TEXT("Tow"));
    const FName RoleGuide(TEXT("Guide"));
    constexpr int32 Pullers = 6;
    constexpr float Lifetime = .62f;
    const FName Glow(TEXT("FX_Glow"));
    const FName PalmL(TEXT("FX_Contact_L"));
    const FName PalmR(TEXT("FX_Contact_R"));
    const FName Sparkles(TEXT("FX_Sparkles"));
    float Blend(float Rate, float Dt) { return 1.f - FMath::Exp(-Rate * Dt); }
}

UWLGChatterSwarmComponent::UWLGChatterSwarmComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.TickGroup = TG_PostPhysics;
}

bool UWLGChatterSwarmComponent::CanTow() const
{
    const AActor* A = Sled.Get();
    const AActor* L = Leader.Get();
    if (!A || !L || A == L || A->IsA<APawn>() || A->GetActorEnableCollision()
        || A->GetAttachParentActor() || L->IsAttachedTo(A)) return false;
    const USceneComponent* R = A->GetRootComponent();
    const UPrimitiveComponent* P = Cast<UPrimitiveComponent>(R);
    return R && R->Mobility == EComponentMobility::Movable && (!P || !P->IsSimulatingPhysics());
}

bool UWLGChatterSwarmComponent::Prepare(AActor* InLeader, AActor* InSled)
{
    if (!IsRegistered() || !GetOwner() || !GetOwner()->GetRootComponent() || !GetWorld()
        || !GetWorld()->IsGameWorld() || Positions.Num() || !IsValid(InLeader) || !IsValid(InSled)
        || InLeader->GetWorld() != GetWorld() || InSled->GetWorld() != GetWorld()
        || InSled == GetOwner()) return false;
    Leader = InLeader;
    Sled = InSled;
    if (!CanTow()) { Leader.Reset(); Sled.Reset(); return false; }
    const int32 N = FMath::Clamp(Count, 12, 80);
    Positions.Init(FVector::ZeroVector, N);
    Pulses.Init(0.f, N);
    Roles.Init(NAME_None, N);
    FacingTargets.Init(FVector::ZeroVector, N);
    PreviousVisibility.Init(false, N);
    Heroes.SetNum(N);
    Motes.SetNum(WLGSwarm::MoteCount);
    Transforms.Init(FTransform::Identity, N + Motes.Num() + WLGSwarm::Pullers * WLGSwarm::Links);
    if (GlowMesh && GlowMaterial)
    {
        Lights = NewObject<UInstancedStaticMeshComponent>(GetOwner(), NAME_None, RF_Transient);
        Lights->SetupAttachment(GetOwner()->GetRootComponent());
        Lights->SetMobility(EComponentMobility::Movable);
        Lights->SetStaticMesh(GlowMesh);
        Lights->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Lights->SetGenerateOverlapEvents(false);
        Lights->SetCanEverAffectNavigation(false);
        Lights->SetCastShadow(false);
        Lights->SetMaterial(0, GlowMaterial);
        Lights->NumCustomDataFloats = 2;
        Lights->SetVisibility(false);
        Lights->RegisterComponent();
        Lights->AddInstances(Transforms, false, true, false);
    }
    bWasHidden = InSled->IsHidden();
    InSled->SetActorHiddenInGame(true);
    return true;
}

bool UWLGChatterSwarmComponent::CrossPortal()
{
    if (bCrossed) return Leader.IsValid() && Sled.IsValid();
    if (!CanTow()) return false;
    bCrossed = true;
    Step(0.f, true);
    Sled->SetActorHiddenInGame(false);
    if (IsValid(Lights)) Lights->SetVisibility(true);
    SetComponentTickEnabled(true);
    for (const auto& Ref : Heroes) if (USkeletalMeshComponent* Hero = Ref.Get()) Hero->SetVisibility(true);
    OnSledAppeared.Broadcast();
    return true;
}

void UWLGChatterSwarmComponent::SetInterest(USceneComponent* Point)
{
    Interest.Reset();
    if (bCrossed && !bWhiteout && !bRide && IsValid(Point) && Point->GetWorld() == GetWorld())
        Interest = Point;
}

void UWLGChatterSwarmComponent::SetWhiteout(bool bEnabled)
{
    bWhiteout = bEnabled;
    if (bEnabled)
    {
        Interest.Reset();
        ClearMotes();
        if (IsValid(Lights)) Lights->SetVisibility(false);
    }
}

bool UWLGChatterSwarmComponent::SetRideMode(bool bRiding)
{
    if (!bCrossed || !Sled.IsValid() || !Leader.IsValid()) return false;
    if (bRiding == bRide) return true;
    if (!bRiding && !CanTow()) return false;
    bRide = bRiding;
    Interest.Reset();
    Trail.Reset();
    ClearMotes();
    return true;
}

bool UWLGChatterSwarmComponent::AttachHero(int32 Index, USkeletalMeshComponent* Puppet)
{
    if (!Leader.IsValid() || !Sled.IsValid() || !Heroes.IsValidIndex(Index)) return false;
    auto Restore = [this,Index]()
    {
        if (USkeletalMeshComponent* Old = Heroes[Index].Get()) Old->SetVisibility(PreviousVisibility[Index]);
        Heroes[Index].Reset();
    };
    if (!Puppet) { Restore(); return true; }
    if (Puppet == Heroes[Index].Get()) return true;
    if (!IsValid(Puppet) || Puppet->GetWorld() != GetWorld() || Puppet->Mobility != EComponentMobility::Movable
        || Puppet->IsSimulatingPhysics() || Puppet->GetCollisionEnabled() != ECollisionEnabled::NoCollision
        || Puppet == Leader->GetRootComponent() || Puppet == Sled->GetRootComponent()
        || (Puppet->GetOwner() && Puppet->GetOwner()->IsA<APawn>())) return false;
    for (int32 I=0; I<Heroes.Num(); ++I)
        if (I != Index && Heroes[I].Get() == Puppet) return false;
    Restore();
    PreviousVisibility[Index] = Puppet->IsVisible();
    Puppet->SetVisibility(bCrossed);
    Heroes[Index] = Puppet;
    return true;
}

FVector UWLGChatterSwarmComponent::GetTowPoint(int32 Side) const
{
    const int32 Index = Side == 0 ? 0 : 1;
    return (GetTowGrip(Index, false) + GetTowGrip(Index, true)) * 0.5;
}

FVector UWLGChatterSwarmComponent::GetTowGrip(int32 Index, bool bRightHand) const
{
    if (!bCrossed || bWhiteout || bRide || Index < 0 ||
        Index >= WLGSwarm::Pullers || !Positions.IsValidIndex(Index)) return FVector::ZeroVector;
    const FName Contact = bRightHand ? WLGSwarm::PalmR : WLGSwarm::PalmL;
    if (const USkeletalMeshComponent* Hero = Heroes[Index].Get())
        if (Hero->DoesSocketExist(Contact)) return Hero->GetSocketLocation(Contact);
    return Positions[Index];
}

float UWLGChatterSwarmComponent::GetPulse(int32 Index) const
{
    return Pulses.IsValidIndex(Index) ? Pulses[Index] : 0.f;
}

FName UWLGChatterSwarmComponent::GetAnimationRole(int32 Index) const
{
    const FName Role = GetSwarmRole(Index);
    return Role == WLGSwarm::RoleFollow ? WLGSwarm::RoleHover : Role;
}

FName UWLGChatterSwarmComponent::GetSwarmRole(int32 Index) const
{
    return Roles.IsValidIndex(Index) ? Roles[Index] : FName();
}

FVector UWLGChatterSwarmComponent::GetFacingTarget(int32 Index) const
{
    return FacingTargets.IsValidIndex(Index) ? FacingTargets[Index] : FVector::ZeroVector;
}

void UWLGChatterSwarmComponent::ClearMotes()
{
    for (FMote& M : Motes) M.Remaining = 0.f;
    Budget = 0.f;
}

void UWLGChatterSwarmComponent::UpdateSled(const FVector& Position, bool bSnap, float Dt)
{
    const float Distance = FMath::Clamp(TowDistance, 160.f, 500.f);
    if (bSnap || Trail.IsEmpty())
    {
        Trail.Reset();
        Forward = Leader->GetActorForwardVector().GetSafeNormal2D();
        if (Forward.IsNearlyZero()) Forward = FVector::ForwardVector;
        Trail.Add(Position - Forward * Distance);
        Trail.Add(Position);
    }
    const FVector Offset = Position - Trail.Last();
    if (Offset.SizeSquared2D() >= 144.)
    {
        Forward = Offset.GetSafeNormal2D();
        if (Trail.Num() >= 64) Trail.RemoveAt(0);
        Trail.Add(Position);
    }
    FVector Target = Position;
    FVector Heading = Forward;
    double Left = Distance;
    for (int32 I = Trail.Num()-1; I >= 0; --I)
    {
        const FVector Segment = Trail[I] - Target;
        const double Length = Segment.Size2D();
        if (Length < .01) continue;
        Heading = -Segment.GetSafeNormal2D();
        if (Length >= Left) { Target += Segment * (Left / Length); Left = 0.; break; }
        Target = Trail[I];
        Left -= Length;
    }
    Target -= Heading * Left;
    const FVector Up = FVector::UpVector;
    FCollisionQueryParams Params(SCENE_QUERY_STAT(WLGSwarmGround), false, Leader.Get());
    Params.AddIgnoredActor(Sled.Get());
    FHitResult Hit;
    if (GetWorld()->LineTraceSingleByChannel(Hit, Target+Up*75., Target-Up*350., ECC_Visibility, Params)
        && Hit.ImpactNormal.Z > .55) Target.Z = Hit.ImpactPoint.Z;
    else Target.Z -= LeaderPivotHeight;
    Target.Z += RunnerOffset;
    const float T = bSnap ? 1.f : WLGSwarm::Blend(11.f, Dt);
    AActor* A = Sled.Get();
    A->SetActorLocationAndRotation(FMath::Lerp(A->GetActorLocation(), Target, T),
        FQuat::Slerp(A->GetActorQuat(), Heading.Rotation().Quaternion(), T).GetNormalized(), false);
}

void UWLGChatterSwarmComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* TickFunction)
{
    Super::TickComponent(DeltaTime, TickType, TickFunction);
    if (!bCrossed || DeltaTime <= 0.f) return;
    if (!Leader.IsValid() || !Sled.IsValid()) { StopSwarm(); return; }
    if (!bRide && !CanTow()) { SetRideMode(true); }
    const bool bCut = FVector::DistSquared(Leader->GetActorLocation(), LastPosition) > 1000.*1000.;
    Step(FMath::Min(DeltaTime, .2f), bCut);
}

void UWLGChatterSwarmComponent::Step(float Dt, bool bSnap)
{
    const FVector Origin = Leader->GetActorLocation();
    const FVector Up = FVector::UpVector;
    const int32 N = Positions.Num();
    if (bSnap) ClearMotes();
    LastPosition = Origin;
    Clock += Dt;
    if (!bRide) UpdateSled(Origin, bSnap, Dt);
    const FVector Runner = Sled->GetActorLocation();
    const FVector Axis = Sled->GetActorForwardVector().GetSafeNormal2D();
    const FVector Side = FVector::CrossProduct(Up, Axis);
    const bool bGuide = !bWhiteout && !bRide && Interest.IsValid()
        && FVector::DistSquared(Origin, Interest->GetComponentLocation()) <= 1400.*1400.;
    const bool bDraw = IsValid(Lights);
    auto Draw = [this,bDraw](int32 Index, const FVector& P, float Diameter, float Power, float Type)
    {
        if (!bDraw) return;
        Transforms[Index] = FTransform(FQuat::Identity, P, FVector(FMath::Max(.0001f, Diameter*.01f)));
        Lights->SetCustomDataValue(Index, 0, Power, false);
        Lights->SetCustomDataValue(Index, 1, Type, false);
    };
    for (int32 I=0; I<N; ++I)
    {
        const float Phase = I * 2.39996323f;
        const float T = Phase + Clock * (.98f + .07f*(I%7));
        const FVector Orbit(FMath::Cos(T), FMath::Sin(T), 0.);
        FVector Target;
        float Type = 0.f;
        if (bWhiteout)
        {
            // No directional cues, POI, or hidden trail beyond the player's immediate vicinity.
            Target = Origin + Orbit * (20. + 4.*(I%5)) + Up*(37. + 15.*FMath::Sin(2.f*T));
        }
        else if (!bRide && I < WLGSwarm::Pullers)
        {
            const int32 Row = I/2;
            const double Width = (I%2 ? 1. : -1.) * (18. + Row * 4.);
            Target = Runner + Axis*(79.+Row*27.) + Side*Width + Up*(38.+Row*9.)
                + Orbit*4. + Up*(6.*FMath::Sin(2.f*T));
            Type = 1.f;
        }
        else if (bGuide && I >= WLGSwarm::Pullers && I < WLGSwarm::Pullers + (N-WLGSwarm::Pullers)/2)
        {
            Target = Interest->GetComponentLocation() + Orbit*(22.+5.*(I%4))
                + Up*(12.+20.*FMath::Sin(T*1.6f));
            Type = 2.f;
        }
        else
        {
            Target = Origin + Orbit*(64.+14.*(I%7)) + Up*(35.+44.*FMath::Sin(1.7f*T));
        }
        Roles[I] = Type==1.f ? WLGSwarm::RoleTow : (Type==2.f ? WLGSwarm::RoleGuide : WLGSwarm::RoleFollow);
        const float Ease = bSnap || bWhiteout ? 1.f : WLGSwarm::Blend(Type==1.f ? 12.f : 2.7f+.31f*(I%6), Dt);
        FVector& P = Positions[I];
        P = FMath::Lerp(P, Target, Ease);
        float& Pulse = Pulses[I];
        Pulse = (.80f+.13f*FMath::Sin(T*3.1f)+.07f*FMath::Sin(Phase+Clock*9.1f))
            * (bWhiteout ? .22f : (Type==2.f ? 1.2f : 1.f));
        FacingTargets[I] = Type==1.f ? P - Axis*100. : (Type==2.f ? Interest->GetComponentLocation() : Origin);
        FVector Light = P;
        if (USkeletalMeshComponent* Hero = Heroes[I].Get())
        {
            if (Hero->IsSimulatingPhysics() || Hero->GetCollisionEnabled()!=ECollisionEnabled::NoCollision
                || Hero->Mobility!=EComponentMobility::Movable)
            {
                Hero->SetVisibility(PreviousVisibility[I]);
                Heroes[I].Reset();
            }
            else
            {
                const FVector Aim = (FacingTargets[I]-P).GetSafeNormal2D();
                Hero->SetWorldLocationAndRotation(P, Aim.Rotation(), false);
                if (Hero->DoesSocketExist(WLGSwarm::Glow)) Light = Hero->GetSocketLocation(WLGSwarm::Glow);
            }
        }
        Draw(I, Light, 2.8f+4.4f*Pulse, Pulse, Type);
    }
    if (!bDraw) return;
    for (FMote& M : Motes) M.Remaining = FMath::Max(0.f, M.Remaining-Dt);
    Budget += bWhiteout ? 0.f : Dt*44.f;
    while (Budget >= 1.f)
    {
        Budget -= 1.f;
        FMote& M = Motes[NextMote];
        NextMote = (NextMote + 1) % Motes.Num();
        const int32 I = Sequence % N;
        Sequence = (Sequence+1)%65536;
        M.Origin = Positions[I];
        if (const USkeletalMeshComponent* Hero = Heroes[I].Get())
            if (Hero->DoesSocketExist(WLGSwarm::Sparkles))
                M.Origin = Hero->GetSocketLocation(WLGSwarm::Sparkles);
        M.Velocity = FVector(8.*FMath::Cos(Sequence*2.39f),8.*FMath::Sin(Sequence*2.39f),-12.);
        M.Remaining = WLGSwarm::Lifetime;
    }
    for (int32 I=0; I<Motes.Num(); ++I)
    {
        const FMote& M = Motes[I];
        const float K = M.Remaining / WLGSwarm::Lifetime;
        const FVector P = M.Remaining>0.f ? M.Origin + M.Velocity*(WLGSwarm::Lifetime-M.Remaining) : Origin;
        Draw(N+I, P, .9f*K, K*K, 3.f);
    }
    // Six visual lines. Each ends between the two keyed palm contacts.
    // A close camera can read both hands separately with GetTowGrip.
    const bool bHarness = !bRide && !bWhiteout;
    const USceneComponent* SledRoot = Sled->GetRootComponent();
    for (int32 J=0; J<WLGSwarm::Pullers; ++J)
    {
        const bool bRight = (J % 2) != 0;
        const FName Hook = bRight ? WLGSwarm::HookRight : WLGSwarm::HookLeft;
        const FVector Start = (SledRoot && SledRoot->DoesSocketExist(Hook)) ? SledRoot->GetSocketLocation(Hook)
            : Runner + Axis*46. + Side*(bRight ? 16. : -16.) + Up*22.;
        const FVector Finish = (GetTowGrip(J, false) + GetTowGrip(J, true)) * 0.5;
        // Hands reach towards the sled in recovery, reducing tension.
        const double Reach = FVector::DotProduct(Positions[J]-Finish, Axis);
        const double Sag = Heroes[J].IsValid() ? FMath::Clamp(4.0 + Reach*14.0, 3.0, 18.0) : 9.0;
        const bool bShow = bHarness && FVector::DistSquared(Start, Finish) < 280.*280.;
        for (int32 K=0; K<WLGSwarm::Links; ++K)
        {
            const float Fraction = float(K + 1) / float(WLGSwarm::Links);
            const FVector P = bShow ? FMath::Lerp(Start, Finish, Fraction) - Up*(Sag*Fraction*(1.f-Fraction)) : Origin;
            Draw(N+Motes.Num()+J*WLGSwarm::Links+K, P, bShow ? 1.45f : 0.f,
                bShow ? .55f + .2f*FMath::Sin(Clock*5.f-Fraction*6.f) : 0.f, 4.f);
        }
    }
    Lights->BatchUpdateInstancesTransforms(0, Transforms, true, true, true);
    if (!Lights->IsVisible()) Lights->SetVisibility(true);
}

void UWLGChatterSwarmComponent::StopSwarm()
{
    SetComponentTickEnabled(false);
    if (IsValid(Lights)) Lights->DestroyComponent();
    Lights = nullptr;
    if (!bCrossed && Sled.IsValid()) Sled->SetActorHiddenInGame(bWasHidden);
    for (int32 I=0; I<Heroes.Num(); ++I)
        if (USkeletalMeshComponent* Hero = Heroes[I].Get()) Hero->SetVisibility(PreviousVisibility[I]);
    FacingTargets.Reset(); PreviousVisibility.Reset();
    Leader.Reset(); Sled.Reset(); Interest.Reset();
    Heroes.Reset(); Positions.Reset(); Pulses.Reset(); Roles.Reset(); Trail.Reset(); Motes.Reset(); Transforms.Reset();
    bCrossed = bRide = bWhiteout = false;
    Clock = Budget = 0.f;
    Sequence = NextMote = 0;
}

void UWLGChatterSwarmComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    StopSwarm();
    Super::EndPlay(EndPlayReason);
}
