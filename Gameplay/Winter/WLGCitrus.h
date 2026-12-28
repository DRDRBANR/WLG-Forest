#pragma once

#include "CoreMinimal.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"
#include "Math/RotationMatrix.h"
#include "ProceduralMeshComponent.h"

// Two independent impacts, evaluated from the shot clock, in world centimetres.
// No particle actors, physics bodies, timers, or changes to the level.
class FWLGCitrus
{
    using V=FVector;
    using FBatch=UInstancedStaticMeshComponent;
    static constexpr double Tau=2.*UE_DOUBLE_PI;
    static double Ease(double A,double B,double T) { return FMath::SmoothStep(A,B,T); }
    static V Radial(double A) { return V(FMath::Cos(A),FMath::Sin(A),0.); }
    static V Up(double Z) { return V(0.,0.,Z); }

    template<class T>
    static T* Part(AActor* Owner)
    {
        auto* C=NewObject<T>(Owner,NAME_None,RF_Transient);
        Owner->AddInstanceComponent(C);
        C->SetupAttachment(Owner->GetRootComponent());
        C->SetAbsolute(true,true,true);
        C->SetMobility(EComponentMobility::Movable);
        C->SetCanEverAffectNavigation(false);
        C->SetVisibility(false);
        return C;
    }

    template<class T>
    static T* Surface(AActor* Owner)
    {
        auto* C=Part<T>(Owner);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetGenerateOverlapEvents(false);
        C->SetCastShadow(false);
        C->SetVisibleInRayTracing(false);
        C->SetAffectDistanceFieldLighting(false);
        C->SetReceivesDecals(false);
        return C;
    }

    // Both additive materials use view-dependent lobes. Keep these batches
    // separate from the opaque drops so sparks test correctly against the peel.
    struct FLight
    {
        TWeakObjectPtr<FBatch> Batch;
        TArray<FTransform> Items;

        void Build(AActor* Owner,UStaticMesh* Sphere,UMaterialInterface* Material)
        {
            if (!Sphere || !Material) return;
            auto* C=Surface<FBatch>(Owner);
            C->SetStaticMesh(Sphere);
            C->SetMaterial(0,Material);
            C->SetForceDisableNanite(true);
            C->RegisterComponent();
            Batch=C;
        }

        void Dash(V A,V B,double Width)
        {
            const V D=B-A;
            const double Length=D.Size();
            const FQuat Q=Length>.01 ? FRotationMatrix::MakeFromZ(D).ToQuat() : FQuat::Identity;
            const double R=FMath::Max(.00001,.01*Width);
            Items.Emplace(Q,(A+B)*.5,Width>.005 ? V(R,R,R+.019*Length) : V(.00001));
        }

        void Flush()
        {
            if (auto* C=Batch.Get())
            {
                if (Items.Num())
                {
                    if (C->GetInstanceCount()!=Items.Num())
                    {
                        if (C->GetInstanceCount()) C->ClearInstances();
                        C->AddInstances(Items,false,true,false);
                    }
                    else
                    {
                        C->BatchUpdateInstancesTransforms(0,Items,true,false,true);
                        C->MarkRenderInstancesDirty();
                    }
                }
                if (C->IsVisible()!=(Items.Num()!=0)) C->SetVisibility(Items.Num()!=0);
            }
            Items.Reset();
        }
    };

    // Each material owns one fixed index buffer, even while the droplets
    // stretch, strike the ground and flatten. Only vertices change in flight.
    struct FSkin
    {
        TArray<V> P,N;
        TArray<FVector2D> UV;
        TArray<int32> Tri;
        bool Built=false;

        void Vertex(V Position,V Normal,double U=0.,double W=0.)
        {
            P.Add(Position);
            N.Add(Normal);
            if (!Built) UV.Emplace(U,W);
        }

        void Quad(int A,int B,int C,int D)
        {
            if (!Built) Tri.Append({A,C,B,A,D,C});
        }

