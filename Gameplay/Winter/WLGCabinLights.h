#pragma once

#include <cmath>
#include "Components/PoseableMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "ProceduralMeshComponent.h"
#include "WLGFoley.h"

// The imported cabin has four actual panes, each subdivided with a horizontal
// rail at z=165. Local u follows the actor's right, depth is OUTDOORS in cm.
// The two front acts use the inner lights of the sash, away from the skis.
namespace WLGWindowFlight
{
    constexpr int CastCount=6;
    constexpr double Size=10., Strike=1.08, End=12.4;
    struct FPane { double X,Y,Z,Yaw; };
    inline FPane Pane(int I)
    {
        switch (I)
        {
        case 0: return {33.75,355.,134.,-90.};
        case 1: return {86.25,-355.,134.,90.};
        case 2: return {420.,186.,134.,180.};
        case 3: return {420.,-186.,134.,180.};
        case 4: return {86.25,355.,187.,-90.};
        default:return {33.75,-355.,187.,90.};
        }
    }

    inline double Clamp(double V,double A=0.,double B=1.) { return V<A ? A : V>B ? B : V; }
    inline double Ease(double A,double B,double T)
    {
        const double U=Clamp((T-A)/(B-A));
        return U*U*(3.-2.*U);
    }
    inline double Between(double A,double B,double C,double D,double T)
    {
        return Ease(A,B,T)*(1.-Ease(C,D,T));
    }
    inline double Mix(double A,double B,double T) { return A+(B-A)*T; }

    struct FBrush { double U,V,Press; };
    inline FBrush Draw(double T)
    {
        // Lift the finger between strokes, so the two eyes stay separate.
        const double Across=Ease(4.41,4.83,T), Down=Ease(5.10,5.57,T);
        const double Smile=Ease(5.57,6.90,T), Q=2.*Smile-1.;
        const double Eyes=5.5-3.1*Ease(4.12,4.41,T)+3.1*Across-3.1*Ease(4.83,5.10,T);
        return {Mix(5.1-10.2*Across,9.3*Q,Down),
                Mix(Eyes,-7.2+5.9*Q*Q+.46*Q,Down),
                Between(3.96,4.12,4.41,4.55,T)+Between(4.68,4.83,5.10,5.25,T)+
                Between(5.41,5.57,6.90,7.08,T)};
    }

    // M_WLGSnowfall already supplies a cool soft translucent sphere mask in
    // UV space and a depth fade. Leave real clear strokes in the condensation.
    inline double Mist(double U,double V,double T)
    {
        const double Amount=Between(2.93,4.03,9.25,12.12,T);
        if (Amount<=0.) return 0.;
        const double X=(U+.70*std::sin(V*.44)) / 18.;
        const double Z=(V+.58*std::cos(.48*U)) / 15.5;
        const double R=std::sqrt(X*X+Z*Z);
        double A=Amount*(1.-Ease(.18,.27+.73*Amount,R))*(.89+.065*std::sin(U*1.52+V)*std::cos(V*1.26));
        if (A<=0.) return 0.;
        for (int I=0;I<2;++I)
        {
            const double Start=I ? 4.83 : 4.12;
            const double D=U-(I ? -5.1 : 5.1);
            const double Tip=5.5-3.1*Ease(Start,I ? 5.10 : 4.41,T);
            const double Rise=V-Clamp(V,Tip,5.5);
            A*=1.-Ease(Start,Start+.075,T)*(1.-Ease(1.0,2.1,std::sqrt(D*D+Rise*Rise)));
        }
        if (T>=5.57)
        {
            const double Q=Clamp(U/9.3,-1.,2.*Ease(5.57,6.90,T)-1.);
            const double D=U-9.3*Q;
            const double Rise=(V+7.2-5.9*Q*Q-.46*Q)/(1.+.42*Q*Q);
            A*=1.-Ease(5.57,5.65,T)*(1.-Ease(.92,1.81,std::sqrt(D*D+Rise*Rise)));
        }
        return A;
    }

