#pragma once

#include "CoreMinimal.h"
#include "ProceduralMeshComponent.h"

// Wrist space (cm): +X is the back, +Z points towards the nails.
// The right thumb is at +Y. The hand frame is rigidly attached to the
// object's grip during the carry, even while the player swings the net.
class FWLGGlove
{
    struct FDigit
    {
        double X, Y, Z, Width, Fan;
        double Length[3], Net[3], Radio[3];
    };

    // Knuckles, spread, bone lengths and local joint bends, in degrees.
    // The thumb uses CMC/MCP/IP, the other four fingers MCP/PIP/DIP.
    static constexpr FDigit Pattern[] = {
        {-.24,3.18,10.36,1.065,  5.5, {3.65,2.40,1.79}, {60.,39.,34.}, {52.,40., 6.}},
        {-.09,1.04,10.70,1.085,  2., {4.00,2.52,1.87}, {65.,40.,36.}, {59.,35.,12.}},
        {-.13,-1.05,10.48,1.03, -3., {3.80,2.42,1.75}, {61.,41.,36.}, {59.,39.,10.}},
        {-.35,-3.00, 9.95, .936,-10., {3.12,1.96,1.53}, {54.,35.,32.}, {53.,44.,11.}},
        {-1.05,2.15, 3.65,1.285, 60., {3.35,2.52,2.35}, {70.,12.,-21.},{71.5,22.5,-6.}}
    };

    struct FBone
    {
        FVector End, Back;
    };

    // Solve the actual joints. Fan closes as the fingers wrap around the
    // shaft. The thumb follows the shaft or crosses the speaker grille.
    static void Solve(int32 Digit, double Sign, double Grip, double Relax, double Press, FBone (&Joint)[4],
                      bool Twig = false, bool Net = false)
    {
        const FDigit& D = Pattern[Digit];
        const bool Radio = Sign<0.;
        const bool Thumb = Digit==4;
        const double Delay = Thumb ? .20 : .045*Digit;
        const double Closed = FMath::SmoothStep(Delay,.83+Delay*.85,Grip);
        const double Rest = Relax*(1.-Closed);
        const double Idle[] = {13.+2.*Digit,18.+2.*Digit,11.};
        // Bring the thumb alongside the open hand, then oppose it to the
        // shaft before the remaining fingers curl across it.
        const double Loose = FMath::SmoothStep(0.,.10,Relax)*(1.-FMath::SmoothStep(0.,.26,Grip));
        const double OpenThumb[] = {70.-47.*Loose,17.-12.*Loose,11.-13.*Loose};
        // A 15 mm twig sits between the distal pads and the opposing thumb.
        // Keep the same phalanx lengths as for the much thicker net handle.
        static constexpr double TwigBend[][3] = {
            {50.,68.,42.}, {53.5,73.,43.}, {52.,69.,42.}, {36.5,59.,38.}, {35.,-9.,-18.}
        };
        static constexpr double TwigThumb[] = {51.,4.,-3.}, TwigSpread[] = {44.,-17.,-43.};
        // Oppose the four curled fingers. The thumb crosses the upper
        // winding and bends toward the index pad instead of pointing out.
        static constexpr double NetThumb[]={69.,15.,-17.}, NetFan[]={23.,6.,-17.};
        const bool GuidingThumb=Net && Thumb && !Radio && !Twig;
        // The left thumb rests on the speaker grille below the LCD.
        const double ThumbFan[] = {Radio ? -5. : 31.,Radio ? -15. : -8.,Radio ? 4. : -40.};
        Joint[0] = {FVector(D.X,Sign*D.Y,D.Z),FVector(1.,0.,0.)};
        double Bend = 0.;
        for (int32 I=0; I<3; ++I)
        {
            const double Target = GuidingThumb ? NetThumb[I] : Twig ? TwigBend[Digit][I] : Radio ? D.Radio[I] : D.Net[I];
            const double Open = Twig ? TwigThumb[I] : OpenThumb[I];
            Bend += Closed*Target + (Thumb ? (1.-Closed)*Open : Rest*Idle[I]);
            if (I==1 && Thumb) Bend -= Press*Closed*(Radio ? 1.5 : 5.);
            if (I==0 && !Thumb) Bend += Press*Closed*.8;
            const double Fan = Thumb ? D.Fan-Loose*(10.+I*10.) : D.Fan;
            const double ThumbTarget = GuidingThumb ? NetFan[I] : Twig ? TwigSpread[I] : ThumbFan[I];
            const double Spread = FMath::Lerp(Fan*(1.-.55*Rest),Thumb ? ThumbTarget : 0.,Closed);
            const double A = Bend*(UE_DOUBLE_PI/180.);
            const double B = Sign*Spread*(UE_DOUBLE_PI/180.);
            const double C = FMath::Cos(A), S = FMath::Sin(A), F = FMath::Cos(B);
            const FVector Along(-S*F,FMath::Sin(B),C*F);
            Joint[I+1] = {Joint[I].End + D.Length[I]*Along,FVector(C,0.,S)};
        }
    }

