$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '..\.github\scripts\install-windows-ffmpeg.ps1')

function Assert-True {
    param([bool]$Condition, [string]$Message)
    if (-not $Condition) { throw $Message }
}

function fake-ffmpeg-ok {
    if ($args -contains '-filters') {
        ' .. ass V->V Render ASS using libass'
        ' .. subtitles V->V Render subtitles using libass'
    }
    $global:LASTEXITCODE = 0
}
function fake-ffmpeg-no-libass { $global:LASTEXITCODE = 0 }
function fake-ffmpeg-subtitles-only {
    if ($args -contains '-filters') { ' .. subtitles V->V Render subtitles using libass' }
    $global:LASTEXITCODE = 0
}
function fake-ffprobe-ok { $global:LASTEXITCODE = 0 }
function fake-ffprobe-fail { $global:LASTEXITCODE = 1 }

Assert-True (Test-FfmpegCommands fake-ffmpeg-ok fake-ffprobe-ok) 'Working encoder was rejected.'
Assert-True (-not (Test-FfmpegCommands fake-ffmpeg-ok missing-ffprobe)) 'Missing ffprobe was accepted.'
Assert-True (-not (Test-FfmpegCommands fake-ffmpeg-ok fake-ffprobe-fail)) 'Broken ffprobe was accepted.'
Assert-True (-not (Test-FfmpegCommands fake-ffmpeg-no-libass fake-ffprobe-ok)) 'Missing libass was accepted.'
Assert-True (-not (Test-FfmpegCommands fake-ffmpeg-subtitles-only fake-ffprobe-ok)) 'Missing ASS filter was accepted.'

$oldExecutablePath = $env:Path
try {
    $env:Path = ''
    Assert-True (-not (Test-FfmpegOnPath)) 'Missing PATH executables were accepted.'
}
finally { $env:Path = $oldExecutablePath }

function choco.exe {
    'Chocolatey installed 0/0 packages.'
    $global:LASTEXITCODE = 0
}
$chocolateyResult = Invoke-ChocolateyFfmpeg
Assert-True (@($chocolateyResult).Count -eq 1 -and $chocolateyResult -eq 0) 'Chocolatey output polluted its exit status.'

$oldWorkspace = $env:GITHUB_WORKSPACE
$oldPathFile = $env:GITHUB_PATH
$oldHash = $env:FFMPEG_FALLBACK_SHA256
$testRoot = Join-Path (Get-Location).Path ('.local\test-windows-ffmpeg-installer-' + [guid]::NewGuid().ToString('N'))
if (Test-Path -LiteralPath $testRoot) { throw 'Installer test directory already exists.' }
New-Item -ItemType Directory -Path $testRoot -Force | Out-Null
try {
    $env:GITHUB_WORKSPACE = $testRoot
    $env:GITHUB_PATH = Join-Path $testRoot 'github-path'
    $env:FFMPEG_FALLBACK_SHA256 = '0' * 64
    $script:extracted = $false
    function Save-FfmpegArchive {
        param([string]$Destination)
        [IO.File]::WriteAllText($Destination, 'not a trusted archive')
    }
    function Expand-FfmpegArchive { $script:extracted = $true }
    $rejected = $false
    try { Install-VerifiedFfmpeg }
    catch {
        if ($_.Exception.Message -notlike '*SHA-256 mismatch*') { throw }
        $rejected = $true
    }
    Assert-True $rejected 'An archive with the wrong SHA-256 was accepted.'
    Assert-True (-not $script:extracted) 'An unverified archive was extracted.'
}
finally {
    $env:GITHUB_WORKSPACE = $oldWorkspace
    $env:GITHUB_PATH = $oldPathFile
    $env:FFMPEG_FALLBACK_SHA256 = $oldHash
    Remove-Item -LiteralPath $testRoot -Recurse -Force
}

function Invoke-ChocolateyFfmpeg {
    $result = $script:exitCodes[$script:attempts]
    $script:attempts++
    if ($result -eq 'throw') { throw 'simulated Chocolatey failure' }
    return [int]$result
}
function Test-FfmpegOnPath {
    $script:preflights++
    return $script:available
}
function Wait-FfmpegRetry {
    param([int]$Attempt)
    $script:delays += $Attempt
}
function Install-VerifiedFfmpeg {
    $script:fallbacks++
    if ($script:failFallback) { throw 'simulated fallback failure' }
}
function Reset-Scenario {
    param([object[]]$ExitCodes, [bool]$Available, [bool]$FailFallback = $false)
    $script:exitCodes = $ExitCodes
    $script:available = $Available
    $script:failFallback = $FailFallback
    $script:attempts = 0
    $script:preflights = 0
    $script:fallbacks = 0
    $script:delays = @()
}

Reset-Scenario @(1, 0) $true
Install-WindowsFfmpeg
Assert-True ($script:attempts -eq 2 -and $script:preflights -eq 1 -and $script:fallbacks -eq 0) 'A transient Chocolatey failure was not retried.'
Assert-True ($script:delays.Count -eq 1 -and $script:delays[0] -eq 1) 'The retry delay was not bounded.'

Reset-Scenario @(0, 0, 0) $false
Install-WindowsFfmpeg
Assert-True ($script:attempts -eq 3 -and $script:preflights -eq 3 -and $script:fallbacks -eq 1) 'A deceptive zero exit did not trigger fallback.'
Assert-True ($script:delays.Count -eq 2) 'Retry exhaustion used an unexpected number of delays.'

Reset-Scenario @('throw', 1, 1) $false $true
$failed = $false
try { Install-WindowsFfmpeg }
catch {
    if ($_.Exception.Message -ne 'simulated fallback failure') { throw }
    $failed = $true
}
Assert-True ($failed -and $script:attempts -eq 3 -and $script:fallbacks -eq 1) 'Fallback failure did not fail closed.'
Write-Host 'Windows FFmpeg installer tests passed.'
