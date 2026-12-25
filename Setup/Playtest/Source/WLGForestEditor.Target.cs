using UnrealBuildTool;

public class WLGForestEditorTarget : TargetRules
{
    public WLGForestEditorTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.V8;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_9;
        ExtraModuleNames.Add("WLGForest");
    }
}
