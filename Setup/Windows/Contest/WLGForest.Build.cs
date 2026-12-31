using UnrealBuildTool;

public class WLGForest : ModuleRules
{
    public WLGForest(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "InputCore", "LevelSequence", "MovieScene", "SlateCore", "ImageCore", "RenderCore", "RHI", "PhysicsCore", "Slate", "UMG", "MeshDescription", "StaticMeshDescription", "ProceduralMeshComponent", "MediaAssets", "AudioMixer" });
    }
}
