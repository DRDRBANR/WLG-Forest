#pragma once

#include "CoreMinimal.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"

// Four performers owned by the raid shot. The imported rigs face +Y, with
// +X on the performer's left. The director supplies poses facing local +X.
class FWLGRaidCast
{
    using V=FVector;
    static constexpr double Pi=UE_DOUBLE_PI;
    static constexpr double Cadence=1.70;
    TWeakObjectPtr<UPoseableMeshComponent> Models[4];
    V Tip=V::ZeroVector;

    template<typename T>
    static T* Part(AActor* Owner,USceneComponent* Parent,FName Socket=NAME_None)
    {
        auto* C=NewObject<T>(Owner,NAME_None,RF_Transient);
        C->SetMobility(EComponentMobility::Movable);
        if (Parent) C->SetupAttachment(Parent,Socket);
        C->SetCanEverAffectNavigation(false);
        C->SetGenerateOverlapEvents(false);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Owner->AddInstanceComponent(C);
        return C;
    }

    static FTransform RestFrame(UPoseableMeshComponent* Model,FName Socket)
    {
        const auto& R=Model->GetSkinnedAsset()->GetRefSkeleton();
        FTransform F=FTransform::Identity;
        for (int I=R.FindBoneIndex(Socket);I>=0;I=R.GetParentIndex(I)) F*=R.GetRefBonePose()[I];
        return F;
    }

    // Use real, curved uniform pieces. The chest marking is geometry so
    // both sides read correctly without a scene font or a text billboard.
    struct FUniform
    {
        UProceduralMeshComponent* Component;
        TArray<V> P,N;
        TArray<int32> Tri;
        int32 Index=0;
        struct FRing { double Z,Width,Depth,Y; };

        void Shell(std::initializer_list<FRing> Rings)
        {
            constexpr int S=40;
            const auto* R=Rings.begin();
            const int Count=int(Rings.size());
            for (int I=0;I<Count;++I)
            {
                for (int J=0;J<S;++J)
                {
                    const double Cos=FMath::Cos(2.*Pi*J/S), Sin=FMath::Sin(2.*Pi*J/S);
                    auto At=[&](int Row){return V(R[Row].Width*Cos,R[Row].Y+R[Row].Depth*Sin,R[Row].Z);};
                    const V Along=At(FMath::Min(Count-1,I+1))-At(FMath::Max(0,I-1));
                    const V Across(-R[I].Width*Sin,R[I].Depth*Cos,0.);
                    const int A=P.Add(At(I)), B=A+(J+1==S ? 1-S : 1);
                    N.Add(V::CrossProduct(Across,Along).GetSafeNormal());
                    if (I+1<Count) Tri.Append({A,A+S,B,B,A+S,B+S});
                }
            }
        }

        // Coordinates in the artwork are centimetres along the coat and up.
        void Mark(double Side,double Offset,double X0,double Z0,double X1,double Z1,double Width)
        {
            const FVector2D D(X1-X0,Z1-Z0);
            const FVector2D Ext=D.GetSafeNormal()*(Width*.5), Across(-Ext.Y,Ext.X);
            const int Div=FMath::Max(1,FMath::CeilToInt(D.Size()/2.));
            for (int I=0; I<=Div; ++I)
            {
                const auto Centre=FVector2D(X0,Z0)-Ext+(D+Ext*2.)*(double(I)/Div);
                const int A=P.Num();
                for (auto XY : {Centre-Across,Centre+Across})
                {
                    const double X=FMath::Sin(XY.X/26.4)*Side, Y=FMath::Cos(XY.X/26.4)*Side;
                    P.Emplace((26.4+Offset)*X,1.2+(20.6+Offset)*Y,6.8+XY.Y);
                    N.Add(V(X/26.4,Y/20.6,0.).GetSafeNormal());
                }
                if (I<Div) Tri.Append({A,A+2,A+1,A+1,A+2,A+3});
            }
        }

