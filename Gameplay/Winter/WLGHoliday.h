#pragma once

#include "WLGIceRim.h"
#include "WLGStream.h"
#include "WLGSoundMix.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/PackageName.h"
#include "Sound/SoundWave.h"

// The two non-looping cues are optional. The room cue can also be one
// continuous mix. Each fader stays independent of the player's Music slider.
struct FWLGHoliday
{
    static constexpr double Close=23.9, Black=26., End=59.;
    TWeakObjectPtr<UAudioComponent> Room,Bells;
    TWeakObjectPtr<UWorld> Scene;
    bool Paused=false;

    UAudioComponent* Play(const TCHAR* Package,float Seconds,float Level,float Offset=0.f)
    {
        auto* W=Scene.Get();
        if (!W || !W->AllowAudioPlayback() || !FPackageName::DoesPackageExist(Package)) return nullptr;
        const FString Path=FString(Package)+TEXT(".")+FPackageName::GetShortName(Package);
        auto* Song=LoadObject<USoundWave>(nullptr,*Path);
        if (!Song) return nullptr;
        auto* C=UGameplayStatics::CreateSound2D(W,Song,.78f*WLGSoundMix::Levels[WLGSoundMix::Music]);
        if (!C) return nullptr;
        WLGSoundMix::Track(C,WLGSoundMix::Music,.78f);
        C->FadeIn(Seconds,Level,Offset);
        return C;
    }
    void Start(UWorld* W)
    {
        Scene=W;
        Room=Play(TEXT("/Game/WLG_Story/Audio/S_WLG_Finale"),1.2f,.29f);
    }
    void Tick(double Last,double T)
    {
        if (Last<Close && T>=Close && Room.IsValid()) Room->AdjustVolume(2.1f,.56f);
        if (Last<Black && T>=Black)
        {
            Bells=Play(TEXT("/Game/WLG_Story/Audio/S_WLG_FinaleBells"),1.1f,1.f,float(T-Black));
            if (Room.IsValid())
            {
                if (Bells.IsValid()) Room->FadeOut(1.1f,0.f);
                else Room->AdjustVolume(1.5f,1.f);
            }
        }
        if (Last<End-2. && T>=End-2.)
            for (auto Source : {Room,Bells}) if (Source.IsValid()) Source->FadeOut(1.96f,0.f);
    }
    void Pause(bool Value)
    {
        if (Paused==Value) return;
        Paused=Value;
        for (auto Source : {Room,Bells}) if (Source.IsValid()) Source->SetPaused(Value);
    }
    void Stop()
    {
        for (auto Source : {Room,Bells}) if (Source.IsValid()) Source->Stop();
        Room.Reset();
        Bells.Reset();
        Scene.Reset();
        Paused=false;
    }

    static void Shade(UCanvas* C,double A)
    {
        if (A>0.) C->K2_DrawTexture(nullptr,{0.,0.},{double(C->SizeX),double(C->SizeY)},
            {0.,0.},{1.,1.},{0.f,0.f,0.f,float(FMath::Min(1.,A))},BLEND_Translucent);
    }

    using V=FVector2D;
    using Color=FLinearColor;
    TArray<FCanvasUVTri> Tris;
    void Tri(V A,V B,V C,Color X,Color Y,Color Z)
    {
        auto& F=Tris.AddDefaulted_GetRef();
        F.V0_Pos=A; F.V1_Pos=B; F.V2_Pos=C;
        F.V0_Color=X; F.V1_Color=Y; F.V2_Color=Z;
    }

    void Iris(UCanvas* C,double T)
    {
        const V Mid(C->SizeX*.5,C->SizeY*.5);
        // Pixel-space polar coordinates keep the aperture round at any aspect.
        const double R=Mid.Size()*1.01*(1.-FMath::SmoothStep(Close,Black,T));
        if (R<.55) { Shade(C,1.); return; }
        Tris.Reserve(768);
        const Color K=Color::Black, Clear(0,0,0,0);
        V A(1.,0.);
        for (int I=1;I<=192;++I)
        {
            const double Phi=I*(2.*UE_DOUBLE_PI/192.);
            const V B(FMath::Cos(Phi),FMath::Sin(Phi));
            const V P=Mid+A*R,Q=Mid+B*R,U=Mid+A*(R+1.6),D=Mid+B*(R+1.6);
            const V X=Mid+A*(2.*Mid.Size()),Y=Mid+B*(2.*Mid.Size());
            Tri(P,U,D,Clear,K,K); Tri(P,D,Q,Clear,K,Clear);
            Tri(U,X,Y,K,K,K); Tri(U,Y,D,K,K,K);
            A=B;
        }
        FWLGIceRim::Paint(C,MoveTemp(Tris));
    }

