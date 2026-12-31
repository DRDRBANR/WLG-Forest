#pragma once

#include "WLGFoley.h"
#include "Sound/SoundAttenuation.h"

// Mono procedural cues. As with the entrance dialogue, only the subtitle
// carries the words. Timing below is in milliseconds at the Foley sample rate.
namespace WLGRangerDSP
{
    using WLGFoleyDSP::Ease;
    using WLGFoleyDSP::FBand;
    using WLGFoleyDSP::FNoise;
    using WLGFoleyDSP::Pi;
    using WLGFoleyDSP::Rate;
    using WLGFoleyDSP::Sample;
    constexpr int SamplesPerMs = Rate/1000;

    struct FGesture
    {
        int Start, End, Pulses;
        float FromHz, ToHz;
    };
    struct FLine
    {
        int Length;
        FGesture Groups[4];
    };
    constexpr FLine Lines[] = {
        // Greeting, pause, then the rising question.
        {2350, {{12,463,2,91,105}, {602,1370,3,102,88}, {1420,2326,3,89,116}}},
        // Shore, a moment to look up, directions.
        {2750, {{20,1190,4,99,81}, {1390,1830,2,96,98}, {1930,2720,3,103,79}}},
        // The sleigh, the ridge, the house and the sawmill.
        {4250, {{18,1035,4,98,87}, {1210,2150,3,96,102},
                {2192,3220,4,100,84}, {3310,4210,3,94,80}}},
        // The warning starts quietly, then gains emphasis.
        {4550, {{20,1165,4,89,78}, {1390,2230,3,92,98},
                {2260,3250,4,103,89}, {3370,4512,4,91,76}}},
        // A short request.
        {2050, {{14,624,3,94,105}, {678,1348,2,101,93}, {1420,2019,2,95,84}}},
        // Two groups for the instruction, a softer caution after a breath.
        {3250, {{15,743,3,92,101}, {802,1448,2,108,88},
                {1670,2325,3,96,87}, {2394,3215,3,91,80}}}
    };

    inline void Murmur(int16* Out, int Index)
    {
        const auto& Line = Lines[Index];
        std::fill_n(Out,Line.Length*SamplesPerMs,int16(0));
        FNoise Rhythm{0x18471bu + 7537u*std::uint32_t(Index)};
        FNoise Wind{0x78615du + 1337u*std::uint32_t(Index)};
        float Phase = 0.f;
        for (const FGesture& G : Line.Groups)
        {
            if (!G.Pulses) break;
            FBand Chest, Nasal, Lip, Back, Air;
            Chest.Tune(156.f,122.f);
            Nasal.Tune(254.f,110.f);
            Air.Tune(2030.f,1370.f);
            const int Length = (G.End-G.Start)*SamplesPerMs;
            int Start = 0;
            float Pitch = G.FromHz, Drift = 0.f, Open = 0.f;
            for (int Beat=0; Beat<G.Pulses; ++Beat)
            {
                const int End = Beat+1==G.Pulses ? Length :
                    int(float(Length)*(float(Beat+1)+.14f*Rhythm.Next())/float(G.Pulses));
                const float Stress = .94f+.16f*Rhythm.Next();
                const float Width = .58f+.39f*Rhythm.Next();
                const float Rush = .31f+.25f*Rhythm.Next();
                const float Floor = Rhythm.Next()>.35f ? .08f : .31f;
                const float Accent = 5.f+6.f*Rhythm.Next();
                for (int I=Start; I<End; ++I)
                {
                    const float U = float(I-Start)/float(End-Start);
                    const float T = float(I)/float(Length);
                    const float Swell = Ease(U*3.9f)*Ease((1.f-U)*2.8f);
                    const float Voice = Ease(I/1240.f)*Ease((Length-1-I)/1880.f);
                    const float Edge = Ease(I/410.f)*Ease((Length-1-I)/760.f);
                    if (I%48==0)
                    {
                        Open += .19f*(Width*Swell-Open);
                        Pitch += .13f*(G.FromHz+(G.ToHz-G.FromHz)*Ease(T)+Accent*Swell+
                                       2.7f*std::sin(12.f*T)-Pitch);
                        Lip.Tune(309.f+289.f*Open,108.f+41.f*Open);
                        Back.Tune(880.f+396.f*Open+40.f*std::sin(7.f*T),227.f);
                    }
                    Phase += (Pitch+Drift)/Rate;
                    if (Phase>=1.f) { Phase-=1.f; Drift = 2.7f*Wind.Next(); }
                    const float X = std::min(1.f,1.62f*Phase);
                    const float Noise = Wind.Next();
                    const float Source = 10.4f*X*(1.f-X)*(1.f-2.f*X)+.072f*Noise;
                    const float Tone = .19f*Source+.45f*Chest.Filter(Source)+
                        (.94f-.61f*Open)*Nasal.Filter(Source)+(.44f+1.63f*Open)*Lip.Filter(Source)+
                        2.16f*Open*Back.Filter(Source);
                    const float Breath = Air.Filter(Noise)*(.027f+Rush*Ease((.23f-U)*7.f)*Ease(U*18.f));
                    const float Amp = Floor+(Stress-Floor)*Swell;
                    Out[G.Start*SamplesPerMs+I] = Sample(.415f*Voice*Amp*Tone+.65f*Edge*Breath);
                }
                Start = End;
            }
        }
    }