    struct FAct
    {
        double U,V,Depth,Scale,Roll,Yaw,Reach,Wave,Puff;
    };
    inline FAct Act(int I,double Clock,double T)
    {
        const double P=Clock*(1.55+.079*I)+I*2.39;
        const double Close=Between(.0,.85,7.24,8.48,T);
        const double Tap=Between(.69,.96,1.43,1.70,T);
        const double Puff=Between(2.57,2.98,3.54,3.91,T);
        const double Sketch=Between(3.61,4.06,6.94,7.26,T);
        const FBrush Tip=Draw(T);
        const double Knock=Between(.995,Strike,Strike+.014,1.19,T)+
                           Between(1.23,Strike+.235,1.334,1.45,T);
        const double Flight=Between(7.10,8.32,11.38,12.34,T);
        const double Wave=Between(1.55,1.89,2.44,2.76,T)+
                          Between(8.27,8.58,9.61,10.05,T);
        const double Free=1.-Close;
        const double Drift=std::sin(P*.52);
        // Right hand in the rest pose of SK_EmberGold with shoulder rotated
        // (-31,-52,0). Its foremost fingertip is at (.464,.225,1.227) cm.
        const double U=Free*8.6*Drift+Sketch*(Tip.U-Size*.225);
        const double V=Free*(5.2*std::sin(P)+1.2*std::sin(2.7*P))+
                       Close*.54*std::sin(P*3.)*(1.-Sketch)+Sketch*(Tip.V-Size*.007)+51.5*Flight;
        const double Depth=Mix(30.+9.*std::cos(P*.71),10.,Close)
                    -(10.-(Size*.464+.32))*(Knock+Sketch*Tip.Press)-6.22*Puff;
        return {U,V,Depth,I>=4 ? 7.7 : Size,
                12.*std::sin(P*1.34)*Free+7.5*Wave*std::cos(10.*T),
                25.*std::sin(P*.74)*Free,Tap+Sketch,
                Wave+.85*Between(.05,.4,1.2,1.6,std::fmod(Clock+2.94*I,6.8))*Free,
                Puff};
    }

    struct FScene
    {
        int Solo=-1;
        double Time=0., Clock=0., Wait=0., Dwell=0.;
        int Focus=-1;
        bool Tick(double Dt,int Gaze,bool Quiet)
        {
            Clock+=Dt;
            if (Wait>0.) Wait-=Dt;
            if (Solo<0)
            {
                if (Gaze!=Focus || Quiet) Dwell=0.;
                Focus=Gaze;
                if (!Quiet && Gaze>=0 && Wait<=0. && (Dwell+=Dt)>=.23)
                {
                    Solo=Gaze;
                    Time=Dwell=0.;
                }
                return false;
            }
            const double Before=Time;
            Time+=Dt;
            if (Time>=End) { Solo=-1; Wait=3.6; }
            // Existing Glass PCM contains the second contact 235 ms later.
            return !Quiet && Solo==Gaze && Before<Strike-.015 && Time>=Strike-.015;
        }
    };
}

// The six close LODs are transient components of the existing swarm, built
// once from a live EmberGold mesh. No streaming, extra pawn, shadow or light.
class FWLGCabinLights
{
    using FAct=WLGWindowFlight::FAct;
    static constexpr int Count=WLGWindowFlight::CastCount;
    static constexpr int NX=56, NY=48;
    WLGWindowFlight::FScene Scene;
    TWeakObjectPtr<UPoseableMeshComponent> Wings[Count];
    TWeakObjectPtr<UProceduralMeshComponent> Breath;
    TArray<FTransform> Rest;
    TArray<FQuat> Axes;
    TArray<FVector> PaneVertices,N;
    TArray<FVector2D> UV;
    FWLGFoley Sound;
    double NextBreath=0.,NextBeat=0.;
    int Actors=0;
    bool Visiting=false;

    template<class T>
    static T* Part(AActor* Owner)
    {
        auto* C=NewObject<T>(Owner,NAME_None,RF_Transient);
        C->SetupAttachment(Owner->GetRootComponent());
        C->SetMobility(EComponentMobility::Movable);
        C->SetCanEverAffectNavigation(false);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetGenerateOverlapEvents(false);
        C->SetCastShadow(false);
        C->SetVisibleInRayTracing(false);
        C->SetVisibility(false);
        C->ComponentTags.Add(TEXT("WLG_CabinVisitors"));
        Owner->AddInstanceComponent(C);
        return C;
    }

