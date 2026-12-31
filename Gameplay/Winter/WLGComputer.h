#pragma once

#include "CoreMinimal.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "ProceduralMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/PawnMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "RHITypes.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "WLGStream.h"
#include "WLGRetro.h"

// StreamHouse only. Components belong to the same transient actor as the
// log walls, so the desk follows the cabin frame in both story and preview.
class FWLGComputer
{
    FWLGRetro Game;
    using FDemo=WLGRetro::FAttract;
    FDemo Demo;
    TArray64<uint8> Sheet;
    TStrongObjectPtr<UTexture2D> ScreenArt;
    TWeakObjectPtr<UStaticMeshComponent> Monitor;
    struct FFrame
    {
        FUpdateTextureRegion2D Region{0,0,0,0,FDemo::Width,FDemo::Height};
        uint8 Pixels[FDemo::Width*FDemo::Height*4];
    };
    TSharedPtr<FFrame,ESPMode::ThreadSafe> Pending;
    TWeakObjectPtr<AActor> Room;
    TWeakObjectPtr<APlayerController> Controller;
    TWeakObjectPtr<APawn> Walker;
    bool Playing=false, Prompt=false, UseHeld=false, JumpHeld=false, RestartHeld=false;

    static FVector Screen() { return {241.,-285.7,112.}; }

    static bool Near(const FVector& P)
    {
        const FVector D=P-Screen();
        return D.Y>24. && FMath::Abs(D.X)<96. && D.SizeSquared2D()<178.*178. &&
               P.Z>12. && P.Z<170.;
    }

    void Animate(const FVector& Local,float Dt)
    {
        auto* Surface=Monitor.Get();
        if (!Surface || !ScreenArt.IsValid() || !ScreenArt->GetResource() ||
            Local.Y<=Screen().Y || FVector::DistSquared(Local,Screen())>930.*930. ||
            !Surface->WasRecentlyRendered(.35f) || !Demo.Advance(Dt)) return;
        // Hold the upload until the render thread has consumed it. Skip a
        // frame if the game thread is ahead. Never queue another allocation.
        if (!Pending.IsValid() || !Pending.IsUnique()) return;
        Demo.Render(Sheet.GetData(),Pending->Pixels,WLGWords::Language==WLGWords::English);
        ScreenArt->UpdateTextureRegions(0,1,&Pending->Region,FDemo::Width*4,4,Pending->Pixels,
            [Hold=Pending](uint8*,const FUpdateTextureRegion2D*) { (void)Hold; });
    }

    bool Picture(AActor* Owner,UStaticMesh* Plane)
    {
        auto* Base=LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Engine/EngineMaterials/Widget3DPassThrough_Opaque_OneSided.Widget3DPassThrough_Opaque_OneSided"));
        if (!Plane || !Base) return false;
        if (!FWLGRetro::BuildSheet(Sheet)) return false;
        Pending=MakeShared<FFrame,ESPMode::ThreadSafe>();
        Demo.Advance(.25);
        Demo.Render(Sheet.GetData(),Pending->Pixels,WLGWords::Language==WLGWords::English);
        const TConstArrayView64<uint8> Image(Pending->Pixels,sizeof(Pending->Pixels));
        ScreenArt.Reset(UTexture2D::CreateTransient(FDemo::Width,FDemo::Height,PF_B8G8R8A8,NAME_None,Image));
        auto* Art=ScreenArt.Get();
        if (!Art) return false;
        Art->SRGB=true;
        Art->Filter=TF_Bilinear;
        Art->AddressX=Art->AddressY=TA_Clamp;
        Art->UpdateResource();
        auto* Glass=NewObject<UStaticMeshComponent>(Owner,NAME_None,RF_Transient);
        auto* Tint=UMaterialInstanceDynamic::Create(Base,Glass);
        if (!Tint) return false;
        Tint->SetTextureParameterValue(TEXT("SlateUI"),Art);
        Tint->SetVectorParameterValue(TEXT("TintColorAndOpacity"),FLinearColor::White);
        Glass->SetupAttachment(Owner->GetRootComponent());
        Glass->SetMobility(EComponentMobility::Movable);
        Glass->SetStaticMesh(Plane);
        Glass->SetMaterial(0,Tint);
        Glass->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Glass->SetCanEverAffectNavigation(false);
        Glass->SetGenerateOverlapEvents(false);
        Glass->SetCastShadow(false);
        Glass->SetVisibleInRayTracing(false);
        const double Scale=FMath::Min(46./Art->GetSizeX(),30./Art->GetSizeY());
        const FQuat Facing=FRotationMatrix::MakeFromXZ(FVector(1.,0.,0.),FVector(0.,1.,0.)).ToQuat();
        Glass->SetRelativeTransform(FTransform(Facing,Screen(),FVector(Scale*Art->GetSizeX()*.01,Scale*Art->GetSizeY()*.01,1.)));
        Glass->RegisterComponent();
        Monitor=Glass;
        return true;
    }