    // Pressure and turbulent airflow make the reed catch, rasp and fall
    // away. The shore birds have a shorter attack and a softer, wider bill.
    struct FQuack
    {
        int Start, Length;
        float Pitch, Gain;
    };
    constexpr int FlockMs = 2350;
    constexpr FQuack Birds[] = {
        {38,345,456,.54f}, {310,248,555,.32f}, {516,307,393,.41f},
        {794,221,517,.28f}, {902,359,430,.43f}, {1228,249,369,.29f},
        {1425,238,478,.31f}, {1586,296,414,.25f}, {1915,225,484,.16f}
    };

    inline void Quack(float* Mix, const FQuack& Q, bool Wooden = false)
    {
        FNoise Wind{0x915c83u+std::uint32_t(Q.Pitch)*1187u+std::uint32_t(Q.Start)};
        FBand Bill, Reed, Air;
        Air.Tune(1190.f,1380.f);
        const int Count = Q.Length*SamplesPerMs;
        float Rasp=.9f, Open=0.f;
        float Phase=0.f, Drift=0.f, Pitch=Q.Pitch, Pressure=0.f;
        for (int I=0; I<Count; ++I)
        {
            const float U = float(I)/float(Count);
            if (I%32==0)
            {
                Pressure = Ease((U-.04f)*15.f)*Ease((.71f-U)*5.6f);
                Open = Ease((U-.063f)*7.8f)*(1.f-.14f*Ease((U-.49f)*6.f));
                Pitch = Q.Pitch*(.92f+.08f*Pressure-.22f*Ease((U-.19f)*2.1f)-.05f*Ease((U-.54f)*6.f)+
                                  .021f*std::sin(27.f*U)+.014f*std::sin(67.f*U));
                // Steadier airflow and two narrow resonances of the turned
                // wooden tube distinguish the player's reed from a real bill.
                if (Wooden)
                {
                    Pitch = Q.Pitch*(.91f+.10f*Pressure-.15f*Ease((U-.36f)*3.1f));
                    Bill.Tune(860.f+118.f*Open,155.f);
                    Reed.Tune(1750.f+137.f*Open,230.f);
                }
                else
                {
                    Bill.Tune(510.f+713.f*Open,239.f);
                    Reed.Tune(1160.f+882.f*Open,387.f);
                }
            }
            Phase += (Pitch+Drift)/Rate;
            if (Phase>=1.f)
            {
                Phase-=1.f;
                Drift = Wind.Next()*(Wooden ? 9.f : 43.f);
                Rasp = .93f+.20f*Wind.Next();
            }
            const float N = Wind.Next();
            const float X = std::min(1.f,Phase*3.21f);
            const float Buzz = 10.4f*X*(1.f-X)*(1.f-2.f*X)*Rasp+.121f*N;
            const float Tone = .24f*Buzz+1.71f*Bill.Filter(Buzz)+
                               .91f*Reed.Filter(Buzz);
            const float Puff = Ease(19.f*U)*Ease((1.f-U)*2.6f);
            Mix[Q.Start*SamplesPerMs+I] += Q.Gain*(.71f*Pressure*Tone+
                (.29f-.19f*Pressure)*Puff*Air.Filter(N))*Ease((Count-1-I)/300.f);
        }
    }

