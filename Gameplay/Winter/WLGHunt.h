#pragma once

// The same rules drive the walk with or without LS_Jaeger. Preview shots
// never call Begin. Each reply needs a fresh call and a visit to its source.
struct FWLGHunt
{
    enum class EStep { Waiting, Approach, Hello, Choose, Here, Mill, Warning, Deal,
                       Instructions, Search, Reversal, Chase, Carry, Safe, Done, Ride,
                       Listen, Follow, Encounter, Gift, Question, Yes, Invite, Lead, Bait, Practice,
                       ReturnView, TurnToRed, FlyIn };
    using S = EStep;
    struct FInput
    {
        bool Cut = false, Crossed = false, AtSled = false;
        bool Watching = false, Moving = false, Landed = false;
        bool Board = false, Stopped = false;
        bool Use = false, First = false, Second = false, Move = false;
        bool ReadPoster = false, CaughtRed = false, CanCall = true;
        int Point = -1;  // A new mouse hover, not a persistent keyboard override.
        int Click = -1;
        bool Advance = false;  // One rising edge. Never a choice or a use press.
    };

    S Step = S::Waiting;
    static constexpr float LookSeconds = 3.5f;
    static constexpr float RevealSeconds = 1.85f;
    static constexpr float ReplyDelay = .85f;
    static constexpr float EncounterSeconds = 4.f;
    static constexpr float ReturnSeconds=.52f, GiftSeconds=1.68f, FlySeconds=.97f;
    float TurnSeconds=1.05f;
    double RedYaw=0.; // Fixed in the world before the camera starts to turn.
    static constexpr int CallCount = 3;
    float Age = 0.f, Watch = 0.f, GlanceAway = 0.f;
    int Asked = 0, Selected = 0, Calls = 0;
    bool Held = true;
    static constexpr float PromptSeconds=1.62f; // VO_16, over the second choice.
    bool PromptDismissed=false;

    bool Dialogue() const
    {
        return Line()>=0 || RedTalk() ||
            (Step==S::Choose && Asked!=0 && Age<PromptSeconds && !PromptDismissed);
    }

