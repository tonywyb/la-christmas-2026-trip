# 2026 Christmas LA & Santa Barbara Road Trip Dashboard
### System Architecture Overview & User Manual · 系统架构设计与使用手册

An interactive, bilingual (**中文 / EN**), local-first 5-day road trip control center (`Dec 23–27, 2026`: SF Bay Area → I-5 South → Los Angeles → US-101 North → Santa Barbara → Bay Area), paired with a **PII-redacted Gmail-to-GitOps synchronization pipeline**.

## Live Deployments

- **GitHub Pages (Primary)**: https://tonywyb.github.io/la-christmas-2026-trip/
- **Netlify (Mirror)**: https://subtle-alfajores-eddad2.netlify.app/
- **Repository**: https://github.com/tonywyb/la-christmas-2026-trip

---

## 1. Mini-System Design & Architecture

Even though the user-facing app ships as a single zero-build HTML file (`index.html`), it is structured as a complete **local-first reactive web application** backed by an **idempotent email ingestion and sanitization pipeline**.

### 1.1 Design Goals & Constraints

| Requirement | Architectural Solution |
| :--- | :--- |
| **Offline resilience** (highway dead zones on I-5 Grapevine & US-101 coast) | Single-file, zero-external-API HTML/SVG bundle + **1-Click Baked-State HTML Snapshot Export** (`window.__BAKED_STATE__`) |
| **Zero-backend co-traveler state sharing** | Stateless Base64 URL fragment serialization (`#s=<base64>`) — shares toggles, restaurant picks, and checklist progress via link without a database |
| **Live booking synchronization from personal Gmail** | Checkpoint-based Gmail delta scanner (`scripts/sync_trip_from_gmail.py` + `data/trip_sync_state.json`) |
| **Safe publishing on a public GitHub repository** | Strict **Redaction Boundary** stripping reservation codes, card digits, invite tokens, and unauthenticated Hostaway guest-portal URLs prior to git commit |
| **No stale browser cache after server-side booking updates** | Schema-versioned `localStorage` migration (`v2 → v3`) that preserves user preferences while promoting newly confirmed bookings |

### 1.2 End-to-End Ingestion & Dual-CDN Delivery Pipeline

```mermaid
flowchart LR
  subgraph Sources["External Trip Signals"]
    GM["Gmail Inbox (Airbnb / Hostaway / Tickets / Dining)"]
  end

  subgraph ControlPlane["Sanitization & Sync Layer (Antigravity VM)"]
    PY["sync_trip_from_gmail.py (Delta Scanner + Regex Redactor)"]
    ST["data/trip_sync_state.json (Idempotent Message-ID Checkpoint)"]
    APP["index.html (Single-File Reactive App)"]
    GM --> PY
    ST <--> PY
    PY -->|"Redacted verified facts"| APP
  end

  subgraph Delivery["Dual Static Edge Hosting"]
    GIT["GitHub Repo (main branch)"]
    GHP["GitHub Pages CDN (tonywyb.github.io)"]
    NET["Netlify CDN (subtle-alfajores-eddad2.netlify.app)"]
    APP -->|"git push"| GIT
    GIT -->|"Pages Action"| GHP
    GIT -->|"netlify.toml Git Hook"| NET
    PY -.->|"Optional SHA-1 File-Digest REST API"| NET
  end
```

### 1.3 Client-Side State Hydration & Unidirectional Reactive Loop

Inside `index.html`, the UI follows a unidirectional data-flow architecture (`State → Derived Selectors → Full/Targeted DOM Render`) with a **4-tier state hydration precedence chain**:

