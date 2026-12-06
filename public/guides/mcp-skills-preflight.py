#!/usr/bin/env python3
"""Will this Claude Code session load skills from MCP servers?

Checks the conditions Claude Code's MCP docs list for "Skills over MCP"
(read on 2026-12-06): CLI version, feature-flag fetching, the connection,
apiKeyHelper, the managed `disableDirectMcpSkills` key, CI and the model.
Run it where the session runs: your shell, the CI step, the dev container.
It prints variable names and file paths, never a value. Standard library only.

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

def truthy(name):
    v = os.environ.get(name)
    return v is not None and v.strip().lower() in {"1", "true", "yes", "on"}

def load(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None

# 1. CLI version
exe = shutil.which("claude")
if not exe:
    add("BLOCK", "claude not on PATH here")
else:
    out = subprocess.run([exe, "--version"], capture_output=True, text=True).stdout
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", out)
    ver = tuple(int(x) for x in m.groups()) if m else None
    if not ver:
        add("CHECK", "could not read the claude version")
    elif ver < MIN:
        add("BLOCK", "claude %s < 2.1.331: MCP skills need 2.1.331 or later" % ".".join(map(str, ver)))
    else:
        add("OK", "claude %s" % ".".join(map(str, ver)))

# 2. Feature-flag fetching (MCP skills are flag-gated)
flags_off = [n for n in ("DISABLE_TELEMETRY", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC")
             if os.environ.get(n)]  # any non-empty value, even 0 or false
flags_off += [n for n in ("DO_NOT_TRACK", "CLAUDE_CODE_DISABLE_FEATURE_FLAGS") if truthy(n)]
if flags_off:
    add("BLOCK", "feature-flag fetching is off because of: " + ", ".join(flags_off))

# 3. The connection
providers = [n for n in ("CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY",
                         "CLAUDE_CODE_USE_MANTLE", "CLAUDE_CODE_USE_ANTHROPIC_AWS",
                         "CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD") if truthy(n)]
if providers:
    add("BLOCK", "cloud provider connection: " + ", ".join(providers))
for n in ("ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN"):
    if os.environ.get(n):
        add("BLOCK", n + " is set (custom endpoint or token: not supported for MCP skills)")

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
model = os.environ.get("ANTHROPIC_MODEL")
for f in settings_files:
    data = load(f)
    if not isinstance(data, dict):
        continue
    if data.get("apiKeyHelper"):
        add("BLOCK", "apiKeyHelper is set in %s" % f)
    if data.get("model") and not os.environ.get("ANTHROPIC_MODEL"):
        model = data["model"]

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
if os.environ.get("GITHUB_ACTIONS") or os.environ.get("CI"):
    add("BLOCK", "CI environment: claude -p, GitHub Actions and the Agent SDK don't load MCP skills")

# 6. Model
if model:
    if re.search(r"opus-4-[0-7]\b|sonnet-4|haiku-4|claude-3", str(model)):
        add("BLOCK", "model %s: MCP skills need Fable, Opus 4.8, Sonnet 5, Haiku 5.5 or later" % model)
    else:
        add("OK", "model setting: %s" % model)

for level, msg in found:
    print("%-5s %s" % (level, msg))
blocks = sum(1 for level, _ in found if level == "BLOCK")
print("\n%d blocker(s). Inside Claude Code, /status (Features row) and /mcp (Protocol row) confirm the rest." % blocks)
sys.exit(1 if blocks else 0)
