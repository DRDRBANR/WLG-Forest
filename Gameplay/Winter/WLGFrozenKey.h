#pragma once

#include "WLGBlizzard.h"
#include "WLGIceRim.h"
#include "WLGStream.h"

// Coordinates are in the same 900-line frame used by the helpers' hands.
// The key can rattle against the ice but cannot bottom out until it breaks.
struct FWLGFrozenKey
{
    using V=FVector2D;
    using Color=FLinearColor;
    const FWLGBlizzard& State;
    const double Scale, Frost, Load, Pressure, Click, Travel, Opacity;
    const V Origin;
    TArray<FCanvasUVTri> Tris;

    static double Stroke(const FWLGBlizzard& Q,double Ice,double Push,double Click)
    {
        const double T=Q.SinceTap;
        const double Tap=Q.Attempts ? FMath::SmoothStep(0.,.055,T)*(1.-FMath::SmoothStep(.055,.218,T)) : 0.;
        // A deep, springy first stroke slowly shrinks to a frozen twitch.
        const double Stuck=Tap*(14.8-13.6*Ice)+Push*5.7;
        return FMath::Lerp(Stuck,18.,Click);
    }

    FWLGFrozenKey(double W,double H,const FWLGBlizzard& Q)
        : State(Q), Scale(FMath::Min(H/900.,W/790.)),
          Frost(Q.Frost()),
          Load(FMath::SmoothStep(0.,FWLGBlizzard::Heave,Q.Strain)),
          Pressure(Q.Joint>0. ? FMath::SmoothStep(0.,.09,Q.SinceTap)*
                   (1.-FMath::SmoothStep(.09,.39,Q.SinceTap))*(1.-.6*Load) : 0.),
          Click(FMath::SmoothStep(.018,.138,Q.Broken)), Travel(Stroke(Q,Frost,.6*Load+Pressure,Click)),
          Opacity(FMath::SmoothStep(0.,.27,Q.Age)*(1.-FMath::SmoothStep(.88,1.21,Q.Broken))),
          Origin(.5*W,.53*H) {}

    V Contact(int I) const
    {
        const double Rest=1.-(.6*Load+Pressure);
        const double Width=75.+6.*Rest-13.*Click;
        return V(I==2 ? 0. : (I ? Width : -Width),Travel+(I==2 ? -74.-7.*Rest+15.*Click : -14.));
    }

    static V Unit(double A) { return {FMath::Cos(A),FMath::Sin(A)}; }
    static Color Tint(uint32 Hex,double A=1.)
    {
        Color C=Color::FromSRGBColor(FColor(uint8(Hex>>16),uint8(Hex>>8),uint8(Hex)));
        C.A=float(A);
        return C;
    }
    void Face(V A,V B,V D,Color I,Color J,Color K)
    {
        auto& T=Tris.AddDefaulted_GetRef();
        T.V0_Pos=Origin+A*Scale; T.V1_Pos=Origin+B*Scale; T.V2_Pos=Origin+D*Scale;
        I.A*=float(Opacity); J.A*=float(Opacity); K.A*=float(Opacity);
        T.V0_Color=I; T.V1_Color=J; T.V2_Color=K;
    }
    void Bar(V A,V B,double Width,Color C,double Tip=1.)
    {
        const V D=(B-A).GetSafeNormal()*(.5*Width);
        const V N(-D.Y,D.X);
        Face(A-N,A+N,B+N*Tip,C,C,C);
        Face(B+N*Tip,B-N*Tip,A-N,C,C,C);
    }
    void Glow(V P,V Radius,Color C)
    {
        Color Fade=C;
        Fade.A=0.f;
        V Last(Radius.X,0.);
        for (int I=1;I<=32;++I)
        {
            const V Next=Unit(I*UE_DOUBLE_PI/16.)*Radius;
            Face(P,P+Last,P+Next,C,Fade,Fade);
            Last=Next;
        }
    }
    void Slab(double Y,double XRadius,double YRadius,double Bevel,Color Top,Color Low)
    {
        const double A=XRadius-Bevel,B=YRadius-Bevel;
        const V P[]={{-A,-YRadius},{A,-YRadius},{XRadius,-B},{XRadius,B},
                     {A,YRadius},{-A,YRadius},{-XRadius,B},{-XRadius,-B}};
        const V O(0.,Y);
        for (int I=0;I<8;++I)
        {
            const V V0=P[I],V1=P[(I+1)%8];
            Face(O,O+V0,O+V1,(Top+Low)*.5f,
                 FMath::Lerp(Top,Low,float(.5+.5*V0.Y/YRadius)),FMath::Lerp(Top,Low,float(.5+.5*V1.Y/YRadius)));
        }
    }