    constexpr int CallMs=695, ReplyMs=740;
    inline void Exchange(int16* Out,int Count,int Turn,bool Reply)
    {
        TArray<float> Mix;
        Mix.SetNumZeroed(Count);
        const int N=std::clamp(Turn,0,2);
        if (Reply)
        {
            // Same lone duck. A tentative first answer, then two closer
            // double calls with a progressively shorter gap.
            Quack(Mix.GetData(),{8,341-N*23,477.f-13.f*N,.92f});
            if (N>0) Quack(Mix.GetData(),{387-N*42,244,426.f+12.f*N,.69f});
        }
        else
        {
            // The first 215 ms let the hand bring the mouthpiece up.
            Quack(Mix.GetData(),{215,409-N*14,386.f+7.f*N,1.f},true);
        }
        float Echo=0.f;
        constexpr int Lag=84*SamplesPerMs;
        for (int I=0;I<Count;++I)
        {
            if (I>=Lag) Echo+=.26f*(Mix[I-Lag]-Echo);
            Out[I]=Sample((1.54f*Mix[I]+(Reply ? .29f : .11f)*Echo)*Ease((Count-1-I)/470.f));
        }
    }

    inline void Ducks(int16* Out, int Count)
    {
        TArray<float> Buffer;
        Buffer.SetNumUninitialized(Count);
        float* Mix = Buffer.GetData();
        std::fill_n(Mix,Count,0.f);
        for (const auto& Bird : Birds) Quack(Mix,Bird);
        // Several brief wing strokes carry on behind the receding calls.
        FNoise Wind{0x3f9127u};
        FBand Wing, Tip;
        Wing.Tune(274.f,290.f);
        Tip.Tune(1320.f,1200.f);
        for (int I=0; I<Count; ++I)
        {
            const float T = float(I)/Rate;
            const float A = .5f+.5f*std::sin(34.f*T+2.f*std::sin(T*8.f));
            const float B = .5f+.5f*std::sin(46.f*T+.6f*std::sin(T*17.f));
            const float Gate = Ease((T-.34f)*1.8f)*Ease((2.29f-T)*1.35f);
            const float N = Wind.Next();
            Mix[I] = 1.28f*Mix[I] + Gate*(A*A+.36f*B*B)*(.21f*Wing.Filter(N)+.087f*Tip.Filter(N));
        }

        // A diffuse return from across the lake. Attenuate the upper range
        // for the distant flock and fade out the last reflection.
        float Reflection=0.f, Direct=0.f;
        constexpr int Lag = 89*SamplesPerMs;
        for (int I=0; I<Count; ++I)
        {
            Direct += .62f*(Mix[I]-Direct);
            if (I>=Lag) Reflection += .28f*(Mix[I-Lag]-Reflection);
            Out[I] = Sample((Direct+.16f*Reflection)*Ease((Count-1-I)/640.f));
        }
    }
}

class FWLGRangerVoice
{
    using FSource = TWeakObjectPtr<UAudioComponent>;
    FSource Voice, Report, Birds, Runners;

    static void Clear(FSource& Slot)
    {
        if (auto* C = Slot.Get()) C->Stop();
        Slot.Reset();
    }

    template<class FRender>
    static void Play(UWorld* World, FSource& Slot, int Milliseconds, FRender Render,
                     const FVector* Source=nullptr,bool Speech=false)
    {
        if (!World || World->bIsTearingDown || !World->bAllowAudioPlayback) return;
        const int32 Count = Milliseconds*WLGRangerDSP::SamplesPerMs;
        TArray<int16> PCM;
        PCM.SetNumUninitialized(Count);
        Render(PCM.GetData(),Count);
        auto* Wave = NewObject<USoundWaveProcedural>(GetTransientPackageAsObject(),NAME_None,RF_Transient);
        Wave->SetSampleRate(WLGFoleyDSP::Rate);
        Wave->NumChannels = 1;
        Wave->bLooping = false;
        Wave->Duration = float(Count)/WLGFoleyDSP::Rate;
        Wave->QueueAudio(reinterpret_cast<const uint8*>(PCM.GetData()),Count*int32(sizeof(int16)));
        Clear(Slot);
        UAudioComponent* C=nullptr;
        if (Source)
        {
            auto* Range=NewObject<USoundAttenuation>(Wave,NAME_None,RF_Transient);
            Range->Attenuation.bSpatialize=true;
            Range->Attenuation.bAttenuate=true;
            Range->Attenuation.AttenuationShapeExtents=FVector(550.,0.,0.);
            Range->Attenuation.FalloffDistance=4200.f;
            C=UGameplayStatics::SpawnSoundAtLocation(World,Wave,*Source,FRotator::ZeroRotator,
                                                      1.f,1.f,0.f,Range);
        }
        else C=UGameplayStatics::SpawnSound2D(World,Wave,1.f,1.f,0.f,nullptr,false,true);
        if (C)
        {
            // Procedural silence after the buffer drains needs an explicit
            // stop. Use the audio clock so this also works during dialogue.
            C->StopDelayed(Wave->Duration+.06f);
            WLGSoundMix::Track(C,Speech ? WLGSoundMix::Voice : WLGSoundMix::Effects);
            Slot = C;
        }
    }

public:
    static constexpr float Duration(int32 Line)
    {
        return Line>=0 && Line<6 ? WLGRangerDSP::Lines[Line].Length*.001f : 0.f;
    }

