#pragma once

#include "CanvasItem.h"
#include "CanvasTypes.h"
#include "Engine/Canvas.h"

// Hoarfrost on the player's side of the lens. One translucent canvas batch
// keeps the fine veins, shaded facets and cold haze independent of exposure.
struct FWLGIceRim
{
    static void Paint(UCanvas* C,TArray<FCanvasUVTri>&& Tris)
    {
        if (!C || !C->Canvas || Tris.IsEmpty()) return;
        // The standard canvas tile supplies the engine's white texture.
        // K2_DrawTriangle always submits opaque geometry.
        const FCanvasTileItem White(FVector2D::ZeroVector,FVector2D::UnitVector,FLinearColor::White);
        FCanvasTriangleItem Batch(FCanvasUVTri{},White.Texture);
        Batch.BlendMode=SE_BLEND_Translucent;
        Batch.TriangleList=MoveTemp(Tris);
        C->DrawItem(Batch);
    }

    // A soft patch of night behind pale type. The fixed, uneven contour
    // stays still as glyphs change. Interpolate the falloff per vertex so
    // neither the edges nor the centre break into horizontal bands.
    static void Wash(UCanvas* C,FVector2D Pos,FVector2D Size,FLinearColor Shade,double Feather=.18)
    {
        if (!C || !C->Canvas || Size.X<=0. || Size.Y<=0. || Shade.A<=0.f) return;
        using Point=FVector2D;
        const Point Mid=Pos+Size*.5;
        const double Radius=FMath::Min(Size.X,Size.Y);
        const double Blur=Radius*Feather;
        const double Corner=FMath::Min(.18*Radius,.07*Size.X);
        const double X=Size.X*.5,Y=Size.Y*.5;
        const Point Edge[]={
            {-X+Corner,-Y},{-.78*X,-Y},{-.55*X,-Y},{-.22*X,-Y},{.06*X,-Y},{.39*X,-Y},{.66*X,-Y},{X-Corner,-Y},
            {X,-Y+Corner},{X,-.21*Y},{X,.28*Y},{X,Y-Corner},
            {X-Corner,Y},{.72*X,Y},{.46*X,Y},{.18*X,Y},{-.12*X,Y},{-.36*X,Y},{-.61*X,Y},{-X+Corner,Y},
            {-X,Y-Corner},{-X,.23*Y},{-X,-.36*Y},{-X,-Y+Corner}
        };
        constexpr double Drift[]={.15,-.28,.25,.04,-.33,.16,-.19,.33,-.12,.28,-.35,.2,
                                  -.12,.25,-.2,.35,.08,-.14,.33,-.22,.19,-.3,.27,-.11};
        static_assert(UE_ARRAY_COUNT(Edge)==UE_ARRAY_COUNT(Drift));
        FWLGIceRim Patch;
        Patch.Tris.Reserve(5*UE_ARRAY_COUNT(Edge));
        struct FStop { Point Core,Soft,End; FLinearColor Inner,Outer; };
        auto Stop=[&](int32 I)
        {
            const Point P=Edge[I];
            const double D=Drift[I];
            const Point Out(P.X/X,P.Y/Y);
            const double Round=Out.X*Out.X*Out.Y*Out.Y;
            const Point Q=Mid+P+Out*(Blur*(D*.25-.36*Round));
            FLinearColor A=Shade,B=Shade;
            A.A*=float(.94+.05*D);
            B.A*=float(.44+.14*D);
            A.B*=float(.96+.09*D);
            B.R*=.74f;
            return FStop{Q-Out*(.65*Blur),Q+Out*(.22*Blur),
                         Q+Out*((1.19+D*.52-.52*Round)*Blur)+Point(0.,Blur*.09),A,B};
        };
        FLinearColor Clear=Shade;
        Clear.A=0.f;
        FStop A=Stop(0);
        for (int32 I=1;I<=int32(UE_ARRAY_COUNT(Edge));++I)
        {
            const FStop B=Stop(I%int32(UE_ARRAY_COUNT(Edge)));
            Patch.Face(Mid,A.Core,B.Core,Shade,A.Inner,B.Inner);
            Patch.Face(A.Core,A.Soft,B.Soft,A.Inner,A.Outer,B.Outer);
            Patch.Face(A.Core,B.Soft,B.Core,A.Inner,B.Outer,B.Inner);
            Patch.Face(A.Soft,A.End,B.End,A.Outer,Clear,Clear);
            Patch.Face(A.Soft,B.End,B.Soft,A.Outer,Clear,B.Outer);
            A=B;
        }
        Paint(C,MoveTemp(Patch.Tris));
    }

