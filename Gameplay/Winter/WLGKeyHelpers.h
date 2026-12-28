#pragma once

#include "WLGSwarm.h"
#include "WLGFrozenKey.h"

// Three members of Denis' chat enter the player's view before Ira's lights
// appear. Keep both hands on the same button as it moves, even at a new FOV.
struct FWLGKeyHelpers
{
    TWeakObjectPtr<AActor> Rig;
    TWeakObjectPtr<USkeletalMeshComponent> Wings[3];
    TWeakObjectPtr<UPointLightComponent> Light;
    double Height=1.;

    void Reset()
    {
        if (auto* A=Rig.Get(); A && A->GetWorld() && !A->GetWorld()->bIsTearingDown) A->Destroy();
        *this=FWLGKeyHelpers{};
    }

    void Prepare(UWorld* W)
    {
        Reset();
        auto* Mesh=Cast<USkeletalMesh>(FWLGSwarm::Chatter(TEXT("EmberGold")).TryLoad());
        auto* Clip=Cast<UAnimSequence>(FWLGSwarm::Chatter(TEXT("EmberGold"),TEXT("Tow")).TryLoad());
        if (!Mesh || !Clip || Clip->GetPlayLength()<=0.) return;
        FActorSpawnParameters Params;
        Params.ObjectFlags|=RF_Transient;
        AActor* Owner=W->SpawnActor<AActor>(Params);
        if (!Owner) return;
        Rig=Owner;
        auto* Root=NewObject<USceneComponent>(Owner,NAME_None,RF_Transient);
        Root->SetMobility(EComponentMobility::Movable);
        Owner->SetRootComponent(Root);
        Root->RegisterComponent();
        auto* Fill=NewObject<UPointLightComponent>(Owner,NAME_None,RF_Transient);
        Owner->AddInstanceComponent(Fill);
        Fill->SetupAttachment(Root);
        Fill->SetMobility(EComponentMobility::Movable);
        Fill->SetCastShadows(false);
        Fill->SetIntensityUnits(ELightUnits::Candelas);
        Fill->SetLightColor(FLinearColor(1.f,.72f,.38f));
        Fill->SetAttenuationRadius(132.f);
        Fill->SetIntensity(0.f);
        Fill->RegisterComponent();
        Light=Fill;
        Height=FMath::Max(.1,2.*Mesh->GetImportedBounds().BoxExtent.Z);
        for (int I=0;I<3;++I)
        {
            auto* C=NewObject<USkeletalMeshComponent>(Owner,NAME_None,RF_Transient);
            Owner->AddInstanceComponent(C);
            C->SetupAttachment(Root);
            C->SetMobility(EComponentMobility::Movable);
            C->SetCanEverAffectNavigation(false);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetGenerateOverlapEvents(false);
            C->SetCastShadow(false);
            C->SetVisibleInRayTracing(false);
            C->SetSkinnedAssetAndUpdate(Mesh);
            C->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
            C->SetVisibility(false);
            C->RegisterComponent();
            C->PlayAnimation(Clip,true);
            C->SetPosition(FMath::Fmod(.27f*I,Clip->GetPlayLength()),false);
            C->SetPlayRate(1.09f+.07f*I);
            Wings[I]=C;
        }
        UE_LOG(LogTemp,Display,TEXT("WLG_STORM helpers ready=3 height=%.3f"),Height);
    }

    void Push(APlayerController* PC,const FWLGBlizzard& Q)
    {
        if (!Rig.IsValid() || Q.Assist<=0.) return;
        int32 W=0,H=0;
        PC->GetViewportSize(W,H);
        if (!W || !H) return;
        FVector Eye,Unused,Ray;
        FRotator View;
        PC->GetPlayerViewPoint(Eye,View);
        if (!PC->DeprojectScreenPositionToWorld(.5f*W,0.f,Unused,Ray)) return;
        const FQuat Frame=View.Quaternion();
        const FVector Up=Frame.GetAxisZ(), Right=Frame.GetAxisY(), Forward=Frame.GetAxisX();
        const double Pixel=2.*FVector::DotProduct(Ray,Up)/(H*FMath::Max(.01,FVector::DotProduct(Ray,Forward)));
        const FWLGFrozenKey Key(W,H,Q);
        const double Lift=FMath::SmoothStep(.14,1.14,Q.Broken);
        if (auto* L=Light.Get())
        {
            L->SetWorldLocation(Eye+Forward*(54.+34.*Lift)+Up*(9.+14.*Lift));
            L->SetAttenuationRadius(float(132.+104.*Lift));
            L->SetIntensity(float(FMath::Lerp(8.+6.*Q.Warmth,28.,Lift)*FMath::SmoothStep(0.,.75,Q.Assist)));
        }
        for (int32 I=0;I<3;++I)
        {
            auto* C=Wings[I].Get();
            if (!C) continue;
            const double T=Q.Assist-I*.185, Side=I==0 ? -1. : 1.;
            const double Enter=FMath::SmoothStep(0.,1.1,T);
            const double Away=FMath::SmoothStep(.14+I*.04,1.08+I*.04,Q.Broken);
            if (Enter<=0.) { C->SetVisibility(false); continue; }
            const double Beat=Q.Assist*6.4+I*1.72;
            const bool Top=I==2;
            const FVector2D Palm=Key.Contact(I);
            const FVector2D Start(Top ? -179. : Side*545.,Top ? -516. : -212.+71.*I);
            const FVector2D End(Top ? 12. : Side*168., Top ? -178. : -69.+19.*I);
            const FVector2D Arc(38.*Side*FMath::Sin(Beat),-97.+29.*FMath::Cos(Beat));
            const FVector2D Seat=Palm+FVector2D(0.,-1.2*FMath::Sin(Beat));
            const FVector2D Aim=FMath::Lerp(FMath::Lerp(Start,Seat,Enter)+Arc*(4.*Enter*(1.-Enter)),End,Away);
            const double Depth=FMath::Lerp(78.+19.*I+56.*(1.-Enter),148.+14.*I,Away);
            const FVector2D P=Key.Origin+Aim*Key.Scale-FVector2D(W*.5,H*.5);
            const FVector Grip=Eye+(Forward+(Right*P.X-Up*P.Y)*Pixel)*Depth;
            const double HeldScale=Depth*Pixel*Key.Scale*(Top ? 124. : 148.)/Height*
                FMath::SmoothStep(0.,.39,Enter);
            const double K=FMath::Lerp(HeldScale,10.8+.77*I,Away);
            const double Pitch=-15.+Enter*(Top ? -16. : 10.)-9.*(.6*Key.Load+Key.Pressure)+5.*FMath::Sin(Beat);
            const FRotator Local(Pitch,Top ? 183. : -Side*117.,9.*FMath::Sin(Beat*.8));
            const FQuat Turn=Frame*FQuat::Slerp(Local.Quaternion(),
                FRotator(23.,Top ? 12. : Side*9.,Top ? -6. : 12.*Side).Quaternion(),Away);
            const FVector L=C->GetSocketTransform(TEXT("FX_Contact_L"),RTS_Component).GetLocation();
            const FVector R=C->GetSocketTransform(TEXT("FX_Contact_R"),RTS_Component).GetLocation();
            // Let go with the palms, then fly from the chest. Keep the rig
            // and its animation running as the waltz takes over in world space.
            const FVector Pivot=FMath::Lerp((L+R)*.5,FVector(0.,0.,Height*.5),Away);
            C->SetWorldTransform(FTransform(Turn,Grip-Turn.RotateVector(Pivot*K),FVector(K)));
            C->SetVisibility(true);
        }
    }
};
