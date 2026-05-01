"""
praxis-prospects: MCP server exposing an Obsidian prospect catalog.

Reads markdown notes with YAML frontmatter from a vault directory and
exposes them to MCP clients (Claude Desktop, Claude Code, etc.) as
structured, queryable data without requiring Obsidian to be running.

Schema notes
------------
Each prospect note has frontmatter like:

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
    email: ...
    stage: lead                                     # lead | dead | do-not-contact
    priority: high                                  # high | medium | low | unknown | dead | off-limits
    relationship: indirect-past-work                # optional, e.g. for past clients
    established: 2014
    source: synthetic-fixture
    captured: 2026-04-13
    tags: [prospect, golf-carts]

The body of each note may contain a `## Sales hook` section with `**Pitch:**`,
`**Evidence:**`, and `**Opener:**` subsections. We surface these as structured
fields so agents can retrieve the human-written pitch instead of generating one.

Hub notes are filtered out by either filename prefix `_` or frontmatter
`type: category-hub`.

Safety
------
The tool layer hard-filters out any note with `stage: do-not-contact` from
listing results unless the caller explicitly asks for them by passing
`include_do_not_contact=True`. This makes it impossible for an outreach
agent to accidentally pull in past clients or off-limits prospects.
"""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import frontmatter
from mcp.server.fastmcp import FastMCP

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

VAULT_PATH = Path(os.environ.get("PRAXIS_VAULT_PATH", "")).expanduser()
PROSPECTS_SUBDIR = os.environ.get("PRAXIS_PROSPECTS_SUBDIR", "Prospects")

if not VAULT_PATH or not VAULT_PATH.exists():
    print(
        f"[praxis-prospects] WARNING: PRAXIS_VAULT_PATH not set or does "
        f"not exist: {VAULT_PATH!r}. Set the env var to your Obsidian vault."
    )

PROSPECTS_DIR = VAULT_PATH / PROSPECTS_SUBDIR if VAULT_PATH else None

VALID_STAGES: set[str] = {"lead", "contacted", "replied", "qualified", "dead", "do-not-contact"}
VALID_PRIORITIES: set[str] = {"high", "medium", "low", "unknown", "dead", "off-limits"}

mcp = FastMCP("praxis-prospects")


# ---------------------------------------------------------------------------
# Note loading and parsing
# ---------------------------------------------------------------------------


def _is_hub_note(path: Path, post: frontmatter.Post) -> bool:
    """Skip category hub notes (they're indexes, not prospects)."""
    if path.name.startswith("_"):
        return True
    if post.metadata.get("type") == "category-hub":
        return True
    return False


def _is_excluded_path(path: Path) -> bool:
    """Skip notes that live under hidden/meta directories or are OS artifacts.

    - Any path component starting with `_` (e.g. `_recon/`, `_templates/`,
      `_output/`) is excluded. These are workspace subdirectories for drafts,
      templates, and email output, not prospect notes.
    - Any path component starting with `.` (hidden dir) is excluded.
    - Filenames starting with `.` (e.g. macOS AppleDouble `._foo.md`) are
      excluded. They're binary metadata, not markdown.
    """
    if path.name.startswith("."):
        return True
    for part in path.parts:
        if part.startswith("_") or part.startswith("."):
            # Only exclude if the directory component is the meta marker;
            # the note filename itself starting with "_" is handled by
            # _is_hub_note (hub pattern like "_Golf Carts Hub.md").
            if part != path.name and (part.startswith("_") or part.startswith(".")):
                return True
    return False


def _resolve_note(slug_or_name: str) -> Optional[Path]:
    """
    Find a prospect note by filename, with fuzzy matching.

    Tries exact filename, then case-insensitive substring match against
    note stems and the `name` frontmatter field.
    """
    if not PROSPECTS_DIR or not PROSPECTS_DIR.exists():
        return None

    # Exact filename
    for ext in ("", ".md"):
        candidate = PROSPECTS_DIR / f"{slug_or_name}{ext}"
        if candidate.exists() and candidate.suffix == ".md":
            return candidate

    # Fuzzy: case-insensitive substring on stem (recursive, since the vault
    # nests prospects by category subdirectory)
    needle = slug_or_name.lower()
    for note in PROSPECTS_DIR.rglob("*.md"):
        if _is_excluded_path(note) or note.name.startswith("_"):
            continue
        if needle in note.stem.lower():
            return note

    # Fuzzy: case-insensitive substring on the `name` frontmatter field
    for note in PROSPECTS_DIR.rglob("*.md"):
        if _is_excluded_path(note) or note.name.startswith("_"):
            continue
        try:
            with open(note, encoding="utf-8") as f:
                post = frontmatter.load(f)
            if needle in str(post.metadata.get("name", "")).lower():
                return note
        except Exception:
            continue

    return None


