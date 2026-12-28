#pragma once
#include "WLGContact.h"

#include "CoreMinimal.h"
#include "CollisionQueryParams.h"
#include "Components/StaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/HitResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "WLGDuckProp.h"
#include "WLGDuckShot.h"
#include "WLGRangerVoice.h"
#include "WLGSledRun.h"

// Animate only the three shoreline props. The two ducks attached to the sleds
// remain in their authored pose. The quest owns the clock and the finish line.
class FWLGDuckFlock
{
    struct FBird
    {
        TWeakObjectPtr<AActor> Actor;
        FTransform Home = FTransform::Identity;
        EComponentMobility::Type Mobility = EComponentMobility::Static;
        bool Hidden = false;
        FVector P = FVector::ZeroVector; // feet on the surface, before the hop
        double Yaw = 0., Stride = 0.;
        double Fired = -1.;
        FWLGDuckProp Prop;
        TWeakObjectPtr<UBoxComponent> Contact;
        TWeakObjectPtr<UPointLightComponent> Fill;
    };

    TArray<FBird, TInlineAllocator<3>> Birds;
    FVector Cover = FVector::ZeroVector, Dock = FVector::ZeroVector;
    FWLGDuckShot Shot;
    double Time = 0., StartDistance = 0., NextShot = 1.12;
    int32 Volley = 0;
    bool Active = false;

    static bool IsBird(const AActor* A)
    {
        if (!A->ActorHasTag(TEXT("WLG_Jaeger")) || !A->GetRootComponent()) return false;
        const auto* Mesh = A->FindComponentByClass<UStaticMeshComponent>();
        return Mesh && Mesh->GetStaticMesh() && Mesh->GetStaticMesh()->GetFName()==TEXT("SM_WLG_Duck");
    }

public:
    static void FindCovers(UWorld* World, const FVector& Bank, FVector (&Echo)[3])
    {
        // The baked hides sit on the ice just behind the three thickets.
        // Visit the two eastern ones, then double back to the western bank.
        TArray<FVector,TInlineAllocator<3>> Hides;
        for (TActorIterator<AActor> It(World); It; ++It)
            if (IsBird(*It)) Hides.Add(It->GetActorLocation());
        Hides.Sort([](const FVector& A,const FVector& B) { return A.X<B.X; });
        if (Hides.Num()==3)
        {
            Echo[0] = Hides[1]+FVector(11.,137.,0.);
            Echo[1] = Hides[2]+FVector(56.,130.,0.);
            Echo[2] = Hides[0]+FVector(-25.,140.,0.);
        }
        else
        {
            Echo[0] = Bank+FVector(811.,-289.,-16.);
            Echo[1] = Bank+FVector(1296.,-390.,-16.);
            Echo[2] = Bank+FVector(-685.,-624.,-16.);
        }
    }

    void Reset()
    {
        Shot.Reset();
        for (FBird& B : Birds)
        {
            B.Prop.Reset();
            if (B.Contact.IsValid()) B.Contact->DestroyComponent();
            if (auto* L = B.Fill.Get(); L && L->GetWorld() && !L->GetWorld()->bIsTearingDown)
                L->DestroyComponent();
            AActor* A = B.Actor.Get();
            if (!A || !A->GetWorld() || A->GetWorld()->bIsTearingDown || !A->GetRootComponent()) continue;
            A->SetActorTransform(B.Home);
            A->SetActorHiddenInGame(B.Hidden);
            A->GetRootComponent()->SetMobility(B.Mobility);
        }
        Birds.Reset();
        Time = 0.;
        NextShot = 1.12;
        Volley = 0;
        Active = false;
    }

