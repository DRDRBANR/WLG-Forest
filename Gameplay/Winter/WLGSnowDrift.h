#pragma once
#include "CoreMinimal.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"

// Game time only. No deadline, score or failure state. The same key must be
// released between gestures, even if the driver repeats IE_Pressed in PIE.
struct FWLGSnowPlay
{
    enum EKey { Left=1, Right=2, Space=4, Sprint=8, Stand=16, West=32, East=64, Done=0 };
    static constexpr int Count=8;
    static constexpr double ReadyAt=1.86, Stroke=.42;
    int Held=0, Step=0;
    bool Leave=false, Ready=false;
    double Beat=0., Drag=0., Motion=0., Retry=0.;
    double Wing[2]={}, Legs=0., From=0., To=0.;
    int Limb=0;

    static double Ease(double T)
    {
        return T<=0. ? 0. : T>=1. ? 1. : T*T*(3.-2.*T);
    }

    // Walking and running have overlapping capture distances. Use actual
    // forward momentum, so holding Shift while stationary adds no range.
    static bool CanReach(double Distance,double Facing,double Speed,double Towards)
    {
        if (Distance<74.) return true;
        if (Facing<.75 || (Speed>95. && Towards<.42*Speed)) return false;
        return Distance<=192.+.61*(Towards>0. ? (Towards<380. ? Towards : 380.) : 0.);
    }
    EKey Cue() const
    {
        constexpr EKey Order[Count]={Left,Right,Space,West,East,Sprint,Left,Right};
        return Step<Count ? Order[Step] : Done;
    }
    bool Timed() const { return Cue()==Space || Cue()==Sprint; }
    bool Lit() const { return !Timed() || (Beat>=.30 && Beat<=1.40); }
    bool Waiting() const { return Ready && !Leave && Motion<=0. && Step<Count; }
    bool Finished() const { return Step==Count && Motion<=0.; }
    double& Value() { return Limb==2 ? Legs : Wing[Limb]; }

    // Return the accepted gesture once, to launch its spray and sound.
    EKey Tick(double Dt,double SinceLanding,int Down,double DX)
    {
        const int Edges=Down & ~Held;
        Held=Down;
        if (Edges & Stand) Leave=true;
        if (Leave || SinceLanding<ReadyAt) return Done;
        if (!Ready) { Ready=true; return Done; }
        if (Motion>0.)
        {
            Motion-=Dt;
            if (Motion<=0.) Motion=0.;
            Value()=From+(To-From)*Ease(1.-Motion/Stroke);
            if (!Motion) { ++Step; Beat=Drag=Retry=0.; }
            return Done;
        }
        if (Finished()) return Done;
        Beat+=Dt;
        if (Beat>=1.72) Beat-=1.72;
        if (Retry>0.) Retry-=Dt;
        const EKey Key=Cue();
        Limb=Key==Left || Key==West ? 0 : Key==Right || Key==East ? 1 : 2;
        if (Key==West || Key==East)
        {
            const double Travel=DX*(Key==West ? -1. : 1.);
            if (Travel>0.) Drag+=Travel;
            if (Drag>32.) Drag=32.;
            // Even short movements immediately sweep the sleeve through snow.
            Value()=.52+.40*Ease(Drag/32.);
            if (Drag<32.) return Done;
        }
        else
        {
            if (!(Edges & Key)) return Done;
            if (!Lit()) { Retry=.34; return Done; }
        }
        From=Value();
        To=Key==Sprint ? 0. : Key==Space || Key==West || Key==East ? 1. : Step<2 ? .52 : .08;
        Motion=Stroke;
        Retry=0.;
        return Key;
    }
};

// A penetrable bank over the actual snow mesh. The road, its navigation,
// capsule contacts, and visibility traces used by the sled stay untouched.
class FWLGSnowDrift
{
    using V=FVector;
    static constexpr int Half=55, N=2*Half+1, Particles=128;
    static constexpr double Pitch=4.;
    TWeakObjectPtr<AActor> Bank;
    TWeakObjectPtr<UProceduralMeshComponent> Surface;
    TWeakObjectPtr<UInstancedStaticMeshComponent> Flakes;
    TWeakObjectPtr<UPointLightComponent> Bounce;
    TArray<V> Vertices,Normals;
    TArray<double> Rest;
    TArray<FProcMeshTangent> Tangents;
    TArray<FTransform> Transforms;
    struct FParticle
    {
        V Start=V::ZeroVector, Speed=V::ZeroVector;
        double Age=2., Life=0., Width=0., Spin=0.;
    };
    FParticle Powder[Particles];
    FRandomStream Seed{222};
    int Next=0;
    bool Airborne=false;
    double Depth=0., Spread[2]={}, Open=0.;
    FQuat Frame=FQuat::Identity;