    static void Draw(UCanvas* C,double Frost,double Break,double Clock)
    {
        if (!C || Frost<=0. || Break>=1.) return;
        const double W=C->SizeX,H=C->SizeY;
        if (W<1. || H<1.) return;
        FWLGIceRim Rim;
        Rim.Tris.Reserve(2400);
        const double Unit=FMath::Min(W,H);
        const V Corners[]={{0.,0.},{W,0.},{W,H},{0.,H}};
        for (int32 I=0;I<4;++I)
            Rim.Edge(Corners[I],Corners[(I+1)%4],I,Unit,Frost,Break,Clock);
        Paint(C,MoveTemp(Rim.Tris));
    }

private:
    using V=FVector2D;
    using Ink=FLinearColor;
    TArray<FCanvasUVTri> Tris;

    static V Perp(V D) { return {-D.Y,D.X}; }
    static Ink Snow(double A) { return {.85f,.97f,1.f,float(A)}; }
    static Ink Blue(double A) { return {.058f,.21f,.415f,float(A)}; }

    void Face(V A,V B,V C,Ink L,Ink M,Ink R)
    {
        auto& T=Tris.AddDefaulted_GetRef();
        T.V0_Pos=A; T.V0_Color=L;
        T.V1_Pos=B; T.V1_Color=M;
        T.V2_Pos=C; T.V2_Color=R;
    }

    void Needle(V Base,V Tip,double Width,Ink Color)
    {
        const V D=Perp((Tip-Base).GetSafeNormal())*Width;
        Ink End=Color;
        End.A*=.54f;
        Face(Base-D,Base+D,Tip,Color,Color,End);
    }

    // Branches emerge only when the parent reaches their node. Their
    // anchors stay fixed as the growth front travels along the stem.
    void Frond(V Root,V Dir,double Length,double Growth,double Alpha,double Scale)
    {
        const V N=Perp(Dir);
        const V Tip=Root+Dir*(Length*Growth);
        Needle(Root,Tip,3.3*Scale,Blue(.4*Alpha));
        Needle(Root,Tip,1.8*Scale,Snow(.87*Alpha));
        for (int32 I=0;I<6;++I)
        {
            const double T=.125+.133*I;
            if (Growth<=T) break;
            const double U=FMath::SmoothStep(T,T+.19,Growth);
            const V P=Root+Dir*(T*Length);
            for (double Side : {-1.,1.})
            {
                const V D=Dir*.54+N*(Side*.842);
                const double L=Length*(.242-.031*I)*(1.+Side*(I%2 ? .24 : -.24));
                Needle(P,P+D*(U*L),1.35*Scale,Snow(.84*Alpha*U));
                const V Fork=P-Dir*(.048*Length);
                Needle(Fork,Fork+D*U*L*.74,1.1*Scale,Snow(.62*Alpha*U));
                if (I<4 && U>.43)
                {
                    const V Joint=P+D*(.43*L);
                    Needle(Joint,Joint+Dir*((U-.43)*.74*L),1.12*Scale,Snow(.78*Alpha*U));
                    Needle(Joint,Joint+(D-Dir)*((U-.43)*.5*L),Scale,Snow(.66*Alpha*U));
                }
            }
        }
    }