```mermaid
flowchart TD
  subgraph Hydration["4-Tier State Hydration (loadInitialState)"]
    T1["Tier 1: window.__BAKED_STATE__ (Exported Offline HTML Snapshot)"]
    T2["Tier 2: URL Fragment #s=base64 (Stateless Co-Traveler Share Link)"]
    T3["Tier 3: localStorage la_xmas_2026_state_v3 (Auto-Migrated from v2)"]
    T4["Tier 4: DEFAULT_STATE (Canonical Gmail-Synced Baseline)"]
    T1 -->|"fallback"| T2 -->|"fallback"| T3 -->|"fallback"| T4
  end

  STATE["In-Memory Reactive Store (state)"]
  Hydration --> STATE

  subgraph Selectors["Pure Derived Selectors"]
    STAY["getActiveStay() + formatDrive()"]
    BUDGET["computeBudget() (Total / Paid / Remaining / Lean & Peak Scenarios)"]
    DAYS["buildDaysData() (Dynamic 5-Day Stops, Routes & SGV Pick)"]
  end

  STATE --> STAY
  STATE --> BUDGET
  STATE --> DAYS

  subgraph Views["6 Tab Renderers + Chrome"]
    CHROME["renderChrome() (Bilingual Header, Sync Pill, Theme)"]
    V1["renderOverviewTab()"]
    V2["renderItineraryTab()"]
    V3["renderMapTab() (Dual-Scale Equirectangular SVG)"]
    V4["renderStaysTab() (4 Stays + 9-Stop Matrix)"]
    V5["renderBudgetTab() (Focus-Safe Incremental Inputs)"]
    V6["renderChecklistTab()"]
  end

  STAY & BUDGET & DAYS --> CHROME & V1 & V2 & V3 & V4 & V5 & V6
  V1 & V2 & V3 & V4 & V5 & V6 -->|"User Events (bindTabEvents) + saveState()"| STATE
```

---

## 2. Key Engineering Highlights

1. **Schema-Versioned `localStorage` Migration (`v2 → v3`)**
   - *Problem*: Local-first apps store user edits in `localStorage`. When a real-world booking occurs (e.g., Little Tokyo Airbnb confirmed & paid at `$1,345.38`), a naive `mergeDeep(DEFAULT_STATE, savedLocalStorage)` overwrites the new server truth with the browser's old cached `$1,070 / not_booked` array.
   - *Solution*: `loadInitialState()` versions the storage key (`la_xmas_2026_state_v3`). When migrating a `v2` client, it selectively carries forward user preferences (`lang`, `selectedSgv`, `holidayTraffic`, `toggles`, non-default checklist statuses, and `chk-custom-*` items) while enforcing canonical Gmail-confirmed fields (`chk-airbnb = booked`, `costs.airbnb = 1345.38`).

2. **Zero-Dependency Dual-Scale SVG Cartography (`projectPoint()`)**
   - Instead of loading heavy Leaflet/Mapbox bundles or requiring a billable Google Maps JS API key, `renderMapTab()` uses a self-contained equirectangular projection over two bounding boxes:
     - **LA Metro Basin View** (`lng: [-118.55, -117.98]`, `lat: [33.95, 34.18]`) — plots all 4 Airbnb candidates, stylized freeway corridors (`I-5`, `I-10`, `I-405`, `US-101`, `I-210`), Pacific coastline, collision-free label pills, and animated day-colored route polylines originating from the active stay.
     - **Full California Corridor View** (`lng: [-122.6, -117.6]`, `lat: [33.6, 37.8]`) — contrasts the **green solid outbound I-5 South** route (`Dec 23` via Kettleman City & Tejon Pass) against the **blue dashed return US-101 North** coastal route (`Dec 27` via Santa Barbara & Paso Robles).
   - Every stop and daily route card deep-links directly into native **Google Maps Multi-Stop Directions** (`https://www.google.com/maps/dir/...`) anchored to the confirmed rental address (`107 S Hewitt St, Los Angeles, CA 90012`).

3. **Focus-Preserving Incremental Budget Inputs**
   - Full innerHTML re-renders normally destroy `<input>` focus and cursor position mid-keystroke. In `bindTabEvents()`, `<input type="number" data-cost="...">` updates `state.costs` and patches only the current row's subtotal cell (`td:last-child`) on `input`, deferring the full `renderAll()` (progress bars & scenario cards) until `change`/blur.

4. **Self-Cloning Offline Snapshot Exporter (`btn-export`)**
   - Clicking **导出离线 HTML / Export HTML** clones `document.documentElement`, prepends `<script>window.__BAKED_STATE__ = {...};</script>` into `<head>`, and triggers a Blob download (`LA-Christmas-2026-Dashboard.html`). Opening that downloaded file on any phone or laptop restores the exact state offline.

