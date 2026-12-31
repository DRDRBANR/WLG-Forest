#pragma once
#include "CoreMinimal.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"

// One temporary relief on L_Story's flat IceSurface. Rescue owns the clock,
// eye and pawn. This effect never edits the lake, its materials or collision.
class FWLGIceHole
{
    using V=FVector;
    static constexpr double EndTime=2.92;
    static constexpr double Tau=6.283185307179586;
    enum EFinish : int32 { Depth, Split, Wet, Rind, Glint, FinishCount };

    // Fixed topology. Vertex positions and normals change, index buffers do not.
    struct FLayer
    {
        TArray<V> P,N;
        TArray<int32> Index;
        bool First=true;
        void Start()
        {
            P.Reset();
            N.Reset();
            First=Index.IsEmpty();
        }
        void Face(V A,V B,V C)
        {
            const V Normal=V::CrossProduct(B-A,C-A).GetSafeNormal(1.e-16,V::UpVector);
            const int32 I=P.Num();
            P.Append({A,B,C});
            N.Append({Normal,Normal,Normal});
            if (First) Index.Append({I,I+2,I+1});
        }
        void Quad(V A,V B,V C,V D)
        {
            const V Normal=V::CrossProduct(C-A,D-B).GetSafeNormal(1.e-16,V::UpVector);
            const int32 I=P.Num();
            P.Append({A,B,C,D});
            N.Append({Normal,Normal,Normal,Normal});
            if (First) Index.Append({I,I+2,I+1,I,I+3,I+2});
        }
    };
    FLayer Skin[FinishCount];

    static double Unit(int32 I)
    {
        // Stateless jitter keeps the same edges and flight paths after a hitch.
        uint32 S=uint32(I)*196314165u+907633515u;
        S=(S^(S>>13))*747796405u;
        return double(S&65535u)/65536.;
    }
    static V Radial(double A) { return V(FMath::Cos(A),FMath::Sin(A),0.); }
    static V Side(V Dir) { return V(-Dir.Y,Dir.X,0.); }
    static double Up(double A,double B,double T) { return FMath::SmoothStep(A,B,T); }

    // Fractures run outwards before the water rises. Each has a dark cleft,
    // a thin lit lip on one side and a delayed offshoot with its own heading.
    void Fissures(double Age)
    {
        const double Fade=1.-Up(1.58,2.45,Age);
        for (int32 I=0;I<11;++I)
        {
            const int32 Seed=I*43;
            const double A=Tau*(I+.5*Unit(Seed))/11.;
            const double Delay=.046*Unit(Seed+1);
            const double Reach=118.+88.*Unit(Seed+2);
            V Fork=V::ZeroVector;
            for (int32 Branch=0;Branch<2;++Branch)
            {
                const int32 Segments=Branch ? 3 : 7;
                const double Angle=A+(Branch ? (I%2 ? .77 : -.63) : 0.);
                const V D=Radial(Angle),S=Side(D);
                V P=Branch ? Fork : D*4.+V(0.,0.,.39+.019*I);
                const double Length=(Branch ? (.23+.15*Unit(Seed+3)) : 1.)*Reach/Segments;
                for (int32 J=0;J<Segments;++J)
                {
                    const double Start=Delay+(Branch ? .145 : 0.)+.036*J;
                    const double Growth=Up(Start,Start+.036,Age);
                    const V Step=D*Length+S*((Unit(Seed+8+J+Branch*8)-.5)*.81*Length);
                    const V B=P+Step*(.015+.985*Growth);
                    const V Edge=Side(Step.GetSafeNormal());
                    const double W=(Branch ? .53 : 1.24)*(1.-.76*J/Segments)*(.018+.982*Fade*Growth);
                    const V Sink(0.,0.,Growth<.005 || Fade<.005 ? -4. : 0.);
                    const V L=P+Sink,R=B+Sink;
                    Skin[Split].Quad(L-Edge*W,R-Edge*(.66*W),R+Edge*(.66*W),L+Edge*W);
                    Skin[Glint].Quad(L+Edge*W,R+Edge*(.66*W),R+Edge*(1.16*W),L+Edge*(1.63*W));
                    P+=Step;
                    if (!Branch && J==3) Fork=P;
                }
            }
        }
    }

