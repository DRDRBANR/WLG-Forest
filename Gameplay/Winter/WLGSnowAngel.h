#pragma once
#include "WLGSnowDrift.h"
#include "WLGFieldHUD.h"
#include "WLGRecordings.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "CollisionShape.h"
#include "Components/CapsuleComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"


// Optional L_Story insert. The model, mittens and first-person hands remain
// owned by FWLGHands. Pose() runs just after Entrance.Present(...,false).
class FWLGSnowAngel
{
    using V=FVector;
    using V2=FVector2D;
    using Q=FWLGSnowPlay;
    using Painter=FWLGFieldHUD::FFieldPainter;

    FWLGSnowDrift Drift;
    Q Play;
    TWeakObjectPtr<APlayerController> Controller;
    TWeakObjectPtr<ACharacter> Walker;
    TWeakObjectPtr<ACameraActor> Camera;
    TWeakObjectPtr<UPoseableMeshComponent> Body;
    TWeakObjectPtr<UProceduralMeshComponent> Cheeks;
    TArray<FTransform> Before,Rest;
    FTransform Mount=FTransform::Identity;
    FQuat Frame=FQuat::Identity,InitialView=FQuat::Identity,StandView=FQuat::Identity;
    FRotator Control=FRotator::ZeroRotator;
    V Start=V::ZeroVector,Foot=V::ZeroVector,Eye=V::ZeroVector,Exit=V::ZeroVector;
    V StandEye=V::ZeroVector;
    double Lens=85.,StandLens=85.,Age=0.,Run=0.,Launch=0.,Gravity=980.,Land=0.,Rise=-1.;
    double Smile=-1.,Cooldown=0.,NearTime=0.,RetryGround=0.;
    EMovementMode Prior=MOVE_Walking;
    uint8 Custom=0;
    bool Live=false,Offer=false,InRange=false,SpaceHeld=false,Rearm=false,Moved=false;
    static constexpr double Load=.115,ReturnAt=1.98;
    static double S(double A,double B,double T) { return FMath::SmoothStep(A,B,T); }
    V At(V P) const { return Drift.Centre+Frame.RotateVector(P); }
    double Air() const { return FMath::Clamp((Age-Load)/(Land-Load),0.,1.); }
    double RestTime() const { return Age-Land; }

    // The exported jaw has no corner joints. Re-evaluate only the central
    // lower-face grid from Blender/Cast/denis.py on the head socket. This
    // preserves Denis's painted portrait even in cooks without CPU buffers.
    struct FFace
    {
        static constexpr int Radius=23, Columns=Radius*2+1, Rows=61;
        TArray<V> Base,N,P;
        TArray<V2> UV,Original;
        TArray<double> Corner;
        TArray<FProcMeshTangent> T;

        static V Sample(int I,int J,V2& Tex,double& SmileWeight)
        {
            // Row, half-width, front, back. Same Catmull-Rom sections as
            // the shipped GLB, sampled on the original 184-point rings.
            constexpr double Profile[][4]={
                {575,363,320,-430},{660,358,322,-414},{740,350,332,-385},
                {823,339,337,-320},{906,324,348,-233},{978,302,345,-142},
                {1036,279,334,-64},{1093,224,341,39},{1141,154,336,125}};
            const int K=FMath::Min(J/10,5);
            const double U=(J-K*10)*.1;
            auto Curve=[&](int Axis)
            {
                const double A=Profile[K][Axis],B=Profile[K+1][Axis];
                const double C=Profile[K+2][Axis],D=Profile[K+3][Axis];
                return B+.5*U*((C-A)+U*((2.*A-5.*B+4.*C-D)+U*(3.*(B-C)+D-A)));
            };
            const double Row=Curve(0),Angle=(I-Radius)*(2.*UE_DOUBLE_PI/184.);
            const double X=Curve(1)*FMath::Sin(Angle), Cos=FMath::Cos(Angle);
            auto Bump=[&](double A,double Z,double W,double H)
            {
                return FMath::Exp(-FMath::Square((X-A)/W)-FMath::Square((Row-Z)/H));
            };
            auto Both=[&](double A,double Z,double W,double H)
            {
                return Bump(A,Z,W,H)+Bump(-A,Z,W,H);
            };
            const double Features=23.*Both(195,716,128,95)-25.*Both(165,598,110,58)
                +32.*Both(162,600,67,39)+22.*Both(149,510,106,38)+40.*Bump(0,648,52,124)
                +58.*Bump(0,747,54,112)+66.*Bump(0,801,61,44)+30.*Both(70,812,37,29)
                -19.*Both(46,827,25,14)-10.*Bump(0,869,18,34)+20.*Bump(0,923,100,23)
                +19.*Bump(0,959,87,21)-10.*Bump(0,942,138,9)-14.*Both(143,935,28,21)
                +19.*Bump(0,1095,99,69);
            const double Depth=.5*((1.+Cos)*Curve(2)+(1.-Cos)*Curve(3))+Features;
            Tex=V2(649.+.993*X-21.*(1.-Cos),Row)/1254.;
            const double Fade=S(0.,5.,double(FMath::Min(I,Columns-1-I)))*
                S(0.,6.,double(FMath::Min(J,Rows-1-J)));
            SmileWeight=Fade*(Both(153.,912.,75.,81.)+.25*Both(176.,781.,86.,108.));
            // Narrow rolled edge returns beneath the original face at the seam.
            return {X*.0292,1.6+Depth*.0292+.12*Fade-.035*(1.-Fade),181.-(Row-60.)*.0292};
        }

