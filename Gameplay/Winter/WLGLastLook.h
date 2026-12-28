// Included in FWLGHomeGuests. These parts belong to the visitors, so the
// usable desk, the pawn and the prologue camera are never moved by the shot.
    FFigure Denis;
    TWeakObjectPtr<UProceduralMeshComponent> Portrait;
    struct FSmilePoint
    {
        int32 Index;
        FVector Start,Delta,Normal,NormalDelta;
    };
    TArray<FSmilePoint> Expression;
    TArray<FVector> FacePositions,FaceNormals;
    double LastSmile=0.;
    bool Seated=false;

    // SK_WLG_Player has a single textured face, with head/jaw skinning but
    // no lip joints. Landmarks are in the bind frame of Blender/Cast/denis.py
    // (cm, +Y forward). Raise the lip corners, gather the cheeks and tighten
    // the lower lids together. Leave the bridge, ears and hairline alone.
    static FVector SmileOffset(const FVector& P)
    {
        if (P.Y<3. || P.Z<148. || P.Z>170.) return FVector::ZeroVector;
        const double X=FMath::Abs(P.X),Side=P.X<0. ? -1. : 1.;
        auto Falloff=[&](double A,double Z,double W,double H)
        {
            return FMath::Exp(-FMath::Square((X-A)/W)-FMath::Square((P.Z-Z)/H));
        };
        const double Corner=Falloff(4.14,155.48,2.52,2.50)*(1.+.065*Side);
        const double Chin=Falloff(0.,154.8,2.8,2.05);
        const double Cheek=Falloff(5.85,160.4,2.86,3.35);
        const double Lid=Falloff(4.78,164.31,1.92,.98);
        const double Front=FMath::SmoothStep(3.,7.,P.Y);
        return Front*FVector(Side*FMath::Min(1.,X)*(.66*Corner+.12*Cheek),
            -.50*Corner+.34*Cheek+.11*Chin,
            1.10*Corner-.06*Chin+.48*Cheek+.22*Lid);
    }

    bool BuildPortrait()
    {
        auto* Model=Denis.Mesh.Get();
        const int32 Head=Model->GetBoneIndex(TEXT("head"));
        int32 Slot=Model->GetMaterialIndex(TEXT("M_Player_Portrait"));
        for (int32 I=0;Slot<0 && I<Model->GetNumMaterials();++I)
            if (const auto* M=Model->GetMaterial(I); M && M->GetName().Contains(TEXT("M_Player_Portrait"))) Slot=I;
        const auto* Render=Model->GetSkinnedAsset()->GetResourceForRendering();
        if (!Denis.Rest.IsValidIndex(Head) || Slot<0 || !Model->GetMaterial(Slot) ||
            !Render || Render->LODRenderData.IsEmpty()) return false;
        const auto& LOD=Render->LODRenderData[0];
        const auto& Pos=LOD.StaticVertexBuffers.PositionVertexBuffer;
        const auto& Attr=LOD.StaticVertexBuffers.StaticMeshVertexBuffer;
        const auto* Indices=LOD.MultiSizeIndexContainer.GetIndexBuffer();
        if (!Indices || !Indices->GetNeedsCPUAccess() || !Pos.GetAllowCPUAccess() || !Attr.GetAllowCPUAccess() ||
            !Pos.GetVertexData() || !Attr.GetTangentData() || !Attr.GetTexCoordData() || !Attr.GetNumTexCoords()) return false;

        // Copy just the original portrait surface in head-local space. The
        // jaw stays closed in this silent shot. Reuse its exact UVs/material.
        const auto& Basis=Denis.Rest[Head];
        FProcMeshSection S;
        for (const auto& Src:LOD.RenderSections)
        {
            if (Src.MaterialIndex!=Slot || !Src.NumTriangles) continue;
            const uint32 End=Src.BaseIndex+3*Src.NumTriangles;
            if (End>uint32(Indices->Num()) || Src.BaseVertexIndex+Src.NumVertices>Pos.GetNumVertices()) return false;
            const int32 Base=S.ProcVertexBuffer.Num();
            S.ProcVertexBuffer.Reserve(Base+Src.NumVertices);
            for (uint32 V=Src.BaseVertexIndex;V<Src.BaseVertexIndex+Src.NumVertices;++V)
            {
                const FVector P(Pos.VertexPosition(V));
                const FVector N(FVector4(Attr.VertexTangentZ(V)));
                const FVector T(FVector4(Attr.VertexTangentX(V)));
                auto& D=S.ProcVertexBuffer.AddDefaulted_GetRef();
                D.Position=Basis.InverseTransformPosition(P);
                D.Normal=Basis.InverseTransformVectorNoScale(N);
                D.Tangent=FProcMeshTangent(Basis.InverseTransformVectorNoScale(T),Attr.VertexTangentZ(V).W<0.f);
                D.UV0=FVector2D(Attr.GetVertexUV(V,0));
                S.SectionLocalBox+=D.Position;
                const FVector Shift=SmileOffset(P);
                if (Shift.IsNearlyZero(.002)) continue;
                // Differentiate along the surface so the new creases also
                // respond to the warm key light in the close-up.
                const FVector B=N^T;
                auto Moved=[&](FVector Axis){ return Axis+(SmileOffset(P+.05*Axis)-SmileOffset(P-.05*Axis))*10.; };
                const FVector NewNormal=(Moved(T)^Moved(B)).GetSafeNormal();
                Expression.Add({S.ProcVertexBuffer.Num()-1,D.Position,Basis.InverseTransformVector(Shift),
                    D.Normal,Basis.InverseTransformVectorNoScale(NewNormal)-D.Normal});
            }
            for (uint32 I=Src.BaseIndex;I<End;++I)
            {
                const uint32 Local=Indices->Get(I)-Src.BaseVertexIndex;
                if (Local>=Src.NumVertices) return false;
                S.ProcIndexBuffer.Add(Base+Local);
            }
        }
        if (S.ProcIndexBuffer.IsEmpty() || Expression.IsEmpty()) return false;
        FacePositions.Reserve(S.ProcVertexBuffer.Num());
        FaceNormals.Reserve(S.ProcVertexBuffer.Num());
        for (const auto& V:S.ProcVertexBuffer)
        {
            FacePositions.Add(V.Position);
            FaceNormals.Add(V.Normal);
        }
        auto* C=Part<UProceduralMeshComponent>();
        C->SetupAttachment(Model,TEXT("head"));
        C->SetCastShadow(true);
        C->SetMaterial(0,Model->GetMaterial(Slot));
        C->SetProcMeshSection(0,S);
        C->RegisterComponent();
        if (!C->IsRegistered()) return false;
        Model->ShowMaterialSection(Slot,INDEX_NONE,false,0);
        Portrait=C;
        return true;
    }

    void Smile(double Amount)
    {
        if (!Portrait.IsValid())
        {
            // A cook that strips the CPU vertices retains the intact actor.
            Denis.Rotate(TEXT("jaw"),FRotator(0.,0.,-1.6*Amount));
            return;
        }
        if (FMath::IsNearlyEqual(Amount,LastSmile,.0001)) return;
        for (const auto& P:Expression)
        {
            FacePositions[P.Index]=P.Start+Amount*P.Delta;
            FaceNormals[P.Index]=(P.Normal+Amount*P.NormalDelta).GetSafeNormal();
        }
        Portrait->UpdateMeshSection(0,FacePositions,FaceNormals,{},{},{});
        LastSmile=Amount;
    }

    // The prologue leaves the stream seat empty for first-person movement.
    // Match the second workstation's chair in Blender/Loft, with the lift
    // lowered until both boots meet the floor. All pads share one component.
    void StreamChair()
    {
        auto* Loft=LoadObject<UStaticMesh>(nullptr,
            TEXT("/Game/WLG_Story/Props/Loft/SM_WLG_Loft/StaticMeshes/SM_WLG_Loft.SM_WLG_Loft"));
        if (!Loft) return;
        auto* C=Part<UProceduralMeshComponent>();
        C->SetRelativeTransform(Denis.Mesh->GetRelativeTransform());
        C->SetCastShadow(true);
        enum { Black,Teal,Graphite };
        FProcMeshSection Sections[3];
        auto Pad=[&](int32 Material,FVector Centre,FVector Size,double R,FRotator Rotation=FRotator::ZeroRotator)
        {
            auto& S=Sections[Material];
            const FVector Half=Size*.5,Core=Half-FVector(R);
            const FQuat Q=Rotation.Quaternion();
            // Project a small grid from each side onto rounded edges.
            auto Sample=[&](int32 I,int32 Axis)
            {
                return (I<3 ? -1. : 1.)*(Core[Axis]+R*.5*(I<3 ? 2-I : I-3));
            };
            for (int32 A=0;A<3;++A) for (int32 Side:{-1,1})
            {
                const int32 U=(A+1)%3,V=(A+2)%3;
                for (int32 J=0;J<6;++J) for (int32 I=0;I<6;++I)
                {
                    FVector P;
                    P[A]=Side*Half[A]; P[U]=Sample(I,U); P[V]=Sample(J,V);
                    const FVector Root=P.BoundToBox(-Core,Core);
                    const FVector N=(P-Root).GetSafeNormal();
                    const int32 K=S.ProcVertexBuffer.AddDefaulted();
                    auto& D=S.ProcVertexBuffer[K];
                    D.Position=Centre+Q.RotateVector(Root+R*N);
                    D.Normal=Q.RotateVector(N);
                    D.UV0={P[U]/Size[U]+.5,P[V]/Size[V]+.5};
                    S.SectionLocalBox+=D.Position;
                    if (!I || !J) continue;
                    const int32 H=Side>0 ? K-1 : K-6,W=Side>0 ? K-6 : K-1;
                    S.ProcIndexBuffer.Append({uint32(K-7),uint32(H),uint32(K),
                        uint32(K-7),uint32(K),uint32(W)});
                }
            }
        };
        Pad(Graphite,{0.,0.,25.},{8.,8.,33.},3.9);
        for (int32 I=0;I<5;++I)
        {
            const FRotator R(0.,I*72.,0.);
            Pad(Graphite,R.RotateVector({16.,0.,10.}),{34.,5.,5.},2.4,FRotator(-14.,I*72.,0.));
            Pad(Black,R.RotateVector({32.,0.,5.}),{10.,8.,10.},3.9,R);
        }
        Pad(Black,{0.,-3.,35.},{62.,54.,12.},5.);
        Pad(Teal,{0.,-1.,40.},{56.,51.,8.},3.6);
        Pad(Black,{0.,-30.,83.},{61.,12.,86.},5.4,{0.,0.,-8.});
        Pad(Teal,{0.,-26.,84.},{56.,10.,76.},4.6,{0.,0.,-8.});
        Pad(Black,{0.,-35.,128.},{41.,17.,20.},7.);
        Pad(Teal,{0.,-28.,128.},{34.,7.,14.},3.3);
        for (double Side:{-1.,1.})
        {
            Pad(Graphite,{29.*Side,-8.,48.},{5.,5.,26.},2.4);
            Pad(Black,{30.*Side,-8.,61.5},{9.,25.,7.},3.3);
        }
        const FName Names[]={TEXT("M_Loft_Black"),TEXT("M_Loft_Teal"),TEXT("M_Loft_Graphite")};
        for (int32 I=0;I<3;++I)
        {
            C->SetMaterial(I,Loft->GetMaterial(Loft->GetMaterialIndex(Names[I])));
            C->SetProcMeshSection(I,Sections[I]);
        }
        C->RegisterComponent();
    }

    void SitAtDesk()
    {
        auto& Local=Denis.Mesh->BoneSpaceTransforms;
        const auto& Rig=Denis.Mesh->GetSkinnedAsset()->GetRefSkeleton();
        const int32 Hips=Denis.Mesh->GetBoneIndex(TEXT("pelvis"));
        if (Hips<1 || !Local.IsValidIndex(Hips)) return;
        const auto& Base=Denis.Rest[Rig.GetParentIndex(Hips)];
        Local[Hips].AddToTranslation(Base.InverseTransformVector({0.,0.,-34.5}));
        for (int32 S:{-1,1})
        {
            const FName Thigh=S<0 ? TEXT("thigh_r") : TEXT("thigh_l");
            const FName Calf=S<0 ? TEXT("calf_r") : TEXT("calf_l");
            const FName Foot=S<0 ? TEXT("foot_r") : TEXT("foot_l");
            const FQuat Upper=Denis.Aim(Thigh,Calf,{S*.16,1.,-.165});
            const FQuat Lower=Denis.Aim(Calf,Foot,{S*.05,.10+S*.08,-1.},Upper);
            const int32 F=Denis.Mesh->GetBoneIndex(Foot);
            if (Local.IsValidIndex(F))
            {
                const FQuat Axis=Denis.Rest[F].GetRotation();
                Local[F].SetRotation(Local[F].GetRotation()*(Axis.Inverse()*Lower.Inverse()*Axis));
            }
            const FName Arm=S<0 ? TEXT("upperarm_r") : TEXT("upperarm_l");
            const FName Elbow=S<0 ? TEXT("lowerarm_r") : TEXT("lowerarm_l");
            const FName Hand=S<0 ? TEXT("hand_r") : TEXT("hand_l");
            const FName Finger=S<0 ? TEXT("middle_01_r") : TEXT("middle_01_l");
            const FQuat A=Denis.Aim(Arm,Elbow,{S*.22,.16,-1.});
            const FQuat B=Denis.Aim(Elbow,Hand,{-S*.42,1.,-.58+S*.023},A);
            // Rest palms down on the thighs, with thumbs facing inward.
            const FVector Along=FVector(-S*.28,1.,-.44).GetSafeNormal();
            const FQuat Palm=Denis.Aim(Hand,Finger,Along,B);
            const int32 Wrist=Denis.Mesh->GetBoneIndex(Hand);
            if (Local.IsValidIndex(Wrist))
            {
                const FQuat Axis=Palm*Denis.Rest[Wrist].GetRotation();
                Local[Wrist].SetRotation(Local[Wrist].GetRotation()*FQuat(Axis.UnrotateVector(Along),-S*1.24));
            }
        }
    }

    void LastLook(double Seconds)
    {
        if (!Seated && Visitors.IsValid())
        {
            Seated=true;
            if (!Denis.Build(Visitors.Get(),TEXT("Player"),{402.,239.,0.},152.)) return;
            SitAtDesk();
            StreamChair();
            Fill(Visitors.Get(),{340.,183.,171.},5.2f,171.f,{1.f,.69f,.46f});
            Fill(Visitors.Get(),{465.,258.,182.},2.2f,151.f,{.48f,.66f,1.f});
            const bool Ready=BuildPortrait();
            UE_LOG(LogTemp,Display,TEXT("WLG_HOME seated Denis smile=%d vertices=%d active=%d"),
                int32(Ready),FacePositions.Num(),Expression.Num());
        }
        if (!Denis.Mesh.IsValid()) return;
        const double Breath=FMath::Sin(2.1*Seconds);
        const double Look=FMath::SmoothStep(18.86,20.78,Seconds);
        const double Joy=FMath::SmoothStep(21.3,23.2,Seconds);
        const double Dip=FMath::SmoothStep(21.08,21.73,Seconds)-FMath::SmoothStep(21.73,22.95,Seconds);
        Denis.Rotate(TEXT("spine_03"),FRotator(0.,0.,-.9+.49*Breath));
        Denis.Rotate(TEXT("neck_02"),FRotator(0.,-4.*(1.-Look),1.2*Dip));
        Denis.Rotate(TEXT("head"),FRotator(-1.1-3.1*Joy,-11.*(1.-Look)+1.5*Joy+.58*Breath,
            3.8+3.3*Dip-2.8*Joy+.38*Breath));
        Smile(Joy);
        Denis.Mesh->MarkRefreshTransformDirty();
    }
