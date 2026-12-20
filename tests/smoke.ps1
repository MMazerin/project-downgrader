param([string]$SourceVersion="5.9", [string[]]$Targets=@("5.8","5.1"),
      [string]$EpicRoot="E:\Epic Games")
$ErrorActionPreference="Stop"
Set-Location "$PSScriptRoot/.."
dotnet build -c Release
if ($LASTEXITCODE) {throw "Compilation"}
$base=Join-Path $PWD ("lab/test-"+[guid]::NewGuid().ToString("N").Substring(0,6))
New-Item -ItemType Directory "$base/Sample/Content" | Out-Null
$project="$base/Sample/Sample.uproject"
@{FileVersion=3;EngineAssociation=$SourceVersion;Plugins=@(
    @{Name="PythonScriptPlugin";Enabled=$true},
    @{Name="EditorScriptingUtilities";Enabled=$true}
)} | ConvertTo-Json -Depth 4 | Set-Content -Encoding ascii $project
& "$EpicRoot/UE_$SourceVersion/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" $project -run=pythonscript "-script=$PSScriptRoot/fixture.py" -nullrhi -unattended -nop4 -NoSound "-abslog=$base/create.log"
if ($LASTEXITCODE -or !(Select-String -Path "$base/create.log" -Pattern FIXTURE_OK)) {throw "Fixture"}
$before=Get-ChildItem "$base/Sample/Content" -File -Recurse | Get-FileHash
foreach($version in $Targets){
    dotnet bin/Release/net8.0-windows/Downgrader.dll $project $version "$base/$version"
    if ($LASTEXITCODE) {throw "Migration UE $version"}
    $transit=(Get-Item "$base/$version/PD_*/Transit").FullName
    $verified=Get-Content "$transit/verify.json" -Raw | ConvertFrom-Json
    $scene=(Get-Content "$transit/export.json" -Raw | ConvertFrom-Json) | Where-Object kind -eq World
    if ($verified.Count -ne 2 -or $scene.actors.Count -ne 1 -or
        $scene.actors[0].mesh -ne "/Game/Shapes/Block" -or
        ($scene.actors[0].location -join ",") -ne "150,25,50") {throw "Validation UE $version"}
    foreach ($entry in $before) {
        if ((Get-FileHash $entry.Path).Hash -ne $entry.Hash) {throw "Source modifiée"}
    }
}