        void Build(UProceduralMeshComponent* C,const FTransform& Head)
        {
            TArray<int32> Indices;
            for (int J=0;J<Rows;++J)
            for (int I=0;I<Columns;++I)
            {
                V2 Tex;
                double W;
                const V Point=Sample(I,J,Tex,W);
                const int K=Base.Add(Head.InverseTransformPosition(Point));
                Corner.Add(W);
                Original.Add(Tex);
                if (J && I) Indices.Append({K-Columns-1,K-1,K-Columns,K-Columns,K-1,K});
            }
            P=Base; UV=Original;
            N.SetNum(P.Num()); T.SetNum(P.Num());
            Shape(Head,0.);
            C->CreateMeshSection(0,P,Indices,N,UV,{},T,false);
        }

        void Shape(const FTransform& Head,double Joy)
        {
            for (int K=0;K<Base.Num();++K)
            {
                const double Side=K%Columns<Radius ? -1. : 1.;
                const double Lift=Joy*Corner[K]*(1.+.045*Side);
                P[K]=Base[K]+Head.InverseTransformVector({.07*Side*Lift,.17*Lift,.13*Lift});
                // Raise the lip corners by about 1 cm, widening into the cheeks.
                UV[K]=Original[K]+V2(-Side*13.,33.)*(Lift/1254.);
            }
            for (int K=0;K<P.Num();++K)
            {
                const int I=K%Columns,J=K/Columns;
                const V X=P[K+int(I<Columns-1)]-P[K-int(I>0)];
                const V Down=P[K+(J<Rows-1 ? Columns : 0)]-P[K-(J>0 ? Columns : 0)];
                N[K]=(X^Down).GetSafeNormal();
                T[K]=FProcMeshTangent(X.GetSafeNormal(),false);
            }
        }
    } Face;

    void Expression(double Joy)
    {
        auto* Model=Body.Get();
        const int Head=Model->GetBoneIndex(TEXT("head"));
        if (!Rest.IsValidIndex(Head)) return;
        if (!Cheeks.IsValid())
        {
            int Slot=Model->GetMaterialIndex(TEXT("M_Player_Portrait"));
            for (int I=0;Slot<0 && I<Model->GetNumMaterials();++I)
                if (auto* Mat=Model->GetMaterial(I); Mat && Mat->GetName().Contains(TEXT("M_Player_Portrait"))) Slot=I;
            if (Slot<0 || !Model->GetMaterial(Slot)) return;
            auto* C=NewObject<UProceduralMeshComponent>(Model->GetOwner(),NAME_None,RF_Transient);
            C->SetupAttachment(Model,TEXT("head"));
            C->SetMobility(EComponentMobility::Movable);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetGenerateOverlapEvents(false);
            C->SetCanEverAffectNavigation(false);
            C->SetCastShadow(false);
            C->SetMaterial(0,Model->GetMaterial(Slot));
            Face.Build(C,Rest[Head]);
            C->RegisterComponent();
            Cheeks=C;
            Smile=0.;
        }
        if (!FMath::IsNearlyEqual(Smile,Joy,.002))
        {
            Face.Shape(Rest[Head],Joy);
            Cheeks->UpdateMeshSection(0,Face.P,Face.N,Face.UV,{},Face.T);
            Smile=Joy;
        }
    }

    static int Buttons(APlayerController* PC,bool Space,bool Use)
    {
        auto Down=[&](const FKey& Key) { return PC->IsInputKeyDown(Key) || PC->WasInputKeyJustPressed(Key); };
        return (Down(EKeys::A) ? Q::Left : 0) | (Down(EKeys::D) ? Q::Right : 0) |
            (Space ? Q::Space : 0) | ((Down(EKeys::LeftShift) || Down(EKeys::RightShift)) ? Q::Sprint : 0) |
            (Use ? Q::Stand : 0);
    }

    static UPoseableMeshComponent* Outfit(ACharacter* Player)
    {
        TInlineComponentArray<UPoseableMeshComponent*> Models(Player);
        for (auto* Model:Models)
            if (Model && Model->IsRegistered() && Model->GetSkinnedAsset() &&
                Model->GetSkinnedAsset()->GetFName()==TEXT("SK_WLG_Player") &&
                Model->GetBoneIndex(TEXT("head"))>0 && Model->GetBoneIndex(TEXT("pelvis"))>0 &&
                Model->BoneSpaceTransforms.Num()==Model->GetSkinnedAsset()->GetRefSkeleton().GetRefBonePose().Num())
                return Model;
        return nullptr;
    }

