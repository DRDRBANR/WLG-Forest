#pragma once

// Ownership comes from the story. Equipment and the temporary two-hand
// interaction deliberately never edit the pickup flags.
struct FWLGFieldKit
{
    struct FInput
    {
        bool Net = false, Radio = false, Stow = false, Bag = false;
        bool Swing = false, Inspect = false, Decide = false;
        double Mouse = 0.;
        bool Jar = false, CanJar = false;
    };
    enum class EChoice { None, Jar, Free };
    bool HasNet = false, HasRadio = false, Net = false, Radio = false;
    bool Lowered = false; // Briefly lower the hands without changing the player's selection.
    bool Open = false, Pending = false, Stroke = false;
    bool Inspect = false, Attempted = false, Red = false;
    bool HandledRed = false, BlockSwing = false;
    bool JarOut = false, ShakeQueued = false;
    double JarLift = 0., ShakePhase = 1.;
    double Toast = 0., AutoRadio = 0., AutoNet = 0., Swing = 1.;
    double Age = 0., Resolve = 0., Hold = 0., Drag = 0., Miss = 0.;
    int Target = -1, Successes = 0, Stored = 0, Reds = 0;
    EChoice Choice = EChoice::None;

    bool Busy() const { return Target>=0; }
    bool Deciding() const { return Busy() && Age>.74 && Choice==EChoice::None; }
    bool CanStore() const { return Red || Stored>0; }
    bool Labelling() const { return Stored==0 && Red && Choice==EChoice::Jar; }
    double EndTime() const { return Labelling() ? 4.72 : .94; }
    bool Done() const { return Busy() && Resolve>=EndTime(); }
    double Sticker() const { return Stored ? 1. : Labelling() ? Ease((Resolve-1.10)/.51) : 0.; }
    double Ink() const { return Stored ? 1. : Labelling() ? Limit((Resolve-1.88)/1.62) : 0.; }
    static double Limit(double X) { return X<0. ? 0. : X>1. ? 1. : X; }
    static double Ease(double X) { X=Limit(X); return X*X*(3.-2.*X); }
    bool Window() const { return !Busy() && !Attempted && Swing>=.16 && Swing<=.42; }
    bool ShowJar() const { return JarOut && HasNet && !Lowered && !Busy(); }
    bool ShowRadio() const { return !JarOut && !Lowered && HasRadio && (Radio || AutoRadio>0. || Inspect) && !Busy(); }
    bool ShowNet() const { return !JarOut && !Lowered && HasNet && (Net || AutoNet>0. || Pending || Swing<.75) && !Busy(); }
    // Wait for the outgoing tool to clear the fingers. A fresh press
    // triggers one shake or queues one during motion.
    void MoveJar(double D,bool HandsFree)
    {
        if (ShowJar() && HandsFree)
        {
            JarLift=Limit(JarLift+D/.42);
            if (JarLift>=1. && ShakeQueued && ShakePhase>=1.)
            {
                ShakeQueued=false;
                ShakePhase=0.;
            }
        }
        else JarLift=Limit(JarLift-D/.29);
        ShakePhase=JarLift>0. ? Limit(ShakePhase+D/.64) : 1.;
    }

    void PutJarAway(bool Immediate=false)
    {
        JarOut=ShakeQueued=false;
        if (Immediate) { JarLift=0.; ShakePhase=1.; }
    }

    double Chance(bool IsRed) const
    {
        constexpr double Rates[] = {1.,.66,.42,.22,.1};
        return IsRed ? 1. : Successes<5 ? Rates[Successes] : 0.;
    }

    bool Catch(int Index, bool IsRed, double Roll)
    {
        // The first prisoner names the jar. Releasing him leaves it unmarked.
        if (Index<0 || !Window() || (!HandledRed && !IsRed)) return false;
        Attempted = true;
        if (!IsRed && Roll>=Chance(false)) { Miss = 1.35; return false; }
        if (!IsRed) ++Successes;
        Target = Index;
        Red = IsRed;
        HandledRed |= IsRed;
        Choice = EChoice::None;
        Age = Resolve = Drag = Hold = Miss = Toast = 0.;
        Open = Pending = false;
        return true;
    }

    void Finish(bool Commit)
    {
        if (Done() && Commit && Choice==EChoice::Jar)
        {
            ++Stored;
            if (Red) ++Reds;
            Toast = 2.4;
        }
        Target = -1;
        Swing = 1.;
        Age = Resolve = Hold = Drag = 0.;
        Choice = EChoice::None;
    }

    void Tick(double Dt, bool OwnNet, bool OwnRadio, bool Control, const FInput& Keys)
    {
        const double D = Dt<.1 ? Dt : .1;
        auto Decay = [D](double& T) { T = T>D ? T-D : 0.; };
        Stroke = false;
        Decay(Toast);
        Decay(Miss);
        Decay(AutoNet);
        Decay(AutoRadio);
        if (OwnRadio && !HasRadio) { AutoRadio=1.65; Toast=2.8; }
        if (OwnNet && !HasNet) { AutoNet=1.9; Toast=4.; }
        HasRadio=OwnRadio;
        HasNet=OwnNet;
        if (!OwnRadio) Radio=false;
        if (!OwnNet) Net=false;
        if (Lowered) Control=false;
        if (!Control) Open=Pending=false;
        if (!Control || !Keys.CanJar || !OwnNet || Busy()) PutJarAway(true);
        if (Busy())
        {
            Age+=D;
            if (Choice!=EChoice::None) Resolve+=D;
            else if (Control && Deciding() && Keys.Decide)
            {
                Hold+=D;
                Drag+=Keys.Mouse;
                if (Hold>=.14 && ((Drag<=-46. && CanStore()) || Drag>=46.))
                    Choice=Drag<0. ? EChoice::Jar : EChoice::Free;
            }
            else Hold=Drag=0.;
            return;
        }
        Swing+=D;
        Inspect = HasRadio && Control && Keys.Inspect;
        if (Control && (OwnNet || OwnRadio))
        {
            if (Keys.Bag) { Open=!Open; Toast=0.; }
            if (Keys.Stow)
            {
                PutJarAway();
                Net=Radio=Inspect=Pending=false;
                AutoNet=AutoRadio=0.;
                Toast=2.;
            }
            else
            {
                if (Keys.Net && HasNet)
                {
                    const bool Equip=JarOut || !ShowNet();
                    PutJarAway();
                    Net=Equip;
                    Pending=false;
                    AutoNet=0.;
                    Toast=2.;
                }
                if (Keys.Radio && HasRadio)
                {
                    const bool Equip=JarOut || !(Radio || AutoRadio>0.);
                    PutJarAway();
                    Radio=Equip;
                    AutoRadio=0.;
                    Toast=2.;
                }
                if (Keys.Swing && !BlockSwing && OwnNet && Swing>=.75 && !Pending)
                {
                    PutJarAway();
                    Pending=true;
                    Open=false;
                }
                else if (Keys.Jar && Keys.CanJar && HasNet && !Keys.Net && !Keys.Radio &&
                         !Keys.Bag && !Keys.Swing && !Pending && Swing>=.75)
                {
                    Net=Radio=Inspect=Open=false;
                    AutoNet=AutoRadio=0.;
                    JarOut=ShakeQueued=true;
                    Toast=2.;
                }
            }
        }
    }

    void StartStroke(bool Ready)
    {
        if (!Pending || !Ready || Busy()) return;
        Stroke=true;
        Pending=Attempted=false;
        Swing=0.;
    }
};
