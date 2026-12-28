#pragma once

#include "CoreMinimal.h"
#include "Engine/StaticMesh.h"
#include "MeshDescription.h"
#include "ProceduralMeshComponent.h"
#include "StaticMeshAttributes.h"

// Local +Z runs from FX_Wrist to the tips, +X is the back of the hand.
// The 4.6 cm ribbed cuff and its FX_Peg point stay rigid in the carrier's grip.
class FWLGFlyingMitten
{
    struct FChain
    {
        static constexpr int32 Count = 7;
        static constexpr double Cuff = 4.6, Length = 2.25;
        // One overdamped bending mode for the whole piece of heavy knit.
        // The seven spans sample its shape, they are not independent springs.
        FVector P[Count+1];
        FVector Down = FVector(0.,0.,-1.);
        FVector Bend = FVector::ZeroVector, LastAxis = FVector::UpVector;
        bool Fresh = true;

        void Reset(FVector Root, FVector Axis, double Scale)
        {
            LastAxis = Axis;
            Fresh = true;
            for (int32 I=0; I<=Count; ++I) P[I] = Root + Axis*(Scale*Length*I);
        }

        void Step(FVector Root, FVector Axis, FVector Back, double Scale, double Dt, double OnHand)
        {
            if (Dt<=0. || Scale<.001) return;
            const double Span = Length*Scale;
            const auto Lateral = [Axis](FVector V)
            {
                return V-Axis*FVector::DotProduct(V,Axis);
            };
            // The broad face folds more easily than the reinforced side seams.
            const FVector Rest = Lateral(Down*.63+Back*(.26*FVector::DotProduct(Down,Back)));
            // Integrate the decay analytically, including cuff displacement over
            // this interval. At rest the error only decreases, with no rebound.
            const double RateDt = 20.*Dt;
            const double Decay = FMath::Exp(-RateDt);
            const FVector Drag = Lateral((Root-P[0])*(1.1/(Count*Span))+(Axis-LastAxis)*.68);
            Bend = Fresh ? Rest : (Rest+(Lateral(Bend)-Rest)*Decay-
                Drag*((1.-Decay)/RateDt)).GetClampedToMaxSize(.91);
            LastAxis = Axis;
            Fresh = false;
            P[0] = Root;
            for (int32 I=1; I<=Count; ++I)
            {
                const double U = (I-.5)/Count;
                // Most curvature sits at the cuff. The embroidered panel and
                // rounded end turn together. Preserve arc length during fitting.
                const double Pin = FMath::SmoothStep(.70*(I-1)/Count,.25+.75*I/Count,OnHand);
                const FVector Tangent = (Axis+Bend*(U*(2.-U)*(1.-Pin))).GetSafeNormal();
                P[I] = P[I-1]+Tangent*Span;
            }
        }
    };

    struct FSample
    {
        FVector P, X, Y;
        FVector At(double A, double B) const { return P+X*A+Y*B; }
    };
    struct FVertex
    {
        FVector P, N, T;
        FVector2D UV;
        bool Flip;
        bool Thumb = false;
    };
    struct FSection
    {
        TArray<FVertex> Rest, Fist;
        TArray<FVector> P, N;
        TArray<FProcMeshTangent> T;

        // The two pockets can share one material after import. Find the
        // connected island extending past the palm once, before animation.
        void MarkThumb(const TArray<int32>& Triangles)
        {
            TArray<int32> Parent;
            // End caps have separate UVs and normals. Weld positions only
            // in the connectivity table so the shading seams stay intact.
            TMap<FVector,int32> At;
            for (int32 I=0; I<Rest.Num(); ++I)
            {
                if (const int32* Match=At.Find(Rest[I].P)) Parent.Add(*Match);
                else { At.Add(Rest[I].P,I); Parent.Add(I); }
            }
            auto Root = [&Parent](int32 I)
            {
                while (I!=Parent[I])
                {
                    Parent[I]=Parent[Parent[I]];
                    I=Parent[I];
                }
                return I;
            };
            for (int32 I=0; I<Triangles.Num(); I+=3)
            {
                const int32 A=Root(Triangles[I]);
                Parent[Root(Triangles[I+1])]=A;
                Parent[Root(Triangles[I+2])]=A;
            }
            for (int32 I=0; I<Rest.Num(); ++I)
                if (FMath::Abs(Rest[I].P.Y)>6.25) Rest[Root(I)].Thumb=true;
            for (int32 I=0; I<Rest.Num(); ++I) Rest[I].Thumb=Rest[Root(I)].Thumb;
        }

