<!-- mode: explanation -->
# Privacy

The Privacy plugin keeps personal information out of your git history. Real email addresses, home-folder paths, API keys and phone numbers end up in commits more often than you'd think, and once they're in a shared history they're hard to get back out. The plugin stops them in three places, gentlest first.

## How it works

1. **While writing.** A rule has the agent use safe stand-ins from the start: an `example.com` address, `$HOME` instead of your home folder, a placeholder instead of a real key, a `555-01xx` phone number.
2. **Before you commit.** `pii-scrubber` scans the change, lists each finding with its file and line, and offers a fix for each one. It runs again until nothing is left.
3. **Before you push.** A git hook runs the same scan on every push and blocks it if anything got through.

The first two exist so the hook never has to fire.

`pii-scrubber` can also review a change for privacy mistakes in the code itself, such as a personal field written to a log or sent to a third party, when you ask it to.

## Turning on the push check

The plugin can't add a git hook to your repo for you. On Claude Code, run this once in each repo:

```bash
cp "$(ls -d ~/.claude/plugins/cache/crickets/privacy/*/ | sort -V | tail -1)templates/hooks/pre-push" .git/hooks/pre-push
chmod +x .git/hooks/pre-push
```

On Antigravity the hook is at `~/.gemini/config/plugins/privacy/templates/hooks/pre-push`. The hook finds the installed scanner each time it runs, so updates don't break it. Until you add it, steps 1 and 2 still work, and nothing blocks a push.

## When not to use it

- You already run a secret scanner you trust, and don't want a second one.
- Your project uses different stand-ins, and the rule would fight them.
- The work never leaves your machine.

## Reference

| Part | What it does |
|---|---|
| `pii-patterns` rule | Has the agent write safe stand-ins instead of real details. |
| `pii-scrubber` skill | Scans a change, lists findings, and fixes them until it's clean. On request, reviews a change for privacy mistakes. |

## See also

- [Privacy](Plugins#privacy) in the plugin list.
- [Compatibility](Compatibility): what runs on each host.
