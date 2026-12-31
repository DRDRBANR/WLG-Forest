#pragma once

#include "CanvasItem.h"
#include "Fonts/CompositeFont.h"
#include "ImageUtils.h"
#include "CanvasTypes.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Engine/Texture2D.h"
#include "Misc/Compression.h"
#include "Misc/CoreDelegates.h"
#include "TextureResource.h"
#include "UObject/StrongObjectPtr.h"
#include "WLGChatFilm.h"
#include "WLGPrologue.h"
#include "WLGWords.h"
#include "WLGIceRim.h"

namespace WLGStream
{
    // Keep the original three-screen rig's framing and its authored sockets
    // together as we rotate the whole workstation onto the fireplace wall.
    inline const FVector DeskBase(512.,239.,0.);
    inline FVector DeskPoint(FVector P)
    {
        return DeskBase+FVector(P.Y-397.,160.-P.X,P.Z);
    }

    inline const FLinearColor Ink(.009f,.012f,.026f), Snow(.92f,.95f,1.f),
        Violet(.59f,.39f,1.f), Coral(1.f,.095f,.087f), Mint(.19f,.86f,.68f),
        Grey(.44f,.52f,.68f);

    inline FString ApartmentFile(const TCHAR* Filename)
    {
        FString Root=FPaths::ConvertRelativePathToFull(FPaths::ProjectDir());
        FPaths::NormalizeDirectoryName(Root);
        for (int I=0;I<6;++I)
        {
            const FString Path=Root/TEXT("Design/Exports/LS_Apartment/Art")/Filename;
            if (FPaths::FileExists(Path)) return Path;
            Root=FPaths::GetPath(Root);
        }
        return {};
    }

    inline FSlateFontInfo CaptionFont(int32 Points)
    {
        static TSharedPtr<FCompositeFont> Face=[]() -> TSharedPtr<FCompositeFont>
        {
            const FString Path=ApartmentFile(TEXT("Nunito-Bold.ttf"));
            if (Path.IsEmpty()) return {};
            auto Family=MakeShared<FCompositeFont>(FName(TEXT("Bold")),Path,
                EFontHinting::Default,EFontLoadingPolicy::LazyLoad);
            const FSlateFontInfo EngineFace(GEngine->GetLargeFont(),20,TEXT("Bold"));
            if (const FCompositeFont* F=EngineFace.GetCompositeFont())
                Family->FallbackTypeface.Typeface=F->DefaultTypeface;
            // The font data owns engine resources. Release it while Slate and
            // the UObject system are still available, before CRT teardown.
            FCoreDelegates::OnEnginePreExit.AddLambda([] { Face.Reset(); });
            return Family;
        }();
        return Face.IsValid() ? FSlateFontInfo(Face,float(Points),TEXT("Bold")) :
                               FSlateFontInfo(GEngine->GetLargeFont(),Points,TEXT("Bold"));
    }

    struct FLine : FCanvasTextStringViewItem
    {
        // Canvas reads UFont for cache type and blending, even for a standalone
        // Slate composite. Keep the engine UFont and use Slate for the glyphs.
        FLine(const FVector2D& Pos, FStringView InText, const FSlateFontInfo& Face, const FLinearColor& Tint)
            : FCanvasTextStringViewItem(Pos,InText,GEngine->GetLargeFont(),Tint)
        {
            SlateFontInfo=Face;
        }
        using FCanvasTextStringViewItem::GetTextSize;
    };

