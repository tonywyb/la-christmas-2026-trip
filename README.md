# 2026 Christmas LA & Santa Barbara Road Trip Dashboard
### System Architecture Overview & User Manual · 系统架构设计与使用手册

An interactive, bilingual (**中文 / EN**), local-first 5-day road trip control center (`Dec 23–27, 2026`: SF Bay Area → I-5 South → Los Angeles → US-101 North → Santa Barbara → Bay Area), paired with a **PII-redacted Gmail-to-GitOps synchronization pipeline**.

## Live Deployments & Canonical Sources of Truth

- **GitHub Pages (Live Web Dashboard)**: https://tonywyb.github.io/la-christmas-2026-trip/
- **Google Drive Folder (Canonical Trip Artifacts & Dashboard — `LA_Xmas_26`)**: https://drive.google.com/drive/folders/1I5FJp4UdC1J40RnOdlahNI5GVnZSukv_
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
| **No stale browser cache after server-side booking updates** | Schema-versioned `localStorage` migration (`v2–v6 → v7`) that preserves user preferences while promoting newly confirmed bookings & holiday bundles |

### 1.2 End-to-End Ingestion & Dual-CDN Delivery Pipeline

```mermaid
flowchart LR
  subgraph Sources["External Trip Signals & Canonical Drive Vault"]
    GM["Gmail Inbox (Airbnb / Undercover Tourist / Tickets / Dining)"]
    GD["Google Drive Folder LA_Xmas_26 (1I5FJp4UdC1J40RnOdlahNI5GVnZSukv_)"]
  end

  subgraph ControlPlane["Sanitization & Sync Layer (Antigravity VM)"]
    PY["sync_trip_from_gmail.py (Delta Scanner + Regex Redactor)"]
    ST["data/trip_sync_state.json (Idempotent Message-ID Checkpoint)"]
    APP["index.html (Single-File Reactive App)"]
    GM --> PY
    GD <--> APP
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
    T3["Tier 3: localStorage la_xmas_2026_state_v7 (Auto-Migrated from v2-v6)"]
    T4["Tier 4: DEFAULT_STATE (Canonical Gmail-Synced Baseline)"]
    T1 -->|"fallback"| T2 -->|"fallback"| T3 -->|"fallback"| T4
  end

  STATE["In-Memory Reactive Store (state)"]
  Hydration --> STATE

  subgraph Selectors["Pure Derived Selectors"]
    STAY["getActiveStay() + formatDrive()"]
    BUDGET["computeBudget() (Total / Paid / Remaining / Lean & Peak Scenarios)"]
    DAYS["buildDaysData() (Dynamic 5-Day Stops, Day 1/2/4 Bundle Switchers)"]
  end

  STATE --> STAY
  STATE --> BUDGET
  STATE --> DAYS

  subgraph Views["6 Tab Renderers + Chrome"]
    CHROME["renderChrome() (Bilingual Header, Sync Pill, Theme)"]
    V1["renderOverviewTab() (KPIs + Unified Booking Hub + 15-Spot Curation Matrix)"]
    V2["renderItineraryTab()"]
    V3["renderMapTab() (Dual-Scale Equirectangular SVG)"]
    V4["renderStaysTab() (18-Stop Drive-Time Matrix)"]
    V5["renderBudgetTab() (Focus-Safe Incremental Inputs)"]
    V6["renderChecklistTab()"]
  end

  STAY & BUDGET & DAYS --> CHROME & V1 & V2 & V3 & V4 & V5 & V6
  V1 & V2 & V3 & V4 & V5 & V6 -->|"User Events (bindTabEvents) + saveState()"| STATE
```

---

## 2. Key Engineering Highlights

