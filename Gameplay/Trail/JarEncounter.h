#pragma once

#include <cmath>
#include <vector>

namespace WLG {

// One instance per fork in the trail. Consume each returned list in order.
class JarEncounter {
public:
    enum class Target { Miss, Friendly, Spammer, Prankster };
    enum class Stage {
        Waiting, HuntSpammer, CatchSpammer, HuntPrankster, CatchPrankster,
        Appeal, Inspecting, Releasing, Done
    };
    enum class Action {
        FlipSign, StealPeg, SnagInBranches, CatchInNet, StartLid,
        PassNeck, Arrive, StoreSpammer, ShowAd, ShowApology, Inspect,
        ReturnPeg, ScoutAhead, CancelEncounter, DropPeg, PixiesRecoverPeg, Continue
    };
    struct Cue {
        Action action;
        Target who = Target::Miss;
        const char* from = nullptr;
        const char* to = nullptr;
    };
    using Cues = std::vector<Cue>;

    static constexpr double Open = 0.51, Through = 0.71, Closed = 1.15;
    static constexpr const char* Glow = "BotRed.FX_Glow";
    static constexpr const char* Mouth = "Jar.FX_Mist";
    static constexpr const char* Inside = "Jar.FX_Captive";
    static constexpr const char* Peg = "Peg.FX_Jaw";
    static constexpr const char* Sleeve = "MittenR.FX_Peg";
    static constexpr const char* Sign = "MillSign.FX_Arrow";

    Stage stage() const { return phase; }
    bool spammerStored() const { return stored; }
    bool hasScout() const { return scout; }
    bool snagged() const { return misses == 2; }

    Cues enter() {
        if (phase != Stage::Waiting) return {};
        phase = Stage::HuntSpammer;
        return {{Action::FlipSign, Target::Spammer, nullptr, Sign},
                {Action::StealPeg, Target::Prankster, Peg, Glow}};
    }

    // Called on a single net swing, not on every overlap from its sweep.
    Cues swing(Target hit, bool onReturn = false) {
        if (phase != Stage::HuntSpammer && phase != Stage::HuntPrankster) return {};
        const bool first = phase == Stage::HuntSpammer;
        const Target wanted = first ? Target::Spammer : Target::Prankster;
        if (hit != Target::Miss && hit != wanted) return {};
        if (!snagged() && (hit == Target::Miss || (first && !onReturn))) {
            if (++misses == 2) return {{Action::SnagInBranches, wanted}};
            return {};
        }
        misses = 0;
        phase = first ? Stage::CatchSpammer : Stage::CatchPrankster;
        elapsed = 0;
        return {{Action::CatchInNet, wanted, Glow, "Net.FX_Catch"},
                {Action::StartLid, wanted}};
    }

    Cues inspectOrRelease() {
        if (phase == Stage::Appeal) {
            phase = Stage::Inspecting;
            return {{Action::Inspect, Target::Prankster, nullptr, "Jar.FX_Note"}};
        }
        if (phase != Stage::Inspecting) return {};
        phase = Stage::Releasing;
        elapsed = 0;
        return {{Action::StartLid, Target::Prankster}};
    }

    // A_Jar plays forward even for release. Only the flight reverses.
    double flightFraction() const {
        if (elapsed <= Open) return 0;
        if (elapsed >= Through) return 1;
        return (elapsed - Open) / (Through - Open);
    }

    Cues tick(double seconds) {
        const bool first = phase == Stage::CatchSpammer;
        const bool release = phase == Stage::Releasing;
        if ((!first && !release && phase != Stage::CatchPrankster) ||
            !(seconds > 0) || !std::isfinite(seconds)) return {};

        const Target who = first ? Target::Spammer : Target::Prankster;
        const double previous = elapsed;
        elapsed += seconds;
        // DeltaSeconds often comes from a float (e.g. 1.15f is just under Closed).
        for (const double mark : {Open, Through, Closed})
            if (elapsed < mark && mark - elapsed < 1e-7) elapsed = mark;
        Cues out;
        if (previous < Open && elapsed >= Open)
            out.push_back({Action::PassNeck, who, release ? Inside : Mouth, release ? Mouth : Inside});
        if (previous < Through && elapsed >= Through) {
            out.push_back({Action::Arrive, who, Glow, release ? Mouth : Inside});
            if (release) {
                scout = true;
                out.push_back({Action::ReturnPeg, who, Peg, Sleeve});
                out.push_back({Action::ScoutAhead, who});
            }
        }
        if (elapsed < Closed) return out;

        if (first) {
            stored = true;
            phase = Stage::HuntPrankster;
            out.push_back({Action::StoreSpammer, who});
            out.push_back({Action::ShowAd, who, "BotRed.FX_Flyer", "Jar.FX_Note"});
        } else if (release) {
            phase = Stage::Done;
            out.push_back({Action::Continue});
        } else {
            phase = Stage::Appeal;
            out.push_back({Action::ShowApology, who, nullptr, "Jar.FX_Note"});
        }
        return out;
    }

    // A player who crossed the exit can always proceed, even mid-animation.
    Cues passSign() {
        if (phase == Stage::Done) return {};
        if (phase == Stage::Releasing) return tick(Closed);
        const bool stolen = phase != Stage::Waiting;
        phase = Stage::Done;
        misses = 0;
        if (!stolen) return {{Action::Continue}};
        return {{Action::CancelEncounter},
                {Action::DropPeg, Target::Prankster, Peg, Sign},
                {Action::PixiesRecoverPeg, Target::Friendly, Peg, Sleeve},
                {Action::Continue}};
    }

private:
    Stage phase = Stage::Waiting;
    int misses = 0;
    double elapsed = 0;
    bool stored = false, scout = false;
};

} // namespace WLG
