"""
Tests for praxis-prospects MCP tools.

Run from the repo root:
    PRAXIS_VAULT_PATH=$(pwd)/examples/sample_vault pytest
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

# Ensure the env var is set before importing the server module
SAMPLE_VAULT = Path(__file__).parent.parent / "examples" / "sample_vault"
os.environ.setdefault("PRAXIS_VAULT_PATH", str(SAMPLE_VAULT))

from praxis_prospects.server import (  # noqa: E402
    catalog_stats,
    get_prospect,
    list_prospects,
    search_prospects,
    update_prospect_status,
)

DO_NOT_CONTACT_NAME = "Acme Cart Co"


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------


def test_hub_notes_are_excluded():
    """Files prefixed with `_` should not appear as prospects."""
    result = list_prospects(include_do_not_contact=True)
    slugs = [p["slug"] for p in result["prospects"]]
    assert not any(s.startswith("_") for s in slugs)


def test_catalog_stats_returns_expected_shape():
    stats = catalog_stats()
    for key in (
        "total_prospects",
        "actionable_now",
        "double_stacked_saas",
        "no_website",
        "do_not_contact",
        "by_category",
        "by_platform",
        "by_booking_platform",
        "by_stage",
        "by_priority",
    ):
        assert key in stats, f"Missing key: {key}"
    assert stats["total_prospects"] > 0
    assert stats["do_not_contact"] >= 1  # Acme is do-not-contact


# ---------------------------------------------------------------------------
# Filters
# ---------------------------------------------------------------------------


def test_list_filters_by_category():
    result = list_prospects(category="golf-cart-rental")
    for p in result["prospects"]:
        assert p["category"] == "golf-cart-rental"


def test_list_filters_by_platform_substring():
    result = list_prospects(platform="GoHighLevel")
    for p in result["prospects"]:
        assert "highlevel" in (p["platform"] or "").lower()


def test_list_filters_by_booking_platform():
    result = list_prospects(booking_platform="Checkfront")
    for p in result["prospects"]:
        assert "checkfront" in (p["booking_platform"] or "").lower()


def test_has_sales_hook_filter():
    result = list_prospects(has_sales_hook=True)
    for p in result["prospects"]:
        assert p["has_sales_hook"] is True


# ---------------------------------------------------------------------------
# Safety
# ---------------------------------------------------------------------------


def test_do_not_contact_excluded_by_default():
    result = list_prospects()
    names = [p["name"] for p in result["prospects"]]
    assert DO_NOT_CONTACT_NAME not in names


def test_do_not_contact_included_with_override():
    result = list_prospects(include_do_not_contact=True)
    names = [p["name"] for p in result["prospects"]]
    assert DO_NOT_CONTACT_NAME in names


def test_search_excludes_do_not_contact():
    """Acme's note contains 'cart' in the body but should never surface in search."""
    result = search_prospects("cart")
    names = [p["name"] for p in result["prospects"]]
    assert DO_NOT_CONTACT_NAME not in names


def test_cannot_update_do_not_contact():
    result = update_prospect_status(DO_NOT_CONTACT_NAME, stage="lead")
    assert "error" in result
    assert "do-not-contact" in result["error"]


# ---------------------------------------------------------------------------
# Sales hook extraction
# ---------------------------------------------------------------------------


def test_get_prospect_extracts_sales_hook():
    result = get_prospect("Example")
    assert "sales_hook" in result
    hook = result["sales_hook"]
    assert "pitch" in hook
    assert "evidence" in hook
    assert "opener" in hook
    assert "Checkfront" in hook["pitch"]


def test_get_prospect_no_hook_returns_no_field():
    """A prospect without a Sales hook section should not have the key."""
    result = get_prospect("Demo Cart Rentals")
    assert "sales_hook" not in result


def test_get_prospect_fuzzy_match():
    """Substring should resolve to the right note."""
    result = get_prospect("example")
    assert result["slug"] == "Example Carts"


def test_get_prospect_not_found():
    result = get_prospect("nonexistent-business-xyz")
    assert "error" in result


# ---------------------------------------------------------------------------
# Write path (round-trip)
# ---------------------------------------------------------------------------


def test_update_status_round_trip():
    """Update a stage, verify it took, roll it back."""
    target = "Sample"
    original = get_prospect(target)["frontmatter"].get("stage", "lead")

    try:
        result = update_prospect_status(target, stage="contacted", note="pytest write check")
        assert "changes" in result
        assert any("contacted" in c for c in result["changes"])

        fetched = get_prospect(target)
        assert fetched["frontmatter"]["stage"] == "contacted"
        assert "## Activity Log" in fetched["body"]
    finally:
        update_prospect_status(target, stage=original, note="pytest rollback")


def test_update_status_validates_stage():
    result = update_prospect_status("Sample", stage="invalid-stage-name")
    assert "error" in result


def test_update_status_validates_priority():
    result = update_prospect_status("Sample", priority="ultra-high")
    assert "error" in result


def test_update_status_requires_at_least_one_field():
    result = update_prospect_status("Sample")
    assert "error" in result
