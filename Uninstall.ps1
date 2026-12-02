[CmdletBinding()]
param(
  [switch]$RemoveCache,
  [switch]$KeepSkill,
  [switch]$SkipRedirectCheck
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$home_ = Join-Path $env:LOCALAPPDATA 'CyberpunkForge'
$binDir = Join-Path $home_ 'bin'

# Under MSIX package virtualization (a shell the Claude desktop app started) the
# removal would hit the package's redirected copy, not the real install.
if (-not $SkipRedirectCheck) {
  $py = Get-Command python -ErrorAction SilentlyContinue
  if (-not $py) {
    Write-Host 'Stopped: python was not found, so the AppData redirect check (src\cpforge\appdata_guard.py) could not run. Rerun with -SkipRedirectCheck from a terminal the Claude desktop app did not start.'
    exit 4
  }
  $why = & $py.Source -I (Join-Path $root 'src\cpforge\appdata_guard.py')
  if ($LASTEXITCODE -eq 4) { Write-Host $why; exit 4 }
  if ($LASTEXITCODE -ne 0) { Write-Host "Stopped: the AppData redirect check failed ($LASTEXITCODE). Rerun with -SkipRedirectCheck from a terminal the Claude desktop app did not start."; exit 4 }
}

$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
if ($userPath) {
  $parts = $userPath -split ';' | Where-Object { $_ -and ($_ -ne $binDir) }
  [Environment]::SetEnvironmentVariable('Path', ($parts -join ';'), 'User')
}
if (Test-Path $binDir) { Remove-Item -Recurse -Force $binDir }
Write-Host 'launcher and PATH entry removed'

if (-not $KeepSkill) {
  foreach ($t in @((Join-Path $env:USERPROFILE '.claude\skills\cyberpunk-forge'), (Join-Path $env:USERPROFILE '.agents\skills\cyberpunk-forge'))) {
    if ((Test-Path (Join-Path $t 'SKILL.md')) -and ((Get-Content (Join-Path $t 'SKILL.md') -Raw) -match 'name: cyberpunk-forge')) {
      Remove-Item -Recurse -Force $t
      Write-Host "agent skill removed: $t"
    }
  }
}

if ($RemoveCache -and (Test-Path $home_)) {
  Remove-Item -Recurse -Force $home_
  Write-Host "cache removed: $home_"
} else {
  Write-Host "kept index, logs and build dependencies in $home_ (use -RemoveCache to delete)"
}
$venv = Join-Path $root '.venv'
if (Test-Path $venv) { Write-Host "the virtual environment stays in $venv; delete the folder to remove it" }
