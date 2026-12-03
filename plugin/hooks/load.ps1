# reverse-ponytail's loading hook (#24, part 6), the PowerShell side, for Windows PowerShell 5.1 and
# later; load.sh is the same hook in bash, and its comment says what the hook hands and when.

$ErrorActionPreference = 'Stop'
function Get-Folder([string]$path) {
    # The folder a path names, compared as Windows compares paths: slashes either way, no trailing
    # one, any case.
    try { return [System.IO.Path]::GetFullPath($path).TrimEnd('\', '/') } catch { return $null }
}
if (-not $env:PLUGIN_ROOT -or -not $env:CLAUDE_PLUGIN_ROOT) { exit 0 }
$folder = Get-Folder $env:PLUGIN_ROOT
if (-not $folder -or -not [string]::Equals($folder, (Get-Folder $env:CLAUDE_PLUGIN_ROOT), [StringComparison]::OrdinalIgnoreCase)) { exit 0 }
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
$setup = 'run reverse-ponytail''s setup ($reverse-ponytail:setup)'
$check = "run python3 `"$($env:PLUGIN_ROOT)/bin/check-settings`" in the project"

$core = $copy
if (-not (Test-Path -LiteralPath $copy -PathType Leaf) -and (Test-Path -LiteralPath 'WORKFLOW.md' -PathType Leaf) -and
    (Read-Text 'WORKFLOW.md').StartsWith('<!-- reverse-ponytail core ')) {
    $core = 'WORKFLOW.md'
}

$notes = New-Object System.Collections.Generic.List[string]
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
