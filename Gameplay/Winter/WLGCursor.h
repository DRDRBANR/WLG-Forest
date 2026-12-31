#pragma once

#include "CoreMinimal.h"
#include "Engine/Canvas.h"
#include "Engine/GameViewportClient.h"
#include "Engine/Texture2D.h"
#include "Styling/SlateBrush.h"
#include "UObject/StrongObjectPtr.h"
#include "Widgets/Images/SImage.h"
#include <algorithm>
#include <cmath>

namespace WLGPointer
{
    // Slate centres its software cursor on the click. Keep the rounded tip
    // there, with transparent padding shared by Slate and the lock scene.
    constexpr int Width=48, Height=56, Scale=2;

    inline void Raster(unsigned char* Pixels)
    {
        struct Point { double X,Y; };
        constexpr Point Path[]={{1.,1.3},{2.65,17.55},{6.05,13.7},{9.83,20.86},
                                {12.48,19.5},{9.,12.41},{14.6,12.05}};
        for (int Row=0;Row<Height*Scale;++Row)
        for (int Col=0;Col<Width*Scale;++Col)
        {
            const double X=(Col+.5)/Scale-Width*.5, Y=(Row+.5)/Scale-Height*.5;
            double D2=1.e6;
            bool Inside=false;
            Point A=Path[sizeof(Path)/sizeof(Path[0])-1];
            for (const Point B: Path)
            {
                const double U=B.X-A.X, V=B.Y-A.Y;
                const double T=std::clamp(((X-A.X)*U+(Y-A.Y)*V)/(U*U+V*V),0.,1.);
                const double DX=X-A.X-T*U, DY=Y-A.Y-T*V;
                D2=std::min(D2,DX*DX+DY*DY);
                if ((A.Y>Y)!=(B.Y>Y) && X<A.X+(Y-A.Y)*U/V) Inside=!Inside;
                A=B;
            }
            // Round the corners by expanding the silhouette. Use the title
            // lettering's cream, honey and blue-black outline in sRGB.
            const double D=Inside ? 0. : std::sqrt(D2);
            const double Ink=std::clamp(1.63-D,0.,1.);
            const double Shade=std::clamp((Y+X*.3)/24.,0.,1.);
            auto Channel=[&](double Edge,double Top,double Bottom)
            {
                return static_cast<unsigned char>(Edge+Ink*(Top+(Bottom-Top)*Shade-Edge)+.5);
            };
            *Pixels++=Channel(60.,184.,134.);
            *Pixels++=Channel(30.,239.,201.);
            *Pixels++=Channel(16.,255.,246.);
            *Pixels++=static_cast<unsigned char>(255.*std::clamp(2.95-D,0.,1.)+.5);
        }
    }
}

class FWLGCursor
{
    TWeakObjectPtr<UGameViewportClient> Viewport;
    TStrongObjectPtr<UTexture2D> Art;
    TSharedPtr<SWidget> Image, Previous;
    bool HadSoftware=false;
public:
    void Reset()
    {
        auto* Client=Viewport.Get();
        if (Client && Image && Client->GetSoftwareCursorWidget(EMouseCursor::Default)==Image)
        {
            Client->SetSoftwareCursorWidget(EMouseCursor::Default,Previous);
            Client->SetUseSoftwareCursorWidgets(HadSoftware);
        }
        Viewport.Reset();
        Image.Reset();
        Previous.Reset();
        Art.Reset();
    }

    void Bind(UGameViewportClient* Client)
    {
        using namespace WLGPointer;
        constexpr int W=Width*Scale,H=Height*Scale;
        TArray64<uint8> Pixels;
        Pixels.SetNumUninitialized(W*H*4);
        Raster(Pixels.GetData());
        Art.Reset(UTexture2D::CreateTransient(W,H,PF_B8G8R8A8,NAME_None,Pixels));
        if (!Art.IsValid()) return;
        Art->SRGB=true;
        Art->Filter=TF_Bilinear;
        Art->AddressX=Art->AddressY=TA_Clamp;
        Art->UpdateResource();
        if (!Client) return;
        auto Brush=MakeShared<FSlateBrush>();
        Brush->DrawAs=ESlateBrushDrawType::Image;
        Brush->SetResourceObject(Art.Get());
        Brush->SetImageSize(FVector2f(Width,Height));
        Image=SNew(SImage).Image_Lambda([Brush]() -> const FSlateBrush* { return &Brush.Get(); });
        Viewport=Client;
        HadSoftware=Client->GetIsUsingSoftwareCursorWidgets();
        Previous=Client->GetSoftwareCursorWidget(EMouseCursor::Default);
        Client->SetSoftwareCursorWidget(EMouseCursor::Default,Image);
        Client->SetUseSoftwareCursorWidgets(true);
    }

    void Draw(UCanvas* Canvas,FVector2D Tip) const
    {
        if (!Art.IsValid()) return;
        const FVector2D Size(WLGPointer::Width,WLGPointer::Height);
        Canvas->K2_DrawTexture(Art.Get(),Tip-Size*.5,Size,{0.,0.},{1.,1.},FLinearColor::White,BLEND_Translucent);
    }
};
