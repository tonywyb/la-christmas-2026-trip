# 2026 Christmas LA & Santa Barbara Road Trip Dashboard

Interactive bilingual (**中文 / EN**) 5-day road trip planner (`Dec 23–27, 2026`) from the SF Bay Area to Los Angeles & Santa Barbara, kept in sync with confirmed trip bookings.

## Live Deployments

- **GitHub Pages**: https://tonywyb.github.io/la-christmas-2026-trip/
- **Netlify**: https://subtle-alfajores-eddad2.netlify.app/

> **Privacy Note**: Private reservation confirmation codes, payment card identifiers, co-traveler invite links, and unauthenticated guest-portal tokens are redacted from this public repository and `index.html`.

## Synced Booking Status (`2026-12-10`)

- **Accommodation (Confirmed & Paid in Full)**: *Chic & Cozy Home | Walk to Little Tokyo + Parking* (`107 S Hewitt St, Los Angeles, CA 90012`)
  - **Check-In**: Wed, Dec 23, 2026 · After `4:00 PM`
  - **Check-Out**: Sun, Dec 27, 2026 · By `11:00 AM`
  - **Guests**: `2` adults, `0` pets
  - **Total Paid**: `$1,345.38` (`$298.50 × 4` nights `= $1,194.00` + `$151.38` taxes)
  - **Cancellation**: 24h free cancellation until `Dec 11, 1:06 PM PST`; partial refund before `Dec 16, 4:00 PM PST`

## Repository Layout

- `index.html` — Self-contained interactive 6-tab dashboard (Overview, Daily Itinerary & 9-Point Parking Guides, SVG Route Map, Airbnb Comparison & Drive-Time Matrix, Live Cost Calculator, Booking Checklist)
- `netlify.toml` — Static site publish configuration for Netlify continuous deployment
- `data/trip_sync_state.json` — Redacted Gmail sync checkpoint and confirmed booking metadata
- `scripts/sync_trip_from_gmail.py` — Gmail delta scanner & Netlify REST API deployer
