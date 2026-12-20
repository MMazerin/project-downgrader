param([string]$Version="5.9",[string]$EpicRoot="E:\Epic Games")
$ErrorActionPreference="Stop"
Set-Location "$PSScriptRoot/.."
$engine="$EpicRoot/UE_$Version/Engine"
$base="$PWD/lab/native$Version"
$plugin="$base/Plugins/PDGraph"
New-Item -ItemType Directory -Force $plugin,"$base/Content" | Out-Null
Copy-Item Native/PDGraph.uplugin,Native/Source -Destination $plugin -Recurse -Force
$project="$base/GraphHost.uproject"
@{FileVersion=3;EngineAssociation=$Version;Plugins=@(
    @{Name="PythonScriptPlugin";Enabled=$true},
    @{Name="EditorScriptingUtilities";Enabled=$true},
    @{Name="PDGraph";Enabled=$true}
)} | ConvertTo-Json -Depth 4 | Set-Content -Encoding ascii $project
$extra=@()
if($Version -eq '5.1') { $extra+='-CompilerVersion=14.38.33130' }
& "$engine/Binaries/DotNET/UnrealBuildTool/UnrealBuildTool.exe" UnrealEditor Win64 Development "-Project=$project" "-Log=$base/compile.log" -NoHotReloadFromIDE -MaxParallelActions=4 -WaitMutex @extra
if ($LASTEXITCODE) {throw "UBT failed"}
$dest="$PWD/dist/Graph/$Version/PDGraph"
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item "$plugin/PDGraph.uplugin","$plugin/Binaries" -Destination $dest -Recurse -Force