    // Request glyphs from the runtime font cache at their final size. Keep the
    // baseline on whole pixels and fit long captions by changing the point size.
    inline void RawText(UCanvas* C, const FString& S, FVector2D P, double Height, double MaxWidth,
                     FLinearColor Color, bool Center = true, bool Backdrop = false)
    {
        if (S.IsEmpty() || Height < 6. || MaxWidth < 4.) return;
        const float DPI = C->Canvas->GetDPIScale();
        const int32 Points = FMath::Max(1,FMath::RoundToInt(Height*.64));
        FSlateFontInfo Font=CaptionFont(Points);
        FLine Line(FVector2D::ZeroVector,FStringView(S),Font,Color);
        FVector2D Size = Line.GetTextSize(DPI)/DPI;
        if (Size.X > MaxWidth)
        {
            Line.SlateFontInfo->Size = FMath::Max(1,FMath::FloorToInt(Points*MaxWidth/Size.X));
            Size = Line.GetTextSize(DPI)/DPI;
        }
        P -= FVector2D(Center ? Size.X*.5 : 0.,Size.Y*.5);
        P.X = FMath::RoundToDouble(P.X*DPI)/DPI;
        P.Y = FMath::RoundToDouble(P.Y*DPI)/DPI;
        if (Backdrop)
        {
            const FVector2D Pad(.56*Height,.14*Height);
            FWLGIceRim::Wash(C,P-Pad,Size+Pad*2.,FLinearColor(.003f,.012f,.026f,.86f),.15);
        }
        if ((Center || Backdrop) && Color.GetLuminance()>.08f) Line.EnableShadow(FLinearColor::Black,{1.,1.});
        C->DrawItem(Line,P);
    }

    inline void Text(UCanvas* C, const FString& S, FVector2D P, double Height, double MaxWidth,
                     FLinearColor Color, bool Center = true, bool Backdrop = false)
    {
        RawText(C,WLGWords::Game(S),P,Height*(Backdrop ? WLGWords::CaptionScale : 1.),MaxWidth,Color,Center,Backdrop);
    }

    // One persistent texture per changing region. The desk owns each plane,
    // its dynamic material and the texture. No additional scene capture.
    struct FPanel
    {
        TWeakObjectPtr<UTextureRenderTarget2D> Target;
        TWeakObjectPtr<UStaticMeshComponent> Screen;

        bool Attach(AActor* Owner,UStaticMesh* Plane,UMaterialInterface* Material,
                    FVector Centre,double Yaw,double Offset,double Height,int32 WidthPx,int32 HeightPx)
        {
            Centre = DeskPoint(Centre);
            Yaw -= 90.;
            const FVector Normal = FRotator(0.,Yaw,0.).Vector();
            const FVector Right(Normal.Y,-Normal.X,0.);
            const FQuat Rotation = FRotationMatrix::MakeFromXZ(Right,Normal).ToQuat();
            auto* Surface = NewObject<UStaticMeshComponent>(Owner,NAME_None,RF_Transient);
            Surface->SetupAttachment(Owner->GetRootComponent());
            Surface->SetMobility(EComponentMobility::Movable);
            Surface->SetCanEverAffectNavigation(false);
            Surface->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Surface->SetGenerateOverlapEvents(false);
            Surface->SetCastShadow(false);
            Surface->SetVisibleInRayTracing(false);
            Surface->SetStaticMesh(Plane);
            Surface->SetRelativeTransform(FTransform(Rotation,Centre+Normal*Offset,FVector(.55,Height*.01,1.)));
            auto* RT = UKismetRenderingLibrary::CreateRenderTarget2D(Owner,WidthPx,HeightPx,RTF_RGBA8,Ink,true);
            auto* MID = UMaterialInstanceDynamic::Create(Material,Surface);
            if (!RT || !MID) return false;
            MID->SetTextureParameterValue(TEXT("SlateUI"),RT);
            MID->SetVectorParameterValue(TEXT("TintColorAndOpacity"),FLinearColor::White);
            Surface->SetMaterial(0,MID);
            Surface->RegisterComponent();
            Target = RT;
            Screen = Surface;
            return true;
        }