def _extract_sales_hook(body: str) -> Optional[dict[str, str]]:
    """
    Pull the Pitch / Evidence / Opener subsections out of the `## Sales hook`
    section if present. Returns None if the section doesn't exist.
    """
    hook_match = re.search(r"##\s+Sales hook\s*\n(.*?)(?=\n##\s|\Z)", body, re.DOTALL | re.IGNORECASE)
    if not hook_match:
        return None
    section = hook_match.group(1)

    out: dict[str, str] = {}
    for label in ("Pitch", "Evidence", "Opener"):
        m = re.search(
            rf"\*\*{label}:\*\*\s*(.*?)(?=\n\*\*[A-Z]|\Z)",
            section,
            re.DOTALL,
        )
        if m:
            out[label.lower()] = m.group(1).strip()
    return out or None


def _summarize(note_path: Path, post: frontmatter.Post) -> dict[str, Any]:
    """Compact summary used by list_prospects and search_prospects."""
    fm = post.metadata
    return {
        "slug": note_path.stem,
        "name": fm.get("name", note_path.stem),
        "category": fm.get("category"),
        "website": fm.get("website") or None,
        "platform": fm.get("platform") or None,
        "platform_status": fm.get("platform_status"),
        "booking_platform": fm.get("booking_platform") or None,
        "stage": fm.get("stage", "lead"),
        "priority": fm.get("priority", "unknown"),
        "relationship": fm.get("relationship"),
        "address": fm.get("address") or None,
        "owner": fm.get("owner") or None,
        "phone": fm.get("phone") or None,
        "has_sales_hook": "## Sales hook" in post.content,
    }


def _load_all_notes() -> list[tuple[Path, frontmatter.Post]]:
    """Load every prospect note, skipping hubs and malformed files.

    Uses rglob so prospects nested by category subdirectory
    (e.g. Prospects/Region/Category/*.md) are all picked up.

    Excludes paths under workspace meta directories (_recon, _templates,
    _output, etc.) and OS artifacts (macOS AppleDouble `._foo.md`).
    """
    if not PROSPECTS_DIR or not PROSPECTS_DIR.exists():
        return []
    notes = []
    for path in sorted(PROSPECTS_DIR.rglob("*.md")):
        if _is_excluded_path(path):
            continue
        try:
            with open(path, encoding="utf-8") as f:
                post = frontmatter.load(f)
            if _is_hub_note(path, post):
                continue
            notes.append((path, post))
        except Exception as e:
            print(f"[praxis-prospects] Skipping {path.name}: {e}")
    return notes


# ---------------------------------------------------------------------------
# MCP tools
# ---------------------------------------------------------------------------


