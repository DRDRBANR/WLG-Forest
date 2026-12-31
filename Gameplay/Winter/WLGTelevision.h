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
#include "Engine/Canvas.h"
#include "HAL/FileManager.h"
#include "MediaPlayer.h"
#include "MediaSoundComponent.h"
#include "MediaTexture.h"
#include "WLGSoundMix.h"
#include "WLGWords.h"
#include "WLGFireFilm.h"
#if PLATFORM_WINDOWS
#include "Windows/WindowsHWrapper.h"
#endif

// One screen attached to the transient loft actor. Build once after Room(),
// Tick with game delta before any twig early-out, Reset before destroying Set.
class FWLGTelevision
{
    static constexpr int32 Area = WLGFireFilm::Width * WLGFireFilm::Height;
    static constexpr int32 Colors = UE_ARRAY_COUNT(WLGFireFilm::Palette);
    static constexpr int32 Glints = 32;
    static constexpr float MovieGain = .38f * .60f;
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

    // Channel -1 is the dark cover glass, 0 is the built-in fireplace.
    // Other channels are user-provided movies. Discover them on the first
    // press of a channel key, never while building the room or in the menu.
    int32 Channel=0;
    bool bFullscreen=false;
    bool bScanned=false;
    bool bPlaying=false;
    float Waiting=0.f;
    float FailureTime=0.f;
    struct FMovieChannel
    {
        FString Source,Title;
        int32 Number=INDEX_NONE;
    };
    TArray<FMovieChannel> Movies;
    TWeakObjectPtr<UMaterialInstanceDynamic> Panel;
    TStrongObjectPtr<UMediaPlayer> Player;
    TStrongObjectPtr<UMediaTexture> Movie;
    TWeakObjectPtr<UMediaSoundComponent> Sound;

    static bool DirectLink(const FString& Line)
    {
        if (!Line.StartsWith(TEXT("https://"),ESearchCase::CaseSensitive) ||
            Line.Len()>2048 || Line.Contains(TEXT("#")) || Line.Contains(TEXT("\\"))) return false;
        for (const TCHAR Ch : Line)
            if (Ch<=32) return false;
        FString Host,Path;
        if (!Line.Mid(8).Split(TEXT("/"),&Host,&Path) || Host.IsEmpty() ||
            Host.Contains(TEXT("@")) || Host.Contains(TEXT("?"))) return false;
        int32 Query;
        if (Path.FindChar(TEXT('?'),Query)) Path.LeftInline(Query);
        return Path.Len()>4 && Path.EndsWith(TEXT(".mp4"),ESearchCase::IgnoreCase);
    }

    // No walks up the directory tree, network shares or junction targets.
    // On Windows check each prefix before touching its children, since even
    // an ordinary drive-letter path can name a remote mount or cloud folder.
    static bool LocalFolder(const FString& Path)
    {
#if PLATFORM_WINDOWS
        if (Path.Len()<4 || Path[1]!=TEXT(':') || Path[2]!=TEXT('/')) return false;
        const FString Drive=Path.Left(2)+TEXT("\\");
        const uint32 Kind=::GetDriveTypeW(*Drive);
        if (Kind!=DRIVE_FIXED && Kind!=DRIVE_REMOVABLE) return false;
        for (int32 I=3; I<=Path.Len(); ++I)
            if (I==Path.Len() || Path[I]==TEXT('/'))
            {
                const uint32 Flags=::GetFileAttributesW(*Path.Left(I));
                if (Flags==INVALID_FILE_ATTRIBUTES || !(Flags&FILE_ATTRIBUTE_DIRECTORY) ||
                    (Flags&(FILE_ATTRIBUTE_REPARSE_POINT|FILE_ATTRIBUTE_OFFLINE))) return false;
            }
#endif
        return true;
    }

    static bool LocalFile(const FString& Path)
    {
#if PLATFORM_WINDOWS
        const uint32 Flags=::GetFileAttributesW(*Path);
        return Flags!=INVALID_FILE_ATTRIBUTES &&
            !(Flags&(FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT|FILE_ATTRIBUTE_OFFLINE));
#else
        return !IFileManager::Get().IsSymlink(*Path);
#endif
    }

    // FString case folding is ASCII-only. Compare Windows names as Unicode
    // so two spellings such as ЛЕС.mp4 and лес.MP4 share one channel.
    static int32 Order(const FString& A,const FString& B)
    {
#if PLATFORM_WINDOWS
        return ::CompareStringOrdinal(*A,A.Len(),*B,B.Len(),1)-CSTR_EQUAL;
#else
        return A.Compare(B,ESearchCase::IgnoreCase);
#endif
    }

