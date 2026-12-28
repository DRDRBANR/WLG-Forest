#pragma once

#include "CanvasItem.h"
#include "CanvasTypes.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "WLGPrologue.h"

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

    struct FLine : FCanvasTextStringViewItem
    {
        using FCanvasTextStringViewItem::FCanvasTextStringViewItem;
        using FCanvasTextStringViewItem::GetTextSize;
    };

    // Request glyphs from the runtime font cache at their final size. Keep the
    // baseline on whole pixels and fit long captions by changing the point size.
    inline void Text(UCanvas* C, const FString& S, FVector2D P, double Height, double MaxWidth,
                     FLinearColor Color, bool Center = true, bool Backdrop = false)
    {
        if (S.IsEmpty() || Height < 6. || MaxWidth < 4.) return;
        const float DPI = C->Canvas->GetDPIScale();
        const int32 Points = FMath::Max(1,FMath::RoundToInt(Height*.64));
        FSlateFontInfo Font(GEngine->GetLargeFont(),Points,TEXT("Bold"));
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
            const FVector2D Pad(.55*Height,.19*Height);
            C->K2_DrawTexture(nullptr,P-Pad,Size+Pad*2.,FVector2D::ZeroVector,{1.,1.},
                              FLinearColor(.006f,.009f,.018f,.74f),BLEND_Translucent);
        }
        else if (Center) Line.EnableShadow(FLinearColor::Black,{1.,1.});
        C->DrawItem(Line,P);
    }

    // One persistent texture per changing region. The desk owns each plane,
    // its dynamic material and the texture. No additional scene capture.
    struct FPanel
    {
        TWeakObjectPtr<UTextureRenderTarget2D> Target;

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
        FPanel Feed, Top, Bottom, Chat;
        int32 LastSecond = -1, LastLevel = -2, LastChat = -1;

        bool Build(AActor* Owner)
        {
            auto* Plane = LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Plane.Plane"));
            auto* Material = LoadObject<UMaterialInterface>(nullptr,
                TEXT("/Engine/EngineMaterials/Widget3DPassThrough_Opaque_OneSided.Widget3DPassThrough_Opaque_OneSided"));
            if (!Plane || !Material) return false;
            // A cold editor may still be compiling this material on the opening shot.
            Material->EnsureIsComplete();
            // Desk.glb FX_Screen_L, FX_Screen_C and FX_Chat. Clear the modelled
            // icons and keep the moon, lake and pause symbol between the bars.
            const FVector Centre(160.,415.9,108.);
            if (!Feed.Attach(Owner,Plane,Material,{215.877,406.851,108.},-108.56,1.2,30.5,1024,568) ||
                !Top.Attach(Owner,Plane,Material,Centre+FVector(0.,0.,12.75),-90.,.8,5.,768,70) ||
                !Bottom.Attach(Owner,Plane,Material,Centre-FVector(0.,0.,12.5),-90.,.4,5.5,768,76) ||
                !Chat.Attach(Owner,Plane,Material,{104.123,406.851,108.},-71.44,.45,30.5,1280,710)) return false;
            Feed.Paint(Owner,[](UCanvas* C)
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
            Update(Owner,FWLGPrologue{});
            return true;
        }

        void Update(AActor* Owner,const FWLGPrologue& Flow)
        {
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
            const int32 State = Flow.Answer ? 2 : (Flow.PlayingShot() && Flow.T >= 1.f ? 1 : 0);
            if (LastChat == State) return;
            LastChat = State;
            Chat.Paint(Owner,[State](UCanvas* C)
            {
                Text(C,TEXT("ЧАТ"),{90.,76.},82.,352.,Violet,false);
                Text(C,TEXT("WELOVEGAMES"),{627.,76.},62.,590.,Grey,false);
                Box(C,70.,130.,1140.,5.,Violet);
                if (State>=1)
                {
                    Text(C,TEXT("Денис"),{90.,226.},84.,340.,Coral,false);
                    Text(C,TEXT("Чат, вы тут?"),{474.,226.},84.,776.,Snow,false);
                }
                if (State==2)
                {
                    Box(C,51.,312.,1178.,169.,FLinearColor(.07f,.04f,.16f));
                    Text(C,TEXT("1001"),{94.,396.},106.,332.,Mint,false);
                    Text(C,TEXT("1001."),{474.,396.},116.,666.,Snow,false);
                }
                Box(C,66.,561.,1148.,106.,FLinearColor(.037f,.043f,.074f));
                Text(C,TEXT("Написать в чат"),{118.,614.},60.,934.,Grey,false);
            });
        }
    };
}
