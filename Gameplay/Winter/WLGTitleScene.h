#pragma once
#include "WLGIceRim.h"
#include "Engine/Texture2D.h"

// Painted stage in the coordinate system of TitleRoom. The jamb is fixed.
// The door, its latch edge and the handle rotate as one rigid object.
struct FWLGTitleScene
{
    static constexpr double Duration=3.12;
    using V=FVector2D;
    using Ink=FLinearColor;
    V Corner;
    double Scale;
    TArray<FCanvasUVTri> Light;

    struct FHinge
    {
        double Cos,Sin;
        explicit FHinge(double T)
        {
            // The door is seen slightly from the side in the painting.
            const double A=FMath::DegreesToRadians(-18.7+95.*FMath::SmoothStep(.025,.565,T));
            Sin=FMath::Sin(A);
            Cos=FMath::Cos(A);
        }

        // U runs from the free edge to the pin. Positive depth faces the viewer.
        V Project(double U,double Y,double Depth=0.) const
        {
            const double R=282.*(1.-U);
            const double P=1100./(1100.-R*Sin-Depth*Cos);
            return {1340.+(77.-R*Cos+Depth*Sin)*P,460.+(484.*Y-278.)*P};
        }
    };
    V Screen(V P) const { return Corner+P*Scale; }

    void Triangle(V A,V B,V D,Ink X,Ink Y,Ink Z)
    {
        auto& F=Light.AddDefaulted_GetRef();
        F.V0_Pos=Screen(A); F.V1_Pos=Screen(B); F.V2_Pos=Screen(D);
        F.V0_Color=X; F.V1_Color=Y; F.V2_Color=Z;
    }
    void Dab(V P,double X,double Y,Ink Centre,Ink Edge,double Angle=0.,int N=16)
    {
        const V Axis(FMath::Cos(Angle),FMath::Sin(Angle)),Side(-Axis.Y,Axis.X);
        V Last=P+Axis*X;
        for (int I=1;I<=N;++I)
        {
            const double A=2.*UE_DOUBLE_PI*I/N;
            const V Next=P+Axis*(X*FMath::Cos(A))+Side*(Y*FMath::Sin(A));
            Triangle(P,Last,Next,Centre,Edge,Edge);
            Last=Next;
        }
    }
    void Glow(V P,double Radius,float Alpha)
    {
        Dab(P,Radius,Radius,{1.f,.39f,.045f,Alpha},{1.f,.25f,.03f,0.f});
    }

