using UnrealBuildTool;

public class WLGForestTarget : TargetRules
{
    public WLGForestTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Game;
        DefaultBuildSettings = BuildSettingsVersion.V8;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_9;
        ExtraModuleNames.Add("WLGForest");
    }
}