        // On the BlueHour source the upper knots and top snowflake stitch
        // start under the knit. Seat them on the curved face once, so they
        // cannot blink in and out as the panel turns. Offsets are in cm.
        void SeatTrim(bool Gold)
        {
            for (auto& V : Rest)
            {
                if (V.P.Z<6. || V.P.Z>11.8) continue;
                const double Y=FMath::Abs(V.P.Y);
                if (Gold)
                    V.P.X += Y<.7 ? .21 : Y<2.1 ? .29 : .035;
                else
                    V.P.X += .24*(1.-FMath::SmoothStep(8.5,11.8,V.P.Z))*
                             (1.-FMath::SmoothStep(.25,1.8,Y));
            }
        }

        // Some knit rings in the original LOD0 are 3 cm apart. Split long
        // edges once at setup so the raised embroidery follows the fabric.
        void Triangle(TArray<int32>& Out, int32 A, int32 B, int32 C)
        {
            const double AB=FMath::Abs(Rest[A].P.Z-Rest[B].P.Z);
            const double BC=FMath::Abs(Rest[B].P.Z-Rest[C].P.Z);
            const double CA=FMath::Abs(Rest[C].P.Z-Rest[A].P.Z);
            if (FMath::Max3(AB,BC,CA)<=1.05)
            {
                Out.Append({A,B,C});
                return;
            }
            if (BC>=AB && BC>=CA) { Swap(A,B); Swap(B,C); }
            else if (CA>=AB) { Swap(A,C); Swap(B,C); }
            const auto& L = Rest[A];
            const auto& R = Rest[B];
            const int32 M = Rest.Add({(L.P+R.P)*.5, (L.N+R.N).GetSafeNormal(),
                                     (L.T+R.T).GetSafeNormal(), (L.UV+R.UV)*.5, L.Flip});
            Triangle(Out,A,M,C);
            Triangle(Out,M,B,C);
        }
    };

    FChain Chain;
    FTransform Previous = FTransform::Identity;
    bool Started = false, Fitted = false;
    TWeakObjectPtr<UProceduralMeshComponent> Mesh;
    TArray<FSection> Sections;
    static constexpr int32 Rows = 6*FChain::Count;
    static constexpr double Spacing = FChain::Length/6.;

    void Frames(const FTransform& World, double Worn, FSample (&Frame)[Rows+1]) const
    {
        FVector P[FChain::Count+1], Z[FChain::Count+1];
        for (int32 I=0; I<=FChain::Count; ++I) P[I] = World.InverseTransformPosition(Chain.P[I]);
        Z[0] = FVector::UpVector;
        for (int32 I=1; I<=FChain::Count; ++I)
            Z[I] = (P[FMath::Min(I+1,FChain::Count)]-P[I-1]).GetSafeNormal();
        FVector X = FVector::ForwardVector;
        for (int32 Row=0; Row<=Rows; ++Row)
        {
            const int32 I = FMath::Min(Row/6,FChain::Count-1);
            const double T = Row/6.-I, U = 1.-T;
            const FVector D = P[I+1]-P[I];
            const FVector A = Z[I]*D.Size(), B = Z[I+1]*D.Size();
            const FVector Center = P[I]+D*(T*T*(3.-2.*T))+(A*U-B*T)*(T*U);
            const FVector Axis = (D*(6.*T*U)+A*(U*(1.-3.*T))+B*(T*(3.*T-2.))).GetSafeNormal();
            // Parallel-transport the back of the glove without an up-vector
            // singularity. Small compression folds relax as the hand enters.
            X = (X-Axis*FVector::DotProduct(X,Axis)).GetSafeNormal();
            const FVector Y = FVector::CrossProduct(Axis,X);
            const double V = double(Row)/Rows;
            const double Free = FMath::SmoothStep(0.,.23,V)*(1.-FMath::SmoothStep(.65*V,.35+.65*V,Worn));
            const double Fold = Free*(1.-FMath::SmoothStep(.21,.57,V))*.022*FMath::Sin(33.*V);
            Frame[Row] = {Center, X*(1.-Free*.095+Fold), Y};
        }
    }

