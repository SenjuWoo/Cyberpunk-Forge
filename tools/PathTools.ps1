# User PATH edits for Install.ps1 and Uninstall.ps1 (dot-sourced).
# [Environment]::GetEnvironmentVariable('Path','User') returns the expanded string, so
# writing it back turns %VAR% entries into literals and can change REG_EXPAND_SZ to
# REG_SZ. These functions read and write the raw registry value and keep its kind.

function ConvertTo-ForgePathKey {
  param([string]$Entry)
  $e = [Environment]::ExpandEnvironmentVariables($Entry.Trim().Trim('"'))
  return $e.TrimEnd('\').ToLowerInvariant()
}

function Get-ForgeRawPath {
  param([string]$KeyPath)
  $result = [pscustomobject]@{ Exists = $false; Value = ''; Kind = [Microsoft.Win32.RegistryValueKind]::ExpandString }
  if (-not (Test-Path -LiteralPath $KeyPath)) { return $result }
  $key = Get-Item -LiteralPath $KeyPath
  try {
    if ($key.GetValueNames() -contains 'Path') {
      $result.Exists = $true
      $result.Kind = $key.GetValueKind('Path')
      $raw = $key.GetValue('Path', '', [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
      if ($null -ne $raw) { $result.Value = [string]$raw }
    }
  } finally {
    $key.Close()
  }
  return $result
}

function Set-ForgeRawPath {
  param([string]$KeyPath, [string]$Value, [Microsoft.Win32.RegistryValueKind]$Kind)
  if ($Kind -ne [Microsoft.Win32.RegistryValueKind]::String) { $Kind = [Microsoft.Win32.RegistryValueKind]::ExpandString }
  if (-not (Test-Path -LiteralPath $KeyPath)) { New-Item -Path $KeyPath -Force | Out-Null }
  New-ItemProperty -LiteralPath $KeyPath -Name 'Path' -Value $Value -PropertyType $Kind -Force | Out-Null
  if ($KeyPath -eq 'HKCU:\Environment') { Send-ForgeEnvironmentChange }
}

function Send-ForgeEnvironmentChange {
  # Tells Explorer and new terminals to reload the environment; the registry write alone does not.
  try {
    if (-not ('CpForge.NativeEnv' -as [type])) {
      Add-Type -Namespace CpForge -Name NativeEnv -MemberDefinition @'
[DllImport("user32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
public static extern IntPtr SendMessageTimeout(IntPtr hWnd, uint Msg, UIntPtr wParam, string lParam, uint fuFlags, uint uTimeout, out UIntPtr lpdwResult);
'@
    }
    $res = [UIntPtr]::Zero
    # HWND_BROADCAST, WM_SETTINGCHANGE, SMTO_ABORTIFHUNG, 5 s
    [void][CpForge.NativeEnv]::SendMessageTimeout([IntPtr]0xffff, 0x1A, [UIntPtr]::Zero, 'Environment', 2, 5000, [ref]$res)
  } catch {
    Write-Warning "PATH was changed, but the change broadcast failed ($($_.Exception.Message)); sign out or open a new terminal from Explorer to pick it up."
  }
}

function Add-ForgeUserPath {
  param(
    [Parameter(Mandatory = $true)][string]$Dir,
    [string]$KeyPath = 'HKCU:\Environment'
  )
  $cur = Get-ForgeRawPath -KeyPath $KeyPath
  $want = ConvertTo-ForgePathKey $Dir
  foreach ($entry in ($cur.Value -split ';')) {
    if ($entry -and ((ConvertTo-ForgePathKey $entry) -eq $want)) { return $false }
  }
  $trimmed = $cur.Value.TrimEnd(';')
  if ($trimmed) { $new = $trimmed + ';' + $Dir } else { $new = $Dir }
  Set-ForgeRawPath -KeyPath $KeyPath -Value $new -Kind $cur.Kind
  return $true
}

function Remove-ForgeUserPath {
  param(
    [Parameter(Mandatory = $true)][string]$Dir,
    [string]$KeyPath = 'HKCU:\Environment'
  )
  $cur = Get-ForgeRawPath -KeyPath $KeyPath
  if (-not $cur.Exists -or -not $cur.Value) { return $false }
  $want = ConvertTo-ForgePathKey $Dir
  $kept = New-Object System.Collections.Generic.List[string]
  $removed = 0
  foreach ($entry in ($cur.Value -split ';')) {
    if ($entry -and ((ConvertTo-ForgePathKey $entry) -eq $want)) { $removed++ } else { $kept.Add($entry) }
  }
  if ($removed -eq 0) { return $false }
  $new = $kept -join ';'
  if ($new.Trim(';') -eq '') { $new = '' }
  Set-ForgeRawPath -KeyPath $KeyPath -Value $new -Kind $cur.Kind
  return $true
}