    void Bind(AActor* Owner,USkeletalMesh* Mesh,UMaterialInterface* Frost)
    {
        for (auto& Ref : Wings)
        {
            auto* C=Part<UPoseableMeshComponent>(Owner);
            C->SetSkinnedAssetAndUpdate(Mesh);
            C->RegisterComponent();
            Ref=C;
            if (Rest.IsEmpty())
            {
                Rest=C->BoneSpaceTransforms;
                for (int I=0;I<Rest.Num();++I)
                {
                    const int Parent=Mesh->GetRefSkeleton().GetParentIndex(I);
                    Axes.Add((Parent>=0 ? Axes[Parent] : FQuat::Identity)*Rest[I].GetRotation());
                }
            }
        }
        if (!Frost) return;
        auto* M=Part<UProceduralMeshComponent>(Owner);
        M->SetTranslucentSortPriority(1);
        M->RegisterComponent();
        Breath=M;
        TArray<int32> Indices;
        for (int J=0;J<=NY;++J)
            for (int I=0;I<=NX;++I)
            {
                PaneVertices.Add({-.41,38.*I/NX-19.,34.*J/NY-17.});
                N.Add(FVector::ForwardVector);
                UV.Add({1.,.5});
                if (I && J)
                {
                    const int K=J*(NX+1)+I;
                    Indices.Append({K-NX-2,K-1,K,K-NX-2,K,K-NX-1});
                }
            }
        M->CreateMeshSection(0,PaneVertices,Indices,N,UV,TArray<FColor>(),TArray<FProcMeshTangent>(),false);
        M->SetMaterial(0,Frost);
    }

    static FTransform Stage(const FTransform& Room,int I)
    {
        const auto A=WLGWindowFlight::Pane(I);
        return FTransform(FRotator(0.,A.Yaw,0.),FVector(A.X,A.Y,A.Z))*Room;
    }
    void Steam(const FTransform& Room)
    {
        auto* M=Breath.Get();
        if (!M) return;
        const double T=Scene.Time;
        if (Scene.Solo<0 || T<=2.93 || T>=12.12)
        {
            if (M->IsVisible()) M->SetVisibility(false);
            return;
        }
        if (Scene.Clock<NextBreath) return;
        NextBreath=Scene.Clock+(T>6.99 && T<9.25 ? 9.25-T : 1./20.);
        if (!M->IsVisible())
        {
            M->SetWorldTransform(Stage(Room,Scene.Solo));
            M->SetVisibility(true);
        }
        for (int K=0;K<PaneVertices.Num();++K)
        {
            const double Frost=WLGWindowFlight::Mist(PaneVertices[K].Y,PaneVertices[K].Z,T);
            UV[K].X=1.-.495*Frost;
        }
        M->UpdateMeshSection(0,PaneVertices,N,UV,TArray<FColor>(),TArray<FProcMeshTangent>());
    }

    void Animate(UPoseableMeshComponent* C,int I,const FAct& A)
    {
        if (C->BoneSpaceTransforms.Num()!=Rest.Num()) return;
        auto Turn=[&](FName Name,FRotator R)
        {
            const int Id=C->GetBoneIndex(Name);
            if (!Rest.IsValidIndex(Id)) return;
            const FQuat Basis=Axes[Id];
            C->BoneSpaceTransforms[Id].SetRotation(Rest[Id].GetRotation()*(Basis.Inverse()*R.Quaternion()*Basis));
        };
        // Four independent wing roots. Tip phase lags the shoulder.
        const double P=Scene.Clock*(24.+I*.93)+I*2.39;
        const double Stroke=std::sin(P), Tip=std::sin(P-.67), Flutter=std::sin(P+.73);
        for (int Side : {-1,1})
        {
            Turn(Side>0 ? TEXT("Fin_R") : TEXT("Fin_L"),{0.,Side*(9.+22.*Stroke),Side*8.*Flutter});
            Turn(Side>0 ? TEXT("FinMid_R") : TEXT("FinMid_L"),{0.,Side*9.*Tip,Side*3.*Stroke});
            Turn(Side>0 ? TEXT("FinLower_R") : TEXT("FinLower_L"),{0.,Side*(9.+21.*Tip),Side*12.*Stroke});
            Turn(Side>0 ? TEXT("Thigh_R") : TEXT("Thigh_L"),{-Side*8.*std::sin(.22*P),0.,0.});
        }
        const double Hello=std::sin(Scene.Clock*13.+I);
        Turn(TEXT("Arm_R"),{-31.*A.Reach,-52.*A.Reach,-8.*A.Wave});
        Turn(TEXT("Forearm_R"),{0.,0.,A.Wave*(-24.+25.*Hello)});
        Turn(TEXT("Hand_R"),{0.,0.,A.Wave*22.*Hello});
        Turn(TEXT("Arm_L"),{0.,5.*std::sin(.13*P),18.+8.*std::cos(.17*P)});
        Turn(TEXT("Head"),{-9.*A.Puff,6.*std::sin(.09*P)*(1.-A.Puff),8.*Hello*A.Wave});
        Turn(TEXT("Flame"),{5.*Flutter,0.,6.*Tip});
        C->MarkRefreshTransformDirty();
    }