@mcp.tool()
def list_prospects(
    category: Optional[str] = None,
    platform: Optional[str] = None,
    booking_platform: Optional[str] = None,
    stage: Optional[str] = None,
    priority: Optional[str] = None,
    has_website: Optional[bool] = None,
    has_sales_hook: Optional[bool] = None,
    include_do_not_contact: bool = False,
    limit: int = 50,
) -> dict[str, Any]:
    """
    List prospects matching the given filters. All filters are AND-ed together.

    SAFETY: Notes with stage='do-not-contact' are excluded by default.
    Pass include_do_not_contact=True to include them (rarely what you want).

    Args:
        category: e.g. "golf-cart-rental", "vacation-rentals".
        platform: Substring match on the site-builder platform field
            (e.g. "GoDaddy", "Wix", "WordPress", "Lovable").
        booking_platform: Substring match on the booking SaaS field
            (e.g. "Checkfront", "FareHarbor").
        stage: lead | contacted | replied | qualified | dead | do-not-contact.
        priority: high | medium | low | unknown | dead | off-limits.
        has_website: If True, only prospects with a website. If False, only those without.
        has_sales_hook: If True, only prospects with a pre-written sales hook.
        include_do_not_contact: Override the safety filter. Default False.
        limit: Max results (1-200, default 50).

    Returns:
        {"count": int, "prospects": [...]}
    """
    limit = min(max(limit, 1), 200)

    results = []
    for path, post in _load_all_notes():
        fm = post.metadata
        s = (fm.get("stage") or "lead").lower()

        if not include_do_not_contact and s == "do-not-contact":
            continue

        if category and (fm.get("category") or "").lower() != category.lower():
            continue
        if platform and platform.lower() not in (fm.get("platform") or "").lower():
            continue
        if booking_platform and booking_platform.lower() not in (fm.get("booking_platform") or "").lower():
            continue
        if stage and s != stage.lower():
            continue
        if priority and (fm.get("priority") or "unknown").lower() != priority.lower():
            continue
        if has_website is True and not fm.get("website"):
            continue
        if has_website is False and fm.get("website"):
            continue
        if has_sales_hook is True and "## Sales hook" not in post.content:
            continue
        if has_sales_hook is False and "## Sales hook" in post.content:
            continue

        results.append(_summarize(path, post))
        if len(results) >= limit:
            break

    return {"count": len(results), "prospects": results}


@mcp.tool()
def get_prospect(slug_or_name: str) -> dict[str, Any]:
    """
    Get the full prospect note: parsed frontmatter, body markdown,
    and a structured extraction of the sales hook section if present.

    Use this after list_prospects when drafting outreach or making a decision.
    For prospects that have a pre-written sales hook, USE THE HOOK rather than
    generating new outreach. The human has already written the best-fit pitch.

    Args:
        slug_or_name: Filename (without .md) or substring of either the
            filename or the `name` frontmatter field.
    """
    note = _resolve_note(slug_or_name)
    if not note:
        return {"error": f"No prospect found matching '{slug_or_name}'"}

    with open(note, encoding="utf-8") as f:
        post = frontmatter.load(f)

    sales_hook = _extract_sales_hook(post.content)

    result = {
        "slug": note.stem,
        "frontmatter": dict(post.metadata),
        "body": post.content,
        "note_path": str(note.relative_to(VAULT_PATH)),
    }
    if sales_hook:
        result["sales_hook"] = sales_hook
    return result


@mcp.tool()
def update_prospect_status(
    slug_or_name: str,
    stage: Optional[str] = None,
    priority: Optional[str] = None,
    note: Optional[str] = None,
) -> dict[str, Any]:
    """
    Update a prospect's stage and/or priority and append a timestamped log
    entry to the body. Writes back to the markdown file in place.

    SAFETY: Cannot change a do-not-contact note's stage. Use the Obsidian
    UI for that. It should be a deliberate human action.

    Args:
        slug_or_name: Slug or name substring of the prospect.
        stage: New stage (optional). Must be in VALID_STAGES.
        priority: New priority (optional). Must be in VALID_PRIORITIES.
        note: Optional context appended to the activity log entry.
    """
    if stage is None and priority is None:
        return {"error": "Must provide at least one of: stage, priority."}

    if stage and stage not in VALID_STAGES:
        return {"error": f"Invalid stage '{stage}'. Must be one of: {sorted(VALID_STAGES)}"}
    if priority and priority not in VALID_PRIORITIES:
        return {"error": f"Invalid priority '{priority}'. Must be one of: {sorted(VALID_PRIORITIES)}"}

    path = _resolve_note(slug_or_name)
    if not path:
        return {"error": f"No prospect found matching '{slug_or_name}'"}

    with open(path, encoding="utf-8") as f:
        post = frontmatter.load(f)

    current_stage = (post.metadata.get("stage") or "lead").lower()
    if current_stage == "do-not-contact":
        return {
            "error": (
                f"'{path.stem}' is marked do-not-contact and cannot be modified "
                f"by the agent. Edit it in Obsidian if you really mean to."
            )
        }

    changes = []
    if stage:
        old = post.metadata.get("stage", "lead")
        post.metadata["stage"] = stage
        changes.append(f"stage: {old} → {stage}")
    if priority:
        old = post.metadata.get("priority", "unknown")
        post.metadata["priority"] = priority
        changes.append(f"priority: {old} → {priority}")

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    post.metadata["last_contacted"] = today

    log_line = f"- {today} " + "; ".join(changes)
    if note:
        log_line += f" ({note})"

    if "## Activity Log" in post.content:
        post.content = post.content.rstrip() + f"\n{log_line}\n"
    else:
        post.content = post.content.rstrip() + f"\n\n## Activity Log\n\n{log_line}\n"

    with open(path, "wb") as f:
        frontmatter.dump(post, f)

    return {"slug": path.stem, "changes": changes, "logged": log_line.lstrip("- ")}


