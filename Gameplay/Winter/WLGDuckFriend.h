#pragma once
#include "WLGContact.h"

#include "CoreMinimal.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"
#include "StaticMeshResources.h"

// The unarmed fourth duck. The scene owns this transient copy, including all
// its moving parts. Never borrow or alter an actor used by the ambush or FT95.
class FWLGDuckFriend
{
    enum EPart { Body, Head, Scarf, Left, Right, FootL, FootR, Count };
    TWeakObjectPtr<AActor> Bird;
    TWeakObjectPtr<UProceduralMeshComponent> Joint[Count];
    FVector Start, Stop, Dock, Pier, P=FVector::ZeroVector;
    double Ice=0., Age=0., AlarmAge=0., Yaw=0., Stride=0.;
    bool Rig=false;

    // Pivots from the Duck.glb nodes, expressed in UE centimetres.
    static FVector Pivot(int32 Part)
    {
        switch (Part)
        {
        case Head: return FVector(5.8,0.,22.9);
        case Left: case Right: return FVector(3.6,Part==Left ? -8.5 : 8.5,18.4);
        case FootL: case FootR: return FVector(.4,Part==FootL ? -4.5 : 4.5,6.);
        default: return FVector::ZeroVector;
        }
    }

    static void Attach(AActor* Owner,UPrimitiveComponent* C,const FVector& Offset)
    {
        C->SetupAttachment(Owner->GetRootComponent());
        C->SetMobility(EComponentMobility::Movable);
        C->SetRelativeLocation(Offset);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetGenerateOverlapEvents(false);
        C->SetCanEverAffectNavigation(false);
        C->SetVisibleInRayTracing(false);
    }

    // The static import merged nodes with matching materials. Tail primaries
    // end at |Y|=6.9, the two wings begin beyond 8.5 in the shared colours.
    static int32 PartFor(FName M,const FVector& V)
    {
        if (M==TEXT("M_Plume_Buff") || M==TEXT("M_Plume_Sand") || M==TEXT("M_Plume_Indigo") ||
            M==TEXT("M_Plume_Ochre") || ((M==TEXT("M_Plume_Umber") || M==TEXT("M_Plume_Raven")) &&
            FMath::Abs(V.Y)>7.6)) return V.Y<0 ? Left : Right;
        if (M==TEXT("M_Plume_Amber") || M==TEXT("M_Plume_Feet"))
            return V.Z<10. ? (V.Y<0. ? FootL : FootR) : Head;
        if (M==TEXT("M_Wool_Knit")) return V.Z<27. ? Scarf : Head;
        if (M==TEXT("M_Plume_Mallard") || M==TEXT("M_Plume_Cheek") || M==TEXT("M_Wool_Fleece") ||
            M==TEXT("M_Fa_Ink") || M==TEXT("M_Fa_Sable") || M==TEXT("M_Fa_Thyme") || M==TEXT("M_Fa_Milk"))
            return Head;
        return Body;
    }