5. **Dual-Host CSS Semantic Token Bridge (`initStandaloneTheme()`)**
   - On startup, an inline `<head>` script checks whether CSS custom properties (`--background`, `--card`, `--primary`, etc.) are already provided by an embedding host or running standalone (`window.__IS_STANDALONE__`), injecting accessible light/dark token palettes that respect both `localStorage` (`la_xmas_2026_theme`) and OS `prefers-color-scheme`.

6. **Public-Repo Privacy & Redaction Boundary**
   - `tonywyb/la-christmas-2026-trip` is public. `scripts/sync_trip_from_gmail.py` enforces regex redaction (`REDACT_PATTERNS`) and structural filtering so only routing-safe facts (building street address `107 S Hewitt St`, check-in/out windows, tax-inclusive total `$1,345.38`, cancellation deadlines) enter git — never confirmation codes (`HM...`), payment card digits, co-traveler invite links, host phone numbers, or Hostaway guest-portal magic links.

---

## 3. User Manual · 交互仪表盘使用指南

### 3.1 Top Action Bar & Footer Controls

| Control | Function |
| :--- | :--- |
| **`EN / 中文`** | Switches the entire UI (headers, 9-point parking guides, pros/caveats, notes, checklists) between Chinese and English instantaneously. |
| **`暗色 / 亮色` (`Dark / Light`)** | Toggles dark and light color themes on standalone web deployments. |
| **`复制分享链接` (`Copy Share Link`)** | Encodes your current selections (language, active stay, SGV restaurant choice, itinerary toggles, custom costs, and checklist statuses) into a `#s=...` URL and copies it to your clipboard to send to your co-traveler. |
| **`导出离线 HTML` (`Export HTML`)** | Downloads a single self-contained `.html` file with all current edits baked in for offline viewing on the road. |
| **`重置默认设置` (`Reset Defaults`)** | Located in the footer; clears local browser overrides back to the latest Gmail-synced repository defaults. |

### 3.2 Tab-by-Tab Guide (6 Tabs)

1. **总览 & 天气 (`Overview & Weather`)**
   - **4 KPI Cards**: Route strategy (`5D4N · I-5 → 101`), Active Home Base (`Little Tokyo ✓ Paid`), Total 2-Person Budget (`$2,685.38`, broken down into **`$1,345.38` Paid** + **`~$1,340` Remaining**), and Booking Readiness (`1 / 9 Done`).
   - **Confirmed Gmail Booking Banner**: Summarizes your confirmed Airbnb address (`107 S Hewitt St, Los Angeles, CA 90012`), check-in/out windows (`Dec 23 4:00 PM` → `Dec 27 11:00 AM`), receipt breakdown, and cancellation cutoff (`Dec 16 4:00 PM`).
   - **5-Day Route Panorama & Quick Base Switcher**: Click any day card to jump straight to that day's stop-by-stop itinerary and parking guide, or switch the active base dropdown to compare drive times/costs across candidate areas.
   - **Trip Option Toggles**: Toggle **Universal Studios** (turning it OFF automatically switches Day 4 to a relaxed **Getty Center + The Grove + Griffith Observatory** itinerary and saves `~$350+`), **Enchant Christmas**, **Universal Express Pass**, **Sawtelle**, **Venice Beach**, or **Koreatown KBBQ**.

2. **每日行程 & 停车 (`Daily Itinerary`)**
   - Filter by **`All 5 Days`** or individual **`Day 1`–`Day 5`**, toggle **`+20m Holiday Traffic`** buffers, or click **`Expand / Collapse All`**.
   - **Day 2 Live SGV Restaurant Switcher**: Switch between **Ji Rong Peking Duck (Rosemead)**, **Duck House (Monterey Park)**, and **Lunasia Dim Sum (Alhambra)** — dynamically updating the Day 2 Google Maps route, parking lot strategy, and reservation instructions.
   - Every stop includes 3 expandable panels:
     - **9-Point Parking Guide** (availability, exact garage/lot name, type, verified 2026 cost, walk time, restrictions, advance booking need, difficulty badge, and tactical tip + direct parking lot navigation link).
     - **Reservation & Ticket Matrix** (lead time, timed-entry rules, official booking link, live verification status).
     - **Important Notes & Holiday Warnings** (sunset timing, tow-away permit zones, holiday closure backups).

