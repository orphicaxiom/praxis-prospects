#!/usr/bin/env bash
#
# Mac setup for praxis-prospects.
#
# Handles the "/Volumes/Jim's Extra/" apostrophe issue by symlinking
# the project under ~/projects/ before doing anything else.
#
# Usage:
#     ./scripts/setup-mac.sh
#
# Requires: Python 3.11+, git.

set -euo pipefail

REAL_PATH="/Volumes/Jim's Extra/Projects/praxis-prospects"
SYMLINK_PATH="$HOME/projects/praxis-prospects"

# 1. Symlink to escape the apostrophe path
mkdir -p "$HOME/projects"
if [ ! -L "$SYMLINK_PATH" ]; then
    if [ -d "$REAL_PATH" ]; then
        ln -s "$REAL_PATH" "$SYMLINK_PATH"
        echo "✓ Symlinked $SYMLINK_PATH -> $REAL_PATH"
    else
        echo "⚠  Real path not found: $REAL_PATH"
        echo "   Edit REAL_PATH at the top of this script to match where you put the repo."
        exit 1
    fi
fi

cd "$SYMLINK_PATH"

# 2. Set up venv
if [ ! -d ".venv" ]; then
    python3 -m venv .venv
    echo "✓ Created .venv"
fi
source .venv/bin/activate

# 3. Install
pip install --upgrade pip
pip install -e ".[dev]"

# 4. Run tests against the sample vault to confirm install
PRAXIS_VAULT_PATH="$SYMLINK_PATH/examples/sample_vault" pytest -q

echo ""
echo "──────────────────────────────────────────────────────────────"
echo "✓ praxis-prospects installed and tested."
echo ""
echo "Next steps:"
echo ""
echo "1. Point at your real Obsidian vault. Edit your shell profile:"
echo "     export PRAXIS_VAULT_PATH=~/Path/To/Your/Vault"
echo "     export PRAXIS_PROSPECTS_SUBDIR=Prospects   # adjust if different"
echo ""
echo "2. Wire into Claude Desktop. Edit:"
echo "     ~/Library/Application Support/Claude/claude_desktop_config.json"
echo ""
echo "   Add to mcpServers:"
echo '     "praxis-prospects": {'
echo "       \"command\": \"$SYMLINK_PATH/.venv/bin/praxis-prospects\","
echo "       \"env\": {"
echo "         \"PRAXIS_VAULT_PATH\": \"/path/to/your/vault\""
echo "       }"
echo "     }"
echo ""
echo "3. Restart Claude Desktop. Five tools will appear."
echo "──────────────────────────────────────────────────────────────"
