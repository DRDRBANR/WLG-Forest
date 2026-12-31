#pragma once


#include "WLGFoley.h"

// A single 24 kHz voice keeps the two splashes, the shouts and the runner
// noises in phase. The same renderer works in Play and in the silent QA capture.
namespace WLGRaidDSP
{
    using WLGFoleyDSP::Ease;
    using WLGFoleyDSP::FBand;
    using WLGFoleyDSP::FNoise;
    using WLGFoleyDSP::Rate;
    constexpr float Tau=2.f*WLGFoleyDSP::Pi;
    constexpr int Length=23*Rate;

    inline float Gate(float T,float Start,float End,float Attack,float Release)
    {
        return Ease((T-Start)/Attack)*Ease((End-T)/Release);
    }

    struct FVoice
    {
        // Breath groups follow the timing of Juice's gestures. Preserve his
        // low nasal resonance while raising the pitch and opening the jaw.
        struct FCall { int Start,End; float Pitch,Finish,Stress,Jaw; };
        static constexpr FCall Groups[]={
            {5350,5510,125,155,.78f,.36f}, {5520,5780,155,183,1.f,.68f}, {5795,6400,173,113,1.18f,.91f},
            {8150,8350,122,136,.87f,.54f}, {8370,8820,138,180,1.11f,.86f},
            {8950,9170,149,175,.72f,.57f}, {9170,9700,188,119,1.09f,.95f},
            {9880,10110,121,129,.83f,.68f}, {10160,10380,131,152,.72f,.33f},
            {10410,10660,143,156,.85f,.79f}, {10660,11080,156,131,1.1f,.97f},
            {11120,11550,140,109,.84f,.46f},
            {11850,12090,119,139,.8f,.41f}, {12090,12380,132,165,1.f,.95f},
            {12400,12610,152,138,.84f,.42f}, {12650,12950,169,180,1.1f,1.f},
            {12950,13145,161,167,.85f,.57f}, {13150,13570,183,111,1.2f,.96f}
        };
        FBand Nose, Mouth, Throat, Breath;
        FNoise Air{0x371b5afc};
        int Group=0;
        float Phase=0.f, Drift=0.f, Hz=0.f;
        FVoice() { Nose.Tune(255.f,115.f); Breath.Tune(2280.f,950.f); }

        float Shout(int I)
        {
            constexpr int N=sizeof(Groups)/sizeof(FCall);
            const float Ms=float(I)/(Rate/1000);
            while (Group<N && Ms>=Groups[Group].End) ++Group;
            if (Group==N || Ms<Groups[Group].Start) return 0.f;
            const auto& G=Groups[Group];
            const float U=(Ms-G.Start)/(G.End-G.Start);
            const float Shape=Gate(U,0.f,1.f,.12f,.29f);
            const float Jaw=Gate(U,.05f,1.f,.34f,.45f);
            const float Open=G.Jaw*(.15f+.85f*Jaw);
            if (!(I%48))
            {
                Hz=G.Pitch+11.f*Jaw+(G.Finish-G.Pitch)*Ease(U)+1.8f*std::sin(10.f*U);
                Mouth.Tune(318.f+382.f*Open,94.f+46.f*Open);
                Throat.Tune(935.f+442.f*Open,186.f);
            }
            Phase+=(Hz+Drift)/Rate;
            if (Phase>=1.f) { Phase-=1.f; Drift=3.9f*Air.Next(); }
            const float X=std::min(1.f,1.52f*Phase);
            const float Glottis=10.4f*X*(1.f-X)*(1.f-2.f*X);
            const float Wind=Breath.Filter(Air.Next());
            const float Source=Glottis+.099f*Wind;
            const float Tone=.31f*Glottis+(1.f-.65f*Open)*Nose.Filter(Source)
                +(.33f+2.06f*Open)*Mouth.Filter(Source)+2.1f*Open*Throat.Filter(Source);
            return .68f*G.Stress*Shape*((.69f+.31f*Jaw)*Tone+(.11f+.64f*Ease((.23f-U)*7.f))*Wind);
        }
    };

    // The two fruit impacts have separate pressure pulses and overlapping
    // sprays. Several dozen tiny air cavities chirp as their radii shrink.
    struct FSplash
    {
        FNoise Drops{0x1b47ef8u};
        float Next=0.f, Phase=0.f, Pitch=0.f, Wet=0.f, Radius=0.f;
        float Sample(float D,float Speed,float Low,float Mid,float Hiss)
        {
            if (D<0.f || D>=1.67f) return 0.f;
            const float Kick=std::sin(Speed*(Tau*62.f*D+17.f*(1.f-std::exp(-47.f*D))));
            const float Thud=(2.65f*Kick+4.4f*Low+2.35f*Mid)*std::exp(-12.f*D);
            const float Peel=(1.68f*Hiss+1.7f*Mid)*std::exp(-48.f*D);
            if (D>=Next)
            {
                Pitch=Speed*(610.f+453.f*Drops.Next());
                Phase=0.f;
                Radius=.28f+.24f*Drops.Next();
                Wet=0.f;
                Next=D+.017f+.011f*Drops.Next()+.037f*D;
            }
            Wet+=.049f*(1.f-Wet);
            Radius*=.9966f;
            Pitch*=1.00061f;
            Phase+=std::min(5100.f,Pitch)/Rate;
            if (Phase>1.f) Phase-=1.f;
            const float Plop=Wet*Radius*(1.9f*std::sin(Tau*Phase)+1.2f*Hiss);
            const float Spray=(1.5f*Mid+.82f*Hiss+1.1f*Low)*std::exp(-2.87f*D);
            return Gate(D,0.f,1.67f,.002f,.52f)*(Thud+Peel+Spray+Plop);
        }
    };

