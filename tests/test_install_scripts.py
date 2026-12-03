"""Install.ps1, Uninstall.ps1, tools/PathTools.ps1 and cpforge.cmd, driven through Windows PowerShell.

The PATH tests use a scratch registry key, never HKCU\\Environment.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cpforge import __version__  # noqa: E402

WINDOWS = os.name == "nt"


def powershell(script: str, **env: str) -> subprocess.CompletedProcess:
    """Run script in Windows PowerShell; paths go in through the environment, never into the script text."""
    full = dict(os.environ, **env)
    return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                           "-Command", script], capture_output=True, text=True, env=full, timeout=120)


# Defines Install.ps1's functions without running the script body.
LOAD_INSTALL_FUNCTIONS = r"""
$ErrorActionPreference = 'Stop'
$ast = [System.Management.Automation.Language.Parser]::ParseFile($env:CPF_INSTALL, [ref]$null, [ref]$null)
foreach ($fn in $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $false)) {
  . ([scriptblock]::Create($fn.Extent.Text))
}
"""


@unittest.skipUnless(WINDOWS, "Windows PowerShell and the registry")
class PathToolsTests(unittest.TestCase):
    def test_add_and_remove_keep_unexpanded_entries_and_value_kind(self):
        key = f"HKCU:\\Software\\CyberpunkForgeTest-{os.getpid()}"
        script = r"""
