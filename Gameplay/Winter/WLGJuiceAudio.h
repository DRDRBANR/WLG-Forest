#pragma once

#include "WLGFoley.h"
#include "Misc/PackageName.h"
#include "Sound/SoundWave.h"

namespace WLGJuiceDSP
{
    using WLGFoleyDSP::Ease;
    using WLGFoleyDSP::FBand;
    using WLGFoleyDSP::FNoise;
    using WLGFoleyDSP::Pi;
    using WLGFoleyDSP::Rate;
    using WLGFoleyDSP::Sample;
    constexpr int SamplesPerMs=Rate/1000;
    constexpr int KnockMs=310, DoorMs=1180, PicksMs=590;
    constexpr int SpeechMs[]={2200,2500,1650,3100};

    // One knuckle, three takes. The low door panels ring longer than the
    // bright, short contact. Vary strike position and force, not the door.
    inline void Knock(int16* Out,int Count,int Number)
    {
        FNoise Noise{0x75238u+std::uint32_t(Number)*1493u};
        FBand Grain;
        Grain.Tune(1580.f,1470.f);
        const float Force=Number==3 ? 1.15f : Number==2 ? .82f : 1.f;
        for (int I=0;I<Count;++I)
        {
            const float T=float(I)/Rate;
            const float A=2.f*Pi*T;
            const float Body=.78f*std::sin(169.f*A)*std::exp(-21.f*T)
                +(.58f-.053f*Number)*std::sin(363.f*A)*std::exp(-33.f*T)
                +(.21f+.067f*Number)*std::sin(618.f*A)*std::exp(-55.f*T);
            const float Tap=(.72f*std::sin(937.f*A)+1.2f*Grain.Filter(Noise.Next()))*std::exp(-168.f*T);
            Out[I]=Sample(Force*(Body+Tap)*Ease(I/18.f)*Ease((Count-1-I)/460.f));
        }
    }

    // Latch, hinge under load, then the soft stop against the jamb.
    inline void Door(int16* Out,int Count)
    {
        FNoise Noise{0x3aa95u};
        FBand Hinge, Wood, Bolt;
        Wood.Tune(206.f,131.f);
        Bolt.Tune(1310.f,970.f);
        float Phase=0.f, Drift=0.f;
        for (int I=0;I<Count;++I)
        {
            const float T=float(I)/Rate;
            const float N=Noise.Next();
            const float Swing=Ease((T-.09f)*5.f)*Ease((1.02f-T)*3.1f);
            const float Scrape=.69f+.18f*std::sin(22.f*T)+.13f*std::sin(47.f*T);
            const float Hz=104.f+49.f*Swing+16.f*Scrape+Drift;
            if (I%64==0) Hinge.Tune(2.94f*Hz,154.f);
            Phase+=Hz/Rate;
            if (Phase>=1.f) { Phase-=1.f; Drift=Noise.Next()*6.f; }
            const float Edge=.19f*N+.91f*(Phase-.5f);
            const float Creak=Swing*Scrape*(.68f*Hinge.Filter(Edge)+.63f*Wood.Filter(Edge));
            const float Clack=std::exp(-145.f*std::abs(T-.026f))+.67f*std::exp(-122.f*std::abs(T-.081f));
            const float Stop=std::exp(-43.f*std::abs(T-.973f));
            const float Click=.85f*Bolt.Filter(N)*Clack+(.35f*Clack+.28f*Stop)*std::sin(1172.f*T);
            Out[I]=Sample((Creak+Click)*Ease(I/40.f)*Ease((Count-1-I)/400.f));
        }
    }

    // Small pieces of steel shifting against each other on a ring.
    inline void Picks(int16* Out,int Count)
    {
        FNoise Noise{0x63ac4u};
        constexpr float Starts[]={.008f,.023f,.061f,.147f,.186f,.279f};
        constexpr float Rates[]={1943.f,2685.f,2253.f,1754.f,2422.f,1851.f};
        for (int I=0;I<Count;++I)
        {
            float Mix=0.f;
            for (int J=0;J<6;++J)
            {
                const float T=float(I)/Rate-Starts[J];
                if (T<=0.f || T>.28f) continue;
                const float A=2.f*Pi*Rates[J]*T;
                Mix+=(1.f-.097f*J)*Ease(T*1560.f)*(.25f*std::sin(A)*std::exp(-24.f*T)
                    +.14f*std::sin(A*2.412f)*std::exp(-47.f*T)+.56f*Noise.Next()*std::exp(-232.f*T));
            }
            Out[I]=Sample(Mix*Ease((Count-1-I)/400.f));
        }
    }