    // Split once on entry, preserving the original indexed geometry, material
    // UVs and tangent frames. Only component transforms change during play.
    bool Articulate(UStaticMesh* Mesh)
    {
        auto* Render=Mesh->GetRenderData();
        if (!Render || Render->LODResources.IsEmpty()) return false;
        const auto& LOD=Render->LODResources[0];
        const auto& Pos=LOD.VertexBuffers.PositionVertexBuffer;
        const auto& Attr=LOD.VertexBuffers.StaticMeshVertexBuffer;
        if (!Pos.GetAllowCPUAccess() || !Attr.GetAllowCPUAccess() || !LOD.IndexBuffer.GetAllowCPUAccess() ||
            !Pos.GetVertexData() || !Attr.GetTangentData() || !Attr.GetTexCoordData() || !Attr.GetNumTexCoords())
            return false;
        const auto Indices=LOD.IndexBuffer.GetArrayView();
        if (!Indices.Num()) return false;
        auto* Gold=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/WLG_Story/Props/Ember1001/SM_WLG_Ember1001/Materials/M_Wisp_First_Thread.M_Wisp_First_Thread"));
        int32 Used[Count]={};
        for (const FStaticMeshSection& Src:LOD.Sections)
        {
            auto* Material=Mesh->GetMaterial(Src.MaterialIndex);
            if (!Material || !Src.NumTriangles) continue;
            const FName Id=Material->GetFName();
            FProcMeshSection Out[Count];
            TMap<uint32,int32> Map[Count];
            for (uint32 I=Src.FirstIndex;I<Src.FirstIndex+3*Src.NumTriangles;I+=3)
            {
                const int32 Part=PartFor(Id,FVector(Pos.VertexPosition(Indices[I])));
                auto& S=Out[Part];
                for (uint32 J=I;J<I+3;++J)
                {
                    const uint32 V=Indices[J];
                    int32& K=Map[Part].FindOrAdd(V,INDEX_NONE);
                    if (K==INDEX_NONE)
                    {
                        K=S.ProcVertexBuffer.AddDefaulted();
                        auto& D=S.ProcVertexBuffer[K];
                        D.Position=FVector(Pos.VertexPosition(V))-Pivot(Part);
                        D.Normal=FVector(FVector4(Attr.VertexTangentZ(V)));
                        D.Tangent=FProcMeshTangent(FVector(FVector4(Attr.VertexTangentX(V))),Attr.VertexTangentZ(V).W<0.f);
                        D.UV0=FVector2D(Attr.GetVertexUV(V,0));
                        S.SectionLocalBox+=D.Position;
                    }
                    S.ProcIndexBuffer.Add(K);
                }
            }
            for (int32 I=0;I<Count;++I)
            {
                if (Out[I].ProcIndexBuffer.IsEmpty()) continue;
                Joint[I]->SetMaterial(Used[I],I==Scarf && Gold ? Gold : Material);
                Joint[I]->SetProcMeshSection(Used[I]++,Out[I]);
            }
        }
        return Used[Body] && Used[Left] && Used[Right] && Used[Head];
    }

    // Cooked meshes can discard their CPU vertex buffers. Keep the intact
    // static bird and unfold a fan of overlapping feathers from each shoulder.
    void Fallback(AActor* Owner,UStaticMesh* Mesh)
    {
        auto* Copy=NewObject<UStaticMeshComponent>(Owner,NAME_None,RF_Transient);
        Attach(Owner,Copy,FVector::ZeroVector);
        Copy->SetStaticMesh(Mesh);
        Copy->RegisterComponent();
        for (auto& C:Joint) C->ClearAllMeshSections();
        UMaterialInterface* Buff=Mesh->GetMaterial(0);
        for (const auto& M:Mesh->GetStaticMaterials())
            if (M.MaterialInterface && M.MaterialInterface->GetFName()==TEXT("M_Plume_Buff"))
                Buff=M.MaterialInterface;
        for (int32 I:{Left,Right})
        {
            FProcMeshSection S;
            for (int32 J=0;J<6;++J)
            {
                const FVector Tip(-22.+1.68*J,(I==Left ? -1. : 1.)*(3.3+J*.45),-5.-J*2.35);
                const FVector Axis=Tip.GetSafeNormal();
                const FVector Edge=FVector::CrossProduct(Axis,FVector::RightVector).GetSafeNormal();
                const FVector Up=FVector::CrossProduct(Axis,Edge);
                for (int32 K=0;K<=10;++K)
                for (int32 L=0;L<=8;++L)
                {
                    const double U=K/10., V=L/8., A=V*2.*UE_DOUBLE_PI;
                    const FVector N=Edge*FMath::Cos(A)+Up*FMath::Sin(A);
                    const int32 Idx=S.ProcVertexBuffer.AddDefaulted();
                    auto& D=S.ProcVertexBuffer[Idx];
                    D.Position=Tip*U+N*FMath::Sin(U*UE_DOUBLE_PI)*2.1;
                    D.UV0=FVector2D(U,V);
                    D.Normal=(N-Axis*(.4*FMath::Cos(U*UE_DOUBLE_PI))).GetSafeNormal();
                    D.Tangent=FProcMeshTangent(Axis,false);
                    S.SectionLocalBox+=D.Position;
                    const uint32 A0=uint32(Idx);
                    if (K<10 && L<8) S.ProcIndexBuffer.Append({A0,A0+9,A0+1,A0+1,A0+9,A0+10});
                }
            }
            Joint[I]->SetMaterial(0,Buff);
            Joint[I]->SetProcMeshSection(0,S);
        }
    }