    void StopSpeech() { Clear(Voice); }

    void Speak(UWorld* World, int32 Line)
    {
        if (Duration(Line)<=0.f) return;
        Play(World,Voice,WLGRangerDSP::Lines[Line].Length,
            [Line](int16* Out,int32){ WLGRangerDSP::Murmur(Out,Line); },nullptr,true);
    }

    // A soft pop, the lake echo and a brief rush of air as the shot passes.
    void Shot(UWorld* World, int32 Bird, float Pass, bool Distant=false)
    {
        Play(World,Report,610,[Bird,Pass,Distant](int16* Out,int32 Count)
        {
            using namespace WLGFoleyDSP;
            FNoise Noise{0x82178u+std::uint32_t(Bird)*3013u};
            FBand Body, Snap, Air;
            Body.Tune(122.f+13.f*Bird,124.f);
            Snap.Tune(1750.f,1430.f);
            Air.Tune(2340.f,730.f);
            for (int32 I=0; I<Count; ++I)
            {
                const float T = float(I)/Rate;
                const float N = Noise.Next();
                const float Echo = T>.135f ? .19f*std::exp(-13.f*(T-.135f)) : 0.f;
                const float Swish = Distant ? 0.f : std::exp(-26.f*std::abs(T-Pass));
                const float X = 3.8f*Body.Filter(N)*(std::exp(-17.f*T)+Echo)
                    + .94f*Snap.Filter(N)*std::exp(-43.f*T)+.28f*Air.Filter(N)*Swish;
                Out[I] = Sample((Distant ? .52f : 1.f)*X*Ease(I/24.f)*Ease((Count-1-I)/380.f));
            }
        });
    }

    // Seat impact, packed snow and the rush of air. Keep a separate slot so
    // neither the echoing shots nor the last quacks cut off the runners.
    void Slide(UWorld* World, int Milliseconds, float Ramp, float Brake)
    {
        Play(World,Runners,Milliseconds,[Ramp,Brake](int16* Out,int32 Count)
        {
            using namespace WLGFoleyDSP;
            FNoise Noise{0x71ca8u};
            FBand Board, Air, Snow;
            Board.Tune(146.f,80.f);
            Air.Tune(370.f,330.f);
            Snow.Tune(2650.f,1880.f);
            float Thud=1.f, Grain=0.f;
            for (int32 I=0; I<Count; ++I)
            {
                const float T=float(I)/Rate;
                const float Left=float(Count-I-1)/Rate;
                const float V=Ease((T-.18f)/Ramp)*Ease(Left/Brake);
                const float N=Noise.Next();
                Grain+=.002f*(N-Grain);
                Thud*=.99926f;
                const float X=(2.7f*Thud+.21f*V)*Board.Filter(N)+.56f*V*Air.Filter(N)
                    +(.31f*Thud+V*(.13f+.55f*Grain))*Snow.Filter(N);
                Out[I]=Sample(X*Ease(I/44.f)*Ease(Left*12.f));
            }
        });
    }

    void Flock(UWorld* World)
    {
        Play(World,Birds,WLGRangerDSP::FlockMs,
            [](int16* Out,int32 Count){ WLGRangerDSP::Ducks(Out,Count); });
    }

    void Call(UWorld* World,int Turn,const FVector* ReplyFrom=nullptr)
    {
        const bool Reply=ReplyFrom!=nullptr;
        Play(World,Reply ? Birds : Voice,Reply ? WLGRangerDSP::ReplyMs : WLGRangerDSP::CallMs,
            [Turn,Reply](int16* Out,int32 Count){ WLGRangerDSP::Exchange(Out,Count,Turn,Reply); },ReplyFrom);
    }

    void Reset()
    {
        Clear(Voice);
        Clear(Report);
        Clear(Runners);
        Clear(Birds);
    }
};
