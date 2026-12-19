---
name: linxira-config
description: "Configure Linxira OS from the command line: system status, power, SSH, firewall, mirrors, diagnostics, GPU, runtime, environment, and software stacks. Use when the user asks to inspect or change system settings, or when a crash/debug task needs host configuration context."
skill_class: system
load_policy: on-demand
risk_tags: [system, privilege]
---

# Linxira config (linxira-config)

`linxira-config` is the single system configuration CLI on Linxira OS. The
machine-readable capability list is authoritative:

```bash
linxira-config capabilities            # JSON manifest
linxira-config capabilities --path     # manifest path
```

Installed copy: `/usr/share/linxira/agent/capabilities.json`.
This skill: `/usr/share/linxira/agent/skills/linxira-config/SKILL.md`.

## Rules

1. **Read before writing.** Prefer `status`, `info`, `power status`,
   `ssh status`, `security status`, `net diag`, `gpu info`, `runtime status`,
   `stack list`, `catalog ...`.
2. **Mutating commands need an explicit user decision.** The manifest marks
   them with `"mutating": true` and `"privilege": "root"`. Ask the user first,
   state exactly what will change, then run it in a terminal where the user can
   authenticate. Never capture, echo, or store the sudo password.
3. **Do not invent flags.** Use only the argv in the manifest or the documented
   syntax from `linxira-config <command> --help`.
4. **One change at a time.** Run the command, read its output, then continue.
   Do not chain unrelated mutating commands.
5. **On failure**, collect the command output and `journalctl` lines relevant to
   the service. Do not retry a destructive command blindly.
6. **JSON first** when a command supports `--json`; parse it instead of scraping
   human text.
7. **Opening a workspace or agent is explicit user-triggered.** Never launch
   `linxira-config agent open ...` on your own initiative; the user asks for
   it. Never assume root: Zeta and the agent run as the user with normal
   permissions. The `system` workspace is for user-approved system inspection
   and changes; the `debug` workspace belongs to `linxira-crash-watch`.

## Common read-only examples

```bash
linxira-config status
linxira-config info
linxira-config power status
linxira-config ssh status
linxira-config security status
linxira-config net diag
linxira-config gpu info
linxira-config runtime status
linxira-config stack list
linxira-config workspace-guard status --json
```

## Privileged examples (ask first)

```bash
sudo linxira-config ssh on
sudo linxira-config ssh harden
sudo linxira-config ssh password on --yes
sudo linxira-config ssh off
sudo linxira-config security ufw on
sudo linxira-config security ufw allow 22
```

`ssh harden` refuses without a valid `authorized_keys` entry. It changes the
managed `10-linxira.conf`, validates with `sshd -t`, and reloads sshd. Keep an
existing session open until a new key-only login succeeds.

## Agent workspaces

Two fixed workspaces live under `$HOME/Linxira`:

- `system` — `$HOME/Linxira/system`, owned by `linxira-config-hub`. Inspect
  and change system settings only with explicit user approval. Root operations
  are authenticated by the user in a terminal; never store or echo passwords.
  Do not touch files outside the workspace unless the user asks.
- `debug` — `$HOME/Linxira/debug`, owned by `linxira-crash-watch`. Used to
  repair system/crash issues. `linxira-config` only reports its path and
  delegates `agent open debug` to `linxira-crash open`.

```bash
linxira-config agent status            # human-readable workspace state
linxira-config agent status --json     # {"workspaces":{"system":...,"debug":...}}
linxira-config agent open system       # open system workspace in zetacode
linxira-config agent open system --dry-run
linxira-config agent open debug        # delegates to linxira-crash open
```

Opening a workspace or agent is an explicit user-triggered action; never do it
on your own. `--dry-run` prints the launch argv without requiring `zetacode`.
The system workspace prompt instructs the agent to read facts first, use
`/usr/share/linxira/agent/skills/linxira-config/SKILL.md` and
`linxira-config capabilities --json`, explain its plan and get explicit user
consent before changes, and avoid files outside the workspace unless asked.
Zeta runs as the user with normal permissions; do not assume it is sandboxed.

## Scope boundaries

- `linxira-config` does not own package installation; use
  `linxira-component-manager` / `linxira-config stack`.
- It does not install or remove GPU drivers directly; `gpu` reports and routes.
- It does not change bootloader or partition layout.
