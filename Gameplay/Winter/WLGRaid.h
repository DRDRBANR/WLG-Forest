#pragma once
#include "WLGRecordings.h"

#include "WLGMill.h"
#include "WLGSwarm.h"
#include "WLGStormWalk.h"
#include "WLGRaidBeat.h"
#include "WLGRaidCast.h"
#include "WLGCitrus.h"
#include "WLGRaidAudio.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/PawnMovementComponent.h"

// Everything in the chase is placed from the mill's road entrance. +X runs
// into the forest, +Y goes through the doorway and into the open cage.
class FWLGRaid
{
    using V=FVector;
    using B=FWLGRaidBeat;
    B Beat;
    FWLGRaidAudio Sound;
    TArray<int16> AlarmTrack,PatrolTrack;

    static void SayLine(UWorld* W,int Line)
    {
        if (!W || !W->AllowAudioPlayback() || Line<0 || Line>=4 || WLGRecordings::Say(W,52+Line)) return;
        // Keep the original synthetic fallback on the speech bus too. Mixing
        // it into the queued siren samples would replay it at the old cue.
        constexpr int Rate=WLGRaidDSP::Rate;
        const int Start=FMath::RoundToInt(B::Starts[Line]*Rate);
        const int Count=FMath::RoundToInt(B::Stops[Line]*Rate)-Start;
        TArray<int16> Samples;
        Samples.SetNumUninitialized(Count);
        WLGRaidDSP::FVoice Voice;
        for (int I=0;I<Count;++I) Samples[I]=WLGFoleyDSP::Sample(Voice.Shout(Start+I));
        auto* Wave=NewObject<USoundWaveProcedural>(GetTransientPackageAsObject(),NAME_None,RF_Transient);
        Wave->SetSampleRate(Rate);
        Wave->NumChannels=1;
        Wave->bLooping=false;
        Wave->Duration=float(Count)/Rate;
        Wave->QueueAudio(reinterpret_cast<const uint8*>(Samples.GetData()),Count*int(sizeof(int16)));
        if (auto* C=UGameplayStatics::SpawnSound2D(W,Wave,1.f,1.f,0.f,nullptr,false,true))
        {
            C->StopDelayed(Wave->Duration+.06f);
            WLGSoundMix::Track(C,WLGSoundMix::Voice);
            auto& Bank=WLGRecordings::Bank();
            if (auto* Old=Bank.Speech.Get()) Old->FadeOut(.04f,0.f);
            Bank.Playing.Add(WLGRecordings::FPlaying{C,Wave,FString()});
            Bank.Speech=C;
        }
    }

    static void LoadTake(const TCHAR* Name,TArray<int16>& Out)
    {
        Out.Reset();
        const auto* Path=WLGRecordings::Bank().Paths.Find(Name);
        if (!Path) return;
        TArray<uint8> Samples;
        int32 Channels=0;
        if (WLGRecordings::Read(*Path,Samples,Channels) && Channels==1 && Samples.Num()>=4)
        {
            Out.SetNumUninitialized(Samples.Num()/2);
            FMemory::Memcpy(Out.GetData(),Samples.GetData(),Samples.Num());
            UE_LOG(LogTemp,Display,TEXT("WLG_RAID layer=%s frames=%d"),Name,Out.Num());
        }
    }
    FWLGRaidCast People;
    FWLGCitrus FX;
    TWeakObjectPtr<AActor> Set;
    TWeakObjectPtr<ACameraActor> Camera;
    TWeakObjectPtr<APlayerController> Director;
    TWeakObjectPtr<APawn> Player;
    TWeakObjectPtr<UPointLightComponent> Beacon[4], Fill;
    TWeakObjectPtr<UStaticMeshComponent> Lens[4];
    V Origin{}, Landing{}, Feet{}, Hit[2]{}, Guards[2]{}, Juice{}, Denis{};
    FTransform StartCart=FTransform::Identity;
    bool Held=false;

    double Ease(double A,double Z) const { return B::Ease(A,Z,Beat.Time); }
    double Window(double A,double In,double Out,double Z) const { return Ease(A,In)*(1.-Ease(Out,Z)); }

    static V Floor(APawn* Pawn,V P)
    {
        FHitResult H;
        FCollisionQueryParams Trace(SCENE_QUERY_STAT(WLGCrash),false,Pawn);
        if (Pawn->GetWorld()->LineTraceSingleByChannel(H,P+V(0.,0.,85.),P-V(0.,0.,300.),
                ECC_Visibility,Trace) && H.ImpactNormal.Z>.5) P.Z=H.ImpactPoint.Z;
        return P;
    }