    // External takes start on the grille cue. Convert mono 48 kHz pairs
    // to the existing renderer's 24 kHz clock, including after a dialogue seek.
    struct FTake
    {
        const int16* Data=nullptr;
        int Count=0;
        float At(int I) const
        {
            return 2*I+1<Count ? (float(Data[2*I])+Data[2*I+1])/65536.f : 0.f;
        }
    };
    struct FRenderer
    {
        FVoice Voice;
        bool Recorded=false;
        FTake Alarm,Guards;
        FSplash First,Second;
        FNoise Noise{0x3371ac1u};
        FBand Low,Wood,Mid,High;
        float Rotor=0.f;
        int Cursor=0;
        FRenderer()
        {
            Low.Tune(117.f,137.f); Wood.Tune(299.f,250.f);
            Mid.Tune(899.f,801.f); High.Tune(3150.f,2340.f);
            Second.Drops.State=0x613712u;
        }

        float Siren(float T)
        {
            if (T>=16.50f) return 0.f;
            // Each 0.78 s sweep follows one rotation of the red beacon.
            const float Sweep=.5f-.5f*std::cos(Tau*T/1.56f);
            const float Hz=(415.f+293.f*Sweep)*(.43f+.57f*Ease(T/.62f))*(1.f-.34f*Ease((T-15.31f)/1.19f));
            Rotor+=Hz/Rate;
            if (Rotor>=1.f) Rotor-=1.f;
            const float A=Rotor*Tau;
            const float Beam=.73f-.27f*std::cos(Tau*T/.78f);
            const float Horn=std::sin(A)+.29f*std::sin(A*2.f)+.115f*std::sin(A*3.f);
            return .31f*Gate(T,0.f,16.50f,.53f,2.52f)*Beam*Horn;
        }

        static float Running(float T,float Start,float End,float Pace,float LowEnd,float Grain)
        {
            if (T<Start || T>=End) return 0.f;
            const float Step=(T-Start)*Pace;
            const float D=(Step-int(Step))/Pace;
            const float Weight=(int(Step)%2 ? .77f : 1.f)*Ease((End-T)*3.5f);
            const float Heel=(1.65f*LowEnd+1.23f*std::sin(555.f*D))*std::exp(-33.f*D);
            const float Scuff=.53f*Grain*(std::exp(-25.f*D)+.78f*std::exp(-35.f*std::abs(D-.095f)));
            return Weight*Ease(D*149.f)*(Heel+Scuff);
        }

        static float Spell(float D,float NoiseBand)
        {
            if (D<0.f || D>=1.14f) return 0.f;
            const float Sweep=Tau*D*(361.f+587.f*D+125.f*D*D);
            const float Flare=std::sin(Sweep)+.47f*std::sin(1.82f*Sweep);
            const float Trail=(1.f+.42f*std::sin(74.f*D))*NoiseBand;
            return Gate(D,0.f,1.14f,.062f,.68f)*(.23f*Flare+.46f*Trail);
        }

        static float Fall(float D,float Shift,float Air)
        {
            if (D<0.f || D>=1.60f) return 0.f;
            const float Phase=Tau*D*(1340.f-159.f*D-58.f*D*D)*Shift;
            return Gate(D,0.f,1.6f,1.22f,.054f)*(.167f*std::sin(Phase)+.62f*Air);
        }

        static float Clunk(float D,float Tone,float Tap)
        {
            if (D<0.f || D>.55f) return 0.f;
            return Ease(D*660.f)*std::exp(-15.f*D)*(1.2f*std::sin(Tau*Tone*D)
                +.61f*std::sin(2.84f*Tau*Tone*D)+1.5f*Tap);
        }

