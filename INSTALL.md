# Install, update, and recovery

## Contents

- [Requirements](#requirements)
- [Install with the script](#install-with-the-script)
- [What the script does on each harness](#what-the-script-does-on-each-harness)
- [pstack model files](#pstack-model-files)
- [Install by hand](#install-by-hand)
- [Check, update, and channels](#check-update-and-channels)
- [Uninstall](#uninstall)
- [Recovery](#recovery)
- [JSON output](#json-output)
- [Environment and exit codes](#environment-and-exit-codes)

## Requirements

- `bash` 4.4 or later, `git`, and Python 3.11 or later (standard library only). The script exits 3
  on an older bash or Python. macOS ships bash 3.2: install a newer one and run the script with it.
- At least one harness: Claude Code 2.1.275 or later, Codex CLI with `codex plugin`, or OpenCode.
- Network access to GitHub.

## Install with the script

```sh
git clone -b main https://github.com/iuliandita/idstack.git
cd idstack
./install.sh --check
./install.sh
```

| Option | Effect |
| --- | --- |
| `--harness LIST` | `claude`, `codex`, `opencode`, comma-separated. Default: every harness whose CLI is on PATH. |
| `--check` | Report what is installed and what is missing. Changes nothing. |
| `--dry-run` | Print the commands an install would run. Changes nothing. |
| `--source SRC` | Install idstack from `owner/repo`, a git URL, or a local checkout. A checkout is written as a path (`/abs`, `./rel`, `../rel`, or `.`); a path that is not a directory is a usage error. Default: `iuliandita/idstack`. |
| `--ref REF` | Branch or tag for a remote source: `main` (stable, the default), `develop` (nightly), or a tag such as `v1.0.0`. An existing clone is moved to it; a marketplace that already exists keeps the ref it was added with. |
| `--force` | Back up and replace skill folders that share a name with a pstack skill, and pstack model files idstack did not write. |
| `--no-models` | Leave pstack's per-role model files alone. |
| `--uninstall` | Remove idstack and the model files it wrote. pstack stays. With `--harness`, pieces another harness still uses stay too. |

Running the script twice is safe. Each step checks the current state first and skips what is
already done. `--check`, `--dry-run`, and `--uninstall` are separate modes: passing more than one
is a usage error.

## What the script does on each harness

**Claude Code.**

1. Adds the `cursor/plugins` marketplace if it is missing.
2. Installs `pstack@cursor-plugins` if it is missing.
3. Adds this repo as the `idstack` marketplace (or refreshes it) and installs or updates
   `idstack@idstack`.
4. Confirms with `claude plugin list --json` that both plugins are installed and enabled.

idstack declares pstack as a dependency, and its marketplace allows the cross-marketplace
dependency on `cursor-plugins`. Claude Code still needs the `cursor-plugins` marketplace added
before the install, which is why step 1 exists.

**Codex and OpenCode: pstack.** Upstream pstack ships no Codex or OpenCode packaging, so the
script uses the [backnotprop/pstack](https://github.com/backnotprop/pstack) mirror, pinned to the
commit in `PSTACK_MIRROR_REF` at the top of `install.sh`.

1. Fetches that commit with git and lists its skill folders.
2. Stops if any of those names already exists in `~/.agents/skills` and was not installed by this
   script. Rerun with `--force` to back the existing folders up and replace them.
3. Copies the skills into a staging folder inside `~/.agents/skills`, which both Codex and OpenCode
   read, then renames each one into place.
4. Records the skill names in `~/.agents/skills/.pstack-install.json` before the first rename and
   adds the commit after the last. A manifest without a commit means the copy did not finish:
   `--check` reports it as `incomplete` and the next run redoes it.

If `~/.agents/skills/poteto-mode` already exists and there is no manifest, the script leaves it
alone and reports it as installed outside the script. A manifest that lists anything other than a
plain folder name stops the run before a folder is deleted.

For pstack skills it manages, the installer translates `disable-model-invocation: true` into
`agents/openai.yaml` when that file is missing, including on reinstall at the same pin. Codex
omits these skills from its initial prompt list. You can still invoke them by name, such as
`$poteto-mode`. Uninstall removes the generated metadata once neither Codex nor OpenCode
uses the idstack install. The pstack skills stay available.

**Codex: idstack.** Adds this repo as the `idstack` marketplace and runs
`codex plugin add idstack@idstack`. Codex plugins cannot ship subagents, so the script links
`harness/codex/agents/*.toml` into `~/.codex/agents` and records them in
`~/.codex/agents/.idstack-install.json`.

**OpenCode: idstack.** OpenCode has no plugin marketplace for skills. The script clones idstack to
`~/.local/share/idstack/src` (or uses the local checkout given with `--source`) and links each
folder under `skills/` into `~/.config/opencode/skills`. It writes the list of links to
`~/.config/opencode/skills/.idstack-install.json`. It never replaces a folder that is not one of its
links. It links the subagents in `harness/opencode/agents` into `~/.config/opencode/agents` the
same way. If your `opencode.json` denies skills by default (`"permission": {"skill": {"*": "deny"}}`),
add allow rules for idstack's skills and pstack's; `idstack doctor` lists the ones still blocked.

**Every harness: the CLI.** The script links `~/.local/bin/idstack` to `bin/idstack` in the clone
(the `--source` checkout, or `~/.local/share/idstack/src`). Claude Code also puts the plugin's own
`bin/` on the Bash PATH. The CLI needs Python 3.11 or later and nothing else.

**The guard is not installed.** It is opt-in: run `/idstack:setup`, or by hand:

```sh
idstack guard enable --mode ask            # or --mode log; Claude Code picks this up through the plugin hook
idstack guard install --harness codex      # then trust the hook with /hooks in Codex
idstack guard install --harness opencode   # adds the plugin to ~/.config/opencode/opencode.json; restart OpenCode
idstack guard test kubectl delete pod x    # prints the match, runs nothing
```

On Codex the plugin loads the guard hook itself, from `hooks/codex.json` (named in
`.codex-plugin/plugin.json`); `/hooks` lists it as "idstack guard" under the plugin. Trust it there
after installing and again after each plugin update. With the plugin installed and enabled,
`guard install --harness codex` writes nothing to `$CODEX_HOME/hooks.json` and removes an entry an
earlier run left there, so one guard hook runs, not two. Without the plugin it adds the entry as
before. `guard uninstall --harness codex` removes only that entry; turn the plugin's hook off in
`/hooks`.

Both install commands back up the file they edit, and `guard uninstall --harness <codex|opencode>`
removes only idstack's entry. A config written as `opencode.jsonc` is left alone: add
`{"package": "<clone>/harness/opencode/guard"}` to its `plugins` list by hand.

Codex and OpenCode cannot ask, so in `ask` mode they block a matching command, and the message names
the directory the hook saw. After you approve it, run
`idstack guard allow-once --cwd <that directory> '<command>'` in your own terminal, quoting the exact
text the agent used, and let the agent rerun it. `--cwd` defaults to the current directory. The
approval covers that text in that directory once: any difference, even in spaces, or another
directory needs a new one. `guard test` and `guard allow-once` without a command exit 2.

**What the guard holds.** It reads a command the way a shell does: quotes, comments, redirections,
heredocs, command substitutions, and commands behind a launcher (`xargs`, `eval`, `find -exec`,
`uv run`, `ssh`, `bash -c`, and so on). It also holds what it cannot read:

- text it cannot parse, when that text names a tool the rules cover;
- commands nested more than four levels deep, and `-c` with no command;
- a shell or `ssh` fed by a pipe or here-string, when the text names a tool the rules cover, also
  when the shell is told to read standard input (`-`, `/dev/stdin`);
- a command that runs something its own words do not show, when the command line names a tool the
  rules cover: `xargs` and `parallel` (unless they launch a command that only reads data, such as
  `grep` or `wc`), `find -exec` and `fd -x`, `env -S`, `sed` with anything but a plain print, delete,
  or substitute script, `awk` with `system`, `getline`, or a `|` outside a string, and `tar`, `rsync`,
  `sort`, `man`, `rg`, `scp`, `wget`, or `bat` given an option that runs a command. The guard does not
  rebuild what they will run. An argument of a command that only reads data, such as a `grep` pattern,
  does not count as naming a tool, so `grep -rn kubectl docs | awk -F: '{print $1}'` passes.
  `idstack` itself does not count as a named tool here, so a path such as `bin/idstack` does not hold
  a `sed` or `awk` call;
- `xargs` with a tool the rules cover, unless its own words hold a verb known to run nothing from the
  input: `xargs kubectl describe` passes, `xargs kubectl delete` matches a rule, `xargs kubectl` and
  `xargs kubectl rollout` are held because the verb comes from the input, and `xargs docker exec` is held
  because the command does. `xargs sh -c '...'` is read like any other shell text, and is
  held when that text uses its arguments, a variable, or the `-I` placeholder;
- a shell call whose payload carries no command;
- a tool that needs no verb, such as `ansible-playbook`, behind any command the guard does not know.
  `ansible` there needs a module, argument, or inventory flag after it, so `./install.sh ansible docker`
  passes. `curl ... | bash -s -- ansible` is still held, because the shell reads its commands from input
  the guard cannot see and the line names a tool.

A comment is read as well, so one that spells out a state-mutating command is held.

**What the rules cover.** [src/guard/patterns.toml](src/guard/patterns.toml) is the list. It holds
destructive or hard-to-reverse actions, not routine changes: Terraform and OpenTofu (now also `refresh`,
`test`, and `init -migrate-state`), Kubernetes (`delete`, `replace`, `scale`, `drain`, `taint`), Helm
(`uninstall`, `delete`, `repo remove`), ArgoCD and Flux deletes, Ansible runs without `--check`,
Velero, Proxmox, and libvirt. `kubectl exec`, `apply`, `annotate`, `rollout restart`, `helm upgrade`,
`argocd app sync`, and the forge merge and rerun commands (`gh pr merge`, `glab mr merge`) are not held;
leave those to the harness permission flow and to per-environment guards. The guard also holds:

- `aws`, `gcloud`, and `az`: deletes and stops, IAM grants and policy writes, security-group and
  firewall opens, deploys, remote commands (`ssm send-command`, `compute ssh`, `vm run-command`),
  and public-access flags such as `--publicly-accessible`;
- `pulumi`, `helmfile`, `eksctl`, `gsutil`, `vault` delete and revoke, and `docker compose down -v`;
- on a remote host only (behind `ssh`): `rm`, `kill`, `dd`, `mkfs`, `service` start and stop,
  `zfs` and `zpool destroy`, `lvremove`, `docker rm`, package removal, and `systemctl` and reboot
  as before. `rm` passes without `-r` when every file is written out below `/tmp/` or `/var/tmp/`, with no
  `..`, glob, or variable. `rsync --delete` is held when its target is a remote host;
- commands that delete a whole database: `dropdb`, `mysqladmin drop`, `DROP DATABASE` or `DROP SCHEMA` given
  to `psql`, `mysql`, or `mariadb` (as an argument, a heredoc, or through `echo`), `prisma migrate reset`, and
  `prisma db push --force-reset`, also in a container, a pod, or through `npx` and similar. They pass when the
  database is on this machine (no host, `localhost`, a socket, a local container), or when its name has a part
  such as `test`, `tmp`, `scratch`, `sandbox`, `ci`, or `e2e` (`shop_test`). Prisma usually takes the address
  from a file the guard does not read, so it is held unless `DATABASE_URL` is on the line or the command names
  `.env.test`. These are held on a trusted host too;
- a shell command that can write to the guard's own files: it redirects into `guard.json`,
  `guard-allow.*`, or `guard.log`, or names one of them or the directory that holds them in a command
  other than a plain reader such as `cat`, `jq`, or `grep`. Other files in that directory, such as
  `models.json`, are not protected. Code passed to an interpreter counts when it names a guard file,
  or names the directory together with a call that can change it.

**Trusted hosts.** The remote-only rules above (`rm`, `kill`, `service`, `systemctl`, `docker rm`, package
removal, `zfs`, reboot, `rsync --delete`) are noise on a box you run yourself. List it and they stop holding:

```sh
idstack guard trust devbox buildbox       # adds to trusted_hosts in guard.json; untrust removes
```

A remote-only hit is dropped only when every hop it ran behind is listed (`ssh prod ssh devbox rm x` is still held),
or, for `rsync --delete`, when the remote target is listed. Hosts match by name, case-insensitively, after
`user@` and `:port` are dropped; there are no globs. Rules for infra tools (`terraform`, `kubectl`, `ansible`,
cloud CLIs) stay held behind a trusted host, and so does `systemctl -H`, which names no hop. Only the
operator can edit the list: an agent running `guard trust` or touching `guard.json` is held.
`guard status` shows it. The match is on the name you type, so an `ssh` alias that your own `~/.ssh/config`
points at another machine is not seen. An option that redirects the call (`-o HostName=`, `ProxyCommand`,
`ProxyJump`, `RemoteCommand`, `-J`, `-F`, `-W`, or an `rsync -e` that is not plain `ssh`) makes the hop unknown,
so the command is held.

A heredoc is skipped only when nothing after it can run it (`cat` to a file, `gh ... --body-file -`),
so a commit message or PR body that mentions a destructive command passes. A quoted string that is
data, such as a `grep` pattern, passes too.

The plugin hooks for Claude Code and Codex and the OpenCode plugin start `hooks/guard_hook.py`,
which runs the CLI, or exits at once while the mode is `off`. If the CLI cannot be loaded (Python
older than 3.11, a damaged checkout), it holds every shell command while the mode is `ask` or
`guard.json` cannot be read, and does nothing otherwise. The entry `guard install --harness codex` writes to `$CODEX_HOME/hooks.json` starts the
same file. An entry written by an earlier version calls the CLI directly and has no such fallback:
run `guard uninstall --harness codex` and install again to replace it.

The guard creates its state directory with mode `0700` and its log with `0600`, because the log keeps
the first 500 characters of each held command. The hook keeps the CLI's bytecode there too, in
`guard-pycache`, and uses that directory only when it belongs to you and nobody else can open it. Nothing is
written into the plugin folder.

Limits:

- The tests check what the classifier and the hook answer, not that a harness blocks on that answer.
  Codex and OpenCode live behavior is unverified.
- `allow-once` binds the command text and the directory. It cannot bind a plan file: a plan that
  changed after the approval still applies under the same command.
- `ansible-playbook --check` and `ansible --check` count as safe, although a play can set
  `check_mode: false` on a task and change hosts during a check run.
- Aliases, scripts, variables, and code passed to an interpreter (`python3 -c`, `awk`) are not read,
  except for the guard's own files. A script on standard input is not read even then, so a Python
  heredoc that writes `guard.json` passes. So does code that builds the path to a guard file.
- When a variable or a `for` list holds a path to the guard's files or directories, every command on the line
  must be a plain reader: `d=~/.config/idstack; cp "$d/models.json" /tmp/` is held.
- The `/tmp/` and `/var/tmp/` exception for a remote `rm` goes by the path as written. The guard cannot see
  the remote host, so a symlinked directory below `/tmp/` can lead the `rm` to a file elsewhere.
- For database resets, a local address is taken as a local database, so a tunnel on `localhost` or a
  `PGHOST` set outside the command passes. SQL files (`psql -f`), `DROP TABLE`, `TRUNCATE`, MongoDB, Redis, SQLite,
  and framework tasks such as `rails db:drop` or `artisan migrate:fresh` are not held.
- Plain `git push` is not held, to any branch or with `--force`. Protect branches on the forge.
- The hooks match the shell tool only (`Bash`). A file-edit tool call is not a shell command, so
  the guard does not see an agent that edits `guard.json` or `guard-allow.json` that way. The rule
  for the guard's own files reads names as written: a glob in the directory's own name, a `cd` into
  it, or an action on a parent directory hides them.
- Cloud rules name the common grant, network, deploy, and remote-command verbs, not every write a
  provider CLI can make. `pulumi`, `helmfile`, `eksctl`, and `gsutil` verbs were taken from their
  documentation, the others from the installed CLI's help.
- With `--jev on`, each ambiguous command the rules did not match is sent to the judge endpoint
  with secret values masked, together with the working directory.

## pstack model files

pstack picks a model and effort for each subagent role from a settings file. Without one it uses
its own defaults, which run judgment roles on Opus at `xhigh` and code roles on the session model.
The script writes the file for each selected harness from
[config/pstack-models.json](config/pstack-models.json):

| File | Read by |
| --- | --- |
| `~/.claude/rules/pstack-models.md` | Claude Code, loaded into every session; written for `claude` |
| `~/.agents/pstack-models.md` | Codex and OpenCode, read when pstack picks a model; written for `codex` or `opencode` |

Both files carry the same table, so every harness reads the same choices. Each role names a model
on each provider and resolves to the best one this machine can reach, whether you run one, two, or
all three harnesses:

```text
bug-fix: gpt-6.2-sol high via codex else claude-opus-5-6 high via claudeAgent else opencode-go/deepseek-v4.1-flash high via opencode
hardest tasks: gpt-6.2-sol high via codex or claude-opus-5-6 high via claudeAgent else opencode-go/deepseek-v4.1-flash high via opencode
```

A provider is reachable when it is the harness you are in, when T3 Code's `delegate_task` offers it,
or when its CLI is on PATH (`codex exec`, `claude -p`, `opencode run`, or `agy -p`, read-only unless
the role edits files; the exact commands come from the `t3` section of the JSON). `antigravity` is a
provider only: the shipped roles do not use it, so name it in your own models (below) with
`gemini-4-hydrogen medium via antigravity`; the effort is part of the `agy` model id. The role takes the first
reachable option, one `else` group at a time. Within an `or` group the option on your own harness
wins, so "hardest tasks" runs Sol in Codex and Opus in Claude Code. A role with nothing reachable
runs on the session's own model.

A Codex session calling `claude -p` or `opencode run` needs network access in its sandbox; the
default `workspace-write` sandbox blocks it, so those options count as unreachable there unless you
allow network access.

The shipped table, by what you have installed:

| Role group | All three | Claude Code only | Codex only | OpenCode only |
| --- | --- | --- | --- | --- |
| Routine code, swarm workers | Terra | Sonnet | Terra | DeepSeek Flash |
| Bug fixes, performance | Sol | Opus | Sol | DeepSeek Flash |
| Exploration (`how`, `why` investigators) | DeepSeek Flash | Haiku | Luna | DeepSeek Flash |
| Judgment and prose | Opus | Opus | Sol | DeepSeek Flash |
| Hardest tasks, synthesizers | your harness's (Opus or Sol; Sol from OpenCode) | Opus | Sol | DeepSeek Flash |
| Review panels (arena, architect, interrogate) | Opus plus Sol | Opus plus Sonnet | Terra plus Sol | DeepSeek Flash |

With two of the three, each role takes the first of its options you have. To see what each role
runs on your machine:

```sh
python3 scripts/pstack_models.py --resolve claude   # or codex, opencode: the harness you work in
```

### Your own models

The shipped choices are one opinionated default. Put yours in `~/.config/idstack/models.json`
(`$IDSTACK_CONFIG_DIR/models.json`), with the same shape as
[config/pstack-models.json](config/pstack-models.json) and only the keys you change. Objects merge
key by key, so one role is enough:

```json
{
  "roles": {
    "hardest tasks": "claude-opus-5-6 high via claudeAgent else gpt-6.2-sol high via codex",
    "swarm workers": "opencode-go/deepseek-v4.1-flash high via opencode else claude-sonnet-5-6 medium via claudeAgent"
  }
}
```

Then rerun `./install.sh` (or `python3 scripts/pstack_models.py`). The file lives outside the clone,
so updates keep it, and it goes through the same checks as the defaults; a misspelled top-level key
fails instead of being ignored. `python3 scripts/pstack_models.py --show` prints the merged result.
An override file from 0.4.0, with separate `claude` and `agents` sections, is rejected with a note
to move its roles into one `roles` object.

Effort starts at `medium` and goes to `high` only for hard roles; fast mode and the priority tier
are off. Before writing, the script checks every role is present and every option parses. It checks
Claude models against the list in the JSON, Codex models and efforts against
`codex debug models` (only when Codex is signed in; signed out it lists an older bundled catalog),
OpenCode models against `opencode models`, Antigravity models and efforts against `agy models`, and DeepSeek Flash efforts against the list in the JSON. A CLI that is missing or signed out is skipped with a warning.

Each file carries a `managed by idstack` line. The script replaces only files with that line. If
you ran `/setup-pstack` yourself, it leaves your file alone and says so; `--check` counts such a
file as fine. `--force` backs it up to `.idstack-backups/` next to the file and replaces it. Delete
the marker line to keep your own edits, or set overrides as above and rerun `./install.sh`. To run
the step on its own:

```sh
python3 scripts/pstack_models.py --check
python3 scripts/pstack_models.py --target claude
```

## Install by hand

Claude Code:

```text
/plugin marketplace add cursor/plugins
/plugin marketplace add iuliandita/idstack#main
/plugin install idstack@idstack
```

Codex:

```sh
npx skills add https://github.com/backnotprop/pstack/tree/<commit> -g -a codex --skill '*' -y
codex plugin marketplace add iuliandita/idstack --ref main
codex plugin add idstack@idstack
```

Use the commit from `PSTACK_MIRROR_REF` in `install.sh`. The `skills` CLI does not check for name
collisions the way the script does. Then link each `harness/codex/agents/*.toml` file from a clone
of this repo into `~/.codex/agents` (or `$CODEX_HOME/agents`).

OpenCode: install pstack the same way with `-a opencode`, then link the folders under this repo's
`skills/` into `~/.config/opencode/skills` and each `harness/opencode/agents/*.md` file into
`~/.config/opencode/agents`.

Every harness: link `bin/idstack` from the clone into a directory on your PATH, for example
`ln -s "$PWD/bin/idstack" ~/.local/bin/idstack`.

## Check, update, and channels

- `./install.sh --check` exits 0 when everything is installed and 1 when something is missing. It
  also reports a link whose target is gone, an agent or skill in the source that is not linked yet,
  a pstack skill folder that was deleted, and a CLI link that is not idstack's.
- `--source` given again with another value moves the clone in `~/.local/share/idstack/src` to it. A
  harness marketplace is not moved: the script warns and names the command that removes it.
- `git pull` in your clone, then `./install.sh`, updates idstack on every harness. The pstack mirror
  is reinstalled when the pinned commit changes.
- Claude Code leaves auto-update off for third-party marketplaces. Turn it on in `/plugin`, on the
  marketplaces tab, or update by hand with `claude plugin update idstack@idstack`.
- Channels: `main` is stable and gets each tagged release (`v1.0.0` and later); `develop` is the
  nightly and gets every merge. The script and the commands above use `main`. For the nightly, run
  the script with `--ref develop`, or add the marketplace as `iuliandita/idstack#develop` (Claude
  Code) or with `--ref develop` (Codex). Pin a release the same way with its tag, such as `v1.0.0`.
  Prereleases before 1.0 (`v0.x.y`) were tagged from `develop`.

## Uninstall

```sh
./install.sh --uninstall
```

This removes idstack, its subagent links, the CLI link, the Codex and OpenCode guard hooks if it
installed them, and the model files it wrote, and leaves pstack in place. Guard settings in
`~/.config/idstack` and logs in `~/.local/state/idstack` stay; delete them by hand if you want.

With `--harness`, only that harness is removed. The CLI link stays while any other harness still
has idstack, and `~/.agents/pstack-models.md` stays while Codex or OpenCode does. A harness whose
CLI is not on PATH still loses its links and model file; the script warns that the plugin itself
was not touched and prints the command that removes it.

If a guard hook cannot be
removed (for example it sits in an `opencode.jsonc`, which the CLI does not edit), the script says
so, keeps the CLI link the hook calls, removes the rest, and exits 1. Remove the entry by hand and
run it again. To remove pstack too:

- Claude Code: `claude plugin uninstall pstack@cursor-plugins`.
- Codex and OpenCode: delete the folders listed in `~/.agents/skills/.pstack-install.json`, then
  the file itself.

## Recovery

- **A collision stopped the install.** The error lists the names. Rename or move your own skills,
  or rerun with `--force`, which moves them to `~/.agents/.idstack-backups/<timestamp>/` first.
- **Restore a backup.** Move the folder from `~/.agents/.idstack-backups/<timestamp>/` back into
  `~/.agents/skills/`. Delete the pstack folder of the same name first.
- **Claude Code says the pstack dependency was not found.** Add the marketplace with
  `/plugin marketplace add cursor/plugins` and install again.
- **A partial install.** Run `./install.sh --check` to see what is missing, then `./install.sh` again.
  A pstack copy that was interrupted shows as `incomplete` and is redone from the start.
- **A step failed.** The failed command is in `errors` and on stderr, and the exit code is 1.

## JSON output

`install.sh` and every `idstack` subcommand accept `--json`. The command prints exactly one JSON
object to stdout and nothing else there; human output goes to stderr. Exit codes are the same as
without `--json`. Every object has `ok` (true when the exit code is 0) and `errors` (a list of
strings, empty when `ok` is true), plus the keys below. The one exception is `install.sh` on a bash
older than 4.4, which prints only `ok`, `errors`, and `exit_code`.

| Command | Keys besides `ok` and `errors` |
| --- | --- |
| `install.sh` (every mode) | `warnings` (list of strings), `mode` (`install`, `dry-run`, `check`, `uninstall`), `dry_run`, `exit_code`, `source`, `harnesses` (list), `components` (with `--check`: objects with `name`, `state`, `detail`, the model files included), `commands` (with `--dry-run`: the commands that would run, and a one-line description of each step the script takes itself) |
| `idstack check` | none |
| `idstack build` | `check`, and `stale` (with `--check`) or `wrote` and `removed` (otherwise): lists of generated files |
| `idstack doctor` | `checks`: objects with `name`, `status` (`ok`, `warn`, `fail`, `skip`), `detail` |
| `idstack plan-summary` | `counts`, `changes`, `destructive`, `stateful`, `iam`, `network`, `out_of_scope`, `errored`, and `predicate` (`pass`, `reasons`, `scope`) with `--scope GLOB --predicate`; `errors` holds the failed reasons |
| `idstack judge BATTERY ITEMS` | `used`, `battery`, `model`, `results` (objects with `id`, `outcome`, `answers`, `error`) |
| `idstack judge BATTERY --eval` | `battery`, `report` (per split), `pass` |
| `idstack judge BATTERY --example` | `battery`, `item_key`, `questions`, `items` |
| `idstack judge` without `TYPESAFE_API_KEY` | `used` (false), `reason`; exits 4 |
| `idstack guard test` | `match`, `hits`, `source` |
| `idstack guard enable`, `disable` | `mode`, `jev` |
| `idstack guard status` | `config` (with `trusted_hosts`), `recent` |
| `idstack guard trust`, `untrust` | `trusted_hosts` |
| `idstack guard allow-once` | `allowed`, `ttl`, `cwd` |
| `idstack guard install`, `uninstall` | `harness`, `path`, `uninstall`, `changed`, `dry_run` and `config` (with `--dry-run`), `plugin_hook` (Codex: the plugin's hook file, or null) |

`idstack guard hook` is the harness hook protocol. It reads and writes the harness's own JSON; it
accepts `--json` but still answers in that protocol, not the CLI JSON format. A usage error (an unknown
option or battery) also prints `{"ok": false, "errors": [...]}` with `--json` and exits 2.

## Environment and exit codes

| Variable | Default | Used for |
| --- | --- | --- |
| `CLAUDE_CONFIG_DIR` | `~/.claude` | Read by the `claude` CLI. |
| `CODEX_HOME` | `~/.codex` | Read by the `codex` CLI. The script links Codex subagents into `$CODEX_HOME/agents`. |
| `AGENTS_SKILLS_DIR` | `~/.agents/skills` | Where pstack goes for Codex and OpenCode. |
| `OPENCODE_SKILLS_DIR` | `~/.config/opencode/skills` | Where idstack skills are linked for OpenCode. |
| `IDSTACK_CACHE_DIR` | `~/.local/share/idstack` | The idstack clone OpenCode links and the CLI link point into. |
| `IDSTACK_BIN_DIR` | `~/.local/bin` | Where the `idstack` CLI is linked. |
| `OPENCODE_AGENTS_DIR` | `~/.config/opencode/agents` | Where idstack subagents are linked for OpenCode. |
| `IDSTACK_CONFIG_DIR` | `$XDG_CONFIG_HOME/idstack` (`~/.config/idstack`) | Where `models.json`, your model overrides, is read from. |
| `XDG_CONFIG_HOME` | `~/.config` | Base of the OpenCode skills and agents defaults. |
| `XDG_DATA_HOME` | `~/.local/share` | Base of the `IDSTACK_CACHE_DIR` default. |

The CLI itself reads:

| Variable | Default | Used for |
| --- | --- | --- |
| `IDSTACK_CONFIG_DIR` | `$XDG_CONFIG_HOME/idstack` (`~/.config/idstack`) | Guard settings and `models.json`. |
| `IDSTACK_STATE_DIR` | `$XDG_STATE_HOME/idstack` (`~/.local/state/idstack`) | Guard log and allow-once tokens. |
| `IDSTACK_GUARD_MODE` | unset | `log` or `ask`: raises the guard mode above the config file's. It never lowers it, and an unknown value means `ask`. |
| `TYPESAFE_API_KEY` | unset | Jev. Without it, `idstack judge` exits 4 and playbooks use their deterministic checks; a failed call exits 3. |
| `IDSTACK_JEV_URL` | `https://api.typesafe.ai/v1/systemone` | The Jev endpoint. It must be https, and redirects are not followed. |

Pointing all of the installer's variables at a temporary directory gives an isolated install that
touches nothing else, which is how CI tests the script. An empty variable counts as unset.

`install.sh` exits with:

| Exit code | Meaning |
| --- | --- |
| 0 | Done, or (with `--check`) everything is installed. |
| 1 | A step failed, or (with `--check`) something is missing. |
| 2 | Usage error. |
| 3 | A required tool is missing or too old. |

The `idstack` CLI exits with:

| Exit code | Meaning |
| --- | --- |
| 0 | Done. |
| 1 | Failed, or a check found a problem. |
| 2 | Usage error. |
| 3 | `idstack judge` only: a Jev call failed. The items it failed for are unsettled. |
| 4 | `idstack judge` only: `TYPESAFE_API_KEY` is not set, so nothing was sent. |