    // Sort and deduplicate by the original filename first. Only the label
    // drops one or two ordering digits followed by a separator (not "2001").
    static FMovieChannel LocalMovie(const FString& File,const FString& Source)
    {
        FString Title=FPaths::GetBaseFilename(File);
        Title.TrimStartAndEndInline();
        int32 Digits=0,Number=0;
        while (Digits<2 && Digits<Title.Len() && Title[Digits]>=TEXT('0') && Title[Digits]<=TEXT('9'))
        {
            Number=Number*10+(Title[Digits]-TEXT('0'));
            ++Digits;
        }
        if (Digits)
        {
            int32 Start=Digits;
            while (Start<Title.Len())
            {
                const TCHAR Ch=Title[Start];
                if (!FChar::IsWhitespace(Ch) && Ch!=TEXT('.') && Ch!=TEXT('_') &&
                    Ch!=TEXT('-') && Ch!=0x2013 && Ch!=0x2014) break;
                ++Start;
            }
            if (Start==Title.Len()) return {Source,FString(),Number};
            if (Start>Digits) Title=Title.Mid(Start);
        }
        return {Source,MoveTemp(Title)};
    }

    static bool LinkMovie(const FString& Line,FMovieChannel& Out)
    {
        // A bare URL can itself contain a pipe in a signed query. Never
        // split, decode or derive a display label from a valid URL.
        if (DirectLink(Line))
        {
            Out={Line,FString()};
            return true;
        }
        FString Title,Source;
        if (!Line.Split(TEXT("|"),&Title,&Source)) return false;
        Title.TrimStartAndEndInline();
        Source.TrimStartAndEndInline();
        if (Title.IsEmpty() || Title.StartsWith(TEXT("#")) || !DirectLink(Source)) return false;
        for (const TCHAR Ch : Title)
            if (Ch<32 || Ch==TEXT('/') || Ch==TEXT('\\') || Ch==TEXT('?') || Ch==TEXT('=')) return false;
        Out={MoveTemp(Source),MoveTemp(Title)};
        return true;
    }

    void Scan()
    {
        if (bScanned) return;
        bScanned=true;
        FString Project=FPaths::ConvertRelativePathToFull(FPaths::ProjectDir());
        FPaths::NormalizeDirectoryName(Project);
        const FString Folder=Project/TEXT("TV");
        constexpr int32 Limit=64;
        struct FChannel { FString Name,Source; bool Primary; };
        TArray<FChannel> Sources;
        auto Collect=[&](const FString& Dir,bool Primary)
        {
            TArray<FString> Files;
            IFileManager::Get().FindFiles(Files,*(Dir/TEXT("*.mp4")),true,false);
            for (const FString& File : Files)
            {
                if (File.Len()<=4 || FPaths::GetCleanFilename(File)!=File ||
                    !File.EndsWith(TEXT(".mp4"),ESearchCase::IgnoreCase)) continue;
                const FString Full=Dir/File;
                if (LocalFile(Full)) Sources.Add(FChannel{File,Full,Primary});
            }
        };
#if PLATFORM_WINDOWS && UE_BUILD_DEVELOPMENT
        // Only the isolated WLG builds share a private library. No copying,
        // embedding or reading a second Links.txt from the developer folder.
        const int32 At=Project.Find(TEXT("/Local/"),ESearchCase::IgnoreCase,ESearchDir::FromEnd);
        if (At!=INDEX_NONE && Project.Left(At).EndsWith(TEXT("/WLG-Forest"),ESearchCase::IgnoreCase) &&
            Project.Mid(At).StartsWith(TEXT("/Local/WinterUpdate/"),ESearchCase::IgnoreCase) &&
            Project.EndsWith(TEXT("/WLGForest"),ESearchCase::IgnoreCase))
        {
            const FString Shared=Project.Left(At)/TEXT("Local/TV");
            if (LocalFolder(Shared)) Collect(Shared,false);
        }
#endif
        // Project files win case-insensitive collisions. Sort the merged list
        // once, then append the existing playlist within the same 64 slots.
        const bool HasFolder=LocalFolder(Folder);
        if (HasFolder) Collect(Folder,true);
        Sources.Sort([](const FChannel& A,const FChannel& B)
        {
            const int32 Result=Order(A.Name,B.Name);
            return Result ? Result<0 : A.Primary && !B.Primary;
        });
        const FString* Previous=nullptr;
        for (const FChannel& Item : Sources)
        {
            if (Movies.Num()==Limit) break;
            if (Previous && !Order(*Previous,Item.Name)) continue;
            Previous=&Item.Name;
            Movies.Add(LocalMovie(Item.Name,Item.Source));
        }
        UE_LOG(LogTemp,Display,TEXT("WLG_LOFT TV local channels=%d"),Movies.Num());
        if (!HasFolder || Movies.Num()==Limit) return;
        const FString Path=Folder/TEXT("Links.txt");
        if (!LocalFile(Path)) return;
        const int64 Bytes=IFileManager::Get().FileSize(*Path);
        if (Bytes<=0 || Bytes>65536) return;
        TArray<FString> Links;
        if (!FFileHelper::LoadFileToStringArray(Links,*Path)) return;
        for (FString& Line : Links)
        {
            if (Movies.Num()==Limit) break;
            Line.TrimStartAndEndInline();
            FMovieChannel Entry;
            if (!LinkMovie(Line,Entry)) continue;
            if (!Movies.ContainsByPredicate([&Entry](const FMovieChannel& Other)
                { return Other.Source.Equals(Entry.Source,ESearchCase::CaseSensitive); }))
                Movies.Add(MoveTemp(Entry));
        }
    }

