param([string]$Python)
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    if ($Python) { & $Python -m venv .venv }
    else { & py -3.13 -m venv .venv }
    if ($LASTEXITCODE) { throw 'Could not create the Python 3.13 environment.' }
    & .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    if ($LASTEXITCODE) { throw 'Dependency installation failed.' }
    & .\.venv\Scripts\python.exe .\compile_shader.py
    if ($LASTEXITCODE) { throw 'Shader compilation failed.' }
} finally { Pop-Location }
