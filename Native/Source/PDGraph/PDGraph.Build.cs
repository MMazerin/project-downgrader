using UnrealBuildTool;

public class PDGraph : ModuleRules
{
    public PDGraph(ReadOnlyTargetRules target) : base(target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine" });
        PrivateDependencyModuleNames.AddRange(new[] { "UnrealEd", "BlueprintGraph", "KismetCompiler" });
        if (Target.Version.MajorVersion == 5 && Target.Version.MinorVersion == 1)
            PrivateDependencyModuleNames.AddRange(new[] { "UMG", "AssetRegistry", "Niagara", "MetasoundEngine", "MetasoundFrontend", "MetasoundGraphCore" });
    }
}