    void Start(APawn* Pawn, const FVector& Thicket, const FVector& Sled)
    {
        Reset();
        UWorld* World = Pawn ? Pawn->GetWorld() : nullptr;
        if (!World || !World->IsGameWorld() || World->bIsTearingDown) return;
        for (TActorIterator<AActor> It(World); It; ++It)
        {
            if (!IsBird(*It)) continue;
            FBird& B = Birds.AddDefaulted_GetRef();
            B.Actor = *It;
            B.Home = It->GetActorTransform();
            B.Mobility = It->GetRootComponent()->Mobility;
            B.Hidden = It->IsHidden();
            B.P = B.Home.GetLocation();
            B.Yaw = B.Home.Rotator().Yaw;
            It->GetRootComponent()->SetMobility(EComponentMobility::Movable);
            It->SetActorScale3D(B.Home.GetScale3D()*1.34);
            B.Prop.Attach(*It);
            // Short, shadowless bounce from the snow. Keep the bill and the
            // two dark barrels legible in the moon shadow over the bank.
            auto* Light = NewObject<UPointLightComponent>(*It,NAME_None,RF_Transient);
            Light->SetupAttachment(It->GetRootComponent());
            Light->SetMobility(EComponentMobility::Movable);
            Light->SetRelativeLocation(FVector(42.,29.,48.));
            Light->SetIntensityUnits(ELightUnits::Candelas);
            Light->SetAttenuationRadius(129.f);
            Light->SetLightColor(FLinearColor(1.f,.78f,.53f));
            Light->SetCastShadows(false);
            Light->SetIntensity(.72f);
            Light->RegisterComponent();
            B.Fill = Light;
            if (Birds.Num()==3) break;
        }
        Birds.Sort([](const FBird& A, const FBird& B) { return A.P.X < B.P.X; });
        Cover = Thicket;
        Dock = Sled;
        StartDistance = FVector::Dist2D(Pawn->GetActorLocation(),Dock);
        // Stage each hidden bird behind its own section of the western thicket.
        for (int32 I=0; I<Birds.Num(); ++I)
            Birds[I].P = Cover+FVector(105.*(I-1),-67.,0.);
        Active = !Birds.IsEmpty();
        if (Active) Shot.Prepare(Pawn);
        UE_LOG(LogTemp,Display,TEXT("WLG_HUNT ambush ducks=%d"),Birds.Num());
    }

    bool Watched(APlayerController* PC, APawn* Pawn) const
    {
        FVector Eye;
        FRotator View;
        PC->GetPlayerViewPoint(Eye,View);
        for (const auto& B : Birds)
        {
            const auto* A = B.Actor.Get();
            if (!A || A->IsHidden()) continue;
            const FVector Aim = A->GetActorLocation()+FVector(0.,0.,24.);
            const FVector Delta = Aim-Eye;
            if (Delta.SizeSquared()>1800.*1800. ||
                FVector::DotProduct(View.Vector(),Delta.GetSafeNormal())<.935) continue;
            FVector2D Pixel;
            int32 W=0,H=0;
            PC->GetViewportSize(W,H);
            if (!PC->ProjectWorldLocationToScreen(Aim,Pixel,true) ||
                Pixel.X<0. || Pixel.X>=W || Pixel.Y<0. || Pixel.Y>=H) continue;
            FCollisionQueryParams Sight(SCENE_QUERY_STAT(WLGWatchDuck),false,Pawn);
            Sight.AddIgnoredActor(A);
            if (!Pawn->GetWorld()->LineTraceTestByChannel(Eye,Aim,ECC_Visibility,Sight)) return true;
        }
        return false;
    }

