# reverse-ponytail's launcher for Codex on Windows (#17): finds a Python 3.8 or newer and runs
# plugin/lib/<name>.py with it, the hook's input and the other arguments passed through. Everywhere
# else run.sh does this, in Claude Code on Windows too, which runs it in Git Bash (#28).
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File run.ps1 <name> [arguments]
#
# It looks for `py -3`, then python, then python3: Windows' own launcher is py, and a Windows python3
# is most often an alias. An alias in WindowsApps is read with fsutil, without starting it: App
# Installer's redirector, of the Microsoft.DesktopAppInstaller package, runs no Python and is passed
# over; a packaged Python's alias is tried like any other. Python runs as a plain statement, never
# captured or piped, which would re-encode its output. Without a Python it fails open as run.sh does.
# REVERSE_PONYTAIL_TEST_FSUTIL names a file holding fsutil's output, for the launcher's own tests.

$what = $args[0]
$rest = @($args | Select-Object -Skip 1)
$lib = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) '..\lib'
# The Python Install Manager's py, where no Python is installed, would install one (#28).
$env:PYTHON_MANAGER_AUTOMATIC_INSTALL = 'false'
# The check prints its interpreter's path as UTF-8 in hex: PowerShell reads a program's output in the OEM code
# page, which turns a path's non-ASCII letters into others.
$check = 'import sys; ok = sys.version_info >= (3, 8); sys.stdout.write(sys.executable.encode().hex() if ok else str()); sys.exit(0 if ok else 1)'

function Test-Redirector($path) {
  if ($path -notmatch '\\WindowsApps\\') { return $false }
  $lines = if ($env:REVERSE_PONYTAIL_TEST_FSUTIL) { Get-Content $env:REVERSE_PONYTAIL_TEST_FSUTIL } else { fsutil reparsepoint query $path }
  $bytes = foreach ($l in $lines) {
    if ($l -match '^[0-9a-f]{4}:\s+((?:[0-9a-f]{2}\s+)+)') { $Matches[1].Trim() -split '\s+' | ForEach-Object { [Convert]::ToByte($_, 16) } }
  }
  if (-not $bytes) { return $false }
  return [Text.Encoding]::Unicode.GetString([byte[]]$bytes) -match 'DesktopAppInstaller'
}

$found = $null
foreach ($c in @(@('py', '-3'), @('python'), @('python3'))) {
  $cmd = Get-Command $c[0] -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
  if (-not $cmd -or (Test-Redirector $cmd.Source)) { continue }
  $pre = @($c | Select-Object -Skip 1)
  $hex = "$($null | & $cmd.Source @pre -c $check 2>$null)".Trim()
  if ($LASTEXITCODE -ne 0) { continue }
  $found = @($cmd.Source) + $pre
  if ($hex -match '^([0-9a-f]{2})+$') {
    $exe = [Text.Encoding]::UTF8.GetString([byte[]]@($hex -split '(..)' -ne '' | ForEach-Object { [Convert]::ToByte($_, 16) }))
    if (Test-Path -LiteralPath $exe -PathType Leaf) { $found = @($exe) }
  }
  break
}

if ($found) {
  $env:PYTHONUTF8 = '1'
  $env:PYTHONDONTWRITEBYTECODE = '1'
  $exe, $pre = $found
  try { & $exe @pre (Join-Path $lib "$what.py") @rest } catch { [Console]::Error.WriteLine("reverse-ponytail: $exe could not be started: $_"); exit 1 }
  exit $LASTEXITCODE
}
$off = "reverse-ponytail: the plugin's hooks are off: no Python 3.8 or newer was found as python3, python or py. Install Python 3, then start a new session."
if ($what -eq 'load') {
  [Console]::Out.Write("{`"systemMessage`": `"$off`", `"hookSpecificOutput`": {`"hookEventName`": `"SessionStart`", `"additionalContext`": `"$off`"}}`n")
} elseif ($what -in @('check-settings', 'check-keys')) {
  [Console]::Error.WriteLine($off)
  exit 3
}
exit 0