        void Upload(UProceduralMeshComponent* C,int Id)
        {
            if (!Built)
            {
                C->CreateMeshSection(Id,P,Tri,N,UV,TArray<FColor>(),TArray<FProcMeshTangent>(),false);
                Built=true;
            }
            else C->UpdateMeshSection(Id,P,N,UV,TArray<FColor>(),TArray<FProcMeshTangent>());
            P.Reset();
            N.Reset();
        }

        void Bead(V Centre,V Axis,double R,double Long)
        {
            constexpr int Sides=7;
            const int Base=P.Num();
            const V Z=Axis.GetSafeNormal(.000001,V::UpVector);
            V X,Y;
            Z.FindBestAxisVectors(X,Y);
            Y=V::CrossProduct(Z,X);
            for (int I=0;I<Sides;++I)
            {
                const double A=Tau*I/Sides;
                const V D=X*FMath::Cos(A)+Y*FMath::Sin(A);
                const int A0=Base+5*I, B0=Base+5*((I+1)%Sides);
                for (int J=0;J<5;++J)
                {
                    const double B=(J-2)*Tau/8.;
                    const double H=FMath::Sin(B), L=FMath::Cos(B);
                    Vertex(Centre+D*(R*L)+Z*(Long*H),(D*(Long*L)+Z*(R*H)).GetSafeNormal());
                    if (J<4) Quad(A0+J,B0+J,B0+J+1,A0+J+1);
                }
            }
        }
    };

    struct FImpact
    {
        TWeakObjectPtr<UStaticMeshComponent> Orange;
        TWeakObjectPtr<UProceduralMeshComponent> Spray;
        TWeakObjectPtr<UPointLightComponent> Bounce;
        FSkin Pulp, Juice, Rind;
        FLight Embers;
        bool Settled=false;
    } FruitFX[2];
    FLight Arc[2], Sparks[2];

    // Velocity, gravity and the exact first contact with the snow.
    static V Ballistic(V Start,V Speed,double T,double& Land)
    {
        Land=(Speed.Z+FMath::Sqrt(Speed.Z*Speed.Z+1960.*Start.Z))/980.;
        const double U=FMath::Min(T,Land);
        return Start+Speed*U-Up(490.*U*U);
    }

    static void Crown(FImpact& F,double T,double Seed)
    {
        // A continuous sheet curled outwards with a brighter rolled rim.
        // The peak count isn't a divisor of the spoke count, so successive
        // narrow jets don't turn into a regular ring of triangles.
        constexpr int S=112, Rows=5;
        const double Open=Ease(0.,.39,T);
        const double Collapse=Ease(.26,.86,T);
        const double Force=Ease(0.,.17,T)*(1.-Collapse);
        const double BaseZ=148.*(1.-Ease(0.,.33,T));
        const int Root=F.Pulp.P.Num();
        for (int I=0;I<S;++I)
        {
            const double A=Tau*I/S, Phase=A+Seed;
            const double Peak=FMath::Pow(.5+.5*FMath::Cos(13.*Phase+1.6*FMath::Sin(4.*Phase)),3.);
            const double Edge=1.+.17*FMath::Sin(5.*Phase)+.08*FMath::Cos(9.*Phase);
            const double Radius=(33.+116.*Open+26.*Collapse)*Edge;
            const double H=(70.+121.*Peak+30.*FMath::Sin(7.*Phase))*Force;
            const V D=Radial(A);
            for (int Side=0;Side<2;++Side)
            {
                const int K=Root+(I*2+Side)*Rows, L=Root+(((I+1)%S)*2+Side)*Rows;
                for (int J=0;J<Rows;++J)
                {
                    const double U=J/double(Rows-1);
                    const double R=Radius*(.19+.45*U+.4*U*U*U);
                    const V P=D*R+Up(1.+BaseZ*(1.-U*.34)+H*U*U+.7*U);
                    const V N=(Up(Radius*(.45+1.2*U*U))-D*(2.*H*U-BaseZ*.34)).GetSafeNormal();
                    // Scatter light through the thin outer wall of the splash.
                    const V Outer=(D*.84+Up(.68)).GetSafeNormal();
                    F.Pulp.Vertex(P,Side ? Outer : N);
                    if (J+1<Rows)
                    {
                        if (Side) F.Pulp.Quad(K+J,L+J,L+J+1,K+J+1);
                        else F.Pulp.Quad(K+J,K+J+1,L+J+1,L+J);
                    }
                    if (Side==0 && J==Rows-1 && I%2==0)
                    {
                        const double R0=.06+Force*(3.3+Peak*3.1);
                        F.Juice.Bead(P,Up(1.)+D*.64,R0,R0*(1.3+Peak));
                    }
                }
            }
        }
    }

