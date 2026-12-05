# reverse-ponytail's loading hook (#24, part 6; #26), the PowerShell side, for Windows PowerShell 5.1
# and later; load.sh is the same hook in bash, and its comment says what the hook does and when.

$ErrorActionPreference = 'Stop'
function Get-Folder([string]$path) {
    # The folder a path names, compared as Windows compares paths: slashes either way, no trailing
    # one, any case.
    try { return [System.IO.Path]::GetFullPath($path).TrimEnd('\', '/') } catch { return $null }
}
$codex = $false
if ($env:PLUGIN_ROOT -and $env:CLAUDE_PLUGIN_ROOT) {
    $folder = Get-Folder $env:PLUGIN_ROOT
    if ($folder -and [string]::Equals($folder, (Get-Folder $env:CLAUDE_PLUGIN_ROOT), [StringComparison]::OrdinalIgnoreCase)) {
        $codex = $true
    }
}
$plugin = Split-Path -Parent $PSScriptRoot
$utf8 = New-Object System.Text.UTF8Encoding $false
[Console]::InputEncoding = $utf8
[Console]::OutputEncoding = $utf8

function Read-Text([string]$path) {
    # ReadAllText drops a byte-order mark; ProviderPath is a path it can open on a share too.
    [System.IO.File]::ReadAllText((Join-Path (Get-Location).ProviderPath $path), $utf8)
}

$cwd = $null
try { $cwd = ([Console]::In.ReadToEnd() | ConvertFrom-Json).cwd } catch { }
if (-not $cwd) { $cwd = (Get-Location).Path }
$root = $null
try { $root = (& git -C $cwd rev-parse --show-toplevel 2>$null) } catch { }
if (-not $root -or $LASTEXITCODE) { $root = $cwd }
try { Set-Location -LiteralPath $root } catch { exit 0 }
if (-not (Test-Path -LiteralPath '.reverse-ponytail' -PathType Container)) { exit 0 }

$copy = '.reverse-ponytail/core/WORKFLOW.md'
$local = '.reverse-ponytail/WORKFLOW.md'
$committed = '.reverse-ponytail/settings.json'
$localSet = '.reverse-ponytail/settings.local.json'
if ($codex) { $setup = 'run reverse-ponytail''s setup ($reverse-ponytail:setup)' }
else { $setup = 'run reverse-ponytail''s setup (/reverse-ponytail:setup)' }
$check = "run python3 `"$($env:PLUGIN_ROOT)/bin/check-settings`" in the project"

# A newer core replaces the copy (#26, part 1), as load.sh does: each file written beside its old one
# under a name holding this process's id, then moved over it, WORKFLOW.md last.
function Get-Version([string]$path) {
    # The version on a core file's first line, `<!-- reverse-ponytail core 1.2.3 -->`, or $null.
    $line = $null
    try {
        $reader = New-Object System.IO.StreamReader($path, $utf8, $true)
        try { $line = $reader.ReadLine() } finally { $reader.Close() }
    } catch { return $null }
    if ($line -and $line.TrimStart([char]0xFEFF) -cmatch '^<!-- reverse-ponytail core (\d+(?:\.\d+)*) -->$') { return $Matches[1] }
    return $null
}
function Test-Newer([string]$a, [string]$b) {
    # Whether version $a is newer than version $b, field by field as numbers: 0.10.0 is newer than 0.9.0.
    $x = $a.Split('.')
    $y = $b.Split('.')
    for ($i = 0; $i -lt [Math]::Max($x.Count, $y.Count); $i++) {
        if ($i -lt $x.Count) { $p = [decimal]$x[$i] } else { $p = 0 }
        if ($i -lt $y.Count) { $q = [decimal]$y[$i] } else { $q = 0 }
        if ($p -gt $q) { return $true }
        if ($p -lt $q) { return $false }
    }
    return $false
}
function Copy-Over([string]$from, [string]$to) {
    # Copy $from over $to: written beside it, then moved over it with File.Replace, as Windows
    # PowerShell 5.1's File.Move cannot move over a file that exists. [NullString]::Value, not $null,
    # names no backup file: PowerShell hands a .NET string parameter $null as "", which Replace refuses.
    $tmp = "$to.$PID.tmp"
    try {
        [System.IO.File]::Copy($from, $tmp, $true)
        if ([System.IO.File]::Exists($to)) { [System.IO.File]::Replace($tmp, $to, [NullString]::Value) }
        else { [System.IO.File]::Move($tmp, $to) }
        return $true
    } catch {
        try { if ([System.IO.File]::Exists($tmp)) { [System.IO.File]::Delete($tmp) } } catch { }
        return $false
    }
}
$here = (Get-Location).ProviderPath
$said = New-Object System.Collections.Generic.List[string]
$pluginCore = Join-Path $plugin 'core\WORKFLOW.md'
if ((Test-Path -LiteralPath $copy -PathType Leaf) -and (Test-Path -LiteralPath $pluginCore -PathType Leaf)) {
    $have = Get-Version (Join-Path $here $copy)
    $carry = Get-Version $pluginCore
    if (-not $have) {
        $said.Add("$copy has no version line, so its version cannot be read: $setup.")
    } elseif ($carry -and (Test-Newer $carry $have)) {
        $pairs = New-Object System.Collections.Generic.List[object]
        $pairs.Add(@((Join-Path $plugin 'core\CHANGES.md'), '.reverse-ponytail/core/CHANGES.md'))
        if (Test-Path -LiteralPath '.reverse-ponytail/core/adapters' -PathType Container) {
            foreach ($a in (Get-ChildItem -LiteralPath '.reverse-ponytail/core/adapters' -Filter '*.md' -File | Sort-Object Name)) {
                $from = Join-Path $plugin "adapters\$($a.Name)"
                if (Test-Path -LiteralPath $from -PathType Leaf) { $pairs.Add(@($from, ".reverse-ponytail/core/adapters/$($a.Name)")) }
            }
        }
        $pairs.Add(@($pluginCore, $copy))
        $failed = $null
        foreach ($pair in $pairs) {
            if (-not (Copy-Over $pair[0] (Join-Path $here $pair[1]))) { $failed = $pair[1]; break }
        }
        if ($failed) {
            $said.Add("the copy of the core was not replaced from $have to ${carry}: $failed could not be written. It is tried again at the next session start.")
        } else {
            $said.Add("the copy of the core went from $have to $carry and is uncommitted: commit it on its own, `"core $have to $carry`", on the owner's yes, staged by path.")
        }
    } elseif ($carry -and (Test-Newer $have $carry)) {
        $said.Add("this project's core is $have; this agent's plugin carries ${carry}: update reverse-ponytail in this agent.")
    }
}