        void Paint(AActor* Owner,TFunctionRef<void(UCanvas*)> Draw) const
        {
            auto* RT = Target.Get();
            if (!RT) return;
            UCanvas* C = nullptr;
            FVector2D Size;
            FDrawToRenderTargetContext Context;
            UKismetRenderingLibrary::BeginDrawCanvasToRenderTarget(Owner,RT,C,Size,Context);
            if (!C) return;
            C->K2_DrawTexture(nullptr,{0.,0.},Size,{0.,0.},{1.,1.},Ink,BLEND_Opaque);
            Draw(C);
            UKismetRenderingLibrary::EndDrawCanvasToRenderTarget(Owner,Context);
            RT->UpdateResourceImmediate(false); // refresh mip levels for oblique and distant views
        }
    };

    inline void Box(UCanvas* C,double X,double Y,double W,double H,FLinearColor Color)
    {
        C->K2_DrawTexture(nullptr,{X,Y},{W,H},{0.,0.},{1.,1.},Color,BLEND_Opaque);
    }

    struct FDesk
    {
        FPanel Feed, Game, Top, Bottom, Chat;
        bool ProfileReady=false;
        static bool Artwork(FPanel& Panel,const TCHAR* File)
        {
            if (!Panel.Screen.IsValid()) return false;
            auto* InkScreen=Cast<UMaterialInstanceDynamic>(Panel.Screen->GetMaterial(0));
            const FString Path=ApartmentFile(File);
            if (!InkScreen || Path.IsEmpty()) return false;
            auto* Image=FImageUtils::ImportFileAsTexture2D(Path);
            if (!Image) return false;
            InkScreen->SetTextureParameterValue(TEXT("SlateUI"),Image);
            return true;
        }
        int32 LastSecond = -1, LastLevel = -2, LastChat = -1, LastLanguage = -1;
        TStrongObjectPtr<UTexture2D> Reel;
        int32 ChatFrame = -1;
        float ChatOpacity = 0.f;

        bool Build(AActor* Owner)
        {
            auto* Plane = LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Plane.Plane"));
            auto* Material = LoadObject<UMaterialInterface>(nullptr,
                TEXT("/Engine/EngineMaterials/Widget3DPassThrough_Opaque_OneSided.Widget3DPassThrough_Opaque_OneSided"));
            if (!Plane || !Material) return false;
            // A cold editor may still be compiling this material on the opening shot.
            Material->EnsureIsComplete();
            // Cover the baked screens. Keep the stream overlays in front of the game.
            const FVector Centre(160.,415.9,108.);
            if (!Feed.Attach(Owner,Plane,Material,{215.877,406.851,108.},-108.56,1.2,30.5,1024,568) ||
                !Top.Attach(Owner,Plane,Material,Centre+FVector(0.,0.,12.75),-90.,1.4,5.,768,70) ||
                !Bottom.Attach(Owner,Plane,Material,Centre-FVector(0.,0.,12.5),-90.,1.4,5.5,768,76) ||
                !Chat.Attach(Owner,Plane,Material,{104.123,406.851,108.},-71.44,.8,30.5,WLGChatFilm::Width,WLGChatFilm::Height)) return false;
            ProfileReady=Artwork(Feed,TEXT("Tabula.png"));
            const bool Retro=Game.Attach(Owner,Plane,Material,Centre,-90.,1.2,30.5,1024,568)
                             && Artwork(Game,TEXT("Retro.png"));
            if (!Retro && Game.Screen.IsValid()) Game.Screen->SetVisibility(false);
            UE_LOG(LogTemp,Display,TEXT("WLG_LOFT desk tabula=%d retro=%d"),int(ProfileReady),int(Retro));
            Update(Owner,FWLGPrologue{});
            return true;
        }