    void Crystal(V Centre)
    {
        const double B=State.Broken;
        const double Ice=Frost*(1.-FMath::SmoothStep(.0,.24,B));
        FRandomStream Seed(10713);
        for (int I=0;I<40;++I)
        {
            const double A=2.*UE_DOUBLE_PI*I/40.;
            const V D=Unit(A), N(-D.Y,D.X);
            const double U=FMath::SmoothStep(.54*Seed.FRand(),.75+.25*Seed.FRand(),Frost);
            const double Furthest=1./FMath::Max(FMath::Abs(D.X)/57.,FMath::Abs(D.Y)/55.);
            const double L=(3.+Seed.FRand()*15.+(D.Y>.8 ? 13. : 0.))*U;
            const double Side=Seed.FRand()*12.-6.;
            const double Fly=FMath::Max(0.,B-.08*Seed.FRand());
            const double Shard=U*(1.-FMath::SmoothStep(.26,.64+.24*Seed.FRand(),Fly));
            const double Spin=Fly*(Seed.FRand()*10.-5.);
            const V O=Centre+D*Furthest+D*(Fly*(144.+271.*Seed.FRand()))+V(0.,Fly*(508.*Fly-106.));
            const V Out=Unit(A+Spin),Across(-Out.Y,Out.X);
            if (Shard<=0.) continue;
            const V Tip=O+Out*L+Across*(Side*U);
            const V Ridge=O-Out*(13.*U);
            const V Left=O-Across*(9.*U),Right=O+Across*(10.*U);
            const Color Bright=Tint(0xeeffff,.97*Shard),Blue=Tint(0x84d8fa,.92*Shard);
            Face(Left,Ridge,Tip,Blue,Tint(0x336d9a,.66*Shard),Bright);
            Face(Right,Ridge,Tip,Bright,Blue,Tint(0xa6ecff,.9*Shard));
            Bar(Left,Tip,1.6,Bright,.3);
            if (I%2 && Ice>0.)
            {
                const V Stem=Centre+D*(Furthest-3.);
                const V Point=Stem-D*(30.*U)+N*Side;
                Bar(Stem,Point,1.9,Tint(0xf6ffff,.86*Ice),.14);
                for (int J=1;J<4;++J)
                {
                    const V Joint=FMath::Lerp(Stem,Point,J*.2);
                    for (int S : {-1,1})
                        Bar(Joint,Joint+(N*S-D)*((7.-J)*U),1.25,Tint(0xf4ffff,.91*Ice),.13);
                }
            }
        }
        // Jagged fractures propagate from four pressure points. A pale lip
        // and a blue occluded edge read clearly against the frozen surface.
        if (Load<=0. || B>.29) return;
        const double Open=1.-FMath::SmoothStep(.07,.29,B);
        for (int I=0;I<5;++I)
        {
            const V D=Unit(I*1.257-.85),N(-D.Y,D.X);
            V Last=Centre+D*63.;
            for (int J=0;J<7;++J)
            {
                const V Next=Centre+D*(54.-9.*J)+N*((Seed.FRand()-.5)*(J==6 ? 0. : 18.));
                const double T=FMath::SmoothStep(J*.108+.05*I,J*.108+.05*I+.13,Load);
                const V To=FMath::Lerp(Last,Next,T);
                if (T>0.)
                {
                    Bar(Last,To,4.*Open,Tint(0x113357,Open),.73);
                    Bar(Last+N*2.,To+N*2.,1.8,Tint(0xffffff,Open),.6);
                    if (J==2 || J==4) Bar(To,To+(N*.8-D)*(T*15.),2.,Tint(0x25587b,Open),.1);
                }
                Last=Next;
            }
        }
    }