    // All ABS parts and lettering share a single static set of four sections.
    // In cabin space the player faces -Y. Right is +X on the keys and bezel.
    static void Hardware(FProcMeshSection* Surface)
    {
        enum { Ivory, Charcoal, Ink, Aqua };
        auto Vertex=[](FProcMeshSection& S,FVector P,FVector N)
        {
            const int32 I=S.ProcVertexBuffer.AddDefaulted();
            auto& V=S.ProcVertexBuffer[I];
            V.Position=P;
            V.Normal=N;
            const FVector T=FMath::Abs(N.Z)<.9 ? FVector(-N.Y,N.X,0.) : FVector(N.Z,0.,-N.X);
            V.Tangent=FProcMeshTangent(T.GetSafeNormal(),false);
            V.UV0={P.X*.05,(P.Y-P.Z)*.05};
            S.SectionLocalBox+=P;
            return uint32(I);
        };
        auto Quad=[](FProcMeshSection& S,uint32 A,uint32 B,uint32 C,uint32 D)
        {
            S.ProcIndexBuffer.Append({A,B,C,A,C,D});
        };
        // Rounded rectangular sections. Roll both lips and taper the keycaps
        // towards their flat printing face. Dimensions are the outer bounds.
        auto Mould=[&](int Mat,FVector At,FVector Size,double R,double Lip,bool Front=false,double Taper=0.)
        {
            auto& S=Surface[Mat];
            const FVector Axis=Front ? FVector(0.,1.,0.) : FVector(0.,0.,1.);
            const FVector Down=Front ? FVector(0.,0.,-1.) : FVector(0.,1.,0.);
            const double W=Size.X*.5,H=(Front ? Size.Z : Size.Y)*.5,D=(Front ? Size.Y : Size.Z)*.5;
            const int Steps=R>.6 ? 4 : 2;
            const int Count=4*(Steps+1);
            const uint32 Back=Vertex(S,At-Axis*D,-Axis),Face=Vertex(S,At+Axis*D,Axis);
            constexpr double K=.7071067811865476;
            for (int I=0;I<Count;++I)
            {
                const int Corner=I/(Steps+1);
                const double Angle=(Corner+double(I%(Steps+1))/Steps)*1.5707963267948966;
                const FVector Radial=FVector(FMath::Cos(Angle),0.,0.)+Down*FMath::Sin(Angle);
                const FVector Root=At+FVector((Corner==0 || Corner==3 ? 1. : -1.)*(W-R),0.,0.)
                                     +Down*((Corner<2 ? 1. : -1.)*(H-R));
                const FVector Side=(Radial+Axis*(Taper/(2.*(D-Lip)))).GetSafeNormal();
                const uint32 A=Vertex(S,Root+Radial*(R-Lip)-Axis*D,-Axis);
                Vertex(S,Root+Radial*(R-Lip+K*Lip)-Axis*(D-Lip+K*Lip),(Radial-Axis)*K);
                Vertex(S,Root+Radial*R-Axis*(D-Lip),Side);
                Vertex(S,Root+Radial*(R-Taper)+Axis*(D-Lip),Side);
                Vertex(S,Root+Radial*(R-Taper-Lip+K*Lip)+Axis*(D-Lip+K*Lip),(Radial+Axis)*K);
                Vertex(S,Root+Radial*(R-Taper-Lip)+Axis*D,Axis);
                const uint32 B=I+1<Count ? A+6 : Face+1;
                S.ProcIndexBuffer.Append({Back,A,B,Face,B+5,A+5});
                for (uint32 J=0;J<5;++J) Quad(S,A+J,A+J+1,B+J+1,B+J);
            }
        };
        // One flat quad per uninterrupted line of ink, including the CRT badge.
        auto Print=[&](int Mat,FVector At,const char* Text,double Dot,bool Front=false)
        {
            struct FLetter { char Code; uint8 Rows[7]; };
            static constexpr FLetter Type[]={
                {'A',{14,17,17,31,17,17,17}}, {'B',{30,17,17,30,17,17,30}},
                {'C',{15,16,16,16,16,16,15}}, {'D',{30,17,17,17,17,17,30}},
                {'E',{31,16,16,30,16,16,31}}, {'F',{31,16,16,30,16,16,16}},
                {'G',{15,16,16,23,17,17,15}}, {'H',{17,17,17,31,17,17,17}},
                {'I',{31,4,4,4,4,4,31}},      {'J',{7,2,2,2,2,18,12}},
                {'K',{17,18,20,24,20,18,17}}, {'L',{16,16,16,16,16,16,31}},
                {'M',{17,27,21,21,17,17,17}}, {'N',{17,25,25,21,19,19,17}},
                {'O',{14,17,17,17,17,17,14}}, {'P',{30,17,17,30,16,16,16}},
                {'Q',{14,17,17,17,21,18,13}}, {'R',{30,17,17,30,20,18,17}},
                {'S',{15,16,16,14,1,1,30}},   {'T',{31,4,4,4,4,4,4}},
                {'U',{17,17,17,17,17,17,14}}, {'V',{17,17,17,17,17,10,4}},
                {'W',{17,17,17,21,21,21,10}}, {'X',{17,17,10,4,10,17,17}},
                {'Y',{17,17,10,4,4,4,4}},     {'Z',{31,1,2,4,8,16,31}},
                {'0',{14,17,19,21,25,17,14}}, {'1',{4,12,4,4,4,4,14}},
                {'2',{14,17,1,2,4,8,31}},     {'3',{30,1,1,14,1,1,30}},
                {'4',{2,6,10,18,31,2,2}},     {'5',{31,16,16,30,1,1,30}},
                {'6',{14,16,16,30,17,17,14}}, {'7',{31,1,2,4,8,8,8}},
                {'8',{14,17,17,14,17,17,14}}, {'9',{14,17,17,15,1,1,14}},
                {'-',{0,0,0,31,0,0,0}},       {'+',{0,4,4,31,4,4,0}},
                {'[',{14,8,8,8,8,8,14}},      {']',{14,2,2,2,2,2,14}},
                {';',{0,4,4,0,4,4,8}},        {':',{0,4,4,0,4,4,0}},
                {',',{0,0,0,0,4,4,8}},        {'.',{0,0,0,0,0,6,6}},
                {'/',{1,1,2,4,8,16,16}},      {'=',{0,0,31,0,31,0,0}},
                {'<',{0,4,8,31,8,4,0}},       {'>',{0,4,2,31,2,4,0}},
                {'^',{4,14,21,4,4,4,0}},      {'v',{0,4,4,4,21,14,4}}
            };
            auto& S=Surface[Mat];
            const FVector N=Front ? FVector(0.,1.,0.) : FVector(0.,0.,1.);
            const FVector Down=Front ? FVector(0.,0.,-Dot) : FVector(0.,Dot,0.);
            int Len=0;
            while (Text[Len]) ++Len;
            for (int I=0;I<Len;++I) for (const auto& Letter:Type)
            {
                if (Text[I]!=Letter.Code) continue;
                for (int Y=0;Y<7;++Y)
                {
                    const int Mask=Letter.Rows[Y];
                    for (int X=0;X<5;)
                    {
                        if (!(Mask & (16>>X))) {++X;continue;}
                        const int Start=X++;
                        while (X<5 && (Mask & (16>>X))) ++X;
                        const FVector P=At+FVector((6*I+Start-(6*Len-1)*.5)*Dot,0.,0.)+Down*(Y-3.5);
                        const FVector Run((X-Start)*Dot,0.,0.);
                        const uint32 A=Vertex(S,P,N);
                        Vertex(S,P+Down,N);
                        Vertex(S,P+Down+Run,N);
                        Vertex(S,P+Run,N);
                        Quad(S,A,A+1,A+2,A+3);
                    }
                }
                break;
            }
        };

        // Cream ABS, dark reveals at the joints and a recessed disk drive.
        Mould(Ivory,{241.,-306.,81.},{59.,43.,10.},1.95,.72,true);
        Mould(Charcoal,{241.,-284.47,81.},{56.,.9,7.2},1.12,.24,true);
        Mould(Ink,{254.,-284.,82.},{21.,.55,1.5},.64,.18,true);
        Mould(Ivory,{262.,-283.76,79.7},{4.,1.,1.4},.42,.19,true);
        Mould(Ink,{217.,-284.,81.},{5.7,.58,5.1},.9,.15,true);
        Mould(Aqua,{217.,-283.53,81.},{4.8,1.1,4.2},.67,.31,true);
        Mould(Ivory,{217.,-282.965,81.8},{.25,.075,1.15},.1,.03,true);

        // Shadow line between the stepped bell and bezel. Both layers
        // behind the 46 x 30 cm picture finish strictly behind Y = -285.7.
        Mould(Ivory,{241.,-316.,110.},{46.,29.,35.},3.7,1.65,true);
        Mould(Charcoal,{241.,-302.9,110.},{53.,2.,41.},3.35,.51,true);
        Mould(Ivory,{241.,-295.,110.},{57.,16.,44.},3.6,1.17,true);
        Mould(Charcoal,{241.,-286.75,112.},{51.8,1.45,35.6},2.9,.52,true);
        Mould(Ink,{241.,-286.23,112.},{49.7,.65,33.6},2.25,.21,true);
        Mould(Aqua,{241.,-286.74,92.},{8.5,.72,2.7},.52,.16,true);
        Print(Ivory,{241.,-286.35,92.},"WLG",.258,true);

        // Fine moulded flutes pick up the existing CRT light. Bury the ends
        // in the parent panel and vary the normals across each raised crest.
        auto Flutes=[&](int Mat,FVector At,FVector N,FVector Along,double Length,int Ribs)
        {
            auto& S=Surface[Mat];
            const FVector Across=FVector::CrossProduct(N,Along);
            constexpr double Height[]={-.018,.016,.055,.016};
            constexpr double Slope[]={0.,.32,0.,-.32};
            for (int I=0;I<=4*Ribs;++I)
            {
                const FVector Centre=At+Across*((I-2*Ribs)*.135);
                for (int J=0;J<4;++J)
                {
                    const bool End=J==0 || J==3;
                    const double U=(J<2 ? -1. : 1.)*(Length*.5-(End ? 0. : .25));
                    const FVector P=Centre+Along*U+N*(End ? -.04 : Height[I%4]);
                    const uint32 A=Vertex(S,P,(N-Across*Slope[I%4]).GetSafeNormal());
                    if (I && J) Quad(S,A-5,A-1,A,A-4);
                }
            }
        };
        for (double Sign:{-1.,1.})
        {
            Flutes(Ivory,{241.+Sign*28.5,-295.,109.},{Sign,0.,0.},{0.,1.,0.},11.,18);
            Flutes(Ivory,{241.+Sign*16.,-295.,132.},{0.,0.,1.},{0.,1.,0.},10.,14);
        }
        Flutes(Charcoal,{233.,-284.02,81.},{0.,1.,0.},{1.,0.,0.},13.8,10);

        // Sloped key skirts, full-size legends and contrasting modifiers.
        Mould(Ivory,{241.,-270.,77.2},{54.,17.,2.4},1.48,.57);
        Mould(Charcoal,{241.,-270.,78.38},{51.,15.,.56},.78,.16);
        int Row=0;
        double Column=0.;
        auto Key=[&](const char* Label,double Units,int Mat)
        {
            const double X=241.+(Column+.5*Units-7.5)*3.24,Y=-275.68+2.84*Row;
            Mould(Mat,{X,Y,79.20},{Units*3.24-.26,2.60,1.20},.39,.13,false,.14);
            Print(Mat==Ivory ? Ink : Ivory,{X,Y,79.835},Label,Label[0] && Label[1] ? .182 : .218);
            if (Label[0]=='F' || Label[0]=='J')
                Mould(Ivory,{X,Y+.89,79.83},{.78,.12,.10},.052,.03);
            Column+=Units;
        };
        auto RowKeys=[&](const char* Text,int Mat)
        {
            for (;*Text;++Text)
            {
                const char Label[]={*Text,0};
                Key(Label,1.,Mat);
            }
        };
        auto Next=[&](){++Row;Column=0.;};
        Key("ESC",1.5,Aqua); RowKeys("1234567890-+",Ivory); Key("DEL",1.5,Charcoal);
        Next();
        Key("TAB",1.75,Charcoal); RowKeys("QWERTYUIOP[]",Ivory); Key("=",1.25,Ivory);
        Next();
        Key("CAPS",2.,Charcoal); RowKeys("ASDFGHJKL;:",Ivory); Key("RET",2.,Aqua);
        Next();
        Key("SHIFT",2.5,Charcoal); RowKeys("ZXCVBNM,./",Ivory); Key("SHIFT",2.5,Charcoal);
        Next();
        Key("CTRL",2.,Charcoal); Key("ALT",1.5,Charcoal); Key("",6.,Ivory);
        Key("ALT",1.5,Charcoal); RowKeys("<^v>",Charcoal);

        Mould(Ink,{286.,-276.,77.8},{17.,15.,3.6},2.25,.65);
        Mould(Aqua,{286.,-276.,79.8},{15.,13.,1.5},1.65,.42);
    }

public:
    bool Active() const { return Playing; }

