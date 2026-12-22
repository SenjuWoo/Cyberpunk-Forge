[CmdletBinding()]
param(
  [switch]$SkipTests,
  [switch]$DryRun,
  [switch]$NoAgentIntegration
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
if (-not $root) { $root = (Get-Location).Path }
. (Join-Path $root 'tools\PathTools.ps1')
$home_ = Join-Path $env:LOCALAPPDATA 'CyberpunkForge'
$binDir = Join-Path $home_ 'bin'
$launcher = Join-Path $binDir 'cpforge.cmd'
$rootCmd = Join-Path $root 'cpforge.cmd'
$guard = Join-Path $root 'src\cpforge\appdata_guard.py'
$skillSrc = Join-Path $root 'skills\cyberpunk-forge'
$skillBackupRoot = Join-Path $home_ 'skill-backup'
$skillTargets = @(
  (Join-Path $env:USERPROFILE '.claude\skills'),
  (Join-Path $env:USERPROFILE '.agents\skills')
) | Where-Object { Test-Path $_ }

function Test-ForgeAppData {
  param([string]$Python, [string]$GuardPath)
  $text = & $Python -I $GuardPath
  [pscustomobject]@{ Code = $LASTEXITCODE; Message = (@($text) -join "`n") }
}

function New-ForgeHomeOutsidePackage {
  # A process WMI starts is outside the MSIX container, so its mkdir creates the real folder;
  # writes inside an existing real folder are not redirected.
  param([string]$Dir, [int]$TimeoutSeconds = 60)
  try {
    $r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = ('cmd /c mkdir "{0}"' -f $Dir) } -ErrorAction Stop
  } catch {
    return $false
  }
  if ($r.ReturnValue -ne 0) { return $false }
  # Until the folder is there or its mkdir has ended; the limit only matters when the PC is so busy
  # that cmd has not started yet.
  $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
  while (-not (Test-Path -LiteralPath $Dir) -and (Get-Date) -lt $deadline) {
    if (-not (Get-Process -Id $r.ProcessId -ErrorAction SilentlyContinue)) { break }
    Start-Sleep -Milliseconds 100
  }
  return (Test-Path -LiteralPath $Dir)
}

function Assert-ForgeAppDataWritable {
  # A process the Claude desktop app (an MSIX package) started may have its AppData
  # writes redirected into the package's LocalCache, where no other program sees them.
  # New top-level folders are redirected, so try once to create the real folder from
  # outside the container; the guard then probes inside it. Exit 4 if still redirected.
  param([string]$HomeDir, [scriptblock]$Check)
  $res = & $Check
  if ($res.Code -eq 0) { return }
  if ($res.Code -ne 4) { throw "AppData redirect check failed ($($res.Code))" }
  if (New-ForgeHomeOutsidePackage -Dir $HomeDir) {
    $again = & $Check
    if ($again.Code -eq 0) {
      Write-Host "made $HomeDir from outside the package container; AppData writes now land in place"
      return
    }
    if ($again.Code -eq 4) { $res = $again }
  }
  Write-Host $res.Message
  exit 4
}