    void Draw(UCanvas* C)
    {
        if (Opacity<=0.) return;
        const auto& Q=State;
        FWLGIceRim::Draw(C,Frost,FMath::Clamp(Q.Broken/1.15,0.,1.),Q.Age);
        Tris.Reserve(850);
        const double Ice=Frost*(1.-FMath::SmoothStep(0.,.22,Q.Broken));
        const V Centre(0.,Travel);
        const Color Gold=Tint(0xffc664),Lilac=Tint(0xd0a6ff);
        Glow({0.,28.},{154.,131.},Tint(0x10253d,.53));
        Glow({0.,158.},{336.,85.},Tint(0x102039,.86));
        Glow({0.,156.},{285.,71.},Tint(0x102039,.88));
        // A pair of warm and lilac sparks converge along the lower edge.
        const double Fill=FMath::Lerp(.97*Q.Charge/FWLGBlizzard::Taps,1.,Click);
        for (int S : {-1,1})
        {
            const Color Hue=S<0 ? Gold : Lilac;
            const V A(S*190.,102.),D(-S*188.,0.),End=A+D*Fill;
            Bar(A,A+D,3.,Tint(0x283c55,.68));
            Bar(A,End,3.2,Hue);
            Glow(End,{20.,15.},S<0 ? Tint(0xffba39,.66) : Tint(0xac71ff,.69));
            Face(End+V(0.,-5.),End+V(-5.,0.),End+V(5.,0.),Hue,Hue,Hue);
            Face(End+V(0.,5.), End+V(-5.,0.),End+V(5.,0.),Hue,Hue,Hue);
        }
        Slab(12.,64.,69.,15.,Tint(0x385169),Tint(0x101a2d));
        Slab(18.,60.,60.,12.,Tint(0x6d899a),Tint(0x384965));
        Slab(Travel,60.,57.,13.,Tint(0xffffff),Tint(0x79a4bd));
        Slab(Travel,57.,54.,11.,FMath::Lerp(Tint(0xfffcf4),Tint(0xc5f4ff),float(Ice)),
             FMath::Lerp(Tint(0xd3e2ef),Tint(0x61b1db),float(Ice)));
        if (Click>0.)
        {
            Glow(Centre,{146.,137.},Tint(0xffcf72,.53*Click));
            Slab(Travel,55.,52.,10.,Tint(0xfffceb,Click),Tint(0xffc760,Click));
        }
        FWLGIceRim::Paint(C,MoveTemp(Tris));
        auto Label=[&](const TCHAR* Caption,V P,double H,double Width,Color Ink)
        {
            Ink.A*=float(Opacity);
            WLGStream::Text(C,Caption,Origin+P*Scale,H*Scale,Width*Scale,Ink);
        };
        Label(TEXT("E"),Centre,76.,90.,Tint(0x102940));
        Crystal(Centre);
        // Golden light leaks into the blue crust at each pair of hands.
        for (int I=0;I<3;++I)
        {
            const double T=Q.Assist-I*.185;
            const double Warm=FMath::SmoothStep(.84,1.13,T)*(1.-FMath::SmoothStep(.12,.42,Q.Broken));
            if (Warm<=0.) continue;
            const V P=Contact(I);
            const double Force=.6*Load+Pressure;
            Glow(P,{51.,50.},Tint(0xff9f29,Warm*(.31+.23*Force)));
            Glow(P,{18.,15.},Tint(0xffcd6a,Warm*.84));
            Glow(P,{7.,7.},Tint(0xfff5df,Warm));
            for (int J=0;J<8;++J)
            {
                const double U=FMath::Frac(T*(.89+.065*J)+J*.619);
                const V Spark=P+Unit(J*2.39+I*3.1)*(6.+U*44.);
                Bar(Spark,Spark+V(0.,2.8),2.1,Tint(0xfff0ac,Warm*(1.-U)),.28);
            }
        }
        FWLGIceRim::Paint(C,MoveTemp(Tris));
        Label(Click>.93 ? TEXT("Чаты объединены") : TEXT("Объединить чаты"),{0.,141.},43.,482.,Tint(0xfffbf3));
        if (Click<.93)
            Label(Q.Assist>=Q.Reach ? TEXT("Вместе! Нажимай E") : TEXT("Быстро нажимай E"),
                  {0.,185.},28.,421.,Tint(0xffda90,1.-Click));
    }
};