1. **Schema-Versioned `localStorage` Migration (`v2–v6 → v7`)**
   - *Problem*: Local-first apps store user edits in `localStorage`. When real-world bookings occur (e.g., Little Tokyo Airbnb confirmed at `$1,345.38` and Dec 25 Universal Studios 2× Adult tickets confirmed at `$292.64`) or new holiday bundle switchers are introduced, a naive `mergeDeep(DEFAULT_STATE, savedLocalStorage)` overwrites the new server truth with the browser's old cached state.
   - *Solution*: `loadInitialState()` versions the storage key (`la_xmas_2026_state_v7`). When migrating older `v2`–`v6` clients, it selectively carries forward user preferences (`lang`, `selectedDay1Eve`, `selectedSgv`, `selectedLightShow`, `selectedDay4Eve`, `holidayTraffic`, `toggles`, non-default checklist statuses, and custom checklist items) while enforcing canonical Gmail-confirmed fields (`chk-airbnb = booked`, `chk-ush = ticketed`, `costs.airbnb = 1345.38`, `costs.universalTicketPerPerson = 146.32`).

2. **Zero-Dependency Dual-Scale SVG Cartography (`projectPoint()`)**
   - Instead of loading heavy Leaflet/Mapbox bundles or requiring a billable Google Maps JS API key, `renderMapTab()` uses a self-contained equirectangular projection over two bounding boxes:
     - **LA Holiday Routes View** (`lng: [-118.55, -117.98]`, `lat: [33.95, 34.23]`) — plots the confirmed Little Tokyo base, stylized freeway corridors (`I-5`, `I-10`, `I-405`, `US-101`, `I-210`), Santa Monica Bay coastline, collision-free label pills, and day-colored route polylines across all active LA destinations & switched bundles.
     - **Full California Corridor View** (`lng: [-122.6, -117.6]`, `lat: [33.6, 37.8]`) — contrasts the **green solid outbound I-5 South** route (`Dec 23` via Kettleman City & Tejon Pass) against the **blue dashed return US-101 North** coastal route (`Dec 27` via Santa Barbara, **Solvang Julefest**, & Paso Robles).
   - Every stop and daily route card deep-links directly into native **Google Maps Multi-Stop Directions** (`https://www.google.com/maps/dir/...`) anchored to the confirmed rental address (`107 S Hewitt St, Los Angeles, CA 90012`) and updates dynamically whenever a bundle is switched.

3. **Focus-Preserving Incremental Budget Inputs**
   - Full innerHTML re-renders normally destroy `<input>` focus and cursor position mid-keystroke. In `bindTabEvents()`, `<input type="number" data-cost="...">` updates `state.costs` and patches only the current row's subtotal cell (`td:last-child`) on `input`, deferring the full `renderAll()` (progress bars & scenario cards) until `change`/blur.

4. **Self-Cloning Offline Snapshot Exporter (`btn-export`)**
   - Clicking **导出离线 HTML / Export HTML** clones `document.documentElement`, prepends `<script>window.__BAKED_STATE__ = {...};</script>` into `<head>`, and triggers a Blob download (`index.html`). Opening that downloaded file on any phone or laptop restores the exact state offline (or drops straight into Netlify).

5. **Dual-Host CSS Semantic Token Bridge (`initStandaloneTheme()`)**
   - On startup, an inline `<head>` script checks whether CSS custom properties (`--background`, `--card`, `--primary`, etc.) are already provided by an embedding host or running standalone (`window.__IS_STANDALONE__`), injecting accessible light/dark token palettes that respect both `localStorage` (`la_xmas_2026_theme`) and OS `prefers-color-scheme`.

6. **Public-Repo Privacy & Redaction Boundary**
   - `tonywyb/la-christmas-2026-trip` is public. `scripts/sync_trip_from_gmail.py` enforces regex redaction (`REDACT_PATTERNS`) and structural filtering so only routing-safe facts (building street address `107 S Hewitt St`, check-in/out windows, tax-inclusive totals `$1,345.38` and `$292.64`, redemption dates) enter git — never Airbnb confirmation codes (`HM...`), Undercover Tourist order IDs or Universal external confirmation codes, payment card digits, co-traveler invite links, host phone numbers, or Hostaway guest-portal magic links.

---

## 3. User Manual · 交互仪表盘使用指南

### 3.1 Top Action Bar & Footer Controls

