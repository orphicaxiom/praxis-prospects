---
name: Example Carts
category: golf-cart-rental
website: https://example-carts.example
platform: GoHighLevel / LeadConnector funnel
platform_status: confirmed
booking_platform: Checkfront
platform_scan: 2026-04-13
address:
owner:
phone:
email:
stage: lead
priority: high
established:
source: synthetic-fixture
captured: 2026-04-13
tags:
  - prospect
  - golf-carts
---

# Example Carts

Six-seater fleet, delivery model.

## Context
Synthetic fixture for the double-stacked-SaaS pattern. Demonstrates the full sales-hook extraction path. The agent should use the pre-written hook below rather than generating its own.

## Platform notes
GoHighLevel funnel detected by `leadconnectorhq.com` preconnect tags. Checkfront detected by tenant subdomain in the embedded JS config.

## Sales hook

**Pitch:** Double-stacked SaaS. They're paying for a GoHighLevel funnel (around $97/mo) AND Checkfront (around $69/mo), which is roughly $166/mo in overlapping tools. A clean WordPress site with Checkfront alone would cut the HighLevel bill entirely. Roughly $1,100/yr in easy savings.

**Evidence:**
- `<link rel="preconnect" href="https://backend.leadconnectorhq.com">` and `stcdn.leadconnectorhq.com` scripts confirm the GoHighLevel funnel stack.
- 13 Checkfront references in the HTML, including `host: "example-carts.checkfront.com"` and `<a href="https://example-carts.checkfront.com/reserve/">`.
- HighLevel is a CRM-plus-funnel-builder. It does nothing for them that a plain site couldn't do better for free.

**Opener:** "Hey, stopped by example-carts.example and noticed y'all are running both HighLevel and Checkfront. That's two subscriptions doing one job. I do custom software, could probably save you about $100 a month."

## Notes
<!-- Space for human notes after visits and calls -->

---

**Category:** [[_Synthetic Hub]]
