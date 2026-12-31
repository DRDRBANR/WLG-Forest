#pragma once
#include "CoreMinimal.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Math/Float16.h"
#include "StaticMeshResources.h"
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
    static constexpr int Margin=Half-46;
    TWeakObjectPtr<AActor> Bank;
    TWeakObjectPtr<UProceduralMeshComponent> Surface;
    TWeakObjectPtr<UInstancedStaticMeshComponent> Flakes;
    TArray<V> Vertices,Normals;
    TArray<double> Rest;
    TArray<float> Imprint;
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

    // Keep 111 x 111 samples. The stamp gets 3 cm spacing and the spacing
    // grows continuously through the broad shoulder, below the ground edge.
    static double Axis(int I)
    {
        const double K=FMath::Abs(I-Half);
        const double Tail=FMath::Max(0.,K-34.);
        return (I<Half ? -1. : 1.)*(3.*K+.15*Tail*Tail);
    }

    static double Radius(double X,double Y)
    {
        const double R=FMath::Sqrt(X*X+Y*Y);
        return R+FMath::SmoothStep(80.,160.,R)*
            (5.8*FMath::Sin(.021*X+.018*Y)+4.1*FMath::Sin(.023*Y-.014*X));
    }

    static double Height(double X,double Y)
    {
        // A broad crown and a C2 shoulder. End beneath the terrain, with
        // almost no relative slope where the two meshes actually intersect.
        const double R=Radius(X,Y);
        const double U=FMath::Clamp((R-82.)/118.,0.,1.);
        const double Cover=1.-U*U*U*(10.+U*(6.*U-15.));
        const double Swell=FMath::SmoothStep(0.,135.,R);
        const double Wind=.47*FMath::Sin(.025*X+.018*Y)+.26*FMath::Sin(.042*Y-.012*X);
        return Cover*(Top-.95*Swell+(.41+Swell)*Wind)-1.8*FMath::SmoothStep(190.,220.,R);
    }

    // Land_Story is a one-metre grid with the NE/SW diagonal. Evaluate the
    // actual two triangle planes, including the vertex normal interpolation.
    // Probe once, directly on the ground, so a nearby sled cannot affect it.
    struct FGround
    {
        static constexpr int Width=9;
        double Z[Width][Width]={};
        double X0=0.,Y0=0.;

        template<class F> void Sample(const V& Origin,F Probe)
        {
            X0=100.*FMath::RoundToDouble(Origin.X*.01)-400.-Origin.X;
            Y0=100.*FMath::RoundToDouble(Origin.Y*.01)-400.-Origin.Y;
            for (int J=0;J<Width;++J)
            for (int I=0;I<Width;++I)
                Z[J][I]=Probe(X0+100.*I,Y0+100.*J);
        }

        V Normal(int I,int J) const
        {
            return V(Z[J][I-1]-Z[J][I+1],Z[J-1][I]-Z[J+1][I],200.).GetSafeNormal();
        }

        double At(double X,double Y,V* Nrm=nullptr) const
        {
            const double U=(X-X0)*.01,W=(Y-Y0)*.01;
            int I=int(U),J=int(W);
            double A=U-I,B=W-J;
            int D=1;
            if (A+B>1.) { ++I; ++J; D=-1; A=1.-A; B=1.-B; }
            if (Nrm)
                *Nrm=((1.-A-B)*Normal(I,J)+A*Normal(I+D,J)+B*Normal(I,J+D)).GetSafeNormal();
            return (1.-A-B)*Z[J][I]+A*Z[J][I+D]+B*Z[J+D][I];
        }

        static double UV(double World,double Span,bool HalfUV)
        {
            // Match precision at the original 1 m vertices, then interpolate.
            // Quantizing every bank vertex separately would produce stripes.
            const double U=World*.01,I=FMath::FloorToDouble(U);
            const auto Stored=[&](double Cell)
            {
                const float Value=float(.5+Cell/Span);
                return HalfUV ? double(float(FFloat16(Value))) : double(Value);
            };
            return FMath::Lerp(Stored(I),Stored(I+1.),U-I);
        }
    };

    // Distance to the swept sector. Cache the two edge directions instead
    // of doing two atan2/sin/cos triples per stamp vertex on every stroke.
    struct FFan
    {
        double X0,Y0,X1,Y1,Length;
        FFan(double Start,double End,double Reach):
            X0(-FMath::Cos(Start)),Y0(FMath::Sin(Start)),
            X1(-FMath::Cos(End)),Y1(FMath::Sin(End)),Length(Reach) {}

        double Distance(double X,double Y) const
        {
            const double Along=FMath::Max(X0*X+Y0*Y,X1*X+Y1*Y);
            if (Along>0. && X0*Y<=Y0*X && X1*Y>=Y1*X)
                return FMath::Max(0.,FMath::Sqrt(X*X+Y*Y)-Length);
            const double D=FMath::Clamp(Along,0.,Length);
            return FMath::Sqrt(FMath::Max(0.,X*X+Y*Y+D*(D-2.*Along)));
        }
    };

    static double Join(double A,double B)
    {
        const double D=FMath::Max(0.,4.-FMath::Abs(A-B));
        return FMath::Min(A,B)-.0625*D*D;
    }

    double Relief(double X,double Y,const FFan* Fans) const
    {
        const double Side=FMath::Abs(Y);
        const double Body=FMath::Sqrt(FMath::Square(X-FMath::Clamp(X,0.,48.))+Y*Y)-17.5;
        const double Head=FMath::Sqrt(FMath::Square(X-76.)+Y*Y)-13.;
        const double Arm=Fans[Y<0. ? 0 : 1].Distance(X-51.,Side-24.)-8.5;
        const double Boot=Fans[2].Distance(X,Side-11.)-8.;
        const double Edge=Join(Join(Body,Head),Join(Arm,Boot));
        const double Press=1.-FMath::SmoothStep(-5.3,6.6,Edge);
        const double Lip=FMath::SmoothStep(1.,7.,Edge)*(1.-FMath::SmoothStep(7.,14.,Edge));
        return Depth*(2.15*Lip-(8.+4.*(1.-FMath::SmoothStep(-2.,6.,Body)))*Press);
    }

    void Slope(int Border,const FGround* Ground=nullptr)
    {
        for (int J=Border;J<N-Border;++J)
        for (int I=Border;I<N-Border;++I)
        {
            const int K=J*N+I;
            const V& P=Vertices[K];
            if (Border && P.X*P.X+P.Y*P.Y>164.*164.) continue;
            const int L=K-int(I>0),R=K+int(I<N-1);
            const int D=J>0 ? -N : 0,U=J<N-1 ? N : 0;
            // A separable 1:2:1 transverse filter prevents a diagonal grid
            // from being visible in the normals at the cuff and boot edges.
            const double DX=(Vertices[R+D].Z-Vertices[L+D].Z+2.*(Vertices[R].Z-Vertices[L].Z)+
                Vertices[R+U].Z-Vertices[L+U].Z)/(4.*(Vertices[R].X-Vertices[L].X));
            const double DY=(Vertices[L+U].Z-Vertices[L+D].Z+2.*(Vertices[K+U].Z-Vertices[K+D].Z)+
                Vertices[R+U].Z-Vertices[R+D].Z)/(4.*(Vertices[K+U].Y-Vertices[K+D].Y));
            V Normal=V(-DX,-DY,1.).GetSafeNormal();
            if (Ground && P.X*P.X+P.Y*P.Y>164.*164.)
            {
                V Under;
                Ground->At(P.X,P.Y,&Under);
                Normal=FMath::Lerp(Normal,Under,FMath::SmoothStep(169.,194.,Radius(P.X,P.Y))).GetSafeNormal();
            }
            Normals[K]=Normal;
            Tangents[K]=FProcMeshTangent(V(Normal.Z,0.,-Normal.X).GetSafeNormal(),false);
        }
    }

    void Sculpt()
    {
        const FFan Fans[]={{.29,.29+2.18*Spread[0],72.},{.29,.29+2.18*Spread[1],72.},
                           {.035,.035+.57*Open,84.}};
        for (int J=Margin;J<N-Margin;++J)
        for (int I=Margin;I<N-Margin;++I)
        {
            const int K=J*N+I;
            const V& P=Vertices[K];
            if (P.X*P.X+P.Y*P.Y>152.*152.) continue;
            const V Local=Frame.UnrotateVector({P.X,P.Y,0.});
            Imprint[K]=Depth>0. ? float(Relief(Local.X,Local.Y,Fans)) : 0.f;
        }
        // Smooth displacement separately from the resting snow. This never
        // accumulates blur over repeated strokes, and Fresh restores the bank.
        for (int J=Margin;J<N-Margin;++J)
        for (int I=Margin;I<N-Margin;++I)
        {
            const int K=J*N+I;
            Vertices[K].Z=Rest[K]+.52*Imprint[K]+.12*(Imprint[K-1]+Imprint[K+1]+Imprint[K-N]+Imprint[K+N]);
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
        auto* Ground=Hit.GetComponent();
        auto* Snow=Ground->GetMaterial(0);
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
        // Use the exact same textured snow and environmental lighting.
        // No local warm lamp or extra tint on this patch.
        Mesh->SetMaterial(0,Snow);
        Mesh->SetReceivesDecals(Ground->bReceivesDecals);
        bool HalfUV=false;
        if (const auto* Component=Cast<UStaticMeshComponent>(Ground))
            if (const UStaticMesh* Land=Component->GetStaticMesh())
                if (const auto* Render=Land->GetRenderData(); Render && !Render->LODResources.IsEmpty())
                    HalfUV=!Render->LODResources[0].VertexBuffers.StaticMeshVertexBuffer.GetUseFullPrecisionUVs();
        const FCollisionQueryParams Trace(SCENE_QUERY_STAT(WLGAngelRim),true,Player);
        FGround Patch;
        Patch.Sample(Centre,[&](double X,double Y)
        {
            FHitResult Sample;
            const V P=Centre+V(X,Y,0.);
            if (Ground->LineTraceComponent(Sample,P+V(0.,0.,145.),P-V(0.,0.,185.),Trace))
                return Sample.ImpactPoint.Z-Centre.Z;
            // Keep a valid bank even if an individual cell is not resident.
            const V& Up=Hit.ImpactNormal;
            return -(X*Up.X+Y*Up.Y)/Up.Z;
        });
        const double Anchor=Patch.At(0.,0.);
        TArray<int32> Faces;
        TArray<FVector2D> UV;
        Vertices.SetNum(N*N); Normals.SetNum(N*N); Tangents.SetNum(N*N);
        Rest.SetNum(N*N); Imprint.SetNumZeroed(N*N); UV.Reserve(N*N); Faces.Reserve(6*(N-1)*(N-1));
        for (int J=0;J<N;++J)
        for (int I=0;I<N;++I)
        {
            const int K=J*N+I;
            const double X=Axis(I),Y=Axis(J);
            Rest[K]=Height(X,Y)+Patch.At(X,Y)-Anchor*(1.-FMath::SmoothStep(0.,156.,Radius(X,Y)));
            Vertices[K]={X,Y,Rest[K]};
            // Match Land_Story's original 384 x 320 m powder UVs at the rim.
            UV.Emplace(FGround::UV(Centre.X+X,384.,HalfUV),FGround::UV(Centre.Y+Y,320.,HalfUV));
            if (I && J)
            {
                if ((I+J)&1) Faces.Append({K-N-1,K-1,K,K-N-1,K,K-N});
                else Faces.Append({K-N-1,K-1,K-N,K-N,K-1,K});
            }
        }
        Slope(0,&Patch);
        Mesh->CreateMeshSection(0,Vertices,Faces,Normals,UV,{},Tangents,false);
        Mesh->RegisterComponent();
        Surface=Mesh;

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
    }

    void Reset()
    {
        if (auto* A=Bank.Get(); A && A->GetWorld() && !A->GetWorld()->bIsTearingDown) A->Destroy();
        *this=FWLGSnowDrift{};
    }
};