3. **交互地图 (`Interactive Map`)**
   - Toggle between **`LA Metro & 4 Stays View`** (with Day 2 / Day 3 / Day 4 route filters) and **`Full CA Corridor (I-5 S / 101 N SB)`**.
   - Click any stay (`H` square) or attraction (numbered day circle) to inspect live drive times from your active base and launch turn-by-turn Google Maps directions.

4. **住宿对比 (`Stays & Drive Times`)**
   - Compare all 4 real Airbnb wishlist candidates (with filter pills for `Top 2`, `Known Cancel Policy`, `< $1,000`, `Gated Underground`) alongside the **9-Destination Drive-Time Matrix** (including Glendale & Burbank reference benchmarks).

5. **费用计算器 (`Cost Calculator`)**
   - Compares **Expected Total** (`Paid` vs. `Est. Left`), **Lean Scenario** (locked stay + lean variable spend), and **Peak Holiday Comfort Scenario** (`+Express Pass / Valet / buffer`), plus an editable 10-row table that recalculates subtotals as you type.

6. **预订清单 (`Booking Checklist`)**
   - Tracks all 9 pre-trip milestones (`Not Booked`, `Need to Confirm`, `Booked`, `Ticket Purchased`) with target deadlines, priority badges, direct booking URLs, and a form to add custom checklist items.

---

## 4. Repository Structure & Ongoing Sync Workflow

```text
la-christmas-2026-trip/
├── index.html                      # Self-contained bilingual 6-tab reactive web app
├── netlify.toml                    # Netlify static publish & security header configuration
├── README.md                       # System architecture overview & bilingual user manual
├── data/
│   └── trip_sync_state.json        # PII-redacted Gmail message-ID checkpoint & confirmed bookings
└── scripts/
    └── sync_trip_from_gmail.py     # Gmail delta scanner (with PII redactor) & Netlify REST deployer
```

### Syncing New Bookings from Gmail

1. **Scan Gmail for unseen trip emails** (Airbnb/Hostaway check-in guide, Enchant Christmas, Universal Studios, Park's BBQ / Minitable, Tock / Lunasia):
   ```bash
   python3 scripts/sync_trip_from_gmail.py --check-gmail
   ```
2. **Incorporate verified details**:
   - Update `data/trip_sync_state.json` (`last_synced_at`, `processed_gmail_ids`, `confirmed_bookings`).
   - Update `index.html` (`DEFAULT_CHECKLIST`, `DEFAULT_STATE.costs`, `TRIP_SYNC_META`; bump `STORAGE_KEY` migration if default checklist statuses or prices change).
3. **Deploy to GitHub Pages & Netlify**:
   ```bash
   git add index.html data/trip_sync_state.json README.md
   git commit -m "Sync latest trip booking updates"
   git push origin main
   # Optional direct Netlify REST API deploy (if not Git-linked in Netlify UI):
   NETLIFY_AUTH_TOKEN=... python3 scripts/sync_trip_from_gmail.py --deploy-netlify
   ```

---

## 5. Current Synced Booking Snapshot (`2026-12-10`)

- **Accommodation (`Booked & Paid in Full`)**: *Chic & Cozy Home | Walk to Little Tokyo + Parking* (https://www.airbnb.com/rooms/1285624909495929450)
  - **Address**: `107 S Hewitt St, Los Angeles, CA 90012` (Host: **Kye**; local support office at `3213 Fowler St, LA 90063`)
  - **Check-In / Check-Out**: `Wed, Dec 23, 2026` after `4:00 PM` → `Sun, Dec 27, 2026` by `11:00 AM` (`2` adults, `0` pets)
  - **Total Paid**: `$1,345.38` (`$298.50 × 4` nights `= $1,194.00` + `$151.38` taxes)
  - **Cancellation Cutoffs**: 24h free cancellation until `Dec 11, 1:06 PM PST`; partial refund before `Dec 16, 4:00 PM PST`
  - **Next Pending Items**: Pre-arrival check-in & underground garage guide from Kye (`12/21–12/22`), Dec 24 Enchant Christmas tickets + `$25` parking, Dec 25 Park's BBQ reservation, Dec 26 Universal Studios tickets.