    // Shape the game's wordless male voice around the four subtitle lines.
    // Separate breaths allow time for the greeting and the gesture with the picks.
    inline void Speech(int16* Out,int Index)
    {
        struct FPhrase { int Start,End; };
        constexpr FPhrase Groups[][3]={
            {{12,510},{676,1275},{1298,2160}},
            {{12,838},{860,1530},{1670,2478}},
            {{12,605},{630,1615}},
            {{14,955},{1007,2220},{2405,3060}}
        };
        std::fill_n(Out,SpeechMs[Index]*SamplesPerMs,int16(0));
        int Take=14+Index*3;
        for (const auto& G : Groups[Index])
        {
            if (G.End<=G.Start) break;
            WLGFoleyDSP::Murmur(Out+G.Start*SamplesPerMs,(G.End-G.Start)*SamplesPerMs,Take++);
        }
    }
}

class FWLGJuiceAudio
{
    using FSource=TWeakObjectPtr<UAudioComponent>;
    FSource Hand[3],Hinge,Voice,Ring,Music;

    static void Clear(FSource& Slot)
    {
        if (auto* C=Slot.Get()) C->Stop();
        Slot.Reset();
    }

    static bool Audible(UWorld* W)
    {
        return W && !W->bIsTearingDown && W->bAllowAudioPlayback;
    }

    template<class FRender>
    void Play(UWorld* W,FSource& Slot,int Ms,FRender Render)
    {
        if (!Audible(W)) return;
        const int Count=Ms*WLGJuiceDSP::SamplesPerMs;
        TArray<int16> PCM;
        PCM.SetNumUninitialized(Count);
        Render(PCM.GetData(),Count);
        auto* Wave=NewObject<USoundWaveProcedural>(GetTransientPackageAsObject(),NAME_None,RF_Transient);
        Wave->SetSampleRate(WLGFoleyDSP::Rate);
        Wave->NumChannels=1;
        Wave->bLooping=false;
        Wave->Duration=float(Count)/WLGFoleyDSP::Rate;
        Wave->QueueAudio(reinterpret_cast<const uint8*>(PCM.GetData()),Count*int(sizeof(int16)));
        Clear(Slot);
        if (auto* C=UGameplayStatics::SpawnSound2D(W,Wave,1.f,1.f,0.f,nullptr,false,true))
        {
            C->StopDelayed(Wave->Duration+.06f);
            WLGSoundMix::Track(C,&Slot==&Voice ? WLGSoundMix::Voice : WLGSoundMix::Effects);
            Slot=C;
        }
    }

public:
    void Knock(UWorld* W,int Number)
    {
        if (Number<1 || Number>3) return;
        Play(W,Hand[Number-1],WLGJuiceDSP::KnockMs,
            [Number](int16* Out,int Count){ WLGJuiceDSP::Knock(Out,Count,Number); });
    }

    void Open(UWorld* W)
    {
        if (!Audible(W)) return;
        Play(W,Hinge,WLGJuiceDSP::DoorMs,WLGJuiceDSP::Door);
        Clear(Music);
        // Optional user-supplied SoundWave. Nothing is loaded in its absence.
        if (FPackageName::DoesPackageExist(TEXT("/Game/WLG_Story/Audio/S_JuiceDoor")))
            if (auto* Track=LoadObject<USoundWave>(nullptr,TEXT("/Game/WLG_Story/Audio/S_JuiceDoor.S_JuiceDoor")))
            {
                Music=UGameplayStatics::SpawnSound2D(W,Track,.18f,1.f,0.f,nullptr,false,true);
                WLGSoundMix::Track(Music.Get(),WLGSoundMix::Music,.18f);
            }
    }

    void Line(UWorld* W,int Index)
    {
        if (Index<0 || Index>=4) return;
        Play(W,Voice,WLGJuiceDSP::SpeechMs[Index],
            [Index](int16* Out,int){ WLGJuiceDSP::Speech(Out,Index); });
    }

    void Keys(UWorld* W) { Play(W,Ring,WLGJuiceDSP::PicksMs,WLGJuiceDSP::Picks); }

    void Finish()
    {
        if (auto* C=Music.Get()) C->FadeOut(.47f,0.f);
    }

    void Reset()
    {
        for (auto& Tap : Hand) Clear(Tap);
        Clear(Hinge);
        Clear(Voice);
        Clear(Ring);
        Clear(Music);
    }
};

