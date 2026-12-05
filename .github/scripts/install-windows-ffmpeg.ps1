$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false

function Test-FfmpegCommands {
    param([string]$Ffmpeg, [string]$Ffprobe)

    if (-not $Ffmpeg -or -not $Ffprobe) {
        Write-Warning 'Both ffmpeg and ffprobe are required.'
        return $false
    }

    try {
        $null = @(& $Ffmpeg -version 2>&1)
        if ($LASTEXITCODE -ne 0) { return $false }
        $null = @(& $Ffprobe -version 2>&1)
        if ($LASTEXITCODE -ne 0) { return $false }
        $filters = @(& $Ffmpeg -hide_banner -filters 2>&1)
        if ($LASTEXITCODE -ne 0) { return $false }
        foreach ($filter in 'ass', 'subtitles') {
            if (-not @($filters | Where-Object { "$_" -match "^\s*[.TSC ]+\s+$filter\s+V->V\b" }).Count) {
                Write-Warning "FFmpeg does not provide the libass $filter filter."
                return $false
            }
        }
        return $true
    }
    catch {
        Write-Warning "FFmpeg or ffprobe could not run: $($_.Exception.Message)"
        return $false
    }
}

function Test-FfmpegOnPath {
    $ffmpeg = Get-Command ffmpeg.exe -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -First 1 -ExpandProperty Source
    $ffprobe = Get-Command ffprobe.exe -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -First 1 -ExpandProperty Source
    return Test-FfmpegCommands -Ffmpeg $ffmpeg -Ffprobe $ffprobe
}

function Invoke-ChocolateyFfmpeg {
    $output = @(& choco.exe install ffmpeg --yes --no-progress --execution-timeout=120 2>&1)
    $exitCode = $LASTEXITCODE
    $output | ForEach-Object { Write-Host "$_" }
    return $exitCode
}

function Wait-FfmpegRetry {
    param([int]$Attempt)
    Start-Sleep -Seconds (5 * $Attempt)
}

function Save-FfmpegArchive {
    param([string]$Destination)
    $url = 'https://github.com/GyanD/codexffmpeg/releases/download/9.1/ffmpeg-9.1-essentials_build.7z'
    Invoke-WebRequest -Uri $url -OutFile $Destination -TimeoutSec 120 -MaximumRedirection 5
}

function Expand-FfmpegArchive {
    param([string]$Archive, [string]$Destination)
    $sevenZip = Get-Command 7z.exe -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -First 1 -ExpandProperty Source
    if (-not $sevenZip) {
        $sevenZip = Join-Path $env:ProgramFiles '7-Zip\7z.exe'
    }
    if (-not (Test-Path -LiteralPath $sevenZip -PathType Leaf)) {
        throw '7-Zip is required to extract the verified FFmpeg fallback.'
    }
    & $sevenZip x -y "-o$Destination" $Archive | Out-Host
    if ($LASTEXITCODE -ne 0) {
        throw "7-Zip failed to extract FFmpeg (exit $LASTEXITCODE)."
    }
}

function Install-VerifiedFfmpeg {
    if (-not $env:GITHUB_WORKSPACE -or -not $env:GITHUB_PATH) {
        throw 'GITHUB_WORKSPACE and GITHUB_PATH are required for the FFmpeg fallback.'
    }
    $expectedHash = $env:FFMPEG_FALLBACK_SHA256
    if ($expectedHash -notmatch '^[0-9a-fA-F]{64}$') {
        throw 'A pinned FFmpeg fallback SHA-256 is required.'
    }

    $destination = Join-Path $env:GITHUB_WORKSPACE '.local\ci-ffmpeg-9.1'
    New-Item -ItemType Directory -Path $destination -Force | Out-Null
    $archive = Join-Path $destination 'ffmpeg-9.1-essentials_build.7z'
    Save-FfmpegArchive -Destination $archive
    $actualHash = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash
    if ($actualHash -ne $expectedHash) {
        throw 'FFmpeg fallback SHA-256 mismatch; refusing extraction.'
    }

    Expand-FfmpegArchive -Archive $archive -Destination $destination
    $bin = Join-Path $destination 'ffmpeg-9.1-essentials_build\bin'
    $ffmpeg = Join-Path $bin 'ffmpeg.exe'
    $ffprobe = Join-Path $bin 'ffprobe.exe'
    if (-not (Test-FfmpegCommands -Ffmpeg $ffmpeg -Ffprobe $ffprobe)) {
        throw 'The verified FFmpeg fallback lacks working ffmpeg, ffprobe, or libass.'
    }
    Add-Content -LiteralPath $env:GITHUB_PATH -Value $bin -Encoding utf8
    Write-Host 'Verified fallback ffmpeg, ffprobe, and libass; added its bin directory to GITHUB_PATH.'
}

function Install-WindowsFfmpeg {
    for ($attempt = 1; $attempt -le 3; $attempt++) {
        Write-Host "Installing FFmpeg with Chocolatey (attempt $attempt of 3)."
        try {
            $exitCode = Invoke-ChocolateyFfmpeg
        }
        catch {
            Write-Warning "Chocolatey invocation failed: $($_.Exception.Message)"
            $exitCode = 1
        }
        if ($exitCode -eq 0 -and (Test-FfmpegOnPath)) {
            Write-Host 'Verified Chocolatey ffmpeg, ffprobe, and libass.'
            return
        }
        Write-Warning "Chocolatey did not provide a usable FFmpeg installation (exit $exitCode)."
        if ($attempt -lt 3) {
            Wait-FfmpegRetry -Attempt $attempt
        }
    }

    Write-Warning 'Chocolatey retries exhausted; trying the integrity-pinned FFmpeg fallback.'
    Install-VerifiedFfmpeg
}

if ($MyInvocation.InvocationName -ne '.') {
    Install-WindowsFfmpeg
}