    static void Skin(FSection& Section, const FSample (&Frame)[Rows+1], bool Tight)
    {
        for (int32 I=0; I<Section.Rest.Num(); ++I)
        {
            const FVertex& V = Section.Rest[I];
            if (Tight || V.P.Z<=FChain::Cuff)
            {
                Section.P[I] = V.P;
                Section.N[I] = V.N;
                Section.T[I] = FProcMeshTangent(V.T,V.Flip);
                continue;
            }
            const double Row = FMath::Clamp((V.P.Z-FChain::Cuff)/Spacing,0.,double(Rows));
            const int32 K = FMath::Min(int32(Row),Rows-1);
            const double T = Row-K;
            const auto& A = Frame[K];
            const auto& B = Frame[K+1];
            const FVector X = FMath::Lerp(A.X,B.X,T), Y = FMath::Lerp(A.Y,B.Y,T);
            const FVector L = A.At(V.P.X,V.P.Y), R = B.At(V.P.X,V.P.Y);
            const FVector Z = (R-L)/Spacing;
            Section.P[I] = FMath::Lerp(L,R,T);
            // Transport original split normals with the inverse transpose of
            // the deformation gradient. Preserve seams, tangent signs and UVs.
            const FVector N = (FVector::CrossProduct(Y,Z)*V.N.X+FVector::CrossProduct(Z,X)*V.N.Y+
                               FVector::CrossProduct(X,Y)*V.N.Z).GetSafeNormal();
            const FVector Along = X*V.T.X+Y*V.T.Y+Z*V.T.Z;
            Section.N[I] = N;
            Section.T[I] = FProcMeshTangent((Along-N*FVector::DotProduct(Along,N)).GetSafeNormal(),V.Flip);
        }
    }

public:
    bool Build(UProceduralMeshComponent* C, UStaticMesh* Source, UStaticMesh* Knit,
               const FMeshDescription& Pattern, const FProcMeshSection* Pocket,bool RightHand=false)
    {
        *this = FWLGFlyingMitten{};
        if (!C || !Source) return false;
        // Cooked meshes may have neither editor data nor CPU-accessible
        // LODs. In that case reuse the actual first-person mitten pattern
        // and the pocket for this hand, retaining the same cloth solver.
        FMeshDescription Imported;
        bool FromAsset = false;
#if WITH_EDITOR && WITH_EDITORONLY_DATA
        FromAsset = !RightHand && Source->CloneMeshDescription(0,Imported) && Imported.Triangles().Num()>0;
#endif
        if (!FromAsset && (!Knit || !Pocket || Pocket->ProcVertexBuffer.IsEmpty())) return false;
        const FMeshDescription& M = FromAsset ? Imported : Pattern;
        const FStaticMeshConstAttributes Attr(M);
        const auto Slots=Attr.GetPolygonGroupMaterialSlotNames();
        const auto Points=Attr.GetVertexPositions();
        const auto Normals=Attr.GetVertexInstanceNormals();
        const auto Tangents=Attr.GetVertexInstanceTangents();
        const auto Signs=Attr.GetVertexInstanceBinormalSigns();
        const auto UV=Attr.GetVertexInstanceUVs();
        if (!Slots.IsValid() || !Normals.IsValid() || !UV.IsValid() || !UV.GetNumChannels()) return false;
        for (FPolygonGroupID Group : M.PolygonGroups().GetElementIDs())
        {
            if (!M.GetPolygonGroupTriangles(Group).Num()) continue;
            auto* Materials = FromAsset ? Source : Knit;
            int32 Slot = Materials->GetMaterialIndex(Slots[Group]);
#if WITH_EDITOR && WITH_EDITORONLY_DATA
            if (Slot < 0 && FromAsset) Slot = Materials->GetMaterialIndexFromImportedMaterialSlotName(Slots[Group]);
#endif
            if (Slot < 0 || !Materials->GetMaterial(Slot)) { C->ClearAllMeshSections(); return false; }
            const int32 Index = Sections.AddDefaulted();
            FSection& S = Sections[Index];
            TArray<int32> Triangles;
            TMap<FVertexInstanceID,int32> Map;
            auto Corner = [&](FVertexInstanceID Id)
            {
                if (const int32* Found = Map.Find(Id)) return *Found;
                const FVector P(Points[M.GetVertexInstanceVertex(Id)]);
                const FVector N = FVector(Normals[Id]).GetSafeNormal();
                FVector T = Tangents.IsValid() ? FVector(Tangents[Id]).GetSafeNormal() : FVector::ZeroVector;
                if (T.IsNearlyZero())
                {
                    FVector Other;
                    N.FindBestAxisVectors(T,Other);
                }
                const int32 K = S.Rest.Add({P,N,T,FVector2D(UV.Get(Id,0)), Signs.IsValid() && Signs[Id]<0.f});
                Map.Add(Id,K);
                return K;
            };
            for (FTriangleID Id : M.GetPolygonGroupTriangles(Group))
            {
                const auto V = M.GetTriangleVertexInstances(Id);
                S.Triangle(Triangles,Corner(V[0]),Corner(V[1]),Corner(V[2]));
            }
            if (FromAsset)
            {
                const FName SlotName = Slots[Group];
                if (SlotName==TEXT("M_WinterKnit")) S.MarkThumb(Triangles);
                if (SlotName==TEXT("M_Marigold") || SlotName==TEXT("M_Linen"))
                    S.SeatTrim(SlotName==TEXT("M_Marigold"));
            }
            TArray<FVector2D> Tex;
            for (const auto& V : S.Rest)
            {
                S.P.Add(V.P); S.N.Add(V.N); S.T.Emplace(V.T,V.Flip); Tex.Add(V.UV);
            }
            C->SetMaterial(Index,Materials->GetMaterial(Slot));
            C->CreateMeshSection(Index,S.P,Triangles,S.N,Tex,{},S.T,false);
        }
        if (Sections.IsEmpty()) return false;
        if (!FromAsset)
        {
            const int32 Index=Sections.AddDefaulted();
            auto& S=Sections[Index];
            TArray<int32> Triangles;
            TArray<FVector2D> Tex;
            for (const auto& V : Pocket->ProcVertexBuffer)
            {
                S.Rest.Add({V.Position,V.Normal,V.Tangent.TangentX,V.UV0,V.Tangent.bFlipTangentY});
                S.P.Add(V.Position); S.N.Add(V.Normal); S.T.Add(V.Tangent); Tex.Add(V.UV0);
            }
            for (uint32 V : Pocket->ProcIndexBuffer) Triangles.Add(int32(V));
            S.MarkThumb(Triangles);
            C->SetMaterial(Index,Knit->GetMaterial(0));
            C->CreateMeshSection(Index,S.P,Triangles,S.N,Tex,{},S.T,false);
        }
        Mesh = C;
        return true;
    }