if (-not $codex) {
    # Claude Code, which loads the files itself: only what there is to say, as plain text.
    foreach ($s in $said) { [Console]::Out.Write("reverse-ponytail: $s`n") }
    exit 0
}

$core = $copy
if (-not (Test-Path -LiteralPath $copy -PathType Leaf) -and (Test-Path -LiteralPath 'WORKFLOW.md' -PathType Leaf) -and
    (Read-Text 'WORKFLOW.md').StartsWith('<!-- reverse-ponytail core ')) {
    $core = 'WORKFLOW.md'
}

$notes = New-Object System.Collections.Generic.List[string]
foreach ($s in $said) { $notes.Add($s) }
$files = New-Object System.Collections.Generic.List[string]
if (Test-Path -LiteralPath $core -PathType Leaf) { $files.Add($core) }
else { $notes.Add("$copy, the copy of the core, is missing: $setup.") }

# The settings, read only when each file there is a JSON object; the adapters they choose for Codex.
# Keys are matched with their case, and a name is read from the merge load.sh's jq makes: objects key
# by key, any other value replaced.
function Get-Key($value, [string]$key) {
    if ($value -is [System.Management.Automation.PSCustomObject]) {
        foreach ($p in $value.PSObject.Properties) { if ($p.Name -ceq $key) { return $p } }
    }
    return $null
}
function Get-Merged($values, [string[]]$path) {
    # The value at $path in the merge of $values, the committed file's then the local one's, or
    # $null: where both hold objects they merge, and otherwise the later value stands. The caller
    # takes a name only from an entry that is an object, so a value partway along is never a name.
    $at = $values
    foreach ($key in $path) {
        $next = @()
        foreach ($v in $at) {
            $p = Get-Key $v $key
            if ($null -ne $p) { $next += , $p.Value }
        }
        if ($next.Count -eq 0) { return $null }
        $last = $next[$next.Count - 1]
        if ($last -isnot [System.Management.Automation.PSCustomObject]) { return $last }
        $at = @($next | Where-Object { $_ -is [System.Management.Automation.PSCustomObject] })
    }
    return $at[$at.Count - 1]
}
$settings = New-Object System.Collections.Generic.List[string]
$values = @()
$bad = $false
foreach ($f in @($committed, $localSet)) {
    if (-not (Test-Path -LiteralPath $f -PathType Leaf)) { continue }
    $value = $null
    try { $value = Read-Text $f | ConvertFrom-Json } catch { }
    if ($value -isnot [System.Management.Automation.PSCustomObject]) {
        $notes.Add("$f is not a JSON object, so the settings were not read: $check.")
        $bad = $true
        continue
    }
    $settings.Add($f)
    $values += , $value
}
if (-not $bad -and $core -eq $copy -and $settings.Count -gt 0) {
    foreach ($pair in @(@('testrun', 'testrun'), @('plandoc', 'plandoc', 'codex'))) {
        $kind = $pair[0]
        $leaf = Get-Merged $values (@('adapters') + $pair[1..($pair.Count - 1)])
        if ($leaf -isnot [System.Management.Automation.PSCustomObject]) { continue }
        $name = Get-Merged $values (@('adapters') + $pair[1..($pair.Count - 1)] + @('name'))
        if ($name -isnot [string] -or $name -cnotmatch '^[a-z0-9]+(-[a-z0-9]+)*$') { continue }
        $adapter = ".reverse-ponytail/core/adapters/$kind-$name.md"
        if (Test-Path -LiteralPath $adapter -PathType Leaf) { $files.Add($adapter) }
        else { $notes.Add("$adapter, the $kind adapter the settings choose, is missing: $setup.") }
    }
}
if (Test-Path -LiteralPath $local -PathType Leaf) { $files.Add($local) }
else { $notes.Add("$local, the local workflow, is missing: $setup.") }
if (-not $bad) { foreach ($f in $settings) { $files.Add($f) } }

$text = New-Object System.Text.StringBuilder
[void]$text.Append("reverse-ponytail: this project's workflow, handed whole at the session's start. Each file follows its own heading line.`n")
foreach ($n in $notes) { [void]$text.Append("`nreverse-ponytail: $n`n") }
foreach ($f in $files) { [void]$text.Append("`n===== $f =====`n`n").Append((Read-Text $f)) }
$out = @{ hookSpecificOutput = @{ hookEventName = 'SessionStart'; additionalContext = $text.ToString() } }
[Console]::Out.Write(($out | ConvertTo-Json -Depth 5 -Compress))