    static double Height(double X,double Y)
    {
        const double R=FMath::Sqrt(X*X+Y*Y);
        const double Roll=FMath::SmoothStep(86.,150.,R);
        const double Rim=R+Roll*(7.*FMath::Sin(.028*X+.018*Y)+5.*FMath::Cos(.036*Y-.014*X));
        return 29.-37.*FMath::SmoothStep(110.,210.,Rim)
            +(.45+Roll*1.6)*(FMath::Sin(.049*X+.041*Y)+.68*FMath::Cos(.083*Y-.016*X));
    }
    // Distance from the swept limb segment. The angle is measured from
    // the feet towards the crown in the plane of the bank.
    static double Sweep(double X,double Y,double Start,double Last,double Length)
    {
        const double Angle=FMath::Clamp(FMath::Atan2(Y,-X),Start,Last);
        const double C=-FMath::Cos(Angle),S=FMath::Sin(Angle);
        const double D=FMath::Clamp(C*X+S*Y,0.,Length);
        return FMath::Sqrt(FMath::Square(X-C*D)+FMath::Square(Y-S*D));
    }
    double Relief(double X,double Y) const
    {
        const double Side=FMath::Abs(Y);
        const double Body=FMath::Sqrt(FMath::Square(X-FMath::Clamp(X,0.,48.))+Y*Y)-17.5;
        const double Head=FMath::Sqrt(FMath::Square(X-76.)+Y*Y)-13.;
        const double Arm=Sweep(X-51.,Side-24.,.29,.29+2.18*Spread[Y<0. ? 0 : 1],72.)-8.5;
        const double Boot=Sweep(X,Side-11.,.035,.035+.57*Open,84.)-8.;
        const double Edge=FMath::Min(FMath::Min(Body,Head),FMath::Min(Arm,Boot));
        const double Press=1.-FMath::SmoothStep(-4.,5.,Edge);
        const double Lip=FMath::SmoothStep(1.,6.,Edge)*(1.-FMath::SmoothStep(6.,13.,Edge));
        return Depth*(2.45*Lip-(8.+4.*(1.-FMath::SmoothStep(-2.,6.,Body)))*Press);
    }

    void Slope(int Margin)
    {
        for (int J=Margin;J<N-Margin;++J)
        for (int I=Margin;I<N-Margin;++I)
        {
            const int K=J*N+I;
            const V DX=Vertices[K+int(I<N-1)]-Vertices[K-int(I>0)];
            const V DY=Vertices[K+(J<N-1 ? N : 0)]-Vertices[K-(J>0 ? N : 0)];
            Normals[K]=(DX^DY).GetSafeNormal();
            Tangents[K]=FProcMeshTangent(DX.GetSafeNormal(),false);
        }
    }

    void Sculpt()
    {
        // Only the inner 2.8 m change, and only while a new area is pressed.
        constexpr int Margin=Half-35;
        for (int J=Margin;J<N-Margin;++J)
        for (int I=Margin;I<N-Margin;++I)
        {
            const int K=J*N+I;
            V& P=Vertices[K];
            const V Local=Frame.UnrotateVector({P.X,P.Y,0.});
            P.Z=Rest[K]+(Depth>0. ? Relief(Local.X,Local.Y) : 0.);
        }
        Slope(Margin-1);
        Surface->UpdateMeshSection(0,Vertices,Normals,{},{},Tangents);
    }

public:
    // The left shoulder of path 0, between its third and fourth lamps.
    V Centre=V(-9700.,445.,1912.);
    static constexpr double Top=29.;
    bool Valid() const { return Bank.IsValid() && Surface.IsValid(); }