    void Snow(UCanvas* C,double T)
    {
        const double W=C->SizeX,H=C->SizeY;
        const double Unit=FMath::Min(W/1280.,H/720.);
        Tris.Reserve(3600);
        FRandomStream Seed(241231);
        for (int I=0;I<430;++I)
        {
            const double Z=Seed.FRand(),Depth=Z*Z;
            const double X=Seed.FRand(),Y=Seed.FRand(),Phase=Seed.FRand()*6.28;
            const double S=T*(.47+.4*Z)+Phase;
            const double Drift=.032*FMath::Sin(S)+.021*FMath::Cos(.32*T+Phase*3.);
            const double U=FMath::Frac(X+T*(.008+.01*Depth)+Drift+1.)*1.14-.07;
            const double L=FMath::Frac(Y+T*(.036+.113*Depth))*1.06-.03;
            const V P(U*W,L*H);
            const double Outside=FMath::SmoothStep(.18,.37,FMath::Max(FMath::Abs(L-.5),.44*FMath::Abs(U-.5)));
            const double R=(1.6+Depth*3.1)*Unit;
            const double Shine=(.55+.45*Depth)*(.84+.16*FMath::Cos(S*3.))*(.34+.66*Outside);
            const Color Light(.85f,.94f,1.f,float(Shine)),Dim(.55f,.79f,1.f,0.f);
            const double Radius=I%16==0 ? R*2.7 : R;
            V Prev(Radius,0.);
            for (int J=1;J<=8;++J)
            {
                const double Angle=J*UE_DOUBLE_PI*.25;
                const double Len=(J%2 && I%16==0) ? R*.47 : Radius;
                const V Next=V(FMath::Cos(Angle),FMath::Sin(Angle))*Len;
                Tri(P,P+Prev,P+Next,Light,Dim,Dim);
                Prev=Next;
            }
        }
        FWLGIceRim::Paint(C,MoveTemp(Tris));
    }

    void Wish(UCanvas* C,double T)
    {
        const double W=C->SizeX,H=C->SizeY,Unit=FMath::Min(W/1.78,H);
        const double Stops[]={26.6,35.6,40.5,47.5,52.4,58.74};
        const TCHAR* Lines[][4]={
            {TEXT("Дорогой чат и Денис,"),TEXT("и всё наше дружное сообщество,"),
             TEXT("и те сообщества, с которыми мы так или иначе"),TEXT("соприкасались в течение этого года!")},
            {TEXT("Мне приятно быть частью"),TEXT("вашего сообщества.")},
            {TEXT("Поздравляю всех с наступающими"),TEXT("или уже наступившими праздниками!"),
             TEXT("Удачи вам в новом году!")},
            {TEXT("Всем приветики, сердечки"),TEXT("и улыбочку!")},
            {TEXT("С Новым годом!!!")}
        };
        for (int I=0;I<5;++I)
        {
            if (T<Stops[I] || T>=Stops[I+1]) continue;
            const double A=FMath::SmoothStep(Stops[I],Stops[I]+.74,T)*(1.-FMath::SmoothStep(Stops[I+1]-.65,Stops[I+1],T));
            if (A<.002) return;
            const Color Gold(1.f,.67f,.32f,float(A)),Paper(1.f,.946f,.84f,float(A));
            int N=0;
            while (N<4 && Lines[I][N]) ++N;
            const double Step=Unit*(I==0 ? .076 : .086);
            const double Centre=H*.516+Unit*.012*(1.-FMath::SmoothStep(Stops[I],Stops[I]+1.5,T));
            // A little heart drawn from two lobes, with tapered golden rules.
            const V Heart(W*.5,Centre-Step*(.5*N+.69));
            const double B=Unit*(.017+.00084*FMath::Cos(4.*T));
            const Color Fade(1.f,.62f,.25f,0.f);
            for (int Side : {-1,1})
            {
                Tri(Heart+V(Side*B*1.96,-Unit*.0013),Heart+V(Side*B*1.96,Unit*.0013),
                    Heart+V(Side*Unit*.17,0.),Gold,Gold,Fade);
                V Prev=Heart+V(0.,-.31*B);
                for (int J=1;J<=32;++J)
                {
                    const double U=J*UE_DOUBLE_PI/32.;
                    const V P=Heart+V(Side*FMath::Pow(FMath::Sin(U),3.),
                        (-13.*FMath::Cos(U)+5.*FMath::Cos(2.*U)+2.*FMath::Cos(3.*U)+FMath::Cos(4.*U))/16.)*B;
                    Tri(Heart,Prev,P,Gold,Gold,Gold);
                    Prev=P;
                }
            }
            FWLGIceRim::Paint(C,MoveTemp(Tris));
            for (int J=0;J<N;++J)
            {
                const bool Accent=I==4 || (I==0 && J==0) || (I==2 && J==2);
                const double Size=(I==4 ? .108 : I==0 && J>0 ? .049 : .063)*Unit;
                WLGStream::Text(C,Lines[I][J],{W*.5,Centre+Step*(J-(N-1)*.5)},Size,W*.73,Accent ? Gold : Paper);
            }
            if (I==4)
            {
                // Keep the author's signature verbatim in every language mode.
                const double Reveal=FMath::SmoothStep(Stops[I]+.88,Stops[I]+1.62,T);
                if (Reveal>0.) WLGStream::RawText(C,WLGWords::FinaleSignature,
                    {W*.5,Centre+Unit*.119},Unit*.052,W*.66,Color(1.f,.946f,.84f,float(A*Reveal)));
            }
        }
    }

    static void Draw(UCanvas* C,double T,bool Backdrop)
    {
        if (T<Close) { Shade(C,1.-FMath::SmoothStep(.04,.92,T)); return; }
        FWLGHoliday Art;
        if (T<Black) { Art.Iris(C,T); return; }
        if (!Backdrop) Shade(C,1.);
        Art.Snow(C,T-Black);
        Art.Wish(C,T);
        Shade(C,1.-FMath::SmoothStep(Black+.15,Black+.96,T)+FMath::SmoothStep(End-1.1,End-.04,T));
    }
};
