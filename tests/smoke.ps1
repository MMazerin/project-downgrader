param([string]$SourceVersion="5.9", [string[]]$Targets=@("5.8","5.1"),
      [string]$EpicRoot="E:\Epic Games")
$ErrorActionPreference="Stop"
Set-Location "$PSScriptRoot/.."
$base=Join-Path $PWD ("lab/test-"+[guid]::NewGuid().ToString("N").Substring(0,6))
dotnet build -c Release -o "$base/bin"
if ($LASTEXITCODE) {throw "Compilation"}
New-Item -ItemType Directory "$base/Sample/Content" | Out-Null
$project="$base/Sample/Sample.uproject"
@{FileVersion=3;EngineAssociation=$SourceVersion;Plugins=@(
    @{Name="PythonScriptPlugin";Enabled=$true},
    @{Name="EditorScriptingUtilities";Enabled=$true}
)} | ConvertTo-Json -Depth 4 | Set-Content -Encoding ascii $project
$scriptPath="$PSScriptRoot/fixture.py".Replace('\','/')
& "$EpicRoot/UE_$SourceVersion/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" $project -run=pythonscript "-script=$scriptPath" -DisablePipInstall -nullrhi -unattended -nop4 -NoSound "-abslog=$base/create.log"
if ($LASTEXITCODE -or !(Select-String -Path "$base/create.log" -Pattern FIXTURE_OK)) {throw "Fixture"}
$before=Get-ChildItem "$base/Sample/Content" -File -Recurse | Get-FileHash
foreach($version in $Targets){
    $lang=if ($version -eq '5.1') {'fr'} else {'en'}
    dotnet "$base/bin/Downgrader.dll" $project $version "$base/$version" $lang
    if ($LASTEXITCODE) {throw "Migration UE $version"}
    $transit=(Get-Item "$base/$version/PD_*/Transit").FullName
    $verified=Get-Content "$transit/verify.json" -Raw | ConvertFrom-Json
    $report=if ($lang -eq 'fr') {'Rapport.txt'} else {'Report.txt'}
    $details=Get-Content "$transit/../$report" -Raw
    if (!$details.Contains('/Game/Looks/Unsupported') -or !$details.Contains('MaterialInstanceConstant') -or
        !$details.Contains('/Game/Looks/Paint') -or !$details.Contains('3/4')) {throw "Rapport UE $version"}
    if ((Get-Content "$transit/verify-issues.json" -Raw).Trim() -ne '[]') {throw "Relecture UE $version"}
    $scene=(Get-Content "$transit/export.json" -Raw | ConvertFrom-Json) | Where-Object kind -eq World
    if ($verified.Count -ne 3 -or $scene.actors.Count -ne 1 -or
        $scene.actors[0].mesh -ne "/Game/Shapes/Block" -or
        ($scene.actors[0].location -join ",") -ne "150,25,50") {throw "Validation UE $version"}
    foreach ($entry in $before) {
        if ((Get-FileHash $entry.Path).Hash -ne $entry.Hash) {throw "Source modifiée"}
    }
}