        void Label(double S)
        {
            // ОХРАНА, six stencilled letters on a curved charcoal patch.
            auto Pen=[&](int K,double X,double Z,double A,double B)
            { Mark(S,.31,(K-2.5)*6.45+X,Z,(K-2.5)*6.45+A,B,1.); };
            for (double D : {-1.,1.})
            {
                Pen(0,-2.,2.8*D,2.,2.8*D);
                Pen(0,2.*D,-2.8,2.*D,2.8);
                Pen(1,2.*D,-2.8,-2.*D,2.8);
                Pen(4,2.*D,-2.8,2.*D,2.8);
                for (int K : {3,5}) Pen(K,2.*D,-2.8,0.,2.8);
            }
            Pen(2,-2.,-2.8,-2.,2.8);
            Pen(2,-2.,2.8,2.,2.8);
            Pen(2,2.,2.8,2.,0.);
            Pen(2,-2.,0.,2.,0.);
            Pen(4,-2.,0.,2.,0.);
            for (int K : {3,5}) Pen(K,-1.2,-.8,1.2,-.8);
        }

        void Finish(UMaterialInterface* Material)
        {
            Component->CreateMeshSection(Index,P,Tri,N,{},{},{},false);
            if (Material) Component->SetMaterial(Index,Material);
            ++Index;
            P.Reset(); Tri.Reset(); N.Reset();
        }
    };

    static void DressGuard(UPoseableMeshComponent* C,bool Chief,USkeletalMesh* Juice)
    {
        auto Get=[&](const TCHAR* Name)
        {
            const int I=C->GetMaterialIndex(FName(Name));
            return I!=INDEX_NONE ? C->GetMaterial(I) : nullptr;
        };
        auto* Navy=Get(TEXT("M_Player_Jeans"));
        auto* Black=Get(TEXT("M_Player_Rubber"));
        auto* White=Get(TEXT("M_Player_Linen"));
        auto* Gold=Get(TEXT("M_Player_Gold"));
        auto* Petrol=Get(TEXT("M_Player_Pine"));
        auto* Orange=Gold;
        if (Juice)
            for (const auto& Slot : Juice->GetMaterials())
                if (Slot.MaterialSlotName==TEXT("M_Juice_Citrus")) Orange=Slot.MaterialInterface.Get();
        auto Set=[&](const TCHAR* Name, UMaterialInterface* M)
        {
            const int Id=C->GetMaterialIndex(FName(Name));
            if (Id>=0 && M) C->SetMaterial(Id,M);
        };
        for (const TCHAR* Slot : {TEXT("M_Player_Wine"),TEXT("M_Player_Tartan"),TEXT("M_Player_Plaid")})
            Set(Slot,Chief ? Navy : Petrol);
        Set(TEXT("M_Player_Gold"),Black);
        Set(TEXT("M_Player_Hands"),Black);
        Set(TEXT("M_Player_Leather"),Black);
        Set(TEXT("M_Player_Pine"),Black);

        auto Make=[&](FName Bone)
        {
            auto* M=Part<UProceduralMeshComponent>(C->GetOwner(),C,Bone);
            M->SetRelativeRotation(RestFrame(C,Bone).GetRotation().Inverse());
            return M;
        };
        FUniform Coat;
        Coat.Component=Make(TEXT("spine_03"));
        Coat.Shell({{-9.,24.,16.,1.2},{-8.,25.,18.5,1.2},{-.5,26.5,20.2,1.2},
                    {14.,28.,19.,1.2},{18.,27.,17.,1.2},{20.,23.,13.,1.2}});
        Coat.Finish(Chief ? Navy : Petrol);
        for (double S : {-1.,1.}) Coat.Mark(S,0.,-15.,0.,15.,0.,10.);
        Coat.Finish(Black);
        for (double S : {-1.,1.}) Coat.Label(S);
        Coat.Shell({{-5.5,25.9,19.5,1.2},{-3.,26.5,20.,1.2}});
        Coat.Finish(White);
        Coat.Shell({{-3.,26.5,20.,1.2},{-.8,26.8,20.5,1.2}});
        Coat.Finish(Orange);
        Coat.Component->RegisterComponent();

        FUniform Head;
        Head.Component=Make(TEXT("head"));
        // Face gaiter, wraparound snow goggles, ear protection and peak.
        Head.Shell({{-11.,8.,12.,0.},{-9.,11.1,13.,1.},{-1.,12.,14.7,.7},{6.,12.,14.9,1.}});
        Head.Shell({{3.,12.6,14.,1.},{4.,13.4,15.1,1.},{10.7,13.4,15.,1.},{12.,12.6,13.,1.}});
        Head.Shell({{11.3,.1,.1,10.},{11.5,13.9,11.3,10.},{12.7,14.,11.,10.},{13.,.1,.1,10.}});
        Head.Finish(Black);
        Head.Shell({{4.6,12.9,15.3,1.},{5.3,13.6,15.6,1.},{9.7,13.6,15.6,1.},{10.2,13.,15.2,1.}});
        Head.Finish(Chief ? Petrol : Navy);
        Head.Shell({{9.5,13.1,15.7,1.},{9.95,13.1,15.7,1.}});
        Head.Finish(White);
        Head.Shell({{11.,12.5,13.,-.4},{13.6,14.,15.,-.5},{17.,14.,15.,-.5},
                    {22.,13.4,14.,-.7},{26.,11.,11.7,-.9},{28.,8.,8.,-1.},{29.,.04,.04,-1.}});
        Head.Finish(Chief ? Navy : Orange);
        Head.Shell({{13.6,14.2,15.2,-.5},{15.9,14.2,15.2,-.5}});
        Head.Finish(Chief ? Gold : White);
        Head.Component->RegisterComponent();
    }

