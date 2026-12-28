#pragma once
#include "Components/AudioComponent.h"

// Keep a clip's authored gain separate from the player's volume controls.
namespace WLGSoundMix
{
    enum EBus { Effects, Voice, Music };
    struct FClip { TWeakObjectPtr<UAudioComponent> Source; EBus Bus; float Gain; };
    inline TArray<FClip> Live;
    inline float Levels[]={1.f,1.f,1.f};

    inline void Track(UAudioComponent* C, EBus Bus, float Gain=1.f)
    {
        if (!C) return;
        Live.RemoveAllSwap([](const FClip& Item){return !Item.Source.IsValid();});
        Live.Add(FClip{C,Bus,Gain});
        C->SetVolumeMultiplier(Gain*Levels[Bus]);
    }

    inline void Set(float Fx,float Speech,float Song)
    {
        Levels[Effects]=Fx; Levels[Voice]=Speech; Levels[Music]=Song;
        for (const FClip& Item:Live)
            if (auto* C=Item.Source.Get()) C->SetVolumeMultiplier(Item.Gain*Levels[Item.Bus]);
    }
}