    void Tick(APawn* Pawn, float Dt, FWLGRangerVoice& Voice, const FVector* Companion=nullptr)
    {
        if (!Active || !Pawn || Dt<=0.f || !FMath::IsFinite(Dt)) return;
        UWorld* World = Pawn->GetWorld();
        if (!World || World->bIsTearingDown) return;
        const double Step = FMath::Min(.1,double(Dt));
        Time += Step;
        const FVector Player = Pawn->GetActorLocation();
        // Approaching the ducks or turning in place never pulls them onto the road.
        // Once Denis makes progress, pursue from the lake side behind him.
        const bool Pursuing = Time>1.82 && StartDistance-FVector::Dist2D(Player,Dock)>290.;
        const FVector Heading = (Dock-Player).GetSafeNormal2D();
        const FVector Right(-Heading.Y,Heading.X,0.);
        const FVector Eyes = Pawn->GetPawnViewLocation();
        const int32 Shooter = (Volley+2)%Birds.Num();
        const double Miss = Volley%2 ? -1. : 1.;
        const FCollisionQueryParams Query(SCENE_QUERY_STAT(WLGDuckFeet),false,Pawn);
        for (int32 I=0; I<Birds.Num(); ++I)
        {
            FBird& B = Birds[I];
            AActor* A = B.Actor.Get();
            const double Age = Time-.13*I;
            if (!A || A->GetWorld()!=World || Age<=0.) continue;
            if (A->IsHidden()) A->SetActorHiddenInGame(false);
            if (!B.Contact.IsValid()) B.Contact=WLGContact::Box(A->GetRootComponent(),{0,0,19},{15,12,19});
            const double T = FMath::Min(Age,Step);
            FVector Offset = B.P-Player;
            Offset.Z = 0.;
            // Stagger the landing spots around the young fir on the left bank.
            const FVector Spread[] = { FVector(-66.,268.,0.), FVector(49.,224.,0.), FVector(183.,195.,0.) };
            const double Lane = 147.+116.*I+17.*FMath::Sin(2.*Age);
            const FVector Slot = Pursuing ? Player-Heading*(I==1 ? 465. : 338.)-Right*Lane :
                Cover+Spread[I]+FVector(0.,9.*FMath::Sin(2.4*Age),0.);
            FVector To = Slot-B.P;
            To.Z = 0.;
            const double Speed = Pursuing ? 525. : 425.;
            FVector Delta = To.GetClampedToMaxSize(Speed/5.)*(5.*T);
            // Pass around the player's legs, including on a shortcut from the pier.
            const FVector Next = Offset+Delta;
            if (Next.SizeSquared()<119.*119.)
                Delta = (Next.GetSafeNormal()*119.-Offset).GetClampedToMaxSize(Speed*T);
            B.P += Delta;
            const double Run = FMath::Clamp(Delta.Size()/(190.*T),0.,1.);

            // Never dip under the ice or climb a tree when tracing for snow.
            FHitResult Hit;
            const FVector Up(0.,0.,100.);
            if (World->LineTraceSingleByChannel(Hit,B.P+Up,B.P-Up,ECC_Visibility,Query)
                && Hit.GetComponent() && Hit.GetComponent()->ComponentHasTag(TEXT("WLG_SnowGround")))
            {
                const double Z = FMath::Clamp(Hit.ImpactPoint.Z,Cover.Z,Cover.Z+110.);
                B.P.Z += FMath::Clamp(Z-B.P.Z,-160.*T,160.*T);
            }
            // Duck.glb has its bill along +X and its sole at Z=0 in UE.
            // The western gun covers the startled duck. The other two cover
            // Denis. Swing back towards him before the western gun fires.
            FVector Target = Eyes;
            if (I==0 && Companion && Time<1.6)
                Target = FMath::Lerp(*Companion+FVector(0.,0.,32.),Eyes,FMath::SmoothStep(1.11,1.60,Time));
            const FVector Aim = Target-B.P;
            const double Shoulder = FMath::SmoothStep(1.05,1.55,Time) *
                (I==Shooter ? FMath::SmoothStep(0.,.39,NextShot-Time) :
                FMath::SmoothStep(.11,.52,Time-B.Fired));
            // Give the weapon a readable silhouette between shots.
            B.Yaw = FMath::FixedTurn(B.Yaw,Aim.Rotation().Yaw-Shoulder*(37.+5.*FMath::Sin(Age*3.)),480.*T);
            B.Stride += Delta.Size()*.060;
            const double Hop = FMath::Sin(UE_DOUBLE_PI*FMath::Min(1.,Age/.81));
            const double Waddle = Run*(1.-Hop)*FMath::Sin(B.Stride);
            const FRotator Face(13.*Hop*(1.-2.*Age/.81)+2.*Waddle,B.Yaw,7.*Waddle);
            A->SetActorLocationAndRotation(B.P+FVector(0.,0.,168.*Hop+4.*Waddle*Waddle),Face,false);
            const bool Turn = I==Shooter && Time>=NextShot;
            const bool Fire = Turn && Aim.SizeSquared2D()>243.*243.;
            if (Turn)
            {
                ++Volley;
                NextShot = Time+(Fire ? .87 : .21);
                if (Fire) B.Fired = Time;
            }
            const double Kick = FMath::Max(0.,1.-(Time-B.Fired)/.21);
            B.Prop.Pose(FMath::Lerp(FMath::Clamp(Aim.Rotation().Pitch-Face.Pitch,-8.,20.),4.,Shoulder),Kick*Kick);
            if (auto* Light = B.Fill.Get())
                Light->SetIntensity(float(.72+4.1*FMath::Square(Kick*Kick)));
            if (Fire)
            {
                const FVector Start = B.Prop.Muzzle();
                Voice.Shot(World,I,Shot.Fire(Start,Eyes,Miss));
                UE_LOG(LogTemp,Verbose,TEXT("WLG_HUNT volley=%d duck=%d"),Volley,I);
            }
        }
        Shot.Tick(Pawn,Step);
    }

    double Nearest(const FVector& Cart) const
    {
        double Gap=DBL_MAX;
        for (const auto& B : Birds) Gap=FMath::Min(Gap,FVector::Dist2D(Cart,B.P));
        return Birds.IsEmpty() ? 0. : Gap;
    }

    FVector Centre() const
    {
        FVector P=FVector::ZeroVector;
        for (const auto& B : Birds) P+=B.P;
        return Birds.IsEmpty() ? Cover : P/double(Birds.Num());
    }

    void Resume(APawn* Pawn, bool Assisted)
    {
        if (Assisted) Shot.Prepare(Pawn);
        NextShot=Time+.45;
    }