    static void Mittens(UPoseableMeshComponent* C)
    {
        const int Hands=C->GetMaterialIndex(FName(TEXT("M_Player_Hands")));
        if (Hands==INDEX_NONE) return;
        auto Mesh=[](const TCHAR* Kind)
        {
            return LoadObject<UStaticMesh>(nullptr,*FString::Printf(
                TEXT("/Game/WLG_Story/Props/%s/SM_WLG_%s/StaticMeshes/SM_WLG_%s.SM_WLG_%s"),Kind,Kind,Kind,Kind));
        };
        UStaticMesh* M[]={Mesh(TEXT("MittenR")),Mesh(TEXT("MittenL"))};
        if (!M[0] || !M[1]) return;
        C->ShowMaterialSection(Hands,INDEX_NONE,false,0);
        for (int I=0;I<2;++I)
        {
            const auto Hand=FName(I ? TEXT("hand_r") : TEXT("hand_l"));
            const auto Ref=RestFrame(C,Hand);
            const auto At=[&](const TCHAR* Name)
            {return RestFrame(C,FName(*(FString(Name)+(I ? TEXT("_r") : TEXT("_l"))))).GetLocation();};
            const V Along=((At(TEXT("middle_01"))+At(TEXT("ring_01")))*.5-Ref.GetLocation()).GetSafeNormal();
            const V Across=(At(TEXT("index_01"))-At(TEXT("pinky_01")))*(I ? 1. : -1.);
            const FTransform Glove(FRotationMatrix::MakeFromZY(Along,Across).ToQuat(),Ref.GetLocation()-Along*1.5);
            auto* Child=Part<UStaticMeshComponent>(C->GetOwner(),C,Hand);
            Child->SetStaticMesh(M[I]);
            Child->SetRelativeTransform(Glove.GetRelativeTransform(Ref));
            Child->RegisterComponent();
        }
    }


public:
    void Build(AActor* Owner)
    {
        auto* Juice=LoadObject<USkeletalMesh>(nullptr,
            TEXT("/Game/WLG_Story/Cast/Juice/SK_WLG_Juice/SkeletalMeshes/SK_WLG_Juice.SK_WLG_Juice"));
        auto* Player=LoadObject<USkeletalMesh>(nullptr,
            TEXT("/Game/WLG_Story/Cast/Player/SK_WLG_Player/SkeletalMeshes/SK_WLG_Player.SK_WLG_Player"));
        for (int I=0;I<4;++I)
        {
            auto* Skin=I ? Player : Juice;
            if (!Skin || Models[I].IsValid()) continue;
            auto* C=Part<UPoseableMeshComponent>(Owner,nullptr);
            C->SetSkinnedAssetAndUpdate(Skin);
            C->SetForcedLOD(1);
            C->RegisterComponent();
            Models[I]=C;
            if (I==1 || I==2) DressGuard(C,I==1,Juice);
            if (I==3) Mittens(C);
            C->SetVisibility(false,true);
        }
    }

