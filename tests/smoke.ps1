param([string]$SourceVersion="5.9", [string[]]$Targets=@("5.8","5.1"),
      [string]$EpicRoot="E:\Epic Games")
$ErrorActionPreference="Stop"
Set-Location "$PSScriptRoot/.."
$base=Join-Path $PWD ("lab/test-"+[guid]::NewGuid().ToString("N").Substring(0,6))
dotnet build -c Release -o "$base/bin"
if ($LASTEXITCODE) {throw "Compilation"}
New-Item -ItemType Directory "$base/Sample/Content" | Out-Null
$native="$PWD/dist/Graph/$SourceVersion/PDGraph"
$withGraphs=Test-Path "$native/Binaries/Win64/UnrealEditor-PDGraph.dll"
if($withGraphs){
    $plugin="$base/Sample/Plugins/PDGraph"
    New-Item -ItemType Directory "$plugin/Binaries/Win64" | Out-Null
    Copy-Item Native/PDGraph.uplugin $plugin
    Copy-Item "$native/Binaries/Win64/UnrealEditor*" "$plugin/Binaries/Win64" -Exclude *.pdb
}
$project="$base/Sample/Sample.uproject"
@{FileVersion=3;EngineAssociation=$SourceVersion;Plugins=@(
    @{Name="PythonScriptPlugin";Enabled=$true},
    @{Name="EditorScriptingUtilities";Enabled=$true}
)} | ConvertTo-Json -Depth 4 | Set-Content -Encoding ascii $project
$scriptPath="$PSScriptRoot/fixture.py".Replace('\','/')
& "$EpicRoot/UE_$SourceVersion/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" $project -run=pythonscript "-script=$scriptPath" -DisablePipInstall -nullrhi -unattended -nop4 -NoSound "-abslog=$base/create.log"
if ($LASTEXITCODE -or !(Select-String -Path "$base/create.log" -Pattern FIXTURE_OK)) {throw "Fixture"}
if($withGraphs){
    $bpPath="$PSScriptRoot/blueprint.py".Replace('\','/')
    & "$EpicRoot/UE_$SourceVersion/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" $project -run=pythonscript "-script=$bpPath" -DisablePipInstall -nullrhi -unattended -nop4 -NoSound "-abslog=$base/blueprint.log"
    if ($LASTEXITCODE -or !(Select-String -Path "$base/blueprint.log" -Pattern PD_FIXTURE_OK)) {throw "Blueprint fixture"}
}
$before=Get-ChildItem "$base/Sample/Content" -File -Recurse | Get-FileHash
foreach($version in $Targets){
    $lang=if ($version -eq '5.1') {'fr'} else {'en'}
    dotnet "$base/bin/Downgrader.dll" $project $version "$base/$version" $lang --strict
    $code=$LASTEXITCODE
    if ($code -notin 0,2) {throw "Migration UE $version"}
    $transit=(Get-Item "$base/$version/PD_*/Transit").FullName
    $audit=Get-Content "$transit/../Bilan-Report.json" -Raw | ConvertFrom-Json
    $inventory=Get-Content "$transit/inventory.json" -Raw | ConvertFrom-Json
    if ($audit.schema -ne 1 -or $audit.failure -or $audit.counts.total -ne $inventory.Count -or
        (Compare-Object $inventory $audit.packages.file) -or $audit.clean -ne ($code -eq 0)) {
        throw "Bilan incohérent / Invalid report UE $version"
    }
    foreach($state in 'reloaded','partial','failed','unverified'){
        if (@($audit.packages | Where-Object status -eq $state).Count -ne $audit.counts.$state) {
            throw "Décompte incorrect / Invalid count UE $version · $state"
        }
    }
    if ($audit.counts.failed -or $audit.counts.unverified -or
        $audit.clean -ne (!$audit.warnings.Count -and !$audit.counts.partial)) {
        throw "Contrôle strict / Strict check UE $version"
    }
    $verified=Get-Content "$transit/verify.json" -Raw | ConvertFrom-Json
    $report=if ($lang -eq 'fr') {'Rapport.txt'} else {'Report.txt'}
    $details=Get-Content "$transit/../$report" -Raw
    $count=if($withGraphs){6}else{4}
    $paint=Get-Content "$transit/export.json" -Raw | ConvertFrom-Json | Where-Object path -eq '/Game/Looks/Paint'
    if($paint.shader){
        if(!($paint.shader.fields | Where-Object {$_[1] -eq 'Roughness' -and $_[3] -match 'MaterialExpressionScalarParameter'})){
            throw "Missing Roughness pin UE $version"
        }
    } elseif(!$details.Contains('MP_ROUGHNESS')){throw "Missing roughness UE $version"}
    if (!$details.Contains('/Game/Looks/PaintInstance') -or
        !$details.Contains('/Game/Looks/Paint') -or !$details.Contains("$count/$count")) {throw "Rapport UE $version"}
    if ((Get-Content "$transit/verify-issues.json" -Raw).Trim() -ne '[]') {throw "Relecture UE $version"}
    $scene=(Get-Content "$transit/export.json" -Raw | ConvertFrom-Json) | Where-Object path -eq '/Game/Maps/Studio'
    if ($verified.Count -ne $count -or $scene.actors.Count -ne 1 -or
        $scene.actors[0].mesh -ne "/Game/Shapes/Block" -or
        ($scene.actors[0].location -join ",") -ne "150,25,50") {throw "Validation UE $version"}
    foreach ($entry in $before) {
        if ((Get-FileHash $entry.Path).Hash -ne $entry.Hash) {throw "Source modifiée"}
    }
    if($withGraphs){
        $result=(Get-Item "$transit/../Recovered/Recovered.uproject").FullName
        if(Test-Path "$transit/../Recovered/Plugins/PDGraph"){throw "Helper still in project"}
        $checkPath="$PSScriptRoot/check_behavior.py".Replace('\','/')
        & "$EpicRoot/UE_$version/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" $result -run=pythonscript "-script=$checkPath" -DisablePipInstall -nullrhi -unattended -nop4 -NoSound "-abslog=$base/$version/behavior.log"
        if ($LASTEXITCODE -or !(Select-String -Path "$base/$version/behavior.log" -Pattern PD_BEHAVIOR_OK)) {throw "Behavior UE $version"}
    }
}
