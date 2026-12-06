#!/usr/bin/env python3
"""Will this Claude Code session load skills from MCP servers?

Checks the conditions Claude Code's MCP docs list for "Skills over MCP"
(read on 2026-12-06): CLI version, feature-flag fetching, the connection,
apiKeyHelper, the managed `disableDirectMcpSkills` key, CI and the model.
Variables count when they are in the shell or in the `env` block of a
settings file (user, project, local or this machine's managed files): an
organization that turns telemetry off through managed `env` also turns off
feature-flag fetching, and with it MCP skills.
Run it where the session runs: your shell, the CI step, the dev container.
It prints variable names, file paths, the CLI version and the model name,
never a token, a URL or any other value. Standard library only.

Exit 0: nothing found that blocks MCP skills. Exit 1: at least one BLOCK.
It cannot see MDM profiles, server-managed settings or your plan and sign-in:
`/status` inside Claude Code shows those.
"""
import json, os, re, shutil, subprocess, sys
from pathlib import Path

MIN = (2, 1, 331)
found = []  # (level, message)

def add(level, msg):
    found.append((level, msg))

def is_truthy(v):
    return str(v).strip().lower() in {"1", "true", "yes", "on"}

def is_set(v):
    return str(v) != ""

def load(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None

# Settings files, lowest precedence first, so the managed ones win.
home = Path.home()
if sys.platform == "darwin":
    managed_dir = Path("/Library/Application Support/ClaudeCode")
elif os.name == "nt":
    managed_dir = Path(r"C:\Program Files\ClaudeCode")
else:
    managed_dir = Path("/etc/claude-code")
managed_files = [managed_dir / "managed-settings.json"] + sorted((managed_dir / "managed-settings.d").glob("*.json"))
settings_files = [home / ".claude/settings.json", Path(".claude/settings.json"),
                  Path(".claude/settings.local.json")] + managed_files
settings = [(f, d) for f, d in ((f, load(f)) for f in settings_files) if isinstance(d, dict)]
env_blocks = [(f, d["env"]) for f, d in settings if isinstance(d.get("env"), dict)]

def where_set(name, test):
    """Labels for where `name` is set with a value that passes `test`: the shell, or a settings env block."""
    out = []
    if name in os.environ and test(os.environ[name]):
        out.append(name)
    for f, env in env_blocks:
        if name in env and env[name] is not None and test(env[name]):
            out.append("%s (env block in %s)" % (name, f))
    return out

# 1. CLI version
exe = shutil.which("claude")
if not exe:
    add("BLOCK", "claude not on PATH here")
else:
    try:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.TimeoutExpired):
        out = ""
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", out)
    ver = tuple(int(x) for x in m.groups()) if m else None
    if not ver:
        add("CHECK", "could not read the claude version")
    elif ver < MIN:
        add("BLOCK", "claude %s < 2.1.331: MCP skills need 2.1.331 or later" % ".".join(map(str, ver)))
    else:
        add("OK", "claude %s" % ".".join(map(str, ver)))

# 2. Feature-flag fetching (MCP skills are flag-gated).
# DISABLE_TELEMETRY and CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC: any non-empty value, even 0 or false.
# DISABLE_GROWTHBOOK is the older name of CLAUDE_CODE_DISABLE_FEATURE_FLAGS.
flags_off = []
for n in ("DISABLE_TELEMETRY", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"):
    flags_off += where_set(n, is_set)
for n in ("DO_NOT_TRACK", "CLAUDE_CODE_DISABLE_FEATURE_FLAGS", "DISABLE_GROWTHBOOK"):
    flags_off += where_set(n, is_truthy)
if flags_off:
    add("BLOCK", "feature-flag fetching is off because of: " + ", ".join(flags_off))

# 3. The connection
providers = []
for n in ("CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY",
          "CLAUDE_CODE_USE_MANTLE", "CLAUDE_CODE_USE_ANTHROPIC_AWS",
          "CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD"):
    providers += where_set(n, is_truthy)
if providers:
    add("BLOCK", "cloud provider connection: " + ", ".join(providers))
for n in ("ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN"):
    for label in where_set(n, is_set):
        add("BLOCK", label + " is set (custom endpoint or token: not supported for MCP skills)")

for f, data in settings:
    if data.get("apiKeyHelper"):
        add("BLOCK", "apiKeyHelper is set in %s" % f)

# ANTHROPIC_MODEL (shell, then settings env blocks) beats the `model` key; later files win.
model = os.environ.get("ANTHROPIC_MODEL")
for f, env in ([] if model else env_blocks):
    model = env.get("ANTHROPIC_MODEL") or model
for f, data in ([] if model else settings):
    model = data.get("model") or model

# 4. Managed disableDirectMcpSkills (servers other than claude.ai connectors)
vals = {}
for f in managed_files:
    data = load(f)
    if isinstance(data, dict) and "disableDirectMcpSkills" in data:
        vals[str(f)] = data["disableDirectMcpSkills"]
if any(v is True for v in vals.values()):
    add("BLOCK", "disableDirectMcpSkills is true in " + ", ".join(k for k, v in vals.items() if v is True))
elif vals:
    add("OK", "disableDirectMcpSkills is false in this machine's managed file (a higher admin source still wins)")
else:
    add("CHECK", "disableDirectMcpSkills not set in %s: on Team/Enterprise with /login, skills from "
                 "servers you add stay off unless an admin source sets false" % managed_dir)

# 5. Where the session runs
ci = os.environ.get("CI", "").strip().lower()
if os.environ.get("GITHUB_ACTIONS") or ci not in {"", "0", "false", "no", "off"}:
    add("BLOCK", "CI environment: claude -p, GitHub Actions and the Agent SDK don't load MCP skills")

# 6. Model: Fable, Opus 4.8, Sonnet 5, Haiku 5.5 or later.
# Blocks Opus 4.0-4.7 (claude-opus-4, claude-opus-4-20250514, claude-opus-4-7), Sonnet 4.x, Haiku 4.x and Claude 3.
OLD_MODEL = re.compile(r"opus-4(?:-[0-7](?!\d)|-\d{8}|(?![-\d]))|sonnet-4|haiku-4|claude-3")
if model:
    if OLD_MODEL.search(str(model)):
        add("BLOCK", "model %s: MCP skills need Fable, Opus 4.8, Sonnet 5, Haiku 5.5 or later" % model)
    else:
        add("OK", "model setting: %s" % model)

for level, msg in found:
    print("%-5s %s" % (level, msg))
blocks = sum(1 for level, _ in found if level == "BLOCK")
print("\n%d blocker(s). Inside Claude Code, /status (Features row) and /mcp (Protocol row) confirm the rest." % blocks)
sys.exit(1 if blocks else 0)
