[CmdletBinding()]
param(
    [string]$Cue = 'C:\Games\Vigilante 8\Vigilante 8.cue',
    [switch]$Publish,
    [switch]$Launch
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot\..\..").Path
$cuePath = (Resolve-Path -LiteralPath $Cue).Path
Push-Location $root
try {
    python tools/recompone-v8/prepare_rev1.py $cuePath
    if ($LASTEXITCODE) { throw 'Rev 1 preparation failed' }
    Set-Location build-rev1
    $project = 'reference/generated/recompiled/Vigilante8PC.csproj'
    dotnet run --project tools/recompone-reference/RecompOne.Recompiler -c Release -- reference/generated/v8.recompone.json
    if ($LASTEXITCODE) { throw 'Recompilation failed' }
    if ($Publish) {
        $dest = 'standalone'
        dotnet publish $project -c Release -o $dest -p:NoWarn=CS0162
    } else {
        $dest = 'run'
        dotnet build $project -c Debug -o $dest -p:NoWarn=CS0162
    }
    if ($LASTEXITCODE) { throw 'Host build failed' }
    $exe = (Resolve-Path "$dest\Vigilante8PC.exe").Path
    if ($Publish) { Copy-Item "$PSScriptRoot\play_rev1.cmd" $dest }
    $probe = & $exe --probe-source --probe-file SLUS_005.10 $cuePath
    if ($LASTEXITCODE -or -not ($probe -match 'sha256=48FEBA840D7E16E134BD0A12D6D50A29C7FEBC29023E2A02840C3A583B190E60')) {
        throw 'Published boot probe failed'
    }
    Write-Output $probe
    Write-Output "Validated host $exe"
    if ($Launch) {
        $env:RECOMPONE_ORIGINAL_RENDERER_ORACLE = '1'
        $env:RECOMPONE_GRAPHICS_PRESET = 'Original'
        & $exe --no-loose $cuePath
        if ($LASTEXITCODE) { throw 'Host exited abnormally' }
    }
} finally {
    Pop-Location
}