    void Edge(V Start,V End,int32 Side,double Unit,double Frost,double Break,double Clock)
    {
        const V Along=(End-Start).GetSafeNormal(), In=Perp(Along);
        const double Scale=Unit/800.;
        const double Mist=FMath::SmoothStep(0.,.85,Frost)*(1.-FMath::SmoothStep(.04,.77,Break));
        const V Depth=In*(Unit*(.06+.18*Frost)*(Side%2 ? 1.16 : .78));
        const Ink Dark=Blue(.63*Mist), Pale(.39f,.74f,1.f,float(.33*Mist)), Clear=Snow(0.);
        const V A=Start+Depth*.37, B=End+Depth*.37;
        Face(Start,End,A,Dark,Dark,Pale);
        Face(End,B,A,Dark,Pale,Pale);
        Face(A,B,Start+Depth,Pale,Pale,Clear);
        Face(B,End+Depth,Start+Depth,Pale,Clear,Clear);

        // Fixed seeds keep each crystal in place while the player taps or
        // waits. The corners freeze first. Adjacent plates release in waves.
        const int32 Count=FMath::Clamp(FMath::RoundToInt((End-Start).Size()*11./Unit),9,26);
        const V Span=(End-Start)/double(Count);
        for (int32 I=0;I<Count;++I)
        {
            FRandomStream Seed(137+Side*937+I*73);
            const double Offset=1.-2.*(I+.5)/Count;
            const double Corner=Offset*Offset;
            const double Delay=.25*(1.-Corner)+.24*Seed.FRand();
            const double Growth=FMath::SmoothStep(Delay,.78+.22*Seed.FRand(),Frost);
            if (Growth<=0.) continue;
            const double Split=.08+.15*Seed.FRand()+.11*Corner;
            const double Flight=FMath::Max(0.,Break-Split);
            const double Alpha=FMath::SmoothStep(0.,.21,Growth)*
                               (1.-FMath::SmoothStep(.02,.58,Flight));
            if (Alpha<=0.) continue;
            const double Angle=.42*Offset+1.62*(Seed.FRand()-.5)+Flight*(Seed.FRand()-.5)*3.;
            const V Dir=In*FMath::Cos(Angle)+Along*FMath::Sin(Angle);
            const double Length=Unit*(.10+.119*Seed.FRand()+.115*Corner)*
                                (Side%2 ? 1.12 : .74);
            const V Fall=V(0.,1.24*Flight*Flight)+Along*((Seed.FRand()-.5)*.49*Flight)
                        +In*((Seed.FRand()-.56)*.27*Flight);
            const V Root=Start+Span*(I+.5+.42*(Seed.FRand()-.5))+Fall*Unit;
            const V Tip=Root+Dir*(Length*Growth*(.36+.28*Seed.FRand()));
            const V Base=Root-Span*.57, Other=Root+Span*.57;
            const double Light=Alpha*(.78+.17*FMath::Sin(Clock*1.72+I*7.7+Side));
            Face(Base,Tip,Root,Snow(.42*Alpha),Snow(.10*Alpha),Blue(.27*Alpha));
            Face(Root,Tip,Other,Blue(.44*Alpha),Snow(.19*Alpha),Snow(.19*Alpha));
            Needle(Base,Tip,1.35*Scale,Snow(.71*Light));
            Needle(Other,Tip,1.05*Scale,Snow(.48*Light));
            if (Seed.FRand()<.67f || Corner>.68)
            {
                Frond(Root,Dir,Length,Growth,Light,Scale);
                const double Slope=Seed.FRand()>.5f ? 1. : -1.;
                Frond(Root+Dir*Length*.14,Dir*.78+Perp(Dir)*(.626*Slope),
                      Length*.54,FMath::SmoothStep(.33,1.,Growth),.77*Light,.74*Scale);
            }

            const double Crack=FMath::SmoothStep(Split-.08,Split+.04,Break);
            if (Crack>0.)
            {
                const V Joint=Root+(Tip-Root)*.48+Span*.085;
                Needle(Tip,Joint,1.8*Scale,Blue(Crack*Alpha));
                Needle(Joint,Base,1.6*Scale,Snow(Crack*Alpha));
            }
        }
    }
};