    // Store two strips per digit. Topology, UVs and
    // material slots stay fixed. Only moving vertices are sent to the GPU.
    static constexpr int32 Half = 12, Rows = 31, Columns = Half+1;
    static constexpr int32 VertexCount = Rows*Columns*UE_ARRAY_COUNT(Pattern);
    struct FStrip
    {
        TArray<FVector> P, N;
        TArray<FProcMeshTangent> T;
    };
    FStrip Strip[2];
    FVector2D Circle[2*Half];
    TWeakObjectPtr<UProceduralMeshComponent> Mesh;
    double LastGrip = -1., LastRelax = -1., LastPress = -1.;
    bool WasPinched = false, HeldTwig = false, HeldNet = false;

    void Skin(int32 Digit, const FBone (&Joint)[4])
    {
        // A rounded bend through each knuckle instead of rigid capsules.
        // Centre tangents are shared by both adjoining Hermite segments.
        const FDigit& D = Pattern[Digit];
        FVector Axis[4];
        for (int32 I=0; I<4; ++I)
            Axis[I] = (Joint[FMath::Min(3,I+1)].End-Joint[FMath::Max(0,I-1)].End).GetSafeNormal();
        const int32 Base = Digit*Rows*Columns;
        for (int32 Row=0; Row<Rows; ++Row)
        {
            const int32 I = FMath::Min(Row/10,2);
            // Distribute the last five rings by angle so that the tangent
            // rounds over at the fingertip instead of ending in a cone.
            const double TipAngle = FMath::Max(0.,(Row-25.)*UE_DOUBLE_PI*.1);
            const double T = Row>25 ? .5+.5*FMath::Sin(TipAngle) : Row*.1-I, U = 1.-T;
            const FVector V = Joint[I+1].End - Joint[I].End;
            const FVector A = Axis[I]*D.Length[I], B = Axis[I+1]*D.Length[I];
            const FVector Center = Joint[I].End + T*T*(3.-2.*T)*V + T*U*(U*A-T*B);
            const FVector Along = (6.*T*U*V + U*(1.-3.*T)*A + T*(3.*T-2.)*B).GetSafeNormal();
            const FVector Guide = FMath::Lerp(Joint[I].Back,Joint[I+1].Back,T);
            const FVector Side = FVector::CrossProduct(Along,Guide).GetSafeNormal();
            const FVector Top = FVector::CrossProduct(Side,Along);
            // The thumbnail faces the radial side. Roll the first metacarpal
            // with opposition, independently of flexion at the IP joint.
            const double Twist = Digit==4 ? (Joint[0].End.Y>0. ? 1. : -1.)*
                (.96+1.26*FMath::SmoothStep(.1,.98,LastGrip))*FMath::SmoothStep(0.,15.,double(Row)) : 0.;
            const FVector Back = Top*FMath::Cos(Twist)+Side*FMath::Sin(Twist);
            const FVector Across = Side*FMath::Cos(Twist)-Top*FMath::Sin(Twist);
            auto Bulge = [Row](double At, double Length)
            {
                return FMath::Square(FMath::Max(0.,1.-FMath::Square((Row-At)/Length)));
            };
            const double PIP = Bulge(10.,3.6), DIP = Bulge(20.,3.);
            const double Pad = Bulge(5.,4.)+.83*Bulge(15.,4.)+Bulge(25.,5.);
            const double Fold = Bulge(9.,1.22)+Bulge(11.,1.18)+.78*Bulge(20.,1.17);
            const double Cap = Row==Rows-1 ? 0. : FMath::Cos(TipAngle);
            const double Width = .94-.0091*Row+.084*PIP+.072*DIP+.045*Bulge(25.,3.8)
                +(Digit==4 ? .19 : .09)*(1.-FMath::SmoothStep(0.,7.,double(Row)));
            const double Depth = 1.02-.006*Row;
            for (int32 J=0; J<2*Half; ++J)
            {
                const double C = Circle[J].X, S = Circle[J].Y;
                // Flatter dorsal planes, convex pads and short transverse
                // creases only on the palm side. Keep the grip line loaded.
                const double Dorsal = Depth-.14+.065*PIP+.052*DIP-.043*Bulge(24.,5.)+.21*S*S;
                const double Volar = Depth-.032+.04*Pad-.055*Fold*C*C;
                const double X = Digit==4 ? Depth+.053+.032*Pad : C>0. ? Dorsal : Volar;
                const FVector Vertex = Center + (D.Width*Cap)*(C*X*Back + S*Width*Across);
                const int32 Index = Base + Row*Columns;
                Strip[J/Half].P[Index+J%Half] = Vertex;
                if (J%Half==0) Strip[1-J/Half].P[Index+Half] = Vertex;
            }
        }
        // Smooth over the material boundaries and shaded folds, including
        // the fingertip. Both edges share exactly the same normal.
        for (int32 Row=0; Row<Rows; ++Row)
            for (int32 Side=0; Side<2; ++Side)
                for (int32 Col=0; Col<=Half; ++Col)
                {
                    FStrip& Part = Strip[Side];
                    const int32 K = Base+Row*Columns+Col;
                    if (Row==Rows-1)
                    {
                        Part.N[K] = Axis[3];
                        Part.T[K] = Part.T[K-Columns];
                        continue;
                    }
                    const FVector L = Col ? Part.P[K-1] : Strip[1-Side].P[K+Half-1];
                    const FVector R = Col<Half ? Part.P[K+1] : Strip[1-Side].P[K-Half+1];
                    const FVector Along = Part.P[K+Columns]-Part.P[Row ? K-Columns : K];
                    const FVector Across = (R-L).GetSafeNormal();
                    Part.N[K] = FVector::CrossProduct(Across,Along).GetSafeNormal();
                    Part.T[K] = FProcMeshTangent(Across,false);
                }
    }

public:
    // The metacarpals share one surface with all five digits. Each web
    // closes on one common vertex of the palmar and dorsal arcs. A separate
    // opening in the radial edge leads into the saddle of the thumb.
    static constexpr int32 Girth=8*Half, Knuckles=16, PalmCount=(Knuckles+1)*Girth;
    FStrip Palm;