    UPointLightComponent* Lamp(V P,FLinearColor Colour,float Power,float Range)
    {
        auto* L=NewObject<UPointLightComponent>(Set.Get());
        L->SetMobility(EComponentMobility::Movable);
        L->SetupAttachment(Set->GetRootComponent());
        L->SetRelativeLocation(P);
        L->SetIntensityUnits(ELightUnits::Candelas);
        L->SetLightColor(Colour);
        L->SetIntensity(Power);
        L->SetAttenuationRadius(Range);
        L->SetCastShadows(false);
        L->SetSourceRadius(21.f);
        L->RegisterComponent();
        return L;
    }

    void Lights(const FWLGMill& Mill)
    {
        auto* Glass=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Sphere.Sphere"));
        auto* Red=LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Game/WLG_Story/Props/BotRed/SM_WLG_BotRed/Materials/M_Wisp_Red_Flame.M_Wisp_Red_Flame"));
        for (int I=0;I<4;++I)
        {
            // The dark glass, fixture, guard and cable are part of the hall.
            // Only pulse the luminous skin inside each fixed guard.
            const FTransform Socket=Mill.AlarmFrame(I);
            Beacon[I]=Lamp(Socket.TransformPosition(V(18.,0.,-5.)),FLinearColor(1.f,.006f,.002f),0.f,505.f);
            if (!Glass || !Red) continue;
            auto* G=NewObject<UStaticMeshComponent>(Set.Get());
            G->SetMobility(EComponentMobility::Movable);
            G->SetupAttachment(Set->GetRootComponent());
            G->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            G->SetStaticMesh(Glass);
            G->SetMaterial(0,Red);
            G->SetRelativeTransform(Socket);
            G->SetRelativeScale3D(Socket.GetScale3D()*V(.18,.18,.24));
            G->SetVisibility(false);
            G->SetCastShadow(false);
            G->RegisterComponent();
            Lens[I]=G;
        }
        Lamp(Origin+V(-97.,-155.,285.),FLinearColor(1.f,.65f,.4f),66.f,660.f);
        Fill=Lamp(Origin,FLinearColor(.61f,.78f,1.f),62.f,660.f);
        Fill->SetCastShadows(true);
    }

    bool Begin(APlayerController* PC,APawn* Pawn,FWLGMill& Mill,FWLGSwarm& Swarm)
    {
        Director=PC;
        Player=Pawn;
        Origin=Mill.Yard();
        Hit[0]=Floor(Pawn,Origin+V(1065.,138.,0.));
        Hit[1]=Floor(Pawn,Origin+V(1005.,-221.,0.));
        Landing=Floor(Pawn,Origin+V(3600.,0.,0.))+V(0.,0.,2.);
        Feet=Floor(Pawn,Origin+V(3869.,0.,0.));
        StartCart=Swarm.CargoBed() ? Swarm.Cart() : FTransform(Origin+V(-460.,-72.,2.));
        FActorSpawnParameters Params;
        Params.ObjectFlags|=RF_Transient;
        UWorld* W=Pawn->GetWorld();
        Set=W->SpawnActor<AActor>(Params);
        Camera=W->SpawnActor<ACameraActor>(Params);
        if (!Set.IsValid() || !Camera.IsValid()) return false;
        auto* Root=NewObject<USceneComponent>(Set.Get());
        Set->SetRootComponent(Root);
        Root->RegisterComponent();
        Lights(Mill);
        People.Build(Set.Get());
        FX.Build(Set.Get());
        auto* C=Camera->GetCameraComponent();
        C->bConstrainAspectRatio=false;
        C->PostProcessBlendWeight=0.f;
        PC->SetIgnoreMoveInput(true);
        PC->SetIgnoreLookInput(true);
        Held=true;
        Pawn->ConsumeMovementInputVector();
        if (auto* Move=Pawn->GetMovementComponent()) Move->StopMovementImmediately();
        PC->SetViewTarget(Camera.Get());
        UE_LOG(LogTemp,Display,TEXT("WLG_RAID start yard=%s landing=%s"),*Origin.ToString(),*Landing.ToString());
        return true;
    }

    void Place(APlayerController* PC,APawn* Pawn)
    {
        const V Target=Feet+V(0.,0.,Pawn->GetSimpleCollisionHalfHeight()+2.);
        Pawn->SetActorLocationAndRotation(Target,FRotator::ZeroRotator,false,nullptr,ETeleportType::TeleportPhysics);
        PC->SetControlRotation(FRotator(-6.,0.,0.));
        PC->SetViewTarget(Pawn);
        if (Set.IsValid()) Set->SetActorHiddenInGame(true);
        UE_LOG(LogTemp,Display,TEXT("WLG_RAID placed at %s"),*Pawn->GetActorLocation().ToString());
    }

