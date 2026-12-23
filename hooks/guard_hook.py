#!/usr/bin/env python3
"""Entry point of the idstack guard hook: runs `bin/idstack` with the arguments it was given.

When the CLI cannot be loaded (Python older than 3.11, a damaged checkout) a plain call would exit
with a traceback and the harness would run the command unchecked. This file then answers for the
CLI: it holds the command when the guard is in ask mode or its settings cannot be read, and stays
silent otherwise, so a plugin user who never enabled the guard is not prompted.

Standard library only, and only syntax that every Python 3 accepts.
"""

import json
import os
import stat
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = os.path.join(ROOT, "bin", "idstack")
MODES = ("off", "log", "ask")


def guard_mode():
    """The guard mode as `guard_config` in the CLI reads it, with `json` alone."""
    home = os.path.expanduser("~")
    base = os.environ.get("IDSTACK_CONFIG_DIR") or os.path.join(
        os.environ.get("XDG_CONFIG_HOME", os.path.join(home, ".config")), "idstack"
    )
    path = os.path.join(base, "guard.json")
    mode = "off"
    if os.path.isfile(path):
        try:
            with open(path) as fh:
                mode = json.load(fh).get("mode", "off")
        except Exception:
            mode = "ask"
    if mode not in MODES:
        mode = "ask"
    env = os.environ.get("IDSTACK_GUARD_MODE")
    if env:
        env = env if env in MODES else "ask"
        mode = max(mode, env, key=MODES.index)
    return mode


def bytecode_dir():
    """A directory for the CLI's bytecode, in the guard's state directory: whoever can write there can replace
    the guard, so it must belong to this user alone. None when it does not or cannot be made."""
    base = os.environ.get("IDSTACK_STATE_DIR") or os.path.join(
        os.environ.get("XDG_STATE_HOME", os.path.join(os.path.expanduser("~"), ".local/state")), "idstack"
    )
    path = os.path.abspath(os.path.join(base, "guard-pycache"))
    try:
        os.makedirs(base, 0o700, exist_ok=True)
        if not os.path.isdir(path):
            os.mkdir(path, 0o700)
        info = os.lstat(path)
    except OSError:
        return None
    private = stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and not info.st_mode & 0o077
    return path if private else None


def load_code(loader):
    """The CLI's code. Only this file is cached there; the standard library keeps its own caches, and nothing is
    written into the checkout."""
    before, cache = sys.pycache_prefix, bytecode_dir()
    if cache:
        sys.pycache_prefix = cache
    else:
        sys.dont_write_bytecode = True
    try:
        return loader.get_code("idstack_cli")
    finally:
        sys.pycache_prefix, sys.dont_write_bytecode = before, True


def hold(harness, error):
    msg = (
        "idstack guard could not start (%s: %s); the command was held. The operator can fix python3 "
        "(3.11 or later) and the idstack checkout, or turn the guard off." % (type(error).__name__, error)
    )
    if harness in ("claude", "codex"):
        decision = "ask" if harness == "claude" else "deny"
        out = {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": decision,
                "permissionDecisionReason": msg,
            }
        }
    else:
        out = {"decision": "deny", "reason": msg}
    print(json.dumps(out))


def harness_of(argv):
    for i, arg in enumerate(argv):
        if arg == "--harness" and i + 1 < len(argv):
            return argv[i + 1]
        if arg.startswith("--harness="):
            return arg.split("=", 1)[1]
    return "claude"


def main():
    argv = sys.argv[1:]
    if argv[:2] == ["guard", "hook"] and guard_mode() == "off":
        return 0  # the default: answer without loading the CLI
    try:
        from importlib.machinery import SourceFileLoader
        from importlib.util import module_from_spec, spec_from_loader

        loader = SourceFileLoader("idstack_cli", CLI)
        cli = module_from_spec(spec_from_loader("idstack_cli", loader))
        exec(load_code(loader), cli.__dict__)
    except Exception as error:
        if guard_mode() == "ask":
            hold(harness_of(argv), error)
        return 0
    sys.argv = [CLI] + argv
    return cli.main()


if __name__ == "__main__":
    sys.exit(main())