function Get-ForgeTreeHashes {
  param([string]$Dir)
  $base = (Resolve-Path -LiteralPath $Dir).ProviderPath.TrimEnd('\')
  $map = @{}
  $sha = [Security.Cryptography.SHA256]::Create()
  # EnumerateFiles returns paths that start with the string it was given, so the relative name is
  # exact even when $Dir is an 8.3 short path (Get-ChildItem would return long names).
  foreach ($full in [IO.Directory]::EnumerateFiles($base, '*', [IO.SearchOption]::AllDirectories)) {
    $rel = $full.Substring($base.Length).TrimStart('\').ToLowerInvariant()
    # .NET, not Get-FileHash: Windows PowerShell started from PowerShell 7 inherits its module
    # path and then cannot load that cmdlet.
    $map[$rel] = [BitConverter]::ToString($sha.ComputeHash([IO.File]::ReadAllBytes($full)))
  }
  return $map
}

function Test-ForgeSameTree {
  # Same relative file set and the same SHA-256 per file.
  param([string]$A, [string]$B)
  if (-not (Test-Path -LiteralPath $A -PathType Container) -or -not (Test-Path -LiteralPath $B -PathType Container)) { return $false }
  $ha = Get-ForgeTreeHashes -Dir $A
  $hb = Get-ForgeTreeHashes -Dir $B
  if ($ha.Count -ne $hb.Count) { return $false }
  foreach ($k in $ha.Keys) {
    if (-not $hb.ContainsKey($k) -or $hb[$k] -ne $ha[$k]) { return $false }
  }
  return $true
}

function Remove-ForgeOldBackups {
  # Keeps the newest <Prefix>-<yyyyMMdd-HHmmss> folder; returns how many were removed.
  param([string]$BackupRoot, [string]$Prefix)
  if (-not (Test-Path -LiteralPath $BackupRoot)) { return 0 }
  $all = @(Get-ChildItem -LiteralPath $BackupRoot -Directory -Force |
    Where-Object { $_.Name.StartsWith($Prefix + '-', [StringComparison]::OrdinalIgnoreCase) } |
    Sort-Object Name -Descending)
  $removed = 0
  foreach ($d in ($all | Select-Object -Skip 1)) {
    Remove-Item -LiteralPath $d.FullName -Recurse -Force
    $removed++
  }
  return $removed
}

function Get-ForgeAgentName {
  param([string]$SkillsDir)
  return (Split-Path $SkillsDir -Parent | Split-Path -Leaf)
}

function Get-ForgeBasePython {
  # The venv is built from the base interpreter, never from another tool's venv that happens to be first on PATH.
  # Outer double, inner single quotes: Windows PowerShell 5.1 strips inner double quotes from native arguments.
  param([string]$Python)
  $base = (& $Python -c "import sys; print(getattr(sys, '_base_executable', sys.executable))" | Select-Object -First 1)
  if ($LASTEXITCODE -ne 0 -or -not $base -or -not (Test-Path -LiteralPath $base)) { return $Python }
  return $base
}

Write-Host '== Cyberpunk Forge install =='
Write-Host "root: $root"
if ($DryRun) {
  Write-Host 'Dry run: nothing will be changed.'
  $dryPy = Get-Command python -ErrorAction SilentlyContinue
  $from = if ($dryPy) { Get-ForgeBasePython -Python $dryPy.Source } else { 'no python on PATH' }
  Write-Host "  venv:     $root\.venv (pip install -e this folder; built from $from)"
  Write-Host "  launcher: $launcher -> $rootCmd (bin folder added to the user PATH)"
  if ($NoAgentIntegration) { Write-Host '  agent skill: skipped (-NoAgentIntegration)' }
  else {
    foreach ($t in $skillTargets) {
      $dest = Join-Path $t 'cyberpunk-forge'
      $agent = Get-ForgeAgentName $t
      if (-not (Test-Path -LiteralPath $dest)) { Write-Host "  agent skill: $dest (new)" }
      elseif (Test-ForgeSameTree -A $dest -B $skillSrc) { Write-Host "  agent skill: $dest (identical to this checkout; no backup)" }
      else { Write-Host "  agent skill: $dest (previous copy backed up to $skillBackupRoot\$agent-<stamp>; older $agent-* backups removed)" }
    }
  }
  return
}

$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) { throw 'Python 3.10+ was not found on PATH. Install it from python.org and run this again.' }
& $py.Source -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"
if ($LASTEXITCODE -ne 0) { throw 'Python 3.10 or newer is required.' }

# Runs src\cpforge\appdata_guard.py before anything is written to AppData.
Assert-ForgeAppDataWritable -HomeDir $home_ -Check { Test-ForgeAppData -Python $py.Source -GuardPath $guard }

$venv = Join-Path $root '.venv'
$vpy = Join-Path $venv 'Scripts\python.exe'
if (-not (Test-Path $vpy)) {
  & (Get-ForgeBasePython -Python $py.Source) -m venv $venv
  if ($LASTEXITCODE -ne 0) { throw "venv creation failed ($LASTEXITCODE)" }
}
& $vpy -m pip install --disable-pip-version-check --quiet -e $root
if ($LASTEXITCODE -ne 0) { throw "pip install failed ($LASTEXITCODE)" }

if (-not $SkipTests) {
  & $vpy (Join-Path $root 'tests\run_tests.py')
  if ($LASTEXITCODE -ne 0) { throw "tests failed ($LASTEXITCODE)" }
}

# Launcher so 'cpforge' works from any folder; it hands over to this checkout's cpforge.cmd
# without 'call', so that script's exit code is the launcher's exit code.
New-Item -ItemType Directory -Force -Path $binDir | Out-Null
$target = $rootCmd.Replace('%', '%%')
$lines = @(
  '@echo off',
  'setlocal EnableExtensions DisableDelayedExpansion',
  ('if not exist "{0}" (' -f $target),
  '  echo Cyberpunk Forge is no longer in the folder this launcher points to. 1>&2',
  '  echo Run Install.ps1 from its current folder to repair the launcher. 1>&2',
  '  exit /b 3',
  ')',
  ('"{0}" %*' -f $target)
)
[IO.File]::WriteAllText($launcher, (($lines -join "`r`n") + "`r`n"), (New-Object Text.UTF8Encoding($false)))
if (Add-ForgeUserPath -Dir $binDir) {
  Write-Host "added $binDir to the user PATH; open a new terminal to use 'cpforge'"
}

if (-not $NoAgentIntegration) {
  foreach ($t in $skillTargets) {
    $dest = Join-Path $t 'cyberpunk-forge'
    $agent = Get-ForgeAgentName $t
    if ((Test-Path -LiteralPath $dest) -and (Test-ForgeSameTree -A $dest -B $skillSrc)) {
      Write-Host "agent skill unchanged: $dest"
      continue
    }
    if (Test-Path -LiteralPath $dest) {
      $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
      $backup = Join-Path $skillBackupRoot ("$agent-$stamp")
      New-Item -ItemType Directory -Force -Path $backup | Out-Null
      Copy-Item -Recurse -Force -LiteralPath $dest -Destination $backup
      Remove-Item -Recurse -Force -LiteralPath $dest
      $pruned = Remove-ForgeOldBackups -BackupRoot $skillBackupRoot -Prefix $agent
      Write-Host "previous skill backed up to $backup; removed $pruned older $agent backup(s)"
    }
    Copy-Item -Recurse -LiteralPath $skillSrc -Destination $dest
    Write-Host "agent skill installed: $dest"
  }
}

& $rootCmd doctor | Out-Null
$doctorCode = $LASTEXITCODE
# 1 = findings (for example no game on this machine), which an install does not depend on.
if ($doctorCode -ne 0 -and $doctorCode -ne 1) { throw "cpforge doctor failed ($doctorCode)" }
Write-Host ''
Write-Host 'Done. Next: cpforge doctor, then cpforge index'
