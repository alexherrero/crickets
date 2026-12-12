# push-guard — ask before a Bash `git push` that deletes, forces, mirrors or prunes.
# Mirrors push-guard.sh for Windows / pwsh hosts: exit at once when the event has
# no "push", otherwise hand it to push_guard.py beside this script, which prints
# an `ask` decision or nothing. Graceful-skip: never blocks when Python or the
# helper is missing. See hook.md in this directory for full documentation.

$ErrorActionPreference = 'Continue'
# CRICKETS_HOOKS=off: an unattended model call (`agy -p`) runs none of crickets' hooks.
if ($env:CRICKETS_HOOKS -eq 'off') { exit 0 }

$helper = Join-Path $PSScriptRoot 'push_guard.py'
if (-not (Test-Path -LiteralPath $helper -PathType Leaf)) { exit 0 }

$payload = [Console]::In.ReadToEnd()
if ($payload -notmatch 'push') { exit 0 }

$python = $null
foreach ($cmd in @('python3', 'python')) {
    $resolved = Get-Command $cmd -ErrorAction SilentlyContinue
    if ($resolved) { $python = $resolved.Source; break }
}
if (-not $python) { exit 0 }

$payload | & $python $helper
exit 0
