#include "JarEncounter.h"

#include <cassert>
#include <cstdio>
#include <initializer_list>
#include <limits>
#include <string_view>

using Jar = WLG::JarEncounter;
using A = Jar::Action;
using T = Jar::Target;
using S = Jar::Stage;

static void expect(const Jar::Cues& cues, std::initializer_list<A> actions) {
    assert(cues.size() == actions.size());
    auto it = cues.begin();
    for (const auto action : actions) assert((it++)->action == action);
}

static void fullEncounter() {
    Jar jar;
    expect(jar.enter(), {A::FlipSign, A::StealPeg});
    expect(jar.enter(), {});
    expect(jar.swing(T::Friendly), {});
    expect(jar.swing(T::Prankster), {});
    expect(jar.swing(T::Spammer), {}); // outbound
    assert(!jar.snagged());
    expect(jar.swing(T::Miss), {A::SnagInBranches});
    expect(jar.swing(T::Friendly), {});
    assert(jar.snagged());
    auto caught = jar.swing(T::Miss);
    expect(caught, {A::CatchInNet, A::StartLid});
    assert(caught.front().who == T::Spammer);
    assert(std::string_view(caught.front().to) == "Net.FX_Catch");
    expect(jar.swing(T::Spammer, true), {});
    expect(jar.tick(-1), {});
    expect(jar.tick(std::numeric_limits<double>::quiet_NaN()), {});
    expect(jar.tick(0.50), {});
    auto neck = jar.tick(0.01);
    expect(neck, {A::PassNeck});
    assert(neck.front().from == Jar::Mouth && neck.front().to == Jar::Inside);
    expect(jar.tick(0.10), {});
    assert(std::abs(jar.flightFraction() - .5) < 1e-6);
    expect(jar.tick(0.10), {A::Arrive});
    expect(jar.tick(0.44), {A::StoreSpammer, A::ShowAd});
    assert(jar.spammerStored() && !jar.snagged());
    expect(jar.tick(1.0), {});
    expect(jar.inspectOrRelease(), {});
    expect(jar.swing(T::Miss), {});
    expect(jar.swing(T::Miss), {A::SnagInBranches});
    expect(jar.swing(T::Prankster), {A::CatchInNet, A::StartLid});
    expect(jar.tick(4.0), {A::PassNeck, A::Arrive, A::ShowApology});
    expect(jar.tick(4.0), {});
    expect(jar.inspectOrRelease(), {A::Inspect});
    assert(!jar.hasScout());
    expect(jar.inspectOrRelease(), {A::StartLid});
    expect(jar.inspectOrRelease(), {});
    auto release = jar.tick(0.51f);
    expect(release, {A::PassNeck});
    assert(release.front().from == Jar::Inside && release.front().to == Jar::Mouth);
    expect(jar.tick(0.20f), {A::Arrive, A::ReturnPeg, A::ScoutAhead});
    expect(jar.tick(0.44f), {A::Continue});
    assert(jar.hasScout() && jar.spammerStored() && jar.stage() == S::Done);
    expect(jar.passSign(), {});
    expect(jar.tick(1), {});
}

static void exitAtEveryStage() {
    Jar jar;
    auto skip = [](Jar copy) {
        const bool stored = copy.spammerStored();
        if (copy.stage() == S::Waiting || copy.hasScout())
            expect(copy.passSign(), {A::Continue});
        else if (copy.stage() == S::Releasing)
            expect(copy.passSign(), {A::PassNeck, A::Arrive, A::ReturnPeg, A::ScoutAhead, A::Continue});
        else
            expect(copy.passSign(), {A::CancelEncounter, A::DropPeg, A::PixiesRecoverPeg, A::Continue});
        assert(copy.stage() == S::Done && copy.spammerStored() == stored);
        expect(copy.enter(), {});
        expect(copy.tick(8), {});
        expect(copy.inspectOrRelease(), {});
        expect(copy.swing(T::Prankster), {});
        expect(copy.passSign(), {});
    };
    skip(jar);
    jar.enter();
    skip(jar);
    jar.swing(T::Spammer, true);
    skip(jar);
    expect(jar.tick(1.15f), {A::PassNeck, A::Arrive, A::StoreSpammer, A::ShowAd});
    skip(jar);
    jar.swing(T::Prankster);
    jar.tick(.60);
    skip(jar);
    jar.tick(.55);
    skip(jar);
    jar.inspectOrRelease();
    skip(jar);
    jar.inspectOrRelease();
    skip(jar);
    jar.tick(.72);
    skip(jar);
}

int main() {
    fullEncounter();
    exitAtEveryStage();
    std::puts("JarEncounter tests passed");
}
