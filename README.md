# praxis-prospects

An MCP server that exposes an Obsidian prospect catalog as queryable, structured tools for Claude (Desktop, Code, or any MCP client). Built for [Local Praxis](https://localpraxis.com), a custom-software practice for small businesses.

The server reads markdown notes with YAML frontmatter from a vault directory and lets agents ask questions like:

- *"Which cart operators are paying for both Checkfront and a separate funnel builder?"*
- *"Show me high-priority leads with a pre-written sales hook ready to use."*
- *"What does the actionable pipeline look like right now?"*

Built with [FastMCP](https://github.com/modelcontextprotocol/python-sdk) and [python-frontmatter](https://python-frontmatter.readthedocs.io/). Obsidian doesn't need to be running.

## Why this exists

Prospect research lives in Obsidian: notes with structured frontmatter (industry vertical, detected SaaS platform, sales stage, priority) plus body text containing pre-written sales hooks for the highest-intent prospects.

Without a domain-aware MCP server, agents working on outreach have two bad options:

1. Read the entire vault every time and figure out what's relevant.
2. Use the generic Obsidian MCP server, which exposes file operations but no domain understanding. No concept of "what's actionable right now," no enforcement of "do not contact this person."

This server treats the vault as a CRM with a domain model. Agents call `list_prospects(category="golf-cart-rental", priority="high", has_sales_hook=True)` and get exactly what they need. Notes marked `do-not-contact` are excluded by default. Past clients and off-limits prospects can't accidentally end up in an outreach batch.

## Tools

| Tool | What it does |
|---|---|
| `list_prospects` | Filter the catalog by category, platform, booking platform, stage, priority, website presence, sales-hook presence. |
| `get_prospect` | Return one full note: frontmatter, body, and a structured extraction of the sales hook section if present. |
| `update_prospect_status` | Update stage and/or priority for a prospect; appends a timestamped activity log entry to the body. Refuses to modify do-not-contact notes. |
| `search_prospects` | Full-text search across note bodies; returns matches with surrounding context. |
| `catalog_stats` | Aggregate stats for situational awareness: counts by category, platform, stage, plus cross-cuts like "actionable now" and "double-stacked SaaS". |

## Schema

Each prospect note has frontmatter like:

```yaml
---
name: Example Carts
category: golf-cart-rental
website: https://example-carts.example
platform: GoHighLevel / LeadConnector funnel   # the SITE BUILDER
platform_status: confirmed                      # confirmed | none | dns-failed
booking_platform: Checkfront                    # the BOOKING SaaS, separate from platform
platform_scan: 2026-04-13
address: ...
owner: ...
phone: ...
stage: lead                                     # lead | contacted | replied | qualified | dead | do-not-contact
priority: high                                  # high | medium | low | unknown | dead | off-limits
relationship: indirect-past-work                # optional
established: 2014
tags: [prospect, golf-carts]
---
```

The distinction between `platform` (Wix, GoDaddy, WordPress) and `booking_platform` (Checkfront, FareHarbor, Hospitable) is load-bearing. Much of the pitch depends on detecting prospects paying for both a CMS and a booking widget that overlap in functionality.

The body of each note may contain a `## Sales hook` section like:

```markdown
## Sales hook

**Pitch:** Double-stacked SaaS. They're paying for a GoHighLevel funnel
(around $97/mo) AND Checkfront (around $69/mo), which is roughly $166/mo
in overlapping tools.

**Evidence:**
- `<link rel="preconnect" href="https://backend.leadconnectorhq.com">`
- 13 Checkfront references including `host: "example-carts.checkfront.com"`

**Opener:** "Hey, stopped by example-carts.example and noticed y'all are
running both HighLevel and Checkfront. That's two subscriptions doing one job."
```

`get_prospect` extracts this into a structured `sales_hook` field so the agent uses the pre-written pitch instead of generating a worse one.

## Installation

Requires Python 3.11+.

```bash
git clone https://github.com/orphicaxiom/praxis-prospects.git
cd praxis-prospects
pip install -e .
```

Or with `uv`:

```bash
uv pip install -e .
```

## Configuration

Set environment variables pointing at your Obsidian vault:

```bash
export PRAXIS_VAULT_PATH=~/Documents/Obsidian/MyVault
export PRAXIS_PROSPECTS_SUBDIR=Prospects   # default: "Prospects"
```

### Claude Desktop

Add to `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS):

```json
{
  "mcpServers": {
    "praxis-prospects": {
      "command": "praxis-prospects",
      "env": {
        "PRAXIS_VAULT_PATH": "/Users/you/Documents/Obsidian/MyVault",
        "PRAXIS_PROSPECTS_SUBDIR": "Prospects"
      }
    }
  }
}
```

### Claude Code

Add to your project's `.mcp.json`:

```json
{
  "mcpServers": {
    "praxis-prospects": {
      "command": "praxis-prospects",
      "env": {
        "PRAXIS_VAULT_PATH": "/Users/you/Documents/Obsidian/MyVault"
      }
    }
  }
}
```

Restart your MCP client. The server will appear with five available tools.

## Example session

With Claude Code:

> **Me:** Who should I call today?
>
> **Claude:** *[calls catalog_stats]* You have 3 actionable prospects (high priority + pre-written sales hook). The biggest cluster is the double-stacked-SaaS pattern. *[calls list_prospects with priority="high", has_sales_hook=True]* Top three by intent:
>
> 1. **Example Carts** paying GoHighLevel + Checkfront (around $166/mo overlap). Opener already written.
> 2. **Sample Cart Hire** running Wix Premium with form-to-email bookings. Opener written.
> 3. **Test Carts Inc** on WordPress + Elementor + FareHarbor. Lower-priority lead but a hook is ready.
>
> Want me to pull the full sales hook for any of them?

## Why a custom MCP server instead of the generic Obsidian one?

The [generic Obsidian MCP server](https://github.com/MarkusPfundstein/mcp-obsidian) exposes file operations: read this note, write that one, search this directory. That's the right primitive for a notes app. But for running a sales pipeline, the agent needs:

- **Domain filters:** "high-priority cart operators with double-stacked SaaS" is a single query, not a recursive grep.
- **Safety guarantees:** the agent must not be able to pull do-not-contact prospects into an outreach batch by accident.
- **Structured extraction:** the sales hook in each note has a known shape (Pitch / Evidence / Opener) that should round-trip as structured data, not raw markdown.
- **Aggregate awareness:** `catalog_stats` exists so the orchestrator can decide what's worth working on without 200 file reads.

This is the difference between giving an agent a filesystem and giving it a CRM. Both are valid; for this use case, the CRM-shaped interface is the right abstraction.

## Project structure

```
praxis-prospects/
├── src/praxis_prospects/
│   ├── __init__.py
│   └── server.py              # all five tools + helpers
├── examples/
│   └── sample_vault/          # synthetic prospect notes for tests and demo
│       └── Prospects/
│           ├── Example Carts.md
│           ├── Sample Cart Hire.md
│           └── ...
├── tests/
│   └── test_server.py         # tool-level tests against the sample vault
├── pyproject.toml
└── README.md
```

## Running the example vault

```bash
export PRAXIS_VAULT_PATH=$(pwd)/examples/sample_vault
python -c "from praxis_prospects.server import catalog_stats; import json; print(json.dumps(catalog_stats(), indent=2))"
```

## License

MIT.

## Author

Built by [Jim Johnson](https://localpraxis.com), Local Praxis. Previously at Apple, Meta, GoDaddy, and a medical device manufacturer building ISO 13485-compliant software.