$ErrorActionPreference = 'Stop'
. $env:CPF_PATHTOOLS
$k = $env:CPF_KEY
$dir = 'C:\Forge Test (x)!\bin'
function Read-Raw { $i = Get-Item -LiteralPath $k; try {
  [pscustomobject]@{ value = $i.GetValue('Path', $null, 'DoNotExpandEnvironmentNames'); kind = $i.GetValueKind('Path').ToString() }
} finally { $i.Close() } }
$out = [ordered]@{}
try {
  New-Item -Path $k -Force | Out-Null
  New-ItemProperty -LiteralPath $k -Name Path -Value '%USERPROFILE%\bin;C:\x' -PropertyType ExpandString -Force | Out-Null
  $out.add1 = Add-ForgeUserPath -Dir $dir -KeyPath $k
  $out.after_add = Read-Raw
  $out.add2 = Add-ForgeUserPath -Dir ($dir + '\') -KeyPath $k
  $out.after_add2 = Read-Raw
  $out.remove1 = Remove-ForgeUserPath -Dir $dir -KeyPath $k
  $out.after_remove = Read-Raw
  $out.remove2 = Remove-ForgeUserPath -Dir $dir -KeyPath $k
  Remove-ItemProperty -LiteralPath $k -Name Path
  $out.add_missing = Add-ForgeUserPath -Dir $dir -KeyPath $k
  $out.after_missing = Read-Raw
  $out.remove_only = Remove-ForgeUserPath -Dir $dir -KeyPath $k
  $out.after_only = Read-Raw
  New-ItemProperty -LiteralPath $k -Name Path -Value 'C:\a;C:\b' -PropertyType String -Force | Out-Null
  [void](Add-ForgeUserPath -Dir $dir -KeyPath $k)
  $out.sz_after_add = Read-Raw
  [void](Remove-ForgeUserPath -Dir $dir -KeyPath $k)
  $out.sz_after_remove = Read-Raw
} finally {
  Remove-Item -LiteralPath $k -Recurse -Force -ErrorAction SilentlyContinue
}
$out | ConvertTo-Json -Depth 4 -Compress
"""
        r = powershell(script, CPF_PATHTOOLS=str(ROOT / "tools" / "PathTools.ps1"), CPF_KEY=key)
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads(r.stdout)
        added = "%USERPROFILE%\\bin;C:\\x;C:\\Forge Test (x)!\\bin"
        self.assertIs(d["add1"], True)
        self.assertEqual(d["after_add"], {"value": added, "kind": "ExpandString"})
        self.assertIs(d["add2"], False)
        self.assertEqual(d["after_add2"], {"value": added, "kind": "ExpandString"})
        self.assertIs(d["remove1"], True)
        self.assertEqual(d["after_remove"], {"value": "%USERPROFILE%\\bin;C:\\x", "kind": "ExpandString"})
        self.assertIs(d["remove2"], False)
        self.assertIs(d["add_missing"], True)
        self.assertEqual(d["after_missing"], {"value": "C:\\Forge Test (x)!\\bin", "kind": "ExpandString"})
        self.assertIs(d["remove_only"], True)
        self.assertEqual(d["after_only"], {"value": "", "kind": "ExpandString"})
        self.assertEqual(d["sz_after_add"], {"value": "C:\\a;C:\\b;C:\\Forge Test (x)!\\bin", "kind": "String"})
        self.assertEqual(d["sz_after_remove"], {"value": "C:\\a;C:\\b", "kind": "String"})


@unittest.skipUnless(WINDOWS, "Windows PowerShell")
class InstallFunctionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_skill_compare_and_backup_pruning(self):
        a, b, bk = self.tmp / "a", self.tmp / "b", self.tmp / "skill-backup"
        for d in (a / "sub", b / "sub"):
            d.mkdir(parents=True)
            (d.parent / "SKILL.md").write_text("same\n", encoding="utf-8")
            (d / "x.txt").write_text("x\n", encoding="utf-8")
        for name in (".claude-20260101-000000", ".claude-20260301-000000", ".claude-20260201-000000",
                     ".agents-20260101-000000"):
            (bk / name).mkdir(parents=True)
        script = LOAD_INSTALL_FUNCTIONS + r"""
$a = $env:CPF_A; $b = $env:CPF_B
$out = [ordered]@{}
$out.same = Test-ForgeSameTree -A $a -B $b
Set-Content -LiteralPath (Join-Path $b 'sub\x.txt') -Value 'changed'
$out.changed = Test-ForgeSameTree -A $a -B $b
Set-Content -LiteralPath (Join-Path $b 'sub\x.txt') -Value 'x'
$out.restored = Test-ForgeSameTree -A $a -B $b
Set-Content -LiteralPath (Join-Path $b 'extra.txt') -Value 'x'
$out.extra = Test-ForgeSameTree -A $a -B $b
$out.pruned = Remove-ForgeOldBackups -BackupRoot $env:CPF_BK -Prefix '.claude'
$out.left = @(Get-ChildItem -LiteralPath $env:CPF_BK -Directory | Sort-Object Name | ForEach-Object Name)
$out | ConvertTo-Json -Compress
"""
        r = powershell(script, CPF_INSTALL=str(ROOT / "Install.ps1"), CPF_A=str(a), CPF_B=str(b), CPF_BK=str(bk))
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads(r.stdout)
        self.assertIs(d["same"], True)
        self.assertIs(d["changed"], False)
        self.assertIs(d["restored"], True)
        self.assertIs(d["extra"], False)
        self.assertEqual(d["pruned"], 2)
        self.assertEqual(d["left"], [".agents-20260101-000000", ".claude-20260301-000000"])

    def test_redirect_fallback_creates_folder_then_rechecks(self):
        # No redirected shell here: a fake guard says 4, then 0 once the folder exists. The CIM mkdir is real.
        home = self.tmp / "Forge Home (x)!"
        script = LOAD_INSTALL_FUNCTIONS + r"""
$script:calls = 0
$check = { $script:calls++; if (Test-Path -LiteralPath $env:CPF_HOME) { [pscustomobject]@{ Code = 0; Message = '' } }
           else { [pscustomobject]@{ Code = 4; Message = 'redirected' } } }
Assert-ForgeAppDataWritable -HomeDir $env:CPF_HOME -Check $check
"calls=$script:calls"
"""
        r = powershell(script, CPF_INSTALL=str(ROOT / "Install.ps1"), CPF_HOME=str(home))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(home.is_dir())
        self.assertIn("outside the package container", r.stdout)
        self.assertIn("calls=2", r.stdout)

    def test_redirect_still_present_stops_with_exit_4(self):
        home = self.tmp / "home"
        script = LOAD_INSTALL_FUNCTIONS + r"""
Assert-ForgeAppDataWritable -HomeDir $env:CPF_HOME -Check { [pscustomobject]@{ Code = 4; Message = 'Stopped before writing to AppData: test' } }
'not reached'
"""
        r = powershell(script, CPF_INSTALL=str(ROOT / "Install.ps1"), CPF_HOME=str(home))
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        self.assertIn("Stopped before writing to AppData: test", r.stdout)
        self.assertNotIn("not reached", r.stdout)


@unittest.skipUnless(WINDOWS, "Windows PowerShell parser")
class ScriptSyntaxTests(unittest.TestCase):
    def test_scripts_parse(self):
        script = r"""
$bad = @()
foreach ($p in $env:CPF_FILES.Split('|')) {
  $errs = $null
  [void][System.Management.Automation.Language.Parser]::ParseFile($p, [ref]$null, [ref]$errs)
  foreach ($e in $errs) { $bad += "$p : $($e.Message)" }
}
$bad -join "`n"
"""
        files = [ROOT / "Install.ps1", ROOT / "Uninstall.ps1", ROOT / "tools" / "PathTools.ps1"]
        r = powershell(script, CPF_FILES="|".join(str(f) for f in files))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "")


class LineEndingTests(unittest.TestCase):
    def test_windows_scripts_are_crlf_ascii(self):
        for name in ("Install.ps1", "Uninstall.ps1", "cpforge.cmd", "START-HERE.bat", "tools/PathTools.ps1"):
            data = (ROOT / name).read_bytes()
            self.assertEqual(data.count(b"\n"), data.count(b"\r\n"), f"{name} has bare LF line endings")
            self.assertTrue(all(c < 128 for c in data), f"{name} is not ASCII")


@unittest.skipUnless(sys.platform == "win32", "cmd.exe launcher")
class SourceLauncherTests(unittest.TestCase):
    def test_cpforge_cmd_runs_from_src_without_venv(self):
        # Same route a moved checkout takes: PYTHONPATH points at the src next to cpforge.cmd.
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        shutil.copy(ROOT / "cpforge.cmd", tmp / "cpforge.cmd")
        shutil.copytree(ROOT / "src", tmp / "src", ignore=shutil.ignore_patterns("__pycache__", "*.egg-info"))
        env = {k: v for k, v in os.environ.items() if k.upper() not in ("PYTHONPATH", "PATH")}
        env["PATH"] = os.path.dirname(sys.executable) + os.pathsep + os.environ.get("PATH", "")
        env["CPFORGE_HOME"] = str(tmp / "home")
        r = subprocess.run(["cmd", "/d", "/c", str(tmp / "cpforge.cmd"), "--version"],
                           capture_output=True, text=True, env=env, cwd=str(tmp), timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(__version__, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()


class ScriptCmdletTests(unittest.TestCase):
    def test_installers_do_not_call_script_cmdlets_that_fail_under_an_inherited_module_path(self):
        # Windows PowerShell started from PowerShell 7 inherits PSModulePath and cannot load the
        # script-defined cmdlets of Microsoft.PowerShell.Utility (seen on the CI runners).
        for name in ("Install.ps1", "Uninstall.ps1", "tools/PathTools.ps1"):
            code = "\n".join(ln for ln in (ROOT / name).read_text(encoding="utf-8").splitlines()
                             if not ln.lstrip().startswith("#"))
            for cmdlet in ("Get-FileHash", "ConvertFrom-StringData", "Import-PowerShellDataFile", "New-TemporaryFile"):
                self.assertNotIn(cmdlet, code, name)