    static bool Floor(ACharacter* Player,V P,FHitResult& Hit)
    {
        const FCollisionQueryParams Params(SCENE_QUERY_STAT(WLGAngelGround),true,Player);
        return Player->GetWorld()->LineTraceSingleByChannel(Hit,P+V(0.,0.,130.),P-V(0.,0.,170.),
                ECC_Visibility,Params) && Hit.GetComponent() && Hit.ImpactNormal.Z>.88 &&
            Hit.GetComponent()->ComponentHasTag(TEXT("WLG_SnowGround"));
    }

    bool Build(ACharacter* Player)
    {
        if (Valid()) return true;
        FHitResult Hit;
        if (!Floor(Player,Centre,Hit)) return false;
        auto* Snow=Hit.GetComponent()->GetMaterial(0);
        if (!Snow) return false;
        Centre.Z=Hit.ImpactPoint.Z;
        FActorSpawnParameters Params;
        Params.ObjectFlags|=RF_Transient;
        auto* A=Player->GetWorld()->SpawnActor<AActor>(Params);
        if (!A) return false;
        Bank=A;
        A->Tags.Add(TEXT("WLG_SnowAngel"));
        auto* Mesh=NewObject<UProceduralMeshComponent>(A,NAME_None,RF_Transient);
        A->SetRootComponent(Mesh);
        Mesh->SetMobility(EComponentMobility::Movable);
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mesh->SetGenerateOverlapEvents(false);
        Mesh->SetCanEverAffectNavigation(false);
        Mesh->SetWorldLocation(Centre);
        Mesh->SetMaterial(0,Snow);
        Mesh->SetReceivesDecals(false);
        TArray<int32> Faces;
        TArray<FVector2D> UV;
        Vertices.SetNum(N*N); Normals.SetNum(N*N); Tangents.SetNum(N*N);
        Rest.SetNum(N*N); UV.Reserve(N*N); Faces.Reserve(6*(N-1)*(N-1));
        for (int J=0;J<N;++J)
        for (int I=0;I<N;++I)
        {
            const int K=J*N+I;
            const double X=(I-Half)*Pitch, Y=(J-Half)*Pitch;
            Rest[K]=Height(X,Y);
            Vertices[K]={X,Y,Rest[K]};
            // Match Land_Story's original 384 x 320 m powder UVs at the rim.
            UV.Emplace(.5+(Centre.X+X)/38400.,.5+(Centre.Y+Y)/32000.);
            if (I && J) Faces.Append({K-N-1,K-1,K,K-N-1,K,K-N});
        }
        Slope(0);
        Mesh->CreateMeshSection(0,Vertices,Faces,Normals,UV,{},Tangents,false);
        Mesh->RegisterComponent();
        Surface=Mesh;

        auto* Light=NewObject<UPointLightComponent>(A,NAME_None,RF_Transient);
        Light->SetupAttachment(Mesh);
        Light->SetMobility(EComponentMobility::Movable);
        Light->SetCastShadows(false);
        Light->SetIntensityUnits(ELightUnits::Candelas);
        Light->SetLightColor(FLinearColor(1.f,.78f,.56f));
        Light->SetSourceRadius(23.f);
        Light->SetAttenuationRadius(292.f);
        Light->SetRelativeLocation({-74.,97.,118.});
        Light->SetIntensity(3.2f);
        Light->RegisterComponent();
        Bounce=Light;

        auto* Plane=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Plane.Plane"));
        auto* Material=LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Game/WLG_Story/Materials/M_WLGSnowfall.M_WLGSnowfall"));
        if (Plane && Material)
        {
            auto* C=NewObject<UInstancedStaticMeshComponent>(A,NAME_None,RF_Transient);
            C->SetupAttachment(Mesh);
            C->SetMobility(EComponentMobility::Movable);
            C->SetStaticMesh(Plane);
            C->SetMaterial(0,Material);
            C->SetForceDisableNanite(true);
            C->SetCanEverAffectNavigation(false);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetGenerateOverlapEvents(false);
            C->SetCastShadow(false);
            C->SetAffectDistanceFieldLighting(false);
            C->SetReceivesDecals(false);
            C->SetVisibleInRayTracing(false);
            C->RegisterComponent();
            Flakes=C;
        }
        return true;
    }

