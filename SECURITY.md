# Security Policy

## Supported versions

Only the latest release gets security fixes. Run `redflag update` to get it.

| Version          | Supported          |
| ---------------- | ------------------ |
| latest (0.4.x)   | :white_check_mark: |
| older            | :x:                |

## What counts as a vulnerability

claude-redflag is a safety net, not a sandbox: it highlights risky commands and asks for a confirmation, but it does not stop a determined attacker. Still, please report anything that defeats what it promises, for example:

- a critical command that runs without the forced confirmation in interactive mode;
- a secret that shows up unmasked in a hook message or on screen;
- the installer or uninstaller changing parts of `settings.json` that are not its own hooks;
- terminal escape sequences that the hook or the PTY overlay lets through.

A risky command that no rule catches is a missing rule rather than a vulnerability: open a regular issue or a pull request with a test case.

## Reporting a vulnerability

Do not open a public issue. Report it privately through GitHub instead: on the repository, go to **Security** → **Report a vulnerability**.

Include the claude-redflag version (`VERSION` in `redflag.py`), your Claude Code version, and the steps or command to reproduce it.

You should get a first answer within a week. If the report is accepted, the fix goes into a new release and the advisory is published with it, crediting you unless you prefer otherwise. If it is declined, you will get an explanation.
