param([string]$AssemblyPath,[string]$ReportPath)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
$assembly=[Reflection.Assembly]::LoadFrom((Resolve-Path $AssemblyPath).Path)
$path=(Resolve-Path $ReportPath).Path
$data=Get-Content $path -Raw | ConvertFrom-Json
$owner=[Windows.Forms.Form]::new()
foreach($english in $false,$true){
    $assembly.GetType("Language").GetField("English").SetValue($null,$english)
    $window=[Activator]::CreateInstance($assembly.GetType('ReviewWindow'),[object[]]@($path,$owner))
    try {
        $list=$window.Controls | Where-Object {$_ -is [Windows.Forms.ListView]}
        $bar=$window.Controls | Where-Object {$_ -is [Windows.Forms.FlowLayoutPanel]}
        if($list.Items.Count -ne $data.counts.total){throw "Total"}
        $index=0
        foreach($key in 'failed','partial','unverified','reloaded'){
            $bar.Controls[0].SelectedIndex=++$index
            if($list.Items.Count -ne $data.counts.$key){throw $key}
        }
        $bar.Controls[0].SelectedIndex=0
        $bar.Controls[1].Text=$data.packages[0].file
        if($list.Items.Count -ne 1){throw "Recherche / Search"}
        "OK $($window.Text.Split('/')[0])"
    } finally {$window.Dispose()}
}
$owner.Dispose()