        void Update(AActor* Owner,const FWLGPrologue& Flow)
        {
            if (LastLanguage!=WLGWords::Language)
            {
                LastLanguage=WLGWords::Language;
                LastSecond=LastChat=-1;
                LastLevel=-2;
                if (!ProfileReady) Feed.Paint(Owner,[](UCanvas* C)
                {
                    Text(C,TEXT("ПОДПИСКИ"),{64.,68.},64.,750.,Violet,false);
                    static const TCHAR* Names[] = { TEXT("Mandarin"), TEXT("north_star"), TEXT("tyho"), TEXT("sneg") };
                    for (int32 I=0; I<4; ++I)
                    {
                        const double Y = 186.+I*96.;
                        Box(C,70.,Y-16.,32.,32.,I%2 ? Mint : Violet);
                        Text(C,Names[I],{148.,Y},54.,520.,Snow,false);
                        Text(C,FString::Printf(TEXT("%d мес."),12-I*3),{736.,Y},46.,246.,Grey,false);
                    }
                });
            }
            const int32 T = 7484 + int32(Flow.Live);
            if (LastSecond != T)
            {
                LastSecond = T;
                Top.Paint(Owner,[T](UCanvas* C)
                {
                    Box(C,27.,19.,32.,32.,Coral);
                    Text(C,TEXT("В ЭФИРЕ"),{84.,35.},42.,290.,Snow,false);
                    Text(C,FString::Printf(TEXT("%02d:%02d:%02d"),T/3600,(T/60)%60,T%60),
                         {476.,35.},40.,270.,Grey,false);
                });
            }
            const int32 Level = Flow.Line()==FWLGPrologue::ELine::None ? -1 : int32(Flow.Live*12.f);
            if (LastLevel != Level)
            {
                LastLevel = Level;
                Bottom.Paint(Owner,[Level](UCanvas* C)
                {
                    Text(C,TEXT("ПАУЗА"),{38.,38.},46.,276.,Snow,false);
                    for (int32 J=0; J<13; ++J)
                    {
                        const double V = Level<0 ? 6. : 18.+29.*FMath::Abs(FMath::Sin(Level+J*.32));
                        Box(C,430.+23.*J,60.-V,13.,V,Mint);
                    }
                });
            }
            UpdateChat(Owner,Flow);
        }

        // A scroll clip has only one new strip per row. Decode the selected
        // language once, then seek within the immutable texture by frame number.
        void LoadChat()
        {
            using namespace WLGChatFilm;
            auto Decode = [this](const auto& Clip)
            {
                TArray64<uint8> Pixels;
                Pixels.SetNumUninitialized(Width*FullHeight*4);
                if (!FCompression::UncompressMemory(NAME_Zlib,Pixels.GetData(),Pixels.Num(),Clip,sizeof(Clip)))
                    return;
                Reel.Reset(UTexture2D::CreateTransient(Width,FullHeight,PF_B8G8R8A8,NAME_None,Pixels));
                if (!Reel.IsValid()) return;
                Reel->SRGB=true;
                Reel->Filter=TF_Bilinear;
                Reel->AddressX=TA_Clamp;
                Reel->AddressY=TA_Clamp;
                Reel->UpdateResource();
            };
            Reel.Reset();
            if (LastLanguage==WLGWords::English) Decode(En);
            else if (LastLanguage==WLGWords::Neural) Decode(Neural);
            else Decode(Ru);
            if (!Reel.IsValid()) UE_LOG(LogTemp,Warning,TEXT("WLG_LOFT chat clip unavailable"));
        }