    // Displaced water sits just above the original solid surface. Angled
    // walls and an uneven rim give the hole depth from the 26 cm low shot.
    void Pool(double Age)
    {
        constexpr int32 Count=32;
        const double Open=Up(.085,.315,Age);
        const double Hold=1.-Up(2.12,EndTime,Age);
        const double Size=.015+.985*Open*Hold;
        const double Floor=Open<.006 || Hold<.008 ? -25. : 0.;
        const double Impact=Up(.095,.32,Age)*(1.-Up(.36,1.48,Age));
        const V Centre(0.,0.,Floor+1.57+.26*FMath::Sin(18.*Age));
        V Inner[Count],Water[Count],Lip[Count],Top[Count],Outer[Count];
        for (int32 I=0;I<Count;++I)
        {
            const double A=(I+.32*(Unit(500+I)-.5))*Tau/Count;
            const V D=Radial(A);
            const double R=62.+14.*Unit(560+I);
            const double Chop=.38*FMath::Sin(4.*A+13.*Age)+.23*FMath::Cos(3.*A-9.*Age);
            const double Rise=(3.9+4.4*Unit(610+I)+Impact*(2.+6.*Unit(650+I)))*Open*Hold;
            const double Width=5.+4.8*Unit(700+I);
            Inner[I]=D*(R*.51*Size)+V(0.,0.,Floor+1.51+Chop*(.62+Impact*.71));
            Water[I]=D*(R*Size)+V(0.,0.,Floor+1.28+.32*Chop);
            Lip[I]=D*((R-.9)*Size)+V(0.,0.,Floor+1.62+Rise);
            Top[I]=D*((R+Width*.47)*Size)+V(0.,0.,Floor+1.42+.86*Rise);
            Outer[I]=D*((R+Width+5.)*Size)+V(0.,0.,Floor+.09);
        }
        for (int32 I=0;I<Count;++I)
        {
            const int32 J=(I+1)%Count;
            Skin[Depth].Face(Centre,Inner[I],Inner[J]);
            Skin[Depth].Quad(Inner[I],Water[I],Water[J],Inner[J]);
            Skin[I%4==0 ? Split : Wet].Quad(Water[I],Lip[I],Lip[J],Water[J]);
            Skin[I%3==0 ? Glint : Rind].Quad(Lip[I],Top[I],Top[J],Lip[J]);
            Skin[I%5==1 ? Wet : Rind].Quad(Top[I],Outer[I],Outer[J],Top[J]);
        }
        // Interrupted crests catch the sky in the dark centre.
        for (int32 I=0;I<8;++I)
        {
            const double U=FMath::Clamp((Age-.15-.116*I)/.71,0.,1.);
            const double Crest=4.*U*(1.-U);
            const double R=(11.+47.*U)*Size;
            const double W=(.24+1.14*Crest)*Size;
            const V Lift(0.,0.,Crest<.02 ? -3. : 2.45+.32*Crest);
            const double A0=I*2.39;
            for (int32 J=0;J<6;++J)
            {
                const V D=Radial(A0+J*.129),E=Radial(A0+(J+1)*.129);
                Skin[I%3 ? Wet : Rind].Quad(Lift+D*R,Lift+D*(R+W),Lift+E*(R+W),Lift+E*R);
            }
        }
    }