    static int32 Index(int32 R, int32 C)
    {
        return R*Girth+(C+Girth)%Girth;
    }

    static int32 ThumbEdge(int32 J, int32 Side)
    {
        const int32 C = Side>0 ? Girth/2+3 : -3;
        if (J<=4) return Index(5+Side*2,C-Side*J);
        if (J<=8) return Index(5+Side*(6-J),C-Side*4);
        if (J<=16) return Index(5-Side*2,C+Side*(J-12));
        if (J<=20) return Index(5+Side*(J-18),C+Side*4);
        return Index(5+Side*2,C+Side*(24-J));
    }

    void PalmPose(double Sign)
    {
        const int32 Side = Sign>0. ? 1 : -1;
        const double Curl = FMath::SmoothStep(0.,1.,LastGrip);
        // Height, half breadth and half depth at the wrist and metacarpus.
        static constexpr double Z[] = {-2.,-.3,1.,2.,3.45,4.9,6.35,7.65,8.05,8.4};
        static constexpr double B[] = {2.94,3.04,3.13,3.26,3.48,3.77,3.94,4.05,4.09,4.11};
        static constexpr double H[] = {1.86,1.81,1.77,1.79,1.83,1.78,1.65,1.50,1.44,1.38};
        for (int32 C=0; C<Girth; ++C)
        {
            const int32 Block=C/Half, Arc=Block/4, J=C%Half;
            const int32 F = Arc ? 7-Block : Block;
            const int32 Digit = Side>0 ? 3-F : F;
            const double U = ((Arc ? Girth-C : C)-24.)/24.;
            const double Y = .67*U+.33*FMath::Sin(U*UE_DOUBLE_PI*.5);
            const double X = (Arc ? -1. : 1.)*FMath::Sqrt(FMath::Max(0.,1.-Y*Y))*(1.+.45*Y*Y);
            for (int32 R=0; R<=9; ++R)
            {
                const double Radial = Y*Sign, Level = Z[R];
                const double Thenar = FMath::Max(0.,1.-FMath::Square((Radial-.58)/.63)
                    -FMath::Square((Level-4.)/4.7));
                const double Heel = FMath::Max(0.,1.-FMath::Square((Radial+.66)/.46)
                    -FMath::Square((Level-4.9)/5.));
                const double Arch = FMath::SmoothStep(1.,8.,Level);
                const double Ridge = FMath::Cos(3.*B[R]*Y+UE_DOUBLE_PI);
                const double Tissue = Arc ? (.63+.2*Curl)*Thenar+.37*Heel-.26*Arch*(1.-Y*Y) :
                    .083*Ridge*Arch;
                const double Hollow = (.23+.25*Curl)*Arch*Y*Y;
                const double Fold = Arc && R==7 ? .083*(1.-Y*Y) : 0.;
                Palm.P[Index(R,C)] = FVector(X*(H[R]+Tissue-Fold)-Hollow,B[R]*Y,
                    Level+(Arc ? .48*Radial*Arch : 0.));
            }
            const auto& D=Pattern[Digit];
            const int32 K=Digit*Rows*Columns+J;
            const double S = Circle[Arc*Half+J].Y, A = Circle[Arc*Half+J].X;
            const bool Inside = (Block%4)!=0;
            const double Web = FMath::Square(S*S);
            FVector Root(D.X+A*(Arc ? 1.18 : 1.37),Sign*D.Y+S*1.04,
                D.Z+(Arc ? .26 : -.49)+Web*(Arc ? .46 : 1.18));
            if (J==0)
            {
                if (Inside)
                {
                    const auto& Adjacent = Pattern[Digit+(Arc ? -Side : Side)];
                    Root=FVector(-.19-.53*Curl,Sign*(Adjacent.Y+D.Y)*.5,
                                  (Adjacent.Z+D.Z)*.5+.71-.41*Curl);
                }
                else Root=FVector(D.X-.29*Curl,Sign*D.Y+S*D.Width,D.Z-.16);
            }
            else
            {
                Root.X -= Curl*(.49*Web+(Arc ? .25 : 0.));
                Root.Z -= Curl*(.58*Web+(Arc ? .57 : 0.));
            }
            // Fair the bases into the first knuckles without a transverse seam.
            const FVector Lower = Palm.P[Index(9,C)];
            for (int32 R=10; R<=Knuckles; ++R)
            {
                const double T = (R-9.)/(Knuckles-9.);
                const double Blend = T*T*(2.-T);
                const double Swell = T*(1.-T)*(.66+.26*Curl)*(1.-Web);
                Palm.P[Index(R,C)] = FVector(FMath::Lerp(Lower.X,Root.X,Blend)+Swell*A,
                    FMath::Lerp(Lower.Y,Root.Y,Blend),FMath::Lerp(Lower.Z,Root.Z,T));
            }
            auto& StripSide=Strip[Arc];
            const FVector Tip=StripSide.P[K+5*Columns];
            const FVector Guide=StripSide.P[K+3*Columns];
            for (int32 R=0; R<5; ++R)
            {
                const double T=R/5.;
                const FVector V=Root*((1.-T)*(1.-T))+2.*(1.-T)*T*Guide+Tip*(T*T);
                StripSide.P[K+R*Columns]=V;
                if (!J) Strip[1-Arc].P[K+R*Columns+Half]=V;
            }
        }
        // Curve from the thick pad at the wrist through the thumb web to
        // the first joint. Keep the web pliable as the thumb crosses over.
        for (int32 J=0; J<2*Half; ++J)
        {
            const int32 Arc=J/Half, K=4*Rows*Columns+J%Half;
            const FVector Root = Palm.P[ThumbEdge(J,Side)];
            auto& Part=Strip[Arc];
            const FVector End=Part.P[K+11*Columns];
            const FVector Mid=Part.P[K+7*Columns];
            for (int32 R=0; R<11; ++R)
            {
                const double T=R/11.;
                const FVector P=Root*((1.-T)*(1.-T))+2.*(1.-T)*T*Mid+End*(T*T);
                Part.P[K+R*Columns]=P;
                if (J%Half==0) Strip[1-Arc].P[K+R*Columns+Half]=P;
            }
        }
        // Fair the thenar pad and first web across the shared boundary.
        // Average along the perimeter and across to the two connected rings.
        for (int32 Pass=0; Pass<3; ++Pass)
        {
            FVector Fair[2*Half];
            for (int32 J=0; J<2*Half; ++J)
            {
                const int32 P=ThumbEdge(J,Side);
                const int32 K=(4*Rows+1)*Columns+J%Half;
                const auto& Part=Strip[J/Half];
                const int32 DC = (J>=4 && J<=8) ? -Side : (J>=16 && J<=20) ? Side : 0;
                const int32 DR = J<=4 || J>=20 ? Side : (J>=8 && J<=16) ? -Side : 0;
                const FVector Outside=Palm.P[Index(P/Girth+DR,P%Girth+DC)];
                Fair[J]=.24*Palm.P[P]+.19*(Outside+Part.P[K]+
                    Palm.P[ThumbEdge((J+1)%(2*Half),Side)]+Palm.P[ThumbEdge((J+2*Half-1)%(2*Half),Side)]);
            }
            for (int32 J=0; J<2*Half; ++J)
            {
                const int32 P=ThumbEdge(J,Side);
                const int32 Arc=J/Half, K=4*Rows*Columns+J%Half;
                auto& Part=Strip[Arc];
                Palm.P[P]=Part.P[K]=Fair[J];
                for (int32 R=1; R<=5; ++R)
                {
                    const int32 V=K+R*Columns;
                    Part.P[V]=.36*Part.P[V]+.32*(Part.P[V-Columns]+Part.P[V+Columns]);
                }
                if (J%Half==0)
                    for (int32 R=0; R<=5; ++R)
                        Strip[1-Arc].P[K+R*Columns+Half]=Part.P[K+R*Columns];
            }
        }
        for (int32 I=0; I<PalmCount; ++I)
        {
            const int32 C=I%Girth, R=I/Girth;
            const FVector T=(Palm.P[Index(R,C+1)]-Palm.P[Index(R,C-1)]).GetSafeNormal();
            const FVector V=Palm.P[FMath::Min(Knuckles,R+1)*Girth+C]-Palm.P[FMath::Max(0,R-1)*Girth+C];
            Palm.N[I]=FVector::CrossProduct(T,V).GetSafeNormal();
            Palm.T[I]=FProcMeshTangent(T,false);
        }
        for (int32 Digit=0; Digit<5; ++Digit)
            for (int32 J=0; J<2*Half; ++J)
            {
                const int32 Arc=J/Half, Col=J%Half, F=Side>0 ? 3-Digit : Digit;
                const int32 Joint = Digit==4 ? ThumbEdge(J,Side) :
                    Index(Knuckles,(Arc ? 7-F : F)*Half+Col);
                for (int32 R=0;R<=(Digit==4 ? 11 : 5);++R)
                {
                    const int32 K=(Digit*Rows+R)*Columns+Col;
                    auto& Part=Strip[Arc];
                    const auto L=Col ? Part.P[K-1] : Strip[1-Arc].P[K+Half-1];
                    const FVector T=(Part.P[K+1]-L).GetSafeNormal();
                    const FVector V=Part.P[K+Columns]-Part.P[R ? K-Columns : K];
                    const FVector N=FVector::CrossProduct(T,V).GetSafeNormal();
                    Part.N[K]=R ? N : (Palm.N[Joint]+N).GetSafeNormal();
                    if (!R) Palm.N[Joint]=Part.N[K];
                    Part.T[K]=FProcMeshTangent(T,false);
                    if (!Col)
                    {
                        Strip[1-Arc].N[K+Half]=Part.N[K];
                        Strip[1-Arc].T[K+Half]=Part.T[K];
                    }
                }
            }
    }
    // A small rounded nail surface follows the distal phalanx. Reuse the
    // corresponding skin normals so the detail follows even a tight grip.
    FStrip Nails;
    bool Covered = false;
    void NailPose()
    {
        int32 K = 0;
        for (int32 Digit=0; Digit<int32(UE_ARRAY_COUNT(Pattern)); ++Digit)
            for (int32 Row=21; Row<=28; ++Row)
                for (int32 Col=3; Col<=9; ++Col,++K)
                {
                    const int32 V = (Digit*Rows+Row)*Columns + Col;
                    const double U = (Col-6)/3.;
                    const double T = (Row-24.5)/3.5;
                    const int32 Center = V+6-Col;
                    const double Width = .87-.32*FMath::Square(T*T);
                    Nails.N[K] = Strip[0].N[V];
                    Nails.T[K] = Strip[0].T[V];
                    Nails.P[K] = FMath::Lerp(Strip[0].P[Center],Strip[0].P[V],Width) +
                        Nails.N[K]*(.029+.042*(1.-U*U));
                }
    }

