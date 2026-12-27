# Trip Watch — Independent Product & User Experience Review

**Verdict: CHANGES REQUIRED** · **Review date: 27 December 2026**  
**Intended gate:** private, single-user live pilot (inferred); not general consumer launch  
**Repository:** [klotzd/tripwatch](https://github.com/klotzd/tripwatch) · `main` · [8a3ca9484819fe740e5fd5dff00a49f2e3f1eb0b](https://github.com/klotzd/tripwatch/commit/8a3ca9484819fe740e5fd5dff00a49f2e3f1eb0b)  
**Review type:** independent product/UX, cognitive walkthrough of evidenced screens, local synthetic behavioural tests and standards-based source inspection.  
**Important limitation:** the local server and synthetic scanner were exercised, but a browser rendering engine could not launch in the review environment. No screenshots, real-user testing, assistive-technology results, live fare validation or delivery confirmation are claimed.

---

## 1. Executive product assessment

### 1.1 What the product is trying to do

Trip Watch is a **standing purchase-intent monitor for flexible travel**, rather than a conventional flight-search interface. The proposed job is to record a desired trip shape, stop repeatedly checking prices, and receive a specific, actionable signal when the trip becomes attractive relative to comparable dates or a personal target. Flight and hotel combinations, airline/alliance restrictions, trip-length/weekday presets and comparisons between alternative destinations are the differentiating mechanisms.

The product brief explicitly identifies one person with flexible dates, several destinations in mind and fairly firm preferences as its current audience. The repository also explicitly says that live supplier prices, scheduled scans and email delivery remain unproven. The appropriate stage assessment is therefore **working synthetic prototype / pre-live alpha**. The next intended milestone is a private live experiment, not public distribution. [D1 §§1–4, D2 §§1–3]

### 1.2 Assessment

**The central product hypothesis is coherent, but the interface currently overstates the certainty and completeness of the information it presents.** This matters disproportionately for a passive monitoring product: if a user stops checking alternative sources because they believe the monitor is working, a silent failure is itself a failed user outcome.

There is good reason to retain the existing concept rather than redesign it around a generic travel search. The sentence composer, explicit rule preview, per-watch target, baseline distinction, date-specific signal and group view form a coherent product language. The synthetic prototype is useful for establishing interaction and testing ideas without data costs. The choice of simple private-repository operation is defensible for the named owner, despite substantial setup burden for anyone else.

The most significant problems are not aesthetics or missing sophistication:

| Priority | What changes the release decision | Evidence |
|---|---|---|
| 1 | The user cannot reliably distinguish a saved intent from verified unattended monitoring and notification delivery. A saved local watch can be active with no key, no scan and no schedule. | PM-001; E5; live delivery unverified |
| 2 | “Worth booking now” can surface an old confirmation after a failed scan; candidate markers do not distinguish qualifying estimates from rechecked, itinerary-compliant deals. | PM-002; E6, E7 |
| 3 | A group ranking can compare a hotel-only two-night cost to business flights for a different trip length and origin. | PM-003; E3 |
| 4 | The price/itinerary proposition does not consistently disclose what is and is not verified: one-adult fare, assumed room availability, outbound-only duration and selected hotels. | PM-004; D1 and source |
| 5 | Several interaction and accessibility issues can make the product hard to correct or interpret without falling back to developer tools or documentation. | PM-005–012 |

**No S0 issue is substantiated.** A missed or misleading travel deal is important, but this application does not transact, and available evidence does not establish severe irreversible harm. The distinction between S1 blockers and S2 friction is deliberate.

The outstanding evidence gap is not solved by a prettier interface: **can Trip Watch find trips the intended person would genuinely book, accurately, early enough to act, and with incremental value over existing free alerts?** The product's own six-to-eight-week experiment is a credible starting hypothesis, not established demand. An actual email received on a real scheduled run is an operational activation milestone; a real incremental useful alert is the meaningful first-value event.

### 1.3 Release recommendation

- **Synthetic demo:** continue using internally as a learning artefact. It is explicitly labelled synthetic.
- **Unattended private pilot:** remediate or contain PM-001–004 and verify release conditions in §11 first. A supervised, manually cross-checked validation session can proceed immediately without relying on alert coverage.
- **External self-service alpha/beta:** not approved. Beyond the private-pilot gates, a complete accessible browser walkthrough, reliable onboarding, and evidence from the intended cohort would be required. A hosted app, richer booking system, calendar integration and general travel-agent functionality are not prerequisites for the private experiment.

This is a product decision, not a conclusion about code quality, security, infrastructure, financial viability or market fit.

## 2. Product model and assumptions

### 2.1 Product hypothesis and users

| Element | Working interpretation | Evidence and confidence |
|---|---|---|
| Primary audience | One technically comfortable, value-sensitive traveller (possibly arranging trips with friends or a partner) with flexible dates and known desired destinations | Explicit one-person focus [D2:20]; technical setup [D1:12–31]. High for single-user; medium for technical comfort |
| Primary job | “When I know the kind of trip I want but can flex the dates, tell me when I can take it at an attractive price without continually checking search sites.” | D1:3–4; D2:7–18. High |
| Secondary jobs | Compare substitutable destinations; monitor a personal target; review a weekly snapshot and amend or pause intent | D1:36–86; D2:13–18. High |
| Channels | Local desktop web UI, email delivered through GitHub issue notifications, GitHub Actions form (including phone), CLI and status file | D1:36–67, 116–118. High for design; delivery/runtime on private copy unverified |
| User roles | Owner/operator and traveller are the same person; no independent accounts or group members have a product role now | D2:20, 55, 72; D1 setup. High |
| Trip group | A collection of alternative destination watches, not a collaboration or booking group | D1:75–82. High. Do not infer group messaging or voting is implemented |
| Geography and monetary defaults | London/all airports, GBP, UK locale, rolling 10–330 days until departure | [D3:5–16]. High; individual origin and date overrides exist |
| Frequency | Week-by-week monitoring and weekly digest; timeliness valued over daily engagement | D1:36–39, 88–96. High |
| Value proposition | Personally suitable trip, not just a cheap route; explainable relative or target price; compare optional flight + hotel | D2:7–18. High as intended proposition; market demand/accuracy unverified |
| Maturity | Synthetic prototype preparing a controlled live pilot | D2:22–31, 46–49. High |
| Activation | A valid watch, correct resolved trip, successful baseline/estimate scan **and proof the intended notification path works** | Reviewer definition, not an existing metric. High rationale |
| First value | A genuine, still-actionable offer fitting the traveller's stated constraints, with a convincing price signal | Inferred from D2:30–31. Medium until live research |
| Retention | Continued appropriate reliance on alerts for relevant watches; pause/removal for trips no longer wanted is a success, not necessarily churn | Reviewer inference; medium |

### 2.2 Product boundary

In scope: creating and maintaining standing searches, pricing interpretation, alternative-destination comparisons, activation and monitoring state, notification content, user control, and handoff to booking elsewhere. Product-visible consequences of errors and missing states are in scope.

Out of scope: booking transactions, travel-seller model, commercial strategy, privacy/legal certification, exact supplier accuracy absent live tests, security implementation, back-end architecture and code standards. No collaboration, continuous monitoring, native mobile app, Avios, package comparison or complete accommodation-market coverage is assumed to exist. The “moonshots” in `idea.md` are hypotheses, not committed features.

### 2.3 Journey model

| Stage | User intent | Touchpoint | Success signal | Main failure mode |
|---|---|---|---|---|
| Discover | Understand why to use this instead of recurring search | README, demo | Can explain constraint-based watch and synthetic nature | Vague product promise outside documentation |
| Activate | Enable background checks and email | Private copy, configuration, local web UI | Scheduled check completes; notification received | Intent saved but monitoring not running |
| Compose | Express a specific trip and target | Add a search, rule preview, more options | Intent matches displayed effective rules and input assumptions | Hidden origin/window/coverage, incompatible dates |
| Confirm | Ensure trip/city and monitoring are correct | Current searches, status, first digest | Resolved origin/destination and actual status clear | Silent mis-resolution / unclear scan state |
| Wait | Rely on monitoring without opening app | Scheduled scans, weekly email | Freshness, budget, successful delivery are verifiable | Failure/stale results presented as current |
| Decide | Determine whether a quote is worth pursuing | Alert, group ranking, chart/table | Correct price basis, dates, constraints, freshness and next action | Miscomparison / estimate mistaken for confirmed offer |
| Manage | Adjust criteria as preferences change | Settings, pause/resume/remove, GitHub form | Changes are reversible/clear; others unaffected | Recreate watch; bulk overwrite; awkward phone path |
| Complete | Verify on supplier and book independently | External search link | Can reconstruct relevant itinerary and validate actual price | Missing link/party/return details or expired offer |

These journeys are not measured funnel data.

## 3. Coverage and methodology

### 3.1 Review identity and environment

- Repository and branch established via GitHub connector; clean read-only clone of exact commit shown above. No source change, commit, issue, PR, deployment, external form, live key, real trip data or supplier request was made.
- Python 3.12.16; local demo command `python tripwatch.py ui --demo --port 8765 --no-browser` initialized its synthetic sample database and reported listening. The documented CLI demo `python tripwatch.py demo` also ran and emitted an example alert and digest.
- For repeatable state walkthroughs, ran the unmodified application's `webui.handler`, `Backend` and `seed` inside an isolated temporary directory; actual HTML and JSON responses retrieved over loopback HTTP in the same process. Additional narrowly scoped fixture tests used the real scanner and local state projection. Separate temporary root tested manual/local mode with no key. No live scan was invoked.
- A Playwright Chromium launch at intended desktop viewport 1440×900 failed: the executable's linked browser binary was absent (`/usr/lib/chromium/chromium` not found). This prevented actual rendering, browser input, mobile emulation, screenshot capture, computed-style, keyboard, zoom and assistive-technology tests. **No browser interaction is represented as tested.** Responsive breakpoints, accessibility and interface behaviour are source-inferred. Intended follow-up viewports: 1440×900 desktop, 390×844 mobile, 320 CSS px reflow, 200% text/400% browser zoom; test light/dark, keyboard and screen reader.
- The public copy deliberately does not run live scheduled scans. No connected/private-repo test was attempted because it would require creating/pushing real repository state and possibly sending notifications, outside the assignment. GitHub phone form and workflow configuration are inspected only.
- No analytics, research interviews, support tickets, live observation log or actual alert history supplied. `tests.py` is offline developer test material rather than evidence of human task completion. No prior product review was supplied.
- Read [D1] README, [D2] idea brief, [D3] preferences, [D4] HTML/CSS/JS, [D5] local web interface behaviour, [D6] alert/summary/price behaviour, [D7–D8] interaction contracts for GitHub flows. Examined only functionality users encounter; no engineering review performed.
- Compared vendor documentation of Google Flights tracking and Flight Deals on defined tasks (not live competitor usability testing); verified primary standards/guidance (see §12).

### 3.2 Evidence notation and reproduced results

**Directly observed:** execution of local app/CLI and responses. **Reproduced:** targeted controlled state/test using the real application. **Source-inferred:** UI or behaviour established from pinned source but not seen in a browser. **Research-supported:** external authoritative documentation. **Hypothesis:** unresolved product/market claim.

The source paths and line numbers below refer to the pinned commit. The evidence excerpts are included here to keep the document standalone; screenshots were impossible in this environment. Prices/dates/locations in the tests are entirely synthetic, not travel recommendations.

| ID | Evidence / descriptive state caption |
|---|---|
| E1 | Demo populated state (27 Dec 2026). GET / → HTTP 200. GET /api/state → 200, mode=demo; 101 of 240 lookups used; estimated 109/month; five watches. Cape Town 138 departure-date rows; best candidate 15–19 Apr 2027, £2,024 vs £3,264 normal (38.0% below), one current established alert. Kyoto 138 rows; best relative value £1,943, 23 Jul–7 Aug, 7.87% below; cheapest returned £1,911 (31 Jan–14 Feb); target £1,700. City weekend cheapest returned: Copenhagen £93, Porto £104, Lisbon £122. Synthetic sample, not market data. |
| E2 | New empty demo root. Empty state → no watches/alerts, 0 lookups. Attempt Rome + Athens with no group → 400 “Give the group a name…”. Repeat with group Spring, long weekend/business, long haul, Manchester, £3,500 target → 200 “Watching Rome and Athens in Spring. Scan finished: 2 new alerts.” Two watches and prices persisted. |
| E3 | Add Paris to Spring, weekend/hotel-5-star, four travellers, target £700. HTTP 200; Paris £202 lowest estimate, £203 confirmed hotel alert; Rome/Athens £2,024 flight-only estimates. Group is accepted, with disparate trip rules; ranking view source sorts only price. Apply a “Settings for all” request with group Spring and first member target £3,500 → 200 “Settings saved for Rome, Athens and Paris.” Subsequent state shows all three at £3,500, including Paris. |
| E4 | Pause Kyoto → 200 “Paused Kyoto.” Resume → 200 “Resumed Kyoto.” Scan again → 200 “Scan finished: 0 new alerts.” Used calls went 101→110; dates remained available. Remove three test group members → 200; state removes them and their current alerts. No browser confirmation timing tested. |
| E5 | Fresh local mode, no key, no remote. State shows local, has_key=false. Add Cape Town → 200 “Watching Cape Town. The first scan had a problem: Set SERPAPI_KEY before starting this page, or connect the folder to GitHub.” Subsequent watch: status=active, zero price rows, last_ok=null, error empty, no alerts, monthly estimate 17. |
| E6 | New demo Copenhagen, weekend/economy, target £500. Add returns “Scan finished: 0 new alerts.” 92/92 returned price rows have hit=true; latest successful date recorded, error empty, zero alerts. Rejection history: five “no fare within the journey-time limit” (stock Fake synthetic itinerary exceeds 5h rule). Confirms candidate vs actual confirmation distinction; demonstrates data state, not real route quality. |
| E7 | Controlled stale fixture: real synthetic successful Cape Town scan 6 Dec 2026, followed by simulated failed scan on 27 Dec (“monthly cap of 240 calls reached”). /state projection on 27 Dec still has current alert from 6 Dec, 1–5 Apr 2027, £2,063; watch last_ok=6 Dec, error present. Fixture simulated failure; no real quota incident or browser rendering tested. |
| E8 | Add Oslo with long-haul long-weekend preset and departure from=to Tue 9 Feb 2027 (the actual test selects the first Tuesday ≥40 days from run date). Preview succeeds with Wednesday–Friday rule; add returns 200 “Watching Oslo. The first scan had a problem: no usable prices returned.” Watch active, 0 rows, error present, three lookups used by attempt. Invalid target-only-without-target yields preview success, add → 400 “Set a target price, or untick …”. |
| E9 | Kyoto target-only set to £1,911. The state has three qualifying rows; best-discount row remains £1,943 (hit=false). Of the 15 top relative-discount rows, three qualify in this seed. This illustrates the headline-selection conflict; it does **not** show that all qualifying dates were hidden in this sample. |
| E10 | CLI output: sample alert “Cape Town: £2,024 per person, 35% below normal”, dates 15–19 Apr 2027, flight carrier/stops/16h50 outbound, typical range, normal c.£3,120, explicit provisional baseline with 16 comparable prices. Weekly summary opens with explicit last-scan/non-live warning, cheapest, last scan, dates, usage. No genuine email sent, received or opened. |
| E11 | Calculated sRGB contrast from [D4:4–5, 15, 25, 104] using WCAG relative luminance formula: light below/sky 2.90:1; light above/chart sheet 1.89:1; dark above/chart sheet 2.63:1; light ink/sheet 15.17:1; light soft/sheet 6.31:1; primary text/background 8.04:1 light and 8.29:1 dark. Static CSS calculation, not computed-style/visual inspection. |

Note: the E8 single-date test selected a future Tuesday programmatically; the specific date is included for reproducibility of the scenario, not a user-entered itinerary. Fixture data and timing are environment-specific.

### 3.3 Surface and accessibility coverage

| Surface | Evidence coverage | Untested / follow-up |
|---|---|---|
| `/#searches` (default), `/#new` | Served HTML + source hierarchy and routes; populated/empty local data states (E1,E2) | Visual hierarchy, browser history/back scroll, actual touch/error states, native date/select controls and rendered focus |
| Card chart, best-dates table, group table | Source logic + actual returned rows (E1,E3,E6–E9); CSS contrast calculations | Pointer/keyboard trace, screen reader announcements, 320px reflow, readability in real browsers and chart density |
| Create/validate/scan/settings/pause/resume/remove | Local synthetic HTTP responses and state persistence (E2–E9) | Browser submission, focus restoration, cancellation, double-click/race, confirmation and interruption; connection failure handled in source |
| Demo/connected/local modes | Demo and no-key local; connected copy source only | Real setup, permissions, scheduled run, sync errors, provider/network failure, disable schedule, notification preferences |
| Alerts, summary, status file | CLI demo content; seeded outbox/state; source for confirmation, summary and failure logic | Real email delivery/format/link handoff, mobile email reading, stale and missed notifications |
| Phone GitHub Actions form | Workflow fields and README read | Actual mobile access, navigation, action errors and runner completion; no real form submitted |
| CLI | Synthetic demo executed | Other CLI workflows not exercised through command line; source only |
| Accessibility | Semantic source audit: heading/landmarks, native details/buttons, names/labels, tabindex, chart semantics, status, focus CSS, contrast | Browser/assistive tech and exhaustive WCAG checks. No formal AA conformance claim |

System feedback, dark mode, mobile media query at 600px, disabled buttons, empty/error text, and onblur/keyboard handling are present in source. These are positive design signals, not test passes.

## 4. Journey assessment

Status applies to the explicitly listed verification layer; “Pass (state only)” is not a browser pass. Essential unobserved journeys are marked Not tested rather than silently passed.

| ID | User outcome and entry | Task sequence | Outcome | Pain / recovery / findings |
|---|---|---|---|---|
| J1 | Learn value and safely try it; README | Read pitch → launch demo → get sample results | Pass (local launch/state); browser Not tested | Synthetic price label in header from source; setup remains documentation-led. PM-001, PM-009 |
| J2 | First genuine watch and notification; README/local UI | Create private copy, set key, add watch, check resolved route, receive scheduled email | **Not tested** live; **Fail** if saved-with-no-key is mistaken for functioning watch (E5 state) | Error is returned, but active status and no durable error; footer setup note. PM-001, PM-004, PM-009 |
| J3 | Create compatible group of watches; Add a search | Enter Rome/Athens → group required validation → enter Spring → save → scan | Pass (E2 state) with friction | Group requirement communicated by preview and add error; no browser test; incompatible subsequent joins possible. PM-003, PM-008 |
| J4 | Express date and price constraints; More options | Set departure dates and target-only | Friction / Fail for impossible weekday window (E8) | User must remove/re-add corrected watch; target-only error on save. PM-005, PM-008, PM-009 |
| J5 | Compare alternative destinations; Current searches | Open group → cheapest pp list → decide → expand destination chart | Fail (comparability, E3 + UI projection) | Can inspect nested cards, but ranking lacks comparable scope. PM-003, PM-004 |
| J6 | Distinguish and act on a real offer; alerts | View alert, verify itinerary/party and price, open provider | Friction (synthetic content/state); actual handoff Not tested | Good sample baseline and dates, no real link in Fake. Stale/candidate signal misleading. PM-002, PM-004, PM-010 |
| J7 | Maintain a watch; Settings/Scan now/Pause/Resume | Change target → pause → resume → trigger refresh | Pass on state (E4,E9); editing trip criteria unavailable | Rescan uses calls; pause/resume and settings feedback; no proof unattended resume or notification. PM-001, PM-005, PM-007, PM-010 |
| J8 | Manage a group's rules safely | Open Settings for all, enter target → save | Friction / Fail to preserve unrelated mixed settings (E3) | First member's values apply to all; explicit copy says applies to all, but no per-field selection or mixed state. PM-006 |
| J9 | Stop watching | Two-click remove → app state and alerts removed | Pass (remove endpoint E4); confirmation browser Not tested | Source requires repeated click within 4s, no explicit cancel/undo; pause reversible. PM-012 |
| J10 | Review information non-visually or with keyboard; chart/table | Tab through controls → read dates → inspect alternate table | Not tested | Source names and keyboard arrows positive; chart dynamic values not programmatically announced, table only 15; contrast concerns. PM-011, PM-012 |
| J11 | Stay informed on mobile; phone/email | Open digest, change watch via GitHub form | Not tested | Manual IDs and external Actions surface; acceptable owner-only shortcut, not polished consumer channel. PM-013 |
| J12 | Know when monitoring or prices fail | Scan missing key, zero qualifying itinerary, quota failure | Fail / friction (E5–E7) | Need clear persistent mode/health and actionable result states. PM-001, PM-002, PM-007, PM-008 |

## 5. Product scorecard

Anchors: 0 absent/unusable; 2 severe deficiencies; 4 major gaps; 6 adequate with substantial improvement needed; 8 strong/coherent; 10 exceptional evidence-backed quality for the release stage. Scoring is against an owner-operated prototype preparing its first live pilot. No market validation is inferred.

| Domain | Weight | Score / 10 | Basis and confidence |
|---|---:|---:|---|
| Product definition/value proposition | 15% | 7 | Clear documented audience, job, staged validation and differentiation; live usefulness and in-product explanation not established. Medium-high |
| Information architecture/discoverability | 10% | 6 | Two primary routes, contextual cards/groups/settings plus table; critical status/settings hidden. Source-only hierarchy, not browser-verifiable ease. Medium |
| Core workflows/interaction design | 25% | 4 | Real synthetic creation/manage behaviours work; error, incompatible dates, false candidate and group decision failures; live passive loop unverified. Medium |
| Visual hierarchy/design coherence | 10% | Not assessed | Intentional CSS, restrained palette, responsive rules and clear source headings; no render/device evidence for a defensible visual score. |
| Accessibility/inclusive design | 15% | Not assessed | Specific source-based contrast and semantic issues substantiated, but no keyboard/reflow/AT interaction evidence. Not N/A; cannot grant assurance. |
| Content/comprehension/user trust | 10% | 4 | Helpful normal/threshold copy, strong digest caveats; misleading current recommendation, price basis and group unit ambiguity. High for specific states, medium overall |
| Product completeness/user-visible quality | 10% | 4 | Offline prototype useful but no verified central schedule→email→action loop; reproduced stale/failed/missing-key states. Medium-high |
| Product measurement/learning | 5% | 5 | Strong falsifiable experiment proposed in the brief, status and scan/alert/rejected records; no actual usefulness outcomes or matched comparator results. Medium |

**Weighted evidence coverage: 75%** (weights of domains assessed provisionally, 15+10+25+10+10+5). The remainder is not assessed, not silently assigned zero or renormalised as N/A. No domain is genuinely inapplicable. The arithmetic contribution of assessed domains is `0.15×7 + 0.10×6 + 0.25×4 + 0.10×4 + 0.10×4 + 0.05×5 = 3.70` points out of the 7.50 points represented by those weights. **Overall score withheld**: the reviewer requires at least 85% domain coverage *and* evidence of the essential live alert journey before a meaningful aggregate. Coverage is domain-weight accounting, not the percentage of test cases passed. The categorical release blockers supersede any numerical score.

## 6. Consolidated findings register

Severity: S0 critical, S1 high, S2 medium, S3 low, S4 informational. Reach describes an affected scenario/cohort, not estimated population size. Effort is indicative product/design delivery complexity; engineering estimates are not provided. Ordered by severity, then outcome consequence and confidence.

| ID | Severity | Confidence | Category | Journey | Finding | Location | Effort | Blocking |
|---|---|---|---|---|---|---|---|---|
| PM-001 | S1 | High | Activation/trust | J1–2,J7,J12 | Saved watch is not verified monitoring | Mode/header/status; first add/digest | M | Yes |
| PM-002 | S1 | High | Decision quality | J6,J12 | Stale offers and unconfirmed candidates lack clear state separation | Alerts, chart, card | M | Yes |
| PM-003 | S1 | High | Group decision | J3,J5 | Mixed-scope groups produce misleading price rankings | Group table/digest | S–M | Conditional: group comparison enabled |
| PM-004 | S1 | High | Price trust | J2,J5,J6 | Quote scope and itinerary limits are not sufficiently evident at decision point | Add, card, alert, email | S–M | Yes: disclose or narrow scope |
| PM-005 | S2 | High | Core interaction | J4,J7 | Impossible or changed trip constraints require recreation | Add and settings | M | Conditional: validation before pilot |
| PM-006 | S2 | High | User control | J8 | Bulk settings use first member's values and can overwrite differing targets | Group settings | S–M | Conditional: group bulk edit enabled |
| PM-007 | S2 | High | Monitoring/budget | J7,J12 | Lookup estimate omits live checks; cost and scan interruption unclear | Preview, header, scan | S | Conditional: budget status before pilot |
| PM-008 | S2 | High | Forms/error recovery | J3–4,J12 | Preventable form errors deferred; result states are vague | Composer, form preview, status | S | No (except impossible date gate PM-005) |
| PM-009 | S2 | High | Comprehension | J1–4 | Effective origin, coverage and resolution insufficiently visible | Composer, card, status | S | Conditional: route confirmation |
| PM-010 | S2 | High | Choice architecture | J5–7 | Best-value and cheapest/target criteria compete in headline and table | Card/chart/table | S–M | No |
| PM-011 | S2 | High (specific static check) | Accessibility | J10 | Graph/data contrast and placeholder/focus risks | CSS/chart | S | Conditional: external alpha; fix now if feasible |
| PM-012 | S2 | Medium | Accessibility/control | J9–10 | Dynamic focus/status and chart-accessible alternatives incomplete | Render, keyboard chart, remove | M | Conditional: external alpha; targeted validation now |
| PM-013 | S3 | Medium | Cross-channel usability | J11 | Phone edit path uses technical identifiers and asymmetric controls | README/GitHub form | S | No |
| PM-014 | S4 | High | Learning | All | No evidence of incremental useful-alert outcomes yet | Idea, scan/status records | S | No as feature defect; pilot proof is separate gate |

## 7. Detailed findings and product-review comments

### PM-001 — Separate creating a watch from verified ongoing monitoring

- **Severity:** S1
- **Confidence:** High
- **Evidence type:** Reproduced (no-key local state); Source-inferred (connected setup/status); direct delivery unverified
- **Category:** Activation, status, trust
- **Affected user and journey:** New/returning owner who expects alerts while away from laptop; J1, J2, J7, J12
- **Location:** `/#new`, `/#searches`, header/footer, README setup, connected scan flow and notifications [D1:12–43,88–96; D4:52–79,129–141,151–152; D5:134–141,163–179]
- **Environment:** Isolated local no-key state (E5); private/connected mode not tested; no viewport render
- **Applicable principle or standard:** NN/g H1 system status, H9 recovery; ISO usability in context; GOV.UK service standard points 2,3
- **Reach:** All new users in manual/no-key or unverified connected state; actual proportion Unknown
- **Estimated remediation effort:** M
- **Release-blocking:** Yes for unattended pilot; demo/manual supervised validation exempt

**Expected outcome.** The owner should immediately know whether a watch has been saved, whether monitoring is configured, whether the first successful scan happened, when the next scan is due, and whether the email channel is confirmed. The activation definition must not be “watch added”.

**Observation and evidence.** E5 returns a success-shaped result with both “Watching Cape Town” and a first-scan failure, then persists an active watch with no prices, no last good scan and an empty per-watch error. Source cards show no prices and “Scans only when you press Scan now”; the no-key/scheduling warning is at the bottom of the current searches page. The README describes an involved private copy+key setup and a GitHub notification preference prerequisite. Connected scan dispatch says it started; there is no evidenced receipt acknowledgment in the page. `issue create` success is not recipient delivery. Source also quietly catches periodic state-refresh errors. The scheduled and actual email journeys are untested, not shown to fail.

**User impact and product analysis.** A user may mistake successful persistence for successful activation, stop monitoring elsewhere and miss the event they delegated to the product. For a command-line-literate owner, setup docs are acceptable, and retaining a saved watch despite missing key is desirable. The defect is the lack of a durable, actionable distinction, not the existence of technical prerequisites or the decision not to host.

**Recommended change.** Keep the existing simple setup and two routes; put a persistent mode/health summary near the header and clear state per watch. A connected pilot should explicitly verify one received first-run digest/test email (manual confirmation acceptable; do not pretend issue creation proves receipt). Put the next action on the surface where the user notices the problem.

| State | Suggested user-facing copy and action |
|---|---|
| Demo | “Synthetic demo · not tracking real prices.” Explain how to start a private live pilot. |
| Manual, missing key | “Saved locally · monitoring off · no price key.” Link setup steps; disable or explain Scan now. |
| Manual, ready | “Manual only · runs when you scan; no background alerts.” |
| Connected, pending | “Watch saved · first scan pending”; show last check/next update and troubleshooting. |
| Connected, scan verified, email unconfirmed | “Prices checked · email receipt not yet confirmed”; user verifies receipt. |
| Healthy | “Monitoring on · last successful scan [time] · next due [date]”; show notification channel status. |
| Failed/overdue | “Monitoring delayed/failed · last good scan [date]” with cause and recovery; do not present as healthy. |

**Acceptance criteria and validation.** No-key and manual modes explicitly communicate no unattended monitoring before/after add and after reload. Healthy mode requires recent good scan, not merely saving or dispatch. Simulate first scan failure, missed check, sync failure, budget cap, failed/disabled delivery and recovery. In a private tester-owned copy, record a scheduled run, correct provider/resolved watch, notification received, and a subsequent run while local page is closed. Proposed pilot success criterion: owner can identify current mode and next required action without consulting logs in each state; no measured baseline yet.

**Reviewer comment:** Treat saved intent, successful scan, scheduling and received notification as separate user-facing states. An active watch must never imply that monitoring or email has been verified.

### PM-002 — Distinguish estimates, rechecked deals and stale confirmations

- **Severity:** S1
- **Confidence:** High
- **Evidence type:** Reproduced (E6, E7), Source-inferred (rendering)
- **Category:** Price interpretation, feedback, trust
- **Affected user and journey:** Traveller selecting an itinerary or delegating price search; J6,J12
- **Location:** Alert section “Worth booking now”; watch chart legend/tooltip; watch health and rejected candidates [D4:77,99–112,129–140; D5:57–83,90–104; D6:382–477,557–571]
- **Environment:** Synthetic Copenhagen target test, controlled stale Cape Town fixture, local state projection; no browser/live supplier
- **Applicable principle or standard:** NN/g H1,H2,H5; accurate system feedback and terminology
- **Reach:** Users interpreting qualifying estimates or viewing an old alert after a missed/failed scan; actual frequency Unknown
- **Estimated remediation effort:** M
- **Release-blocking:** Yes, before relying on action signals

**Expected outcome.** The user should distinguish a calendar-based estimate from a price rechecked for a specific itinerary and from an expired/stale confirmation. A candidate that fails a trip rule should not be encouraged as a verified deal.

**Observation and evidence.** E6: 92/92 Copenhagen price rows qualify on target, no current alerts, five live-check rejections for journey time, and a successful scan state. This is a synthetic supplier fixture, not evidence that Copenhagen lacks flights. UI source renders `hit` markers and a legend “Low enough to alert”; it has no per-date confirmation state in the projected prices. Rejected checks are in status file, not the chart. E7: 21-day-old successfully checked Cape Town alert is returned as current after simulated later cap failure. Current alert filtering uses last price estimates and threshold match, not age since successful recheck/monitoring health; render labels it “Worth booking now” with a confirmation date. Source distinguishes “Price confirmed [date]”, which helps but does not neutralise headline urgency.

**User impact and product analysis.** The user could waste time on noncompliant candidates or rely on a stale recommendation that cannot be booked. Even accurate fresh prices can change after verification; the product should communicate time and uncertainty rather than promise availability. The live recheck step is a major strength to preserve. The chart can legitimately show unverified estimates, but a state taxonomy is required. The absence of new alerts is also not proof that there were no cheap trips; checks are finite.

**Recommended change.** Introduce explicitly separated states: estimate (not checked), qualifying estimate, verified at [timestamp/date], check failed/unavailable, superseded/stale (last seen). Rename section to “Recently rechecked offers” and move stale results into a clearly labelled history/previous results treatment rather than assertion of current worth. A small sentence under chart explains duration, room and fare checks apply when actually rechecked. Include rejection reason summary (“5 candidate dates checked; none met journey time”) without turning the product into a debug console. If a fresh check is requested, disclose lookup consumption.

**Acceptance criteria and validation.** E6: chart identifies candidates as unchecked or failed, no verified-offer recommendation; state describes consideration/rejections. E7: later failure and 21-day age remove offer from current actionable list or unambiguously mark stale; age threshold explicitly defined, pilot tuned against observed volatility, and exact last confirmation visible. Fresh and rejected dates have a keyboard-accessible equivalent. Check target-only, no-normal and partial/supplier-failure states. User can explain which offer is rechecked and which needs verification in a task test. Proposed guardrail: no stale or failed candidate presented as confirmed current.

**Reviewer comment:** Retain calendar estimates and rechecks, but expose confirmation/freshness as distinct decision states and never recommend a stale or failed candidate as a current actionable offer.

### PM-003 — Preserve comparability within destination groups

- **Severity:** S1
- **Confidence:** High
- **Evidence type:** Reproduced (E3), Source-inferred (ranking presentation)
- **Category:** Information architecture, comparison, decision trust
- **Affected user and journey:** Owner choosing between alternate destinations for one trip; J3,J5
- **Location:** Add a search group autocomplete, individual Settings, group card and digest [D1:75–82; D4:120–125,136–140; D5:134–161; D6:210–239,520–526]
- **Environment:** Isolated demo Spring group; three synthetic destinations; no browser
- **Applicable principle or standard:** NN/g H2,H4,H5; comparable alternatives support decision effectiveness (ISO 9241-11)
- **Reach:** Any group with inconsistent origin, trip length, category, dates, party or relevant constraints; prevalence Unknown
- **Estimated remediation effort:** S–M
- **Release-blocking:** Conditional: yes if group comparison is part of pilot; disable misleading ranking otherwise

**Expected outcome.** Group rank should answer “Which alternative destination best fits this same trip and price budget?” Only comparable cost scope and constraints should appear in a headline rank.

**Observation and evidence.** E3 accepts existing group Spring containing Rome/Athens business flights, 4–5 days, Manchester origin, and Paris five-star hotel-only, 2–3 days, four travellers. Paris has a ~£202 per-person estimate; Rome/Athens £2,024 each. Source ranks price numerically, shows destination, cheapest per person, dates and relative normal, and omits category/party/origin in main table. Weekly group table also ranks by price without scope. “Add a destination” pre-fills first group watch, a useful shortcut, but arbitrary new/renamed group memberships remain possible. “Best value” considers greatest discount separately (not necessarily same as cheapest).

**User impact and product analysis.** Paris appears cheapest even though the scope is radically different. This is not a rounding issue or merely visual preference; it changes the apparent answer to the group's primary job. A valid counterexample is a user who intentionally groups unlike trips, e.g. “2027 ideas”. Such grouping can remain, but should not be called a comparable decision ranking. Equal date windows need not imply identical dates; flexible alternatives legitimately differ in dates.

**Recommended change.** Define a comparison contract. For the default “alternative destinations” group, show shared scope and allow destination to differ. On join or move, surface differences (origin, included components/class, trip duration/weekday rule, travellers, time window, airline/direct, overnight assumption). For mismatched items either ask to use matched criteria/create a separate group, or switch to a labelled “collection” with no winner and show each scope. No need for a new group-management system. Mirror in digest. Label absolute cheapest and largest relative discount independently.

**Acceptance criteria and validation.** E3 cannot present Paris as the cheapest equivalent full alternative to business flights. Group comparison shows shared assumptions, unit and date range above table; mixed groups label scope per row and suppress misleading winner or reject join with recovery. Moving watches/adding destination preserves intentional constraints. Verify same-scope groups still rank by a meaningful price measure and compare multiple destinations with individual targets. Pilot task: correctly identify what each price includes and which alternative wins on given budget.

**Reviewer comment:** A group should only rank like-for-like trips; if the watches are not comparable, disclose differences and stop implying that the lowest partial price is the best overall choice.

### PM-004 — Make quote coverage and itinerary limits explicit where decisions happen

- **Severity:** S1
- **Confidence:** High
- **Evidence type:** Source-inferred, supported by reproduced price/party state and synthetic email (E1,E3,E6,E10)
- **Category:** Content, comprehension, trust
- **Affected user and journey:** Traveller interpreting total or specific constraints; especially couples/party trips and business-cabin/long-haul watches; J2,J5,J6
- **Location:** Category/Travellers controls, watch headline, alerts, summary [D1:120–126; D2:13–16,56; D3:81–91; D4:57–73,130–139; D6:293–345,382–415,480–494,514–545]
- **Environment:** Source walkthrough and synthetic state/email, no real fare, seats, room or booking verification
- **Applicable principle or standard:** NN/g H2,H5,H6; informed decision-making; GOV.UK solve users' whole problem
- **Reach:** Party>1, hotels/combined watches, constrained cabin or return duration; prevalence Unknown
- **Estimated remediation effort:** S–M (disclosures/state); actual inventory expansion is separate L+
- **Release-blocking:** Yes unless scope explicitly limited to solo and transparent estimate/verification basis

**Expected outcome.** A person understands what a displayed GBP amount covers, which travellers/itinerary segments were actually checked, and what still needs independent verification.

**Observation and evidence.** README candidly states one-adult airfare, no larger-party seat check, mixed-cabin risk, outbound-only duration, pinned hotels rather than the market. UI allows 1–9 travellers, suggests per-person thresholds, and displays large unqualified amounts in card/alert. Category names “standard trip” and “luxury trip” map to economy + 4-star and business + 5-star respectively, but those components are not explicitly explained in sentence/preview. Source checks flight availability for one adult, hotel calendar and confirmation at up to two adults, scales room costs by assumed rooms per group; room inventory for all rooms is not established by that check. Confirmation checks outbound journey time, not return timing or all cabin segments. Email alert headline per person and detail breakdown are helpful, but no consistent seat/return/cabin caveat; a hotel-only alert can lack a provider link. E3 accepted four people on hotel-only watch. E10 sample flight details include outbound journey, not exact return itinerary.

**User impact and product analysis.** A price “per person” for four may not represent four seats/rooms actually available; business-cabin or time fit may not hold across the round trip. The owner is technically sophisticated, but should not have to remember README caveats at purchase-decision time. “Flight + hotel” can be helpful even as estimate, not a package or door-to-door total. The issue is the claim/understanding gap, not absence of full live inventory support at prototype stage.

**Recommended change.** Explicit currency and unit next to each headline/digest figure: e.g. “£1,943 / person · flight + selected hotel estimate · 2 travellers (assumed shared room)”. Show a compact coverage summary in composer and alert: what category includes, flight price based on 1 adult, room estimate, outbound checked only, return/cabin/party availability to verify. For combined categories do not claim market-wide cheapest or package. If the pilot is intended solo only, limit or annotate party size rather than building multi-seat supplier queries now. For offers, provide date, origin, exact price check time where known, item(s), valid supplier handoff when available, or clear manual-search instructions when not. Preserve honest baseline and separate provider confirmation.

**Acceptance criteria and validation.** Test flights-only, hotel-only, standard/luxury, one/four travellers and mixed-carrier/long-haul. Same unit/scope appears in preview, card, group and email; budget target basis obvious; no presentation of party-wide availability unless checked. User identifies caveats without README. Independently reconstruct 5–10 live candidate offers in a later permitted pilot, compare against actual supplier and document discrepancy/constraint failures; proposed criterion: no undisclosed mismatch of quoted package scope or party availability.

**Reviewer comment:** Put price units, included components and unchecked itinerary/party assumptions next to the amount and action. A rechecked one-adult quote is not a confirmed trip for the whole group.

### PM-005 — Support correcting a trip and prevent impossible date windows

- **Severity:** S2
- **Confidence:** High
- **Evidence type:** Reproduced (E8); Source-inferred (settings scope)
- **Category:** Core workflows, error prevention, editability
- **Affected user and journey:** New watch with narrow dates or returning traveller whose destination, origin, schedule, cabin, trip or airline changes; J4,J7
- **Location:** Composer More options; Settings; add/window rules [D2:53; D4:61–73,114–117,148–151; D5:143–161; D6:154–208,330,456–475]
- **Environment:** Synthetic local add and state, source review
- **Applicable principle or standard:** NN/g H3,H5,H9
- **Reach:** Users updating trip intent or selecting dates incompatible with weekday/lead-time rules; frequency Unknown
- **Estimated remediation effort:** M
- **Release-blocking:** Conditional: reject impossible/date-conflict watches before pilot; richer edit/clone may follow

**Expected outcome.** Effective date constraints are validated before the user starts a watch; correcting a saved trip does not require remembering/re-entering every field or risking loss of alert settings.

**Observation and evidence.** E8 uses a Tuesday-only departure with a Wednesday–Friday preset. Preview returns the rule, but add succeeds, consumes three lookups and persists a watch with “no usable prices returned”. The window check tests nonempty range, not whether any valid trip pairs exist. Source Settings changes threshold/target/group, not destination, date range, origin, traveller count, trip type, category, airline, hotels or scan cadence. `idea.md` already acknowledges editing as future work. Remove/add is documented/reasonable but not a straightforward edit; a new watch resets identity (historic route prices may remain reusable).

**User impact and product analysis.** The failure message looks like a supply problem instead of a logical conflict. Recreating a multi-field watch is friction when plans change; a full arbitrary edit may alter what is comparable and whether existing history reflects the revised watch. Thus avoid a naïve destructive update; distinguish threshold tweaks from changing the monitored trip.

**Recommended change.** Compute and display feasible departure/return patterns inside the actual window before save; if none, tell which rule conflicts and suggest a date range or trip type. Add “Edit trip” or at least “Duplicate and adjust” with entire current configuration pre-filled; show consequence of changes to baseline/alerts. Explicit confirmation if replacement stops the original; avoid sacrificing existing watch until new intent validates. Keep per-watch threshold settings lightweight.

**Acceptance criteria and validation.** E8 fails validation before lookups with actionable date/weekday warning; valid narrow window succeeds; date outside 10–330-day horizon states exact limitation; clearing dates restores default. Edit/duplicate retains origin, travellers, category, airline, hotels, dates, cadence and target unless explicitly changed; cancellation preserves prior watch. If history is reset, explain why and display provisional state. Verify reactivation and no duplicate alerts from unintended copies.

**Reviewer comment:** Validate that the requested date range contains a feasible trip before scanning; let the owner correct a saved intent without rebuilding it from memory.

### PM-006 — Make bulk group settings intentional and non-destructive

- **Severity:** S2
- **Confidence:** High
- **Evidence type:** Reproduced (E3), Source-inferred (form initialization)
- **Category:** User control and error prevention
- **Affected user and journey:** Group owner editing one rule while member targets differ; J8
- **Location:** “Settings for all” [D4:114–117,125; D5:143–161; D6:601–604]
- **Environment:** Three-member synthetic group, differing per-watch targets
- **Applicable principle or standard:** NN/g H3,H5,H6
- **Reach:** Groups with mixed threshold/target values; frequency Unknown
- **Estimated remediation effort:** S–M
- **Release-blocking:** Conditional: contain if bulk edits allowed during pilot

**Expected outcome.** A bulk edit changes only fields intentionally selected by user; existing heterogeneous targets are not quietly homogenised.

**Observation and evidence.** Group form starts from first member's threshold/target/group values and submits all fields for all IDs. It does explicitly state saving applies to all destinations. E3 shows £700 Paris changed to £3,500 by group request using first member's target. A user changing only the group name or savings could unintentionally change targets. Blank settings also mean reset, not “leave unchanged”; README's “anything you leave out is unchanged” applies to CLI, not this form. UI context is not enough to reveal which member values differ.

**User impact and product analysis.** Can significantly loosen or tighten alerts and distort the passive-messaging experience; recoverable if user knows original settings. Explicit all-member copy is a positive aspect. If every setting is intentionally shared, using defaults is reasonable; heterogeneous members need mixed state disclosure.

**Recommended change.** Display “Mixed” where member settings differ; default to “leave unchanged” for each editable field. Select fields to apply; preview before save, e.g. “Change target on 3 watches; 1 previously £700.” Keep separate explicit reset-to-category. If PM-003 enforces comparable groups, per-watch targets may still legitimately differ.

**Acceptance criteria and validation.** With £3,500/£700 targets, renaming group or changing saving leaves both target values intact. Explicit “set target for all” changes only selected value after summary; reset is separate, cancel leaves unchanged. Confirm persisted settings reflect intent and no unrelated changed fields. Test mixed values and 1-member group.

**Reviewer comment:** Bulk settings should expose mixed member values and change only fields explicitly chosen; never silently copy the first destination's full config to the rest.

### PM-007 — Present lookup cost and delayed-monitors context honestly

- **Severity:** S2
- **Confidence:** High
- **Evidence type:** Source-inferred, supported by runtime (E1,E4,E7)
- **Category:** Cost comprehension, reliability
- **Affected user and journey:** Owner running several watches, combined trips or frequent manual refresh; J7,J12
- **Location:** Rule preview, monthly lookups used, Scan now, status file [D3:10–16; D4:96–98,129–141; D5:85–88; D6:145–151,176–182,438–475,557–560,582–583]
- **Environment:** Demo capacity/call counts, source; no supplier billing observed
- **Applicable principle or standard:** NN/g H1,H5; accurate resource expectation
- **Reach:** All users planning lookup budget; particularly large/frequent/combined watches; actual frequency Unknown
- **Estimated remediation effort:** S
- **Release-blocking:** Conditional: explain material capacity/overdue states before multi-watch pilot

**Expected outcome.** User can estimate sustainable monitoring capacity, know manual scans consume finite lookups, and understand what happens when quota is reached.

**Observation and evidence.** Preview says “Uses about [N] price lookups a month,” other searches use N of cap. Cost helper explicitly excludes confirmations and initial resolution; README describes up to five additional live checks per watch/scan, one call for flights or two for combined. E4 repeat Kyoto scan consumed 9 more synthetic calls even with no new alerts. Illustrative arithmetic using configured weekly cadence 30.4/7: a 4-call flight calendar is c.17/month before rechecks; up to 5 extra checks implies up to c.39/month at the same cadence if each scan exhausts them (plus first resolution, no guarantee all are used). A combined 9-call base can reach c.82.5 with 10 extra checks each scan. Initial and actual usage vary. Source budget guard stops scanning; this is not evidence of over-billing.

**User impact and product analysis.** The owner can commit more watches than practical, underestimate cost of rechecks or believe a scan is still due normally when the cap prevents it. A precise forecast is impossible before observing hits; the UI should communicate range and known exclusions, not fake precision. Existing usage counter and warning are valuable.

**Recommended change.** Label estimate “calendar lookups approximately X/month, plus confirmations and first-time resolution”. Display likely/upper scenario based on actual known limits rather than exact predictions; show headroom before manual scan and group add. Communicate whether cap delayed scans, next eligible opportunity, and what user can do: pause lower-value watch, reduce cadence, narrow date scope, or adjust legitimate plan. No mandatory extra confirmation on every scan at ample headroom.

**Acceptance criteria and validation.** Preview distinguishes base vs maximum potential confirmations, includes grouped multiplicity, and excludes paused watches appropriately; manual scan cost explained. Simulated cap displays delayed monitoring prominently, identifies affected watches and recovery. Ensure warnings are not speculative supplier pricing or promises. Field test actual calls per watch/scan and recalibrate with measured distribution.

**Reviewer comment:** Budget is part of the user's mental model of reliable monitoring. State what the estimate excludes and make quota-related gaps visible before a watch silently becomes stale.

### PM-008 — Provide contextual validation and persistent recovery for failed inputs

- **Severity:** S2
- **Confidence:** High
- **Evidence type:** Reproduced (E2,E5,E8), Source-inferred (presentation)
- **Category:** Form interaction, errors
- **Affected user and journey:** New/returning owner making mistakes in multi-destination, target or date fields; J3,J4,J12
- **Location:** Composer preview and status, additional destination input, settings save [D4:54–73,90–98,113–117,147–152; D5:107–141; D6:222–233,594–604]
- **Environment:** Local synthetic HTTP responses; form rendering/keyboard not tested
- **Applicable principle or standard:** NN/g H5,H9; WCAG 2.2 SC 3.3.1 and 3.3.2; 4.1.3 for programmatic status where applicable
- **Reach:** Users with missing group, missing target, invalid date/window or incompatible options; proportion Unknown
- **Estimated remediation effort:** S
- **Release-blocking:** No on its own; PM-005 impossible window and PM-001 durable monitoring state are pilot conditions

**Expected outcome.** Prevent predictable invalid combinations, explain the specific field and correction, and preserve user input when submission fails.

**Observation and evidence.** E2 no group → clear add error; preview text already nudges user to name group. E8 target-only without target produces preview success and only fails on submit. Named hotels plus multiple destinations is rejected by backend (source). Main message region is top of page with status role; errors are scrolled into view but not programmatically associated with fields. Additional destination is removed after blur if empty; meaningful input retention on backend errors appears likely because clearForm runs after successful add, not errors. Settings form can be lost when act() reloads state on failure (source-inferred; not browser reproduced).

**User impact and product analysis.** Preventable save/retry cycles add friction and cause users to hunt hidden More options for a correction. Global status feedback is better than silence; native validation can cover some numeric ranges. A giant validation panel would undermine the sentence interface; contextual guidance should be minimal and timely.

**Recommended change.** Preview uses the same meaningful validation as add for dependency rules; show field-adjacent error and summary, associated labels/descriptions, expand hidden relevant options when needed. Required target appears when target-only selected, group required when >1 destination, named hotels incompatible with multi-destination group. Keep failed settings visible with current entries and a retry/cancel. Do not automatically remove an optional field in a way that confuses keyboard focus; explicit remove is fine. Distinguish “watch saved but scan failed” from rejected add.

**Acceptance criteria and validation.** Run each invalid combination; user sees exact correction before network lookups, retains input and navigates by keyboard to invalid field. On recoverable server error no unintended clear or undeclared save; cancel remains possible. Error and status updates are available to screen readers without stealing unnecessary focus. No blanket claim of formal SC conformance without browser/AT test.

**Reviewer comment:** Move predictable validation into the composer and retain recoverable form state. Error text should point to the field and correction rather than requiring trial and error.

### PM-009 — Put effective trip rules and resolved identity in the primary flow

- **Severity:** S2
- **Confidence:** High
- **Evidence type:** Source-inferred, supported by actual state fields (E1,E2)
- **Category:** Mental model, comprehension
- **Affected user and journey:** Traveller using non-London origin, destination with ambiguous name, date-specific or combined itinerary; J1–4
- **Location:** Sentence composer, hidden options, watch summary, status file [D1:28–31,98–105; D3:5–12,21–52,81–91; D4:57–73,94–98,130–134; D5:69–73,102–104; D6:241–273,557–569]
- **Environment:** Source inspection of labels/defaults and synthetic resolved state; real autocomplete untested
- **Applicable principle or standard:** NN/g H2,H6; explicit user intent
- **Reach:** All new watches; especially users overriding default origin or restrictive dates; frequency Unknown
- **Estimated remediation effort:** S
- **Release-blocking:** Conditional: confirm origin and destination before live pilot reliance

**Expected outcome.** User can read back the exact watch: where from/to, what included, actual allowed travel window, return/overnight convention and choice of hotel(s)/airports. Correcting a mismatch should not require reading status files.

**Observation and evidence.** Sentence names destination, trip, category, airline, but default origin is collapsed under More options; rule preview lists weekdays/days/stops/hours and threshold but not origin/effective rolling date window or category component details (PM-004). The app resolves first appropriate city/airport suggestion; status file lists both, but card source includes only destination resolution, despite `origin_resolved` returned by endpoint. A default window of today+10 to +330 days exists. “Long haul, overnight flight out” controls different rule/stay assumptions; not all long-haul flights are overnight. Enum categories and trip presets use plain language, a good choice, but the definitions deserve visible confirmation.

**User impact and product analysis.** Wrong origin or intended city can yield an apparently attractive irrelevant watch. User may believe departures inside next 10 days or beyond 330 days are covered. The default London and constraints suit this owner, and collapsing seldom-used controls is valid; show the effective values in read-only summary rather than adding more fields to primary sentence. Real city mis-resolution is a risk, not observed.

**Recommended change.** Add a concise effective-intent line: “From London (all airports) to Cape Town · departures 6 Jan–22 Nov · 4–5 days, Wed–Fri out, Mon/Tue back · business, max 1 stop, ≤20h outbound.” Dates example illustrative; compute actual. Highlight resolved origin+destination and properties after first scan/user lookup; offer clear correction path (PM-005), and require confirmation for ambiguous city in pilot. Explain overnight as arrival/hotel-night assumption rather than synonym of long haul.

**Acceptance criteria and validation.** Create default/Manchester origin, ambiguous city placeholder, hotel-only, combination, dates and long-haul examples; summary reflects actual effective rules and resolved identities. Real city/airport matching independently checked before watch counts as activated. Repeat after reload and edit. Users correctly identify scope and timeframe without expanding all settings or consulting README. Avoid misleading claim that resolved synthetic airport codes are real.

**Reviewer comment:** Make the effective watch legible in one read-back summary, including origin, date horizon and resolved destinations. Do not require status-file inspection to verify intent.

### PM-010 — Align the results hierarchy with the user's decision criterion

- **Severity:** S2
- **Confidence:** High
- **Evidence type:** Reproduced data-state conflict (E1,E9); Source-inferred display/sort
- **Category:** Results information architecture, comprehension
- **Affected user and journey:** Target-price or value-signal user interpreting dashboard and date table; J5–7
- **Location:** Watch card headline, group best value, “Best 15 dates as a table”, chart tooltip [D4:99–112,120–132,139; D5:90–104; D6:347–380,438–442]
- **Environment:** Stock demo Kyoto, changed target-only setting; no browser
- **Applicable principle or standard:** NN/g H2,H4,H6; explicit decision criteria
- **Reach:** Target-only or price-sensitive users; mixed baseline availability; proportion Unknown
- **Estimated remediation effort:** S–M
- **Release-blocking:** No; include with high-value pilot improvements

**Expected outcome.** “Cheapest” means lowest available estimate for the represented options; “best value” means relative discount; “matches target” means budget-qualified. User knows the active lens and can retrieve dates under it.

**Observation and evidence.** Source deduplicates to best-discount option per departure in state; card headline selects best discount, and collapses date table to 15 highest discount. E1 Kyoto headline would be £1,943, 7.87% below; cheapest returned £1,911, different dates. E9 target-only £1,911 still headlines £1,943 (non-hit), while three rows hit the target and target status copy says reached. All three made top 15 in this seed; that does not guarantee for arbitrary data. Group “cheapest” derives from already collapsed departure-date rows; cheaper alternate return/property can be discarded if its relative discount is smaller (source-inferred, not observed discrepancy in seed). Provider confirmation and alerts actually prioritise target candidates by total, a good behaviour. “Normal” can differ by date, property and sample maturity, but prominent top number and table label do not identify sort intent clearly.

**User impact and product analysis.** Ambiguous headline causes user to misread what they can afford; high-discount candidates can outrank cheaper budget-fit dates. The product deliberately emphasises *unusual* price, so default discount view is reasonable for relative-price watches, not for target-only. A full analytics dashboard is unnecessary.

**Recommended change.** Label and show two compact values: “Best discount (−X%, £Y)” and “Lowest estimate (£Z)”, with target-focused headline when target-only. Table toggle/sort “lowest price”, “largest discount”, “matches target” (or simpler single selector with appropriate default) and access to all available price dates, including non-normal candidates. Group cheapest based on full eligible returned candidate set, not selected best-discount date representation. Label provisional/established/insufficient baseline per result and explain normal in a compact disclosure. Preserve chart's relative-value insight.

**Acceptance criteria and validation.** E9 target-only headlines qualifying £1,911 with dates (label estimated vs confirmed); best discount still accessible. Test two candidates on same departure with different returns/properties and reversed price/discount ordering; cheapest never mislabels a more expensive candidate. Zero normal, target-only, no-hit and no prices have comprehensible states. User correctly finds date under target and explains largest discount versus cheapest.

**Reviewer comment:** A target-only watch should prioritise qualifying cash prices; explicitly separate cheapest, greatest relative saving and confirmed offer rather than conflating them in a “best” figure.

### PM-011 — Repair low-contrast visual encoding

- **Severity:** S2
- **Confidence:** High for the static contrast result; medium for rendered experience
- **Evidence type:** Source-inferred with reproducible numerical check (E11)
- **Category:** Accessibility / inclusive design
- **Affected user and journey:** Low-vision, colour-vision-deficient or keyboard users interpreting chart or entering destination; J10
- **Location:** CSS variables and chart encoding [D4:4–5,15,23–27,39–46,104–106]
- **Environment:** CSS colour calculation for light/dark; no browser rendering
- **Applicable principle or standard:** WCAG 2.2 AA SC 1.4.3 Contrast (Minimum), 1.4.11 Non-text Contrast, 1.4.1 Use of Color; SC 2.4.7 Focus Visible for follow-up checks
- **Reach:** Users relying on visual chart/placeholder/focus indication under affected colour settings; unknown number
- **Estimated remediation effort:** S
- **Release-blocking:** Conditional: remediate/verify before external alpha; small fixes advisable now

**Expected outcome.** Data marks and instructions are perceptible independently of colour vision and lighting conditions; actionable controls and focus are identifiable.

**Observation and evidence.** E11: light “above normal” bar 1.89:1 against white chart background, dark 2.63:1 against sheet, below WCAG's 3:1 non-text threshold where graph marks are necessary for understanding. The light destination placeholder and focus colour against the sky are 2.90:1. Placeholder font is large (source clamp 25–42 px), so 3:1 is the relevant minimum for that text if essential. Focus ring source is 3px but light contrast is borderline below 3 against sky; evaluate actual backgrounds/outline rendering. Main text and primary button contrast calculations are strong. Chart direction and circle marker already give cues beyond hue; not every bar difference relies only on colour. A table alternative partially mitigates; not exhaustive.

**User impact and product analysis.** Potential inability to perceive individual above-normal dates or the destination prompt, and less conspicuous focus in light mode. Because non-text criterion depends on necessity and available alternatives/adjacent colours, this is a specific likely gap, not an exhaustive WCAG verdict. Paused opacity and control borders merit rendered inspection, not automatic failures.

**Recommended change.** Adjust graph/placeholder palette and focus outline to exceed relevant thresholds in both modes. Keep the existing restrained blue visual identity; distinguish hit/estimate and above/below via shape, direction/labels/pattern or accessible table, not hue alone. Preserve legible body text.

**Acceptance criteria and validation.** In actual browser light/dark and high-contrast environments, verify WCAG AA text ratios (normally 4.5:1, large text 3:1) and necessary graphical/focus/control cues at least 3:1 with adjacent colours as applicable. Test zoom and paused state. Check in grayscale and with screen reader/table alternative. No formal conformance claim until complete audit.

**Reviewer comment:** Current palette has numerically low-contrast chart elements and a light-mode prompt/focus risk. Adjust tokens while preserving the design language, and validate the rendered experience against WCAG 2.2 AA.

### PM-012 — Preserve focus, accessible data retrieval and safe cancellation

- **Severity:** S2
- **Confidence:** Medium
- **Evidence type:** Source-inferred (no actual browser or AT run)
- **Category:** Interaction accessibility and user control
- **Affected user and journey:** Keyboard/screen reader/touch users operating chart, editing settings, changing route or removing watches; J9–10, J7
- **Location:** Chart, route/render/act helpers, settings and remover [D4:54,99–119,136–152]
- **Environment:** Static HTML/JS inspection; follow-up browser with keyboard/AT required
- **Applicable principle or standard:** WCAG 2.2 SC 1.1.1 Non-text Content, 2.1.1 Keyboard, 2.4.3 Focus Order, 2.4.7 Focus Visible, 4.1.2 Name Role Value, 4.1.3 Status Messages (as applicable); NN/g H3
- **Reach:** Keyboard/AT users, interruption and slow interaction scenarios; Unknown
- **Estimated remediation effort:** M
- **Release-blocking:** Conditional: external alpha accessibility must be validated; offer usable alternate data path during private pilot

**Expected outcome.** All essential decisions and changes can be made without pointing device; content and changes are announced; navigation and state refresh preserve logical focus; destructive confirmation can be read and cancelled deliberately.

**Observation and evidence.** Source has semantic nav, native inputs/buttons/details, labelled destination/trip/category, `aria-live` preview, status role, keyboard chart arrow/Escape logic, headings, table headers, visible outline, and focus restoration on Settings cancel; strong foundations. Chart uses `role="img"` and an accessible label saying arrow keys read dates, but tooltip content is visually updated and no explicit accessible dynamic announcement is present. Accessible name remains fixed; table only first 15 relative-discount rows. Actual screen-reader behaviour unverified. `act()` calls load/render that replaces list controls, potentially removing focused button/form; nav route changes title/hides sections/scrolls, but no explicit focus target. Periodic connected refresh checks focus in list, a positive precaution. Removal uses second click within 4 seconds, then resets with no explicit cancel or persistent dialog; user needing more time may struggle (do not claim SC 2.2.1 failure without full interpretation/test). Group removal already asks “Remove all N for good?”, which is useful. Actual targets, keyboard order, touch hover, reflow not tested.

**User impact and product analysis.** A keyboard/nonvisual user might be unable to retrieve arbitrary dates or lose position during editing/refresh; timed removal can be confusing. Native controls and partial table access provide viable alternatives, so current evidence supports S2 rather than presumed universal barrier. If tests show essential tasks impossible for assistive technology users, elevate S1 for that release.

**Recommended change.** Offer a complete, sortable semantic data table as the alternative to chart (PM-010); either make selected chart data available programmatically/announced or treat chart as optional visualization without misleading keyboard-access instructions. Restore focus to logical control/heading on add/save/error/remove; don't replace active forms on background refresh. Prefer explicit untimed confirmation with named affected watch(es), Cancel and Pause alternative; optional undo if history/control semantics permit. For no-price/failed states and settings error use meaningful live feedback; avoid duplicate announcements.

**Acceptance criteria and validation.** Manual browser sessions at proposed 1440, 390 and 320px; 200%/400% zoom, keyboard only, NVDA/Firefox or Chrome and VoiceOver/Safari if available, pointer and touch. Verify focus order/visibility, chart/table data access with no pointer, labels and status/error announcements, cancel/return focus, remove without timer-induced loss, no loss of work on refresh; measure 24×24 CSS px target criterion or documented spacing/equivalent exceptions (SC 2.5.8). Check WCAG 1.4.10 reflow incl. purposeful table-scrolling exception. Record actual findings rather than assuming source equals conformance.

**Reviewer comment:** Finish keyboard and nonvisual access to the actual data and maintain focus through asynchronous operations. Destructive confirmation should allow deliberate review and cancel, not depend on a short repeat-click window.

### PM-013 — Treat the phone workflow as an explicitly limited owner tool

- **Severity:** S3
- **Confidence:** Medium
- **Evidence type:** Source-inferred
- **Category:** Cross-channel usability, efficiency
- **Affected user and journey:** Owner modifying existing watch while out/travelling; J11
- **Location:** README “From a phone”, GitHub Actions form [D1:64–72,116–118; D7:4–20,55–72; D6:681–689]
- **Environment:** Form contract inspected, not submitted; no mobile device/browser
- **Applicable principle or standard:** NN/g H2,H4,H6; GOV.UK service standard channel coherence
- **Reach:** Owner using mobile GitHub workflow; Unknown
- **Estimated remediation effort:** S
- **Release-blocking:** No for named technical owner

**Expected outcome.** On the move, owner can identify the exact watch, perform supported changes and check the result without technical ambiguity.

**Observation and evidence.** Form repurposes “Destination” as a watch-ID field for update/remove/alerts. UI desktop card does not expose a user-facing ID/copy affordance in source. CLI list and STATUS contain IDs. The form shows add-specific fields for all actions; target-only toggle enables true but false is omitted in script for alert action, whereas CLI can set false; frequency not in phone form. No mobile usability evidence.

**User impact and product analysis.** Technical owner can use GitHub and STATUS; this is a practical shortcut for private alpha, not consumer-grade mobile experience. Risk of entering destination instead of ID or believing unchecked target-only will disable it. Avoid requiring hosted mobile app just for pilot.

**Recommended change.** Label form as an owner utility, document exactly which actions work and ID retrieval, add explicit action-specific instructions/copy ID and clear enable/disable/reset semantics. Keep phone email as primary travel-time decision channel. Validate by owner completing update on actual phone before relying on it.

**Acceptance criteria and validation.** A documented phone flow identifies watch ID, performs pause and target edit, turns target-only off or explains supported alternative, checks successful action/scan, and does not require irrelevant inputs. No genuine form submission during this review.

**Reviewer comment:** Make the GitHub phone form's limited capabilities and required ID discoverable, and prevent ambiguous boolean/reset semantics. Hosting is not necessary for this owner-only pilot.

### PM-014 — Measure incremental useful offers, not app engagement

- **Severity:** S4
- **Confidence:** High that evidence is absent; hypothesis regarding incremental value
- **Evidence type:** Hypothesis, research-supported framework; source-inferred instrumentation
- **Category:** Product measurement and learning
- **Affected user and journey:** Owner determining whether monitoring merits continued reliance; all
- **Location:** Brief validation plan, scan/status/alert and rejection records [D2:22–31,44–63, final order of play; D6:438–477,557–573]
- **Environment:** Documentation/source only; no telemetry/user research supplied
- **Applicable principle or standard:** Google HEART goal→signal→metric mapping; ISO 9241-11 usability outcome; GOV.UK evidence-based iteration
- **Reach:** Intended pilot owner; future users Unknown
- **Estimated remediation effort:** S (manual log and trial protocol)
- **Release-blocking:** No as a UI defect; outcome evidence governs continuation/scaling

**Expected outcome.** Demonstrate that the service delivers incremental actionable, relevant trips without excessive false offers, costs or manual work.

**Observation and evidence.** The brief already proposes 2–3 bookable incremental alerts within 6–8 weeks, 3–5 genuine watches, and comparison with Google. This is a strong falsifiable start. Existing scan/alert/rejection/usage data describe operation, not user usefulness or incremental value; no actual research or analytics was provided. Google already tracks flexible dates and has natural-language deal search, so the differentiation cannot be inferred from synthetic screens.

**User impact and product analysis.** User may invest development time optimising a visually compelling demo while actual alerts are not actionable or no better than free alternatives. Counterpoint: few deals over a short trial could reflect rare travel opportunities; distinguish supply/no deals from product misses. This is not a defect that proves zero demand.

**Recommended change.** Start with simple private weekly log and paired comparison as §10. Track relevance, timeliness, reproducibility, source overlap, missed offers, workload and actual outcome; minimal, local data only. Delay growth functionality and avoid indiscriminate behavioural analytics or engagement pressure.

**Acceptance criteria and validation.** Pre-register trial criteria and watch constraints, sample verification independently, document real received alerts and comparator matches/nonmatches, tag reason for rejection or inaction. Decide continue/pivot/stop after interval; no fabricated conversion, booking or competitor baseline.

**Reviewer comment:** Prove that the product finds incremental trips the owner would actually pursue; keep instrumentation small and opinionated around outcome quality rather than session counts.

---

## 8. Systemic product and design observations

### 8.1 Underlying recurring themes

1. **System-state ambiguity is the primary design risk.** A passive monitor must communicate *health, freshness, and evidence level* more clearly than an active search tool. PM-001, PM-002, PM-007 share this issue. Fix a coherent state model before polishing copy piecemeal.
2. **The comparison contract is central to trust.** Trip-level scope, monetary unit, cohort size, rule fit, baseline maturity and checked/unchecked conditions must be consistent across composer, cards, group and notifications (PM-003, PM-004, PM-009, PM-010). The product already has the ingredients; surface them as the user's mental model.
3. **User intent is editable in principle but not wholly in practice.** Separate altering alert thresholds, changing monitored constraints and grouping alternatives. Use progressive disclosure and reversible actions, not an overly broad settings page (PM-005, PM-006, PM-008).
4. **Information architecture is pleasantly simple but system-critical content is too secondary.** There are two routes, and groups are useful. Keep a one-line clear monitoring state and true quote basis above detailed charts. Do not bury critical conditions in footer, technical status or docs.
5. **Accessibility needs the same decision model, not superficial compliance theatre.** Data and status alternatives should offer actual equivalent access; adding ARIA alone will not make a misleading chart or price correct. Source foundations exist; browser/AT validation is needed (PM-011, PM-012).
6. **Research question is about incremental value, not the number of supported trip scenarios.** Constraint-based monitoring is narrower and potentially useful; Google is already strong for fare tracking. Evidence of the product's specific advantage is not yet available (PM-014).

### 8.2 Design/product decisions to preserve

- Trip-shaped sentence as primary input: recognisable intent, low apparent complexity, more options for advanced constraints. Keep the explicit rule preview.
- Single-user default; data in a private copy, synthetic demo with no key, low-friction technical trial. Do not prematurely build auth, hosted accounts, social graphs or payments.
- Relative-normal comparison plus personal target, independent tests for discount and absolute savings, explainable provisional/established base and explicit baseline in email. Preserve honest uncertainty.
- Live recheck before actual offer alerts; cap confirmations and prevent repeated alert floods. Improve state and disclosure rather than removing safeguards.
- Groups as alternate destinations; price snapshot alongside per-watch details; maintain privacy boundary (group is not multi-user by default).
- Weekly digest in addition to deal alerts and ability to pause/remove. No need to maximise daily active time for a background product.
- Native semantic controls, strong foreground colours, visible focus CSS, table and keyboard intention, system light/dark preference. Verify and improve rather than replace identity.

### 8.3 Analogue benchmark (documentation-backed, not hands-on)

| User task | Google Flights tracking [R5] | Google Flight Deals [R6] | Trip Watch hypothesis | Implication |
|---|---|---|---|---|
| Monitor a flexible route and receive price updates | Supports tracked routes/specific dates and any-dates flexible tracking, significant changes and regular best-price updates | Deal discovery on request | Standing trip-shape watch with weekday/duration/threshold rules | Flexible date tracking is not new; demonstrate meaningful preferences/constraints and earlier useful signals |
| Discover a getaway by travel intent | Filters route, stops/cabin/tickets within search | Natural-language destination/date/general intent, finds deals, warns prices change | Sentence with explicit preset rules, future scans | Natural-language search itself is not differentiation; persist exact personal constraints and compare over time |
| Decide whether a flight price is attractive | Price movement insights/confidence on some alerts | Deals or lowest matching fare, not always below typical | Explicit local comparable baseline and personal target | Relative methodology may matter; test correctness and incremental relevance, not superiority by assertion |
| Compare trip alternatives including hotel cost | Flight tracking documentation is flight-focused; not evidence that Google as a whole lacks hotel capabilities | Help page describes flight inventory | Optional flight + pinned hotel price and comparable groups | Most promising distinctive task, but only if scope/party/time and price match; PM-003/004 are material |

No research into competitor live usage or verified direct performance was permitted/necessary; this is a feature/convention comparison using official guidance. No claims about comprehensive competitor limits, market share, revenue, PMF or switching behaviour. Do not copy visual designs. Benchmark a matched set of real watch criteria in pilot.

## 9. Prioritised product roadmap

No P0 harm-containment issue is established. This is a repair-and-learn roadmap, not a new-feature wish list.

| Priority | Work / associated findings | Expected user outcome | Dependencies | Effort | Validation |
|---|---|---|---|---|---|
| P0 | None supported by evidence. If live monitoring represented as reliable before verification, label as experimental/manual and suppress stale recommendations pending P1 | Prevent mistaken reliance | Decision by owner | XS–S | Demo and manual labels; no misleading live assertion |
| P1 | Monitoring state and activation (PM-001); verify notification and schedule in actual private pilot | Knows whether watching is operating while page closed | Private key/copy and permission, manual receipt; separate SWE review as needed | M | E5 failure and healthy/failed state acceptance; receive actual test digest and scheduled follow-up |
| P1 | Confidence/freshness taxonomy (PM-002) | Can distinguish candidate, confirmed and stale; knows why none qualified | Clear data-state contract; availability/last check | M | E6/E7 regression matrix; live pilot compare selected offer |
| P1 | Group comparability and bulk containment (PM-003,006) | Reliable comparisons and intentional settings changes | Shared-scope contract or disable hetero ranking/bulk edit | M | E3; compatible/mixed group tests |
| P1 | Quote basis and intent read-back (PM-004,009) | No mistaken route, party, price inclusion or verification claim | Specify scoped solo pilot or party caveats | S–M | Sample on screen/email and real verification, including correct city and origin |
| P1 | Impossible date and meaningful quota guidance (PM-005 validation portion,007,008) | Avoid invalid scans and know why monitoring delayed | Date rules, budget configuration | S–M | E8 plus 10–330-day, missing target/no key/cap and recovery |
| P2 | Edit/duplicate, target-first table, all-date alternative (PM-005 remainder,010,012) | Correct intent without re-entry; choose true lowest/target deal | Scope/history and candidate-state decisions | M | Task walkthrough, retain old watch until safe, comparison fixtures |
| P2 | Contrast + focus/nonvisual and responsive validation (PM-011,012; move to P1 if affected participant or external release) | Inclusive decision, navigation and management | Working browser/AT, compact design adjustments | M | WCAG checks and manual device tests; fix substantiated barriers. Low-cost contrast token fixes early |
| P2 | Owner phone form instructions and intentional action semantics (PM-013) | Efficient changes on move | Correct action/state wording | S | Mobile task performed by owner on private test copy |
| P2 | Paired live learning trial (PM-014) | Establish whether alerts, effort, costs justify continued use | P1 gates and agreed watch set | S (time-window 6–8 weeks) | §10 |
| P3 | Optional ideas only if evidence supports (more accommodation coverage, adaptive cadence, user feedback control, alternate trip suggestions) | Extend proven useful jobs | Evidence from pilot; specific customer need; data coverage | Research first; delivery estimates deferred | Narrow hypothesis test before committing |

**Quick wins:** change misleading headline and labels, show currency/per-person scope, effective origin and date range, display persistent manual/demo/failed state, short explanation of lookups, validate target-only and incompatible date rules, mixed-group warning, adjust contrast tokens. No redesign needed to accomplish these. Note that corrected copy cannot substitute for underlying truth: PM-001/002 require evidence that state reflects actual experience.

**Do not prioritise now:** broad hosting, bookings, year planner, group collaboration or AI agent. These are legitimate future experiments, but they add complexity before the existing passive-alert hypothesis has been tested. The product brief's own no-new-features-until-live-test stance is sound.

## 10. Research and measurement plan

### 10.1 Research questions and test design

Proposals, not observed metrics. One test owner is not a representative cohort; if exploring external use, recruit purposively for flexible dates, different technical comfort and varied accessibility needs. Obtain consent; no collection of private trip data by default.

| Hypothesis / decision | Target cohort | Method | Observable proposed success criterion | Guardrail |
|---|---|---|---|---|
| Owner can accurately activate and recognise degraded monitoring (PM-001) | Named owner; later 3–5 technically similar testers with consent | Task: setup private key/copy, create watch, inspect healthy/missing/failed/paused states, close app, verify subsequent email | Owner completes first live setup and accurately identifies each tested state/next action; proof of received notification and later schedule | No external notifications/forms without permission; private test data only; don't infer receipt from server success |
| Actual offers match defined trip constraints and quote scope (PM-002,004,009) | Owner; solo and, separately, party scenarios if supported | Review first 5–10 candidate/confirmed offers against direct supplier result for exact dates, cabin, stops, outbound/return, party and property; record timestamp + price basis | Every reviewed confirmed offer states scope and freshness; mismatches categorised and corrected/communicated; useful offers reproducible at check time | Prices dynamic; no claims of guaranteed future availability, no booking; record rapid expiration separately |
| Group comparisons support better alternative choice (PM-003,006,010) | Owner + later small group of flexible travel planners | Moderated task with same-scope groups and deliberately mismatched categories/settings; select lowest matching trip and explain rationale; tweak group name/target | Users choose correct like-for-like alternative, notice incompatible rows and change only intended field(s); capture confusion | Do not infer statistical effect from small moderated sample; no arbitrary feature additions |
| Users can understand and act on notification relative to “normal” (PM-002,010) | Intended owner / early pilot cohort | Think-aloud using paired provisional vs established vs target vs expired examples; ask what price includes and next action | Correctly distinguish last checked price from estimate and target vs discount without help; avoid deciding on failed/old quote | No false sense of urgency or compulsive engagement; record comprehension errors |
| Trip Watch produces incremental worthwhile alerts relative to free status quo (PM-014) | Named owner with 3–5 real hypothetical/bookable watches, rather than broad random routes | Six-to-eight-week matched comparison: replicate route/cabin/flexibility on Google tracking and weekly Flight Deals/manual check where suitable; freeze original trip constraints, record source, timing, incremental match and missed opportunities | Brief's proposed bar: 2–3 incremental useful alerts owner would have seriously considered booking; independently verify fit/price and monitor misses. Predefine same-date/near-date equivalence and acceptable timing window before trial | Do not change criteria after seeing results; account for unmatched product coverage, different dates, season and rare opportunity supply. No claim of causal generalisation from one owner. If zero, inspect misses/source coverage before pivot/stop |
| Accessibility and responsive journeys remain usable (PM-011,012) | Keyboard-only, low-vision and screen-reader users where feasible | Manual standards checks + task tests at desktop/mobile/zoom; verify add, errors, data read, settings and removal | Essential tasks independently completable; documented WCAG checks pass or mitigations/remediation recorded | No formal compliance statement from automated/source-only review; no personal data or demographic profiling |

Define “useful alert” before pilot: trip within stated constraints, transparent/appropriate price scope, available when checked, actionable when received, and the traveller would consider arranging leave/budget. “Incremental” means comparator did not make a materially equivalent opportunity available/notify within pre-agreed observation window, not merely that Trip Watch emailed first once. Specify comparator limitations (e.g. no exact group/hotel match) and manually compare separately. A short trial can underestimate rare seasonal opportunities. Distinguish no opportunity from missed opportunity using selective manual independent checks.

### 10.2 Minimum instrumentation and research log

Use existing private scan/alerts/rejection/usage information wherever possible. No need for third-party trackers, session replay, raw behavioural profiles, advertising IDs or app-wide event floods. In private alpha a local spreadsheet/markdown log is enough for human judgments.

| Goal | Minimum event/field or manual observation | Metric / decision signal |
|---|---|---|
| Activation and health | watch ID (local pseudonymous), mode, saved timestamp, first good scan, intended/actual schedule, last success, failed reason, notification queued/dispatch vs **receipt manually acknowledged** | Fraction of test watches verified active; time from saved intent to first good scan & first confirmed receipt; scheduled due vs actually completed; stale duration |
| Correct intent | effective trip rules and user confirmation (keep private, no redundant remote payload), resolution corrected? | Count of verified correct routes/criteria; number of corrections and failed validations |
| Price coverage/quality | candidate count, confirmation attempted/failed reason, observation and check time, component/unit, baseline type/count, latest status | Proportion of candidate checks qualifying, false or unusable offer reasons, missed/late offers (manual sample); label denominator and missing outcomes |
| Decision usefulness | user log: relevant, already knew, unavailable, outside rules, would consider/acted/booked voluntarily, notes; comparator observed time/match | Useful / confirmed received alerts; incremental useful alerts; time to pursue; booking optional not a forced KPI |
| Capacity | lookups per watch/scan, confirmations, quota delays, manual checks, human time | Cost/effort per useful alert; due watches not scanned; avoid noisy repeated alerts |
| Usability/inclusion | moderated task success/errors/help/cancellation and accessible alternatives | Task success and comprehension by task/state; no fabricated aggregate from tiny sample |

HEART guidance: select **task success** (activation, comprehension, offer verification), **happiness** (trust/usefulness feedback), and **appropriate retention** (watches intentionally kept active rather than active sessions). Engagement is low-significance for a monitor; avoid maximising alert count, time on site, email opens, or “daily use”. An email open is also a poor proxy for value and may be privacy-invasive; do not add tracking pixels.

Use a two-stage decision:
1. **Gate the experiment:** correct scope, genuine scan and notification proof, no misleading stale/confirmed or comparison states.
2. **Gate subsequent investment:** trial demonstrates incremental useful alerts at acceptable lookup cost and user effort. If fails, investigate threshold calibration, coverage, comparison fairness and timing before building new functionality. If succeeds, prioritise observed failure reasons and desired trip variants.

## 11. Final product verdict

**CHANGES REQUIRED**

The prototype has an unusually focused job for an early travel product and merits a tightly scoped experiment. It is **not yet appropriate to rely on it unattended** for its central promise, and the review cannot certify an experience that has never been observed in a live schedule/mail journey or rendered in a browser.

Exact conditions for approval of the intended private live pilot:

1. **Verified monitoring** — explicit manual/demo/connected, first scan pending, healthy and failed/overdue states; user can distinguish saved watch from activation. Prove one actual scheduled scan and received first notification plus subsequent check with page closed. (PM-001)
2. **Truthful offer presentation** — unconfirmed estimates and latest checked offer states separate, fresh/old status explicit, failed/stale offers no longer called current actionable recommendations. Re-test E6 and E7. (PM-002)
3. **Comparable groups** — enforce shared scope or clearly label mixed collections and suppress false winners; contain bulk-edit overwrite or disable it for pilot. (PM-003,006)
4. **Price and trip scope** — explicit currency/unit/components, solo/party and hotel assumptions, checked/unchecked constraints and resolved origin/destination/coverage. Restrict pilot to solo if multi-party validity not supported; show external verification step. (PM-004,009)
5. **Prevent and recover from invalid intent** — reject a no-feasible-date watch before consuming lookups, target/group dependency guidance, state and next action for cap/failed scan. (PM-005,007,008)
6. **Browser validation** — execute essential first-run, create, result/alert comprehension, manage and recovery flows on intended desktop and phone/email channels; do source-identified contrast and accessible table/keyboard/focus checks with actual browser. Fix any newly substantiated S0/S1 barriers before relevant release. External pilot additionally requires full accessible journey testing; accessibility is not waived for a small cohort. (PM-010–013)
7. **Learning protocol agreed** — predefine real watch sample, comparator, relevance/availability, useful/incremental signal and guardrails before the six-to-eight-week test. The actual outcome is a condition for further product investment, not proof required *before beginning* supervised research. (PM-014)

Review conditions can be satisfied either by targeted remediation or explicit functional containment (e.g. disable group ranking or restrict to solo for initial pilot). Re-review against exact revision and actual browser/live evidence.

**What remains unknown:** real provider data/date/party/itinerary correctness, end-to-end schedule/email receipt and latency, browser/phone ergonomics and screen reader behaviour, actual false-alert and missed-alert rates, meaningful incremental usefulness, sustainable call cost, and user demand outside the owner's intended use. No numeric overall score or formal accessibility compliance finding is provided.

Send implementation-related consequences (especially stale state, candidate versus confirmation, persisted monitoring/notification status, calculation scope, group and bulk-edit behaviour, and accessible interaction state) to the separate SWE reviewer for independent root-cause and implementation analysis. This review does not prescribe architecture or diagnose security defects.

## 12. References

### Repository evidence (immutable revision)

All paths below point to the reviewed commit. Line ranges throughout the report refer to that version.

- **D1** [README.md](https://github.com/klotzd/tripwatch/blob/8a3ca9484819fe740e5fd5dff00a49f2e3f1eb0b/README.md) — setup, user journeys, scan/alert semantics, known limitations.
- **D2** [idea.md](https://github.com/klotzd/tripwatch/blob/8a3ca9484819fe740e5fd5dff00a49f2e3f1eb0b/idea.md) — December 2026 product pitch, audience, stage, alternatives and research hypothesis; not independently validated market research.
- **D3** [presets.toml](https://github.com/klotzd/tripwatch/blob/8a3ca9484819fe740e5fd5dff00a49f2e3f1eb0b/presets.toml) — effective defaults, category and trip rules.
- **D4** [ui.html](https://github.com/klotzd/tripwatch/blob/8a3ca9484819fe740e5fd5dff00a49f2e3f1eb0b/ui.html) — actual markup, content, route/state, interaction and CSS rules; source-only inspection.
- **D5** [webui.py](https://github.com/klotzd/tripwatch/blob/8a3ca9484819fe740e5fd5dff00a49f2e3f1eb0b/webui.py) — local product-visible states and user actions; exercised as indicated.
- **D6** [tripwatch.py](https://github.com/klotzd/tripwatch/blob/8a3ca9484819fe740e5fd5dff00a49f2e3f1eb0b/tripwatch.py) — price/result/notification definitions and observable behaviour; reviewed only for product outcomes.
- **D7** [watch.yml](https://github.com/klotzd/tripwatch/blob/8a3ca9484819fe740e5fd5dff00a49f2e3f1eb0b/.github/workflows/watch.yml) — owner phone form fields/actions; source not live tested.
- **D8** [scan.yml](https://github.com/klotzd/tripwatch/blob/8a3ca9484819fe740e5fd5dff00a49f2e3f1eb0b/.github/workflows/scan.yml) — scheduled/manual scan contract, private-copy distinction.
- E1–E11: independent synthetic review tests/excerpts and numerical calculations in §3.2; no screenshots due documented environment limitation. All evidence is embedded in this report.

### Guidance actually used

- **R1** W3C, [Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/), Recommendation dated 12 Dec 2024. Normative web accessibility target AA per brief; specific criteria referenced in individual findings; no formal conformance claim. [Contrast minimum](https://www.w3.org/TR/WCAG22/#contrast-minimum), [non-text contrast](https://www.w3.org/TR/WCAG22/#non-text-contrast), [use of colour](https://www.w3.org/TR/WCAG22/#use-of-color), [keyboard](https://www.w3.org/TR/WCAG22/#keyboard), [focus order](https://www.w3.org/TR/WCAG22/#focus-order), [status messages](https://www.w3.org/TR/WCAG22/#status-messages), [reflow](https://www.w3.org/TR/WCAG22/#reflow), [target size minimum](https://www.w3.org/TR/WCAG22/#target-size-minimum).
- **R2** Nielsen Norman Group, Jakob Nielsen, [10 Usability Heuristics for User Interface Design](https://www.nngroup.com/articles/ten-usability-heuristics/), originally 1994, last reviewed 30 Jan 2024. Heuristic (not a compliance standard); H1 system status, H2 real-world match, H3 user freedom/control, H4 consistency, H5 error prevention, H6 recognition, H9 recovery.
- **R3** ISO, [ISO 9241-11:2018, Usability: Definitions and concepts](https://www.iso.org/standard/63500.html), edition 2, confirmed 2023 according to ISO catalogue. Applied as contextual effectiveness/efficiency/satisfaction framing; full paid standard not consulted and no ISO certification claimed. Human-centred methods used as practical approach rather than asserting ISO 9241-210 conformance.
- **R4** GOV.UK Service Manual, [Service Standard](https://www.gov.uk/service-manual/service-standard), accessed 27 Dec 2026. Relevant guidance on user needs, whole problem, joined-up channels, simplicity, inclusion and measurement; not a normative obligation for this project.
- **R5** Google Travel Help, [Track flights and prices (computer)](https://support.google.com/travel/answer/6235879) and [Android](https://support.google.com/travel/answer/6235879?co=GENIE.Platform%3DAndroid), accessed 27 Dec 2026. Primary documentation for comparison tasks, not independent benchmark of effectiveness.
- **R6** Google Travel Help, [Find flight deals with AI in Google Flights](https://support.google.com/travel/answer/16497283), accessed 27 Dec 2026. Primary documentation for intent-based deal discovery; live tool not tested.
- **R7** Rodden, Hutchinson & Fu, [Measuring the User Experience on a Large Scale: User-Centered Metrics for Web Applications](https://research.google/pubs/measuring-the-user-experience-on-a-large-scale-user-centered-metrics-for-web-applications/), CHI 2010. HEART goal/signal/metric mapping for pilot plan.

Apple HIG and Material Design are not used as aesthetic requirements for a local web app; Web Vitals not scored/measured because browser playback was unavailable. No proprietary company standards, representative research, paid ISO clause analysis or legal/security compliance assessment inferred.

---

**Reviewer disposition:** Return to the product owner for P1 triage and a narrowly bounded re-review; use the existing synthetic mode for design learning while arranging a controlled real monitoring experiment.
