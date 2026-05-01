---
name: Test Carts Inc
category: golf-cart-rental
website: https://test-carts.example
platform: WordPress + Elementor
platform_status: confirmed
booking_platform: FareHarbor
platform_scan: 2026-04-13
address:
owner:
phone:
email:
stage: lead
priority: medium
established:
source: synthetic-fixture
captured: 2026-04-13
tags:
  - prospect
  - golf-carts
---

# Test Carts Inc

Repair, customization, and rental fleet.

## Context
Synthetic fixture for the WordPress + page-builder + booking-widget pattern. Lower-priority lead because the stack is already reasonable; the pitch is consolidation rather than savings.

## Platform notes
WordPress detected by `wp-content` and `wp-includes` paths. Elementor detected by `wp-content/plugins/elementor/`. FareHarbor detected by the embed script and `fhButtonContainer` markup.

## Sales hook

**Pitch:** WordPress plus Elementor plus FareHarbor is a defensible stack, but it's three vendors with three update cycles. A custom-coded site with the same FareHarbor widget cuts the maintenance surface to one.

**Evidence:**
- `wp-content/plugins/elementor/` plugin path active.
- `fareharbor.com/embeds/api/v1/` and `fhButtonContainer` markup in the booking section.

**Opener:** "Your FareHarbor setup is solid, but the WordPress + Elementor stack underneath it is more moving parts than you need. Happy to show you what a single-vendor version looks like."

## Notes
<!-- Space for human notes after visits and calls -->

---

**Category:** [[_Synthetic Hub]]