    static void Scatter(FImpact& F,double T,double Seed,V Centre)
    {
        for (int I=0;I<84;++I)
        {
            const double A=Seed+I*2.39996323;
            const double S=.5+.5*FMath::Sin(I*91.42+Seed);
            const double Vary=.5+.5*FMath::Cos(I*6.912+Seed);
            const double U=FMath::Max(0.,T-.074*Vary);
            const V D=Radial(A);
            const V Speed=D*(123.+228.*S)+Up(I%12 ? 58.+463.*Vary : 884.+107.*S);
            double Land;
            const V P=Ballistic(D*(27.+36.*Vary)+Up(114.+S*63.),Speed,U,Land);
            const double Splash=Ease(Land-.014,Land+.056,U);
            const double Radius=(1.68+S*4.55)*(.04+.96*Ease(0.,.063,U));
            const double R=Radius*(1.+Splash*1.35);
            const V Axis=FMath::Lerp((Speed-Up(980.*U)).GetSafeNormal(),V::UpVector,Splash);
            const double Stretch=1.+FMath::Min(2.1,(Speed-Up(980.*U)).Size()*.0032);
            const double H=FMath::Lerp(Stretch*Radius,.55+S*.36,Splash);
            const V Spot=P+Up(.34+Splash*.5);
            (I%3 ? F.Juice : F.Pulp).Bead(Spot,Axis,R,H);
            if (I%4==0)
            {
                const V Glint=Centre+Spot+Up(R*.72);
                F.Embers.Dash(Glint,Glint,Radius*(1.-Splash)*3.2);
            }
        }
    }