    // A diagonal grip crosses the palm from the little finger to the
    // thumb web. Bake the five solved digits once, in the same topology
    // as the worn mitten. No per-frame reskinning during the stroke.
    static FVector SaberSocket() { return FVector(-4.85,0.,8.39); }
    static double Cant() { return 56.*UE_DOUBLE_PI/180.; }
    void FitNet(const FProcMeshSection* Closed,int32 ThumbStart)
    {
        if (!Closed || Sections.IsEmpty() || Closed->ProcVertexBuffer.Num()!=Sections.Last().Rest.Num()) return;
        const FVector Centre=SaberSocket();
        for (auto& S : Sections)
        {
            S.Fist=S.Rest;
            for (int32 I=0;I<S.Fist.Num();++I)
            {
                auto& V=S.Fist[I];
                const bool Pocket=&S==&Sections.Last();
                if (Pocket)
                {
                    const auto& D=Closed->ProcVertexBuffer[I];
                    V.P=D.Position; V.N=D.Normal; V.T=D.Tangent.TangentX;
                    const double Row=D.UV0.Y;
                    const bool Thumb=I>=ThumbStart;
                    V.P+=V.N*(Thumb ? .45 : .48);
                    if (Thumb)
                    {
                        // Set the web into the palm and oppose the rounded
                        // thumb pad across the shaft above the curled fingers.
                        const double Web=1.-FMath::SmoothStep(.0,.48,Row);
                        V.P+=FVector(.28*Web,-1.45-1.6*Web,1.58*Web);
                    }
                    else
                    {
                        const FQuat Hook(FVector::RightVector,-.98*FMath::SmoothStep(.14,.96,Row));
                        V.P=Centre+Hook.RotateVector(V.P-Centre);
                        V.N=Hook.RotateVector(V.N);
                        V.T=Hook.RotateVector(V.T);
                    }
                }
                // Rotate only the palm and knuckles. The cuff stays seated
                // on the forearm. Keep the pads tangent to the 47 mm grip.
                const double U=Pocket ? 1. : FMath::SmoothStep(3.2,8.35,V.P.Z);
                if (U<=0.) continue;
                FVector P=V.P-Centre;
                const double Radius=FMath::Sqrt(P.X*P.X+P.Z*P.Z);
                if (Radius<2.38 && Radius>.001) { P.X*=2.38/Radius; P.Z*=2.38/Radius; }
                const FQuat Tilt(FVector::ForwardVector,Cant()*U);
                V.P=Centre+Tilt.RotateVector(P);
                V.N=Tilt.RotateVector(V.N);
                V.T=Tilt.RotateVector(V.T);
            }
        }
    }

