#pragma once

// Included inside FWLGHomeGuests. Coordinates are local to the loft.
bool OnSofa=false;

void StrokePet(int32 Side,const FVector& Contact,double Stroke,double Lift,const FQuat& Lean)
{
    const FName Upper=Side<0 ? TEXT("upperarm_r") : TEXT("upperarm_l");
    const FName Lower=Side<0 ? TEXT("lowerarm_r") : TEXT("lowerarm_l");
    const FName Hand=Side<0 ? TEXT("hand_r") : TEXT("hand_l");
    const FName Finger=Side<0 ? TEXT("middle_01_r") : TEXT("middle_01_l");
    auto* C=Irina.Mesh.Get();
    const int32 S=C->GetBoneIndex(TEXT("spine_01")), U=C->GetBoneIndex(Upper);
    const int32 L=C->GetBoneIndex(Lower), H=C->GetBoneIndex(Hand), F=C->GetBoneIndex(Finger);
    const auto& Rest=Irina.Rest;
    for (int32 I : {S,U,L,H,F}) if (!Rest.IsValidIndex(I)) return;

    // Measure both arm segments and the wrist-to-knuckle offset on this rig.
    // A pole behind the ribcage leaves the pet's face clear during the return.
    const FVector Spine=Rest[S].GetLocation();
    const FVector Shoulder=C->GetRelativeLocation()+Spine+Lean.RotateVector(Rest[U].GetLocation()-Spine);
    const FVector Fingers=Rest[F].GetLocation()-Rest[H].GetLocation();
    // Let the fingertips skim between the ears. On the much smaller tuft
    // the palm itself meets the wool, arcing up near either edge.
    const double Clearance=Side<0 ? 3.55-.61*Stroke : 1.57+1.37*Stroke*Stroke-.12*Stroke;
    const FVector Forward=FVector(Side*.24,1.,(Side<0 ? -.055 : -.14)-.035*Lift).GetSafeNormal();
    const FVector Wrist=Contact+FVector(0.,0.,Clearance+1.4*Lift)-Forward*Fingers.Size();
    const FVector Axis=(Wrist-Shoulder).GetSafeNormal();
    const FVector Pole=FVector::VectorPlaneProject(FVector(0.,-1.,-.46),Axis).GetSafeNormal();
    const double A=FVector::Distance(Rest[U].GetLocation(),Rest[L].GetLocation());
    const double B=FVector::Distance(Rest[L].GetLocation(),Rest[H].GetLocation());
    const double D=FMath::Clamp(FVector::Distance(Shoulder,Wrist),FMath::Abs(A-B)+.01,A+B-.01);
    const double Along=(A*A-B*B+D*D)/(2.*D);
    const FVector Elbow=Shoulder+Along*Axis+FMath::Sqrt(FMath::Max(0.,A*A-Along*Along))*Pole;
    const FQuat Arm=Irina.Aim(Upper,Lower,Elbow-Shoulder,Lean);
    const FQuat Forearm=Irina.Aim(Lower,Hand,Wrist-Elbow,Arm);

    // Keep the palm down as the elbow opens. The loose fingertips trail the
    // stroke and curl slightly on the way back.
    const FQuat Palm=FRotationMatrix::MakeFromXZ(Forward,-FVector::UpVector).ToQuat()*
        FRotationMatrix::MakeFromXZ(Fingers,FVector(-Side,0.,0.)).ToQuat().Inverse();
    Irina.Rotate(Hand,(Forearm.Inverse()*Palm).Rotator());
    const double Curl=-Side*((Side<0 ? 8. : 11.)+5.*Lift);
    Irina.Rotate(Side<0 ? TEXT("index_01_r") : TEXT("index_01_l"),FRotator(.75*Curl,0.,0.));
    Irina.Rotate(Finger,FRotator(Curl,0.,0.));
    Irina.Rotate(Side<0 ? TEXT("ring_01_r") : TEXT("ring_01_l"),FRotator(1.12*Curl,0.,0.));
    Irina.Rotate(Side<0 ? TEXT("pinky_01_r") : TEXT("pinky_01_l"),FRotator(1.34*Curl,0.,0.));
}

void PetAnimals(double Seconds,AActor* Cat)
{
    const double ToBird=FMath::SmoothStep(9.03,10.06,Seconds);
    const double Back=FMath::SmoothStep(12.18,13.43,Seconds);
    const double Look=(1.-2.*ToBird)*(1.-Back);
    const double Purr=3.63*Seconds;
    const double Peep=3.02*Seconds+.37;
    const double Rub=(.72+.28*Look)*FMath::Cos(Purr);
    const double Pat=(.72-.28*Look)*FMath::Cos(Peep);
    const FTransform Cushion(FRotator(1.9*Rub,67.+4.*FMath::Sin(1.42*Seconds),-1.6*Rub),
        Floor()+FVector(119.,159.,46.5),FVector(1.13));
    if (IsValid(Cat)) Cat->SetActorTransform(Cushion);
    const FVector Crown=Cushion.TransformPosition(FVector(3.75+3.45*Rub,0.,35.6-.42*Rub*Rub))-Floor();
    const FVector Cap=Bird.Perch(Floor()+FVector(231.,159.,46.5),Seconds,Pat)-Floor();
    auto* C=Irina.Mesh.Get();
    if (!C) return;
    if (!OnSofa)
    {
        OnSofa=true;
        const auto& Bind=C->GetSkinnedAsset()->GetRefSkeleton().GetRefBonePose();
        for (int32 I=0;I<Bind.Num();++I) C->BoneSpaceTransforms[I]=Bind[I];
        C->SetRelativeLocationAndRotation({175.,148.,-32.6},FRotator::ZeroRotator);
        for (int32 Side : {-1,1})
        {
            const FName Hip=Side<0 ? TEXT("thigh_r") : TEXT("thigh_l");
            const FName Knee=Side<0 ? TEXT("calf_r") : TEXT("calf_l");
            const FName Foot=Side<0 ? TEXT("foot_r") : TEXT("foot_l");
            const FQuat A=Irina.Aim(Hip,Knee,{.065*Side,1.,-.16});
            const FQuat B=Irina.Aim(Knee,Foot,{-.05*Side,.13,-1.},A);
            Irina.Rotate(Foot,(B.Inverse()*FRotator(0.,-6.*Side,0.).Quaternion()).Rotator());
        }
        if (Visitors.IsValid()) Fill(Visitors.Get(),{183.,235.,172.},8.f,238.f,{1.f,.72f,.55f});
    }

    const FRotator Lean(-3.2*Look,7.*Look,7.+.7*FMath::Sin(2.2*Seconds));
    Irina.Rotate(TEXT("spine_01"),Lean);
    Irina.Rotate(TEXT("head"),FRotator(-5.*Look,43.*Look,22.-20.*Back+1.9*FMath::Cos(2.6*Seconds)));
    StrokePet(-1,Crown,Rub,FMath::Square(FMath::Max(0.,-FMath::Sin(Purr))),Lean.Quaternion());
    StrokePet(1,Cap,Pat,FMath::Square(FMath::Max(0.,-FMath::Sin(Peep))),Lean.Quaternion());
    C->MarkRefreshTransformDirty();
}