    static void Peel(FImpact& F,double T,double Seed)
    {
        // Curved fragments retaining textured flavedo and pale wet pith.
        for (int I=0;I<12;++I)
        {
            const double A=Seed+I*2.39996323;
            const double S=.5+.5*FMath::Cos(A*5.31);
            const V D=Radial(A);
            double Land;
            const V P=Ballistic(D*53.+Up(173.),D*(182.+S*152.)+Up(172.+S*221.),T,Land);
            const double Stop=Ease(Land-.14,Land,T);
            const double U=FMath::Min(T,Land);
            const FQuat Q=FQuat::Slerp(FRotator(220.*U,57.*A,660.*U).Quaternion(),
                                       FRotator(0.,57.*A,0.).Quaternion(),Stop);
            const double Size=(.4+.6*S)*(.08+.92*Ease(.0,.062,T));
            const V Origin=P+Up(3.9);
            constexpr int Steps=8;
            for (int Side=0;Side<2;++Side)
            {
                FSkin& Skin=Side ? F.Juice : F.Rind;
                const int Base=Skin.P.Num();
                for (int J=0;J<=Steps;++J)
                {
                    const double X=J/double(Steps);
                    const double B=(X-.5)*2.1;
                    const double Width=Size*(7.+11.*FMath::Sin(X*UE_DOUBLE_PI));
                    const V N=Q.RotateVector(V(-FMath::Sin(B),0.,FMath::Cos(B)));
                    const V Mid=Origin+Q.RotateVector(V(43.*FMath::Sin(B),0.,43.*(1.-FMath::Cos(B)))*Size);
                    for (int K=0;K<2;++K)
                        Skin.Vertex(Mid+Q.RotateVector(V(0.,K ? Width : -Width,0.))+N*(Side ? 1.8 : -1.8),
                            Side ? N : -N,X,.25+K*.46);
                    if (J<Steps)
                    {
                        const int L=Base+2*J;
                        if (Side) Skin.Quad(L,L+2,L+3,L+1);
                        else Skin.Quad(L,L+1,L+3,L+2);
                    }
                }
            }
        }
    }

public:
    void Build(AActor* Owner)
    {
        if (!IsValid(Owner)) return;
        auto* Whole=LoadObject<UStaticMesh>(nullptr,
            TEXT("/Game/WLG_Story/Props/Orange/SM_WLG_Orange/StaticMeshes/SM_WLG_Orange.SM_WLG_Orange"));
        auto* Shell=LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Game/WLG_Story/Props/Orange/SM_WLG_Orange/Materials/M_BitterOrange.M_BitterOrange"));
        auto* Flesh=LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Game/WLG_Story/Cast/Juice/SK_WLG_Juice/Materials/M_Juice_Citrus.M_Juice_Citrus"));
        auto* Liquid=LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Game/WLG_Story/Cast/Juice/SK_WLG_Juice/Materials/M_Juice_Citrine.M_Juice_Citrine"));
        auto* Glow=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/WLG_Story/Materials/M_WLGSwarmGlow.M_WLGSwarmGlow"));
        auto* Trail=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/WLG_Story/Materials/M_WLGSwarmTrail.M_WLGSwarmTrail"));
        auto* Sphere=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Sphere.Sphere"));
        for (int I=0;I<2;++I)
        {
            FImpact& F=FruitFX[I];
            auto* Body=Surface<UStaticMeshComponent>(Owner);
            Body->SetStaticMesh(Whole);
            Body->RegisterComponent();
            F.Orange=Body;
            auto* C=Surface<UProceduralMeshComponent>(Owner);
            C->SetMaterial(0,Flesh);
            C->SetMaterial(1,Liquid);
            C->SetMaterial(2,Shell);
            C->RegisterComponent();
            F.Spray=C;
            auto* L=Part<UPointLightComponent>(Owner);
            L->SetCastShadows(false);
            L->SetIntensityUnits(ELightUnits::Candelas);
            L->SetLightColor(FLinearColor(1.f,.48f,.12f));
            L->SetSourceRadius(42.f);
            L->SetAttenuationRadius(563.f);
            L->RegisterComponent();
            F.Bounce=L;
            F.Embers.Build(Owner,Sphere,Glow);
            Arc[I].Build(Owner,Sphere,Trail);
            Sparks[I].Build(Owner,Sphere,Glow);
        }
    }

