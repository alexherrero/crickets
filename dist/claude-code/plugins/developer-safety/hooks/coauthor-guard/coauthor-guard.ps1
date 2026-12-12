# coauthor-guard — prepare-commit-msg hook (Windows / pwsh).
# Mirrors coauthor-guard.sh: deterministically strips every `Co-Authored-By: …`
# trailer that names an AI agent (vendor email domain, a `[bot]` identity, or
# an agent product name in the name part — see coauthor-guard.sh for the full
# rule). A human co-author's trailer is left alone. Regex/string-match only,
# never LLM-judged. $domainRe and $nameRe are kept byte-identical to
# coauthor-guard.sh's DOMAIN_RE and NAME_RE (a test pins them).
#
# The machine-wide install (install-global.sh / install-global.ps1) runs the
# .sh twin through Git for Windows' bundled bash; this twin is for wiring the
# guard into a single repo from pwsh. See hook.md § Installing.
#
# Git calls a prepare-commit-msg hook with: $1 = path to the commit-msg file,
# $2 = commit source, $3 = commit SHA1 (amend only). Only the first is needed.

$ErrorActionPreference = 'Stop'
# CRICKETS_HOOKS=off: an unattended model call (`agy -p`) runs none of crickets' hooks.
if ($env:CRICKETS_HOOKS -eq 'off') { exit 0 }

$msgFile = $args[0]
if (-not $msgFile -or -not (Test-Path -LiteralPath $msgFile -PathType Leaf)) {
    exit 0
}

$keyRe = '^co-authored-by[ \t]*:'
$domainRe = '@([a-z0-9-]+[.])*(anthropic[.]com|openai[.]com|cursor[.]com|aider[.]chat|ampcode[.]com|all-hands[.]dev)([^a-z0-9.-]|$)'
$nameRe = '[^a-z0-9](gemini|copilot|codex|chatgpt|antigravity|aider|openhands|cursor ?agent|claude (opus|sonnet|haiku|fable|code|instant))([^a-z0-9]|$)|[^a-z0-9]gpt-[0-9]'

$lines = @(Get-Content -LiteralPath $msgFile)
$filtered = @($lines | Where-Object {
    $line = $_.ToLowerInvariant()
    if ($line -notmatch $keyRe) { return $true }
    $value = $line -replace $keyRe, ''
    # The name: what precedes "<", or, with no brackets, the words that are not
    # an email. A trailer with no name is judged by its email's local part.
    $lt = $value.IndexOf('<')
    if ($lt -ge 0) {
        $name = $value.Substring(0, $lt)
        $email = ($value.Substring($lt + 1) -split '>')[0]
    } else {
        $words = @($value -split '[ \t]+' | Where-Object { $_ })
        $email = @($words | Where-Object { $_.Contains('@') })[0]
        $name = (@($words | Where-Object { -not $_.Contains('@') }) -join ' ')
    }
    if ($name -notmatch '[^ \t]') { $name = ("$email" -split '@')[0] }
    -not ($value -match $domainRe -or (' ' + $name) -match $nameRe -or $value.Contains('[bot]'))
})
# Leave the file untouched when nothing named an agent.
if ($filtered.Count -ne $lines.Count) {
    Set-Content -LiteralPath $msgFile -Value $filtered
}
exit 0
