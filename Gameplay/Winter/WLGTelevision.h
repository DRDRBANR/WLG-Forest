#pragma once

#include "CoreMinimal.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Misc/Compression.h"
#include "RHITypes.h"
#include "UObject/StrongObjectPtr.h"
#include "WLGFireFilm.h"

// One screen attached to the transient loft actor. Build once after Room(),
// Tick with game delta before any twig early-out, Reset before destroying Set.
class FWLGTelevision
{
    static constexpr int32 Area = WLGFireFilm::Width * WLGFireFilm::Height;
    static constexpr int32 Colors = UE_ARRAY_COUNT(WLGFireFilm::Palette);
    static constexpr int32 Glints = 32;
    static constexpr double PixelCm = 216. / WLGFireFilm::Width;
    static_assert(WLGFireFilm::Width * 9 == WLGFireFilm::Height * 16);
    // Plan (h=392,v=26.1,z=135). +v points into the room, i.e. local -Y.
    static FVector Centre() { return FVector(173.,423.9,135.); }

    struct FUpload
    {
        FUpdateTextureRegion2D Region{0,0,0,0,WLGFireFilm::Width,WLGFireFilm::Height};
        TArray<FColor> Pixels;

        FUpload() { Pixels.SetNumUninitialized(Area); }
    };

    TSharedPtr<FUpload,ESPMode::ThreadSafe> Buffer;
    TWeakObjectPtr<UStaticMeshComponent> Screen;
    TStrongObjectPtr<UTexture2D> Video;
    TArray<uint8> Reel;
    TArray<FColor> Glass;
    double Clock = 0.;
    int32 LastFrame = INDEX_NONE;

    bool Decode()
    {
        using namespace WLGFireFilm;
        TArray<uint8> Compressed;
        FString Root=FPaths::ConvertRelativePathToFull(FPaths::ProjectDir());
        FPaths::NormalizeDirectoryName(Root);
        for (int I=0; I<6; ++I)
        {
            const FString Path=Root/TEXT("Design/Exports/LS_Apartment/Art/Fireplace.zlib");
            if (FPaths::FileExists(Path))
            {
                if (!FFileHelper::LoadFileToArray(Compressed,*Path)) return false;
                break;
            }
            Root=FPaths::GetPath(Root);
        }
        if (Compressed.Num()!=PacketBytes) return false;
        Reel.SetNumUninitialized(Area*Count);
        if (!FCompression::UncompressMemory(NAME_Zlib,Reel.GetData(),Reel.Num(),Compressed.GetData(),PacketBytes))
            return false;
        // Delta coding modulo 256. Once unpacked, a dropped frame costs no catch-up.
        uint8* Data = Reel.GetData();
        for (int32 I=Area; I<Reel.Num(); ++I)
            Data[I] = uint8(Data[I] + Data[I-Area]);
        for (uint8 Index : Reel)
            if (Index >= Colors) return false;

        // Film colours are sRGB, with a cool lift on the glass. Leave the hot
        // centre of a flame almost untouched while dark areas reflect the room.
        Glass.SetNumUninitialized(Colors*Glints);
        for (int32 G=0; G<Glints; ++G)
            for (int32 I=0; I<Colors; ++I)
            {
                const auto& P = Palette[I];
                auto Lift = [G](int32 C, int32 Gain)
                {
                    return uint8(C + ((255-C)*Gain*G)/(255*(Glints-1)));
                };
                Glass[G*Colors+I] = FColor(Lift(P[0],26),Lift(P[1],43),Lift(P[2],65),255);
            }
        return true;
    }