    // Inside a mitten each digit still curls independently. Span the four
    // fingers with one knit shell, keeping the thumb in its own pocket.
    FStrip Wool;
    static constexpr int32 Circumference = 40, ShellCount = Circumference*Rows;
    void Drape(double Sign)
    {
        for (int32 Row=0; Row<Rows; ++Row)
        {
            FVector Center[4], Back[4];
            for (int32 I=0; I<4; ++I)
            {
                const int32 V = ((Sign>0. ? 3-I : I)*Rows+Row)*Columns + Half/2;
                Center[I] = (Strip[0].P[V]+Strip[1].P[V])*.5;
                Back[I] = Strip[0].N[V];
                if (Row>24) Back[I] = Strip[0].N[V-(Row-24)*Columns];
            }
            const FVector Middle = (Center[1]+Center[2])*.5;
            const double R = Row/30.;
            const double Cap = FMath::Sqrt(1.-FMath::Square(FMath::Clamp((R-.71)/.29,0.,1.)));
            // At a folded knuckle the outside stretches and the loose
            // material gathers into diagonal folds. Keep the grip side thin.
            for (int32 J=0; J<Circumference; ++J)
            {
                const double A = 2.*UE_DOUBLE_PI*J/Circumference;
                const double S = FMath::Sin(A), C = FMath::Cos(A);
                const double U = 1.5+1.5*S;
                const int32 I = FMath::Min(2,int32(U));
                const FVector Across = (Center[3]-Center[0]).GetSafeNormal();
                const FVector P = FMath::Lerp(Center[I],Center[I+1],U-I) + Across*S*.91;
                const FVector N = FMath::Lerp(Back[I],Back[I+1],U-I).GetSafeNormal();
                const double Wrinkles = (.045+.072*LastGrip)*FMath::Cos(42.*R+2.6*S)*
                    (1.-FMath::SmoothStep(.38,.77,R));
                // Narrow raised welts down both sides, with the knit ribs
                // flattening towards the contact surface and stretched tip.
                const double Rib = .027*FMath::Cos(12.*A+.32*FMath::Sin(40.*R))*(1.-R);
                const double Welt = .048*FMath::Square(FMath::Square(S*S));
                const double Thickness = C>0. ? 1.64-.38*R+Wrinkles+Rib : 1.04-.15*R+.18*Wrinkles;
                Wool.P[Row*Circumference+J] = Middle+Cap*((P-Middle)+
                    N*(Thickness*C*(1.+.42*S*S))+Across*(Welt*S));
            }
        }
        for (int32 I=0; I<ShellCount; ++I)
        {
            const int32 J = I%Circumference, Start = I-J;
            const int32 K = I>=ShellCount-Circumference ? I-Circumference : I;
            const int32 Ring = K-J;
            const FVector T = (Wool.P[Ring+(J+1)%Circumference]-
                Wool.P[Ring+(J+Circumference-1)%Circumference]).GetSafeNormal();
            const FVector Along = Wool.P[K+Circumference]-Wool.P[K>=Circumference ? K-Circumference : K];
            Wool.N[I] = Start==ShellCount-Circumference ? Strip[0].N[Rows*Columns*2-1] :
                FVector::CrossProduct(T,Along).GetSafeNormal();
            Wool.T[I] = FProcMeshTangent(T,false);
        }
        for (int32 HalfIndex=0; HalfIndex<2; ++HalfIndex)
            for (int32 I=0; I<Rows*Columns; ++I)
            {
                const int32 K = ShellCount+HalfIndex*Rows*Columns+I;
                const int32 J = 4*Rows*Columns+I;
                const auto& Thumb = Strip[HalfIndex];
                const int32 Col = (HalfIndex*Half+I%Columns)%(2*Half);
                const double Loft = I/Columns==Rows-1 ? .05 : .05+.04*Circle[Col].X;
                Wool.P[K] = Thumb.P[J]+Thumb.N[J]*Loft;
                Wool.N[K] = Thumb.N[J];
                Wool.T[K] = Thumb.T[J];
            }
    }