    // Keep an unobstructed return patch near the boot marks. Never teleport
    // through the sled or use its deck as snow, even if it is passing by.
    bool Path(ACharacter* Player,const V& Here,const V& There) const
    {
        FCollisionQueryParams Params(SCENE_QUERY_STAT(WLGAngelSweep),false,Player);
        FHitResult Hit;
        const auto* Capsule=Player->GetCapsuleComponent();
        const V Raise(0.,0.,39.);
        return !Player->GetWorld()->SweepSingleByChannel(Hit,Here+Raise,There+Raise,FQuat::Identity,
            ECC_Pawn,FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius(),
                Capsule->GetScaledCapsuleHalfHeight()+12.f),Params);
    }

    bool Begin(APlayerController* PC,ACharacter* Player,int Down,UPoseableMeshComponent* Model)
    {
        auto* M=Player->GetCharacterMovement();
        Start=Player->GetActorLocation();
        const double Half=Player->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
        Foot=Start-V(0.,0.,Half+2.);
        Control=PC->GetControlRotation();
        const V Forward=FRotator(0.,Control.Yaw,0.).Vector();
        const V Heading=FVector::Dist2D(Start,Drift.Centre)>72. ?
            (Drift.Centre-Start).GetSafeNormal2D() : Forward;
        Frame=FRotationMatrix::MakeFromXZ(Heading,V::UpVector).ToQuat();
        FHitResult Floor;
        if (!FWLGSnowDrift::Floor(Player,At({-153.,0.,0.}),Floor) ||
            !Path(Player,Start,Drift.Centre+V(0.,0.,Half+2.))) return false;
        Exit=Floor.ImpactPoint+V(0.,0.,Half+2.);
        if (!Path(Player,Start,Exit)) Exit=Start;
        FActorSpawnParameters Params;
        Params.ObjectFlags|=RF_Transient;
        Camera=Player->GetWorld()->SpawnActor<ACameraActor>(Params);
        if (!Camera.IsValid()) return false;
        Walker=Player; Controller=PC; Body=Model;
        Before=Model->BoneSpaceTransforms;
        Mount=Model->GetRelativeTransform();
        Rest=Model->GetSkinnedAsset()->GetRefSkeleton().GetRefBonePose();
        for (int I=1;I<Rest.Num();++I)
            Rest[I]*=Rest[Model->GetSkinnedAsset()->GetRefSkeleton().GetParentIndex(I)];
        const double Speed=Player->GetVelocity().Size2D();
        Run=S(164.,372.,Speed);
        Gravity=FMath::Clamp(-double(M->GetGravityZ()),690.,1450.);
        Launch=FMath::Clamp(double(M->JumpZVelocity),310.,390.)+Run*24.;
        // The pelvis, not the soles, reaches the powder at the end of the arc.
        const double Drop=Foot.Z+88.-(Drift.Centre.Z+FWLGSnowDrift::Top+5.);
        Land=Load+(Launch+FMath::Sqrt(FMath::Max(0.,Launch*Launch+2.*Gravity*Drop)))/Gravity;
        Play=Q{}; Play.Held=Down;
        Live=true; Offer=Moved=Rearm=false;
        Age=0.; Rise=-1.;
        FRotator R;
        PC->GetPlayerViewPoint(Eye,R);
        InitialView=R.Quaternion();
        Lens=PC->PlayerCameraManager ? PC->PlayerCameraManager->GetFOVAngle() : 85.;
        Prior=M->MovementMode; Custom=M->CustomMovementMode;
        PC->SetIgnoreLookInput(true);
        PC->SetIgnoreMoveInput(true);
        Player->StopJumping();
        Player->ConsumeMovementInputVector();
        M->StopMovementImmediately();
        M->DisableMovement();
        Drift.Fresh(Frame);
        Expression(0.);
        Camera->GetCameraComponent()->bConstrainAspectRatio=false;
        Camera->GetCameraComponent()->SetFieldOfView(float(Lens));
        Camera->SetActorLocationAndRotation(Eye,R);
        PC->SetViewTarget(Camera.Get());
        UE_LOG(LogTemp,Display,TEXT("WLG_ANGEL takeoff speed=%.1f range=%.1f flight=%.3f"),
            Speed,V::Dist2D(Foot,Drift.Centre),Land-Load);
        return true;
    }

    V Hip() const
    {
        const double U=Air(),T=RestTime();
        V P=FMath::Lerp(Foot,Drift.Centre,.76*U+.24*Q::Ease(U));
        if (T<0.)
        {
            const double AirTime=FMath::Max(0.,Age-Load);
            P.Z=Foot.Z+88.+Launch*AirTime-.5*Gravity*AirTime*AirTime-
                9.*FMath::Sin(UE_DOUBLE_PI*FMath::Min(1.,Age/Load));
            return P;
        }
        const double Sink=(4.+Run)*FMath::Exp(-11.*T)*FMath::Sin(23.*T);
        const double Sit=S(.22,.91,Rise),Stand=S(.78,1.30,Rise);
        P=At({-63.*Sit,0.,FWLGSnowDrift::Top+5.-Sink+12.*Sit});
        return FMath::Lerp(P,Exit-V(0.,0.,Walker->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()-86.),Stand);
    }

    void View(double Dt)
    {
        auto* PC=Controller.Get();
        int32 W=0,H=0;
        PC->GetViewportSize(W,H);
        const double Aspect=H>0 ? FMath::Clamp(double(W)/H,.55,4.) : 16./9.;
        const double T=RestTime(),U=Air();
        const double Board=S(.015,.54,Age);
        const double SmileShot=S(-.05,.48,T)*(1.-S(.96,Q::ReadyAt,T));
        const double High=S(.83,Q::ReadyAt,T);
        // Framing in centimetres. A small off-axis angle fixes screen up even
        // near the pole. Horizontal FOV fits both the wings and the full boots.
        const V Target=FMath::Lerp(Hip()+V(0.,0.,36.*(1.-U)),At({5.,0.,34.}),S(-.32,.06,T));
        const V Aim=FMath::Lerp(Target,At({69.,0.,43.}),SmileShot);
        const double Width=FMath::Max(296.,272.*Aspect);
        const V Top=At({-12.,0.,34.+Width*.69});
        const V Chase=Target+Frame.RotateVector({-227.+87.*U,91.-35.*U,102.+151.*U});
        const V Close=At({39.,-8.,44.+FMath::Max(92.,Aspect*78.)});
        const V Boom=FMath::Lerp(FMath::Lerp(Chase,Top,High),Close,SmileShot);
        V Here=FMath::Lerp(Eye,Boom,Board);
        FQuat Look=FQuat::Slerp(InitialView,(Aim-Boom).Rotation().Quaternion(),Board);
        double Fov=FMath::Lerp(Lens,69.+3.*High-23.*SmileShot,Board);
        if (Rise>=0.)
        {
            const double Reveal=S(0.,.75,Rise),Return=S(1.05,ReturnAt,Rise);
            const V Back=Top+Frame.RotateVector({-78.,0.,65.});
            const FQuat Survey=(At({-13.,0.,36.})-Back).Rotation().Quaternion();
            Here=FMath::Lerp(StandEye,Back,Reveal);
            Look=FQuat::Slerp(StandView,Survey,Reveal);
            Fov=FMath::Lerp(StandLens,72.,Reveal);
            if (Return>0.)
            {
                auto* First=Walker->FindComponentByClass<UCameraComponent>();
                const V Head=First ? First->GetComponentLocation() : Walker->GetPawnViewLocation();
                Here=FMath::Lerp(Here,Head,Return);
                Look=FQuat::Slerp(Look,Control.Quaternion(),Return);
                Fov=FMath::Lerp(Fov,First ? double(First->FieldOfView) : Lens,Return);
            }
        }
        Camera->SetActorLocationAndRotation(Here,Look.GetNormalized());
        Camera->GetCameraComponent()->SetFieldOfView(float(Fov));
        Drift.Fly(Dt,Here);
    }

    void RestoreBody()
    {
        if (auto* C=Cheeks.Get(); C && C->GetWorld() && !C->GetWorld()->bIsTearingDown)
            C->DestroyComponent();
        Cheeks.Reset();
        Face=FFace{};
        Smile=-1.;
        auto* Model=Body.Get();
        if (Model && Model->GetWorld() && !Model->GetWorld()->bIsTearingDown)
        {
            Model->SetRelativeTransform(Mount);
            if (Before.Num()==Model->BoneSpaceTransforms.Num())
            {
                Model->BoneSpaceTransforms=Before;
                Model->RefreshBoneTransforms();
            }
            Model->SetHiddenInGame(true,true);
        }
        Body.Reset(); Before.Reset(); Rest.Reset();
    }

    void End()
    {
        if (!Live) return;
        Live=false;
        Cooldown=1.3;
        RestoreBody();
        Drift.Finish();
        auto* Player=Walker.Get();
        if (Player && Player->GetWorld() && !Player->GetWorld()->bIsTearingDown)
        {
            Player->ConsumeMovementInputVector();
            if (auto* M=Player->GetCharacterMovement(); M && M->MovementMode==MOVE_None)
                M->SetMovementMode(Prior,Custom);
        }
        if (auto* PC=Controller.Get())
        {
            PC->SetIgnoreLookInput(false);
            PC->SetIgnoreMoveInput(false);
            if (PC->GetPawn() && PC->GetWorld() && !PC->GetWorld()->bIsTearingDown &&
                (PC->GetViewTarget()==Camera.Get() || !PC->GetViewTarget()))
            {
                if (PC->GetPawn()==Player) PC->SetControlRotation(Control);
                PC->SetViewTarget(PC->GetPawn());
            }
        }
        if (auto* C=Camera.Get(); C && C->GetWorld() && !C->GetWorld()->bIsTearingDown) C->Destroy();
        Camera.Reset(); Controller.Reset(); Walker.Reset();
        UE_LOG(LogTemp,Display,TEXT("WLG_ANGEL return strokes=%d complete=%d"),Play.Step,int(Play.Finished()));
    }