    // Continue from the actual shoreline poses. The birds can run only
    // 5.5 m/s. They brake independently once the last one loses the race.
    void Downhill(APawn* Pawn, double Dt, FWLGRangerVoice& Voice, const FTransform& Cart,
                  const FWLGSledRun& Run, bool Rescue=false)
    {
        if (!Active || Birds.IsEmpty() || Dt<=0.) return;
        UWorld* World=Pawn->GetWorld();
        const double D=FMath::Min(.1,Dt);
        Time+=D;
        const bool Air=Run.Air>=0.;
        if (Run.Air==0.)
        {
            Voice.Flock(World);
            NextShot=Time+.44;
            UE_LOG(LogTemp,Display,TEXT("WLG_DESCENT quacks gap=%.0f"),Nearest(Cart.GetLocation()));
        }
        const int32 Shooter=(Volley+2)%Birds.Num();
        const FVector Forward=Cart.GetUnitAxis(EAxis::X).GetSafeNormal2D();
        const FVector Right(-Forward.Y,Forward.X,0.);
        const FVector Target=Rescue ? Pawn->GetActorLocation() : Cart.GetLocation();
        const FCollisionQueryParams Query(SCENE_QUERY_STAT(WLGRacingDuck),false,Pawn);
        for (int32 I=0; I<Birds.Num(); ++I)
        {
            auto& B=Birds[I];
            AActor* A=B.Actor.Get();
            if (!A) continue;
            const double Hurry=1.-FMath::SmoothStep(.02,.38+.065*I,Run.Air);
            const FVector Lane=Target-Forward*(235.+93.*(I%2))-Right*(115.-125.*I);
            const FVector Step=(Lane-B.P).GetSafeNormal2D()*
                (FMath::Min((548.-12.*I)*D,FVector::Dist2D(Lane,B.P)*D*6.)*Hurry);
            B.P+=Step;
            if (!Step.IsNearlyZero())
            {
                const FVector Up(0.,0.,120.);
                FHitResult Hit;
                if (World->LineTraceSingleByChannel(Hit,B.P+Up,B.P-Up,ECC_Visibility,Query)
                    && Hit.ImpactNormal.Z>.62 && Hit.GetComponent() &&
                    Hit.GetComponent()->ComponentHasTag(TEXT("WLG_SnowGround")))
                    B.P.Z=Hit.ImpactPoint.Z;
            }
            const double Pace=FMath::Min(1.,Step.Size()/(290.*D));
            B.Stride+=Step.Size()*.034;
            const double Bob=FMath::Sin(B.Stride)*Pace;
            const double Lift=FMath::SmoothStep(0.,.39,Run.Air);
            const double Quack=Lift*FMath::Sin(16.*Run.Air+2.1*I);
            const FVector Aim=Target+FVector(0.,0.,93.)-B.P;
            const bool Fire=!Rescue && Run.Air<1.90 && I==Shooter && Time>=NextShot && (Air || Aim.Size2D()>210.);
            if (Fire)
            {
                ++Volley;
                NextShot=Time+(Air ? .55 : .68);
                B.Fired=Time;
            }
            const double Kick=FMath::Square(FMath::Max(0.,1.-(Time-B.Fired)/.23));
            B.Yaw=FMath::FixedTurn(B.Yaw,Aim.Rotation().Yaw+Lift*(I-1)*23.,345.*D);
            const FRotator Face(-5.*Pace+3.*Bob+8.*Lift+4.*Quack+6.*Kick,B.Yaw,12.*Bob);
            A->SetActorLocationAndRotation(B.P+FVector(0.,0.,9.*Bob*Bob+5.*Kick),Face,false);
            const double Pitch=FMath::Lerp(FMath::Clamp(Aim.Rotation().Pitch,-28.,21.),62.+I*7.,Lift);
            B.Prop.Pose(Pitch-Face.Pitch,Kick);
            if (auto* L=B.Fill.Get()) L->SetIntensity(float(.72+5.4*Kick*Kick));
            if (Fire)
            {
                const FVector Origin=B.Prop.Muzzle();
                const FVector End=Air ? Origin+FRotator(Pitch,B.Yaw,0.).Vector()*1100. :
                    Target+Forward*145.+FVector(0.,0.,115.);
                const float Pass=Shot.Fire(Origin,End,Air ? 0. : (Volley%2 ? -1. : 1.));
                Voice.Shot(World,I,Pass,Air);
                UE_LOG(LogTemp,Display,TEXT("WLG_DESCENT shot duck=%d air=%d pitch=%.1f t=%.2f"),
                       I,int32(Air),Pitch,Run.Time);
            }
        }
        if (!Rescue) Shot.Tick(Pawn,D);
    }

    void CeaseFire()
    {
        Shot.Reset();
        UE_LOG(LogTemp,Display,TEXT("WLG_HUNT pickup volleys=%d"),Volley);
    }

    void Finish()
    {
        UE_LOG(LogTemp,Display,TEXT("WLG_HUNT safe volleys=%d"),Volley);
        Reset();
    }
};