        float At(int I)
        {
            const float T=float(I)/Rate;
            const float N=Noise.Next();
            const float L=Low.Filter(N), W=Wood.Filter(N), M=Mid.Filter(N), H=High.Filter(N);
            const float Duck=1.f-.79f*(Gate(T,5.08f,6.70f,.25f,.31f)+Gate(T,7.99f,13.88f,.16f,.31f));
            const float Patrol=Guards.Data ? Guards.At(I) : .62f*Running(T,1.25f,9.40f,3.8f,L+.57f*W,M+.57f*H)
                +.54f*Running(T,1.41f,9.40f,3.53f,L+.62f*W,M+.61f*H);
            const float Steps=Patrol
                +.76f*Running(T,3.20f,5.3f,4.14f,L+.61f*W,M+.60f*H)
                +.91f*Running(T,6.90f,11.82f,3.88f,L+.76f*W,M+.56f*H);
            const float Boards=Gate(T,6.15f,7.87f,.67f,.28f)*(.55f*W+.28f*M+.21f*H)
                +Clunk(T-7.87f,129.f,W+M)+.74f*Clunk(T-7.96f,183.f,W)+.55f*Clunk(T-8.06f,154.f,M);
            const float Flare=Spell(T-5.78f,H+M)+Spell(T-12.65f,H+M);
            const float Falling=Fall(T-13.24f,.94f,M)+Fall(T-13.63f,1.11f,H);
            const float Splash=First.Sample(T-14.84f,.94f,L,M,H)+Second.Sample(T-15.23f,1.12f,L,M,H);

            // The runners resonate at lift-off. Wind rush changes to the
            // much softer wind in the trees after the sled hits the snowbank.
            const float Launch=Gate(T,16.05f,17.92f,.35f,1.37f);
            const float Flight=Gate(T,16.05f,21.03f,1.33f,.146f);
            const float Lift=Launch*(Spell(T-16.05f,M)+1.7f*W+.63f*H);
            const float Gust=.69f+.19f*std::sin(5.f*T)+.12f*std::sin(11.f*T);
            const float Wind=(Flight*(1.f+Ease((T-19.83f)*.96f))+.38f*Ease((T-21.28f)*.86f))
                *Gust*(2.5f*L+1.1f*W+.67f*M+.29f*H);
            const float Landing=2.3f*Clunk(T-20.95f,75.f,1.4f*L+.6f*W)+Clunk(T-21.14f,123.f,W)
                +Gate(T,20.95f,22.07f,.02f,1.03f)*(1.77f*W+1.14f*M+.92f*H);
            return (Recorded ? 0.f : Voice.Shout(I))+Duck*((Alarm.Data ? Alarm.At(I) : Siren(T))+.87f*Steps+.78f*Boards+Falling)+(.48f+.52f*Duck)*Flare
                +.89f*Splash+.76f*Lift+.73f*Wind+Landing;
        }

        void Render(int16* Out,int Count)
        {
            for (int I=0;I<Count;++I,++Cursor)
                Out[I]=WLGFoleyDSP::Sample(At(Cursor)*Ease(float(Length-1-Cursor)/9500.f));
        }
    };
}

// Keep at most a fraction of a second of lead. Never render 23 seconds in
// one game tick, even for an editor seek or a paused scene resuming late.
class FWLGRaidAudio
{
    WLGRaidDSP::FRenderer Mix;
    TWeakObjectPtr<USoundWaveProcedural> Wave;
    TWeakObjectPtr<UAudioComponent> Source;
    TArray<int16> PCM;
    int Previous=-1;

public:
    void Reset()
    {
        if (auto* C=Source.Get()) C->Stop();
        Source.Reset();
        Wave.Reset();
        Mix=WLGRaidDSP::FRenderer{};
        Previous=-1;
    }

    void Tick(UWorld* W,double Time,bool HasVoices=false,WLGRaidDSP::FTake Alarm={},WLGRaidDSP::FTake Guards={})
    {
        constexpr int Hz=WLGRaidDSP::Rate, EndSample=WLGRaidDSP::Length;
        if (!W || W->bIsTearingDown || !W->bAllowAudioPlayback || !(Time>=0. && Time<23.))
        {
            if (Previous>=0) Reset();
            return;
        }
        constexpr int Lead=Hz/4;
        const int Now=int(Time*Hz);
        if (Now<Previous || Now>Mix.Cursor+Lead) Reset();
        const bool Start=Previous<0;
        Previous=Now;
        if (Start)
        {
            Mix.Cursor=Now;
            Mix.Recorded=HasVoices;
            Mix.Alarm=Alarm;
            Mix.Guards=Guards;
            auto* NewWave=NewObject<USoundWaveProcedural>(GetTransientPackageAsObject(),NAME_None,RF_Transient);
            NewWave->SetSampleRate(Hz);
            NewWave->NumChannels=1;
            NewWave->bLooping=false;
            NewWave->Duration=float(EndSample-Now)/Hz;
            Wave=NewWave;
        }
        auto* Stream=Wave.Get();
        if (!Stream || (!Start && !Source.IsValid())) return;
        const int Count=std::min(EndSample,Now+Lead)-Mix.Cursor;
        if (Count<=0 || (Count<Hz/32 && Now+Lead<EndSample)) return;
        PCM.SetNumUninitialized(Count);
        Mix.Render(PCM.GetData(),Count);
        Stream->QueueAudio(reinterpret_cast<const uint8*>(PCM.GetData()),Count*int(sizeof(int16)));
        if (Start)
        {
            if (auto* C=UGameplayStatics::SpawnSound2D(W,Stream,1.f,1.f,0.f,nullptr,false,true))
            {
                C->StopDelayed(Stream->Duration+.06f);
                WLGSoundMix::Track(C,WLGSoundMix::Effects);
                Source=C;
            }
        }
    }
};