    void Paint(int32 Frame, const FVector& Eye)
    {
        using namespace WLGFireFilm;
        if (!Buffer.IsValid() || !Buffer.IsUnique())
            Buffer = MakeShared<FUpload,ESPMode::ThreadSafe>();
        const uint8* Image = Reel.GetData()+Area*Frame;
        FColor* Out = Buffer->Pixels.GetData();
        const FVector View = Eye-Centre();
        const double Depth = FMath::Max(1.,-View.Y);
        const double Side = FMath::Clamp(View.X/Depth,-3.,3.);
        const double Grazing = 1.-Depth/FMath::Max(Depth,View.Size());
        // Mirror the eye in the TV. Continue the ray from each pixel to the
        // window wall at X=565. Both projected panes slide with the camera.
        struct FColumn { float Haze, Pane, Mid, Half; };
        FColumn Columns[Width];
        for (int32 X=0; X<Width; ++X)
        {
            const double U = (X+.5)/Width;
            const double LocalX = Centre().X + (0.5-U)*216.;
            const double D = U-.18+.32*Side;
            FColumn& C = Columns[X];
            C = {float(2.+12.*Grazing+4./(1.+90.*D*D)),0.f,0.f,0.f};
            if (LocalX-Eye.X <= .01) continue;
            const double T = (565.-LocalX)/(LocalX-Eye.X);
            const double V = 26.1 + Depth*T;
            if (V<82. || V>562.) continue;
            const double Start = V<342.5 ? 89. : 352.;
            const double Span = V<342.5 ? 244. : 203.;
            const double Bar = FMath::Frac(FMath::Max(0.,(V-Start)*4./Span));
            const double Edge = FMath::Min(V-Start,Start+Span-V);
            C.Pane = float(15.*FMath::SmoothStep(-6.,9.,Edge)*
                           (.43+.57*FMath::SmoothStep(.01,.17,FMath::Min(Bar,1.-Bar))));
            C.Mid = float((152.+T*Eye.Z)/(1.+T));
            C.Half = float(64./(1.+T));
        }
        for (int32 Y=0; Y<Height; ++Y)
        {
            const float Z = float(135.+(Height*.5-Y-.5)*PixelCm);
            const float Fade = 1.f-.58f*float(Y)/Height;
            for (int32 X=0; X<Width; ++X)
            {
                const FColumn& C = Columns[X];
                const float Window = C.Pane*FMath::Clamp(.5f+(C.Half-FMath::Abs(Z-C.Mid))*.16f,0.f,1.f);
                const int32 G = FMath::Min(Glints-1,int32(C.Haze*Fade+Window+.5f));
                *Out++ = Glass[G*Colors + *Image++];
            }
        }
        LastFrame = Frame;
    }

public:
    bool Build(AActor* Owner)
    {
        Reset();
        if (!IsValid(Owner) || !Owner->GetRootComponent()) return false;
        auto* Plane = LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Plane.Plane"));
        auto* Material = LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Engine/EngineMaterials/Widget3DPassThrough_Opaque_OneSided.Widget3DPassThrough_Opaque_OneSided"));
        if (!Plane || !Material || !Decode()) { Reset(); return false; }
        Material->EnsureIsComplete();
        Paint(0,{173.,132.,155.});
        const TConstArrayView64<uint8> Pixels(
            reinterpret_cast<const uint8*>(Buffer->Pixels.GetData()),Area*sizeof(FColor));
        Video.Reset(UTexture2D::CreateTransient(WLGFireFilm::Width,WLGFireFilm::Height,
                                              PF_B8G8R8A8,NAME_None,Pixels));
        if (!Video.IsValid()) { Reset(); return false; }
        Video->SRGB = true;
        Video->NeverStream = true;
        Video->Filter = TF_Bilinear;
        Video->AddressX = TA_Clamp;
        Video->AddressY = TA_Clamp;
        Video->UpdateResource();
        auto* Surface = NewObject<UStaticMeshComponent>(Owner,NAME_None,RF_Transient);
        auto* MID = UMaterialInstanceDynamic::Create(Material,Surface);
        if (!MID) { Reset(); return false; }
        MID->SetTextureParameterValue(TEXT("SlateUI"),Video.Get());
        MID->SetVectorParameterValue(TEXT("TintColorAndOpacity"),FLinearColor::White);
        Surface->SetupAttachment(Owner->GetRootComponent());
        Surface->SetMobility(EComponentMobility::Movable);
        Surface->SetCanEverAffectNavigation(false);
        Surface->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Surface->SetGenerateOverlapEvents(false);
        Surface->SetCastShadow(false);
        Surface->SetVisibleInRayTracing(false);
        Surface->SetStaticMesh(Plane);
        Surface->SetMaterial(0,MID);
        const FQuat Rotation = FRotationMatrix::MakeFromXZ(FVector(-1.,0.,0.),FVector(0.,-1.,0.)).ToQuat();
        Surface->SetRelativeTransform(FTransform(Rotation,Centre(),FVector(2.16,1.215,1.)));
        Surface->RegisterComponent();
        Screen = Surface;
        UE_LOG(LogTemp,Display,TEXT("WLG_LOFT television ready %dx%d frames=%d fps=%d"),
               WLGFireFilm::Width,WLGFireFilm::Height,WLGFireFilm::Count,WLGFireFilm::FPS);
        return true;
    }

    void Tick(float Dt)
    {
        using namespace WLGFireFilm;
        auto* Surface = Screen.Get();
        if (!Surface || !Video.IsValid() || !Video->GetResource()) return;
        Clock = FMath::Fmod(Clock + FMath::Max(0.,double(Dt)),double(Count)/FPS);
        const int32 Frame = FMath::Min(Count-1,int32(Clock*FPS));
        if (Frame==LastFrame || !Surface->WasRecentlyRendered(.3f)) return;
        auto* Owner = Surface->GetOwner();
        auto* World = Owner ? Owner->GetWorld() : nullptr;
        auto* PC = World ? World->GetFirstPlayerController() : nullptr;
        if (!PC || !PC->PlayerCameraManager) return;
        const FVector Eye = Owner->GetActorTransform().InverseTransformPosition(PC->PlayerCameraManager->GetCameraLocation());
        if (Eye.Y>=Centre().Y) return;
        Paint(Frame,Eye);
        // Pin both the region and its pixels until the render thread consumes
        // them. Never capture the loft or wait for the GPU during teardown.
        Video->UpdateTextureRegions(0,1,&Buffer->Region,Width*sizeof(FColor),sizeof(FColor),
            reinterpret_cast<uint8*>(Buffer->Pixels.GetData()),
            [Hold=Buffer](uint8*,const FUpdateTextureRegion2D*) { (void)Hold; });
    }

    void Reset()
    {
        if (auto* Surface = Screen.Get()) Surface->DestroyComponent();
        Screen.Reset();
        Video.Reset();
        Buffer.Reset();
        Glass.Empty();
        Reel.Empty();
        Clock = 0.;
        LastFrame = INDEX_NONE;
    }
};
