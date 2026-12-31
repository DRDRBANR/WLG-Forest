#pragma once

#include "WLGFoley.h"

// Close-up at the mill. The subtitles carry the words. Each chatter gets
// a distinct vocal tract, pitch contour and rhythm, without recorded speech.
namespace WLGPickDSP
{
    using WLGFoleyDSP::Ease;
    using WLGFoleyDSP::FBand;
    using WLGFoleyDSP::FNoise;
    using WLGFoleyDSP::Pi;
    using WLGFoleyDSP::Rate;
    using WLGFoleyDSP::Sample;
    constexpr int SamplesPerMs=Rate/1000;

    struct FBeat
    {
        int Start, End;
        float FromHz, ToHz, Open, Accent;
    };
    struct FCall
    {
        int Ms;
        float Size;
        FBeat Beats[5];
    };
    constexpr FCall Calls[]={
        {870,1.08f,{{9,136,227,246,.54f,.77f},{136,390,241,313,.74f,1.f},{468,850,318,241,.95f,1.08f}}},
        {800,.90f,{{8,243,153,181,.52f,.87f},{292,766,196,129,.89f,1.15f}}},
        {930,1.18f,{{12,153,251,276,.48f,.78f},{153,398,270,334,.98f,1.05f},
                     {398,570,326,308,.63f,.83f},{570,901,308,228,.76f,.99f}}},
        {1130,.98f,{{8,264,228,185,.93f,1.06f},{342,473,184,197,.50f,.79f},
                    {473,687,195,251,.98f,1.15f},{687,823,232,206,.54f,.76f},{823,1110,206,154,.75f,.98f}}}
    };

    inline void Protest(int16* Out,int Index)
    {
        const auto& Call=Calls[Index];
        const int Count=Call.Ms*SamplesPerMs;
        FNoise Wind{0x5a707bu+std::uint32_t(Index)*7001u};
        FBand Mouth, Head, Air;
        Air.Tune(2620.f*Call.Size,1650.f);
        float Phase=0.f, Pitch=Call.Beats[0].FromHz, Drift=0.f;
        int Beat=0;
        for (int I=0;I<Count;++I)
        {
            const float Ms=float(I)/SamplesPerMs;
            if (Beat<4 && Call.Beats[Beat+1].End && Ms>=Call.Beats[Beat+1].Start) ++Beat;
            const FBeat& B=Call.Beats[Beat];
            const float U=(Ms-B.Start)/float(B.End-B.Start);
            const float Shape=Ease(U*5.4f)*Ease((1.f-U)*3.2f);
            const float Open=B.Open*Shape;
            if (I%48==0)
            {
                Pitch+=.18f*(B.FromHz+(B.ToHz-B.FromHz)*Ease(U)+Shape*19.f-Pitch);
                Mouth.Tune(Call.Size*(360.f+428.f*Open),137.f);
                Head.Tune(Call.Size*(1600.f+253.f*Shape-410.f*Open+143.f*std::sin(U*4.f)),230.f);
            }
            Phase+=(Pitch+Drift)/Rate;
            if (Phase>=1.f) { Phase-=1.f; Drift=Wind.Next()*4.1f; }
            const float X=std::min(1.f,1.65f*Phase);
            const float Airflow=Air.Filter(Wind.Next());
            const float Source=10.4f*X*(1.f-X)*(1.f-2.f*X)+.095f*Airflow;
            const float Tone=.44f*Source+(1.75f+Open)*Mouth.Filter(Source)+(1.6f+2.7f*Open)*Head.Filter(Source);
            const float Breath=Ease(U*21.f)*Ease((.21f-U)*7.f);
            Out[I]=Sample(.46f*B.Accent*Shape*Tone+.22f*Breath*Airflow);
        }
    }

    enum class EAction { Click, Snap, Bonk, Unlock };
    constexpr int DurationMs[]={115,445,270,555};

