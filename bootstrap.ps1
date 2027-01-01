param(
  [string]$Python = "",
  [switch]$CoreOnly,
  [switch]$Full,
  [switch]$SkipTests,
  [switch]$Check,
  [switch]$InstallYtDlp,
  [switch]$WindowsPack,
  [switch]$WithRuntime,
  [string]$RuntimeRepo = "",
  [string]$RuntimeFile = ""
)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
if ($CoreOnly -and $Full) { throw "Choose -CoreOnly or -Full, not both." }
$actions = @($Check,$InstallYtDlp,$WindowsPack,$WithRuntime) | Where-Object { $_ }
if ($actions.Count -gt 1) { throw "Choose one runtime action." }
if (($RuntimeRepo -or $RuntimeFile) -and -not ($WindowsPack -or $WithRuntime)) { throw "Runtime sources require -WindowsPack." }
if ($Check -and ($CoreOnly -or $Full)) { throw "-Check is diagnostic only." }
if (-not $Python) { $Python = (Get-Command python -ErrorAction SilentlyContinue).Source }
if (-not $Python) { throw "Python 3.10+ is required." }
& $Python -B -c "import sys; sys.exit(sys.version_info < (3,10))"
if ($LASTEXITCODE -ne 0) { throw "Python 3.10+ is required." }

$action = $null
if ($Check) { $action = "--check" }
elseif ($InstallYtDlp) { $action = "--install-yt-dlp" }
elseif ($WindowsPack -or $WithRuntime) { $action = "--windows-pack" }
if ($action) {
  $args = @($action)
  if ($RuntimeRepo) { $args += @("--repo",$RuntimeRepo) }
  elseif ($RuntimeFile) { $args += @("--from-file",$RuntimeFile) }
  & $Python -B (Join-Path $here "setup_runtime.py") @args
  if ($LASTEXITCODE -ne 0) { throw "setup_runtime.py failed" }
  if (-not ($CoreOnly -or $Full)) { exit 0 }
}
if (-not ($CoreOnly -or $Full)) {
  & $Python -B (Join-Path $here "capabilities\plan.py") audit
  if ($LASTEXITCODE -ne 0) { throw "offline planner audit failed" }
  Write-Host "Text-only mode: no packages installed. Optional dependencies: -CoreOnly or -Full."
  exit 0
}
$venv = Join-Path $here ".venv"
if (-not (Test-Path $venv)) {
  & $Python -m venv $venv
  if ($LASTEXITCODE -ne 0) { throw "venv creation failed" }
}
$py = Join-Path $venv "Scripts\python.exe"
if (-not (Test-Path $py)) { $py = Join-Path $venv "bin\python" }
$req = if ($CoreOnly) { "requirements-core.txt" } else { "requirements.txt" }
& $py -m pip install -r (Join-Path $here $req)
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }
& $py -m pip install --no-deps -e $here
if ($LASTEXITCODE -ne 0) { throw "editable install failed" }
if (-not $SkipTests) {
  Push-Location $here
  try { & $py -m pytest -q tests/test_script_roots.py tests/test_auth_proxy_read.py tests/test_agent_schema.py --no-header; if ($LASTEXITCODE -ne 0) { throw "tests failed" } }
  finally { Pop-Location }
}
Write-Host "=== Bootstrap complete for agent-wholly-reach ==="
