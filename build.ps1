param(
    [string]$Python = "$PSScriptRoot\.venv\Scripts\python.exe",
    [string]$DistPath = 'dist'
)
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    if (![IO.Path]::IsPathRooted($DistPath)) { $DistPath = Join-Path $PSScriptRoot $DistPath }
    $target = [IO.Path]::GetFullPath($DistPath)
    $executable = Join-Path $target 'RanielWallpaperStudio\RanielWallpaperStudio.exe'
    $running = Get-Process -Name 'RanielWallpaperStudio' -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -eq $executable }
    if ($running) { throw 'Exit that copy from the tray or choose a different -DistPath.' }
    & $Python .\compile_shader.py
    if ($LASTEXITCODE) { throw 'Shader compilation failed.' }
    $env:PYINSTALLER_CONFIG_DIR = "$PSScriptRoot\build\pyinstaller-cache"
    & $Python -m PyInstaller --noconfirm --onedir --windowed --name RanielWallpaperStudio --distpath $target --add-data "studio/qml;studio/qml" .\run_studio.py
    if ($LASTEXITCODE) { throw 'Packaging failed.' }
} finally { Pop-Location }