public:
    bool Active() const { return Live; }
    void Reset()
    {
        End();
        Drift.Reset();
        Offer=InRange=SpaceHeld=Rearm=false;
        NearTime=RetryGround=Cooldown=0.;
    }
    void Suppress() { Rearm=true; SpaceHeld=true; }

    bool Tick(APlayerController* PC,APawn* Pawn,double Delta,bool Free,bool Space,bool Use)
    {
        const double Dt=FMath::Clamp(Delta,0.,.1);
        const bool Jump=Space && !SpaceHeld;
        SpaceHeld=Space;
        Offer=false;
        auto* Player=Cast<ACharacter>(Pawn);
        auto* M=Player ? Player->GetCharacterMovement() : nullptr;
        if (!Free || !PC || !M || !Player->GetCapsuleComponent()) { End(); return false; }
        if (!Live)
        {
            Cooldown=FMath::Max(0.,Cooldown-Dt);
            RetryGround=FMath::Max(0.,RetryGround-Dt);
            const V P=Player->GetActorLocation();
            const V Offset=Drift.Centre-P;
            const double D=Offset.Size2D();
            if (D>1650. || FMath::Abs(Offset.Z)>260. || PC->GetViewTarget()!=Pawn ||
                PC->IsMoveInputIgnored() || PC->IsLookInputIgnored()) return false;
            if (!Drift.Valid())
            {
                if (RetryGround>0.) return false;
                if (!Drift.Build(Player)) { RetryGround=1.; return false; }
            }
            if (!M->IsMovingOnGround() || Cooldown>0. || Use || !Player->CanJump() ||
                D>810. || FMath::Abs(Offset.Z+Player->GetCapsuleComponent()->GetScaledCapsuleHalfHeight())>63.) return false;
            const V Direction=Offset.GetSafeNormal2D();
            const double Facing=V::DotProduct(Direction,PC->GetControlRotation().Vector().GetSafeNormal2D());
            if (D>=74. && Facing<.48) return false;
            auto* Model=Outfit(Player);
            if (!Model) return false;
            const V Velocity=Player->GetVelocity();
            InRange=Q::CanReach(D,Facing,Velocity.Size2D(),V::DotProduct(Velocity,Direction));
            Offer=true;
            NearTime+=Dt;
            if (!Jump || !InRange || !Begin(PC,Player,Buttons(PC,Space,Use),Model)) return false;
        }
        if (PC!=Controller.Get() || Player!=Walker.Get() || !Body.IsValid() ||
            !Body->IsRegistered() || !Body->GetSkinnedAsset() || Body->BoneSpaceTransforms.Num()!=Rest.Num() ||
            !Camera.IsValid() || PC->GetViewTarget()!=Camera.Get() || !Drift.Valid() ||
            M->MovementMode!=MOVE_None || V::DistSquared(Player->GetActorLocation(),Moved ? Exit : Start)>25.)
        { End(); return false; }

        const double BeforeImpact=RestTime();
        Age+=Dt;
        const double T=RestTime();
        if (BeforeImpact<0. && T>=0.)
        {
            Drift.Burst(0.,14.,21.,1.+.22*Run,112);
            WLGRecordings::Foot(Player->GetWorld(),true,true);
            UE_LOG(LogTemp,Display,TEXT("WLG_ANGEL landed smile=%d"),int(Cheeks.IsValid()));
        }
        float DX=0.f,DY=0.f;
        PC->GetInputMouseDelta(DX,DY);
        const int Down=Buttons(PC,Space,Use);
        if (Rearm) { Play.Held=Down; DX=0.f; Rearm=false; }
        const int Previous=Play.Step;
        const double Drag=Play.Drag;
        const auto Stroke=Play.Tick(Dt,T,Down,DX);
        if (T>=0.) Drift.Press(S(0.,.145,T),Play);
        if (Stroke!=Q::Done)
        {
            if (Play.Limb==2)
            {
                const double Angle=.035+.57*Play.Legs;
                Drift.Burst(0.,-76.*FMath::Cos(Angle),11.+76.*FMath::Sin(Angle),.71,42);
            }
            WLGRecordings::Foot(Player->GetWorld(),true,false);
        }
        const bool Scrape=Play.Drag>Drag && int(Play.Drag/6.)>int(Drag/6.);
        if (Play.Limb!=2 && (Stroke!=Q::Done || Scrape))
        {
            const double Angle=.29+2.18*Play.Wing[Play.Limb];
            Drift.Burst(Play.Limb==0 ? -1. : 1.,51.-65.*FMath::Cos(Angle),
                24.+65.*FMath::Sin(Angle),.64,Stroke!=Q::Done ? 24 : 9);
        }
        if (Play.Step!=Previous)
            UE_LOG(LogTemp,Display,TEXT("WLG_ANGEL stroke=%d/%d"),Play.Step,Q::Count);

        if (Rise<0. && Play.Leave && T>=.25)
        {
            Rise=0.;
            StandEye=Camera->GetActorLocation();
            StandView=Camera->GetActorQuat();
            StandLens=Camera->GetCameraComponent()->FieldOfView;
        }
        if (Rise>=0.)
        {
            Rise+=Dt;
            if (!Moved && Rise>=.73)
            {
                // Place the capsule on the tested snowy patch, using a sweep
                // again in case a dynamic contact arrived during the game.
                if (Path(Player,Start,Exit)) Player->SetActorLocation(Exit,true);
                Exit=Player->GetActorLocation();
                Moved=true;
            }
            if (Rise>=ReturnAt) { End(); return false; }
        }
        View(Dt);
        return true;
    }

    void Pose()
    {
        auto* Model=Body.Get();
        if (!Live || !Model) return;
        const double T=RestTime(),U=Air();
        const double Joy=S(-.08,.54,T)*(1.-S(.65,1.39,Rise));
        const double Sit=S(.22,.91,Rise),Stand=S(.78,1.3,Rise);
        const double Tuck=S(.03,.41,U)*(1.-S(.56,1.,U));
        const double Release=1.-S(.0,.49,Rise);
        const double Lean=S(.23,.99,U)*(1.-Sit);
        const double Breath=FMath::Sin(T*2.7)*Joy;
        const double Pitch=Lean*(.5*UE_DOUBLE_PI-.13*(1.-S(.0,.18,T)))-
            .19*Sit*(1.-Stand);
        const FQuat Facing=Frame*FQuat(V::UpVector,UE_DOUBLE_PI*(S(.045,.65,U)-.5));
        const FQuat Rotation=Facing*FQuat(V::ForwardVector,Pitch);
        const V Pelvis=Hip();
        auto& Local=Model->BoneSpaceTransforms;
        const auto& Rig=Model->GetSkinnedAsset()->GetRefSkeleton();
        Local=Rig.GetRefBonePose();
        auto Joint=[&](int I)
        {
            FTransform Out=Local[I];
            for (int J=Rig.GetParentIndex(I);J>=0;J=Rig.GetParentIndex(J)) Out*=Local[J];
            return Out;
        };
        auto Rotate=[&](FName Name,V Axis,double Degrees)
        {
            const int I=Model->GetBoneIndex(Name);
            if (I<=0) return;
            const FQuat Basis=Rest[I].GetRotation();
            const FQuat Bend(Axis,FMath::DegreesToRadians(Degrees));
            Local[I].SetRotation((Local[I].GetRotation()*Basis.Inverse()*Bend*Basis).GetNormalized());
        };
        auto Aim=[&](int I,int Tip,V Dir)
        {
            const V Along=(Joint(Tip).GetLocation()-Joint(I).GetLocation()).GetSafeNormal();
            if (Along.IsNearlyZero() || Dir.IsNearlyZero()) return;
            const FQuat Parent=Joint(Rig.GetParentIndex(I)).GetRotation();
            const FQuat Swing=FQuat::FindBetweenNormals(Along,Dir.GetSafeNormal());
            Local[I].SetRotation((Parent.Inverse()*Swing*Parent*Local[I].GetRotation()).GetNormalized());
        };
        const V Root=Rest[Model->GetBoneIndex(TEXT("pelvis"))].GetLocation();
        const double Brace=S(.10,.71,Rise)*(1.-S(.78,1.25,Rise));
        Rotate(TEXT("spine_01"),V::ForwardVector,-10.*Tuck-12.*Brace);
        Rotate(TEXT("spine_03"),V::ForwardVector,-6.*Tuck-9.*Brace+.73*Breath);
        Rotate(TEXT("neck_02"),V::ForwardVector,-8.*Lean-9.*Brace+.65*Breath);
        Rotate(TEXT("head"),V::UpVector,Joy*(3.+2.6*FMath::Sin(1.7*T)));
        Rotate(TEXT("head"),V::RightVector,Joy*(2.5+.87*Breath));
        for (int I=0;I<2;++I)
        {
            // His right hand is on screen left when lying face up.
            const double Side=I ? 1. : -1.;
            auto Id=[&](const TCHAR* R,const TCHAR* L) { return Model->GetBoneIndex(I ? L : R); };
            const int A=Id(TEXT("upperarm_r"),TEXT("upperarm_l"));
            const int B=Id(TEXT("lowerarm_r"),TEXT("lowerarm_l"));
            const int H=Id(TEXT("hand_r"),TEXT("hand_l"));
            const int Finger=Id(TEXT("middle_01_r"),TEXT("middle_01_l"));
            if (A>0 && B>0 && H>0 && Finger>0)
            {
                const double Sweep=.29+2.18*Play.Wing[I]*Release;
                const double Reach=S(.0,.44,U)*(1.-S(.53,1.,U))+.26*Brace;
                const double Angle=Sweep+1.14*Reach;
                const double Bend=.11+.21*Reach;
                const double Push=.83*Brace;
                Aim(A,B,{Side*FMath::Sin(Angle),.22*Reach-.22*Push-.06*Lean,-FMath::Cos(Angle)});
                Aim(B,H,{Side*FMath::Sin(Angle-Bend),.36*Reach-.035-.51*Push-.075*Lean,-FMath::Cos(Angle-Bend)});
                Aim(H,Finger,{Side*FMath::Sin(Angle),.16*Reach-.035,-FMath::Cos(Angle)});
            }

            const int HipId=Id(TEXT("thigh_r"),TEXT("thigh_l")),Knee=Id(TEXT("calf_r"),TEXT("calf_l"));
            const int Boot=Id(TEXT("foot_r"),TEXT("foot_l")),Toe=Id(TEXT("ball_r"),TEXT("ball_l"));
            if (HipId<1 || Knee<1 || Boot<1 || Toe<1) continue;
            const double Split=.035+.57*Play.Legs*Release;
            const double Spring=U<=0. ? 9.*FMath::Sin(UE_DOUBLE_PI*Age/Load) : 0.;
            V Ankle(Side*(78.*FMath::Sin(Split)+5.*Tuck),
                Tuck*(-12.+Side*14.*Run),-78.*FMath::Cos(Split)+Spring+Tuck*(29.+8.*Side*Run));
            V Pole(0.,1.,0.);
            V ToeAxis(0.,10.,-6.);
            if (Rise>0.)
            {
                // Draw in the heels, plant the boots, then stand over them.
                const V ExitFoot=Exit-V(0.,0.,Walker->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()-9.);
                V Plant=FMath::Lerp(At({-98.,Side*16.,36.}),ExitFoot+Frame.RotateVector({0.,Side*15.,0.}),S(.50,1.13,Rise));
                Plant.Z+=14.*FMath::Sin(UE_DOUBLE_PI*S(.45,1.14,Rise));
                const double Set=S(.12,.53,Rise);
                Ankle=FMath::Lerp(Ankle,Rotation.UnrotateVector(Plant-Pelvis)+Root-Joint(HipId).GetLocation(),Set);
                Pole=FMath::Lerp(Pole,Rotation.UnrotateVector(Frame.RotateVector({-.71,0.,.71})),Set);
                ToeAxis=FMath::Lerp(ToeAxis,Rotation.UnrotateVector(Frame.RotateVector({-10.,0.,-6.})),Sit);
            }
            const double L1=Local[Knee].GetLocation().Size(),L2=Local[Boot].GetLocation().Size();
            const double D=FMath::Clamp(Ankle.Size(),FMath::Abs(L1-L2)+.01,L1+L2-.01);
            const V Axis=Ankle.GetSafeNormal();
            const double Along=(L1*L1+D*D-L2*L2)/(2.*D);
            const V Thigh=Axis*Along+V::VectorPlaneProject(Pole,Axis).GetSafeNormal()*
                FMath::Sqrt(FMath::Max(0.,L1*L1-Along*Along));
            Aim(HipId,Knee,Thigh);
            Aim(Knee,Boot,Axis*D-Thigh);
            Aim(Boot,Toe,ToeAxis);
        }
        Model->SetWorldTransform(FTransform(Rotation,Pelvis-Rotation.RotateVector(Root)));
        Model->RefreshBoneTransforms();
        Expression(Joy);
        const bool Visible=Age>.22 && Rise<1.62;
        // FWLGPlayerBody already chose mittens or bare hands this frame.
        // Hide all socket children near the lens, but preserve that choice
        // when the camera pulls back, including Play From Here.
        Model->SetHiddenInGame(!Visible,!Visible);
        if (Cheeks.IsValid()) Cheeks->SetHiddenInGame(!Visible);
    }

    // Draw only the controls. Both the avatar and the accumulating mark are
    // world geometry. Project the next cue beyond the corresponding limb.
    bool Draw(UCanvas* C,APlayerController* PC) const
    {
        if (!PC) return false;
        const double W=C->SizeX,H=C->SizeY,K=FMath::Min(W/920.,H/780.);
        if (K<=0.) return Live;
        constexpr uint32 Pale=FWLGFieldHUD::Paper,Blue=FWLGFieldHUD::Muted,Deep=WLGHuntPanel::FTaskCorner::Back,
            Ink=0x102239ff,Gold=FWLGFieldHUD::Gold,Mint=FWLGFieldHUD::Mint;
        if (!Live)
        {
            if (!Offer || PC->GetViewTarget()!=PC->GetPawn()) return false;
            V2 Mark;
            const uint32 Edge=InRange ? Mint : Gold;
            if (PC->ProjectWorldLocationToScreen(Drift.Centre+V(0.,0.,42.),Mark,true) &&
                Mark.X>26.*K && Mark.X<W-26.*K && Mark.Y>90.*K && Mark.Y<H*.67)
            {
                const Painter Tip{C,K,Mark.X,Mark.Y-K*(14.+4.*FMath::Sin(4.*NearTime))};
                for (int I:{-1,1})
                {
                    Tip.Rule(13.*I,-9,0,0,6.,Deep);
                    Tip.Rule(13.*I,-9,0,0,3.,Edge);
                }
            }
            // The note sits below the world marker, clear of the equipment
            // belt even on a narrow viewport. Nothing slides at CanReach.
            const double Scale=FMath::Min(K,W/1250.);
            const double BeltLeft=W-326.*FMath::Min(W/950.,H/800.);
            const V2 Centre(FMath::Min(W*.5,BeltLeft-244.*Scale),H*.8);
            const Painter P{C,Scale,Centre.X,Centre.Y};
            FWLGIceRim::Wash(C,Centre-V2(223.,47.)*Scale,V2(446.,94.)*Scale,
                Painter::Color(WLGHuntPanel::FTaskCorner::Back),.11);
            P.Text(TEXT("Разбегись и прыгни в сугроб"),0,-24,24,416,FWLGFieldHUD::Paper,true);
            auto Place=[&](double X) { return Centre+V2(X,16.)*Scale; };
            FWLGKeycap::Draw(C,Place(-122.),Scale,42.,TEXT("W"));
            WLGStream::RawText(C,TEXT("+"),Place(-87.),22.*Scale,23.*Scale,Painter::Color(Pale));
            FWLGKeycap::Draw(C,Place(-34.),Scale,78.,TEXT("Shift"));
            WLGStream::RawText(C,TEXT("›"),Place(21.),28.*Scale,24.*Scale,Painter::Color(Pale));
            FWLGKeycap::Space(C,Place(90.),Scale,InRange);
            return false;
        }
        if (Rise>=0. || Play.Leave) return true;
        // Use the task card's wash, inset and type hierarchy. Keep the centre
        // of the overhead shot clear, including the lower pair of timed cues.
        auto Backing=[&](V2 Mid,double Width,double Height)
        {
            const V2 Extent=V2(Width,Height)*K;
            FWLGIceRim::Wash(C,Mid-Extent*.5,Extent,Painter::Color(Deep),Height<60. ? .13 : .18);
        };
        if (RestTime()>=.0)
        {
            const V2 At(W*.5,H-45.*K);
            const Painter Footer{C,K,At.X,At.Y};
            Backing(At,178.,50.);
            FWLGKeycap::Draw(C,At-V2(54.*K,0.),.9*K,40.,TEXT("E"));
            Footer.Text(TEXT("Встать"),19,0,22,106,Pale,true);
        }
        if (!Play.Ready) return true;
        constexpr double Width=WLGHuntPanel::FTaskCorner::Width;
        const V2 Top(W*.5,55.*K);
        const Painter Bar{C,K,Top.X-Width*.5*K,Top.Y-35.*K};
        Backing(Top,Width,70.);
        const bool Done=Play.Finished();
        Bar.Text(Done ? TEXT("ЗАДАНИЕ ВЫПОЛНЕНО") : TEXT("Снежный ангел"),16,17,16,Width-87,Done ? Gold : Blue);
        Bar.Text(FString::Printf(TEXT("%d / %d"),Play.Step,Q::Count),Width-36,17,15,51,Pale,true);
        if (Done)
        {
            Bar.Text(TEXT("Снежный ангел готов!"),16,45,22,Width-29,Pale);
            return true;
        }
        const auto Key=Play.Cue();
        // Left and right here are screen positions. Denis is lying face up.
        const TCHAR* Action=nullptr;
        switch (Key)
        {
        case Q::Left: Action=Play.Step<2 ? TEXT("Подними руку слева") : TEXT("Опусти руку слева"); break;
        case Q::Right: Action=Play.Step<2 ? TEXT("Подними руку справа") : TEXT("Опусти руку справа"); break;
        case Q::Space: Action=TEXT("Разведи ноги"); break;
        case Q::Sprint: Action=TEXT("Сведи ноги"); break;
        case Q::West: Action=TEXT("Проведи мышью влево"); break;
        case Q::East: Action=TEXT("Проведи мышью вправо"); break;
        default: return true;
        }
        Bar.Text(Action,16,45,22,Width-29,Pale);
        const bool Mouse=Key==Q::West || Key==Q::East;
        const bool Feet=Play.Timed();
        const double Side=Key==Q::Left || Key==Q::West || Key==Q::Space ? -1. : 1.;
        V2 Spot;
        if (!PC->ProjectWorldLocationToScreen(At({Feet ? -54. : 38.,Side*(Feet ? 96. : 128.),38.}),Spot,true))
            Spot={W*.5+Side*W*.27,H*(Feet ? .71 : .38)};
        Spot.X=FMath::Clamp(Spot.X,105.*K,W-105.*K);
        Spot.Y=FMath::Clamp(Spot.Y,142.*K,H-(Feet ? 176. : 120.)*K);
        const bool Accepted=Play.Motion>0.;
        const bool Now=Play.Lit() || Accepted;
        const double Press=Accepted ? FMath::Sin(UE_DOUBLE_PI*Play.Motion/Q::Stroke) : 0.;
        const double Pulse=Now ? .5+.5*FMath::Cos(6.*Play.Beat) : 0.;
        const double Radius=Feet || Mouse ? 74. : 34.;
        const uint32 Color=Accepted ? Mint : Now ? Gold : Blue;
        const Painter Keycap{C,K,Spot.X,Spot.Y+Press*6.*K};
        const V2 Mid(Keycap.X,Keycap.Y);
        if (Mouse)
        {
            FWLGKeycap::Draw(C,Mid,1.25*K,118.,TEXT(""),Now);
            Keycap.Text(TEXT("Мышь"),-Side*19.,-2,24,93,Ink,true);
            Keycap.Rule(36.*Side,-2,61.*Side,-2,3,Ink);
            for (int I:{-1,1}) Keycap.Rule(52.*Side,I*9.-2,61.*Side,-2,3,Ink);
        }
        else if (Key==Q::Space) FWLGKeycap::Space(C,Mid,1.32*K,Now);
        else FWLGKeycap::Draw(C,Mid,1.26*K,Feet ? 111. : 53.,
            Key==Q::Left ? TEXT("A") : Key==Q::Right ? TEXT("D") : TEXT("Shift"),Now);
        for (int I:{-1,1})
        {
            const double X=I*(Radius+9.+Pulse*7.);
            Keycap.Rule(X,-10.,X+I*5.,-15.,2.5,Color);
            Keycap.Rule(X,5.,X+I*7.,5.,2.5,Color);
        }
        if (Feet && !Accepted)
        {
            const V2 At(W*.5,H-107.*K);
            const Painter Hint{C,K,At.X,At.Y};
            Backing(At,Width,46.);
            Hint.Text(Play.Retry>0. ? TEXT("Ещё раз") : Now ? TEXT("Нажми сейчас") : TEXT("Жди золотой подсветки"),
                      0,0,22,Width-29,Now ? Gold : Pale,true);
        }
        return true;
    }
};