    void Release()
    {
        if (auto* PC=Director.Get(); PC && Held)
        {
            if (PC->GetViewTarget()==Camera.Get() && PC->GetPawn()) PC->SetViewTarget(PC->GetPawn());
            PC->SetIgnoreLookInput(false);
            PC->SetIgnoreMoveInput(false);
        }
        Held=false;
        Sound.Reset();
        for (AActor* A : {Set.Get(),static_cast<AActor*>(Camera.Get())})
            if (A && A->GetWorld() && !A->GetWorld()->bIsTearingDown) A->Destroy();
        Set.Reset();
        Camera.Reset();
    }

    FTransform Cart() const
    {
        const V Park=Origin+V(-460.,-72.,2.);
        const double D=Beat.Distance();
        const double U=B::Unit(B::Takeoff,B::Impact,Beat.Time);
        const double J=B::Unit(B::Impact,B::Recover,Beat.Time);
        const double Bounce=FMath::Abs(FMath::Sin(2.*UE_PI*J))*(1.-J);
        const double Bank=FMath::Sin(UE_PI*U);
        const V P=FMath::Lerp(Park,Landing,D)+V(0.,-180.*Bank,1160.*Beat.Rise()+63.*Bounce);
        const double Pitch=22.*Window(15.85,16.56,17.04,18.75)-19.*Window(18.64,20.54,20.92,21.08)+11.*Bounce;
        const FRotator R(Pitch,-8.*FMath::Sin(2.*UE_PI*U),-13.*FMath::Sin(2.*UE_PI*U)*Bank+7.*Bounce);
        FTransform Frame(R,P,V(1.32));
        if (Beat.Time<1.38)
        {
            FTransform Approach;
            Approach.Blend(StartCart,Frame,Ease(0.,1.38));
            return Approach;
        }
        return Frame;
    }

    void Actors(const FTransform& Frame,const V& Logs)
    {
        const double T=Beat.Time;
        for (int I=0;I<2;++I)
        {
            const double Mark=I ? B::Second : B::First;
            const double Remain=1.-B::Unit(1.38,9.3+I*.44,T);
            Guards[I]=Hit[I]+V((1320.+140.*I)*Remain,51.*FMath::Sin(UE_PI*Remain),0.);
            if (T>1.3 && Remain>0.) Guards[I]=Floor(Player.Get(),Guards[I]);
            People.Show(1+I,T>1.3 && T<17.5);
            if (T>1.3 && T<17.5)
            {
                const double Speed=Window(1.36,1.58,9.14+I*.44,9.55+I*.44);
                People.Pose(1+I,FTransform(FRotator(0.,180.+(I ? -20. : 11.)*Ease(8.,10.),0.),Guards[I]),
                    T*(.49+.04*I),Speed,0.,B::Unit(Mark,Mark+.85,T),0.,Ease(Mark-.91,Mark-.17));
            }
            FX.Fruit(I,Hit[I],T-Mark);
        }

        const double Dash=B::Unit(3.02,5.32,T);
        // Round the parked sled, entering from the snow clear of both doors.
        const V From(-810.,-247.,1.), Bend(-181.,-384.,1.), To(-157.,22.,1.);
        Juice=Origin+FMath::Lerp(FMath::Lerp(From,Bend,Dash),FMath::Lerp(Bend,To,Dash),Dash);
        const double Turn=FMath::Lerp(FMath::Lerp(Bend-From,To-Bend,Dash).Rotation().Yaw,
            71.,Ease(4.94,5.44))+143.*Ease(7.16,8.35)+142.*Ease(10.47,11.86);
        const double First=Window(5.03,5.8,6.83,7.36);
        const double Sky=Window(11.34,12.55,13.47,14.61);
        People.Show(0,T>3.01 && T<17.5);
        if (T>3.01 && T<17.5)
            People.Pose(0,FTransform(FRotator(0.,Turn,0.),Juice),T,Window(3.03,3.3,5.02,5.45),
                First+Sky+.36*Window(8.15,8.48,9.6,10.15),0.,0.,Sky);
        FX.Magic(0,People.WandTip(),Logs+V(0.,0.,26.),T-5.73);
        FX.Magic(1,People.WandTip(),Origin+V(322.,-116.,1020.),T-12.65);

        const double Out=B::Unit(6.99,8.96,T), Run=B::Unit(8.96,11.36,T);
        const double Sit=Ease(11.24,12.07);
        Denis=Origin+V(-20.-19.*Out-416.*Run,388.-391.*Out-152.*Run,13.-10.*Out);
        Denis=FMath::Lerp(Denis,Frame.TransformPosition(V(-4.5,0.,53.7)),Sit);
        Denis.Z+=46.*FMath::Sin(UE_PI*Sit);
        const double Yaw=90.-180.*Ease(6.52,7.16)-70.*Ease(8.69,9.32)-200.*Ease(11.02,11.96);
        People.Show(3,T>6.91 && T<B::Recover);
        if (T>6.91 && T<B::Recover)
            People.Pose(3,FTransform(Frame.GetRotation()*FRotator(0.,Yaw,0.).Quaternion(),Denis),
                T*.51,Window(6.96,7.3,11.12,11.48),0.,0.,Sit,Window(15.85,16.46,17.28,18.)+Window(20.64,20.94,21.07,21.44));
    }