    // Wrist-space axis of the 47 mm grip. Use the very same point in the
    // IK target and the fabric pose, including the peak of a sweep.
    static FVector NetSocket() { return FVector(-6.22,0.,9.85); }
    static FVector RadioSocket() { return FVector(-7.5,0.,9.85); }

private:
    double HeldCurl=0.;
    bool HeldRadio=false, HeldNet=false;
    static void WrapHandle(FSection& S,double Amount,bool Radio=false,bool Net=false)
    {
        const FVector Pivot=Radio ? RadioSocket() : NetSocket();
        const double ThumbBend=Radio ? 1.312 : Net ? 1.30 : 1.16;
        const double ThumbTurn=Radio ? -.65 : Net ? -1.30 : .265;
        for (int32 I=0;I<S.Rest.Num();++I)
        {
            const FVertex& V=S.Rest[I];
            if (V.P.Z<=FChain::Cuff) continue;
            // Oppose the thumb about its base. Translating just its tip
            // would draw the web straight through the handle.
            const double Arc=FMath::Max(0.,V.P.Z-Pivot.Z);
            const double Fold=Amount*FMath::SmoothStep(4.6,7.3,V.P.Z);
            const double Angle=V.Thumb ? ThumbBend*Fold : Amount*Arc/(Radio ? 3.72 : 2.5);
            const FQuat Roll(FVector::RightVector,-Angle);
            const FQuat Oppose(FVector::UpVector,V.Thumb ? ThumbTurn*Fold : 0.);
            FVector P=V.P-Pivot;
            if (V.Thumb)
            {
                const FVector Base(-1.,Radio ? -3.4 : 3.4,6.2);
                P=Base+Oppose.RotateVector(Roll.RotateVector(V.P-Base))-Pivot;
                if (Radio) P+=FVector(.35,1.56,.18)*Fold;
                else if (Net)
                {
                    // Carry the web around the near edge, then straighten
                    // the padded tip along the handle, leaving the cuff fixed.
                    const double U=FMath::SmoothStep(6.25,10.3,V.P.Z);
                    P+=FVector(-8.93,-2.28,-4.25*(1.-U)+.87*U)*(U*Amount);
                    const double End=FMath::SmoothStep(10.,14.,V.P.Z);
                    P+=FVector(.54,0.,-.64)*(End*Amount);
                }
                // Clear the near corner before the pad rolls in. Both end
                // poses stay fixed, including when a pickup is reversed.
                const double Clear=4.*Amount*(1.-Amount)*FMath::SmoothStep(6.,13.,V.P.Z);
                P+=FVector(3.2,Radio ? -1. : 1.,-5.8)*Clear;
            }
            else
            {
                // Roll the finger pocket over the knuckles, thinning the
                // wool at the tips where it is pressed into the grip.
                P.Z-=Amount*Arc;
                const double Tip=FMath::SmoothStep(3.,10.,Arc);
                P.X-=Amount*Tip*(Radio ? 2.7 : 1.96);
                P=Roll.RotateVector(P);
            }
            // The radio has a flat back with a belt clip, a raised side
            // switch and a much shallower front. Keep its LCD uncovered.
            double R;
            if (Radio)
            {
                const double Button=FMath::SmoothStep(1.4,2.1,-P.Y)*(1.-FMath::SmoothStep(5.5,6.,-P.Y));
                const double Width=P.X>0. ? 3.26+.48*Button : 3.26;
                const double Depth=P.Z>0. ? 2.24+.84*(1.-FMath::SmoothStep(1.1,2.1,FMath::Abs(P.X))) : 2.49;
                R=FMath::Max(FMath::Abs(P.X)/Width,FMath::Abs(P.Z)/Depth);
            }
            else R=FMath::Sqrt(P.X*P.X+P.Z*P.Z)/(Net && V.Thumb ? 2.44 : 2.36);
            if (R<1. && R>.0001)
            {
                const double Push=FMath::Lerp(1.,1./R,V.Thumb ? FMath::SmoothStep(0.,.20,Amount) : Amount);
                P.X*=Push;
                P.Z*=Push;
            }
            S.P[I]=Pivot+P;
            S.N[I]=Oppose.RotateVector(Roll.RotateVector(V.N));
            S.T[I]=FProcMeshTangent(Oppose.RotateVector(Roll.RotateVector(V.T)),V.Flip);
        }
    }

public:
    void Tick(const FTransform& Cuff, const FTransform& View, double Dt, double OnHand, double Curl=0.,bool Radio=false,bool Net=false)
    {
        auto* C = Mesh.Get();
        if (!C) return;
        C->SetWorldTransform(Cuff*View);
        // Solve in the same frame as the courier and first-person hands.
        // Camera translation and yaw must not whip the hanging fabric around.
        Chain.Down = View.InverseTransformVectorNoScale(FVector(0.,0.,-1.));
        const double Worn = FMath::Clamp(OnHand,0.,1.);
        const bool Tight = Worn >= 1.;
        if (Tight && Fitted && Curl==HeldCurl && Radio==HeldRadio && Net==HeldNet) return;
        HeldRadio=Radio;
        HeldNet=Net;
        HeldCurl=Curl;
        const double Scale = FMath::Abs(Cuff.GetScale3D().Z);
        if (Scale < .001) { Started=false; return; }
        const FVector Root = Cuff.TransformPosition(FVector(0.,0.,FChain::Cuff));
        if (!Started || Fitted || Dt<=0. || Dt>.125 ||
            FVector::DistSquared(Root,Chain.P[0])>100.*100.)
        {
            Chain.Reset(Root,Cuff.GetRotation().GetUpVector(),Scale);
            Previous = Cuff;
            Started = true;
        }
        if (!Tight && Dt>0.)
        {
            const double Time = FMath::Min(Dt,.1);
            const int32 Steps = FMath::Clamp(FMath::CeilToInt(Time*120.),1,12);
            const FVector Start = Chain.P[0];
            for (int32 I=1; I<=Steps; ++I)
            {
                const double T = double(I)/Steps;
                const FQuat Q = FQuat::Slerp(Previous.GetRotation(),Cuff.GetRotation(),T);
                const double S = FMath::Lerp(FMath::Abs(Previous.GetScale3D().Z),Scale,T);
                Chain.Step(FMath::Lerp(Start,Root,T),Q.GetUpVector(),Q.GetForwardVector(),S,Time/Steps,Worn);
            }
        }
        Previous = Cuff;
        Fitted = Tight;
        FSample Frame[Rows+1];
        if (!Tight) Frames(Cuff,Worn,Frame);
        for (int32 I=0; I<Sections.Num(); ++I)
        {
            auto& S = Sections[I];
            Skin(S,Frame,Tight);
            if (Tight && Curl>0. && Net && S.Fist.Num()==S.Rest.Num())
            {
                for (int32 J=0;J<S.Rest.Num();++J)
                {
                    const auto& A=S.Rest[J];
                    const auto& B=S.Fist[J];
                    S.P[J]=FMath::Lerp(A.P,B.P,Curl);
                    S.N[J]=FMath::Lerp(A.N,B.N,Curl).GetSafeNormal();
                    S.T[J]=FProcMeshTangent(FMath::Lerp(A.T,B.T,Curl).GetSafeNormal(),A.Flip);
                }
            }
            else if (Tight && Curl>0.) WrapHandle(S,Curl,Radio,Net);
            C->UpdateMeshSection(I,S.P,S.N,{},{},S.T);
        }
    }
};