@mcp.tool()
def search_prospects(query: str, limit: int = 20) -> dict[str, Any]:
    """
    Full-text search across prospect note bodies (case-insensitive).
    Returns matching prospects with a snippet showing the match in context.

    Excludes do-not-contact prospects.

    Args:
        query: Search string.
        limit: Max results (1-100, default 20).
    """
    limit = min(max(limit, 1), 100)
    needle = query.lower()
    results = []

    for path, post in _load_all_notes():
        s = (post.metadata.get("stage") or "lead").lower()
        if s == "do-not-contact":
            continue
        body = post.content.lower()
        idx = body.find(needle)
        if idx == -1:
            continue
        start = max(0, idx - 60)
        end = min(len(post.content), idx + len(query) + 60)
        snippet = post.content[start:end].replace("\n", " ").strip()
        summary = _summarize(path, post)
        summary["snippet"] = f"...{snippet}..."
        results.append(summary)
        if len(results) >= limit:
            break

    return {"count": len(results), "query": query, "prospects": results}


@mcp.tool()
def catalog_stats() -> dict[str, Any]:
    """
    Aggregate stats about the prospect catalog. One call gives the agent
    full situational awareness: counts by category, platform, booking
    platform, stage, priority, and a few cross-cuts.

    Cross-cuts highlight the most actionable buckets: "high-priority
    confirmed-platform leads with a pre-written sales hook" is the working
    queue and it's surfaced as its own number.
    """
    notes = _load_all_notes()

    by_category: dict[str, int] = {}
    by_platform: dict[str, int] = {}
    by_booking: dict[str, int] = {}
    by_stage: dict[str, int] = {}
    by_priority: dict[str, int] = {}

    actionable = 0       # high priority + has sales hook + not do-not-contact
    double_stacked = 0   # has both a platform AND a booking_platform (paying twice)
    no_website = 0
    do_not_contact = 0

    for path, post in notes:
        fm = post.metadata
        cat = fm.get("category") or "unspecified"
        plat = fm.get("platform") or "unknown"
        bp = fm.get("booking_platform") or "none"
        st = (fm.get("stage") or "lead").lower()
        pr = (fm.get("priority") or "unknown").lower()

        by_category[cat] = by_category.get(cat, 0) + 1
        by_platform[plat] = by_platform.get(plat, 0) + 1
        by_booking[bp] = by_booking.get(bp, 0) + 1
        by_stage[st] = by_stage.get(st, 0) + 1
        by_priority[pr] = by_priority.get(pr, 0) + 1

        if st == "do-not-contact":
            do_not_contact += 1
        if pr == "high" and "## Sales hook" in post.content and st != "do-not-contact":
            actionable += 1
        if fm.get("platform") and fm.get("booking_platform"):
            double_stacked += 1
        if not fm.get("website"):
            no_website += 1

    def _sort(d: dict[str, int]) -> dict[str, int]:
        return dict(sorted(d.items(), key=lambda x: -x[1]))

    return {
        "total_prospects": len(notes),
        "actionable_now": actionable,
        "double_stacked_saas": double_stacked,
        "no_website": no_website,
        "do_not_contact": do_not_contact,
        "by_category": _sort(by_category),
        "by_platform": _sort(by_platform),
        "by_booking_platform": _sort(by_booking),
        "by_stage": by_stage,
        "by_priority": by_priority,
    }


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
