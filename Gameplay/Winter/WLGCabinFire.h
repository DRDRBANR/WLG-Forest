#pragma once

#include <cmath>
#include "CoreMinimal.h"
#include "Components/PointLightComponent.h"
#include "Engine/Texture2D.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"

// Centimetres relative to (-305,-110,58), inside the open firebox.
// Front lip X=-285, spring Z=82, crown Z=92. All rows start in the
// live wood. Each tip follows the preceding fold up the flame.
namespace WLGCabinFurnace
{
    constexpr int Rows=15, Columns=3, Count=13, Sparks=5;
    struct FRoot { double X,Y,Z,Height,Half,Lean; };
    static constexpr FRoot Logs[Count]={
        {-20.,-19.,-3.,18.,5.3,-.37},{-19.,-11.,-2.,22.,6.1,.42},
        {-21.,0.,-2.,26.,7.1,-.28},{-17.,10.,-3.,23.,6.4,.36},{-21.,18.,-3.,17.,5.7,-.31},
        {-6.,-20.,-2.,16.,4.7,.32},{-4.,-10.,-1.,23.,5.1,-.27},
        {-4.,-1.,-2.,21.,5.9,.26},{-2.,9.,-3.,21.,5.8,-.25},{-2.,19.,-3.,15.,4.8,.29},
        // A low row on the new billet. At arm's length the arch hides the back row.
        {9.,-13.,-4.,17.,5.1,-.12},{10.,-.5,-4.,20.,6.6,.12},{9.,13.,-4.,16.,5.2,-.18}
    };
    struct FPoint { double X,Y,Z; };
    inline double Draft(double T) { return .72*std::sin(T*2.18)+.28*std::sin(T*4.29+.48); }
    inline double Glow(double T)
    {
        return 1.+.069*Draft(T)+.037*std::sin(T*6.37+.7)+.018*std::cos(T*10.4);
    }
    inline FPoint Tongue(int I,double H,int Side,double T)
    {
        const auto& R=Logs[I];
        const double A=T*(4.97+I*.29)+I*2.399;
        const double Phase=A-5.73*H;
        const double Curl=std::sin(Phase)+.43*std::cos(1.81*Phase+I);
        const double Height=R.Height*(1.+.129*std::sin(A)+.084*std::cos(1.81*A));
        const double Ruffle=std::sin(1.46*Phase-.57*I);
        const double Width=Side*R.Half*(1.-.98*H)*(.94+.235*Ruffle+.092*Curl);
        const double Bow=Side==0 ? 1.12*(1.-H) : 0.;
        return {R.X+Bow+H*(1.56*std::sin(Phase)+1.2*Draft(T))+Width*(R.Lean+H*.23*Ruffle),
                R.Y*(1.-.29*H)+H*(2.9*Draft(T)+2.4*Curl)+Width,
                R.Z+H*(Height+Width*.21*Curl)};
    }
    inline FPoint Spark(int I,int Side,int Top,double T)
    {
        const double A=std::fmod(T*(.81+.031*I)+.381*I,1.);
        const double R=.57*std::sin(3.14159265359*A);
        return {-8.+3.6*std::sin(4.3*A+I),
                (I-2)*7.2+3.1*std::sin(6.*A+I)+R*Side,
                -2.+A*(26.+2.5*std::sin(2.4*I))+R*Top*2.65};
    }
}

// One small dynamic section and one tiny transient texture. Keep the existing
// warm point light and the engine material already used by the loft fireplace.
class FWLGCabinFire
{
    TWeakObjectPtr<UProceduralMeshComponent> Mesh;
    TWeakObjectPtr<UPointLightComponent> Bounce;
    TArray<FVector> P;
    double Clock=0.,Next=0.;