    void CloseMovie()
    {
        if (auto* MID=Panel.Get()) MID->SetTextureParameterValue(TEXT("SlateUI"),Video.Get());
        if (auto* Audio=Sound.Get())
        {
            Audio->Stop();
            Audio->SetMediaPlayer(nullptr);
            Audio->DestroyComponent();
        }
        Sound.Reset();
        if (Movie.IsValid()) Movie->SetMediaPlayer(nullptr);
        if (Player.IsValid()) Player->Close();
        Movie.Reset();
        Player.Reset();
        Waiting=0.f;
        bPlaying=false;
    }

    void Unavailable()
    {
        // Keep the failed slot selected so the next press skips past it.
        UE_LOG(LogTemp,Warning,TEXT("WLG_LOFT TV channel %d unavailable"),Channel);
        CloseMovie();
        FailureTime=3.f;
    }

    void SelectChannel(int32 Next)
    {
        if (!Ready()) return;
        CloseMovie();
        Channel=Next;
        FailureTime=0.f;
        Screen->SetVisibility(Channel>=0);
        if (Channel<0) bFullscreen=false;
        if (!Movies.IsValidIndex(Channel-1)) return;

        auto* Owner=Screen->GetOwner();
        if (!IsValid(Owner)) {Unavailable(); return;}
        Player.Reset(NewObject<UMediaPlayer>(GetTransientPackageAsObject(),NAME_None,RF_Transient));
        Movie.Reset(NewObject<UMediaTexture>(GetTransientPackageAsObject(),NAME_None,RF_Transient));
        Player->PlayOnOpen=true;
        // The loft material and the HUD both sample a regular 2D texture.
        Movie->NewStyleOutput=true;
        Movie->AutoClear=true;
        Movie->ClearColor=FLinearColor::Black;
        Movie->SetMediaPlayer(Player.Get());
        Movie->UpdateResource();
        auto* Audio=NewObject<UMediaSoundComponent>(Owner,NAME_None,RF_Transient);
        Sound=Audio;
        Audio->SetupAttachment(Owner->GetRootComponent());
        Audio->SetRelativeLocation(Centre());
        Audio->SetMediaPlayer(Player.Get());
        Audio->RegisterComponent();
        WLGSoundMix::Track(Audio->GetAudioComponent(),WLGSoundMix::Effects,MovieGain);

        const FString& Source=Movies[Channel-1].Source;
        const bool bOpened=DirectLink(Source) ? Player->OpenUrl(Source) : Player->OpenFile(Source);
        if (!bOpened) Unavailable();
    }

    bool TickMovie(float Dt)
    {
        if (!Player.IsValid()) return false;
        if (Player->HasError()) {Unavailable(); return false;}
        if (!bPlaying)
        {
            Waiting+=FMath::Max(0.f,Dt);
            if (Player->IsPlaying() && Movie->GetWidth()>1 && Movie->GetHeight()>1)
            {
                bPlaying=true;
                Player->SetLooping(true);
                Panel->SetTextureParameterValue(TEXT("SlateUI"),Movie.Get());
            }
            else if (Waiting>12.f) Unavailable();
        }
        return bPlaying;
    }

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
    bool Ready() const { return Screen.IsValid() && Video.IsValid() && Panel.IsValid(); }
    bool Powered() const { return Ready() && Channel>=0; }
    bool Fullscreen() const { return Powered() && bFullscreen; }

    void TogglePower() { SelectChannel(Powered() ? -1 : 0); }

