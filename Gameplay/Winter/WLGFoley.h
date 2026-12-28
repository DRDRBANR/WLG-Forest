#pragma once

#include "CoreMinimal.h"
#include "Components/AudioComponent.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundWaveProcedural.h"
#include <algorithm>
#include <cmath>
#include <cstdint>

// Short, original mono effects. Only the envelope, source and resonances
// are synthesized. The murmur has no phoneme table or recorded speech.
namespace WLGFoleyDSP
{
    constexpr int Rate = 24000;
    constexpr float Pi = 3.14159265f;
    enum class ECue { Murmur, Glass, Crack, Portal, Radio, Question, Chime, Wind, Boot, Count };

    inline float Ease(float T)
    {
        T = std::clamp(T, 0.f, 1.f);
        return T*T*(3.f - 2.f*T);
    }

    struct FNoise
    {
        std::uint32_t State;
        float Next()
        {
            State = 1664525u * State + 1013904223u;
            return float(State >> 8) * (1.f / 8388608.f) - 1.f;
        }
    };

    // Damped two-pole resonance. Preserve state while the vocal tract moves.
    struct FBand
    {
        float A=0, B=0, Gain=0, Last=0, Older=0;
        void Tune(float Hz, float Width)
        {
            const float Radius = std::exp((-Pi/Rate)*Width);
            const float Angle = (2.f*Pi/Rate)*Hz;
            A = 2.f*Radius*std::cos(Angle);
            B = Radius*Radius;
            Gain = 2.f*(1.f-Radius)*std::sin(Angle);
        }
        float Filter(float In)
        {
            const float Value = Gain*In + A*Last - B*Older;
            Older = Last;
            Last = Value;
            return Value;
        }
    };

    inline std::int16_t Sample(float X)
    {
        // Headroom for a simultaneous knock and voice.
        return static_cast<std::int16_t>(12500.f*X/(1.f+std::abs(X)));
    }

    inline void Murmur(std::int16_t* Out, int Count, int Variant)
    {
        FNoise Gesture{0xc54d613u + 3917u*std::uint32_t(Variant)};
        FNoise Air{0xd759c1u + 751u*std::uint32_t(Variant)};
        FBand Nose, Mouth, Throat, Breath;
        Nose.Tune(255.f, 115.f);
        Breath.Tune(2280.f, 950.f);
        const float Base = 107.f + 5.f*Gesture.Next();
        float Phase = 0.f, Jitter = 0.f, Pitch = Base;
        int Begin = 0;
        while (Begin < Count)
        {
            // Irregular clusters of closed-mouth hums, short openings and
            // breath gaps. Use the same small pitch drift across a cluster.
            int Length = int((.26f + .092f*Gesture.Next())*Rate);
            if (Count - Begin < Length + Rate/8) Length = Count - Begin;
            const float Openness = .55f + .43f*Gesture.Next();
            const float Stress = .86f + .22f*Gesture.Next();
            const float Accent = 7.f*Gesture.Next();
            const float Gap = Gesture.Next() > .52f ? .26f : .07f;
            for (int I = 0; I < Length; ++I)
            {
                const int N = Begin+I;
                const float U = float(I)/float(Length);
                const float Lip = Openness*Ease((U-.12f)*3.6f)*Ease((.89f-U)*3.f);
                if (I % 64 == 0)
                {
                    const float Progress = float(N)/float(Count);
                    const float Question = Variant == 1 ? 24.f*Ease((Progress-.73f)*4.f) : 0.f;
                    Pitch = Base + Accent + 9.f*Lip + 5.f*std::sin(9.f*Progress)
                        - 12.f*Progress + Question;
                    Mouth.Tune(318.f + 267.f*Lip, 94.f + 36.f*Lip);
                    Throat.Tune(935.f + 350.f*Lip + 7.f*Accent, 182.f);
                }
                Phase += (Pitch + Jitter)/Rate;
                if (Phase >= 1.f) { Phase -= 1.f; Jitter = Air.Next()*2.2f; }
                const float X = std::min(1.f, Phase*1.52f);
                const float Glottis = 10.4f*X*(1.f-X)*(1.f-2.f*X);
                const float Noise = Air.Next();
                const float Source = Glottis + .046f*Noise;
                const float Tone = .15f*Glottis + (1.f-.65f*Lip)*Nose.Filter(Source)
                    + (.31f + 1.65f*Lip)*Mouth.Filter(Source) + 2.45f*Lip*Throat.Filter(Source);
                const float Shape = Ease(U*6.f)*Ease((1.f-Gap-U)*5.f);
                const float Phrase = Ease(float(N)/560.f)*Ease(float(Count-1-N)/920.f);
                const float Hiss = (.02f+.15f*Ease(U*16.f)*Ease((.22f-U)*9.f))*Breath.Filter(Noise);
                Out[N] = Sample(.54f*Phrase*Stress*(Shape*Tone + Hiss));
            }
            Begin += Length;
        }
    }