| Control | Function |
| :--- | :--- |
| **`EN / 中文`** | Switches the entire UI (headers, 9-point parking guides, pros/caveats, notes, checklists) between Chinese and English instantaneously. |
| **`暗色 / 亮色` (`Dark / Light`)** | Toggles dark and light color themes on standalone web deployments. |
| **`复制分享链接` (`Copy Share Link`)** | Encodes your current selections (language, Day 1/2/4 bundle choices, SGV restaurant choice, itinerary toggles, custom costs, and checklist statuses) into a `#s=...` URL and copies it to your clipboard to send to your co-traveler. |
| **`💬 评论模式` (`Comment Mode`)** | Opens the comment drawer and lets you click any text/card on the page to attach a comment. See §3.1.1. |
| **`导出离线 HTML` (`Export HTML`)** | Downloads a single self-contained `index.html` file with all current edits baked in for offline viewing or drag-and-drop Netlify deploys. Comment UI and your comments are stripped from the export. |
| **`重置默认设置` (`Reset Defaults`)** | Located in the footer; clears local browser overrides back to the latest Gmail-synced repository defaults. Comments are kept. |

### 3.1.1 Comment Mode · 评论模式 (bulk inline feedback loop)

1. Click **`💬 评论模式`** in the header. A drawer opens on the right.
2. Click any text, card, table row or checklist item (or select a phrase first). Buttons/links keep working; **Shift+click** comments on a button. Pick a type (🔁 change · ➕ add · ➖ remove · ❓ question · 👍 keep · 📝 note), write the comment, press **Ctrl+Enter**. Repeat as often as you like. **`＋ 整体备注`** adds a general (un-anchored) note.
3. Commented spots show an amber bar and a `💬 n` badge; **`↗ 定位`** jumps back to a comment; **`✓ 解决`** archives it.
4. Click **`📋 复制全部评论`** (Markdown with day/stop IDs, quoted text and your comment) and paste it into the chat. The agent updates the itinerary and re-syncs GitHub Pages, Google Drive and local copies. **`⬇ JSON`** / **`⬆ 导入`** back up or move comments between devices.

```mermaid
flowchart LR
  U["You click anything → comment"] --> L["localStorage la_xmas_2026_comments_v1 (this browser only)"]
  L --> M["Copy all → Markdown"]
  M --> C["Paste in chat"]
  C --> A["Agent edits index.html / README / state JSON"]
  A --> S["Push GitHub Pages + Drive LA_Xmas_26 + local copies"]
  S --> U
```

> **Privacy**: comments are stored only in your browser (`la_xmas_2026_comments_v1`, separate from the trip state) and are never committed to the public repo. Stable anchors: stops use `data-cid="<stop.id>"` (e.g. `d4-republique`), day sections use `data-cid="day-<n>"`; other elements are keyed by tab + parent id + tag + text hash.

### 3.2 Tab-by-Tab Guide (6 Tabs)