    void Stop()
    {
        if (Playing)
        {
            if (auto* PC=Controller.Get())
            {
                PC->SetIgnoreLookInput(false);
                PC->SetIgnoreMoveInput(false);
            }
            Game.Reset();
        }
        Controller.Reset();
        Walker.Reset();
        Playing=Prompt=JumpHeld=RestartHeld=false;
    }

    void Reset()
    {
        Stop();
        Room.Reset();
        Monitor.Reset();
        ScreenArt.Reset();
        Pending.Reset();
        Sheet.Empty();
        Demo=FDemo{};
        UseHeld=false;
    }

    void Build(AActor* Owner,UStaticMesh* Cabin)
    {
        Reset();
        if (!IsValid(Owner) || !Cabin || !Owner->GetRootComponent()) return;
        auto* Cube=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube"));
        auto* Tube=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
        auto* Ball=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Sphere.Sphere"));
        if (!Cube || !Tube || !Ball) return;
        // Reuse the cabin atlas and batch the keyboard, vents and timber.
        auto Slot=[&](const TCHAR* Name)
        {
            return Cabin->GetMaterial(Cabin->GetMaterialIndex(FName(Name)));
        };
        auto* Oak=Slot(TEXT("M_Cabin_Oak"));
        auto* Wood=Slot(TEXT("M_Cabin_Walnut"));
        auto* Cream=Slot(TEXT("M_Cabin_Cream"));
        auto* Black=Slot(TEXT("M_Cabin_Black"));
        auto* Metal=Slot(TEXT("M_Cabin_Graphite"));
        auto* Jade=Slot(TEXT("M_Cabin_Teal"));
        auto* Amber=Slot(TEXT("M_Cabin_Amber"));
        if (!Oak || !Wood || !Cream || !Black || !Metal || !Jade || !Amber) return;
        struct FBatch
        {
            UStaticMesh* Shape;
            UMaterialInterface* Ink;
            TArray<FTransform> Pieces;
        };
        TArray<FBatch> Groups;
        auto Part=[&](UStaticMesh* Mesh,UMaterialInterface* Material,FVector P,FVector Size,FRotator Rot=FRotator::ZeroRotator)
        {
            const FTransform Pose(Rot,P,Size*.01);
            for (auto& Group:Groups)
                if (Group.Shape==Mesh && Group.Ink==Material) {Group.Pieces.Add(Pose); return;}
            Groups.Add(FBatch{Mesh,Material,{Pose}});
        };
        // A writing desk just beyond the end of the bench. Nothing projects
        // into the runner, the doorway or the knock interaction on the west wall.
        Part(Cube,Oak,{246.,-296.,73.5},{132.,78.,5.});
        Part(Cube,Wood,{246.,-296.,69.5},{128.,74.,3.});
        for (double X:{188.,304.})
        {
            for (double Y:{-327.,-265.}) Part(Cube,Wood,{X,Y,34.},{8.,8.,68.});
            Part(Cube,Oak,{X,-296.,19.},{7.,62.,5.});
        }
        Part(Cube,Wood,{246.,-325.,19.},{116.,6.,6.});
        // The chair is baked into SM_WLG_Cabin. Keep its blocking box below.
        auto* Shell=NewObject<UProceduralMeshComponent>(Owner,NAME_None,RF_Transient);
        Shell->SetupAttachment(Owner->GetRootComponent());
        Shell->SetMobility(EComponentMobility::Movable);
        Shell->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Shell->SetCanEverAffectNavigation(false);
        Shell->SetGenerateOverlapEvents(false);
        Shell->SetVisibleInRayTracing(false);
        FProcMeshSection Surface[4];
        Hardware(Surface);
        UMaterialInterface* Finish[]={Cream,Metal,Black,Jade};
        for (int32 I=0;I<4;++I)
        {
            Shell->SetMaterial(I,Finish[I]);
            Shell->SetProcMeshSection(I,Surface[I]);
        }
        Shell->RegisterComponent();

        // Turned controls, slotted vents, power lamp and joystick boot.
        Part(Ball,Amber,{223.,-283.9,81.},{1.4,.84,1.4});
        Part(Tube,Metal,{241.,-307.,87.},{32.,32.,2.});
        Part(Tube,Black,{241.,-307.,88.26},{27.,27.,.62});
        Part(Tube,Metal,{241.,-307.,90.15},{23.,23.,4.9});
        Part(Cube,Black,{270.7,-295.,76.75},{2.5,1.35,1.35});
        for (double Sign:{-1.,1.})
        {
            const double X=259.+Sign*3.;
            Part(Tube,Black,{X,-286.94,92.},{4.25,4.25,.4},FRotator(0.,0.,90.));
            Part(Tube,Metal,{X,-286.,92.},{3.6,3.6,1.8},FRotator(0.,0.,90.));
            Part(Cube,Cream,{X,-285.08,92.98},{.23,.12,1.06});
            for (int I=0;I<9;++I)
                Part(Cube,Metal,{241.+Sign*23.,-325.+2.35*I,120.},{.17,1.1,7.4});
            for (int I=0;I<8;++I)
                Part(Cube,Metal,{241.+Sign*(6.3+1.65*I),-315.,127.5},{.76,13.,.17});
        }
        for (int I=0;I<12;++I)
            Part(Cube,Metal,{218.+1.45*I,-286.96,92.},{.68,.22,2.9});
        for (int I=0;I<3;++I)
            Part(Tube,Black,{284.,-276.,80.78+I*.56},{7.-I*1.6,7.-I*1.6,.72});
        Part(Tube,Metal,{284.,-276.,84.5},{1.9,1.9,9.});
        Part(Ball,Amber,{284.,-276.,89.},{6.,6.,6.});
        Part(Tube,Amber,{291.,-273.,81.},{3.5,3.5,1.6});
        Part(Cube,Black,{286.,-289.,76.4},{.65,12.,.7});
        Part(Cube,Black,{278.,-295.,76.4},{16.,.65,.7});
        for (const auto& Group:Groups)
        {
            auto* C=NewObject<UInstancedStaticMeshComponent>(Owner,NAME_None,RF_Transient);
            C->SetupAttachment(Owner->GetRootComponent());
            C->SetMobility(EComponentMobility::Movable);
            C->SetStaticMesh(Group.Shape);
            C->SetMaterial(0,Group.Ink);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetCanEverAffectNavigation(false);
            C->SetGenerateOverlapEvents(false);
            C->SetVisibleInRayTracing(false);
            C->SetForceDisableNanite(true);
            C->AddInstances(Group.Pieces,false,false,false);
            C->RegisterComponent();
        }
        auto* Stopper=NewObject<UBoxComponent>(Owner,NAME_None,RF_Transient);
        Stopper->SetupAttachment(Owner->GetRootComponent());
        Stopper->SetMobility(EComponentMobility::Movable);
        Stopper->SetRelativeLocation({246.,-296.,42.});
        Stopper->SetBoxExtent({66.,39.,42.});
        Stopper->SetCollisionProfileName(TEXT("BlockAll"));
        Stopper->SetCanEverAffectNavigation(false);
        Stopper->SetGenerateOverlapEvents(false);
        Stopper->RegisterComponent();
        auto* Seat=NewObject<UBoxComponent>(Owner,NAME_None,RF_Transient);
        Seat->SetupAttachment(Owner->GetRootComponent());
        Seat->SetMobility(EComponentMobility::Movable);
        Seat->SetRelativeLocation({241.,-216.,42.});
        Seat->SetBoxExtent({22.,23.,42.});
        Seat->SetCollisionProfileName(TEXT("BlockAll"));
        Seat->SetCanEverAffectNavigation(false);
        Seat->SetGenerateOverlapEvents(false);
        Seat->RegisterComponent();
        auto* Plane=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Plane.Plane"));
        if (Picture(Owner,Plane))
        {
            auto* Light=NewObject<UPointLightComponent>(Owner,NAME_None,RF_Transient);
            Light->SetupAttachment(Owner->GetRootComponent());
            Light->SetMobility(EComponentMobility::Movable);
            Light->SetRelativeLocation({241.,-269.,108.});
            Light->SetIntensityUnits(ELightUnits::Candelas);
            Light->SetLightColor({.27f,.61f,1.f});
            Light->SetIntensity(.43f);
            Light->SetAttenuationRadius(92.f);
            Light->SetCastShadows(false);
            Light->RegisterComponent();
        }
        else UE_LOG(LogTemp,Warning,TEXT("WLG_COMPUTER attract screen unavailable, cabinet still playable"));
        Room=Owner;
    }