    void Door(UCanvas* C,UTexture2D* Art,const FHinge& Pose,double T)
    {
        // Narrow strips keep the texture perspective-correct on the canvas.
        // The free edge remains visible even when the face is foreshortened.
        TArray<FCanvasUVTri> Panel;
        constexpr int Columns=32;
        Panel.Reserve(2*Columns+2);
        auto Strip=[&](double A,double B,double Z0,double Z1,double S0,double S1,float L,float R)
        {
            const V TL=Screen(Pose.Project(A,0.,Z0)),BL=Screen(Pose.Project(A,1.,Z0));
            const V TR=Screen(Pose.Project(B,0.,Z1)),BR=Screen(Pose.Project(B,1.,Z1));
            const Ink X(L,L*.94f,L*.99f,1.f),Y(R,R*.94f,R*.99f,1.f);
            auto& Left=Panel.AddDefaulted_GetRef();
            Left.V0_Pos=TL; Left.V1_Pos=TR; Left.V2_Pos=BL;
            Left.V0_UV={S0,0.}; Left.V1_UV={S1,0.}; Left.V2_UV={S0,1.};
            Left.V0_Color=X; Left.V1_Color=Y; Left.V2_Color=X;
            auto& Right=Panel.AddDefaulted_GetRef();
            Right.V0_Pos=BL; Right.V1_Pos=TR; Right.V2_Pos=BR;
            Right.V0_UV={S0,1.}; Right.V1_UV={S1,0.}; Right.V2_UV={S1,1.};
            Right.V0_Color=X; Right.V1_Color=Y; Right.V2_Color=Y;
        };
        const float Sun=float(FMath::SmoothStep(.03,.44,T));
        // Thickness extends behind the front face. Only draw the exposed side.
        if (Pose.Project(0.,.5,-14.).X<Pose.Project(0.,.5).X)
            Strip(0.,0.,-14.,0.,.01,.12,.19f,.43f);
        else
            Strip(1.,1.,0.,-14.,.88,.99,.32f,.11f);
        auto Shade=[&](double U)
        {
            const double Edge=FMath::Min(U,1.-U);
            return float((.39+.32*U+.41*Sun*(1.-U))*(.50+.50*FMath::SmoothStep(0.,.075,Edge)));
        };
        for (int I=0;I<Columns;++I)
        {
            const double A=double(I)/Columns,B=double(I+1)/Columns;
            Strip(A,B,0.,0.,A,B,Shade(A),Shade(B));
        }
        C->K2_DrawTriangle(Art,MoveTemp(Panel));

        for (double Y : {.173,.833})
        {
            const V Pin=Pose.Project(1.,Y);
            Dab(Pin,5.,19.,{.23f,.089f,.042f,1.f},{.047f,.012f,.02f,1.f});
            Dab(Pin+V(-.5,0.),2.3,14.,{.94f,.49f,.13f,1.f},{.20f,.065f,.02f,1.f});
        }
        const V Plate=Pose.Project(.082,.53),Knob=Pose.Project(.082,.53,19.);
        const V Stem=Knob-Plate;
        const double Radius=(Pose.Project(.082,.63)-Plate).Size()/48.4;
        Dab(Plate,16.*Radius*FMath::Max(.25,Pose.Cos),18.*Radius,
            {.72f,.31f,.055f,1.f},{.051f,.009f,.009f,1.f});
        Dab(Plate+Stem*.5,Stem.Size()*.56+2.,6.*Radius,
            {.77f,.35f,.04f,1.f},{.11f,.026f,.008f,1.f},FMath::Atan2(Stem.Y,Stem.X));
        Dab(Knob,11.3*Radius,11.7*Radius,{1.f,.54f,.094f,1.f},{.12f,.025f,.008f,1.f},0.,28);
        Dab(Knob-V(2.,3.)*Radius,8.*Radius,7.*Radius,{1.f,.76f,.33f,1.f},{1.f,.43f,.04f,.04f});
        Dab(Knob-V(3.,6.)*Radius,4.*Radius,1.8*Radius,{1.f,.99f,.8f,1.f},{1.f,.78f,.29f,.42f},-.4);
    }

