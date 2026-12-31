#pragma once
#include "WLGStream.h"
#include "ProceduralMeshComponent.h"

// The joke lives on the raised SM_WLG_Ad relief at the willow, not on the HUD.
// Keep its paper, brass pin, blanket, two faces and the mock button in place.
struct FWLGNoticeAd
{
    int32 Printed=INDEX_NONE;

    // Authoring centimetres relative to the nail. +X faces the reader.
    // The closed, bevelled pin encloses the old two beads and crossed strips.
    static void Heart(TArray<FVector>& V,TArray<int32>& T)
    {
        constexpr int32 Steps=16,Count=4*Steps;
        constexpr double Centre=-14.18;
        const double Profile[][2]={{0.,.77},{1.78,1.},{3.04,1.},{3.24,.975},
                                   {3.41,.91},{3.59,.71},{3.71,.38}};
        const int32 Rings=UE_ARRAY_COUNT(Profile);
        V.Reserve(Rings*Count+2);
        T.Reserve(6*Rings*Count);
        for (const auto& Band:Profile)
        {
            for (int32 I=0;I<Count;++I)
            {
                const int32 J=I<=2*Steps ? I : Count-I;
                const double U=double(J<=Steps ? J : J-Steps)/Steps;
                const double B=1.-U;
                auto Cubic=[&](double A,double P,double Q,double End)
                {
                    return B*B*B*A+3.*B*B*U*P+3.*B*U*U*Q+U*U*U*End;
                };
                const double Y=J<=Steps ? Cubic(0.,.88,3.,3.) : Cubic(3.,3.,1.05,0.);
                const double Z=J<=Steps ? Cubic(-13.,-11.65,-11.68,-13.62) :
                                           Cubic(-13.62,-15.15,-16.29,-17.24);
                V.Add(FVector(Band[0],(I<=2*Steps ? Y : -Y)*Band[1],Centre+(Z-Centre)*Band[1]));
            }
        }
        const int32 Back=V.Add(FVector(0.,0.,Centre));
        const int32 Front=V.Add(FVector(3.75,0.,Centre));
        const int32 Last=(Rings-1)*Count;
        for (int32 I=0;I<Count;++I)
        {
            const int32 J=(I+1)%Count;
            T.Append({Back,J,I,Front,Last+I,Last+J});
            for (int32 Ring=0;Ring<Last;Ring+=Count)
            {
                const int32 A=Ring+I,B=Ring+J;
                T.Append({A,B,A+Count,B,B+Count,A+Count});
            }
        }
    }

    static void Pin(UStaticMeshComponent* Board)
    {
        UStaticMesh* Mesh=Board->GetStaticMesh();
        const int32 Slot=Mesh->GetMaterialIndex(TEXT("M_Cranberry"));
        if (Slot<0 || !Mesh->GetMaterial(Slot)) return;
        AActor* Owner=Board->GetOwner();
        auto* C=NewObject<UProceduralMeshComponent>(Owner,NAME_None,RF_Transient);
        C->SetupAttachment(Board);
        C->SetMobility(EComponentMobility::Movable);
        C->SetCanEverAffectNavigation(false);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetGenerateOverlapEvents(false);
        C->SetCastShadow(false);
        TArray<FVector> V,N;
        TArray<int32> T;
        Heart(V,T);
        N.Init(FVector::ZeroVector,V.Num());
        for (int32 I=0;I<T.Num();I+=3)
        {
            const int32 A=T[I],B=T[I+1],D=T[I+2];
            const FVector Normal=FVector::CrossProduct(V[D]-V[A],V[B]-V[A]);
            N[A]+=Normal; N[B]+=Normal; N[D]+=Normal;
        }
        for (FVector& Normal:N) Normal.Normalize();
        C->CreateMeshSection(0,V,T,N,{},{},{},false);
        C->SetMaterial(0,Mesh->GetMaterial(Slot));
        Owner->AddInstanceComponent(C);
        C->RegisterComponent();
    }