    // Return true for a consumed frame, including entry and exit. The caller
    // must not run story input, walk, a jump or the knock FSM on those frames.
    bool Tick(APlayerController* PC,APawn* Pawn,float Dt,bool Free)
    {
        const auto Down=[PC](const FKey& K)
        {
            return PC->IsInputKeyDown(K) || PC->WasInputKeyJustPressed(K);
        };
        const bool Use=Down(EKeys::E), Jump=Down(EKeys::SpaceBar), Again=Down(EKeys::R);
        const bool EnterOrExit=Use && !UseHeld;
        const bool Hop=Jump && !JumpHeld;
        const bool Restart=Again && !RestartHeld;
        UseHeld=Use; JumpHeld=Jump; RestartHeld=Again;
        Prompt=false;
        auto* Owner=Room.Get();
        const bool Nearby=Free && Owner && PC->GetViewTarget()==Pawn &&
            Near(Owner->GetActorTransform().InverseTransformPosition(Pawn->GetActorLocation()));
        if (Playing)
        {
            if (!Nearby || PC!=Controller.Get() || Pawn!=Walker.Get() || EnterOrExit)
            {
                Stop();
                UE_LOG(LogTemp,Display,TEXT("WLG_COMPUTER release"));
                return true;
            }
            Game.Tick(Pawn->GetWorld(),Dt,Down(EKeys::A) || Down(EKeys::Left),Down(EKeys::D) || Down(EKeys::Right),Hop,Restart);
            return true;
        }
        if (Owner && !EnterOrExit)
            Animate(Owner->GetActorTransform().InverseTransformPosition(Pawn->GetActorLocation()),Dt);
        if (!Nearby || PC->IsMoveInputIgnored() || PC->IsLookInputIgnored()) return false;
        auto* Move=Pawn->GetMovementComponent();
        if (!Move || !Move->IsMovingOnGround()) return false;
        FVector Eye;
        FRotator View;
        PC->GetPlayerViewPoint(Eye,View);
        const FVector Aim=Owner->GetActorTransform().TransformPosition(Screen())-Eye;
        if (FVector::DotProduct(View.Vector(),Aim.GetSafeNormal())<.68) return false;
        Prompt=true;
        if (!EnterOrExit) return false;
        if (!Game.Start())
        {
            Game.Reset();
            UE_LOG(LogTemp,Warning,TEXT("WLG_COMPUTER could not start"));
            return true;
        }
        Controller=PC;
        Walker=Pawn;
        Prompt=false;
        Playing=true;
        PC->SetIgnoreMoveInput(true);
        PC->SetIgnoreLookInput(true);
        Pawn->ConsumeMovementInputVector();
        Move->StopMovementImmediately();
        UE_LOG(LogTemp,Display,TEXT("WLG_COMPUTER start"));
        return true;
    }

    bool Draw(UCanvas* C) const
    {
        if (Playing) { Game.Draw(C); return true; }
        if (!Prompt) return false;
        WLGStream::Text(C,TEXT("[ E ]   Сыграть в «Зимнюю искру»"),
                        {C->SizeX*.5,C->SizeY*.81},C->SizeY*.037,C->SizeX*.86,WLGStream::Snow,true,true);
        return true;
    }
};