    void Show(int Index,bool Visible)
    {
        if (Index<0 || Index>=4) return;
        if (auto* C=Models[Index].Get(); C && C->IsVisible()!=Visible)
            C->SetVisibility(Visible,true);
    }

    FVector WandTip() const { return Tip; }

    // Feet tracks the ground during the chase and the top of the saddle
    // when Seated reaches 1. Sky lifts the wand, warns the guards or braces the rider.
    void Pose(int Index,const FTransform& Feet,double Time,double Run,double Spell,
              double Fallen,double Seated,double Sky=0.)
    {
        if (Index<0 || Index>=4) return;
        auto* C=Models[Index].Get();
        if (!C) return;
        C->SetWorldTransform(FTransform(Feet.GetRotation()*FRotator(0.,-90.,0.).Quaternion(),
                                        Feet.GetLocation(),Feet.GetScale3D()));
        const auto& Rig=C->GetSkinnedAsset()->GetRefSkeleton();
        auto& Local=C->BoneSpaceTransforms;
        Local=Rig.GetRefBonePose();
        const int Pelvis=Rig.FindBoneIndex(TEXT("pelvis"));
        if (Pelvis<1) return;
        auto Joint=[&](int I)
        {
            FTransform Out=Local[I];
            for (int J=Rig.GetParentIndex(I);J>=0;J=Rig.GetParentIndex(J)) Out*=Local[J];
            return Out;
        };
        auto Swing=[&](int I,const FQuat& Q)
        {
            const FQuat P=Joint(Rig.GetParentIndex(I)).GetRotation();
            Local[I].SetRotation((P.Inverse()*Q*P*Local[I].GetRotation()).GetNormalized());
        };
        auto Bend=[&](const TCHAR* Name,V Axis,double Degrees)
        {
            const int I=Rig.FindBoneIndex(Name);
            if (I>0) Swing(I,FQuat(Axis,FMath::DegreesToRadians(Degrees)));
        };
        auto Aim=[&](int A,int B,V Dir)
        {
            const V From=(Joint(B).GetLocation()-Joint(A).GetLocation()).GetSafeNormal();
            Swing(A,FQuat::FindBetweenNormals(From,Dir.GetSafeNormal()));
        };
        auto Reach=[&](int A,int B,int End,V Target,V Pole)
        {
            const V Start=Joint(A).GetLocation(), Mid=Joint(B).GetLocation();
            const double L=(Mid-Start).Size(), R=(Joint(End).GetLocation()-Mid).Size();
            const V Dir=(Target-Start).GetSafeNormal();
            const double D=FMath::Clamp((Target-Start).Size(),FMath::Abs(L-R)+.01,L+R-.01);
            const double Along=(L*L+D*D-R*R)/(2.*D);
            const V Upper=Dir*Along+V::VectorPlaneProject(Pole,Dir).GetSafeNormal()*
                FMath::Sqrt(FMath::Max(0.,L*L-Along*Along));
            Aim(A,B,Upper);
            Aim(B,End,Dir*D-Upper);
        };

        const V X=V::ForwardVector, Z=V::UpVector;
        const double Fall=FMath::SmoothStep(0.,.84,Fallen);
        const double Air=FMath::Sin(Pi*Fall);
        const double Still=1.-FMath::SmoothStep(.1,.84,Fallen);
        const double Sway=Index==1 ? -1. : 1.;
        const double Cycle=FMath::Frac(Time*Cadence+.37*Index);
        const double Breath=FMath::Sin(Time*3.71+Index)*Still;
        const double Wind=FMath::SmoothStep(0.,.63,Spell);
        const double Thrust=FMath::SmoothStep(.63,1.,Spell);
        const double Alert=(Index==1 || Index==2) ? Sky*(1.-FMath::SmoothStep(0.,.55,Fallen)) : 0.;
        Run*=Still*(1.-Seated);
        const double Roll=FMath::Cos(2.*Pi*(Cycle-.14))*Run;
        const double Drop=11.*Run*(.54+.46*FMath::Cos(4.*Pi*(Cycle-.12)));
        const double Lean=3.+13.*Run+Wind*(-7.+14.*Thrust-17.*Sky)+Seated*(14.-19.*Sky)-12.*Alert+.8*Breath;
        Local[0].AddToTranslation(V(2.6*Roll,0.,FMath::Lerp(-1.5-Drop+.45*Breath-6.*Wind,
                                                          10.-Joint(Pelvis).GetLocation().Z,Seated)));
        Bend(TEXT("spine_01"),X,-.6*Lean);
        Bend(TEXT("spine_02"),X,-.4*Lean);
        const double Twist=10.*Roll+Wind*(18.-38.*Thrust);
        Bend(TEXT("spine_03"),Z,Twist);
        Bend(TEXT("neck_01"),X,.7*Lean+22.*Sky*Wind+25.*Air+32.*Alert);
        Bend(TEXT("neck_02"),Z,-.65*Twist);
        Bend(TEXT("head"),Z,-.35*Twist-24.*Sway*Fall+2.*Breath);
        Bend(TEXT("head"),X,6.*Spell-8.*Seated*Sky-13.*Fall+15.*Alert);
        Bend(TEXT("jaw"),X,-Spell*(10.+3.*FMath::Sin(Time*29.))-11.*Air);

        for (int I=0;I<2;++I)
        {
            const double Side=I ? -1. : 1.;
            const int Hip=Rig.FindBoneIndex(I ? TEXT("thigh_r") : TEXT("thigh_l"));
            const int Knee=Rig.FindBoneIndex(I ? TEXT("calf_r") : TEXT("calf_l"));
            const int Boot=Rig.FindBoneIndex(I ? TEXT("foot_r") : TEXT("foot_l"));
            const int Toe=Rig.FindBoneIndex(I ? TEXT("ball_r") : TEXT("ball_l"));
            const double U=FMath::Frac(Cycle+.5*I);
            if (Hip>0 && Knee>0 && Boot>0 && Toe>0)
            {
                // Ground velocity cancels 380 cm/s during contact. A Hermite
                // swing carries this velocity through toe-off and heel strike.
                constexpr double Travel=380./Cadence, Contact=.26, Slope=-Travel*(1.-Contact);
                const double Stride=FMath::Max(0.,(U-Contact)/(1.-Contact));
                const double Ahead=U<Contact ? 25.-Travel*U :
                    FMath::CubicInterp(25.-Contact*Travel,Slope,25.,Slope,Stride);
                const double Lift=FMath::Sin(Pi*Stride);
                const double Pitch=-.44*FMath::Sin(2.*Pi*U);
                const double Heel=10.*FMath::Cos(Pitch)+
                    FMath::Max(-18.7*FMath::Sin(Pitch),10.7*FMath::Sin(Pitch));
                const V Ready(Side*(12.+6.*Wind),-Side*(3.+15.*Wind),10.);
                const double Clearance=Lift*(8.+24.*Lift*(1.3-.6*Stride));
                V Ankle=FMath::Lerp(Ready,V(11.*Side,Ahead,Heel+Clearance),Run);
                Ankle+=V(Side*14.*Fall,Air*(34.+18.*Sway*Side),Air*(43.+13.*Sway*Side));
                Ankle=FMath::Lerp(Ankle,V(Side*39.5*1.32,31.,10.-21.95*1.32),Seated);
                Reach(Hip,Knee,Boot,Ankle,V(Side*(.12+.22*Seated),1.-.43*Seated,.04+.96*Seated));
                Aim(Boot,Toe,FQuat(X,Pitch*Run-.62*Air).RotateVector(V(Side*(1.+3.*Seated),10.,-6.)));
            }

            const int A=Rig.FindBoneIndex(I ? TEXT("upperarm_r") : TEXT("upperarm_l"));
            const int B=Rig.FindBoneIndex(I ? TEXT("lowerarm_r") : TEXT("lowerarm_l"));
            const int H=Rig.FindBoneIndex(I ? TEXT("hand_r") : TEXT("hand_l"));
            const int Finger=Rig.FindBoneIndex(I ? TEXT("middle_01_r") : TEXT("middle_01_l"));
            if (A<1 || B<1 || H<1) continue;
            const V Shoulder=Joint(A).GetLocation();
            const double Pump=-FMath::Cos(2.*Pi*(U+.12));
            V Offset=FMath::Lerp(V(Side*9.,12.,-47.),V(Side*9.,13.+26.*Pump,-26.+19.*Pump),Run);
            const V Draw=I ? V(-14.,3.,29.) : V(14.,35.,-6.);
            const V Release=I ? V(2.,41.-20.*Sky,8.+34.*Sky) : V(33.,-19.,-23.);
            Offset=FMath::Lerp(Offset,FMath::Lerp(Draw,Release,Thrust),Wind);
            // Look up before throwing both arms over the visor. Stagger
            // the lead hand, then let the impact fling both arms apart.
            const double Shield=FMath::SmoothStep(Side==Sway ? .13 : .32,1.,Alert);
            Offset=FMath::Lerp(Offset,V(-Side*6.,33.,32.),Shield)+
                   V(Side*12.,10.,0.)*FMath::Sin(Pi*Shield);
            Offset=FMath::Lerp(Offset,V(Side*41.,-9.,-21.+45.*Air),Fall)+Z*(Air*24.);
            const V GripDir(0.,.97,-.24);
            const V Grip=V(Side*28.4*1.32,41.75*1.32,25.4*1.32)-GripDir*9.;
            Reach(A,B,H,FMath::Lerp(Shoulder+Offset,Grip,Seated),
                  V(Side*(.36+.38*Wind+(I ? .9 : -.5)*Thrust),-.84,-1.+.8*Seated));
            if (Index==0 && I)
            {
                // The wand is skinned to the right hand. Use the actual shaft
                // and citrine centre relative to this wrist in the bind pose.
                const FTransform Bind=RestFrame(C,TEXT("hand_r"));
                const V Shaft=Bind.InverseTransformVectorNoScale(V(0.,-11.,27.5).GetSafeNormal());
                const V Gem=Bind.InverseTransformVectorNoScale(V(1.815,-8.953,46.01));
                const double Angle=FMath::DegreesToRadians(FMath::Lerp(119.,12.+55.*Sky,Thrust));
                const V Direction=V(-.3*(1.-Thrust),FMath::Cos(Angle),FMath::Sin(Angle)).GetSafeNormal();
                const FQuat Point=FQuat::FindBetweenNormals(Joint(H).TransformVectorNoScale(Shaft),Direction);
                // Keep the grip relaxed while running, then roll the knuckles
                // inwards as the elbow opens for the flash.
                Swing(H,FQuat::Slerp(FQuat::Identity,FQuat(Direction,-1.37*Thrust)*Point,Wind));
                Tip=C->GetComponentTransform().TransformPosition(Joint(H).TransformPositionNoScale(Gem));
            }
            else if (Finger>0)
            {
                const V Along=(Joint(H).GetLocation()-Joint(B).GetLocation()).GetSafeNormal();
                const V Palm=FMath::Lerp(Along,V(-Side*.68,-.1,.72),Shield);
                Aim(H,Finger,FMath::Lerp(Palm,GripDir,Seated));
            }
        }
        if (Fallen>0.)
        {
            // Pitch around the hips so the impact throws the boots up.
            const double Bounce=FMath::Sin(Pi*FMath::SmoothStep(.84,1.,Fallen));
            const V Pivot=Joint(Pelvis).GetLocation();
            const V Ground(24.*Sway,-50.,18.);
            const V Land=FMath::Lerp(Pivot,Ground,Fall)+Z*(13.*Air+4.*Bounce);
            const FQuat Q=FQuat(Z,.44*Sway*Fall)*FQuat(X,1.52*Fall+.1*Bounce);
            Local[0]*=FTransform(Q,Land-Q.RotateVector(Pivot));
        }
        C->RefreshBoneTransforms();
    }
};