    void Shape()
    {
        using namespace WLGCabinFurnace;
        P.Reset();
        auto Put=[this](FPoint Q) { P.Emplace(Q.X,Q.Y,Q.Z); };
        for (int I=0;I<Count;++I)
            for (int J=0;J<=Rows;++J)
                for (int S : {-1,0,1})
                    Put(Tongue(I,double(J)/Rows,S,Clock));
        for (int I=0;I<Sparks;++I)
            for (int J=0;J<=1;++J)
                for (int S : {-1,1})
                    Put(Spark(I,S,J,Clock));
    }

public:
    void Build(AActor* Owner,UPointLightComponent* Light)
    {
        Bounce=Light;
        auto* Shader=LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Engine/EngineMaterials/Widget3DPassThrough_Translucent.Widget3DPassThrough_Translucent"));
        if (!Shader)
        {
            UE_LOG(LogTemp,Warning,TEXT("WLG_CABIN missing fire shader"));
            return;
        }
        constexpr int N=64;
        TArray64<uint8> Pixels;
        Pixels.SetNumUninitialized(N*N*4);
        for (int Y=0;Y<N;++Y)
            for (int X=0;X<N;++X)
            {
                const double H=(Y+.5)/N,U=FMath::Abs((X+.5)*2./N-1.);
                const double Core=1.-FMath::SmoothStep(.11,.88,H+.82*U*U);
                const double A=FMath::SmoothStep(.0,.11,H)*(1.-FMath::SmoothStep(.49,1.,H))*
                                    (1.-FMath::SmoothStep(.10,1.,U));
                const int Index=(Y*N+X)*4;
                Pixels[Index]=uint8(9.+153.*Core*Core);
                Pixels[Index+1]=uint8(74.+168.*Core);
                Pixels[Index+2]=uint8(212.+43.*Core);
                Pixels[Index+3]=uint8(249.*A);
            }
        auto* Tex=UTexture2D::CreateTransient(N,N,PF_B8G8R8A8,NAME_None,Pixels);
        if (!Tex) return;
        Tex->SRGB=true;
        Tex->UpdateResource();
        auto* C=NewObject<UProceduralMeshComponent>(Owner,NAME_None,RF_Transient);
        auto* M=UMaterialInstanceDynamic::Create(Shader,C);
        if (!M) return;
        M->SetTextureParameterValue(TEXT("SlateUI"),Tex);
        M->SetScalarParameterValue(TEXT("OpacityFromTexture"),1.f);
        M->SetVectorParameterValue(TEXT("BackColor"),FLinearColor::Transparent);
        M->SetVectorParameterValue(TEXT("TintColorAndOpacity"),FLinearColor(5.2f,2.95f,1.39f,.97f));
        C->SetupAttachment(Owner->GetRootComponent());
        C->SetRelativeLocation({-305.,-110.,58.});
        C->SetMobility(EComponentMobility::Movable);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetGenerateOverlapEvents(false);
        C->SetCanEverAffectNavigation(false);
        C->SetCastShadow(false);
        C->SetVisibleInRayTracing(false);
        C->SetReceivesDecals(false);
        C->SetMaterial(0,M);
        C->RegisterComponent();
        Mesh=C;

        using namespace WLGCabinFurnace;
        Shape();
        TArray<FVector2D> UV;
        TArray<int32> Tri;
        for (int I=0;I<Count+Sparks;++I)
        {
            const int Steps=I<Count ? Rows : 1;
            const int Wide=I<Count ? Columns : 2;
            for (int J=0;J<=Steps;++J)
                for (int K=0;K<Wide;++K)
                {
                    const int B=UV.Num(),A=B-Wide;
                    UV.Emplace(double(K)/(Wide-1),double(J)/Steps);
                    // From +X (the aisle), UE wants clockwise triangles. The
                    // loft stove opens in the opposite direction.
                    if (J && K) Tri.Append({A-1,B,A,A-1,B-1,B});
                }
        }
        TArray<FVector> Normals;
        Normals.Init(FVector::ForwardVector,P.Num());
        C->CreateMeshSection(0,P,Tri,Normals,UV,{},{},false);
        UE_LOG(LogTemp,Display,TEXT("WLG_CABIN fire tongues=%d triangles=%d"),Count,Tri.Num()/3);
    }

    void Tick(float Dt,const FVector& Pawn)
    {
        auto* C=Mesh.Get();
        if (!C || FVector::DistSquared(Pawn,C->GetComponentLocation())>1500.*1500.) return;
        Clock+=Dt;
        if (Clock<Next) return;
        Next=Clock+1./30.;
        if (auto* L=Bounce.Get()) L->SetIntensity(float(8.*WLGCabinFurnace::Glow(Clock)));
        Shape();
        C->UpdateMeshSection(0,P,{},{},{},{});
    }
};