    static int32 ThumbStart() { return ShellCount; }

    void Wear(UMaterialInterface* Knit)
    {
        const bool Wearing = Knit!=nullptr;
        if (!Mesh.IsValid() || Covered==Wearing) return;
        for (int32 I=0; I<3; ++I) Mesh->SetMeshSectionVisible(I,!Wearing);
        Mesh->SetMeshSectionVisible(4,!Wearing);
        if (Wearing) Mesh->SetMaterial(3,Knit);
        Mesh->SetMeshSectionVisible(3,Wearing);
        LastGrip = -1.;
        Covered = Wearing;
    }

    void Build(UProceduralMeshComponent* Component, double Sign, UMaterialInterface* SkinMat, UMaterialInterface* NailMat)
    {
        Mesh = Component;
        for (int32 J=0; J<2*Half; ++J)
        {
            const double A = UE_DOUBLE_PI*(double(J)/Half-.5);
            Circle[J] = FVector2D(FMath::Cos(A),FMath::Sin(A));
        }
        TArray<int32> Triangles;
        TArray<FVector2D> UV;
        for (int32 I=0; I<VertexCount; ++I)
        {
            const int32 Col = I%Columns, Row = (I/Columns)%Rows;
            UV.Add(FVector2D(.21*Col/Half,.018*Row));
            if (Col<Half && Row<Rows-1)
            {
                Triangles.Append({I,I+Columns,I+1});
                if (Row<Rows-2) Triangles.Append({I+1,I+Columns,I+Columns+1});
            }
        }
        for (auto& Part : Strip)
        {
            Part.P.SetNumUninitialized(VertexCount);
            Part.N.SetNumUninitialized(VertexCount);
            Part.T.SetNum(VertexCount);
        }
        Pose(Sign,0.,.75,0.,true);
        Palm.P.SetNumUninitialized(PalmCount);
        Palm.N.SetNumUninitialized(PalmCount);
        Palm.T.SetNum(PalmCount);
        PalmPose(Sign);
        for (int32 Side=0; Side<2; ++Side)
        {
            const FStrip& Part = Strip[Side];
            Component->SetMaterial(Side,SkinMat);
            Component->CreateMeshSection(Side,Part.P,Triangles,Part.N,UV,{},Part.T,false);
        }
        Triangles.Reset();
        UV.Reset();
        constexpr int32 Count = UE_ARRAY_COUNT(Pattern)*8*7;
        Nails.P.SetNumUninitialized(Count);
        Nails.N.SetNumUninitialized(Count);
        Nails.T.SetNum(Count);
        NailPose();
        for (int32 I=0; I<Count; ++I)
        {
            const int32 Row = (I/7)%8, Col = I%7;
            UV.Add(FVector2D(Col/6.,Row/7.));
            if (Row<7 && Col<6) Triangles.Append({I,I+7,I+1,I+1,I+7,I+8});
        }
        Component->SetMaterial(2,NailMat);
        Component->CreateMeshSection(2,Nails.P,Triangles,Nails.N,UV,{},Nails.T,false);
        Triangles.Reset();
        UV.Reset();
        const int32 Total = ShellCount+2*Rows*Columns;
        Wool.P.SetNumUninitialized(Total);
        Wool.N.SetNumUninitialized(Total);
        Wool.T.SetNum(Total);
        Drape(Sign);
        for (int32 I=0; I<Total; ++I)
        {
            const bool Hood = I<ShellCount;
            const int32 Width = Hood ? Circumference : Columns;
            const int32 Col = (Hood ? I : I-ShellCount)%Width;
            const int32 Row = ((Hood ? I : I-ShellCount)/Width)%Rows;
            UV.Add(FVector2D(double(Col)/Width,double(Row)/Rows));
            if (Row>=Rows-1 || (!Hood && Col==Width-1)) continue;
            const int32 Next = I-Col+(Col+1)%Width;
            Triangles.Append({I,I+Width,Next});
            if (Row<Rows-2) Triangles.Append({Next,I+Width,Next+Width});
        }
        Component->SetMaterial(3,SkinMat);
        Component->CreateMeshSection(3,Wool.P,Triangles,Wool.N,UV,{},Wool.T,false);
        Component->SetMeshSectionVisible(3,false);
        Triangles.Reset();
        UV.Reset();
        const int32 Hole = ThumbEdge(0,Sign>0. ? 1 : -1)%Girth;
        for (int32 I=0; I<PalmCount; ++I)
        {
            const int32 C=I%Girth, R=I/Girth;
            UV.Add(FVector2D(double(C)/Girth,double(R)/Knuckles));
            if (R==Knuckles || (R>=3 && R<7 && (C-Hole+4+Girth)%Girth<8)) continue;
            const int32 Next=Index(R,C+1);
            Triangles.Append({I,I+Girth,Next,Next,I+Girth,Next+Girth});
        }
        Component->SetMaterial(4,SkinMat);
        Component->CreateMeshSection(4,Palm.P,Triangles,Palm.N,UV,{},Palm.T,false);
    }