    // Soft, wordless reply. Keep the oscillator and air resonances continuous
    // through four changes of emphasis, including a small breath before the rise.
    inline void Question(std::int16_t* Out, int Count)
    {
        FBand Air, Lip, Head;
        Air.Tune(1790.f, 1060.f);
        FNoise Wind{0x3d81a9u};
        float Phase = 0.f, Drift = 0.f;
        for (int I=0; I<Count; ++I)
        {
            const float T = float(I)/float(Count);
            auto Pulse = [T](float A, float B, float C)
            {
                return Ease((T-A)/(B-A))*Ease((C-T)/(C-B));
            };
            const float First = Pulse(.035f,.158f,.299f);
            const float Middle = Pulse(.22f,.33f,.459f);
            const float Soft = Pulse(.376f,.489f,.596f);
            const float Last = Pulse(.629f,.781f,.985f);
            const float Open = .61f*First+.85f*Middle+.4f*Soft+.73f*Last;
            const float Amp = .83f*First+Middle+.57f*Soft+.95f*Last;
            const float Pitch = 181.f+18.f*First+27.f*Middle-13.f*Soft+
                75.f*Ease((T-.65f)*4.5f)-18.f*Ease((T-.884f)*9.f)+1.4f*std::sin(38.f*T);
            if (I%48==0)
            {
                Lip.Tune(357.f+450.f*Open-88.f*Middle, 135.f);
                Head.Tune(1240.f+530.f*Middle+408.f*First-264.f*Soft+320.f*Last, 195.f);
            }
            Phase += (Pitch+Drift)/Rate;
            if (Phase>=1.f) { Phase-=1.f; Drift=Wind.Next()*3.f; }
            const float X = std::min(1.f,Phase*1.65f);
            const float Breath = Air.Filter(Wind.Next());
            const float Source = 10.4f*X*(1.f-X)*(1.f-2.f*X)+.158f*Breath;
            const float Tone = .57f*Source + (1.06f+1.6f*Open)*Lip.Filter(Source)
                              + (1.83f+3.82f*Open)*Head.Filter(Source);
            Out[I] = Sample(.47f*Amp*Tone+.22f*Breath*(.47f*Amp+Pulse(.54f,.6f,.68f)+Pulse(.18f,.249f,.3f)));
        }
    }

