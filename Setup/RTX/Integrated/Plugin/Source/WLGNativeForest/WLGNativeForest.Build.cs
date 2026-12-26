using UnrealBuildTool;

public class WLGNativeForest : ModuleRules
{
    public WLGNativeForest(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PrivateDependencyModuleNames.AddRange(new[] {
            "Core", "CoreUObject", "Engine", "Projects", "RenderCore", "RHI", "Renderer", "D3D12RHI"
        });
        AddEngineThirdPartyPrivateStaticDependencies(Target, "DX12");
    }
}