1. **总览 & 圣诞活动筛选 (`Overview & Holiday Picks`)**
   - **4 KPI Cards**: Booked Home Base (`Little Tokyo ✓ $1,345.38`), Dec 25 Universal Studios (`Ticketed ✓ $292.64 + $40 Parking`), Total 2-Person Budget (`$2,816.02` default, broken down into **`$1,638.02` Paid** + **`~$1,178` Remaining**), and Booking Readiness (`2 / 9 Done`).
   - **5-Day Zero-Backtracking Christmas Panorama (with On-the-Fly Bundle Switchers)**:
     - **Day 1 (`12/23 Wed`)**: SF Bay Area → I-5 South direct to Little Tokyo + **3-Way Arrival-Night Bundle Switcher**: **LA Kings Holiday Ice Festival @ L.A. LIVE** (default, real ice + market, open till `12:30 AM`) ↔ **Pershing Square Skyline Rink** (`$23.32/pp`, 360° DTLA skyscrapers, `5 min` away, last session `8:30 PM`) ↔ **The Americana at Brand `8:00 PM` Free Snowfall** (`$0` Glendale Galleria parking).
     - **Day 2 (`12/24 Thu · Christmas Eve`)**: SGV Chinese lunch (Ji Rong / Duck House / Lunasia) → Old Pasadena → **Descanso Gardens Enchanted Forest of Light** (`$0` free parking, 1-click toggleable with Enchant LA) → **Altadena Christmas Tree Lane** (`Santa Rosa Ave`, `$0` free 15-min northbound drive-through under 135+ lit 1885 Deodar cedars).
     - **Day 3 (`12/25 Fri · Christmas Day`)**: **Universal Studios Hollywood** full day (`2×` Adult 1-Day tickets paid `$292.64`; driving from Little Tokyo + `$40` General Parking on-site).
     - **Day 4 (`12/26 Sat`)**: **République** brunch (`8:45 AM` walk-in) → **Venice Beach & Canals** → **Sawtelle Japantown** → **Santa Monica Pier Swiss Winter Village** (`3:30–5:15 PM` sunset slot, Entry-Only) → **3-Way Evening Bundle Switcher** (**The Grove `6:00 PM` Snowfall + 1934 Original Farmers Market** w/ `90-min` validated FREE parking ↔ **Rodeo Drive 50th-Anniv. Lights + Beverly Cañon Gardens** w/ `2-hr` FREE municipal parking before `6:00 PM` ↔ **Do Both Combo** adding a `9:20 PM` Rodeo Drive nightcap after BBQ) → **Park's BBQ** dinner (direct Minitable booking link).
     - **Day 5 (`12/27 Sun`)**: US-101 North coastal return via **Santa Barbara** (Courthouse Clock Tower, Stearns Wharf, Brophy Bros.) → **🇩🇰 Solvang Julefest Danish Christmas Village** (`6 min` off US-101 N at Buellton; `$0` free parking, windmills, Julefest decor & walk-up Æbleskiver / Danish bakeries) → Bay Area.
   - **Unified Booking & Reservation Hub + 15-Spot Curated Holiday Matrix**: Centralizes all reservation links and documents verified Dec 23–27 dates/parking for 15 LA & coastal holiday events (including why **123 Farm Cherry Valley** `166-mi` detour & Dec 24 closure and **Knott's Merry Farm** Dec 25 closure are skipped).

2. **每日行程 & 停车 (`Daily Itinerary`)**
   - Filter by **`All 5 Days`** or **`Day 1`–`Day 5`**, toggle **`+20m Holiday Traffic`** buffers, or click **`Expand / Collapse All`**.
   - Includes **4 live 1-click switchers**: Day 1 Arrival-Night 3-Way Bundle, Day 2 SGV Restaurant, Day 2 Light Show (`Descanso $0 parking` vs. `Enchant LA $25 parking`), and Day 4 Saturday Evening 3-Way Bundle (`Grove + Farmers Market` vs. `Rodeo Drive + Beverly Cañon Gardens` vs. `Do Both`).
   - Every stop includes 3 expandable panels: **9-Point Parking Guide**, **Reservation & Ticket Matrix**, and **Important Notes & Holiday Warnings**.

3. **交互地图 (`Interactive Map`)**
   - Toggle between **`LA Holiday Routes`** (with Day 1–4 filters reflecting active switched bundles) and **`Full CA Corridor (I-5 S / 101 N SB + Solvang)`**, plus one-click multi-stop Google Maps navigation for every day.

4. **住宿与车程矩阵 (`Stays & Drive Times`)**
   - Displays the locked Little Tokyo Airbnb base (`107 S Hewitt St`) and an **18-Destination Drive-Time Matrix** covering every stop and alternative bundle across candidate LA neighborhoods with optional `+20 min` holiday traffic simulation.

5. **费用计算器 (`Cost Calculator`)**
   - Compares **Expected Total** (`$1,638.02` Paid vs. `~$1,178` Remaining), **Lean Scenario**, and **Comfort Holiday Scenario**, plus an editable 13-row USD cost table that dynamically updates when switching Day 1 or Day 2 options and recalculates subtotals as you type.

6. **预订清单 (`Booking Checklist`)**
   - Tracks all 9 pre-trip milestones (`Not Booked`, `Need to Confirm`, `Booked ✓`, `Ticketed ✓`) with target deadlines, priority badges, direct booking URLs, and custom item creation.

---

## 4. Repository Structure & Ongoing Sync Workflow

```text
la-christmas-2026-trip/
├── index.html                      # Self-contained bilingual 6-tab reactive web app
├── netlify.toml                    # Netlify static publish & security header configuration
├── README.md                       # System architecture overview & bilingual user manual
├── data/
│   └── trip_sync_state.json        # PII-redacted Gmail checkpoint, Drive artifact IDs & confirmed bookings
└── scripts/
    └── sync_trip_from_gmail.py     # Gmail delta scanner, Google Drive folder sync & Netlify REST deployer
```

### Syncing New Bookings Across Gmail, Google Drive & GitHub Pages

1. **Scan Gmail for unseen trip emails** (Hostaway check-in guide, Descanso Gardens, Universal Studios / Undercover Tourist, Swiss Winter Village, Park's BBQ / Minitable, Tock / Lunasia):
   ```bash
   python3 scripts/sync_trip_from_gmail.py --check-gmail
   ```
2. **Incorporate verified details & sync all sources of truth**:
   - Update `data/trip_sync_state.json` (`last_synced_at`, `processed_gmail_ids`, `confirmed_bookings`).
   - Update `index.html` (`DEFAULT_CHECKLIST`, `DEFAULT_STATE.costs`; bump `STORAGE_KEY` migration when default checklist statuses or prices change) and local artifact (`la_christmas_2026_dashboard.html`).
   - Push all updated artifacts in-place into the canonical Google Drive folder **`LA_Xmas_26`** (`1I5FJp4UdC1J40RnOdlahNI5GVnZSukv_`):
     ```bash
     python3 scripts/sync_trip_from_gmail.py --sync-gdrive
     ```
3. **Deploy to GitHub Pages & Netlify**:
   ```bash
   git add index.html data/trip_sync_state.json scripts/sync_trip_from_gmail.py README.md
   git commit -m "Sync latest trip booking updates"
   git push origin main
   ```

---

## 5. Current Synced Booking Snapshot (`2026-12-18`)

- **Accommodation (`Booked & Paid in Full — $1,345.38`)**: *Chic & Cozy Home | Walk to Little Tokyo + Parking* (https://www.airbnb.com/rooms/1285624909495929450)
  - **Address**: `107 S Hewitt St, Los Angeles, CA 90012` (Host: **Kye**; local support office at `3213 Fowler St, LA 90063`)
  - **Check-In / Check-Out**: `Wed, Dec 23, 2026` after `4:00 PM` → `Sun, Dec 27, 2026` by `11:00 AM` (`2` adults, `0` pets; gated underground parking spot included)
  - **Total Paid**: `$1,345.38` (`$298.50 × 4` nights `= $1,194.00` + `$151.38` taxes)
- **Day 3 Theme Park (`Ticketed & Paid in Full — $292.64`)**: *Universal Studios Hollywood — 1-Day General Admission (2× Adult)*
  - **Redemption Date & Hours**: `Fri, Dec 25, 2026` (Christmas Day · Official Hours `9:00 AM – 10:00 PM`)
  - **Vendor & Delivery**: Purchased via **Undercover Tourist** (`$146.32 × 2 = $292.64` tax-inclusive); PDF e-tickets archived in Gmail & `LA_Xmas_26` Google Drive — scan PDF barcode directly or link into the official Universal Studios Hollywood App Wallet
  - **Transport & Parking**: Driving from Little Tokyo (`~15–24 min` on Christmas morning) + `$40` General Parking paid on-site at garage booth
- **Total Paid So Far**: **`$1,638.02`** (Estimated remaining on-trip/pending spend: **`~$1,178`**)
- **Next High-Priority Bookings (5 Days Before Departure)**:
  1. `Dec 24 (5:30/6:00 PM)` **Descanso Gardens Enchanted Forest of Light** timed tickets (`$0` free parking + free Altadena Christmas Tree Lane drive-thru; NWS Dec 18 confirms Sunny & Dry `66°/43°F`)
  2. `Dec 26 (7:15 PM)` **Park's BBQ** dinner reservation via Minitable (`https://client.minitable.net/c_reservation?sid=sfda768d51ce563ad84c6bd58647811cb`) or `(213) 380-1717`
  3. `Dec 26 (3:30 PM)` **Santa Monica Pier Swiss Winter Village** Entry-Only tickets (`$12.90–$15.90/pp`)
  4. `Dec 21–22` Receive Host Kye's self check-in & underground garage access guide + `Dec 23` call Ji Rong (`626-280-8600`) 24h ahead to reserve Peking Duck