    bool Talking() const { return Step >= S::Approach && Step <= S::Instructions; }
    bool RedTalk() const { return Step==S::Question || Step==S::Yes || Step==S::Invite; }
    bool RedVisit() const { return Step==S::TurnToRed || Step==S::FlyIn || RedTalk(); }
    bool Transition() const { return Step==S::ReturnView || Step==S::TurnToRed || Step==S::FlyIn; }
    bool Presenting() const { return Step==S::Gift || Step==S::ReturnView || RedVisit(); }
    bool Calling() const { return Step==S::Search || Step==S::Listen || Step==S::Follow; }
    bool Lesson() const { return Step>=S::Gift && Step<=S::Practice; }
    bool CanCatch() const { return Step==S::Practice || (Step==S::Bait && Age>=.5f); }
    bool Active() const { return Talking() || Transition() || Lesson() || Calling() || Step==S::Encounter || Pursuit() ||
                                 Step==S::Carry || Step==S::Ride; }
    bool Pursuit() const { return Step == S::Chase || Step == S::Reversal; }
    bool Available(int N) const { return (N == 0 || N == 1) && !(Asked & (1 << N)); }
    void To(S Next) { Step = Next; Age = 0.f; }
    void Begin() { if (Step == S::Waiting) To(S::Approach); }
    int Line() const
    {
        switch (Step)
        {
        case S::Hello: return 0;
        case S::Here: return 1;
        case S::Mill: return 2;
        case S::Warning: return 3;
        case S::Deal: return 4;
        case S::Instructions: return 5;
        default: return -1;
        }
    }
    static float Seconds(int N)
    {
        constexpr float Length[] = {3.15f,3.55f,5.9f,5.15f,2.7f,3.65f};
        return N >= 0 && N < 6 ? Length[N] : 0.f;
    }
    void Tick(float Dt, const FInput& Input)
    {
        if (Dt <= 0.f || Step == S::Waiting || Step == S::Done) return;
        Dt = Dt > .15f ? .15f : Dt;
        // The call's first-person lift integrates at most .1 s per frame.
        // Even a long frame or a fast skip must not overlap it with the guest.
        Age += (Step==S::Gift || Transition()) && Dt>.1f ? .1f : Dt;
        const bool Down = Input.Use || Input.First || Input.Second || Input.Move || Input.Click >= 0;
        const bool Press = Down && !Held;
        Held = Down;
        const bool Read = Input.Advance || Age >= Seconds(Line());
        switch (Step)
        {
        case S::Approach:
            // Speak on the cut to the face, or immediately during a walk without cuts.
            if (!Input.Cut || Age >= 2.85f) To(S::Hello);
            break;
        case S::Hello:
            // The sequence keeps its camera. Choices may open on top of it.
            if (Read && (!Input.Cut || Input.Advance)) To(S::Choose);
            break;
        case S::Choose:
            if (Input.Advance) {PromptDismissed=true; break;}
            if (Available(Input.Point)) Selected = Input.Point;
            if (Press)
            {
                if (Input.Move && Available(1-Selected)) Selected = 1-Selected;
                const int N = Input.First ? 0 : Input.Second ? 1 :
                              Input.Use ? Selected : Input.Click;
                if (Available(N))
                {
                    Asked |= 1 << N;
                    Selected = 1-N;
                    To(N == 0 ? S::Here : S::Mill);
                }
            }
            break;
        case S::Here:
        case S::Mill:
            if (Read) To(Asked == 3 ? S::Warning : S::Choose);
            break;
        case S::Warning: if (Read) To(S::Deal); break;
        case S::Deal: if (Read) To(S::Instructions); break;
        case S::Instructions: if (Read) To(S::ReturnView); break;
        case S::ReturnView:
            // A fast conversation can finish before LS_Jaeger releases its lens.
            if (Input.Cut) Age=0.f;
            else if (Age>=ReturnSeconds) To(S::Gift);
            break;
        case S::Gift: if (Age>=GiftSeconds) To(S::TurnToRed); break;
        case S::TurnToRed: if (Age>=TurnSeconds) To(S::FlyIn); break;
        case S::FlyIn: if (Age>=FlySeconds) To(S::Question); break;
        case S::Question: if (Input.Advance || Age>=3.05f) To(S::Yes); break;
        case S::Yes: if (Input.Advance || Age>=1.28f) To(S::Invite); break;
        case S::Invite: if (Input.Advance || Age>=5.1f) To(S::Lead); break;
        case S::Lead:
            if (Input.ReadPoster && Age>=.85f) To(S::Bait);
            break;
        case S::Bait:
            if (Input.CaughtRed) To(S::Practice);
            break;
        case S::Practice:
            // No timer starts the hunt. A fresh press after resolving the
            // catch blows the call and counts as the first of three echoes.
            if (Age>=.35f && Press && Input.Use && Input.CanCall) { ++Calls; To(S::Listen); }
            break;
        case S::Search:
            if (Press && Input.Use && Calls<CallCount) { ++Calls; To(S::Listen); }
            break;
        case S::Listen: if (Age>=ReplyDelay) To(S::Follow); break;
        case S::Follow:
            if (Input.Crossed && Age>=.45f)
                To(Calls==CallCount ? S::Encounter : S::Search);
            break;
        case S::Encounter: if (Age>=EncounterSeconds) To(S::Reversal); break;
        case S::Reversal: if (Age >= RevealSeconds) To(S::Chase); break;
        case S::Chase:
            if (Input.AtSled) To(Input.Board ? S::Ride : S::Safe);
            else if (Input.Moving) Watch = GlanceAway = 0.f;
            else if (Input.Watching)
            {
                GlanceAway = 0.f;
                Watch += Dt;
                if (Watch >= LookSeconds) To(S::Carry);
            }
            // Tolerate a bob of the duck or a brief occlusion by a branch.
            else if ((GlanceAway += Dt) > .25f) Watch = 0.f;
            break;
        case S::Carry: if (Input.Landed) To(Input.Board ? S::Ride : S::Safe); break;
        case S::Ride: if (Input.Stopped) To(S::Safe); break;
        case S::Safe: if (Age >= 2.2f) To(S::Done); break;
        default: break;
        }
    }
};