    void Shot(const FTransform& Frame,V Logs)
    {
        const double T=Beat.Time;
        const V S=Frame.GetLocation();
        const V Mid=(Guards[0]+Guards[1])*.5;
        auto Look=[&](V Eye,V Aim,double Angle,double Roll=0.)
        {
            FRotator R=(Aim-Eye).Rotation();
            R.Roll=Roll;
            Camera->SetActorLocationAndRotation(Eye,R);
            Camera->GetCameraComponent()->SetFieldOfView(float(Angle));
        };
        if (T<1.65)
            Look(Origin+V(-88.+54.*T,274.,150.+21.*T),Origin+V(20.,508.,189.+22.*T),78.);
        else if (T<4.05)
            Look(Mid+V(-655.+T*29.,-72.,93.+3.*FMath::Sin(11.*T)),Mid+V(0.,0.,99.),63.);
        else if (T<6.28)
            Look(Origin+V(49.,13.+183.*Ease(4.65,5.69),131.),Juice+V(18.,0.,127.),48.+18.*Ease(5.45,6.18));
        else if (T<8.08)
        {
            const double Follow=Ease(6.33,7.73);
            Look(Origin+FMath::Lerp(V(135.,278.,170.),V(-103.,-407.,216.),Follow),
                 Logs+V(0.,0.,12.),68.+6.*Follow);
        }
        else if (T<9.78)
            Look(Origin+V(-319.+18.*(T-8.),-134.,143.),Juice+V(0.,0.,139.),43.);
        else if (T<11.63)
            Look(Origin+V(-99.-61.*(T-9.78),-434.,154.),FMath::Lerp(Denis,S,.35)+V(0.,0.,89.),69.);
        else if (T<13.54)
            Look(Origin+V(18.-42.*(T-11.63),-290.,86.),
                 Juice+V(28.+168.*Ease(12.53,13.33),0.,143.+333.*Ease(12.53,13.45)),47.+21.*Ease(12.33,13.17));
        else if (T<16.45)
        {
            const double Down=1.-Window(13.91,14.24,14.29,15.13);
            const double Shake=Window(14.83,14.91,15.33,15.74);
            Look(Origin+V(431.+63.*Ease(13.64,14.88),-36.,110.+Shake*10.*FMath::Sin(T*74.)),
                Mid+V(0.,0.,717.-608.*Down),72.+9.*Window(13.95,14.49,15.29,16.45),Shake*2.*FMath::Sin(T*51.));
        }
        else if (T<17.15)
            Look(S+V(234.-190.*(T-16.45),-542.,57.+123.*(T-16.45)),S+V(65.,0.,120.),65.,-4.*Beat.Rise());
        else
        {
            const double Near=Ease(18.47,21.);
            const double Crash=Ease(20.92,21.13);
            Look(S+V(-505.+171.*Near,-122.+32.*Near,274.-140.*Near-96.*Crash),
                 S+V(21.,0.,88.+41.*Crash),68.+6.*Near,-4.+9.*Near+23.*Crash);
        }
        const V Key=T<4.05 ? Mid+V(-275.,0.,312.) : T<13.54 ? Juice+V(176.,-180.,228.) :
            T<16.45 ? Mid+V(-279.,-54.,245.+505.*Window(13.99,14.33,14.38,15.1)) : S+V(12.,-202.,215.);
        if (Fill.IsValid())
        {
            Fill->SetWorldLocation(Key);
            Fill->SetIntensity(float(24.+38.*(1.-Ease(3.92,4.04))+92.*Window(13.5,13.65,15.77,16.45)));
        }
    }

public:
    const FWLGRaidBeat& Progress() const { return Beat; }
    bool Active() const { return Beat.Active(); }
    float Snow() const { return float(.67*Ease(18.5,21.5)); }