    inline void Render(std::int16_t* Out, int Count, ECue Kind, int Variant)
    {
        if (Kind == ECue::Question) { Question(Out,Count); return; }
        if (Kind == ECue::Murmur) { Murmur(Out,Count,Variant); return; }
        FNoise Noise{0xa329b3u + std::uint32_t(Kind) + 1153u*std::uint32_t(Variant)};
        FBand Low, Mid, High;
        Low.Tune(205.f, 96.f);
        Mid.Tune(Kind == ECue::Crack ? 1490.f : 710.f, 475.f);
        High.Tune(Kind == ECue::Radio ? 2040.f : 3780.f, 1330.f);
        float Shard = 0.f;
        int NextSnap = Rate/80;
        for (int I=0; I<Count; ++I)
        {
            const float T = float(I)/Rate;
            const float N = Noise.Next();
            float V = 0.f;
            if (Kind == ECue::Wind)
            {
                const float U=float(I)/Count;
                const float Gust=.58f+.23f*std::sin(T*1.6f+Variant)+.17f*std::sin(T*3.1f+.5f*Variant);
                if (!(I%128))
                {
                    Low.Tune(102.f+57.f*Gust,142.f);
                    Mid.Tune(370.f+275.f*Gust,120.f+180.f*Gust);
                }
                V=Ease(U*6.f)*Ease((1.f-U)*5.f)*(.66f*Low.Filter(N)+
                    Gust*(.34f*Mid.Filter(N)+.095f*High.Filter(N)));
            }
            else if (Kind == ECue::Boot)
            {
                // Weight on the heel, then a short granular scrape.
                if (I>=NextSnap)
                {
                    Shard=.52f+.45f*Noise.Next();
                    NextSnap+=int((.015f+.011f*Noise.Next())*Rate);
                }
                Shard*=.994f;
                V=Ease(T*90.f)*(.93f*Low.Filter(N)*std::exp(-15.f*T)
                  + Shard*(.59f*Mid.Filter(N)+.38f*High.Filter(N))*std::exp(-6.f*T));
            }
            else if (Kind == ECue::Chime)
            {
                // Three little clusters of glassy replies, each with its
                // own attack and independently decaying inharmonic modes.
                constexpr float At[] = {.015f,.088f,.389f,.524f,.604f,.966f,1.012f};
                constexpr float Hz[] = {1447.f,1903.f,1321.f,1738.f,2187.f,1583.f,1618.f};
                for (int J=0; J<7; ++J)
                {
                    const float D = T - At[J];
                    if (D<=0.f || D>.75f) continue;
                    const float A = (2.f*Pi)*Hz[J]*D;
                    V += Ease(D*300.f)*(.21f*std::sin(A)*std::exp(-7.f*D)
                        + .095f*std::sin(2.37f*A)*std::exp(-15.f*D)
                        + .043f*(std::sin(3.83f*A)+N)*std::exp(-59.f*D));
                }
            }
            else if (Kind == ECue::Glass)
            {
                // Inharmonic glass modes and a soft knuckle impact.
                const bool Second = I >= Rate/4;
                const float D = T - (Second ? .25f : .015f);
                if (D > 0.f)
                {
                    const float A = D*(2.f*Pi);
                    V = Ease(D*1550.f)*(Second ? .75f : 1.f)*(
                        .29f*std::sin(A*1021.f)*std::exp(-27.f*D) +
                        .21f*std::sin(A*2416.f)*std::exp(-48.f*D) +
                        (.51f*std::sin(A*326.f)+.31f*N)*std::exp(-185.f*D));
                }
            }
            else if (Kind == ECue::Crack)
            {
                if (I == NextSnap)
                {
                    Shard = .98f + .21f*Noise.Next();
                    NextSnap += int((.047f+.036f*Noise.Next())*Rate);
                }
                Shard *= .992f;
                V = 1.65f*(Mid.Filter(N) + .58f*High.Filter(N) + .42f*Low.Filter(N))*
                    (Shard+.08f)*std::exp(-4.2f*T);
            }
            else if (Kind == ECue::Portal)
            {
                // Air draws in, narrows, then settles with a low puff.
                const float U = float(I)/float(Count);
                const float Pull = Ease(U/.73f);
                if (I%64 == 0) Mid.Tune(430.f+1180.f*Pull, 380.f+330.f*Pull);
                V = Pull*Ease((.94f-U)*5.f)*(.66f*Mid.Filter(N)+.21f*High.Filter(N))
                    + 2.25f*Ease((U-.63f)*9.f)*Ease((1.f-U)*4.f)*Low.Filter(N);
            }
            else
            {
                const float Gate = Ease((T-.015f)*130.f)*Ease((.36f-T)*26.f);
                V = (.43f*Mid.Filter(N)+.25f*High.Filter(N))*Gate*(.45f+.55f*Ease((.22f-T)*8.f))
                    + .73f*Low.Filter(N)*std::exp(-115.f*std::abs(T-.34f));
            }
            Out[I] = Sample(V*Ease(float(I)/80.f)*Ease(float(Count-1-I)/400.f));
        }
    }
}