    // The projected centre must be on the room side and within a useful
    // viewing cone. A glance at the upper sash can start the act below it.
    int Watching(const FTransform& Room,const FVector& Eye,const FVector& Look) const
    {
        int Best=-1;
        double Score=.78;
        for (int I=0;I<4 && I<Actors;++I)
        {
            const auto Frame=Stage(Room,I);
            const FVector E=Frame.InverseTransformPosition(Eye);
            if (E.X<=0. || FMath::Abs(E.Y)>E.X*2.1+23.) continue;
            const FVector Mid=Frame.TransformPosition({0.,0.,18.});
            const double Dot=FVector::DotProduct((Mid-Eye).GetSafeNormal(),Look);
            if (Dot>Score) { Best=I; Score=Dot; }
        }
        return Best;
    }

    // Use the existing batched additive material with normal depth testing.
    // These are tiny satellites behind the glass, never props in the room.
    void Drift(const FTransform& Room,TArray<FTransform>& Lights) const
    {
        for (int W=0;W<4;++W)
        {
            const FTransform F=Stage(Room,W);
            for (int J=0;J<8;++J)
            {
                const double P=Scene.Clock*(.51+.067*J)+J*2.399+W*3.71;
                const double U=W<2 ? 26.25+84.*std::sin(P) : (W==2 ? -31. : 31.)+46.*std::sin(P);
                const FVector At(-51.-12.*std::cos(2.17*P),U,22.+37.*std::sin(P*2.36+J));
                Lights.Emplace(FQuat::Identity,F.TransformPosition(At),FVector(.054+.021*std::sin(5.*P)));
            }
        }
    }

public:
    bool Active() const { return Visiting; }
    void Leave()
    {
        if (!Visiting) return;
        Sound.Reset();
        for (auto& Ref : Wings) if (auto* C=Ref.Get()) C->SetVisibility(false);
        if (auto* C=Breath.Get()) C->SetVisibility(false);
        Scene={};
        NextBeat=NextBreath=0.;
        Visiting=false;
    }

    bool Tick(AActor* Owner,USkeletalMesh* Mesh,UMaterialInterface* Frost,int Free,
              const FTransform& Room,const FVector& Eye,const FVector& Look,double Dt,
              bool Quiet,TArray<FTransform>& Lights)
    {
        if (!Owner || !Mesh || !Free) return false;
        if (!Wings[0].IsValid()) Bind(Owner,Mesh,Frost);
        Visiting=true;
        Actors=FMath::Min(Free,Count);
        const int Gaze=Watching(Room,Eye,Look);
        if (Quiet) Sound.Reset();
        else Sound.Tick(float(Dt));
        if (Scene.Tick(Dt,Gaze,Quiet))
        {
            const double Range=FVector::Dist(Stage(Room,Gaze).GetLocation(),Eye);
            Sound.Glass(Owner->GetWorld(),float(.24-.13*WLGWindowFlight::Ease(120.,610.,Range)));
        }
        const bool Update=Scene.Clock>=NextBeat;
        if (Update) NextBeat=Scene.Clock+1./32.;
        for (int I=0;I<Actors;++I)
        {
            auto* C=Wings[I].Get();
            if (!C) continue;
            const bool Solo=I==Scene.Solo;
            const FAct A=WLGWindowFlight::Act(I,Scene.Clock,Solo ? Scene.Time : -1.);
            const auto F=Stage(Room,I);
            const FVector At(-A.Depth,A.U,A.V-1.22*A.Scale);
            const FTransform Pose(FRotator(0.,A.Yaw,A.Roll),At,FVector(A.Scale));
            C->SetWorldTransform(Pose*F);
            if (Update || Solo || !C->IsVisible()) Animate(C,I,A);
            if (!C->IsVisible()) C->SetVisibility(true);
            // Put the halo behind the chest, leaving eyes and hands legible.
            Lights.Emplace(FQuat::Identity,F.TransformPosition(At+FVector(-8.,0.,A.Scale)),
                           FVector(.126+.012*std::sin(4.2*Scene.Clock+I)));
        }
        Drift(Room,Lights);
        Steam(Room);
        return true;
    }
};