    void Ground(APawn* Pawn)
    {
        FHitResult Hit;
        const FVector Top(P.X,P.Y,Ice+230.);
        FCollisionQueryParams Query(SCENE_QUERY_STAT(WLGFriendGround),false,Pawn);
        if (Pawn->GetWorld()->LineTraceSingleByChannel(Hit,Top,Top-FVector(0.,0.,370.),ECC_Visibility,Query)
            && Hit.GetComponent() && Hit.GetComponent()->ComponentHasTag(TEXT("WLG_SnowGround")))
            P.Z=FMath::Max(Ice,Hit.ImpactPoint.Z);
    }

public:
    bool Visible() const { return Bird.IsValid() && !Bird->IsHidden(); }
    FVector Location() const { return P; }

    void Reset()
    {
        if (auto* A=Bird.Get(); A && A->GetWorld() && !A->GetWorld()->bIsTearingDown) A->Destroy();
        Bird.Reset();
        for (auto& C:Joint) C.Reset();
        Age=AlarmAge=Stride=0.;
        P=FVector::ZeroVector;
    }

    void Begin(APawn* Pawn,const FVector& Cover,const FVector& Sled)
    {
        Reset();
        auto* World=Pawn ? Pawn->GetWorld() : nullptr;
        if (!World || World->bIsTearingDown) return;
        UStaticMesh* Mesh=nullptr;
        Pier=Cover+FVector(685.,270.,0.);
        for (TActorIterator<AActor> It(World);It;++It)
        {
            if (!It->ActorHasTag(TEXT("WLG_Jaeger"))) continue;
            auto* C=It->FindComponentByClass<UStaticMeshComponent>();
            if (!C || !C->GetStaticMesh()) continue;
            const FName Id=C->GetStaticMesh()->GetFName();
            if (Id==TEXT("SM_WLG_Duck")) Mesh=C->GetStaticMesh();
            if (Id==TEXT("SM_WLG_Pier")) Pier=It->GetActorLocation();
        }
        if (!Mesh) return;
        FActorSpawnParameters Params;
        Params.ObjectFlags|=RF_Transient;
        auto* Owner=World->SpawnActor<AActor>(Params);
        if (!Owner) return;
        Bird=Owner;
        Owner->Tags.Add(TEXT("WLG_DuckFriend"));
        auto* Root=NewObject<USceneComponent>(Owner,NAME_None,RF_Transient);
        Owner->SetRootComponent(Root);
        Root->SetMobility(EComponentMobility::Movable);
        Root->RegisterComponent();
        Dock=Sled;
        Ice=Cover.Z;
        Start=P=Cover+FVector(64.,18.,0.);
        const FVector Player=Pawn->GetActorLocation();
        const FVector F=(Cover-Player).GetSafeNormal2D();
        const FVector Side(-F.Y,F.X,0.);
        // Leave space for both raised wings when the closest gunman lands.
        // Adjust for the shallower approach to the western bush from the bend.
        const FVector Gun=Cover+FVector(183.,195.,0.)-Player;
        const double Angle=FMath::Atan2(FVector::DotProduct(Gun,Side),FVector::DotProduct(Gun,F));
        const double Bearing=FMath::Clamp(Angle+.248,.397,.57);
        Stop=Player+(F*FMath::Cos(Bearing)+Side*FMath::Sin(Bearing))*274.;
        Stop.Z=Ice;
        Yaw=(Stop-Start).Rotation().Yaw;
        Ground(Pawn);
        Owner->SetActorTransform(FTransform(FRotator(0.,Yaw,0.),P,FVector(1.47)));
        WLGContact::Box(Root,{0.,0.,18.},{15.,12.,18.});
        for (int32 I=0;I<Count;++I)
        {
            auto* C=NewObject<UProceduralMeshComponent>(Owner,NAME_None,RF_Transient);
            Attach(Owner,C,Pivot(I));
            Joint[I]=C;
        }
        Rig=Articulate(Mesh);
        if (!Rig) Fallback(Owner,Mesh);
        for (auto& C:Joint) C->RegisterComponent();
        auto* Light=NewObject<UPointLightComponent>(Owner,NAME_None,RF_Transient);
        Light->SetupAttachment(Root);
        Light->SetRelativeLocation(FVector(42.,-18.,51.));
        Light->SetIntensityUnits(ELightUnits::Candelas);
        Light->SetLightColor(FLinearColor(1.f,.84f,.67f));
        Light->SetCastShadows(false);
        Light->SetAttenuationRadius(146.f);
        Light->SetIntensity(1.25f);
        Light->RegisterComponent();
        UE_LOG(LogTemp,Display,TEXT("WLG_HUNT friend rig=%d perch=%s"),int32(Rig),*Stop.ToString());
    }