// One owner per play world. QueueAudio copies the finished PCM. There is
// no synth delegate or timer that could call back into the plugin after Stop.
class FWLGFoley
{
    using ECue = WLGFoleyDSP::ECue;
    struct FClip
    {
        TWeakObjectPtr<UAudioComponent> Source;
        float Left = 0.f;
        void Clear()
        {
            if (auto* C = Source.Get()) C->Stop();
            Source.Reset();
            Left = 0.f;
        }
    };
    FClip Clips[int32(ECue::Count)]; // A repeated cue replaces only its own stream.

    void Play(UWorld* World, ECue Kind, float Seconds, int32 Variant=0, float Gain=1.f)
    {
        if (!World || World->bIsTearingDown || !World->bAllowAudioPlayback ||
            !FMath::IsFinite(Seconds) || Seconds <= 0.f) return;
        FClip& Clip = Clips[int32(Kind)];
        Clip.Clear();
        const int32 Count = FMath::RoundToInt32(FMath::Clamp(Seconds,.06f,8.f)*WLGFoleyDSP::Rate);
        TArray<int16> PCM;
        PCM.SetNumUninitialized(Count);
        WLGFoleyDSP::Render(PCM.GetData(), Count, Kind, Variant);
        auto* Wave = NewObject<USoundWaveProcedural>(GetTransientPackageAsObject(), NAME_None, RF_Transient);
        Wave->SetSampleRate(WLGFoleyDSP::Rate);
        Wave->NumChannels = 1;
        Wave->bLooping = false;
        Wave->Duration = float(Count)/WLGFoleyDSP::Rate;
        Wave->QueueAudio(reinterpret_cast<const uint8*>(PCM.GetData()), Count*int32(sizeof(int16)));
        if (auto* C = UGameplayStatics::SpawnSound2D(World, Wave, Gain, 1.f, 0.f, nullptr, false, true))
        {
            // Empty procedural buffers keep emitting silence. Stop on the
            // audio clock even if gameplay pauses, with a game tick backstop.
            C->StopDelayed(Wave->Duration+.06f);
            Clip.Source = C;
            Clip.Left = Wave->Duration+.30f;
        }
    }

public:
    void Murmur(UWorld* W, float Seconds, int32 Variant) { Play(W, ECue::Murmur, Seconds, Variant); }
    void Glass(UWorld* W, float Gain=1.f) { Play(W, ECue::Glass, .53f, 0, Gain); }
    void Crack(UWorld* W) { Play(W, ECue::Crack, .49f); }
    void Portal(UWorld* W) { Play(W, ECue::Portal, 1.1f); }
    void Chime(UWorld* W, float Gain=1.f) { Play(W, ECue::Chime, 1.77f, 0, Gain); }
    void Radio(UWorld* W) { Play(W, ECue::Radio, .43f); }
    void Question(UWorld* W) { Play(W, ECue::Question, 1.49f); }
    void Wind(UWorld* W, int32 Variant, float Gain=1.f) { Play(W, ECue::Wind, 7.3f, Variant, Gain); }
    void FadeWind()
    {
        if (auto* C=Clips[int32(ECue::Wind)].Source.Get()) C->FadeOut(.94f,0.f);
    }
    void Boot(UWorld* W, int32 Variant) { Play(W, ECue::Boot, .39f, Variant); }

    void Tick(float Dt)
    {
        for (auto& Clip : Clips)
            if (Clip.Left > 0.f && (!Clip.Source.IsValid() || (Clip.Left -= Dt) <= 0.f))
                Clip.Clear();
    }

    void Reset()
    {
        for (auto& Clip : Clips) Clip.Clear();
    }
};