        void UpdateChat(AActor* Owner,const FWLGPrologue& Flow)
        {
            using namespace WLGChatFilm;
            constexpr int32 Last=UE_ARRAY_COUNT(Offsets)-1;
            if (LastChat<0) LoadChat();
            const float Time=Flow.SpeechTime()-FWLGPrologue::ReplyAt;
            const bool Playing=Flow.Answer && Flow.PlayingShot();
            const int32 Frame=Playing ? FMath::Clamp(FMath::FloorToInt(Time*FPS),0,Last) : (Flow.Answer ? Last : 0);
            // Match the room's exposure only while both surfaces show the
            // same still. Every moving frame completely replaces the old one.
            constexpr float End=Last/float(FPS);
            ChatOpacity=Flow.PlayingShot() ? FMath::SmoothStep(-.32f,0.f,Time) *
                (1.f-FMath::SmoothStep(End+.25f,End+.55f,Time)) : 0.f;
            ChatFrame=ChatOpacity>0.f ? Frame : -1;
            const int32 Still=Frame==Last ? Last : 0;
            if (LastChat==Still) return;
            LastChat=Still;
            if (!Reel.IsValid()) return;
            Chat.Paint(Owner,[this,Still](UCanvas* C)
            {
                constexpr double H=FullHeight;
                C->K2_DrawTexture(Reel.Get(),{0.,0.},{Width,Header},{0.,0.},{1.,Header/H},
                                  FLinearColor::White,BLEND_Opaque);
                C->K2_DrawTexture(Reel.Get(),{0.,Header},{Width,Height-Header},
                                  {0.,(Header+Offsets[Still])/H},{1.,(Height-Header)/H},
                                  FLinearColor::White,BLEND_Opaque);
            });
        }

        // Only during the unobstructed broadcast shot. Composite after temporal
        // AA so no old nickname survives a scroll. Subdivide the projected plane
        // for perspective during the pullback. Both strips share one draw batch.
        void DrawChat(UCanvas* C) const
        {
            using namespace WLGChatFilm;
            if (ChatFrame<0 || !Reel.IsValid() || !Chat.Screen.IsValid()) return;
            const FTransform& Plane=Chat.Screen->GetComponentTransform();
            const FLinearColor Tint(1.f,1.f,1.f,ChatOpacity);
            constexpr int32 Cols=8, Rows=5;
            TArray<FCanvasUVTri> Tris;
            Tris.Reserve(2*Cols*Rows);
            FVector2D Edge[2][Cols+1];
            auto Y=[](int32 Row) { return Row==0 ? 0. : Header+(Height-Header)*(Row-1.)/(Rows-1); };
            for (int32 J=0; J<=Rows; ++J)
            {
                auto& LowerEdge=Edge[J%2];
                for (int32 I=0; I<=Cols; ++I)
                {
                    const FVector P=C->Project(Plane.TransformPosition(FVector(100.*I/Cols-50.,100.*Y(J)/Height-50.,0.)));
                    if (P.Z<=0.) return;
                    LowerEdge[I]={P.X,P.Y};
                }
                if (!J) continue;
                const auto& UpperEdge=Edge[(J-1)%2];
                const double Shift=J==1 ? 0. : Offsets[ChatFrame];
                const double A=(Y(J-1)+Shift)/FullHeight, B=(Y(J)+Shift)/FullHeight;
                for (int32 I=0; I<Cols; ++I)
                {
                    const double L=double(I)/Cols, R=double(I+1)/Cols;
                    auto& T=Tris.AddDefaulted_GetRef();
                    T.V0_Pos=UpperEdge[I]; T.V0_UV={L,A};
                    T.V1_Pos=UpperEdge[I+1]; T.V1_UV={R,A};
                    T.V2_Pos=LowerEdge[I+1]; T.V2_UV={R,B};
                    T.V0_Color=T.V1_Color=T.V2_Color=Tint;
                    auto& U=Tris.AddDefaulted_GetRef();
                    U.V0_Pos=LowerEdge[I+1]; U.V0_UV={R,B};
                    U.V1_Pos=LowerEdge[I]; U.V1_UV={L,B};
                    U.V2_Pos=UpperEdge[I]; U.V2_UV={L,A};
                    U.V0_Color=U.V1_Color=U.V2_Color=Tint;
                }
            }
            if (const auto* Texture=Reel->GetResource())
            {
                FCanvasTriangleItem Item(FVector2D::ZeroVector,FVector2D::ZeroVector,FVector2D::ZeroVector,Texture);
                Item.TriangleList=MoveTemp(Tris);
                Item.BlendMode=ChatOpacity<1.f ? SE_BLEND_Translucent : SE_BLEND_Opaque;
                C->DrawItem(Item);
            }
        }
    };
}
