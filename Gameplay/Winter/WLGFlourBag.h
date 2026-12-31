#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "ImageUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"
#include "WLGStream.h"
#include "WLGInspectFlour.h"

// One packet for the island and for inspection. Local -X is the printed
// front, +Y goes right on the page. A tucked gusset joins the two panels.
struct FWLGFlourBag
{
    TWeakObjectPtr<UProceduralMeshComponent> Mesh;
    FWLGInspectFlour Motion;
    bool Prompt=false;

    static FTransform Rest()
    {
        // kitchen._island, h=475, v=677. Clear of the mugs and salt mills.
        return FTransform(FRotator(0.,86.,0.),FVector(90.,-227.,103.5));
    }

    static FProcMeshSection Fold()
    {
        FProcMeshSection S;
        struct FRow { double Z,HalfWidth,Depth,Tuck; };
        constexpr FRow Rows[]={
            {-11.50,6.45,3.54,.15}, {-11.18,7.18,4.07,.08}, {-10.31,7.46,4.40,.08},
            {-8.90,7.55,4.45,.17}, {-6.50,7.49,4.38,.22}, {-3.35,7.42,4.31,.27},
            { .00,7.37,4.24,.33}, {3.70,7.41,4.20,.46}, {6.86,7.53,4.05,.73},
            {8.30,7.60,3.52,1.56}, {9.25,7.58,2.50,2.22}, {10.25,7.50,.52,1.04},
            {10.47,7.62,.26,.23}, {10.52,7.71,.56,.16}, {11.31,7.71,.56,.13},
            {11.50,7.57,.28,.10}
        };
        constexpr int32 N=24;
        TArray<FVector> Ring;
        for (const FRow& R:Rows)
        {
            for (int32 Side:{1,-1})
            {
                const double W=R.HalfWidth, D=R.Depth;
                const double Edge=FMath::Min(.49,D*.58);
                for (int32 I=0;I<=12;++I)
                {
                    const double U=(I-6.)/6.;
                    const double Crinkle=FMath::Sin(.83*R.Z+1.23*I)*.066*U*U;
                    const double Bulge=FMath::Min(.37,D*.32)*(1.-U*U);
                    Ring.Add({-Side*(D+Bulge+Crinkle),Side*(W-Edge)*U,R.Z});
                }
                for (int32 I=0;I<=10;++I)
                {
                    const double T=(I-5.)/5.;
                    const double Pleat=FMath::Max(0.,1.-FMath::Abs(T)*1.75);
                    Ring.Add({Side*T*(D-Edge),Side*(W-R.Tuck*Pleat),R.Z});
                }
            }
        }
        auto Face=[&](int32 A,int32 B,int32 C,FVector2D U,FVector2D V,FVector2D W)
        {
            const FVector Normal=FVector::CrossProduct(Ring[C]-Ring[A],Ring[B]-Ring[A]).GetSafeNormal();
            auto Add=[&](int32 I,FVector2D UV)
            {
                FProcMeshVertex P;
                P.Position=Ring[I];
                P.Normal=Normal;
                P.UV0=UV;
                P.Tangent=FProcMeshTangent((Ring[B]-Ring[A]).GetSafeNormal(),true);
                P.Color=FColor::White;
                S.SectionLocalBox+=P.Position;
                S.ProcIndexBuffer.Add(uint32(S.ProcVertexBuffer.Add(P)));
            };
            Add(A,U); Add(B,V); Add(C,W);
        };
        constexpr int32 Stride=2*N;
        for (int32 L=1;L<int32(UE_ARRAY_COUNT(Rows));++L)
        {
            for (int32 K=0;K<Stride;++K)
            {
                const int32 A=(L-1)*Stride+K,B=(L-1)*Stride+(K+1)%Stride;
                auto UV=[&](int32 I,int32 J)
                {
                    const double Page=K>=N ? .5 : 0.;
                    const int32 Offset=K%N+I;
                    const double X=K%N<12 ? Page+.004+Offset*(.492/12.) :
                        Page+.496-(Offset-12)*.0015;
                    return FVector2D(X,.5-Rows[J].Z*.0429);
                };
                Face(A,B,B+Stride,UV(0,L-1),UV(1,L-1),UV(1,L));
                Face(A,B+Stride,A+Stride,UV(0,L-1),UV(1,L),UV(0,L));
            }
        }
        for (int32 End:{0,1})
        {
            const int32 Offset=End*(int32(UE_ARRAY_COUNT(Rows))-1)*Stride;
            const int32 Middle=Ring.Add(FVector(0.,0.,Rows[Offset/Stride].Z));
            for (int32 K=0;K<Stride;++K)
            {
                const int32 A=Offset+K,B=Offset+(K+1)%Stride;
                Face(Middle,End ? A : B,End ? B : A,{.013,.018},{.023,.024},{.012,.025});
            }
        }
        return S;
    }

