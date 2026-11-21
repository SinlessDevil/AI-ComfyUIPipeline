<#
.SYNOPSIS
Run one BlenderProps iteration for an asset folder.

.DESCRIPTION
Steps run in this order, each only when selected:
  snapshot  copy the current asset state into History\<Label> (skipped before the first build)
  textures  run the asset's texture script with the image Python
  build     run the asset's Blender build script in a fresh factory scene
  shots     render the reference-angle stills from asset.json
  anim      render the animation frames per camera
  gif       render the GIF camera frames
  review    build reference comparisons, contact sheets and the GIF in Work\<Label>
  export    export FBX and verify it by re-import (writes Verification.json)
  publish   copy the review results into Previews\
'all' selects every step.

.EXAMPLE
.\Pipelines\BlenderProps\iterate.ps1 -Asset D:\Art\DeskBook -Label it3 -Blender 'D:\Blender\blender.exe'
.\Pipelines\BlenderProps\iterate.ps1 -Asset D:\Art\DeskBook -Label it3 -Steps export,publish
#>
param(
    [Parameter(Mandatory = $true)][string]$Asset,
    [string]$Label = (Get-Date -Format 'yyyyMMdd-HHmm'),
    [ValidateSet('snapshot', 'textures', 'build', 'shots', 'anim', 'gif', 'review', 'export', 'publish', 'all')]
    [string[]]$Steps = @('snapshot', 'textures', 'build', 'shots', 'anim', 'gif', 'review'),
    [string]$Blender = $env:BLENDER_EXE,
    [string]$Python = $env:BLENDER_PROPS_PYTHON
)
$ErrorActionPreference = 'Stop'
$order = @('snapshot', 'textures', 'build', 'shots', 'anim', 'gif', 'review', 'export', 'publish')
if ($Steps -contains 'all') { $Steps = $order }

$toolkit = $PSScriptRoot
$root = Split-Path (Split-Path $toolkit -Parent) -Parent
if (-not $Python) {
    $venv = Join-Path $root 'ComfyUI\.venv\Scripts\python.exe'
    if (Test-Path $venv) { $Python = $venv } else { $Python = 'python' }
}
$Asset = (Resolve-Path $Asset).Path
$cfg = Get-Content (Join-Path $Asset 'asset.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$env:BLENDER_PROPS_LIB = Join-Path $toolkit 'lib'
$out = Join-Path (Join-Path $Asset 'Work') $Label
$blend = Join-Path $Asset $cfg.blend

function Invoke-Checked([string]$Exe, [string[]]$Arguments) {
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Step failed: $Exe $($Arguments -join ' ')" }
}

function Assert-Blender {
    if (-not $Blender) { throw 'Pass -Blender <path to blender.exe> or set BLENDER_EXE.' }
}

foreach ($step in $order) {
    if ($Steps -notcontains $step) { continue }
    Write-Host "== $step" -ForegroundColor Cyan
    switch ($step) {
        'snapshot' {
            if (Test-Path $blend) {
                Invoke-Checked $Python @((Join-Path $toolkit 'tools\snapshot.py'), $Asset, $Label)
            } else {
                Write-Host 'nothing built yet, no snapshot'
            }
        }
        'textures' {
            if ($cfg.textures_script) { Invoke-Checked $Python @((Join-Path $Asset $cfg.textures_script)) }
        }
        'build' {
            Assert-Blender
            Invoke-Checked $Blender @('--background', '--factory-startup', '--python-exit-code', '1',
                '--python', (Join-Path $Asset $cfg.build_script))
        }
        'export' {
            Assert-Blender
            Invoke-Checked $Blender @('--background', $blend, '--python-exit-code', '1',
                '--python', (Join-Path $toolkit 'tools\export_verify.py'), '--', $Asset)
        }
        'review' { Invoke-Checked $Python @((Join-Path $toolkit 'tools\review.py'), $Asset, $out) }
        'publish' { Invoke-Checked $Python @((Join-Path $toolkit 'tools\review.py'), $Asset, $out, '--publish') }
        default {
            Assert-Blender
            Invoke-Checked $Blender @('--background', $blend, '--python-exit-code', '1',
                '--python', (Join-Path $toolkit 'tools\render_views.py'), '--', $Asset, $out, $step)
        }
    }
}
Write-Host "done: $Asset (Work\$Label)" -ForegroundColor Green