    void Pose(double Sign, double Grip, double Relax, double Press, bool Initial = false, bool Pinch = false,
              bool Twig = false, bool Net = false)
    {
        if (!Mesh.IsValid() || (Pinch==WasPinched && Twig==HeldTwig && Net==HeldNet && FMath::Abs(Grip-LastGrip)<.001 && FMath::Abs(Relax-LastRelax)<.002 &&
                                FMath::Abs(Press-LastPress)<.002)) return;
        WasPinched = Pinch;
        HeldTwig = Twig;
        HeldNet = Net;
        LastGrip = Grip;
        LastRelax = Relax;
        LastPress = Press;
        for (int32 I=0; I<int32(UE_ARRAY_COUNT(Pattern)); ++I)
        {
            FBone Joint[4];
            Solve(I,Sign,Grip,Relax,Press,Joint,Twig,Net);
            if (Pinch && (I==0 || I==4))
            {
                // Oppose the thumb and index pads at the wing. Retain the
                // original lengths of all three bones in each digit.
                constexpr double Angles[2][3]={{55.,116.,158.},{52.,41.,20.}};
                constexpr double Fan[2][3]={{1.,1.,1.},{26.,1.,-11.}};
                for (int32 J=0; J<3; ++J)
                {
                    const double A=FMath::DegreesToRadians(Angles[I==4][J]);
                    const double B=FMath::DegreesToRadians(Fan[I==4][J])*Sign;
                    const double C=FMath::Cos(A), S=FMath::Sin(A), F=FMath::Cos(B);
                    Joint[J+1]={Joint[J].End+Pattern[I].Length[J]*FVector(-S*F,FMath::Sin(B),C*F),
                                FVector(C,0.,S)};
                }
            }
            Skin(I,Joint);
        }
        if (Initial) return;
        PalmPose(Sign);
        if (Covered)
        {
            Drape(Sign);
            Mesh->UpdateMeshSection(3,Wool.P,Wool.N,{},{},Wool.T);
            return;
        }
        Mesh->UpdateMeshSection(4,Palm.P,Palm.N,{},{},Palm.T);
        NailPose();
        Mesh->UpdateMeshSection(2,Nails.P,Nails.N,{},{},Nails.T);
        for (int32 Side=0; Side<2; ++Side)
        {
            const FStrip& Part = Strip[Side];
            Mesh->UpdateMeshSection(Side,Part.P,Part.N,{},{},Part.T);
        }
    }
};