    void Fruit(int Index,V Impact,double T)
    {
        if (Index<0 || Index>1) return;
        FImpact& F=FruitFX[Index];
        auto* Body=F.Orange.Get();
        auto* C=F.Spray.Get();
        auto* L=F.Bounce.Get();
        if (!Body || !C || !L || (T>=2.52 && F.Settled)) return;
        const double Seed=Index ? 1.71 : .32;
        const bool Falling=T>=-1.6 && T<.235;
        if (Body->IsVisible()!=Falling) Body->SetVisibility(Falling);
        const double U=FMath::Clamp(T,-1.6,0.);
        const double Size=Index ? 1.31 : 1.23;
        const double Squash=Ease(0.,.188,T);
        const double Gone=1.-Ease(.087,.235,T);
        const double Down=1050.*U+325.*U*U;
        const V Centre=Impact+Up(158.+91.23*Size-Down-199.*Squash);
        if (Falling)
        {
            const double W=Size*Gone*(1.+.37*Squash);
            const FRotator R(12.*FMath::Sin(5.*U+Seed),Seed*100.+U*123.,9.*FMath::Sin(4.5*U));
            Body->SetWorldTransform(FTransform(R,Centre,V(W,W,Size*Gone*(1.-.78*Squash))));
        }
        const bool Lit=T>=-1.6 && T<1.6;
        if (L->IsVisible()!=Lit) L->SetVisibility(Lit);
        if (Lit)
        {
            L->SetWorldLocation(Centre+V(-189.,Index ? 131. : -131.,106.));
            L->SetIntensity(float((39.+103.*Ease(-.03,.06,T)*(1.-Ease(.055,.44,T)))*(1.-Ease(.45,1.6,T))));
        }
        if (T<0.)
        {
            F.Settled=false;
            if (C->IsVisible()) C->SetVisibility(false);
            if (Falling) for (int J=0;J<21;++J)
            {
                const double K=FMath::Frac(.117*J-1.73*U);
                const V Tip=Centre+Radial(Seed+J*2.4)*(115.+42.*K)+Up(17.+247.*K);
                F.Embers.Dash(Tip,Tip+Up(19.+37.*K),21.*(1.-K));
            }
        }
        else
        {
            const double At=FMath::Min(T,2.52);
            C->SetWorldLocation(Impact);
            Crown(F,At,Seed);
            Scatter(F,At,Seed,Impact);
            Peel(F,At,Seed);
            F.Pulp.Upload(C,0);
            F.Juice.Upload(C,1);
            F.Rind.Upload(C,2);
            if (!C->IsVisible()) C->SetVisibility(true);
            F.Settled=T>=2.52;
        }
        F.Embers.Flush();
    }

    void Magic(int Index,V From,V To,double T)
    {
        if (Index<0 || Index>1) return;
        auto& Path=Arc[Index];
        auto& Fire=Sparks[Index];
        if (T>=0. && T<.9)
        {
            const V Axis=(To-From).GetSafeNormal(.0001,V::UpVector);
            V X,Y;
            Axis.FindBestAxisVectors(X,Y);
            const V Bow=Index ? X*120. : Up(104.);
            const double Head=Ease(0.,.51,T), Fade=1.-Ease(.51,.9,T);
            auto Point=[&](double A,double Phase)
            {
                const double Wave=FMath::Sin(UE_DOUBLE_PI*A);
                const double Spin=Phase+Tau*(2.5*A-1.9*T);
                const V Spiral=X*FMath::Cos(Spin)+Y*FMath::Sin(Spin);
                return FMath::Lerp(From,To,A)+Wave*(Bow+Spiral*(Index ? 38. : 17.));
            };
            for (int J=0;J<2;++J)
            {
                const double Phase=J*UE_DOUBLE_PI;
                V Previous=Point(Head,Phase);
                for (int K=1;K<=26;++K)
                {
                    const double A=FMath::Max(0.,Head-.029*K);
                    const V Next=Point(A,Phase);
                    const double Width=Fade*(1.-K/27.)*(A>0. || !Previous.Equals(Next) ? 1. : 0.);
                    Path.Dash(Previous,Next,26.*Width);
                    Fire.Dash(Previous,Next,7.*Width);
                    Previous=Next;
                }
            }
            const V Tip=Point(Head,0.);
            Fire.Dash(Tip,Tip,47.*Fade);
            for (int K=0;K<28;++K)
            {
                const double A=K*2.39996;
                const V D=X*FMath::Cos(A)+Y*FMath::Sin(A);
                const double U=FMath::Frac(.228*K+T*1.34);
                const V P=Point(FMath::Max(0.,Head-.58*U*Fade),A)+D*(36.*U+95.*(1.-Fade));
                Fire.Dash(P,P+D*9.,12.*(1.-U)*Fade);
            }
        }
        Path.Flush();
        Fire.Flush();
    }
};
