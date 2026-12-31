    // Kitchen close-up. All transforms are relative to the same loft as the
    // other visitors. Moving these meshes never affects the lakeside actors.
    bool TeaReady=false;
    TWeakObjectPtr<UStaticMeshComponent> TeaCups[2];

    void SetTeaTable()
    {
        auto* Mug=LoadObject<UStaticMesh>(nullptr,
            TEXT("/Game/WLG_Story/Props/Cup/SM_WLG_Cup/StaticMeshes/SM_WLG_Cup.SM_WLG_Cup"));
        auto* Coffee=LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Game/WLG_Story/Props/Loft/SM_WLG_Loft/Materials/M_Loft_Coffee.M_Loft_Coffee"));
        auto* Hearth=LoadObject<UStaticMesh>(nullptr,
            TEXT("/Game/WLG_Story/Props/Hearth/SM_WLG_Hearth/StaticMeshes/SM_WLG_Hearth.SM_WLG_Hearth"));
        auto* Cube=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube"));
        auto* Round=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
        for (int32 I=0;I<2;++I)
        {
            FFigure& Guest=I ? Ranger : Juice;
            auto* C=Guest.Mesh.Get();
            if (!C) continue;
            const auto& Bind=C->GetSkinnedAsset()->GetRefSkeleton().GetRefBonePose();
            // Clear the greeting and recover the ranger's original seated pose.
            C->BoneSpaceTransforms=Bind;
            C->SetRelativeLocationAndRotation(I ? FVector(88.,-78.,18.) : FVector(224.,-86.,-13.),
                FRotator(0.,I ? -151. : 151.,0.));
            // Both guests tuck their boots back under the seat. The ranger
            // has a staggered stance in bind, with his left shin farther out.
            for (int32 Side : {-1,1})
            {
                const FName Thigh=Side<0 ? TEXT("thigh_r") : TEXT("thigh_l");
                const FName Calf=Side<0 ? TEXT("calf_r") : TEXT("calf_l");
                const FName Foot=Side<0 ? TEXT("foot_r") : TEXT("foot_l");
                const double Drop=I ? (Side<0 ? .06 : .025) : .19;
                const FQuat Hip=Guest.Aim(Thigh,Calf,{(I ? .14 : .09)*Side,1.,-Drop});
                const FQuat Shin=Guest.Aim(Calf,Foot,{0.,I ? -.25 : -.31,-1.},Hip);
                const int32 Id=C->GetBoneIndex(Foot);
                if (!Guest.Rest.IsValidIndex(Id)) continue;
                const FQuat Basis=Guest.Rest[Id].GetRotation();
                C->BoneSpaceTransforms[Id].SetRotation(Bind[Id].GetRotation()*
                    (Basis.Inverse()*Shin.Inverse()*Basis));
            }
            if (!I)
            {
                const int32 Wand=C->GetBoneIndex(TEXT("FX_Wand"));
                if (Bind.IsValidIndex(Wand)) C->BoneSpaceTransforms[Wand].SetScale3D(FVector(.001));
            }
            else
            {
                // Close the fingers of the open camp hand around the handle.
                for (FName Bone : {FName(TEXT("index_01_l")),FName(TEXT("middle_01_l")),
                    FName(TEXT("ring_01_l")),FName(TEXT("pinky_01_l"))})
                    Guest.Rotate(Bone,FRotator(0.,0.,32.));
                for (FName Bone : {FName(TEXT("index_02_l")),FName(TEXT("middle_02_l")),
                    FName(TEXT("ring_02_l")),FName(TEXT("pinky_02_l"))})
                    Guest.Rotate(Bone,FRotator(0.,0.,64.));
            }
            if (Mug)
            {
                auto* Cup=Part<UStaticMeshComponent>();
                Cup->SetStaticMesh(Mug);
                const int32 Liquid=Mug->GetMaterialIndex(TEXT("M_HmTea"));
                if (Coffee && Liquid!=INDEX_NONE) Cup->SetMaterial(Liquid,Coffee);
                Cup->RegisterComponent();
                TeaCups[I]=Cup;
            }
            // Counter-height walnut chairs. The back uprights flank the coat,
            // with a low rung for the boots, clear of the island fascia.
            FTransform Seat=C->GetRelativeTransform();
            Seat.SetLocation(FVector(Seat.GetLocation().X,Seat.GetLocation().Y,0.));
            const auto Timber=[&](UStaticMesh* Shape,FVector At,FVector Size)
            {
                if (!Shape) return;
                auto* Piece=Part<UStaticMeshComponent>();
                Piece->SetStaticMesh(Shape);
                Piece->SetRelativeTransform(FTransform(FQuat::Identity,At,Size*.01)*Seat);
                if (Hearth)
                {
                    const int32 Slot=Hearth->GetMaterialIndex(TEXT("M_HmWalnut"));
                    if (Slot!=INDEX_NONE) Piece->SetMaterial(0,Hearth->GetMaterial(Slot));
                }
                Piece->RegisterComponent();
            };
            Timber(Cube,{0.,0.,60.},{48.,44.,5.});
            for (double Side : {-1.,1.})
            {
                Timber(Round,{20.*Side,18.,29.},{4.,4.,58.});
                Timber(Round,{20.*Side,-19.,55.},{4.,4.,110.});
                Timber(Cube,{20.*Side,7.,20.},{3.,52.,3.});
            }
            // Turned feet, apron below the seat and three carved back slats.
            for (double Side : {-1.,1.})
            {
                for (double Y : {-19.,18.})
                {
                    Timber(Round,{20.*Side,Y,4.},{5.4,5.4,4.});
                    Timber(Round,{20.*Side,Y,51.},{5.5,5.5,2.5});
                }
                Timber(Cube,{20.*Side,0.,54.},{3.,37.,7.});
                Timber(Round,{20.*Side,-19.,111.},{5.7,5.7,2.5});
            }
            Timber(Cube,{0.,18.,54.},{40.,3.,7.});
            for (double X : {-10.,0.,10.})
                Timber(Round,{X,-19.,98.},{2.4,2.4,12.});
            Timber(Cube,{0.,33.,20.},{45.,5.,4.});
            Timber(Cube,{0.,-19.,91.},{42.,4.,6.});
            Timber(Cube,{0.,-19.,106.},{44.,5.,8.});
        }
        Fill(Visitors.Get(),{161.,-205.,173.},4.f,242.f,FLinearColor(1.f,.72f,.45f));
        TeaReady=true;
    }

    // Solve the elbow with the actual bind lengths. The hand rotation is
    // absolute in the guest frame, so neither the cup nor the wrist spins
    // as the elbow folds. Return any reach correction for the prop.
    static FVector TeaArm(FFigure& Guest,double Side,FVector Target,FQuat Palm,bool Holding)
    {
        auto* C=Guest.Mesh.Get();
        const FName Upper=Side<0. ? TEXT("upperarm_r") : TEXT("upperarm_l");
        const FName Lower=Side<0. ? TEXT("lowerarm_r") : TEXT("lowerarm_l");
        const FName Hand=Side<0. ? TEXT("hand_r") : TEXT("hand_l");
        const int32 A=C->GetBoneIndex(Upper), B=C->GetBoneIndex(Lower), H=C->GetBoneIndex(Hand);
        const auto& Ref=Guest.Rest;
        if (!Ref.IsValidIndex(A) || !Ref.IsValidIndex(B) || !Ref.IsValidIndex(H)) return FVector::ZeroVector;
        const FVector Shoulder=Ref[A].GetLocation();
        const double L1=FVector::Distance(Shoulder,Ref[B].GetLocation());
        const double L2=FVector::Distance(Ref[B].GetLocation(),Ref[H].GetLocation());
        const FVector Axis=(Target-Shoulder).GetSafeNormal();
        const double Reach=FMath::Clamp(FVector::Distance(Shoulder,Target),FMath::Abs(L1-L2)+.1,L1+L2-.1);
        const double Along=(L1*L1-L2*L2+Reach*Reach)/(2.*Reach);
        const FVector Pole=FVector::VectorPlaneProject({(Holding ? .65 : .26)*Side,-.28,-1.},Axis).GetSafeNormal();
        const FVector Wrist=Shoulder+Reach*Axis;
        const FVector Elbow=Shoulder+Axis*Along+Pole*FMath::Sqrt(FMath::Max(0.,L1*L1-Along*Along));
        const FQuat Arm=Guest.Aim(Upper,Lower,Elbow-Shoulder);
        const FQuat Forearm=Guest.Aim(Lower,Hand,Wrist-Elbow,Arm);
        if (Holding)
        {
            const FQuat Basis=Ref[H].GetRotation();
            const auto& Bind=C->GetSkinnedAsset()->GetRefSkeleton().GetRefBonePose();
            C->BoneSpaceTransforms[H].SetRotation(Bind[H].GetRotation()*
                (Basis.Inverse()*Forearm.Inverse()*Palm*Basis));
        }
        else
        {
            const FName Tip=Side<0. ? TEXT("middle_01_r") : TEXT("middle_01_l");
            // Lead with the elbow. Keep the heel of the hand centred in the
            // flared cuff instead of pointing the fingertips into the camera.
            const FVector AlongSleeve=(Wrist-Elbow).GetSafeNormal();
            Guest.Aim(Hand,Tip,FMath::Lerp(AlongSleeve,Palm.RotateVector(FVector::RightVector),.32),Forearm,.9);
        }
        return Wrist-Target;
    }

    void Tea(double Seconds)
    {
        if (!Visitors.IsValid()) return;
        if (!TeaReady) SetTeaTable();
        const double Time=FMath::Fmod(Seconds,7.6);
        for (int32 I=0;I<2;++I)
        {
            FFigure& Guest=I ? Ranger : Juice;
            auto* C=Guest.Mesh.Get();
            if (!C) continue;
            const double Side=I ? 1. : -1.;
            const double T=Time-(I ? 3.25 : 0.);
            const double Lift=FMath::SmoothStep(.82,1.58,T)-FMath::SmoothStep(2.04,2.77,T);
            const double Sip=FMath::SmoothStep(1.34,1.81,T)-FMath::SmoothStep(1.97,2.38,T);
            const double Reply=FMath::SmoothStep(2.64,3.21,Time)-FMath::SmoothStep(6.52,7.41,Time);
            const double Talk=I ? 1.-Reply : Reply;
            const double Beat=FMath::Sin((I ? 5.2 : 4.65)*Seconds+.6*I);
            const double Nod=FMath::Sin(3.1*Seconds+.8*I);
            // Turn from the other guest to the cup and back. The speech beats
            // are silent and deliberately out of phase with the listener.
            // Both rigs face +Y. Their seats already turn 29 degrees inward.
            // Follow the partner's face across the island, only looking down
            // at the drink while the hand is raised.
            const double Across=1.-FMath::SmoothStep(.0,.88,Lift);
            const double Accent=(.55+.45*Talk)*Beat*Across;
            const FRotator Look(-3.2*Side*Nod*Across,
                Side*((I ? 54. : 48.)+4.*Nod+3.*Talk*Beat)*Across,
                2.*Nod+2.6*Talk*Beat+6.*Lift+3.*Accent);
            Guest.Rotate(TEXT("neck_01"),FRotator(0.,0.,1.8*Accent));
            Guest.Rotate(TEXT("head"),Look);
            Guest.Rotate(TEXT("jaw"),FRotator(0.,0.,Talk*(6.+3.7*FMath::Sin(17.*Seconds)+2.2*Beat)));

            // Both the handle and the contact point on the ivory rim come from
            // SM_WLG_Cup. Pitch about that rim at the mouth, not the cup base.
            const FTransform Frame=C->GetRelativeTransform();
            const FVector Table=Frame.InverseTransformPosition({I ? 85. : 227.,-143.,92.4});
            const FVector Head=I ? FVector(0.,21.5,127.) : FVector(0.,1.,158.);
            const FVector Lips=Head+Look.RotateVector(I ? FVector(0.,12.5,-2.) : FVector(0.,12.4,-2.));
            const FQuat Tilt(FVector::ForwardVector,.43*Sip);
            const FVector Drink=Lips-Tilt.RotateVector({0.,-4.8,10.2});
            FVector Base=FMath::Lerp(Table,Drink,Lift);
            Base.Z+=22.*Lift*(1.-Lift);
            // The wand grip and the open glove have different bind angles.
            // Roll the grip up with the forearm, then tip the cup independently.
            const double Sweep=Side*(I ? -.40+1.28*Lift : -.19+1.04*Lift);
            const double Curl=(I ? 1.18*Lift : -.38+1.04*Lift)+.12*Sip;
            const FQuat Palm=FQuat(FVector::UpVector,Sweep)*FQuat(FVector::ForwardVector,Curl)*
                FQuat(FVector::RightVector,I ? UE_DOUBLE_PI*.5 : 0.);
            const FVector Grip=I ? FVector(.4,8.,-3.3) : FVector(1.81,8.15,3.26);
            const FVector Wrist=Base+Tilt.RotateVector({Side*8.15,0.,6.})-Palm.RotateVector(Grip);
            Base+=TeaArm(Guest,Side,Wrist,Palm,true);
            if (auto* Cup=TeaCups[I].Get())
                Cup->SetRelativeTransform(FTransform(Tilt*FRotator(0.,Side*90.,0.).Quaternion(),Base)*Frame);

            const double Gesture=Talk*(.58+.42*Beat);
            const FVector Free(-Side*(29.+8.*Gesture), (I ? 49. : 37.)+3.*Talk*Nod,
                (I ? 86. : 117.)+18.*Gesture+1.6*Nod);
            TeaArm(Guest,-Side,Free,FRotator(0.,Side*(3.+15.*Gesture),-21.*Gesture).Quaternion(),false);
            C->MarkRefreshTransformDirty();
        }
    }
