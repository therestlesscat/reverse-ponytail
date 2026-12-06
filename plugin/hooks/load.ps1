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
    # Path.Combine keeps a rooted path whole, as git gives one for a worktree or a core.hooksPath.
    [System.IO.File]::ReadAllText([System.IO.Path]::Combine((Get-Location).ProviderPath, $path), $utf8)
}

$cwd = $null
$hookInput = $null
try { $hookInput = [Console]::In.ReadToEnd() | ConvertFrom-Json; $cwd = $hookInput.cwd } catch { }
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
# The settings check as Codex runs it on Windows (#17), for the note only Codex is given.
$check = "run powershell -NoProfile -ExecutionPolicy Bypass -File `"$($env:PLUGIN_ROOT)/hooks/run.ps1`" check-settings in the project"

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
            # The changelog's text between the two versions, as load.sh takes it.
            $log = New-Object System.Text.StringBuilder
            try {
                $on = $false
                foreach ($line in (Read-Text '.reverse-ponytail/core/CHANGES.md') -split "`n") {
                    if ($line -cmatch '^## (\S+)') { if ($Matches[1] -ceq $have) { break }; $on = $true }
                    if ($on) { [void]$log.Append($line.TrimEnd("`r")).Append("`n") }
                }
            } catch { }
            $logText = $log.ToString().TrimEnd("`n")
            if ($logText) {
                if ($utf8.GetByteCount($logText) -gt 6000) {
                    $logText = $utf8.GetString($utf8.GetBytes($logText), 0, 6000) + "`n[cut here: the whole is in .reverse-ponytail/core/CHANGES.md]"
                }
                $said.Add("the changes from $have to $carry, from the copy's CHANGES.md:`n$logText")
            }
            # As load.sh says: only a session started with its prompt still holds the old copy.
            if (-not $codex) { $said.Add("if the core in your context is still $have, it was read before the replacement: before any other work, ask the owner for a /clear, so this session reads core $carry.") }
        }
    } elseif ($carry -and (Test-Newer $have $carry)) {
        $said.Add("this project's core is $have; this agent's plugin carries ${carry}: update reverse-ponytail in this agent.")
    }
}

# The note (#26, part 2), as load.sh makes it, from what PowerShell can see: files, git's hooks'
# marker lines, the session's folder and the hook's input.
$gates = 'ask'
if (Test-Path -LiteralPath $committed -PathType Leaf) {
    # Read from settings.json only, and `rule-only` only in those words, as #25's guards.gates reads it.
    try {
        $value = Read-Text $committed | ConvertFrom-Json
        if ($value -is [System.Management.Automation.PSCustomObject]) {
            foreach ($p in $value.PSObject.Properties) {
                if ($p.Name -ceq 'gates' -and $p.Value -is [string] -and $p.Value -ceq 'rule-only') { $gates = 'rule-only' }
            }
        }
    } catch { }
}
$gaps = New-Object System.Collections.Generic.List[string]
$rootCore = (-not (Test-Path -LiteralPath $copy -PathType Leaf)) -and (Test-Path -LiteralPath 'WORKFLOW.md' -PathType Leaf) -and
    (Read-Text 'WORKFLOW.md').StartsWith('<!-- reverse-ponytail core ')
