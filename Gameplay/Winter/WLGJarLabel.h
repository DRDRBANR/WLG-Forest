#pragma once
#include "ProceduralMeshComponent.h"

// Both the nib and the wet ink use this path on the curved front of the jar.
// A negative abscissa is a pen lift to the start of the next stroke.
struct FWLGJarLabel
{
    struct FPoint { int X,Y; };
    static constexpr FPoint Path[]={
        {-20,6},{7,6},{6,29},{15,29},{20,26},{20,21},{17,17},{8,17},
        {-24,29},{32,6},{34,6},{40,29},{-27,21},{38,21},
        {-46,6},{45,29},{-46,18},{59,17},{-60,6},{59,29},
        {-66,14},{65,29},{-78,13},{66,21},{71,21},{79,29},
        {-93,16},{89,14},{85,15},{82,19},{82,26},{85,29},{89,28},{93,24},{-94,14},{93,29}
    };
    static constexpr int32 Strokes=UE_ARRAY_COUNT(Path)-1;
    TWeakObjectPtr<UProceduralMeshComponent> Mesh;
    TArray<FVector> P,N;
    TArray<FProcMeshTangent> T;
    TArray<FVector2D> UV;
    double Last=-1.;

    static FVector2D Point(int32 I) { return {double(FMath::Abs(Path[I].X)),double(Path[I].Y)}; }
    static FVector Wrap(FVector2D V, double R)
    {
        const double A=.16+(V.X-50.)*.016;
        return FVector(-R*FMath::Cos(A),R*FMath::Sin(A),7.2+(17.-V.Y)*.103);
    }
    static FVector Tip(double Ink)
    {
        const double F=Strokes*Ink;
        const int32 I=FMath::Min(int32(F),Strokes-1);
        return Wrap(FMath::Lerp(Point(I),Point(I+1),F-I),5.78);
    }
    void Quad(FVector2D A,FVector2D B,FVector2D D,double Radius)
    {
        for (const FVector2D& V : {A-D,A+D,B-D,B+D})
        {
            const FVector At=Wrap(V,Radius);
            P.Add(At);
            N.Add(At.GetSafeNormal2D());
            T.Emplace(FVector(0.,0.,1.),false);
            UV.Add(FVector2D(V.X*.01,V.Y/35.));
        }
    }
    void Write(double Fraction)
    {
        P.Reset(); N.Reset(); T.Reset(); UV.Reset();
        for (int32 I=0; I<Strokes; ++I)
        {
            if (Path[I+1].X<0) continue;
            const FVector2D A=Point(I), B=Point(I+1);
            const FVector2D U=(B-A).GetSafeNormal();
            const double F=FMath::Clamp(Fraction*Strokes-I,0.,1.);
            Quad(A-U*(.76*F),FMath::Lerp(A,B+U*.76,F),FVector2D(-U.Y,U.X)*1.46,5.75);
        }
        Last=Fraction;
    }
    void Build(UProceduralMeshComponent* C, UMaterialInterface* Paper, UMaterialInterface* Ink)
    {
        Mesh=C;
        auto Create=[&](int32 Index, UMaterialInterface* Mat)
        {
            TArray<int32> Faces;
            for (int32 I=0; I<P.Num(); I+=4)
                Faces.Append({I,I+1,I+2,I+2,I+1,I+3});
            C->CreateMeshSection(Index,P,Faces,N,UV,{},T,false);
            C->SetMaterial(Index,Mat);
        };
        for (int32 X=0; X<100; X+=5)
            Quad({double(X),17.5},{double(X+5),17.5},{0.,17.5},5.62);
        Create(0,Paper);
        Write(0.);
        Create(1,Ink);
    }
    void Tick(bool Visible, const FTransform& Jar, double Sticker, double Ink)
    {
        auto* C=Mesh.Get();
        if (!C) return;
        const bool Show=Visible && Sticker>0.;
        if (C->IsVisible()!=Show) C->SetVisibility(Show);
        if (!Show) return;
        const double Lift=1.-Sticker;
        C->SetWorldTransform(FTransform(FRotator(0.,-23.*Lift,11.*Lift),
            FVector(-4.*Lift,12.*Lift,3.*Lift))*Jar);
        if (Ink==Last) return;
        Write(Ink);
        C->UpdateMeshSection(1,P,N,UV,{},T);
    }
};