    // At home the feet stay planted. Wave with one wing, then look back
    // at the crew. This is the same articulated bird that ran to the sled.
    void Welcome(const FVector& At,double T)
    {
        auto* A=Bird.Get();
        if (!A) return;
        P=At;
        A->SetActorLocationAndRotation(P,FRotator(0.,-13.,0.));
        const double Wave=FMath::SmoothStep(.7,1.22,T)*(1.-FMath::SmoothStep(4.5,5.08,T));
        const double Beat=FMath::Sin(8.7*T);
        if (Rig)
            Joint[Head]->SetRelativeRotation(FRotator(14.+4.*FMath::Cos(4.*T),
                16.*FMath::Sin(T*1.77),7.*Wave*Beat));
        const FQuat Up=FQuat::FindBetweenNormals(FVector(-19.,3.,-11.).GetSafeNormal(),
            FVector(1.,15.,19.).GetSafeNormal());
        Joint[Right]->SetRelativeRotation(FQuat::Slerp(FQuat::Identity,Up,Wave*(.86+.14*Beat)));
        if (!Rig) Joint[Right]->SetVisibility(Wave>.18);
    }

    // At home the feet stay on the cushion. Return the moving point on the
    // pompom, so the hand follows a nod even on the static cooked fallback.
    FVector Perch(const FVector& At,double T,double Stroke)
    {
        P=At;
        const FTransform Seat(FRotator(0.,111.,0.),At,FVector(1.05));
        FQuat Nod=FQuat::Identity;
        if (auto* A=Bird.Get())
        {
            A->SetActorTransform(Seat);
            Joint[Right]->SetRelativeRotation(FRotator::ZeroRotator);
            if (Rig)
            {
                Nod=FRotator(3.-6.*Stroke,8.+12.*FMath::Sin(1.32*T),3.*FMath::Sin(1.9*T)).Quaternion();
                Joint[Head]->SetRelativeRotation(Nod);
            }
            else
            {
                Joint[Left]->SetVisibility(false);
                Joint[Right]->SetVisibility(false);
            }
        }
        const FVector Tuft(1.6+2.6*Stroke,0.,42.8-.95*Stroke*Stroke);
        return Seat.TransformPosition(Pivot(Head)+Nod.RotateVector(Tuft-Pivot(Head)));
    }