    inline void Action(int16* Out,int Count,EAction Kind,int Take)
    {
        FNoise Noise{0x57b81u+std::uint32_t(Take)*7417u};
        FBand Edge,Body;
        Edge.Tune(Kind==EAction::Bonk ? 1290.f : 3920.f,1820.f);
        Body.Tune(484.f,409.f);
        const float Speed=1.f+.044f*Noise.Next();
        for (int I=0;I<Count;++I)
        {
            const float T=float(I)/Rate;
            const float Grain=Noise.Next();
            const float Hit=Edge.Filter(Grain);
            const float Rub=Body.Filter(Grain);
            auto Strike=[=](float Delay,float Hz,float Damping)
            {
                const float D=T-Delay;
                if (D<=0.f) return 0.f;
                const float A=2.f*Pi*D*Hz*Speed;
                return Ease(D*2250.f)*((.71f*std::sin(A)+.29f*std::sin(2.31f*A))*std::exp(-Damping*D)
                    +1.4f*Hit*std::exp(-265.f*D));
            };
            float V=0.f;
            switch (Kind)
            {
            case EAction::Click:
                V=.52f*Strike(0.f,1234.f,92.f)+.31f*Strike(.021f,2170.f,62.f);
                break;
            case EAction::Snap:
                // Shear, spring recoil, then a smaller shard bouncing twice.
                V=1.28f*Strike(0.f,821.f,61.f)+.88f*Strike(.009f,2850.f,32.f)
                    +.47f*Strike(.167f,2405.f,29.f)+.24f*Strike(.259f,2370.f,41.f)
                    +.64f*std::sin(2.f*Pi*(1761.f-1478.f*T)*T)*std::exp(-22.f*T);
                break;
            case EAction::Bonk:
                // A soft mitten slap with a short, falling body resonance.
                V=.82f*std::sin(2.f*Pi*153.f*T+2.1f*(1.f-std::exp(-337.f*T)))*std::exp(-25.f*T)
                    +.93f*(Rub+.48f*Hit)*std::exp(-72.f*T)+.32f*Strike(.005f,392.f,56.f);
                break;
            case EAction::Unlock:
                // Pin, bolt travelling, then the weight of the freed shackle.
                V=.86f*Strike(0.f,1595.f,51.f)+.56f*Strike(.043f,1337.f,52.f)
                    +(.72f*Rub+.27f*Hit)*Ease((T-.046f)*26.f)*Ease((.187f-T)*26.f)
                    +1.43f*Strike(.174f,327.f,25.f)+.76f*Strike(.193f,773.f,19.f);
                break;
            }
            Out[I]=Sample(V*Ease(I/9.f)*Ease((Count-1-I)/200.f));
        }
    }
}

class FWLGPickAudio
{
    using EAction=WLGPickDSP::EAction;
    struct FSlot
    {
        TWeakObjectPtr<UAudioComponent> Source;
        float Left=0.f;
        void Clear()
        {
            if (auto* C=Source.Get()) C->Stop();
            Source.Reset();
            Left=0.f;
        }
        void Tick(float Dt)
        {
            if (Left>0.f && (!Source.IsValid() || (Left-=Dt)<=0.f)) Clear();
        }
    };
    FSlot Voice, Tool;
    int Take=0;
    float Quiet=0.f;

    template<class FRender>
    void Play(UWorld* W,FSlot& Slot,int Ms,FRender Render)
    {
        if (!W || W->bIsTearingDown || !W->bAllowAudioPlayback) return;
        const int Count=Ms*WLGPickDSP::SamplesPerMs;
        TArray<int16> PCM;
        PCM.SetNumUninitialized(Count);
        Render(PCM.GetData(),Count);
        auto* Wave=NewObject<USoundWaveProcedural>(GetTransientPackageAsObject(),NAME_None,RF_Transient);
        Wave->SetSampleRate(WLGFoleyDSP::Rate);
        Wave->NumChannels=1;
        Wave->bLooping=false;
        Wave->Duration=float(Count)/WLGFoleyDSP::Rate;
        Wave->QueueAudio(reinterpret_cast<const uint8*>(PCM.GetData()),Count*int(sizeof(int16)));
        Slot.Clear();
        if (auto* C=UGameplayStatics::SpawnSound2D(W,Wave,1.f,1.f,0.f,nullptr,false,true))
        {
            C->StopDelayed(Wave->Duration+.06f);
            WLGSoundMix::Track(C,&Slot==&Voice ? WLGSoundMix::Voice : WLGSoundMix::Effects);
            Slot.Source=C;
            Slot.Left=Wave->Duration+.30f;
        }
    }

    void Action(UWorld* W,EAction Kind)
    {
        // Scrubbing across the pins must never drown out a broken pick.
        if (Kind==EAction::Click && Quiet>0.f) return;
        const int Ms=WLGPickDSP::DurationMs[int(Kind)];
        Quiet=Ms*.001f;
        Take=(Take+1)%11;
        Play(W,Tool,Ms,[this,Kind](int16* Out,int Count){ WLGPickDSP::Action(Out,Count,Kind,Take); });
    }

public:
    void Click(UWorld* W) { Action(W,EAction::Click); }
    void Snap(UWorld* W) { Action(W,EAction::Snap); }
    void Bonk(UWorld* W) { Action(W,EAction::Bonk); }
    void Unlock(UWorld* W) { Action(W,EAction::Unlock); }
    void StopSpeech() { Voice.Clear(); }
    void Protest(UWorld* W,int Index)
    {
        if (Index<0 || Index>=4) return;
        Play(W,Voice,WLGPickDSP::Calls[Index].Ms,
            [Index](int16* Out,int){ WLGPickDSP::Protest(Out,Index); });
    }
    void Tick(float Dt)
    {
        if (Quiet>0.f) Quiet-=Dt;
        Tool.Tick(Dt);
        Voice.Tick(Dt);
    }
    void Reset()
    {
        Tool.Clear();
        Voice.Clear();
        Quiet=0.f;
        Take=0;
    }
};
