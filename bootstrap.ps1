# bootstrap.ps1 — rebuild the runtime environment for agent-wholly-reach
# Usage: powershell -ExecutionPolicy Bypass -File bootstrap.ps1 [-Python path\to\python.exe] [-CoreOnly] [-SkipTests] [-WithRuntime] [-RuntimeRepo owner/repo] [-RuntimeFile path\to\zip]

param(
    [string] $Python = "",
    [switch] $CoreOnly,
    [switch] $SkipTests,
    [switch] $WithRuntime,
    [string] $RuntimeRepo = "",
    [string] $RuntimeFile = ""
)

$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$venv = Join-Path $here ".venv"

Write-Host "=== agent-wholly-reach environment bootstrap ==="
Write-Host "Package dir: $here"

function Resolve-PythonCommand {
    param([string] $Requested)
    if ($Requested) {
        return ,@($Requested)
    }
    $candidates = @(
        @("python"),
        @("py", "-3.13"),
        @("py", "-3.12"),
        @("py", "-3.11"),
        @("py", "-3.10"),
        @("py", "-3")
    )
    $prev = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        foreach ($cand in $candidates) {
            $exe = $cand[0]
            if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) {
                continue
            }
            $extra = if ($cand.Count -gt 1) { $cand[1..($cand.Count - 1)] } else { @() }
            $ver = & $exe @extra -c "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}'); sys.exit(0 if sys.version_info >= (3, 10) else 1)" 2>$null
            if ($LASTEXITCODE -eq 0) {
                return ,$cand
            }
        }
    } finally {
        $ErrorActionPreference = $prev
    }
    return $null
}

$pyCmd = Resolve-PythonCommand -Requested $Python
if (-not $pyCmd) {
    throw "No Python 3.10+ found. Install Python 3.10+ or pass -Python path\to\python.exe."
}
$pyExe = $pyCmd[0]
$pyExtra = if ($pyCmd.Count -gt 1) { $pyCmd[1..($pyCmd.Count - 1)] } else { @() }

$verText = (& $pyExe @pyExtra --version 2>&1) -join " "
Write-Host "Using Python: $($pyCmd -join ' ')  ($verText)"

if (-not (Test-Path $venv)) {
    Write-Host "Creating venv at $venv ..."
    & $pyExe @pyExtra -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw "venv creation failed" }
} else {
    Write-Host "Reusing existing venv: $venv"
}

$py = Join-Path $venv "Scripts\python.exe"
if (-not (Test-Path $py)) { $py = Join-Path $venv "bin\python" }
if (-not (Test-Path $py)) { throw "venv python not found at $venv" }

if ($WithRuntime -or $RuntimeRepo -or $RuntimeFile) {
    $rtArgs = @(Join-Path $here "setup_runtime.py")
    if ($RuntimeFile) { $rtArgs += @("--from-file", $RuntimeFile) }
    elseif ($RuntimeRepo) { $rtArgs += @("--repo", $RuntimeRepo) }
    & $py @rtArgs
    if ($LASTEXITCODE -ne 0) { throw "setup_runtime.py failed" }
}

Write-Host "Upgrading pip ..."
& $py -m pip install --upgrade pip 2>&1 | Select-Object -Last 3

$reqFile = if ($CoreOnly) { "requirements-core.txt" } else { "requirements.txt" }
$req = Join-Path $here $reqFile
if (-not (Test-Path $req)) { throw "$reqFile missing" }

Write-Host "Installing dependencies from $reqFile ..."
& $py -m pip install -r $req 2>&1 | Select-Object -Last 15
if ($LASTEXITCODE -ne 0) { throw "pip install -r $reqFile failed; see output above" }

Write-Host "Installing agent-wholly-reach CLI (editable) ..."
& $py -m pip install --no-build-isolation --no-deps -e $here 2>&1 | Select-Object -Last 5
if ($LASTEXITCODE -ne 0) {
    & $py -m pip install --no-deps -e $here 2>&1 | Select-Object -Last 5
    if ($LASTEXITCODE -ne 0) { throw "editable install of agent-wholly-reach failed" }
}

$cliExe = Join-Path $venv "Scripts\agent-wholly-reach.exe"
if (-not (Test-Path $cliExe)) { $cliExe = Join-Path $venv "bin\agent-wholly-reach" }
if (-not (Test-Path $cliExe)) { throw "CLI entry point was not created at $cliExe" }

Write-Host ""
Write-Host "=== Verifying ==="
& $py -c "import sys; print('python', sys.version.split()[0])"
& $cliExe version
if ($LASTEXITCODE -ne 0) { throw "CLI version check failed" }

if (-not $SkipTests) {
    Push-Location $here
    try {
        & $py -m pytest -q tests/test_script_roots.py tests/test_auth_proxy_read.py tests/test_agent_schema.py --no-header 2>&1 | Select-Object -Last 5
        if ($LASTEXITCODE -ne 0) { throw "Verification tests failed" }
    } finally { Pop-Location }
}

Write-Host ""
Write-Host "=== Done ==="
Write-Host "CLI: $cliExe"
Write-Host "Tip: Run 'python setup_runtime.py --check' or pass -WithRuntime to unpack GitHub Release binary tools."