    void Reset()
    {
        Release();
        *this=FWLGRaid{};
    }

    void Draw(UCanvas* Canvas) const
    {
        if (int I=Beat.Caption(); I>=0)
        {
            static const TCHAR* Lines[] = {
                TEXT("Флиппендо!"), TEXT("Денис! Беги!"), TEXT("Мы их задержим!"), TEXT("Джусикус Максима!")
            };
            const double X=Canvas->SizeX, Y=Canvas->SizeY;
            WLGStream::Text(Canvas,TEXT("Джус"),{X*.5,Y*.824},Y*.027,X*.3,FLinearColor(.75f,.91f,1.f),true,true);
            WLGStream::Text(Canvas,Lines[I],{X*.5,Y*.903},Y*.042,X*.86,WLGStream::Snow,true,true);
        }
        FWLGStormWalk::Fade(Canvas,Window(B::Impact,21.33,21.79,22.99),false);
    }

    bool Tick(APlayerController* PC,APawn* Pawn,float Dt,FWLGMill& Mill,FWLGSwarm& Swarm)
    {
        const bool Start=Beat.Start(Mill.Opened());
        if (!Active()) return false;
        if ((Start && !Begin(PC,Pawn,Mill,Swarm)) || !Camera.IsValid() || !Set.IsValid() || Player.Get()!=Pawn)
        {
            UE_LOG(LogTemp,Warning,TEXT("WLG_RAID skipping failed camera or changed pawn"));
            Mill.PreviewCargo();
            Place(PC,Pawn);
            Release();
            Beat.Done=true;
            return true;
        }

        if (Start)
        {
            LoadTake(TEXT("FX_Siren_01"),AlarmTrack);
            LoadTake(TEXT("FX_Guards_01"),PatrolTrack);
        }
        const B::FEvents E=Beat.Tick(Start ? 0. : Dt,WLGRecordings::Bank().Advance);
        const double T=Beat.Time;
        if (E.Line>=0) SayLine(Pawn->GetWorld(),E.Line);
        Sound.Tick(Pawn->GetWorld(),T,true,
                   {AlarmTrack.GetData(),AlarmTrack.Num()},{PatrolTrack.GetData(),PatrolTrack.Num()});
        const FTransform Frame=Cart();
        if (T<B::Recover) Swarm.Escape(Pawn,Dt,Frame,T);
        else if (E.Place)
        {
            // Stage the short harness behind Denis while the gust is opaque.
            // Keep the parked rig through the fade. UpdateSwarm resumes at End.
            Place(PC,Pawn);
            Swarm.Storm(Pawn,Dt,true);
        }
        if (T>=B::Lift)
        {
            Mill.Lift(T-B::Lift);
            Mill.FollowSled(0.f,Swarm.CargoBed());
        }
        if (T<B::Recover)
        {
            for (int I=0;I<4;++I)
            {
                const double Wave=FMath::Cos(2.*UE_PI*T/.82)*(I%2 ? -1. : 1.);
                const double Power=B::Ease(-.23,.83,Wave);
                if (Beacon[I].IsValid()) Beacon[I]->SetIntensity(float(4.+142.*Power));
                if (Lens[I].IsValid()) Lens[I]->SetVisibility(Power>.19);
            }
            Actors(Frame,Mill.Timber());
            Shot(Frame,Mill.Timber());
        }
        if (E.Timber) UE_LOG(LogTemp,Display,TEXT("WLG_RAID timber"));
        if (E.Rack) UE_LOG(LogTemp,Display,TEXT("WLG_RAID rack %s"),*Mill.Timber().ToString());
        if (E.OrangeA) UE_LOG(LogTemp,Display,TEXT("WLG_RAID citrus=1"));
        if (E.OrangeB) UE_LOG(LogTemp,Display,TEXT("WLG_RAID citrus=2"));
        if (E.Fly) UE_LOG(LogTemp,Display,TEXT("WLG_RAID airborne"));
        if (E.Land) UE_LOG(LogTemp,Display,TEXT("WLG_RAID impact %s"),*Frame.GetLocation().ToString());
        if (!E.Storm) return false;
        Release();
        UE_LOG(LogTemp,Display,TEXT("WLG_RAID finish"));
        return true;
    }
};