    void ChangeChannel(int32 Step)
    {
        if (!Ready() || !Step) return;
        if (!Powered()) {SelectChannel(0); return;}
        Scan();
        if (Movies.IsEmpty()) {TogglePower(); return;}
        const int32 Count=Movies.Num()+1;
        SelectChannel((Channel+(Step>0 ? 1 : Count-1))%Count);
    }

    void SetFullscreen(bool bEnable)
    {
        if (bEnable && !Powered()) SelectChannel(0);
        bFullscreen=bEnable && Powered();
    }

    void LeaveSeat()
    {
        bFullscreen=false;
        if (Channel>0) SelectChannel(0);
        Movies.Reset();
        bScanned=false;
    }

    FString ChannelName() const
    {
        if (!Powered()) return WLGWords::Game(TEXT("Выключен"));
        if (FailureTime>0.f) return WLGWords::Game(TEXT("Видео недоступно"));
        if (!Player.IsValid()) return WLGWords::Game(TEXT("Камин"));
        if (!bPlaying) return WLGWords::Game(TEXT("Загрузка…"));
        int32 Number=Channel;
        if (Movies.IsValidIndex(Channel-1))
        {
            const FMovieChannel& Entry=Movies[Channel-1];
            if (!Entry.Title.IsEmpty()) return Entry.Title;
            if (Entry.Number!=INDEX_NONE) Number=Entry.Number;
        }
        return WLGWords::Game(TEXT("Видео"))+TEXT(" ")+FString::FromInt(Number);
    }

    bool DrawFullscreen(UCanvas* C) const
    {
        if (!Fullscreen() || !C || C->SizeX<=0 || C->SizeY<=0) return false;
        UTexture* Image=bPlaying ? static_cast<UTexture*>(Movie.Get()) : Video.Get();
        if (!Image || !Image->GetResource()) return false;
        const double W=C->SizeX,H=C->SizeY;
        double Aspect=16./9.;
        if (bPlaying)
        {
            const double Ratio=Player->GetVideoTrackAspectRatio(INDEX_NONE,INDEX_NONE);
            if (Ratio>0.) Aspect=Ratio;
        }
        const double FW=FMath::Min(W,H*Aspect),FH=FW/Aspect;
        C->K2_DrawTexture(nullptr,{0.,0.},{W,H},{0.,0.},{1.,1.},FLinearColor::Black,BLEND_Opaque);
        C->K2_DrawTexture(Image,{.5*(W-FW),.5*(H-FH)},{FW,FH},{0.,0.},{1.,1.},FLinearColor::White,BLEND_Opaque);
        return true;
    }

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
        Panel = MID;
        UE_LOG(LogTemp,Display,TEXT("WLG_LOFT television ready %dx%d frames=%d fps=%d"),
               WLGFireFilm::Width,WLGFireFilm::Height,WLGFireFilm::Count,WLGFireFilm::FPS);
        return true;
    }

    void Tick(float Dt)
    {
        using namespace WLGFireFilm;
        auto* Surface = Screen.Get();
        if (!Surface || !Powered() || !Video->GetResource()) return;
        FailureTime=FMath::Max(0.f,FailureTime-Dt);
        if (TickMovie(Dt)) return;
        Clock = FMath::Fmod(Clock + FMath::Max(0.,double(Dt)),double(Count)/FPS);
        const int32 Frame = FMath::Min(Count-1,int32(Clock*FPS));
        if (Frame==LastFrame || (!bFullscreen && !Surface->WasRecentlyRendered(.3f))) return;
        auto* Owner = Surface->GetOwner();
        auto* World = Owner ? Owner->GetWorld() : nullptr;
        auto* PC = World ? World->GetFirstPlayerController() : nullptr;
        if (!PC || !PC->PlayerCameraManager) return;
        const FVector Eye = Owner->GetActorTransform().InverseTransformPosition(PC->PlayerCameraManager->GetCameraLocation());
        if (!bFullscreen && Eye.Y>=Centre().Y) return;
        Paint(Frame,Eye);
        // Pin both the region and its pixels until the render thread consumes
        // them. Never capture the loft or wait for the GPU during teardown.
        Video->UpdateTextureRegions(0,1,&Buffer->Region,Width*sizeof(FColor),sizeof(FColor),
            reinterpret_cast<uint8*>(Buffer->Pixels.GetData()),
            [Hold=Buffer](uint8*,const FUpdateTextureRegion2D*) { (void)Hold; });
    }

    void Reset()
    {
        CloseMovie();
        Panel.Reset();
        Channel=0;
        bFullscreen=bScanned=false;
        FailureTime=0.f;
        Movies.Empty();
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