    static void Lines(UCanvas* Canvas,const FString& Line,double H,FLinearColor Ink)
    {
        // Keep a single translation key and wrap at the central word boundary.
        int32 Gap=INDEX_NONE;
        for (int32 I=1;I+1<Line.Len();++I)
            if (Line[I]==TEXT(' ') && (Gap<0 || FMath::Abs(2*I-Line.Len())<FMath::Abs(2*Gap-Line.Len())))
                Gap=I;
        if (Gap<0) WLGStream::RawText(Canvas,Line,{384.,.5*H},.76*H,742.,Ink);
        else
        {
            WLGStream::RawText(Canvas,Line.Left(Gap),{384.,.25*H},.5*H,742.,Ink);
            WLGStream::RawText(Canvas,Line.Mid(Gap+1),{384.,.75*H},.5*H,742.,Ink);
        }
    }

    void Update(UStaticMeshComponent* Board)
    {
        if (!Board || !Board->IsVisible() || Printed==WLGWords::Language) return;
        UStaticMesh* Mesh=Board->GetStaticMesh();
        auto* Owner=Board->GetOwner();
        if (!Mesh || !Owner) return;
        if (Printed==INDEX_NONE) Pin(Board);
        Printed=WLGWords::Language;
        enum { Title,Distance,Offer,Button };
        struct FLabel { const TCHAR* Slot; const TCHAR* Text; int32 Height; };
        const FLabel Labels[]={
            {TEXT("M_Sign_786385bf3f"),TEXT("ОДИНОКИЕ ПОЛЕНЬЯ"),180},
            {TEXT("M_Sign_7b5e0da936"),TEXT("в 300 метрах от вас"),122},
            {TEXT("M_Sign_a4e61c7b01"),TEXT("хотят согреться в твоём камине"),130},
            {TEXT("M_Sign_024bfa96ec"),TEXT("Показать без коры"),166}
        };
        // One repaint on reveal or language change. Replace the base colour
        // only, retaining the original glTF material's lighting and UVs.
        for (int32 I=Title;I<=Button;++I)
        {
            const FLabel& Label=Labels[I];
            const int32 Slot=Mesh->GetMaterialIndex(FName(Label.Slot));
            if (Slot<0) continue;
            auto* Original=Mesh->GetMaterial(Slot);
            if (!Original) continue;
            if (Printed==WLGWords::Russian && I!=Offer)
            {
                Board->SetMaterial(Slot,Original);
                continue;
            }
            const auto Paper=FLinearColor::FromSRGBColor(I==Button ? FColor(167,30,54) : FColor(255,239,204));
            const auto Ink=FLinearColor::FromSRGBColor(I==Button ? FColor(255,247,221) :
                                                       I==Title ? FColor(148,46,39) : FColor(55,37,57));
            const int32 H=Label.Height;
            auto* RT=UKismetRenderingLibrary::CreateRenderTarget2D(Owner,768,H,RTF_RGBA8,Paper,true);
            auto* MID=UMaterialInstanceDynamic::Create(Original,Board);
            if (!RT || !MID) continue;
            WLGStream::FPanel Print;
            Print.Target=RT;
            bool Drawn=false;
            Print.Paint(Owner,[&](UCanvas* Canvas)
            {
                WLGStream::Box(Canvas,0.,0.,768.,H,Paper);
                if (I==Button)
                {
                    WLGStream::Box(Canvas,5.,5.,758.,H-10.,Ink);
                    WLGStream::Box(Canvas,8.,8.,752.,H-16.,Paper);
                }
                const FString Text=WLGWords::Game(Label.Text);
                if (I==Offer) Lines(Canvas,Text,H,Ink);
                else WLGStream::RawText(Canvas,Text,{384.,.5*H},H*.82,712.,Ink);
                Drawn=true;
            });
            if (!Drawn) continue;
            MID->SetTextureParameterValue(TEXT("BaseColorTexture"),RT);
            Board->SetMaterial(Slot,MID);
        }
    }
};