    struct FThrow
    {
        V D,P;
        double Flight,Fall,Speed,Size;
    };
    static FThrow Toss(int32 I,bool Drop,double Age)
    {
        const int32 Seed=942+I*11+(Drop ? 530 : 0);
        const bool Second=Drop && I%3==0;
        const double Delay=Second ? .72+.56*Unit(Seed) : .137+.186*Unit(Seed);
        const double AgeHere=FMath::Max(0.,Age-Delay);
        const double Speed=Drop ? 193.+(Second ? 187. : 257.)*Unit(Seed+1) : 164.+165.*Unit(Seed+1);
        const double Out=(Second ? 37. : 63.)+85.*Unit(Seed+2);
        // cm/s, with one damped ricochet and friction on impact.
        const double First=Speed/490.,Rest=FMath::Max(0.,AgeHere-First);
        const double Flight=FMath::Min(First,AgeHere);
        const double Bounce=Drop ? 0. : .24*Speed;
        const double Hop=FMath::Min(Bounce/490.,Rest);
        const double Travel=Flight+.112*(1.-FMath::Exp(-5.*Rest));
        const double Z=Flight*(Speed-490.*Flight)+Hop*(Bounce-490.*Hop);
        const double Life=Drop ? First+.03 : First+.75+.68*Unit(Seed+3);
        const double Weight=Up(Delay,Delay+.059,Age)*(1.-Up(Drop ? Life-.14 : Life-.52,Life,AgeHere));
        const V D=Radial(Tau*Unit(Seed+4));
        const double R=(Second ? 76. : 46.)+18.*Unit(Seed+5)+Out*Travel;
        const V P=D*R+V(0.,0.,Weight<.004 ? -25. : (Drop ? 1.8 : 3.2)+Z);
        return {D,P,Flight,Rest,Speed-980.*Flight,.012+.988*Weight};
    }

    // Broken plates tumble in the air, skid, then settle flat against the ice.
    void Fragments(double Age)
    {
        for (int32 I=0;I<17;++I)
        {
            const FThrow F=Toss(I,false,Age);
            const double Bank=(.2+F.Flight*(7.1+Unit(2410+I)*8.))*(1.-Up(0.,.16,F.Fall));
            const V X=F.D*FMath::Cos(Bank)+V(0.,0.,FMath::Sin(Bank));
            const V Y=Side(F.D);
            const V Z=V::CrossProduct(X,Y);
            const double Spin=I*1.03+(I%2 ? 3.2 : -5.3)*(F.Flight+.084*(1.-FMath::Exp(-6.*F.Fall)));
            const double W=(5.4+7.5*Unit(2450+I))*F.Size,H=(3.5+5.*Unit(2500+I))*F.Size;
            const double Thick=(1.15+1.48*Unit(2550+I))*F.Size;
            V Lo[5],Hi[5];
            for (int32 J=0;J<5;++J)
            {
                const double A=Spin+(J+.29*Unit(2600+5*I+J))*Tau/5.;
                const V Edge=X*(W*FMath::Cos(A))+Y*(H*FMath::Sin(A));
                Lo[J]=F.P+Edge-Z*Thick;
                Hi[J]=F.P+Edge*.89+Z*(Thick*(.7+.3*FMath::Sin(A)));
            }
            for (int32 J=0;J<5;++J)
            {
                const int32 K=(J+1)%5;
                Skin[J==I%5 ? Glint : Wet].Quad(Lo[J],Lo[K],Hi[K],Hi[J]);
            }
            for (int32 J=1;J<4;++J)
            {
                Skin[I%4==0 ? Glint : Rind].Face(Hi[0],Hi[J],Hi[J+1]);
                Skin[Split].Face(Lo[0],Lo[J+1],Lo[J]);
            }
        }
        // Elongate each drop along its instantaneous velocity. A second,
        // smaller spray comes up from the landing fragments, not the eye.
        for (int32 I=0;I<52;++I)
        {
            const FThrow F=Toss(I,true,Age);
            const V Axis=(F.D*103.+V(0.,0.,F.Speed)).GetSafeNormal();
            const V X=Side(F.D),Y=V::CrossProduct(Axis,X);
            const double R=(.39+1.07*Unit(2790+I))*F.Size;
            const V Neck=Axis*(R*(1.09+.0046*FMath::Abs(F.Speed)));
            const V Belt[]={F.P+X*R,F.P+Y*R,F.P-X*R,F.P-Y*R};
            for (int32 J=0;J<4;++J)
            {
                const int32 K=(J+1)%4;
                Skin[J==1 ? Glint : Rind].Face(F.P+Neck,Belt[J],Belt[K]);
                Skin[Wet].Face(F.P-Neck*1.37,Belt[K],Belt[J]);
            }
        }
    }

    void Frame(double Age)
    {
        for (auto& Layer:Skin) Layer.Start();
        Fissures(Age);
        Pool(Age);
        Fragments(Age);
    }

    TWeakObjectPtr<UWorld> Scene;
    TWeakObjectPtr<AActor> Set;
    TWeakObjectPtr<UProceduralMeshComponent> Mesh;
    V At=V::ZeroVector;
    double Last=-1.;
    bool Started=false;