    void Tick(APawn* Pawn,float Dt,bool Alarm,bool Carrying)
    {
        auto* A=Bird.Get();
        if (!A || !Pawn || Dt<=0.f || !FMath::IsFinite(Dt) || A->GetWorld()!=Pawn->GetWorld()) return;
        const double Step=FMath::Min(.1,double(Dt));
        Age+=Step;
        if (Alarm) AlarmAge+=Step;
        const bool Run=AlarmAge>1.10;
        const FVector Player=Pawn->GetActorLocation();
        const FVector F=(Dock-Player).GetSafeNormal2D();
        const FVector Side(-F.Y,F.X,0.);
        FVector Goal=FMath::Lerp(Start,Stop,FMath::SmoothStep(0.,1.24,Age));
        if (Run)
        {
            // Start around the pier, then keep the snow side of the road clear
            // of the flock. Stay close if Denis stops or glances back.
            const double Lead=FMath::Min(346.,FMath::Max(0.,FVector::Dist2D(Player,Dock)-45.));
            const double Hurry=FMath::Clamp(Pawn->GetVelocity().Size2D()/250.,0.,1.);
            Goal=Player+F*Lead+Side*(123.+Hurry*14.*FMath::Sin(Age*3.));
            if (Carrying) Goal=Dock+FVector(-50.,130.,0.);
            if (Goal.X>Pier.X-200. && Goal.X<Pier.X+510.)
                Goal.Y=FMath::Max(Goal.Y,Pier.Y+317.);
            if (P.X<Pier.X-140. && P.Y<Pier.Y+252.)
                Goal=Pier+FVector(-170.,P.X<Pier.X-240. ? 9. : 326.,0.);
        }
        FVector D=Goal-P;
        D.Z=0.;
        const double Speed=Run ? (Carrying ? 720. : 510.) : 320.;
        const FVector Offset=(P-Player)*FVector(1.,1.,0.);
        FVector Move=D.GetClampedToMaxSize(Speed*Step);
        const FVector Next=Offset+Move;
        if (Next.SizeSquared()<111.*111.)
        {
            const FVector Normal=Next.GetSafeNormal(UE_DOUBLE_SMALL_NUMBER,Side);
            Move=(Normal*111.-Offset).GetClampedToMaxSize(Speed*Step);
        }
        // If a sprint squeezes the duck against the pier, slide along the
        // western edge until there's room to pass behind the corner post.
        const double Limit=Pier.X-160.-P.X;
        if (Run && Limit>=0. && Move.X>Limit && P.Y<Pier.Y+246.)
        {
            Move.X=Limit;
            if ((Offset+Move).SizeSquared()<103.*103.)
            {
                const double Reach=FMath::Sqrt(103.*103.-FMath::Square(Offset.X+Move.X));
                const double Y=(Offset.Y<0. ? -Reach : Reach)-Offset.Y;
                Move.Y=FMath::Clamp(Y,-Speed*Step,Speed*Step);
            }
        }
        P+=Move;
        Ground(Pawn);
        const double Pace=FMath::Clamp(Move.Size()/(Step*138.),0.,1.);
        Stride+=Move.Size()*.106;
        const double Wave=FMath::Sin(Stride)*Pace;
        const double Raise=FMath::SmoothStep(.20,.53,AlarmAge)*(1.-FMath::SmoothStep(1.13,1.58,AlarmAge));
        const double Jolt=FMath::Sin(UE_DOUBLE_PI*FMath::Clamp((AlarmAge-.18)/.40,0.,1.));
        const double Look=(Player-P).Rotation().Yaw;
        const double Aim=Run ? (Move.Size()>Step*66. ? Move.Rotation().Yaw : Look) :
            Age<.85 ? (Stop-Start).Rotation().Yaw : Look-9.;
        Yaw=FMath::FixedTurn(Yaw,Aim,Step*(Run ? 570. : 230.));
        A->SetActorLocationAndRotation(P+FVector(0.,0.,3.1*Wave*Wave+16.*Jolt),
            FRotator(4.*Raise-5.*Pace,Yaw,5.5*Wave),false);
        if (Rig)
        {
            const double Peek=FMath::Sin(Age*3.4);
            Joint[Head]->SetRelativeRotation(FRotator(11.+6.*Peek+6.*Raise,14.*Peek+20.*Raise,8.*FMath::Sin(4.*Age)));
        }
        for (int32 I=0;I<2;++I)
        {
            const double Sign=I ? 1. : -1.;
            const int32 Wing=I ? Right : Left;
            const int32 Foot=I ? FootR : FootL;
            const double Open=Run ? .45+.14*FMath::Sin(17.*Age) : .03+.02*Pace;
            const double Lift=FMath::Lerp(Open,1.,Raise);
            const FQuat Up=FQuat::FindBetweenNormals(FVector(-19.,3.*Sign,-11.).GetSafeNormal(),
                FVector(1.,15.*Sign,19.).GetSafeNormal());
            Joint[Wing]->SetRelativeRotation(FQuat::Slerp(FQuat::Identity,Up,Lift));
            if (!Rig) Joint[Wing]->SetVisibility(Lift>.17);
            if (Rig)
            {
                const double Swing=Sign*Wave;
                const double H=FMath::Max(0.,Sign*FMath::Cos(Stride))*Pace;
                Joint[Foot]->SetRelativeLocationAndRotation(Pivot(Foot)+FVector(Swing*2.5,0.,H*3.),
                    FRotator(19.*Swing,0.,0.));
            }
        }
    }
};
