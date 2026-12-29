# UTF-8 safe launcher for agent-wholly-reach on Windows.
#   .\awr.ps1 find "AI副业 亏钱" --platforms bilibili,zhihu --filter-junk
# Forces UTF-8 on the console so Chinese platform names and snippets stop garbling
# (default GBK console mangles output that is UTF-8 on the wire).
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
try { chcp 65001 > $null } catch {}
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$entry = Join-Path $root 'awr.py'
if (-not (Test-Path $entry)) { Write-Error "awr.py not found at $entry"; exit 2 }

$python = if ($env:AWR_PYTHON) { $env:AWR_PYTHON } else { 'python' }
& $python $entry @args
exit $LASTEXITCODE