    void Fresh(FQuat Axes)
    {
        Frame=Axes;
        if (Depth>0.) { Depth=0.; Sculpt(); }
        Spread[0]=Spread[1]=Open=0.;
        if (auto* L=Bounce.Get())
        {
            L->SetRelativeLocation(Frame.RotateVector({32.,-76.,136.}));
            L->SetIntensity(5.2f);
        }
    }

    void Press(double Contact,const FWLGSnowPlay& Play)
    {
        if (!Valid() || (Contact<=Depth && Play.Wing[0]<=Spread[0] &&
            Play.Wing[1]<=Spread[1] && Play.Legs<=Open)) return;
        Depth=FMath::Max(Depth,Contact);
        for (int I=0;I<2;++I) Spread[I]=FMath::Max(Spread[I],Play.Wing[I]);
        Open=FMath::Max(Open,Play.Legs);
        Sculpt();
    }

    // One bounded, depth-tested world batch. Large soft clusters lose speed
    // to drag. Smaller grains leave the same contact at a steeper angle.
    void Burst(double Side,double Along,double Across,double Strength,int Count)
    {
        if (!Flakes.IsValid()) return;
        for (int I=0;I<Count;++I)
        {
            auto& P=Powder[Next++%Particles];
            const double Angle=Seed.FRandRange(-1.17,1.17);
            const double Out=Strength*Seed.FRandRange(98.,296.);
            const double S=Side!=0. ? Side : I%2 ? 1. : -1.;
            const bool Dust=I%4==0;
            P.Start=Frame.RotateVector({Along+Seed.FRandRange(-21.,21.),S*(Across+Seed.FRandRange(0.,10.)),Top+3.});
            P.Speed=Frame.RotateVector({Out*FMath::Sin(Angle),S*Out*FMath::Cos(Angle),
                Strength*Seed.FRandRange(116.,342.)});
            P.Age=-Seed.FRandRange(0.,.09);
            P.Life=Seed.FRandRange(.48,1.08);
            P.Width=Seed.FRandRange(.8,2.1)*(Dust ? 6.8 : 1.42);
            P.Spin=Seed.FRandRange(-5.,5.);
        }
        Airborne=true;
    }

    void Fly(double Dt,const V& Eye)
    {
        auto* C=Flakes.Get();
        if (!Airborne || !C) return;
        Transforms.Reset(Particles);
        Airborne=false;
        for (auto& P:Powder)
        {
            P.Age+=Dt;
            const double T=FMath::Max(0.,P.Age);
            const double Drag=P.Width>6. ? 3.6 : 1.75;
            const double Travel=(1.-FMath::Exp(-Drag*T))/Drag;
            const V At=P.Start+P.Speed*Travel-V(0.,0.,(980./Drag)*(T-Travel));
            const V ToEye=Eye-Centre-At;
            const bool Alive=T<P.Life && At.Z>Top-3.;
            Airborne|=Alive;
            const double Size=Alive && P.Age>=0. ? P.Width*.01*(1.-FMath::SmoothStep(.53,1.,T/P.Life))*
                FMath::SmoothStep(8.,39.,ToEye.Size()) : 0.;
            const FQuat Q=FRotationMatrix::MakeFromZ(ToEye).ToQuat()*FQuat(V::UpVector,P.Spin*T);
            Transforms.Emplace(Q,Alive ? At : V::ZeroVector,V(FMath::Max(.0001,Size),FMath::Max(.0001,.71*Size),.01));
        }
        C->SetVisibility(Airborne);
        if (!Airborne) return;
        if (!C->GetInstanceCount()) C->AddInstances(Transforms,false,false,false);
        else
        {
            C->BatchUpdateInstancesTransforms(0,Transforms,false,false,true);
            C->MarkRenderInstancesDirty();
        }
    }

    void Finish()
    {
        for (auto& P:Powder) P.Age=2.;
        Airborne=false;
        if (Flakes.IsValid()) Flakes->SetVisibility(false);
        if (Bounce.IsValid()) Bounce->SetIntensity(3.2f);
    }

    void Reset()
    {
        if (auto* A=Bank.Get(); A && A->GetWorld() && !A->GetWorld()->bIsTearingDown) A->Destroy();
        *this=FWLGSnowDrift{};
    }
};