    bool Build(UWorld* World)
    {
        FString Name=World->GetMapName();
        if (!World->StreamingLevelsPrefix.IsEmpty()) Name.RemoveFromStart(World->StreamingLevelsPrefix);
        if (Name!=TEXT("L_Story")) return false;
        // Both parents are already required by StoryAssets.json. Override
        // scalar/vector factors only on these five transient instances.
        auto* Ice=LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Game/WLG_Story/Props/Cabin/SM_WLG_Cabin/Materials/M_Cabin_Ice.M_Cabin_Ice"));
        auto* Dark=LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Game/WLG_Story/Props/Cabin/SM_WLG_Cabin/Materials/M_Cabin_Graphite.M_Cabin_Graphite"));
        if (!Ice || !Dark) return false;
        FActorSpawnParameters Params;
        Params.ObjectFlags|=RF_Transient;
        AActor* Owner=World->SpawnActor<AActor>(Params);
        if (!Owner) return false;
        Owner->Tags.Add(TEXT("WLG_IceHole"));
        Owner->SetActorEnableCollision(false);
        auto* C=NewObject<UProceduralMeshComponent>(Owner,NAME_None,RF_Transient);
        Owner->SetRootComponent(C);
        C->SetMobility(EComponentMobility::Movable);
        C->SetWorldLocation(At);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetGenerateOverlapEvents(false);
        C->SetCanEverAffectNavigation(false);
        C->SetCastShadow(false);
        C->SetVisibleInRayTracing(false);
        C->SetReceivesDecals(false);
        const FColor Tints[]={FColor(9,32,49),FColor(24,60,78),FColor(104,163,188),
                              FColor(172,216,229),FColor(227,248,255)};
        const float Rough[]={.118f,.28f,.135f,.26f,.16f};
        for (int32 I=0;I<FinishCount;++I)
        {
            auto* Base=I<=Split ? Dark : Ice;
            auto* MID=UMaterialInstanceDynamic::Create(Base,C);
            if (!MID) { C->SetMaterial(I,Base); continue; }
            MID->SetVectorParameterValue(TEXT("BaseColorFactor"),FLinearColor::FromSRGBColor(Tints[I]));
            MID->SetScalarParameterValue(TEXT("RoughnessFactor"),Rough[I]);
            MID->SetScalarParameterValue(TEXT("MetallicFactor"),.045f);
            C->SetMaterial(I,MID);
        }
        Set=Owner;
        Mesh=C;
        Owner->SetLifeSpan(float(EndTime+.63)); // cleanup if the pawn or the tick source disappears
        return true;
    }

public:
    void Reset()
    {
        if (AActor* Owner=Set.Get(); Owner && Owner->GetWorld() && !Owner->GetWorld()->bIsTearingDown)
        {
            Owner->SetActorHiddenInGame(true);
            Owner->Destroy();
        }
        Set.Reset();
        Mesh.Reset();
        Scene.Reset();
        Last=-1.;
        Started=false;
        for (auto& Layer:Skin) Layer=FLayer{};
    }

    void Tick(UWorld* World,bool InIce,const FVector& Point,double Age)
    {
        if (!InIce || !World || World->bIsTearingDown || !World->IsGameWorld() ||
            !FMath::IsFinite(Age) || Age<0. || Age>=EndTime || Point.ContainsNaN() ||
            FMath::Abs(Point.Z-1900.)>.5)
        {
            if (Started) Reset();
            return;
        }
        if (Started && (World!=Scene.Get() || !At.Equals(Point,.5) || Age<Last)) Reset();
        if (!Started)
        {
            Started=true;
            Scene=World;
            At=Point;
            if (!Build(World)) return;
        }
        auto* C=Mesh.Get();
        if (!C || !Set.IsValid() || Last==Age) return;
        Last=Age;
        Frame(Age);
        for (int32 I=0;I<FinishCount;++I)
        {
            const auto& L=Skin[I];
            if (L.First) C->CreateMeshSection(I,L.P,L.Index,L.N,{},{},{},false);
            else C->UpdateMeshSection(I,L.P,L.N,{},{},{});
        }
        if (!C->IsRegistered()) C->RegisterComponent();
    }
};
