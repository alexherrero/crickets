# answer-check.ps1 — Windows twin of the bash hook: holds an answer to the writing
# rules (see hook.md). All of it is in scripts/answer_check.py.
$ErrorActionPreference = 'Continue'
# CRICKETS_HOOKS=off: an unattended model call runs none of crickets' hooks.
if ($env:CRICKETS_HOOKS -eq 'off') { exit 0 }

if (-not (Get-Command python3 -ErrorAction SilentlyContinue)) { exit 0 }
$root = $env:CLAUDE_PLUGIN_ROOT
if (-not $root) { $root = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) '../..' }
$script = Join-Path $root 'scripts/answer_check.py'
if (-not (Test-Path -LiteralPath $script -PathType Leaf)) { exit 0 }
[Console]::In.ReadToEnd() | & python3 $script
exit 0