    void Fireflies(double T)
    {
        const V Start[]={{1053.,341.},{965.,435.},{1057.,503.}};
        const V End[]={{1280.,353.},{1243.,431.},{1282.,484.}};
        for (int I=0;I<3;++I)
        {
            const double U=(T-.092-.068*I)/.56;
            if (U<=0. || U>=1.13) continue;
            auto Flight=[&](double F)
            {
                const double Q=FMath::SmoothStep(.16,1.,F);
                const double S=FMath::Sin(F*UE_DOUBLE_PI);
                return Start[I]+(End[I]-Start[I])*Q+
                    V(-104.*FMath::Square(1.-F)*FMath::Square(1.-F)+S*27.*FMath::Sin(9.*F+I),
                      S*47.*FMath::Sin(7.*F+2.*I)+16.*FMath::Cos(11.*F+I));
            };
            const float Fade=float(FMath::SmoothStep(0.,.13,U)*(1.-FMath::SmoothStep(.78,1.,U)));
            for (int J=1;J<=17;++J)
            {
                const double F=U-J*.015;
                if (F<=0. || F>=1.) continue;
                const V P=Flight(F)+V(1.7*FMath::Cos(J*4.),2.2*FMath::Sin(J*2.7));
                const float K=float((1.-J/18.)*(1.-FMath::SmoothStep(.81,1.,F))*FMath::SmoothStep(0.,.095,F));
                Dab(P,2.4,1.8,{1.f,.79f,.18f,K},{1.f,.32f,.01f,.55f*K},J*.6,6);
            }
            if (Fade<=0.f) continue;
            const V P=Flight(U);
            const double Size=(1.-.72*FMath::SmoothStep(.53,1.,U))*(1.-.066*I);
            Glow(P,45.*Size,.30f*Fade);
            Glow(P,23.*Size,.5f*Fade);
            const double Beat=FMath::Sin(115.*U+I);
            for (int Wing=0;Wing<3;++Wing)
            {
                const double A=-2.9+1.25*Wing+Beat*(Wing-1)*.43;
                const double R=(Wing==1 ? 12. : 10.)*Size;
                Dab(P+V(FMath::Cos(A),FMath::Sin(A))*R,R,Size*(4.6+.94*Beat),
                    {1.f,.79f,.34f,.98f*Fade},{1.f,.45f,.13f,.64f*Fade},A,12);
            }
            Dab(P+V(0.,4.)*Size,7.*Size,7.8*Size,{1.f,1.f,.86f,Fade},{1.f,.59f,.08f,Fade});
        }
    }

    static void Draw(UCanvas* C,UTexture2D* Room,UTexture2D* Leaf,double Now,double T)
    {
        const V Centre(C->SizeX*.5,C->SizeY*.5),Size(1672.,941.);
        const double Track=FMath::SmoothStep(.34,1.,T);
        const double K=FMath::Min(C->SizeX/Size.X,C->SizeY/Size.Y)*(1.+1.28*Track);
        FWLGTitleScene Scene{Centre-(Size*.5+(V(1267.,423.)-Size*.5)*Track)*K,K,{}};
        C->K2_DrawTexture(Room,Scene.Corner,Size*K,{0.,0.},{1.,1.},Ink::White,BLEND_Opaque);
        if (!Leaf) return;
        const FHinge Pose(T);
        const double Gap=FMath::Min(Pose.Project(0.,1.).X,Pose.Project(0.,1.,-14.).X);
        const float Bright=float(FMath::SmoothStep(1172.,1335.,Gap));
        if (Bright>0.f)
        {
            // Light spreads over the snow from the exposed part of the threshold.
            const V A(1172.,644.),B(FMath::Clamp(Gap,1172.,1406.),663.);
            const Ink Warm(1.f,.55f,.15f,.57f*Bright),Clear(1.f,.45f,.11f,0.f);
            Scene.Triangle(A,B,{710.,935.},Warm,Warm,Clear);
            Scene.Triangle(B,{1348.,939.},{710.,935.},Warm,Clear,Clear);
            Scene.Dab({1200.,676.},172.,68.,{1.f,.58f,.24f,.46f*Bright},Clear,-.2);
            FWLGIceRim::Paint(C,MoveTemp(Scene.Light));
        }
        Scene.Door(C,Leaf,Pose,T);
        Scene.Fireflies(T);
        for (int I=0;I<52;++I)
        {
            const V P(563.+FMath::Fmod(I*311.,1070.)+19.*FMath::Sin(.82*Now+I),
                      16.+FMath::Fmod(Now*(17.+I%14)+317.*I,906.));
            const float A=float(.31*FMath::SmoothStep(16.,71.,P.Y)*(1.-FMath::SmoothStep(855.,922.,P.Y)));
            Scene.Dab(P,1.+I%3,1.7+I%3,{.92f,.96f,1.f,A},{.81f,.89f,1.f,0.f},.48,7);
        }
        FWLGIceRim::Paint(C,MoveTemp(Scene.Light));
    }
};
