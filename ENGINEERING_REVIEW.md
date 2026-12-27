# Trip Watch — Independent Principal Software Engineering Review

**Repository:** [klotzd/tripwatch](https://github.com/klotzd/tripwatch)  
**Branch:** `main` (default branch)  
**Commit reviewed:** [8a3ca9484819fe740e5fd5dff00a49f2e3f1eb0b](https://github.com/klotzd/tripwatch/tree/8a3ca9484819fe740e5fd5dff00a49f2e3f1eb0b)  
**Review date:** 27 December 2026  
**Scope:** First-party source, tests, configuration, automation and operational design; software engineering only.  
**Deployment assumption:** Single-user experimental application, intended to execute unattended in an owner's separate private GitHub repository, or run locally. The public code repository was reviewed; no private deployment, credentials, live watch data or production telemetry were inspected.  
**Disposition:** Review only; no changes, commits, pull requests or issues in the target repository.

## 1. Executive technical assessment

**Verdict: CHANGES REQUIRED — not ready for unattended production operation.**  
**Weighted engineering score: 5.4 / 10.**  
**Findings:** 5 High (S1), 11 Medium (S2), 1 Low (S3); no Critical (S0) findings established.

Trip Watch is a thoughtfully compact prototype, not an inherently unsound architecture. Its strongest engineering decisions are a standard-library-only Python stack, a small explicit configuration model, deterministic offline price generation, separate watch-list and scan-derived files, parameterised SQL for user-controlled data, finite search bounds, a loopback-only HTTP listener, and meaningful tests of business logic and simulated Git synchronisation. All **38 existing tests passed** in the review environment. The application does not need a distributed architecture or a rewrite to meet the current single-user mandate.

The principal weakness is that success is represented inconsistently across three persistence boundaries: an in-process list/SQLite transaction; a Git commit pushed to a remote; and an external GitHub issue that stands in for an email. Those are not one atomic operation. The code has useful retry mechanisms but lacks durable, end-to-end recovery semantics. A separate weakness is the interpretation of external data: it assumes that returned values are complete, current and comparable, rather than explicitly verifying these properties.

| Priority | Most consequential risk | Evidence |
|---|---|---|
| 1 | Trip data can be pushed to a destination other than the one checked for privacy. | Reproduced with two local bare Git repositories and a mocked private check. |
| 2 | A confirmed alert can be durably recorded but never queued for notification; a later run suppresses the lost alert. | Reproduced by injecting an exception in the next watch. |
| 3 | Notifications are sent before their durable state is published; runner loss or failed push can create duplicate alerts and unaccounted supplier calls. | Confirmed ordering in `save.sh`; remote crash scenario not exercised. |
| 4 | An empty same-day calendar refresh retains the previous prices and is recorded as a successful scan. | Reproduced: 642 old observations, 183 assessed offers, zero reported problems. |
| 5 | A response without journey-duration data can be confirmed as a qualifying zero-minute journey. Other unexpected provider shapes can abort processing. | Reproduced with an incomplete synthetic provider response. |

These findings are release-blocking for the documented private, unattended use case, not hypothetical requirements of a future multi-user service. A synthetic local demo is reasonable now. A supervised pilot using non-sensitive data might follow immediate containment and controlled live-contract checks, but the current unattended deployment should not be relied upon as the sole record of deal availability or notification delivery.

No evidence establishes an exposed internet service, an existing breach, a compromised dependency or actual loss of deployed data. This is a point-in-time engineering review rather than a penetration test or formal compliance audit.

## 2. Repository and architecture overview

### 2.1 Technology and responsibilities

| Layer | Implementation | Responsibility |
|---|---|---|
| Entry points | `tripwatch.py:649–699` | CLI commands, dispatch, demo, scan, send |
| Domain / analysis | `tripwatch.py:125–583` | Watch configuration, selection, resolution, fetch, price series, baselines, confirmation, deduplication, reports |
| Supplier adapter | `tripwatch.py:73–94` | SerpAPI HTTP/JSON calls |
| Persistence | `tripwatch.py:98–122,130–151,241–317` | SQLite and JSON files; call ledger, prices, alerts and outbox |
| HTTP adapter | `webui.py:25–252` | Local backend, optional Git/gh integration, routing and static HTML |
| Browser | `ui.html:1–153` | Plain HTML, inline CSS and JS, fetch requests, data rendering |
| Automation | `.github/workflows/{scan,watch}.yml`, `edit.sh`, `save.sh` | Scheduled/manual jobs, edit retry, state publication and issue creation |
| Configuration | `presets.toml` | Trip and category rules, cadence, budget, currencies |
| Tests | `tests.py` and `Fake` | Offline functional/unit/integration-style tests, mock supplier and local Git operations |

Python 3.11+ is declared; workflows select Python 3.12. No external Python or JavaScript package installation is required. SQLite is bundled with Python; Git, Bash and GitHub CLI are required for connected execution. Runner images and action major-version tags are operational dependencies.

### 2.2 Execution model and data flow

```mermaid
flowchart LR
    U["Owner / browser"] -->|"HTTP loopback"| H["webui.py / Backend"]
    U -->|"CLI"| A["App / tripwatch.py"]
    H --> A
    H -->|"Git + gh CLI"| R["Private Git repository"]
    U -->|"workflow_dispatch"| G["GitHub Actions"]
    R -->|"checkout latest branch"| G
    G --> A
    A -->|"search requests; API key"| S["SerpAPI"]
    S -->|"JSON quotes"| A
    A <-->|"state and history"| L[("SQLite + JSON")]
    A --> O[("SQLite outbox")]
    G -->|"save.sh: send first"| N["GitHub issue API via gh"]
    N -->|"notification, depending on settings"| U
    G -->|"commit / rebase / push"| R
    R -->|"pull / read prices"| H
```

1. **Add/change:** CLI, local HTTP or manual workflow creates or updates `watches.json`. Connected UI commits/pushes and dispatches a scan; phone workflow uses a fetch/reset/retry loop to replay mutations.
2. **Scan:** load watch settings and previous state; resolve location/hotel IDs; determine due watches and candidate date spans; charge against a local monthly call ledger; fetch calendars; save observations; calculate provisional or historical normal; confirm selected dates with exact-date requests; deduplicate and insert alerts.
3. **Report:** after all watches, create alert emails as SQLite outbox rows (one per group), write `STATUS.md`, and queue periodic summary.
4. **Delivery:** `save.sh` invokes `send`, which creates issues using repository-owner assignment, then marks outbox rows sent, commits snapshot and pushes it. The user receives notifications only if GitHub delivers them under their notification settings.
5. **Read:** local UI pulls data as needed, opens SQLite and reads historical prices; computes last-successful-scan views and caches price arrays by timestamps/settings.

### 2.3 Persistence model

| State | Key/design | Notes |
|---|---|---|
| `watches.json` | Watch ID, settings, status | Canonical user input; edits overwrite file |
| `resolved.json` | JSON-encoded destination/origin/hotel-category/name tuple | Supplier IDs and tokens; reused |
| `obs` | Composite PK `(scanned,series,d1,d2)` | Numeric price, date-level observations; replace on refresh |
| `fetched` | Composite PK `(scanned,req)` | Same-day request reuse |
| `calls` | Day and engine | Monthly local quota ledger; no unique request identifier |
| `alerts`, `rejected`, `scans` | Unconstrained event tables | IDs reference mutable JSON watch state, not enforced FKs |
| `outbox` | Integer row ID; day, kind, title, body, sent date | Lazy creation; no stable delivery key or remote issue ID |
| `STATUS.md` | Derived text | Latest status and some rejection diagnostics |

SQLite initialisation at `tripwatch.py:99–109` uses `CREATE TABLE IF NOT EXISTS`; there is no versioned migration mechanism, retention or documented restore procedure. `prices.sqlite`, watch configuration, resolution and status are deliberately committed only to the separate intended private copy. The architecture is appropriate in principle for a small prototype, but Git is not itself a transaction coordinator, queue or access-control proof.

### 2.4 Trust and operational boundaries

- **Browser → local server:** binds to 127.0.0.1 and validates Host/Origin; not an authenticated multi-user service. Local processes can reach it, and a separate user/process invoking the CLI is outside its in-process lock.
- **Private repo → Actions runner:** repo contents, workflow and write-capable `GITHUB_TOKEN` execute trusted code. A collaborator with write privileges is a trusted operator. Public-to-private code updates cross a supply-chain boundary.
- **Application → supplier:** the API key is an environment secret; itinerary/hotel search data is shared with SerpAPI. Data shape, status, availability, freshness, currency, duration and rate semantics are external contracts.
- **Remote Git state → local files:** branch/upstream configuration and actual push URL matter; verifying the repository name alone is insufficient.
- **Runner → GitHub issue:** external side effect is outside SQLite and Git transactions. Creation of an issue does not prove email delivery.
- **Data at rest:** Git history, clones, issues and supplier requests may retain data. A private Git repository restricts access but is not a deletion, encryption or backup policy.

## 3. Review coverage and methodology

### 3.1 Inventory and coverage

The review checkout was shallow and pinned to the same SHA returned by the GitHub branch API. The full tracked tree contains **12 files, 1,882 lines**. All were inspected; there are no uninspected first-party files in this commit. No generated vendor directories or lockfiles are tracked.

| Repository-relative file | Lines | Review coverage |
|---|---:|---|
| `tripwatch.py` | 699 | Entire file; all CLI pathways, persistence, supplier, baselines, scheduler, notification and demo |
| `webui.py` | 252 | Entire file; all backend methods, HTTP and synchronisation |
| `ui.html` | 153 | Entire file; HTML/CSS inspected for engineering relevance only, JS state, request and rendering paths |
| `tests.py` | 233 | Entire file and executed suite |
| `.github/workflows/scan.yml` | 32 | All trigger, permission, guard and scan steps |
| `.github/workflows/watch.yml` | 89 | All input fields, edit and scan jobs |
| `edit.sh` | 20 | Entire file; error handling and optimistic merge protocol |
| `save.sh` | 19 | Entire file; delivery and push protocol |
| `.gitignore` | 7 | Data exclusion rules |
| `presets.toml` | 91 | All configuration/rule defaults |
| `README.md` | 126 | Operational contract, instructions, acknowledged limitations |
| `idea.md` | 161 | Engineering/deployment maturity evidence only; no assessment of product roadmap or market claims |
| **Total** | **1,882** | **12/12 tracked files** |

### 3.2 Executed verification

Environment: Python 3.12.16, Git 2.56.1, SQLite 3.55.0, Linux, Node.js available, PyYAML 6.0.3. No live credentials were used. Tests and additional probes operated on temporary synthetic data; Git fixtures were local bare repositories. No target-source changes or remote Git mutations were made. At the end of testing `git status --porcelain` was empty.

| Check | Result / exact scope |
|---|---|
| `python -B tests.py -v` | **38 tests, 0 failures, 0 errors, 0 skips; 11.581 s.** Includes fake supplier, concurrent local Git edits, local Git push/pull, threshold/seasonality, budget, outbox retries and preset pair tests. |
| Python `ast.parse` of all three Python files | All parsed successfully. This verifies syntax, not typing or linter compliance. |
| `bash -n edit.sh && bash -n save.sh` | Exit 0; syntax only. |
| Extract inline JS and pipe to `node --check -` | Exit 0; syntax only. No DOM execution is implied. |
| `yaml.safe_load` of both workflows | Both parsed. PyYAML is a generic YAML parser; this is not authoritative GitHub Actions schema validation. |
| `python -B tripwatch.py demo` | Produced synthetic Cape Town deal and weekly email text. |
| Local HTTP smoke test, temporary demo Backend, ephemeral loopback port | GET `/api/state` returned 200; foreign Origin returned 403; foreign Host returned 403. No live browser interaction. |
| Query-plan inspection | `EXPLAIN QUERY PLAN ... WHERE series=? AND scanned>=?` used the primary-key index by `scanned>?` rather than an equality seek on series. |
| GitHub Actions history for reviewed commit, event=push | Connector returned no runs; consistent with no push/PR test workflow in tree. This does not prove absence of historical, private deployment or manually triggered runs. |
| Dependency/audit/build | No app package manifests, dependencies, bundling or build command to execute. No package-CVE scan claimed; action supply chain reviewed statically. Lint/type-check tools (ruff, pylint, mypy, shellcheck, actionlint, pip-audit) were not installed; not installed during review. |

Additional independent probes (no edits to first-party code):

| Probe | Observed output | Finding |
|---|---|---|
| Two local remotes; mark intended origin private in fixture; set `remote.pushDefault` to second remote | Origin tree contained only `.gitignore`; second remote contained `.gitignore` and `watches.json`. | SWE-001 |
| Confirm one alert, inject unexpected exception when processing the next watch; reopen DB and retry next day | 1 alert row, no outbox rows, first watch's success recorded; next day's alert mail was for Tokyo only, not Cape Town. | SWE-002 |
| Scan once, then force same-day refresh with `prices: []` on all flight calendars | 642 observations before and after; 183 assessed offers; problems `[]`. | SWE-004 |
| Confirmation response with valid price and flight leg but no `total_duration` | 1 alert with detail `direct, 0h00 outbound`, no problem. | SWE-005 |
| Prior alert £1,900, later date far away also qualifies as cheap/target at £2,000 (target £4,000) | `seen()` returned False; standalone target-wide deduplication not enforced. | SWE-008 |
| Call `once(req, fresh=True)` twice in same instance | First returned data; second returned None. Intentional within-run sharing, not itself a defect; supplier cache remains separate. | SWE-007 |
| Remove watch after scan | 642 price rows and resolution key retained. | SWE-013 |
| Inspect observation query plan | Index scan on date range only, not targeted series lookup. | SWE-014 |
| Add zero discount / zero target; then set both via settings | Both silently dropped rather than rejected. | SWE-017 |
| Add, remove before scan, re-add identical search | Same ID reused despite comment asserting never reused. | SWE-011 |

### 3.3 Adversarial validation and exclusions

- Tested positive and negative cases separately. Where a condition depends on GitHub or supplier behaviour, checked official current documentation rather than promoting speculation to an observed incident.
- Supplier calendar chunk size (200 days), flight stop-code mapping, alliance code spelling, hotel's calendar date horizon and current workflow-dispatch input limit are consistent with official documentation [R5–R9]. The 16 workflow inputs are below the current 25 maximum; outdated ten-input guidance would be a false positive.
- Shell variables for most input paths are passed through environment and quoted arrays, not interpolated as shell script source. No SQL injection was confirmed: the interpolated table names at line 203 are a fixed tuple. Browser strings are predominantly inserted as DOM text, not HTML. No XSS or remote internet exploitation has been established. The application's operational risks do not justify invented CVSS scores.
- Negative tests for public guard in repository and Host/Origin in actual local server support the existing design; the remaining privacy defect concerns the actual destination of persistence, not a claim that every public repository receives state.
- No live supplier requests, private repository, issue notifications, CI runner settings, backup restores, load tests or browser compatibility suite were available. `idea.md:22–28` explicitly identifies live prices, scheduled scans and emails as unproven. Do not infer operational verification from passing fakes.
- No multi-tenant/authentication, billing, commercial, product desirability, visual design or roadmap grading. Known restrictions in README (one-adult airfare, no return-time checks, mixed cabins, limited hotel coverage) are not on their own reported as defects. Engineering implications are discussed only when outputs assert a stronger guarantee than the implementation.
- Static evidence confirms code behavior; externally contingent failure scenarios are labeled. All source locations refer to the pinned SHA; source excerpts are shortened where needed.
- Standards are applied proportionately, not used as a certification checklist. ISO/IEC 25010 quality attributes, NIST SSDF practices `PW.4`, `PW.7`, `PW.8`, `RV.1`, and CWE/ASVS concepts inform the rubric. No formal ISO/IEC/IEEE 12207 process audit or full ASVS evaluation is claimed.

## 4. Engineering scorecard

Scores are reviewer judgments anchored to observed implementation. 0 = absent or fundamentally unsafe; 5 = substantial foundation with material deficiencies; 10 = demonstrably robust for the stated deployment. All domains apply. Prototype simplicity is not penalised. Unverified runtime arrangements are treated as limits on assurance, not arbitrary deductions for supposed defects.

| Domain | Weight | Score /10 | Weighted contribution | Evidence |
|---|---:|---:|---:|---|
| Architecture and system design | 15% | 6.5 | 0.975 | Coherent, lightweight modules and adapter; persistence/delivery and domain responsibilities coupled, weak cross-boundary invariants. |
| Functional correctness | 20% | 4.5 | 0.900 | Core algorithms tested; reproducible false freshness, dropped notification, target semantics and unverified duration. |
| Security | 20% | 5.5 | 1.100 | Local-only, origin checks, secret handling and parameterised SQL are sound; actual push destination not verified; local trust and workflow supply-chain limitations. |
| Data engineering and persistence | 10% | 4.0 | 0.400 | Useful PKs, series and ledger; transaction/state consistency, atomic write, retention and schema evolution gaps. |
| Performance and scalability | 5% | 6.0 | 0.300 | Bounded external API work and reuse; inefficient historical reads and unbounded stored history, no resource stress assurance. |
| Code quality and maintainability | 10% | 6.0 | 0.600 | Small, readable conceptual model, meaningful comments; dense monolith, divergent boundary validation and brittle dict contracts. |
| Testing and QA | 10% | 6.0 | 0.600 | 38 passing tests including real local Git fixtures; inadequate contract/fault-injection coverage and no automated test gate. |
| Reliability and operational readiness | 5% | 4.0 | 0.200 | Retry and statuses exist; durability, scheduler/alert delivery failure modes and diagnostics incomplete. |
| Dependencies and build engineering | 5% | 7.0 | 0.350 | Excellent small dependency surface; mutable action tags, rolling runner, no explicit supported toolchain checks or licence. |
| **Overall** | **100%** | **5.425 ≈ 5.4** | **5.425** | **Changes required regardless of numerical score.** |

No N/A redistribution required. Score is not a statistically derived probability or a certification result.

## 5. Findings register

Effort bands: XS = under half a day, S = approximately half to one day, M = 2–4 days, L = about a week or more, XL = multi-week change. Estimates are engineering effort excluding external waiting and may overlap where fixes share a root cause. Blocking status refers to unattended private operation, not a local synthetic demo.

| ID | Severity | Confidence | Category | Finding | Primary location | Effort | Release-blocking |
|---|---|---|---|---|---|---|---|
| SWE-001 | S1 | High | Security | Privacy check does not bind the actual Git push destination | `webui.py:26–32,46–54` | M | Yes |
| SWE-002 | S1 | High | Data / correctness | Persisted confirmed alert can be lost before outbox insertion | `tripwatch.py:438–491` | M | Yes |
| SWE-003 | S1 | High | Reliability / persistence | Issue creation precedes durable checkpoint; retry is not idempotent | `save.sh:8–17`; `tripwatch.py:145–151,547–555` | L | Yes |
| SWE-004 | S1 | High | Functional correctness | Empty refresh leaves obsolete observations current | `tripwatch.py:284–317,469–475` | M | Yes |
| SWE-005 | S1 | High | Functional / reliability | Supplier boundaries fail open on missing eligibility and abort on malformed data | `tripwatch.py:80–94,241–273,382–415,468–475` | M | Yes |
| SWE-006 | S2 | High | Correctness | Calendar baselines and shown prices ignore duration feasibility | `tripwatch.py:302–305,325–370,389–391` | M | No* |
| SWE-007 | S2 | High | Correctness | 'Live' confirmation and forced refresh permit upstream caching | `tripwatch.py:80–94,284–305,311–313,386–388,405–406` | S | No* |
| SWE-008 | S2 | High | Functional correctness | Combined discount/target matches bypass watch-wide target deduplication | `tripwatch.py:373–379,417–454` | S | No |
| SWE-009 | S2 | High | Reliability | A superseded queued manual scan can be silently dropped | `.github/workflows/scan.yml:5–9,27`; `watch.yml:73–85` | S | No |
| SWE-010 | S2 | High | Persistence / reliability | File replacement and read-modify-write are not atomic across processes | `tripwatch.py:130–143,207,222–233,273`; `webui.py:13,134–152,230–233` | M | No |
| SWE-011 | S2 | High | Data integrity | Watch identity and resolution cache are insufficiently versioned | `tripwatch.py:137–143,184–205,241–280` | M | No |
| SWE-012 | S2 | High | QA / build engineering | No CI gate and supplier contract/failure coverage incomplete | `.github/workflows/*`; `tests.py:1–233`; `tripwatch.py:607–634` | M | No* |
| SWE-013 | S2 | High | Persistence | No retention, schema evolution or tested recovery protocol | `tripwatch.py:98–122,690`; `save.sh:9–17` | M | No |
| SWE-014 | S2 | High | Performance | Date-first index and repeated historical reads scale poorly | `tripwatch.py:102–109,325–370,496–519,562–579`; `webui.py:90–105` | S | No |
| SWE-015 | S2 | High | Security / operations | Loopback HTTP assumes all local callers trusted; request handling lacks bounded lifecycle | `webui.py:205–252` | M | No** |
| SWE-016 | S2 | High | Dependencies / build | Mutable workflow actions and broader-than-needed permissions | `.github/workflows/scan.yml:8,20–25`; `watch.yml:21,33–36,79–82` | S | No |
| SWE-017 | S3 | High | Maintainability / correctness | Validation differs by entry point; explicit invalid zeroes become defaults | `tripwatch.py:184–197,594–604,674–677`; `webui.py:107–128` | S | No |

\* Mandatory acceptance evidence for production sign-off even if the isolated finding is not independently release-blocking: supplier semantics must be honestly represented and verified; the S1 regression suite must pass automatically.  
\** If shared host or non-loopback deployment is intended, SWE-015 becomes S1 and must be resolved before that deployment.

## 6. Detailed findings and code-review comments

### SWE-001 — Privacy check does not bind the actual Git push destination

- **Severity:** S1
- **Confidence:** High
- **Classification:** Confirmed defect (destination mismatch demonstrated; actual disclosure not observed)
- **Category:** Security — data exposure / trust boundary
- **Location:** `webui.py`, `Backend.__init__` L26–32, `pull` L46–48, `push` L50–54; README L13–34.
- **Applicable standard:** CWE-200 (potential exposure of sensitive information); ASVS access control and data protection objectives; Git remote selection [R10].
- **Estimated remediation effort:** M

**Observation**

```python
code, url = ... self.run("git", "remote", "get-url", "origin", check=False)
...
if private is None and self.repo: private = self.run("gh", "api", f"repos/{self.repo}", "--jq", ".private", check=False)[1] == "true"
self.connected = code == 0 and bool(private)
...
self.run("git", "add", "-f", "watches.json")
...
self.run("git", "commit", "-qm", message, "--", "watches.json"); self.run("git", "push", "-q")
```

The initial check covers the fetch URL of `origin`. Actual default `git push` may use `branch.<name>.pushRemote`, `remote.pushDefault`, a different upstream, or a configured push URL. The private flag is not revalidated on subsequent pushes. `pull` likewise depends on branch configuration; the scan dispatch uses `self.repo`, which may differ from the data repository.

**Engineering analysis**

Privacy is an invariant on the destination of each sensitive operation, not on a remote label observed at process startup. The documented disabled public push URL lowers exposure for the standard setup but is not enforced by the software. Git configuration can be changed legitimately; a different `origin` push URL can also be configured while fetch continues from the private URL. The regex is looser than exact host/URL parsing. No CVSS score is assigned: this is an accidental data-disclosure path conditional on operator Git configuration, not a demonstrated unauthenticated exploit.

**Failure scenario**

A user tests a publishing remote or changes their branch push destination, then opens the connected app. It verifies the private origin, stages ignored data explicitly, and pushes to the alternate remote. The probe used two local bare repos and injected `private=True` solely to simulate the successful check; the intended origin contained no watch list, while the alternate remote gained `watches.json`. If that destination is public and accepts the push, the history permanently discloses trip information. The live repository was not touched.

**Recommended remediation**

Parse canonical HTTPS/SSH GitHub URLs, resolve both fetch and effective push URLs (including explicit push URLs), reject ambiguous/multiple destinations, check private status on the *exact* target immediately before sensitive publication, and use explicit remote and refspec. Ensure the selected branch matches workflow dispatch, and fail closed if privacy cannot be positively established. Refuse a changed remote until explicitly reconnected. Apply equivalent checks to standalone delivery paths (SWE-003). Document the residual limitation that the administrator can later make a private repo public.

**Acceptance criteria**

- Fixture with different `pushurl`, `remote.pushDefault`, branch push remote, non-GitHub URL, non-private response or verification error never publishes data.
- Normal private-origin fixture still updates the intended ref; current branch and dispatch target match.
- A change of configuration/privacy between backend creation and push is detected and blocks the operation.

**Reviewer comment**

> This checks origin's fetch URL but then pushes to Git's implicit destination. Bind privacy verification, explicit refspec and workflow target to the same actual private repository; otherwise ignored watch data can be published to a different remote.

### SWE-002 — Persisted confirmed alert can be lost before outbox insertion

- **Severity:** S1
- **Confidence:** High
- **Classification:** Confirmed defect
- **Category:** Functional correctness / persistence
- **Location:** `tripwatch.py`, `App.check` L438–454, `scan` L456–478, `report` L480–491, `Store.post` L112–114; `App.seen` L417–422.
- **Applicable standard:** Transactional atomicity; ISO/IEC 25010 reliability/recoverability [R1]; SQLite transaction semantics [R11].
- **Estimated remediation effort:** M

**Observation**

```python
self.db.c.execute("insert into alerts values(?,?,?,?,?,?,?,?,?)", ...)
alerts.append((w, x, det))
...
self.db.c.execute("insert into scans values(?,?,?)", ...); self.db.c.commit()
...
self.report(alerts, problems)
# report later:
self.db.post(self.today, "alert", ..., ...)
```

The alert is committed in SQLite while its notification exists only in an in-memory Python list. Further API calls can also commit outstanding changes via `App.call` L149–150. The outbox batch is created only after scanning every watch.

**Engineering analysis**

The duplicate-suppression record and durable notification obligation must be created together. An abrupt exception between alert insertion/commit and reporting produces a valid suppression record without any delivery obligation. An ordinary `DataError` is handled and report generally still runs; this issue specifically concerns unexpected exceptions, process termination or failing report/status logic. A transaction around the whole lengthy scan would be undesirable; use small event-level transactions and derive grouped messages from persisted events.

**Failure scenario**

Scan A confirms Cape Town, commits its alert and marks A successful. Scan B raises an unexpected exception. Inspection of the reopened temporary DB showed one alert record and zero outbox records. Next-day scan sent only Tokyo's alert; Cape Town was already successfully scanned and its alert was suppressed. This is notification loss, not merely a delay.

**Recommended remediation**

Persist a durable `alert_event` plus a delivery obligation atomically in one short SQLite transaction per confirmed candidate (or per completed watch). Avoid shared implicit commits inside the call ledger implementation. The outbox builder should consume unbatched events on startup and materialise groups deterministically, marking them associated with an outbox record atomically. Mark success only when the required durable records exist. Keep scan/error data independently recoverable.

**Acceptance criteria**

- Inject a failure after confirmation and before report, and another between two watches. Reopen DB and retry: every confirmed intended alert eventually has one recoverable delivery obligation.
- An alerted event cannot be suppression-eligible unless it has a durable event record linked to a pending or sent notification.
- Maintain existing grouping, deduplication and 38-test regression behaviour, except where requirements are explicitly corrected.

**Reviewer comment**

> An alert row becomes durable before its outbox message. If processing another watch crashes, the committed row suppresses a notification that was never queued. Persist the event and delivery obligation atomically, then derive grouped reports from durable events.

### SWE-003 — Issue creation precedes durable checkpoint; retry is not idempotent

- **Severity:** S1
- **Confidence:** High
- **Classification:** Structural risk (ordering confirmed; destructive runner/remote failure not executed)
- **Category:** Reliability / persistence
- **Location:** `save.sh` L8–19; `tripwatch.py`, `App.call` L145–151, `App.send` L547–555; `scan.yml` L29–32.
- **Applicable standard:** ISO/IEC 25010 fault tolerance/recoverability; idempotent external side effects; NIST SSDF PW.8 testing executable code [R3].
- **Estimated remediation effort:** L

**Observation**

```bash
python tripwatch.py send || failed=1
for f in watches.json resolved.json prices.sqlite STATUS.md; do ... git add -f "$f"; ...; done
git commit -qm "Trip Watch $(date -u +%F)"
for i in ...; do
  git pull -q --rebase
  if git push -q; then exit "$failed"; fi
...
```

```python
p = subprocess.run(["gh", "issue", "create", ...], ...)
...
else: self.db.c.execute("update outbox set sent=? where id=?", ...); self.db.c.commit()
```

The sender creates an external issue first, then marks the transient runner database sent. No remote issue ID or globally stable message identifier is stored. A commit/push is necessary to survive runner deletion. Ledger entries are similarly committed only on the runner until publication. `git pull --rebase` aborts the retry loop on a conflict because of `set -e`; it is not a general recovery mechanism.

**Engineering analysis**

There are two distinct atomicity gaps: SWE-002 is loss between alert and its local outbox; this finding is loss of the entire local state and/or duplicate external delivery after an issue has been created. Git and GitHub issues cannot participate in one SQLite transaction. At-least-once retry without stable deduplication is insufficient; exact-once delivery cannot be promised by subprocess success alone. If a runner fails after paid requests but before snapshot push, the next run undercounts the provider's actual consumption; the cap is a per-durable-ledger heuristic, not a guaranteed account-wide cap. Another client using the same key has no shared ledger. `send` can also run directly and relies on implicit repository context without a privacy check.

**Failure scenario**

The issue is accepted by GitHub, but network disconnection occurs before `git push`, or the runner terminates after successful issue creation. Next day checkout reads the previous SQLite snapshot and repeats the alert or summary; paid calls can be repeated without preserved counts. Under persistent Git rejection, no durable snapshot exists beyond an ephemeral runner. This can cause missed notifications, duplicate notifications and quota overrun. No live issue was created during review.

**Recommended remediation**

1. Publish a durable checkpoint including pending outbox and call ledger **before** delivery. Only one scan publisher at a time; explicitly verify destination and ref.
2. Give each message a stable deterministic delivery key (e.g. UUID stored with the event and included in an issue body marker), and persist remote issue ID/status. Reconcile ambiguous outcomes by looking up that marker before retrying. Specify how simultaneous deliveries are prevented.
3. Persist post-delivery changes separately; bound command time, retry push only on classifiable conflicts, and leave actionable failure diagnostics. Store last successfully pushed checkpoint. For the prototype, use a modest durable reservation strategy or provider usage reconciliation to bound lost call counting; document that shared-key account usage is outside the local cap.
4. Restrict `send` to positively verified private repo and intended branch/context; check GitHub email notification via supervised pilot, not merely CLI exit code.

**Acceptance criteria**

- Tests with local mock issue service and local Git remote kill/fail at each checkpoint: before issue creation, after creation before sent write, after sent write before push, and after push.
- Reconciliation produces no duplicate issue for the same stable key and no lost pending message; failed persistence is surfaced and retriable.
- Simulate a failed publication of usage and verify quota reconciliation/reservation prevents silent erroneous cap claims. Normal retries still work if issue creation truly failed.

**Reviewer comment**

> External issue creation runs before the checkpoint is persisted remotely; a runner crash or rejected push makes the operation ambiguous. Publish pending events first, use stable message IDs and reconcile issue creation before retries. Treat the quota ledger as a separate durability invariant.

### SWE-004 — Empty refresh leaves obsolete observations current

- **Severity:** S1
- **Confidence:** High
- **Classification:** Confirmed defect
- **Category:** Functional correctness / cache consistency
- **Location:** `tripwatch.py`, `App.once` L284–291, `fetch` L293–317, `assess` L347–370, `scan` L469–475; `tests.py` L191–199.
- **Applicable standard:** ISO/IEC 25010 functional correctness; cache invalidation; supplier calendar contract [R5, R7].
- **Estimated remediation effort:** M

**Observation**

```python
out = self.once(..., fresh)
got = [q for q in (out or {}).get("prices", []) if q.get("price") and q.get("return_date")]
if got: self.db.c.execute("delete from obs where scanned=? ...", ...)
for q in got: put(...)
```

Hotel calendar uses the same conditional deletion. `None` means intentionally reused cache; `{"prices": []}` may mean successful response without offers. Both become an empty list and are indistinguishable at the delete condition.

**Engineering analysis**

An authoritative empty set replaces the previous set, whereas a cache hit or failed fetch must not erase it. The code conflates three states. Because `assess` looks at rows with the current scan day, yesterday's snapshots are not automatically used as new; the defect occurs during refresh on the *same date*. A successful empty response can leave old rows eligible and produce a successful scan; confirmation mitigates some false alerts but does not correct historical/chart values or status. A partially malformed response should not be treated as authoritative empty (SWE-005).

**Failure scenario**

The probe scanned then forced a new scan with every flight calendar returning `prices: []`. It observed 642 rows before and after, 183 offered date pairs and zero problems. Prices no longer returned remain visible as latest, and the scheduler delays the next scan. A sold-out hotel has an equivalent problem.

**Recommended remediation**

Represent result as explicit `cached`, `successful-empty`, `successful-data`, `failed`. Validate completeness/status then replace the relevant range in a single transaction regardless of row count. Persist fetched marker only after that replacement. Mark no-offer scans distinctly from failures; never falsely show old observations as fresh. Preserve other ranges and historical days.

**Acceptance criteria**

- Force empty response after successful same-day scan: requested range is cleared; no old current offers; an accurate no-offers or error status.
- Simulate cache hit and supplier failure separately: both preserve previous snapshot with correct stale/error semantics.
- Existing partial-window and sold-out individual-date tests still pass; add all-empty flight and hotel cases.

**Reviewer comment**

> The `if got` condition preserves stale observations for a successful empty response. Distinguish recognised cache reuse from authoritative empty and errors; replace the requested covered range atomically even when it has zero offers.

### SWE-005 — Supplier boundaries fail open on missing eligibility and abort on malformed data

- **Severity:** S1
- **Confidence:** High
- **Classification:** Confirmed defect
- **Category:** Functional correctness / external reliability
- **Location:** `tripwatch.py`, `SerpApi.get` L80–94, `resolve` L241–273, `fetch` L293–317, `confirm` L382–415, `scan` L468–475.
- **Applicable standard:** CWE-20 input validation class (conceptual); NIST SSDF PW.7/PW.8; official SerpAPI result contract [R5–R8].
- **Estimated remediation effort:** M

**Observation**

```python
its = [i for i in o.get("best_flights", []) + o.get("other_flights", []) if i.get("price")]
fit = [i for i in its if i.get("total_duration", 0) <= r["max_outbound_hours"] * 60]
...
legs = i.get("flights", []); m = i.get("total_duration", 0)
...
except (DataError, BudgetReached) as e: ...
```

Missing duration defaults to zero, empty legs produce incorrect stop labelling, and prices/dates are checked mainly for truthiness. Missing name/token/airport keys, non-object JSON, invalid dates, malformed lists and wrong numeric types can throw `KeyError`, `TypeError`, `AttributeError` or `ValueError`. The adapter's error handling does not cover the per-engine data schema. The provider documents separate engines and a response search status; not every response is a complete valid quote.

**Engineering analysis**

External success requires positive evidence of required conditions, not an absent field interpreted as a favourable value. This is not a critique of explicitly documented approximate pricing: the outbound duration constraint is stated as enforced. A missing field should never be equivalent to a compliant itinerary. The per-watch exception handler covers expected operational failures but cannot isolate predictable malformed supplier data. A bad row can prevent later watches from processing and exacerbate SWE-002.

**Failure scenario**

A mocked exact-date provider returned price £100 and one flight leg, with no total duration. The scan created an alert specifying `0h00 outbound`; no problem was recorded. A response containing unexpected types can instead abort the scan without its ordinary per-watch error state. The frequency of live malformed responses is not established.

**Recommended remediation**

Introduce small, engine-specific validated response mappings at the adapter boundary (typed dataclasses or explicit parsing; no third-party framework needed). Validate search status, price as finite positive numeric value and defined currency/units, real date pairs within queried ranges, complete nonempty itinerary, actual positive duration and stop count, and token/property identity. Distinguish no inventory from schema failure. Convert expected parsing problems to a sanitized structured `DataError` and isolate by watch; do not broadly swallow programming errors. Use recorded sanitised contract fixtures plus targeted supervised supplier calls.

**Acceptance criteria**

- Missing, zero, string or out-of-range duration, missing legs, negative/NaN price, invalid date, empty hotel token, provider error payload and malformed top-level response cannot create a qualifying alert.
- One malformed watch produces a useful failure state; subsequent independent watches scan.
- A valid supplier-confirmed price fixture and real supervised comparison prove the adapter implements the current documented contract.

**Reviewer comment**

> `total_duration` defaulting to zero makes an incomplete response pass a hard watch constraint. Validate required eligibility fields and per-engine response shapes once at the supplier boundary, returning an explicit data error rather than silently confirming or aborting the whole scan.

### SWE-006 — Calendar baselines and shown prices ignore duration feasibility

- **Severity:** S2
- **Confidence:** High
- **Classification:** Confirmed defect (semantic mismatch; live magnitude unmeasured)
- **Category:** Functional correctness / data semantics
- **Location:** `tripwatch.py`, `App.rules` L154–160, `series` L276–280, `fetch` L302–305, `totals` L325–345, `assess` L347–370, `confirm` L385–391; `webui.py` L97–99.
- **Applicable standard:** ISO/IEC 25010 functional appropriateness/correctness; SerpAPI calendar and exact-search filters [R5–R6].
- **Estimated remediation effort:** M

**Observation**

```python
# calendar
out = self.once(dict(engine="google_flights_calendar", ...,
    travel_class=CABIN[r["cabin"]], stops=r["max_stops"] + 1, adults=1, ...), fresh)
...
ok = lambda a, b: DAYS[D(a).weekday()] in r["depart"] and DAYS[D(b).weekday()] in r["return"] and (D(b) - D(a)).days in r["days"]
...
fit = [i for i in its if i.get("total_duration", 0) <= r["max_outbound_hours"] * 60]
```

Calendar observation sets contain date and price only. All such prices participate in historical and current medians, candidate ranking, summary and charts; only exact-date confirmation applies the outbound-duration limit. Series identity contains stop count but not duration. README says trip type sets journey duration and summary calls figures prices per person; `idea.md:13–16` describes a trip defined by duration, not just any date-matched fare.

**Engineering analysis**

A baseline computed from unconstrained calendar results is not a baseline of compliant itineraries. The supplier's calendar endpoint supports stops and airlines but its documented parameters do not include the exact-flight API's `max_duration` [R5–R6]. It is reasonable to use calendars as a cheap approximate signal; it is not reasonable to claim baseline and displayed candidate price are fully duration-constrained. Exact confirmation can filter false positives before email, but cannot recover false negatives due to a systematically too-low baseline or candidate ranking. No claim is made that the initial one-adult or hotel occupancy limitations are bugs in themselves.

**Failure scenario**

A 5-hour weekend has a £100 slow itinerary on each comparison date and £300 duration-compliant ones. A valid £190 fast fare might be rejected against the £100 calendar-derived normal, although it is 37% lower than the compliant comparison price. Conversely, the displayed £100 calendar candidate may not be feasible. As the supplier response distribution is unknown, this is a concrete counterexample, not measured live incidence.

**Recommended remediation**

Keep inexpensive calendars, explicitly distinguish "calendar estimate" from "duration-validated quote" and normal of estimated fares from normal of validated fares. Prefer collecting enough stratified exact confirmations over time to support duration-constrained baselines if the budget allows. Separate series by all filter/provenance semantics for qualified observations. Do not pay for exhaustive exact-date requests or claim precision not available from the supplier. When directly comparing a validated fare against an unvalidated baseline, include that limitation.

**Acceptance criteria**

- Fixtures with slow cheapest and faster higher-priced itineraries demonstrate accurate provenance in baseline, reports, and state API; no calendar estimate represented as confirmed.
- A documented decision about whether the baseline is comparable or explicitly approximate; regression test showing constrained and unconstrained series do not silently mix if both are introduced.
- Supervised comparison with real data before claiming accuracy.

**Reviewer comment**

> We filter the journey duration only in confirmation; every calendar quote enters the median and shown prices. Either collect duration-qualified comparison data or explicitly label the baseline and calendar prices estimates, not prices for the exact constrained trip.

### SWE-007 — 'Live' confirmation and forced refresh permit upstream caching

- **Severity:** S2
- **Confidence:** High
- **Classification:** Confirmed defect (request parameters); probable stale supplier results
- **Category:** Functional correctness / cache semantics
- **Location:** `tripwatch.py`, `SerpApi.get` L80–94, `once` L284–291, `fetch` L302–305,311–313, `confirm` L386–388,405–406; README L95–96,113–114.
- **Applicable standard:** SerpAPI `no_cache` documented for calendar, exact flight and hotel engines [R5–R8]; explicit freshness semantics.
- **Estimated remediation effort:** S

**Observation**

```python
out = self.call(**req); self.fetched.add(k)
...
o = self.call(engine="google_flights", ..., outbound_date=x["out"], return_date=x["back"], ...)
...
o = self.call(engine="google_hotels", ..., check_in_date=i.isoformat(), check_out_date=o_.isoformat(), ...)
```

None of these requests specifies `no_cache`. The `fresh` argument bypasses only the stored request cache across separate application instances; within-run reuse remains intentional.

**Engineering analysis**

SerpAPI defaults to permitting a cache hit for matching requests for up to an hour. The first exact query differs from the calendar request, so it is not necessarily served from the calendar cache, and the documented one-hour cache does not imply every response is stale. But a repeated exact query (same watch or another with identical parameters) can be cached and marked "confirmed" now. A deliberate forced scan can get old upstream calendar data while being advertised as fresh. This undermines the claim without guaranteeing actual incorrect prices in any given run.

**Failure scenario**

At 10:00 a flight quote is confirmed; the fare disappears at 10:10. A user forces the same query at 10:15, or another related watch confirms identical dates. The provider is permitted to return its earlier result; the system treats it as a live query, and increments the local request ledger even though provider cache hits are free [R5–R8].

**Recommended remediation**

Define two freshness modes: scheduled calendar cache acceptable, explicit user refresh and confirmation freshness requested. Set `no_cache="true"` for the latter (or use a very explicit, disclosed cache TTL if quota economics require it). Record provider metadata and actual observation time where available; do not treat request time as proof of current booking availability. Retain intentional deterministic sharing of calendar requests within a run if compatible with this contract.

**Acceptance criteria**

- Spy source verifies that forced refresh and exact confirmation send expected cache-control parameter, whereas standard scheduled reuse is deliberate.
- Simulated upstream cache returns stale results unless bypassed; refresh/confirmation uses the bypass.
- Update request budget estimate/contract to account for cache policy; supervise supplier tests without promising price or booking availability beyond the observation.

**Reviewer comment**

> `fresh` only affects our local cache. SerpAPI can serve a matching request for an hour by default, including repeated confirmation calls. Propagate explicit freshness policy to the provider and record observation provenance.

### SWE-008 — Combined discount/target matches bypass watch-wide target deduplication

- **Severity:** S2
- **Confidence:** High
- **Classification:** Confirmed defect
- **Category:** Functional correctness
- **Location:** `tripwatch.py`, `App.judge` L373–379, `seen` L417–422, `check` L438–454; README L54–56.
- **Applicable standard:** Consistency with explicit deduplication contract; idempotency principle.
- **Estimated remediation effort:** S

**Observation**

```python
return any((abs((D(d) - D(x["out"])).days) <= 7 or not x["cheap"]) and x["total"] > .95 * t
           for d, t in q if not x["target"] or t <= w["target_price"])
```

A target-only hit has `cheap=False`, therefore the expression deduplicates it across dates. But a hit satisfying both (normally common for a discounted fare below target) has `cheap=True`; deduplication becomes date-local even though the alert headline describes a target hit.

**Engineering analysis**

Two independent trigger types are tracked as boolean calculation outcomes but the persisted schema's `kind` records baseline maturity, not trigger type. The algorithm cannot consistently distinguish target-wide versus date-local state. The documented policy promises one target alert across qualifying dates in 30 days, except a further 5% reduction; independent discount alerts are allowed but should not misrepresent repeated target notifications.

**Failure scenario**

With target £4,000, an alert at £1,900 for 15 April is persisted. A later, far-away June departure at £2,000 meets both tests. The probe returned `False` from `seen()`, so it is eligible for another target headline despite being more expensive. This fails the advertised watch-wide target rule. Existing `test_target_price` tests a target-only (not also discounted) case.

**Recommended remediation**

Persist the triggered reason(s) and an explicit deduplication scope. Evaluate target eligibility against the lowest relevant watch-wide prior target alert; evaluate discount date clusters independently. If the target event is suppressed but discount independently qualifies, emit as a discount-only event instead of repeating the target message. Specify exact boundary (5% cheaper qualifies) and compare against the last appropriate event(s).

**Acceptance criteria**

- Two distant dual hits at 1,900 then 2,000 trigger only one target event within 30 days; a new date-cluster discount event is separately classified if intended.
- A price exactly 5% lower is eligible; a higher price is not a repeated target event; changing targets is tested.
- Existing target-only and no-repeat tests still pass.

**Reviewer comment**

> A qualifying discount sets `cheap=True`, which disables watch-wide target dedup for dual hits. Store trigger type(s) and independently apply target-wide and date-cluster deduplication.

### SWE-009 — A superseded queued manual scan can be silently dropped

- **Severity:** S2
- **Confidence:** High
- **Classification:** Structural risk
- **Category:** Reliability / scheduling
- **Location:** `.github/workflows/scan.yml` L5–9,22,27; `.github/workflows/watch.yml` L22–23,73–85; `webui.py`, `Backend.scan` L163–168.
- **Applicable standard:** GitHub Actions concurrency semantics [R9]; explicit operation reliability/idempotency.
- **Estimated remediation effort:** S

**Observation**

```yaml
concurrency: { group: tripwatch }
...
run: python tripwatch.py scan ${WATCH:+--watch "$WATCH"}
```

Both scan workflows share a concurrency group. The comment in the edit workflow correctly notes that a waiting run may be replaced, and an all-due scan covers new watches; however, explicit `--watch` scans bypass due checks and are not represented as persistent requests. The UI immediately returns "Scan started on GitHub" when dispatch succeeds.

**Engineering analysis**

Default Actions concurrency allows a single pending job/run, superseding an earlier pending one. For scheduled "scan everything due", coalescing is reasonable; for a requested scan of a watch not due, the request is non-coalescible unless stored. GitHub documents an optional queue mode in its current workflow syntax [R9]; use it if supported in the actual runner environment. Avoid replacing this small scheduler with complex infrastructure.

**Failure scenario**

A scan is running. The owner manually refreshes watch A, not otherwise due; it waits. Dispatch of watch B replaces the pending A run. B runs; A is never refreshed. A subsequent all-due schedule will not necessarily pick A up until its normal cadence. Dispatch success is not evidence execution happened.

**Recommended remediation**

Enable appropriately bounded queueing for explicit scan requests where available, or store idempotent watch-scan requests with expiry in durable state and let any scan drain them. Retain coalescing for equivalent all-due runs. Show dispatch acceptance as such, and surface resulting failure/cancellation.

**Acceptance criteria**

- Simulate two manual requests for different not-due watches while another job is active; neither disappears without an explicit cancellation/result.
- Multiple equivalent all-due requests can still coalesce safely.
- Verify the selected queue/concurrency syntax against GitHub in a non-sensitive private test deployment.

**Reviewer comment**

> The concurrency group intentionally coalesces due scans, but a queued manual `--watch A` request can be replaced by B and never run. Queue manual requests or persist them so an all-due scan can drain them; don't equate dispatch with execution.

### SWE-010 — File replacement and read-modify-write are not atomic across processes

- **Severity:** S2
- **Confidence:** High
- **Classification:** Structural risk
- **Category:** Data persistence / concurrency
- **Location:** `tripwatch.py`, `App.__init__` L130–137, `save` L142–143, `add` L207, `add_many` L222–233, `resolve` L273; `webui.py` L13,134–152,230–233; `edit.sh` L9–16.
- **Applicable standard:** CWE-362 race-condition class [R12]; atomic replacement; isolation of shared state.
- **Estimated remediation effort:** M

**Observation**

```python
self.watches = json.loads(self.wfile.read_text("utf-8")) if self.wfile.exists() else []
...
self.wfile.write_text(json.dumps([...], indent=2, ensure_ascii=False) + "\n", "utf-8")
...
try: return [self.add(d, trip, cat, group=group, **opt) for d in names]
except SystemExit as e: self.watches[:] = before; self.save()
```

Each `add` writes the list immediately; multi-add rolls back only on `SystemExit`. JSON writes truncate the destination file before writing. Resolutions and status also use direct writes. The HTTP RLock serialises handlers in one server process only. `edit.sh` replays edits on remote conflict, but connected UI makes a normal push without replay or recovery (`webui.py:50–54`).

**Engineering analysis**

JSON file replacement is not transactional at filesystem or multi-process level. The documented CLI and local server can legitimately run concurrently. A read-modify-write sequence must be protected as a unit, rather than only individual writes. Direct overwrites also risk partial files if interrupted. Git's normal non-fast-forward push prevents some lost remote updates, which is good, but leaves connected UI with a locally committed, failed-to-push mutation and possible rebase conflict. Existing concurrency tests cover edit.sh under competing local Git fixtures, not independent local writers.

**Failure scenario**

Two local commands/processes read the same watch list, each adds a different watch, and last writer overwrites the first. A crash after the first destination of `add_many` but before the second/rollback leaves a partial group, contradicting the function's all-or-none promise. In connected mode, a workflow edit can land after UI pull and before UI push, yielding push rejection without durable replay semantics; local and remote differ until reconciled.

**Recommended remediation**

Compute and validate the full mutation before persistence. Use a single atomic replace (`tempfile` in the same directory, flush/fsync as appropriate, `os.replace`) with process-wide locking or optimistic version/CAS around read-modify-write; use the same strategy for resolutions. Consider a tiny file-backed command/replay protocol for UI changes or route connected edits through the existing workflow. Keep scan-derived state separate; no database service is required.

**Acceptance criteria**

- Parallel CLI/server tests preserve both edits or report a retryable conflict without partial corruption.
- Inject termination/write failures and invalid second destination; original or complete new file is present, never truncated or partially committed group.
- Simulate UI push rejected after concurrent remote edit; reconciliation preserves or explicitly rejects both intents.

**Reviewer comment**

> The RLock covers only one HTTP process; JSON files are overwritten in place and add_many persists each intermediate watch. Validate as a batch, atomically replace one file and add a shared-process/version boundary or explicit conflict handling.

### SWE-011 — Watch identity and resolution cache are insufficiently versioned

- **Severity:** S2
- **Confidence:** High
- **Classification:** Confirmed defect; further cache risk
- **Category:** Data integrity / configuration management
- **Location:** `tripwatch.py`, `App.__init__` L127–143, `add` L198–205, `resolve` L241–273, `series` L276–280.
- **Applicable standard:** Stable entity identity; configuration-aware cache keys; ISO/IEC 25010 data integrity/functional correctness.
- **Estimated remediation effort:** M

**Observation**

```python
return json.dumps([w["destination"], w.get("origin"), self.cats.get(w["category"], {}).get("hotel_class"), w.get("hotel_names")], ensure_ascii=False)
...
old = {x for t in ("scans", "alerts", "rejected") for x, in self.db.c.execute(f"select distinct watch from {t}")}
while i in old or any(x["id"] == i for x in self.watches): ...
...
if w.get(side + "_id"): continue
```

The comment at L201 asserts IDs are never reused, but only the active list and IDs contained in three event tables are checked. Resolution keys omit effective default origin (when absent from watch), localization settings and resolver version; cached IDs are not refreshed when these change.

**Engineering analysis**

A watch's stable business identity and a supplier lookup's cache key are different constructs. A slug derived from mutable watch properties is adequate for display, but not for later association with scans if it is recycled before its first completed run. The current resolution key conflates different effective parameter sets when defaults are changed; README explicitly supports editing presets. Separate data identity from cache provenance and invalidate by effective input.

**Failure scenario**

Probe added a watch, removed it without scanning, then re-added identical settings; the slug was reused. A scan already in flight for the removed watch could publish results under this new watch's ID (particularly if a different configuration yields the same slug). Separately, a watch originally using default London may silently continue using the stored London airport IDs after the operator changes the default to another city. The latter is static reasoning, not live supplier observation.

**Recommended remediation**

Use a generated stable UUID/ULID or permanent ID registry independent of human-friendly slug. Use normalized resolved-cache keys including effective origin, destination, class, requested hotels, localization and relevant resolver/schema version; invalidate stale entries when effective inputs change. Scope historical prices by relevant normalized query dimensions. Preserve read compatibility with IDs already persisted, using a versioned migration.

**Acceptance criteria**

- Delete-before-first-scan and re-add generate different IDs, including during a competing scan.
- Changing default origin/localization causes appropriate re-resolution, rather than silently reusing old cached IDs.
- Existing watch/alert relationships survive migration; separate route-level history reuse remains intentional and tested.

**Reviewer comment**

> The never-reuse invariant depends on the watch already having written an event row, and resolution keys omit effective defaults. Use durable generated identity for watches and cache by normalized effective supplier inputs.

### SWE-012 — No CI gate and supplier contract/failure coverage incomplete

- **Severity:** S2
- **Confidence:** High
- **Classification:** Structural risk
- **Category:** Testing / quality assurance
- **Location:** `.github/workflows/scan.yml` L1–32 and `watch.yml` L1–89; `tests.py` L1–233, `tripwatch.py`, `Fake` L607–634; `idea.md` L22–28.
- **Applicable standard:** NIST SSDF PW.7 (review/analyse human-readable code), PW.8 (test executable code), RV.1; ISO/IEC/IEEE 12207 verification/validation processes [R2–R3].
- **Estimated remediation effort:** M

**Observation**

```yaml
# scan.yml
on:
  schedule:
    - cron: "17 5 * * *"
  workflow_dispatch:
...
# watch.yml
on:
  workflow_dispatch:
```

These are the only tracked workflows; neither invokes the 38-test suite. Both automate real application operations rather than verification. The tests use `Fake.get`, whose outputs conform to the implementation's own assumptions, and mocked `gh`. No automated test of actual HTTP route behavior, provider contract fixtures or destructive interruption at async boundaries exists in the tree.

**Engineering analysis**

The test suite is considerably better than common prototype coverage: it includes multiple real Git clients, no-regression cases for alerts, caps and deterministic synthetic data. The issue is not count or lack of a huge testing framework; it is absence of automatic entry gates and gaps at the key external contracts. The reviewed main branch API reports `protected=false` and no required status checks; private deployment rules are unknown. The user should not be required to run tests manually for every upstream update. The current prototype is specifically documented as unproven on real prices/scheduling.

**Failure scenario**

A change to a provider field, shell quoting or transactional ordering is pushed to main, then pulled into the private repository. Nothing automatically exercises the existing suite before the next scheduled scan. A fake supplier may keep returning the old happy-path schema even as the real service changes. The extra probes in this review demonstrate tests that currently pass despite defects.

**Recommended remediation**

Add CI on push and PR with read-only token, pinned actions, Python 3.11 and 3.12 (or narrow supported range), tests, Python lint, JS syntax and shell/workflow schema lint. Use sanitized provider fixtures and explicit adverse data shapes. Exercise handler/HTTP access controls and Git/notification fault paths. Require review/test checks for upstream code as feasible; validate the private deployment separately without automatically scanning external services.

**Acceptance criteria**

- CI runs 38 existing tests plus S1 regression tests on supported versions and produces visible status; deliberately failing test blocks upstream release.
- Include at least one sanitized contract fixture per engine and negative fixtures for absent/invalid fields; run isolated Git/issue failure cases.
- Record evidence of controlled live supplier and private workflow/notification test with test data and no credential leakage.

**Reviewer comment**

> The repository has a good offline suite but no automatic test gate; Fake and mocked gh do not test real provider contracts or failure boundaries. Add read-only CI and targeted contract/fault-injection tests before treating normal operations as verified.

### SWE-013 — No retention, schema evolution or tested recovery protocol

- **Severity:** S2
- **Confidence:** High
- **Classification:** Structural risk
- **Category:** Data engineering / operations
- **Location:** `tripwatch.py`, `Store.__init__` L98–109, `post` L112–114, `totals` L325–330, `send` L547–555, CLI removal L690; `save.sh` L9–17.
- **Applicable standard:** ISO/IEC 25010 recoverability/maintainability; SQLite schema and backup guidance [R11, R13]; GitHub large-file limits [R14].
- **Estimated remediation effort:** M

**Observation**

```sql
create table if not exists obs(scanned text, series text, d1 text, d2 text, price real,
    primary key(scanned, series, d1, d2));
...
create table if not exists alerts(day text, watch text, d1 text, d2 text, item text,
    total real, normal real, kind text, detail text);
```

```python
since = (self.today - timedelta(180)).isoformat()
...
if n.cmd == "remove": app.watches.remove(w)
```

The analysis reads up to 180 days, but storage grows indefinitely. No schema version, migration scripts, explicit NOT NULL/check constraints on logical mandatory fields, verified backup/restore or retention mechanism is tracked. Removing a watch removes only its current JSON definition; observation/alert/resolution records, issues and prior Git history remain. Probe confirmed 642 observation rows and cached resolution remained after removal.

**Engineering analysis**

Retaining some shared route history is intentional and useful. A distinction is needed between stop-watching, delete active configuration, expire old history and erase personal data from Git history/issues/backups. README does not promise complete permanent deletion, but UI's removal wording `for good` (L119) is stronger than data semantics. Committing SQLite snapshots indefinitely creates both file growth and repository history growth; GitHub rejects regular files above 100 MiB [R14]. No actual capacity failure was measured. Git is a useful recovery source but not evidence of rehearsed consistent restoration across SQLite, JSON and issue IDs. `CREATE IF NOT EXISTS` cannot change a pre-existing table when a future release alters a schema.

**Failure scenario**

A future release adds a new column/constraint, but a deployed DB keeps the old shape. Positional INSERT or SELECT assumptions fail on live data while tests create fresh schema. Over time, accumulated observations and obsolete outbox records increase snapshot size and push overhead. A user deleting a watch believes itinerary data is permanently removed; historical clones and issues still hold it.

**Recommended remediation**

Add `PRAGMA user_version` or migrations table, tested small forward migrations with backup/restore/rebuild path, proper constraints for mandatory and numeric/date fields, and explicit event lifecycle. Preserve genuinely shared quote history only as long as required (e.g. 180 days plus defined buffer); separately expire sent/stale outbox and diagnostics. Specify whether and how deleted itinerary history is purged, including limitations of Git and issues. Monitor SQLite file and Git repository growth against a defined bound; if persistence outgrows lightweight Git, reassess durable storage based on measured size, not fashion.

**Acceptance criteria**

- Upgrade test from previous schema snapshot without loss; integrity check and tested restore from last durable checkpoint.
- Simulated months of data show bounded active DB size and no change to intended baseline window; old outbox states are explicitly expired.
- Document remove vs delete semantics, including irreversible or external retention; verify purging never unintentionally removes still-shared history.

**Reviewer comment**

> CREATE IF NOT EXISTS is initialisation, not migration; the history window is bounded only at read time. Add a schema version, retention and restore procedure, and distinguish stopping a watch from deleting its persisted history and Git/issue copies.

### SWE-014 — Date-first index and repeated historical reads scale poorly

- **Severity:** S2
- **Confidence:** High
- **Classification:** Structural risk (inefficient query plan confirmed; production latency unmeasured)
- **Category:** Performance / scalability
- **Location:** `tripwatch.py`, `Store.__init__` L102–109, `App.totals` L325–345, `assess` L347–370, `movement` L496–505, `summary` L516–519, `status` L562–579; `webui.py` L90–105.
- **Applicable standard:** SQLite multi-column index and query-planner guidance [R15]; bounded complexity.
- **Estimated remediation effort:** S

**Observation**

```sql
primary key(scanned, series, d1, d2)
```
```python
def load(s): return self.db.c.execute("select scanned,d1,d2,price from obs where series=? and scanned>=?", (s, since)).fetchall()
...
peer = [x for x in groups[n, da.weekday()] if abs(x[1] - dep) <= 60]
```

Observed query plan: `SEARCH obs USING INDEX sqlite_autoindex_obs_1 (scanned>?)`, not a leading equality lookup by `series`. Several report paths repeatedly recompute totals and assessments. Scan status and dedup also repeatedly query the event tables, which have no secondary indexes. `assess` filters the peer list for each current candidate; for group size H and C candidates this is roughly O(C × H) (plus medians).

**Engineering analysis**

With a handful of watches and the 240-call cap, actual latency might be entirely acceptable (the full offline suite took around 12 seconds, not a production load benchmark). At larger history sizes the DB must scan recent entries across unrelated series, while Python repeatedly materialises and analyses them. The read cache in `webui.py` mitigates some UI recomputation. This is not a demonstrated production bottleneck or need for distributed computing.

**Failure scenario**

As more routes and hotels are scanned over six months, an unrelated watch's read touches date-qualified rows for many other series. Summary/status work and periodic UI reads can become slower, particularly while all HTTP requests are serialised (SWE-015).

**Recommended remediation**

Add `CREATE INDEX ... ON obs(series, scanned)` in a versioned migration and targeted indexes such as `scans(watch,note,day)`, `alerts(watch,day)`, `calls(day)` only after plan/benchmark validation. Change monthly count to a bounded ISO-date range if that helps use the index. Avoid re-computing analyses for the same watch and snapshot within a report; use sorted/bisected peer ranges if profile warrants it. Prune history as SWE-013. Do not introduce separate analytics services.

**Acceptance criteria**

- `EXPLAIN QUERY PLAN` demonstrates series equality plus date range on representative data.
- Measure full scan analysis and state API against representative 5-, 20- and optionally 100-watch synthetic histories; document time/memory and regression budget.
- No behavioural change in calculation tests, and no unbounded caching or extra external calls.

**Reviewer comment**

> The observation PK is date-first while the hot query is series equality + date range. Confirm the alternative plan with representative data, add a series-leading index in the migration and reuse analysis results within reports before considering larger architecture.

### SWE-015 — Loopback HTTP assumes all local callers trusted; request lifecycle is not bounded

- **Severity:** S2 (S1 if multi-user host or network deployment)
- **Confidence:** High
- **Classification:** Structural risk
- **Category:** Security / reliability
- **Location:** `webui.py`, `handler` L205–237 and `serve` L240–252; `Backend.scan` L163–177; global lock L13.
- **Applicable standard:** CWE-862 authorization concept, CWE-400 resource consumption; Python `http.server` security guidance [R12, R16]; ASVS access control/error-handling objectives.
- **Estimated remediation effort:** M

**Observation**

```python
return self.headers.get("Host") in hosts and (o is None or o.removeprefix("http://") in hosts)
...
b = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 100_000)) or b"{}")
...
with LOCK: out = f(b)
...
srv = ThreadingHTTPServer(("127.0.0.1", port), handler(be, port))
```

Host and Origin checks plus JSON content type protect against common browser cross-origin attacks; the smoke test confirmed foreign Host/Origin rejection. But no per-launch credential is required for direct local callers with no Origin. No read timeout or validated lower bound on `Content-Length` exists; negative lengths can result in a read-to-EOF, and oversized payloads are truncated rather than rejected. Per-request threads can accumulate. Scans hold a global RLock throughout network calls with 90-second supplier timeouts. Errors return raw exception class and message; logs are suppressed.

**Engineering analysis**

Loopback is a network boundary, not user/process identity. For a single-user, trusted local workstation this is a proportionate prototype choice; it is not equivalent to a hosted production authentication mechanism. Other local users/processes could reach private trip information or initiate billable scans through API routes. Browser-origin guards cannot authenticate raw local clients. Resource exhaustion is conditional (local access required) and scanner latency can naturally serialise UI operations. No remote exploit or cross-origin browser bypass was demonstrated, so no CVSS score is asserted for the intended context.

**Failure scenario**

A second local process sends permitted JSON requests directly, reads `/api/state`, or requests a scan. Malformed or slow local requests occupy threads while a legitimate request is blocked on the scan lock; a long scan may hold the lock for many supplier calls. If deployed behind a proxy/shared host, trust assumptions change materially.

**Recommended remediation**

Keep loopback binding and origin/host restrictions. Add random per-launch capability/session with secure bootstrap (not exposed to other origins); require it on state-changing and private-read requests, disclose local threat model, and refuse network bind. Validate content length (0–limit, reject invalid/oversized with 400/413), enforce socket/read deadline and bounded concurrency, and provide structured sanitized errors/logs. Separate long-running scan task ownership from short state reads (e.g. one bounded worker and status) if local scans demonstrably block desired availability. For hosted service use hardened server and genuine auth/authz rather than extending `http.server`.

**Acceptance criteria**

- Direct unauthorised local request cannot read or mutate state; normal same-origin browser works; wrong Origin/Host remains 403.
- Tests for missing/negative/oversized/slow bodies reject promptly without exhausting worker slots.
- A long-running local scan has observable timeout/status and does not silently permit overlapping scans; no internal paths/secret details in client error output.

**Reviewer comment**

> Host/Origin checks are good browser isolation but aren't authentication for local clients. Bound input size/time and concurrency, add a per-launch capability for private operations, and retain the single-user loopback-only deployment boundary.

### SWE-016 — Mutable workflow actions and broader-than-needed permissions

- **Severity:** S2
- **Confidence:** High
- **Classification:** Structural risk
- **Category:** Dependencies / build integrity / security
- **Location:** `.github/workflows/scan.yml` L8,12,20–25; `.github/workflows/watch.yml` L21,26,33–36,77–82.
- **Applicable standard:** NIST SSDF PW.4 and secure build practices; GitHub secure-use reference: pin full-length action commit SHA and minimise token permissions [R3, R17].
- **Estimated remediation effort:** S

**Observation**

```yaml
permissions: { contents: write, issues: write }
runs-on: ubuntu-latest
...
- uses: actions/checkout@v4
- uses: actions/setup-python@v5
  with: { python-version: "3.12" }
```

Both workflows use official GitHub-owned actions pinned to mutable major tags, a rolling runner and Python minor release. The edit job gets issue-write capabilities although it only needs content changes and read access for repo metadata. Workflow-wide permissions are applied to both jobs.

**Engineering analysis**

Mutable action tags and runner drift degrade reproducibility and broaden the consequence of a compromised dependency. Official first-party actions are a positive trust signal; no current CVE or compromised version was established. Pinning commits does not pin the underlying environment or eliminate all supply-chain risk. The scan genuinely needs writes to contents/issues in current design, so disabling all writes would break it. Separate by job and reduce persisted checkout credentials where practical.

**Failure scenario**

A major tag is moved or runner tooling changes unexpectedly. Code can run with repository write permissions and private-state access. Under a non-malicious change, previously working workflow behavior can also change silently. The edit job's unnecessary issue write expands damage potential.

**Recommended remediation**

Pin each action to a reviewed full commit SHA, annotate intended version, define update cadence or Dependabot for GitHub Actions. Explicitly pin/declare supported Python/toolchain and choose stable runner family rather than unbounded latest if reproducibility matters. Use per-job token permissions; edit does not require issues write, test CI requires no write. Where push is needed, use controlled explicit credentials and cleanup. Document dependency/toolchain prerequisites and project licence status (no licence was found; permission to distribute cannot be assumed solely from public visibility).

**Acceptance criteria**

- Workflow action refs are immutable verified upstream SHAs, updates reviewed by CI; permissions documented per job.
- No issue-write access for edit-only/test jobs; private scan still pushes and creates intended issue in isolated test repo.
- Supported toolchain can be reproduced and tested; dependencies/licence inventory includes external actions and tools without unsupported CVE claims.

**Reviewer comment**

> These workflows operate on private state with write tokens. Pin action refs to verified full SHAs and scope token permissions to each job; keep the official minimal dependency stack rather than adding build complexity.

### SWE-017 — Validation differs by entry point; explicit invalid zeroes become defaults

- **Severity:** S3
- **Confidence:** High
- **Classification:** Confirmed defect
- **Category:** Code quality / functional correctness
- **Location:** `tripwatch.py`, `App.add` L184–197, `check_alerts` L594–598, `set_alerts` L601–604, CLI add L674–677; `webui.py`, `Backend.clean` L107–117, `preview` L119–128.
- **Applicable standard:** Single source of validation, DRY; CWE-20 input validation concept; ISO/IEC 25010 functional correctness.
- **Estimated remediation effort:** S

**Observation**

```python
w = {"destination": dest.strip(), ..., **{k: v for k, v in opt.items() if v or (k == "min_saving" and v == 0)}}
...
trial = {k: v for k, v in {**w, **new}.items() if k not in new or v not in (None, False) or ...}
```

`check_alerts` correctly rejects discounts outside 1–99%, non-positive targets and negative savings. Yet filtering before validation drops zero target/discount because numeric zero compares equal to False. Preview does not call `check_alerts`, API cleaning converts `int()` permissively and does not validate list/boolean field types; CLI constrains a different set of cadence values.

**Engineering analysis**

Absence, false, zero, and reset are different domain states. By filtering before validation, a valid central check never sees some invalid provided values. Multiple boundary-specific conversion rules increase divergence over time. Given the documented single-user surface, a silent default rather than an invalid price is a localised defect, not a severe security issue.

**Failure scenario**

The isolated probe supplied `min_discount=0,target_price=0` to both addition and settings updates. Both values disappeared and category/default behavior silently replaced them; a caller intending to set a threshold instead changes or clears it. API preview can display a threshold that add rejects. Incorrect field types can cause less useful errors rather than clear validation.

**Recommended remediation**

Represent omitted fields with a dedicated sentinel and explicit reset with None; validate raw supplied values before normalization. Build one shared `WatchInput` parser/validator used by CLI, HTTP preview/add/change and workflows. Check explicit booleans, exact integer range, list element types/count/length, finite numeric values and legal trip/date combinations; keep zero savings valid. Do not add a heavy validation dependency purely for this.

**Acceptance criteria**

- Zero discount/target rejected consistently by add/update/preview, zero savings accepted, omitted/reset values distinct.
- Table-driven cross-entry tests for booleans, fractional integers, malformed lists, date ordering and cadence bounds; actionable errors, no write on invalid input.
- Existing valid CLI arguments and settings reset tests pass.

**Reviewer comment**

> Filtering truthy options before validation discards explicitly invalid zero thresholds and treats them as defaults. Distinguish omitted, reset, false and numeric zero, and centralise validation for preview, CLI and writes.

## 7. Systemic engineering observations

### 7.1 Transaction boundaries are implicit rather than specified

The principal systemic issue is not using SQLite or Git; both are sensible for local single-owner use. Rather, the implementation lacks an explicit definition of the durable unit of work.

- In-memory confirmed alerts, stored rows, outbox entries, external issues and pushed state are treated as if ordinary successful execution were sufficient.
- Some helper methods commit unrelated pending DB changes; `Store.post` and `App.call` commit independently.
- File writes occur during domain mutations; multiple processes do not share a mutation lock.
- Git's optimistic non-fast-forward protection and the edit workflow replay are good partial controls, but do not provide cross-file and external-side-effect atomicity.

Related: SWE-002/003/004/010/013. A modest event/checkpoint protocol and explicit store transactions can resolve several at once. Do not introduce a queue service, container orchestration or microservices solely for these fixes.

### 7.2 External contracts are under-specified

A supplier adapter exists and is a good start, but its return type is an unvalidated mapping. Domain functions interpret missing fields, raw prices and cache statuses ad hoc. `Fake` is generated from the same assumed response shapes, so passing tests cannot establish independent contract conformity.

Related: SWE-004/005/006/007/012. A typed internal quote/result model with provenance, validation and explicit lifecycle addresses this. Capture the distinction between calendar estimate, successful empty, failed response, exact-date quote and delivered notification.

### 7.3 Trust assumptions are partly explicit, partly accidental

README's public/private split, ignored data files, a disabled public push URL and explicit workflow guards are strong evidence of privacy-aware engineering. However, a guard must cover the actual sensitive operation, its destination and the lifetime of the verification. The trust model also assumes a single trusted local user and writable private repository. These constraints should be documented and technically reinforced rather than silently relaxed.

Related: SWE-001/003/015/016.

### 7.4 Test patterns are encouraging, but focus on happy paths and synthetic consistency

The 38 tests constitute material engineering effort and catch real classes of regression. The local-Git concurrency test is particularly valuable. The missed scenarios were primarily crash points, distinct remotes, provider empty/invalid results, and multiple overlapping trigger types. Prioritise tests of invariants and failure outcomes over a line-coverage target.

Related: SWE-002/004/005/008/009/010/012. Add a single PR test gate, not an elaborate organisational framework.

### 7.5 Additional inspection notes (not separate findings)

- `Backend.current` at `webui.py:76–83` keys latest candidate eligibility by watch and outbound date only, not return date/hotel item; `watch` L96–99 collapses candidates by outbound date before rendering. The UI can thus associate an older exact-date alert with another candidate that shares outbound date. It labels the confirmation date, which mitigates misleading interpretation. During SWE-006/007 data-provenance work, add exact candidate identity and regress false matches.
- `summary` L530–535 reports problems from the current run and movement from latest observations; a previous partial scan can affect movement despite last-successful date used elsewhere. Align all reporting on an explicit successful-snapshot ID as part of SWE-002/004.
- `Status` and provider error messages can contain untrusted text, but SQL user parameters are bound and browser DOM construction uses text insertion. External links in UI require HTTPS and noopener (L139); restrict links to expected supplier destinations as defence-in-depth. No XSS/injection was demonstrated.
- Monetary values use REAL and Python floating-point, near-threshold decisions can exhibit rounding differences; current requirement is approximate price monitoring, not settlement/accounting. Add boundary tests with cents and consistent display rounding during SWE-017. Do not impose a financial-ledger decimal conversion absent a precision requirement.
- `ResizeObserver` created inside chart each render (`ui.html:111`) has no explicit disconnect; repeated rendering can retain DOM observers depending on browser lifecycle. Profile before classifying a leak; manage observer disposals if measured.
- Code concentrates many responsibilities in a 699-line module with compressed one-line functions; this is manageable at current size. When touching it, extract store transaction operations and supplier parsers, use type hints and focused functions; avoid a cosmetic broad refactor. Use explicit resource ownership/context managers, particularly read-only App/preview connections and local CLI lifecycle. No specific leaked-h file descriptor or memory leak was measured.
- Operational observability is partial: status Markdown, failed run status, stderr and outbox retry are useful. A repository guard can also silently treat API error as public in the scan workflow (L17–18); distinguish failed privacy verification from true public repo no-op. Define a last-successful-scan heartbeat and check notification delivery in pilot. A local failure mode should never be reported as "up to date".
- Repository licence file absent; the project is publicly visible, but third-party redistribution permissions were not assumed. Supply-chain and toolchain work in SWE-016 should clarify licensing, not invent violations.
- No separate vulnerability register for absence of multi-tenant accounts, rate-limited internet APIs, password storage, multi-region backups or horizontally scalable deployment: these are genuinely out of scope for the declared single-user prototype.

## 8. Remediation roadmap

### P0 — Immediate containment (before using real sensitive trip data)

| Task | Findings | Dependencies / outcome |
|---|---|---|
| Verify actual private destination and branch for any publish/issue; refuse ambiguity or privacy lookup failure. | SWE-001, SWE-003 | Independent; stop accidental publication; establish safe test environment. |
| Suspend reliance on unsupervised alert delivery while durability defects remain; retain last known-good checkpoint. | SWE-002/003 | Operational containment. Do not assume sent issue or last successful scan implies durable remote state. |
| Reject incomplete provider eligibility and do not mark missing/empty quotes as fresh. | SWE-004/005 | Small immediate fail-closed behaviour, then full parser/transaction fix in P1. |

### P1 — Required before production deployment / re-review

| Order | Work package | Findings | Acceptance milestone |
|---:|---|---|---|
| 1 | **State and identity protocol:** stable event IDs, short explicit transactions, durable obligations, per-request markers/observations, consistent success snapshot, assertions on remote destination. | SWE-001/002/004, support SWE-011/013 | Failure injection proves no orphaned suppression events, stale authoritative-empty observations or unintended destination. |
| 2 | **Delivery and checkpoint:** persist before effect, stable issue reconciliation key, controlled push retry and quota reconciliation. | SWE-003 | Kill/retry matrix; exactly one issue per intended event in controlled service fixture; no false cap guarantee. |
| 3 | **Source contracts:** validated supplier adapters, explicit error and freshness modes, honest calendar/confirmed provenance. | SWE-005/006/007 | Sanitised fixtures + controlled live pilot; no unsupported confirmation, dashboard and reports consistent with known limitations. |
| 4 | **Verification and supply chain:** CI gates, S1 regressions, workflow permissions and reviewed immutable refs, controlled private deployment smoke test. | SWE-012/016, dependencies all S1 | Green automation on supported versions and documented actual private scan, delivery and recovery test. |

Do not wait to build CI until the other work ends: establish the gate early in parallel, then keep adding regression tests. P1 remediation may alter the schema; preserve old history with a migration test (the relevant subset of SWE-013) and a pre-change consistent backup. S1 fixes should be reviewed independently before first unattended use.

### P2 — Near-term engineering improvements

| Work | Findings | Dependencies |
|---|---|---|
| Centralise input parsing/validation and trigger-type semantics. | SWE-008/017 | New stable alert identity/schema from P1. |
| Make edit mutations atomic, handle concurrent local writers and push conflicts, avoid id reuse. | SWE-010/011 | Coordinate with P1 state protocol and migration. |
| Preserve manual scan request semantics and make cancellation visible. | SWE-009 | Keep all-due coalescing; verify available GitHub queue semantics. |
| Add retention, restore rehearsal and privacy deletion policy; index hot query. | SWE-013/014 | Schema versioning from P1; measure performance rather than guessing. |
| Harden loopback request handling, capability and slow-operation lifecycle. | SWE-015 | Mandatory before any shared/hosted mode; otherwise keep limited to trusted workstation. |

### P3 — Longer-term technical debt / optional improvements

- Profile and simplify repeated analysis paths and UI observer/cache lifecycle; improve modularity and type hints at touched boundaries.
- Define an operator heartbeat, alert delivery reconciliation visibility and one-page recovery runbook. Document upstream release/pinning workflow, code licence and supported toolchain.
- Reconsider Git-as-storage only if measured retention, collaboration, recovery or operational constraints warrant it. A hosted service, multiple databases, queues or broader auth system are *not* inherent requirements of the current application.

**Effort:** The roadmap is not a simple sum of finding estimates. A common state protocol could eliminate multiple defects; consolidating supplier parsing reduces both risk and effort. One or more focused engineering sprints for P0/P1 plus targeted supervised verification are plausible but depends on the selected checkpoint/outbox design and live provider integration. Confirm plan and effort after technical design and migration spike; no schedule commitment is implied.

## 9. Final engineering verdict

**CHANGES REQUIRED.**

Approval is withheld because the application's existing guarantees (private state publication, actual confirmed eligibility, fresh observations, durable and deduplicated notifications) do not hold across credible execution failures. Five S1 findings are material for the intended unattended private setup. No S0 exploit, irreversible live incident or fundamental need for wholesale reconstruction was established.

**Approval conditions:**

- **Privacy:** actual remote/branch/issue destination verified and bound to private repo at the operation, with tests for mismatched/config-changed remotes (SWE-001).
- **Durability and recovery:** confirmed events/outbox atomic; persist-before-send and stable reconciliation under failure; quota ledger semantics precisely defined and enforced (SWE-002/003).
- **Correctness:** authoritative empty/failed/cache responses distinct; invalid or missing supplier fields never create a qualifying alert; accurate price provenance/freshness in state and reports (SWE-004/005 and acceptance evidence from SWE-006/007).
- **Verification:** green automatic suite covering the above, including crash/failure injection, existing functionality and sanitised real supplier contracts; supported toolchain; controlled private test of schedule, persistence and GitHub notification, without relying solely on mock `gh` or issue exit code (SWE-012).
- **Scope control:** retain single-user localhost operation; no claim of suitability for shared/network hosting. Complete SWE-015 before such expansion. Explicitly document retained risks, migration/restore procedure, known supplier coverage limitations and operator responsibilities.
- **Independent re-review:** audit the remediation commit and results. Approval is tied to that immutable commit, not the current score.

The application warrants further engineering investment because the core model is comprehensible, reasonably tested and appropriately frugal. The next step is not a redesign: establish trustworthy state and supplier boundaries and prove them under interruption before adding new complexity.

## 10. References

Official/primary references consulted or used as normative context. Documentation checked on the review date where online access allowed; citations are to public standards guidance, not to external project source. The specific applicable engineering provisions are identified per finding. Full paywalled ISO texts were not accessed; those standards inform the quality/process vocabulary without any formal compliance claim.

| Ref | Authoritative reference | Relevance |
|---|---|---|
| R1 | [ISO/IEC 25010:2023 — Product quality model](https://www.iso.org/standard/78176.html) | Quality attributes used for scorecard and reliability/correctness discussion. |
| R2 | [ISO/IEC/IEEE 12207:2026 — Software life cycle processes](https://www.iso.org/standard/90219.html) | Verification/validation and lifecycle framing; not a process certification. |
| R3 | [NIST SP 800-218, Secure Software Development Framework v1.1](https://csrc.nist.gov/pubs/sp/800/218/final) | PW.4 reuse of well-secured components, PW.7 review/analyse code, PW.8 test executable code, RV.1 vulnerability identification. |
| R4 | [OWASP ASVS 5.0](https://asvs.owasp.org/) and [OWASP Top 10](https://owasp.org/www-project-top-ten/) | Proportionate verification objectives for data protection, validation, access control and security configuration; no full ASVS audit. |
| R5 | [SerpAPI Google Flights Calendar API](https://serpapi.com/google-flights-calendar-api) — advanced parameters, filters, no_cache, JSON results | 200-day limit, stop/airline mapping, cache policy, status and date-price calendar contract. |
| R6 | [SerpAPI Google Flights API](https://serpapi.com/google-flights-api) — advanced filters, max_duration, no_cache | Exact-date confirmation options, duration filter, cache semantics. |
| R7 | [SerpAPI Google Hotels Price Calendar API](https://serpapi.com/google-hotels-price-calendar-api) — start/end date, adults, no_cache | Nightly result meaning, date span and cache. |
| R8 | [SerpAPI Google Hotels API](https://serpapi.com/google-hotels-api) — property_token, total_rate, no_cache | Full-stay property details, rates and provider cache. |
| R9 | [GitHub Actions workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) — workflow_dispatch inputs, concurrency and permissions | Current 25-input limit, pending-run replacement and queue/config semantics. |
| R10 | [Git push](https://git-scm.com/docs/git-push) and [Git branch configuration](https://git-scm.com/docs/git-branch) — branch remote and pushRemote | Default push target and overrides. |
| R11 | [Python sqlite3 transaction control](https://docs.python.org/3.12/library/sqlite3.html#transaction-control) and [SQLite transactions](https://sqlite.org/lang_transaction.html) | Explicit commits and rollback boundaries. |
| R12 | MITRE [CWE-20](https://cwe.mitre.org/data/definitions/20.html), [CWE-200](https://cwe.mitre.org/data/definitions/200.html), [CWE-362](https://cwe.mitre.org/data/definitions/362.html), [CWE-400](https://cwe.mitre.org/data/definitions/400.html), [CWE-862](https://cwe.mitre.org/data/definitions/862.html) | Weakness classes; use as mechanism taxonomy, not invented CVE or CVSS scores. |
| R13 | [SQLite online backup API](https://sqlite.org/backup.html) and [SQLite PRAGMA user_version](https://sqlite.org/pragma.html#pragma_user_version) | Consistent snapshots, schema evolution. |
| R14 | [GitHub — About large files](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github) | Regular Git file size limits (100 MiB), retention and capacity risk. |
| R15 | [SQLite Query Planner](https://sqlite.org/queryplanner.html) — multi-column indices | Leading columns, range queries and measured query plan. |
| R16 | [Python http.server](https://docs.python.org/3.12/library/http.server.html) | Basic security and production-server limitation; loopback only. |
| R17 | [GitHub Actions secure use reference](https://docs.github.com/en/actions/reference/security/secure-use); [GITHUB_TOKEN](https://docs.github.com/en/actions/concepts/security/github_token) | Immutable action pins, least privilege and repository token semantics. |

### Reproducibility note

All source citations in this document are repository-relative paths and 1-based line numbers in the reviewed immutable commit. For example, the source for the principal privacy finding is [webui.py L26–54](https://github.com/klotzd/tripwatch/blob/8a3ca9484819fe740e5fd5dff00a49f2e3f1eb0b/webui.py#L26-L54). Reviewer comments are written to attach to those lines, but no comments were submitted to GitHub. Temporary fixtures/probes were not incorporated into first-party source. Further review must be against the actual remedied commit and deployment configuration.