    void Build(AActor* Owner)
    {
        const FString Path=WLGStream::ApartmentFile(TEXT("Flour.png"));
        UTexture2D* Atlas=Path.IsEmpty() ? nullptr : FImageUtils::ImportFileAsTexture2D(Path);
        auto* Base=LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Engine/EngineMaterials/Widget3DPassThrough_Opaque_OneSided.Widget3DPassThrough_Opaque_OneSided"));
        if (!Atlas || !Base)
        {
            UE_LOG(LogTemp,Warning,TEXT("WLG_LOFT missing flour artwork"));
            return;
        }
        auto* C=NewObject<UProceduralMeshComponent>(Owner,NAME_None,RF_Transient);
        C->SetupAttachment(Owner->GetRootComponent());
        C->SetMobility(EComponentMobility::Movable);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetGenerateOverlapEvents(false);
        C->SetCanEverAffectNavigation(false);
        C->SetRelativeTransform(Rest());
        auto* Paper=UMaterialInstanceDynamic::Create(Base,C);
        if (!Paper) return;
        Paper->SetTextureParameterValue(TEXT("SlateUI"),Atlas);
        Paper->SetVectorParameterValue(TEXT("TintColorAndOpacity"),FLinearColor(.66f,.55f,.42f,1.f));
        C->SetMaterial(0,Paper);
        C->SetProcMeshSection(0,Fold());
        C->RegisterComponent();
        Mesh=C;
    }

    bool Tick(APlayerController* PC,const FVector& Eye,const FRotator& View,
              double Dt,bool Free,bool Use)
    {
        auto* C=Mesh.Get();
        const bool Start=Motion.Active();
        const FVector Centre=C ? C->GetComponentLocation() : Eye;
        const FVector Delta=Centre-Eye;
        Prompt=C && Free && !Start && Delta.SizeSquared()<150.*150. &&
            FVector::DotProduct(Delta.GetSafeNormal(),View.Vector())>.965;
        float DX=0.f,DY=0.f;
        if (Start) PC->GetInputMouseDelta(DX,DY);
        const auto Held=[PC](const FKey& Key)
        {
            return PC->IsInputKeyDown(Key) || PC->WasInputKeyJustPressed(Key);
        };
        Motion.Tick(Dt,C && Free,Prompt,Use,Held(EKeys::Escape) || Held(EKeys::RightMouseButton),DX,DY);
        const bool Now=Motion.Active();
        if (!Start && !Now) return false;
        Prompt=false;
        if (!C) { Motion.Reset(); return true; }
        if (Start!=Now)
        {
            C->SetCastShadow(!Now);
            UE_LOG(LogTemp,Display,TEXT("WLG_FLOUR inspecting=%d"),int32(Now));
        }
        if (!Now) { C->SetRelativeTransform(Rest()); return true; }

        const FTransform Home=Rest()*C->GetAttachParent()->GetComponentTransform();
        const FQuat Camera=View.Quaternion();
        const FQuat Tilt=FRotator(Motion.Pitch,0.,0.).Quaternion();
        const FQuat Turn=FRotator(0.,Motion.Yaw,0.).Quaternion();
        // Measure the viewport projection to fit the package at non-default
        // FOV and on ultrawide screens without changing the player's camera.
        const FVector Target=Eye+View.Vector()*38.;
        int32 Width=0,Height=0;
        PC->GetViewportSize(Width,Height);
        FVector2D A,B;
        double Size=1.;
        if (Height>0 && PC->ProjectWorldLocationToScreen(Target,A) &&
            PC->ProjectWorldLocationToScreen(Target+Camera.RotateVector(FVector(0.,0.,11.5)),B))
            Size=FMath::Clamp(.268*Height/FMath::Max(1.,A.Y-B.Y),.55,1.42);
        const double T=Motion.Blend;
        const FVector Position=FMath::Lerp(Home.GetLocation(),Target,T)+FVector(0.,0.,36.*T*(1.-T));
        const FQuat Rotation=FQuat::Slerp(Home.GetRotation(),Camera*Tilt*Turn,T);
        C->SetWorldTransform(FTransform(Rotation,Position,FVector(FMath::Lerp(1.,Size,T))));
        return true;
    }

    bool Draw(UCanvas* Canvas) const
    {
        const bool Inspect=Motion.Active();
        if (!Prompt && !Inspect) return false;
        const double W=Canvas->SizeX,H=Canvas->SizeY;
        const double K=FMath::Min(W/1280.,H/720.),Y=H*.918;
        const double X=W*.5-(Inspect ? 208. : 108.)*K;
        FWLGKeycap::Draw(Canvas,{X,Y},K,42.,TEXT("E"));
        WLGStream::Text(Canvas,Inspect ? TEXT("Положить     ·     Мышь — повернуть") :
                                      TEXT("Рассмотреть муку"),
                        {W*.5+22.*K,Y},23.*K,(Inspect ? 395. : 195.)*K,WLGStream::Snow,true,true);
        return true;
    }
};