if (-not $codex -and -not (Test-Path -LiteralPath $copy -PathType Leaf) -and -not $rootCore) {
    $gaps.Add("$copy, the copy of the core, is missing, so this session runs without the core: $setup.")
}
$guarded = $true
if ($codex) { $guardFiles = @('.codex/rules/reverse-ponytail.rules') } else { $guardFiles = @('.claude/settings.json', '.claude/settings.local.json') }
foreach ($f in $guardFiles) {
    if (Test-Path -LiteralPath $f -PathType Leaf) { continue }
    $gaps.Add("$f, a guard file, is missing: $setup.")
    $guarded = $false
}
if (-not $guarded) { $gaps.Add("whether the guard files hold every rule the settings call for is what ``reverse-ponytail-guards check`` says; this note does not run it.") }
$hooks = $null
try { $hooks = (& git rev-parse --git-path hooks 2>$null); if ($LASTEXITCODE) { $hooks = $null } } catch { }
$hooked = [bool]$hooks
function Test-Marker([string]$path) {
    # Line 2 is the marker setup writes, with its version after it.
    try { return [bool](@((Read-Text $path) -split "`n")[1] -cmatch '^# reverse-ponytail git hook( |\r?$)') } catch { return $false }
}
if ($hooks) {
    foreach ($h in @('commit-msg', 'pre-push')) {
        if ($h -eq 'commit-msg') { $what = 'an attribution line' } else { $what = 'a forced push or an attribution line in a pushed commit' }
        $path = Join-Path $hooks $h
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
            $gaps.Add("git's $h hook is missing from ${hooks}: git no longer refuses $what until it is put back: $setup.")
        } elseif (-not (Test-Marker $path)) {
            $gaps.Add("git's $h hook in $hooks is another program's: git no longer refuses $what until it is put back: $setup.")
        } else { continue }
        $hooked = $false
    }
}
if (-not $codex -and (Get-Folder $cwd) -and -not [string]::Equals((Get-Folder $cwd), (Get-Folder $here), [StringComparison]::OrdinalIgnoreCase)) {
    $gaps.Add("this session started below the project's top folder, so only .claude/settings.local.json's rules load in it, not .claude/settings.json's (on Windows neither: start sessions in the top folder).")
}
$off = $false
if ($codex -and $hookInput) {
    $mode = $null
    try { $mode = $hookInput.permission_mode } catch { }
    if ($mode -ceq 'bypassPermissions' -or $mode -ceq 'dontAsk') {
        $off = $true
        $gaps.Add("approvals were off at this session's start (permission_mode $mode): a prompt line refuses a commit, a push or a write to GitHub instead of asking, so the owner runs it.")
    }
}
if ($gates -eq 'ask' -and $guarded -and $off) {
    $guards = "reverse-ponytail guards: a commit, a push or a write to GitHub is refused by the rules files' prompt lines, as approvals are off (gates: ask)"
} elseif ($gates -eq 'ask' -and $guarded) {
    $guards = 'reverse-ponytail guards: a commit, a push or a write to GitHub waits at your permission prompt for the owner (gates: ask)'
    if ($codex) { $guards += ", unless approvals go to Codex's reviewer agent, which then answers the gate" }
} elseif ($gates -eq 'ask') {
    # The ask rules live in the guard files: with one missing, nothing asks.
    $guards = "reverse-ponytail guards: a commit, a push or a write to GitHub rests on the core's rules, as a guard file is missing (gates: ask)"
} else {
    $guards = "reverse-ponytail guards: a commit, a push or a write to GitHub rests on the core's rules (gates: rule-only)"
}
if ($guarded) { $guards += '; forbidden commands are refused' }
if ($hooked) { $guards += "; git's commit-msg and pre-push hooks are in place" }
$guards += '.'

if (-not $codex) {
    # Claude Code, which loads the files itself: the note alone, as plain text.
    [Console]::Out.Write("$guards`n")
    foreach ($s in @($gaps) + @($said)) { [Console]::Out.Write("reverse-ponytail: $s`n") }
    exit 0
}

$core = $copy
if (-not (Test-Path -LiteralPath $copy -PathType Leaf) -and (Test-Path -LiteralPath 'WORKFLOW.md' -PathType Leaf) -and
    (Read-Text 'WORKFLOW.md').StartsWith('<!-- reverse-ponytail core ')) {
    $core = 'WORKFLOW.md'
}

$notes = New-Object System.Collections.Generic.List[string]
foreach ($s in @($gaps) + @($said)) { $notes.Add($s) }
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
[void]$text.Append("`n$guards`n")
foreach ($n in $notes) { [void]$text.Append("`nreverse-ponytail: $n`n") }
foreach ($f in $files) { [void]$text.Append("`n===== $f =====`n`n").Append((Read-Text $f)) }
$out = @{ hookSpecificOutput = @{ hookEventName = 'SessionStart'; additionalContext = $text.ToString() } }
[Console]::Out.Write(($out | ConvertTo-Json -Depth 5 -Compress))
