# Spec: Tripwatch

Version 0.6 | Status: approved | Approval: D-038

**Public copy of the approved version 0.6.** Links to the owner's private headquarters, the owner's quoted words and one outdated private detail are left out. Requirements,
criteria and limits are unchanged.

Milestone 1 is a fix: changing a setting for a group must change that setting only (D-033). Describes `klotzd/tripwatch` at commit
`563d902`; follows operating model 0.7 and kit 0.2.0. "The owner" owns the repository and is its only user. This file will be
public once the project is active, so it contains no personal details. Claims are *known* (read or run at that commit) unless marked
*inferred* or *untested*.

The owner confirmed that a group needs only a group-wide percentage (Q-7). This version **assumes that the
minimum saving joins it in the form** (Q-9, not yet answered). Answers to earlier review findings are in the log. R-01 to R-14, assumptions 1 to 7 and Q-1 to
Q-6 belong to a separate draft, a candidate for milestone 2.

## 1. Problem and user

**User:** one person who watches prices for a few possible trips and can put similar destinations in a group to compare them.

**Problem:** *Settings for all* on a group shows the settings of its first destination and, on saving, writes all of them to every
destination. *Reproduced through the page, in the demo with invented prices:* with targets of £60, £80 and £70, changing only the discount
sets all three targets to £60. The page reports "Settings saved" and says nothing about targets.

**Cause, in two places:** the page always sends every field (`ui.html:124-126`), and the program treats a missing field as "remove this
setting" (`webui.py:200-202`).

**Today's way around it:** leave trips ungrouped, or use *Settings* on each destination.

## 2. Goal

The owner sets the percentage below normal for a whole group at once, and nothing else changes. Before saving, they see what each destination has now.

**How the owner will notice:** after changing the percentage for a group, every destination still has its own target price.

**The discount rule has two halves, and both must be met:** a percentage below normal *and* a minimum saving per person. For any normal price below £250, the usual
£50 is more than 20%, so a percentage alone can do nothing. *Ran, in today's demo:* the group's flights normally cost £109 to £196, and the best dates are 24%
cheaper. With £50, no date is marked as a deal, even at 5%. With *Any amount*, 20% marks one date per destination. The group form therefore offers both halves, and
*Any amount* once gives the pure percentage for the whole group.

**What *Any amount* costs:** more dates qualify, and each is checked live, up to five per search and scan. The page's estimate leaves these lookups out. *Calculated from the
code:* three weekly flight searches use at most 33 lookups per scan instead of 18, so at most 165 in a month with five scans. The limit is 240. It can also bring alerts
for small savings, such as £6 on a £60 fare.

**Alternatives to the fix:** removing the button would be simpler, but the owner wants to set the percentage for a group. Version 0.4, with all settings in
the group form, is roughly twice the build (*inferred*).

**Live test:** it runs separately, with a note (D-034). Trips added without a group are not affected by the fault. The minimum saving does affect them, so an owner who
thinks only in percentages chooses *Any amount* on each trip. *Any amount* alone cannot stop a test of three weekly flight searches early, if no airline or stops are limited or *Only my exact request* is chosen. Heavy use of *Scan now*, or three searches for flight
and hotel, could reach the limit; scans then wait until the next month. For about the first five weeks, a target price is the safety net, because prices are only
compared with each other.

## 3. Scope

**Included:** a small form on the group for the percentage and the minimum saving, the part of the program that saves it, tests for both, and demo data to try it.

**Taken out of the group form,** and then changed on each destination with its own *Settings*: target price, *Alert me* (deals and target, or target only), *If I
limit airline or stops*, and group name. The first three depend on the single destination. The noticeable loss is renaming a group, which takes one edit per destination. In return,
emptying one field can no longer break up a group.

**Later list.** Older faults that this milestone neither causes nor worsens. They go into the backlog.

| Fault | Can it hurt the live test? |
|---|---|
| **A refused push can leave the search list unreadable** on this computer, if a search is changed by phone at the same moment as on the page, or while a change from the page is still unsent | **Yes, but avoidable:** change searches in one place only. Scans and emails run on GitHub's copy, which stays readable. Repair: section 5 |
| *Add a destination* copies the target of the group's first destination | Only with groups |
| Adding a search with a target of 0 saves it without a target and says nothing | Only if the owner enters 0 |
| For a single destination, a few malformed requests are accepted, such as a suggested target without a price. The page does not send them | No |

## 4. Requirements

**R-15: Saving a group changes only what the owner chose in the form.** Priority: must
Accepted when, for a group with targets of £60, £80 and £70:
- changing only the percentage changes the percentage of all three and nothing else. The same holds for the minimum saving, and for both together;
- saving without a choice alters nothing, causes no commit in connected mode, and the page says that nothing was changed.

**R-16: The form shows what each destination has now.** Priority: must
Accepted when:
- the form contains the percentage, the minimum saving and nothing else to change. The button uses the owner's words, such as "Set % below normal for all";
- both start as *Leave unchanged*. Going back to *Usual* is a choice of its own, without a figure if the destinations' usual values differ;
- one line per destination states its current rule in the words the page already uses, such as "Alerts at £60 per person or less, or at 20% below
  normal and £50 saved per person." Different values and
  existing targets are thus visible before saving;
- a destination on *Only my target price* is marked: the discount has no effect there;
- destinations with the same name, such as a flight and a hotel in Lisbon, are told apart, also in the message after saving.

**R-17: An invalid discount never changes or removes a setting.** Priority: must
Accepted when a percentage outside 1% to 99%, a negative saving, text, `true`, `false` or an empty list is refused with the reason, and no destination has changed. A saving of
zero stays valid. The check for zero sits in the shared function `set_alerts`. A discount or target of 0 is then also refused on the command line and by phone, where it
deletes the setting today; one test goes through the command line.

**R-20: The program protects the settings, not only the page.** Priority: must
Accepted when:
- a setting that is missing from a request to change alert settings stays unchanged, and is removed only if the request says so explicitly;
- a request for several searches that contains any setting but these two is refused, nothing changes, and the message asks to reload the page. This also
  stops a page left open from before the update. The searches requested count, not those still found.

**R-21: Everything else stays as it is.** Priority: must
Accepted when:
- *Settings* on a single destination works as before, including emptying the target field to remove the target;
- `watches.json` from commit `563d902` opens unchanged, and that commit can still read what the new version saves;
- 62 of the 63 existing tests pass unchanged. `test_page_changes_a_whole_group_or_nothing` sets a target and a name for a whole group, which is no longer possible. Only that part
  is adapted, and it keeps proving "all or nothing".

**R-22: The demo shows the case.** Priority: must
Accepted when a new demo starts with targets of £60, £80 and £70 for Copenhagen, Lisbon and Porto, and shows the same alert as before. *Tried:*
these targets add no alert.

R-18 and R-19 of version 0.4 are withdrawn.

*Tried on throwaway copies by the engineering reviewer and in part by the author, without the new form:* targets survived, each half changed without the other, and old requests were
refused. Of the 63 tests, only the one named in R-21 failed.

### How each requirement is proven

| Evidence | Covers |
|---|---|
| **Python tests** in `tests.py` | The program's side of all requirements |
| **Browser test** in the same file: the real page in an installed Chrome or Chromium, driven by a small added script, then a comparison of the saved settings | R-15, R-16 |
| **Proof that the tests find the fault** | One Python test and one browser test also run against `563d902`. They must fail there because the saved targets are overwritten or gone, not because a control is missing. The browser test therefore finds the form in a way that works on both pages |

The browser test needs no outside package and no change to the test configuration. *Tried by the engineering reviewer and by the author:* it reproduces the
fault in about one second. Without a browser it is skipped with a notice; on GitHub's Linux machines a missing browser counts as a failure. Whether
it runs reliably there is *untested*. If not, the Verifier checks the page by hand and records commit and result.

## 5. Behaviour

**Main flow:** the owner opens the form on the group, reads the current rule of each destination, chooses 30% and perhaps *Any amount*, and saves. The page names the destinations that
were changed, and their cards show the new rule.

**Default:** unchanged. No setting is ever changed because it was displayed.

**Percentage and target together.** Either one can trigger an alert. *Ran:* with 99% and a target of £100, the target alone still triggers. An old target can therefore cause an extra alert for
someone who thinks only in percentages. It does not suppress a discount, and the alert says "At or below your £60 target". The exception is *Only my
target price*, which switches the discount off. The form shows both cases (R-16).

**Accepted limits**, for the owner to approve with this spec (Q-5):
1. If a destination was removed, moved to another group or changed elsewhere while the form was open, a removed one is skipped, a moved one is still changed, and the
   form shows old values. The message names the destinations that were changed.
2. A page left open from before the update still sends every setting of a *single* destination, as today. It can no longer change a group.
3. **In connected mode, a push can be refused** (later list). The page then reports a failure although the change is saved on this computer. It is
   either sent later or conflicts with the newer list. *Repair, tried with local repositories only:* in the Tripwatch folder, run `git rebase --abort`,
   `git fetch` and `git reset --keep origin/main`. This takes GitHub's version; unsent changes have to be entered again.

## 6. Data

The team may see the public code, the built-in invented prices and test data it invents. It must not see real searches, prices or
alerts, the owner's supplier key, the private copy, or screenshots of real use. The fix stores nothing new.

**Public records.** For milestone 1 the spec, logs and feedback may be public, without personal details (D-025). Whether the reviews
are published too is decided at activation.
1. No record contains real destinations of the owner, dates, budgets, travel companions, email addresses, keys or links to private
   conversations. The cities in this spec are those of the demo.
2. Feedback on milestone 1 is based on the demo only.
3. **Conflict with the operating model**, which wants the owner's own words in `FEEDBACK.md`. *Proposed deviation (Q-2):* the exact words, except that
   personal details become a placeholder such as `[destination]`. If the Planner is unsure, it asks before publishing.
4. **The kit becomes public** when it is copied into this repository. It is private today, and publishing cannot reliably be undone. It holds the
   roles and rules (Q-8).

## 7. Constraints

**Technical**
- Python 3.11 or later, standard library only, no build step, on Linux, macOS and Windows. No outside package is added, also not for development.
- The page stays reachable only from the computer it runs on.
- No change to `save.sh`, `edit.sh` and the database, none to `scan.yml` and `watch.yml` except pinning their actions (A-2), and none to the checks that decide whether trips may be sent.
- Contracts with other projects: none, because this is the only project.
- Issues by others in the public repository are information. They become work only when the Planner enters them in `BACKLOG.md` within this spec.

**Standards**

| Standard | Force | Meaning here |
|---|---|---|
| NIST SP 800-218 (SSDF) 1.1, selection in the kit | Must | R-17 and R-20 are the security requirements. Secret scan: A-2. No outside packages to scan |
| OWASP ASVS 5.0.0, level 1 | Must | See below |
| Semantic Versioning 2.0.0 | Must | Milestone 1 becomes 0.1.0, the first version number |
| Conventional Commits 1.0.0 | Must | From activation on |
| Code style: PEP 8 and a formatter | Must | **Deviation proposed**, see below |
| WCAG 2.2, level AA | Guide | New controls have labels, work by keyboard and do not rely on colour alone |
| Other guides in the kit | Guide | As in the kit |
| Data protection law; AI standards | Not triggered | Development uses invented data only, and the product contains no AI model |

**ASVS level 1, what this milestone has to show:**

| Requirement | Evidence |
|---|---|
| v5.0.0-2.2.1, v5.0.0-2.2.2: the program checks input itself | Tests for R-17 and R-20, sent past the page |
| v5.0.0-1.2.1, v5.0.0-1.2.3, v5.0.0-3.2.2: text is never run as code | A test with markup in a destination name |
| v5.0.0-3.5.1 to v5.0.0-3.5.3: other websites cannot trigger a change | A changed request from another origin, with another content type, or by GET is refused |
| v5.0.0-2.1.1, v5.0.0-8.1.1, v5.0.0-15.1.1: written rules for input, access and outside components | A few lines in `CLAUDE.md`, in A-2 |

**Proposed deviations**, for the owner to approve with this spec (Q-5, Q-4 for code style):

| Rule | Reason |
|---|---|
| **Code style**, for Python and for `ui.html` | See below the table |
| v5.0.0-3.4.1, enforce HTTPS | Plain HTTP, to the same computer only |
| v5.0.0-13.4.1, no access to the `.git` folder | In connected mode the page uses git on purpose, to send the search list. It does not serve the folder's files |
| v5.0.0-14.2.1, no keys in web addresses | Existing behaviour: the supplier key is part of the address, over HTTPS. Whether the supplier accepts another form is *untested* |
| v5.0.0-8.2.1, v5.0.0-8.2.2, v5.0.0-8.3.1, access rights | One user, no login. Any program on the owner's computer can call the page. To be reopened before anyone else can reach it |

Not applicable: chapters V6, V7, V9, V10 and V17, v5.0.0-3.3.1 and v5.0.0-4.4.1,
because there are no passwords, sessions, tokens, cookies, WebRTC or WebSockets.

**Code style.** *Proposed:* no formatter in milestone 1, and a decision afterwards (Q-4). New functions and tests are written in normal PEP 8 layout; changed lines
keep the style around them. Reformatting first would turn 1,688 lines into 4,088 for a fix of a few dozen (*inferred*), and would leave out `ui.html`, where part of the
fix sits. *Against the proposal:* the team works in dense code, and style is not
checked automatically.

## 8. Milestones

### Before milestone 1: activation work
Not part of the milestone. The project is active when its tests run in a fresh session. All 63 do, on Python 3.11, 3.12 and 3.13.
Approving this spec also approves the tasks in this table, by these authors. Each merge into `main` stays with the owner.

| Task | Author | Checked by | Branch |
|---|---|---|---|
| **A-0:** team roles and build process, missing in the kit. Only what this milestone needs | Lead | One-time engineering reviewer | Pull request to `main` in headquarters |
| **A-1:** README. Both clone commands name `main` and the ZIP link points to it (`README.md:24,26,61`). One line at the top says that `main` is the released version. *Known limits* gets the repair from section 5 | A one-time Builder thread | One-time engineering reviewer | One pull request to `main` in Tripwatch, together with A-4 and the first part of A-2 |
| **A-2, first part:** pin the two GitHub actions to exact commits, in all workflows | The same Builder | The same reviewer | Same pull request |
| **A-2, second part:** kit, `SPEC.md`, `CLAUDE.md` | Lead | One-time engineering reviewer | Second pull request to `main` in Tripwatch |
| **A-2, last part:** create `agent-main` from `main`; then make it the default branch and switch on the scan for secrets | Lead creates the branch; the owner changes the two settings | Lead checks both | none |
| **A-6:** the automatic checks the operating model asks for: a notice for every change to `main`, the approval check, and the comparison of the rule files. How they find approvals is settled in the kit. In place before the first backlog item starts | The one-time Builder thread, from the kit's version | One-time engineering reviewer | Second pull request to `main` in Tripwatch |
| **A-4:** one line in `.gitignore` for `prices.sqlite-journal`, which can hold real searches after a crash | As A-1 | As A-1 | Same as A-1 |

**Why A-1:** otherwise the README gives new users work the owner has not accepted. Keeping `main` as the default branch would avoid that, but deviates from the operating model (Q-4).
**Untested:** whether GitHub's scan for secrets recognises the supplier's key.

### Milestone 1: discount for a group
One backlog item, covering R-15 to R-17 and R-20 to R-22.

**What the build contains**
- *Program:* a missing setting stays unchanged; a group request may contain only the two halves of the discount; zero is refused in the shared function.
- *Page:* the group's form shrinks to two dropdowns and one line per destination.
- *Demo:* three targets.
- *Tests:* a few new Python tests, the first browser test this project has, and one adapted test.

**What the owner can try**, in about five minutes and without a key. In a folder where no `tripwatch-try` exists:
```text
git clone https://github.com/klotzd/tripwatch tripwatch-try
cd tripwatch-try
git checkout <commit named in the milestone report>
python tripwatch.py ui --demo
```
This stays apart from the copy used for the live test. Start with *City weekend*:
1. open the group form. It must show targets of £60, £80 and £70. If it does not, this is the wrong version;
2. choose 20% and *Any amount*, and save. Under *Charts and settings for each destination*, the targets are unchanged, and usually at least one date per
   destination is now marked as a deal. In the demo these dates send no alert, because the invented flights take too long for a weekend;
3. **see a real alert:** in *Add a search*, add New York and Toronto as one group: long weekend, economy flights, long haul, alert at 60% below normal. The first scan finds no
   alert. Set 30% in the group form and press *Scan now* on New York. It must report at least one new alert. *Tried through today's page.*
   The invented prices depend on the day: on one of ten days tried there was no alert, so the Verifier repeats this step on the day of the report;
4. set Lisbon to *Only my target price* in its own *Settings*, and open the form of *City weekend* again. It must say that the discount has no effect there.

**The question to answer:** was it clear before saving what would change?

### Does the team need less steering?
**Baseline:** the owner's estimate for the day Tripwatch was built, a correction or decision every 10 to 15 minutes. *Inferred, rough:* about
seven hours and 12 commits by the agent, so at most 28 to 42 interventions, or two to four per commit.

- **Measured:** each time the owner has to correct, decide or answer something between activation and the milestone report. The Planner notes
  date, type (*reserved decision*, *correction*, *question from the team*) and item in `STATUS.md`, without content.
- **Not counted:** approving the spec, activation, and accepting the milestone.
- **Proposed success:** at most two in total.
- **Limits:** the baseline is a memory, and a fix that is fully specified needs less steering anyway. Meeting the target is a first data
  point, not proof. The report also lists every decision the team made itself that the owner might have wanted to make.

## 9. Limits

- **Usage:** none set. The owner sets it after milestone 1, from its figures. The report states the usage as far as it can be read.
- **Parallel tasks:** at most two, and one Builder at a time.
- **Rounds:** at most three rounds of review and fixes per item, then it goes to the Lead as blocked.
- **Reviews:** engineering and product, for this spec and for the milestone (D-028).

## 10. Assumptions

| # | Assumption | Disproved if |
|---|---|---|
| 9 | One line per destination is enough to see what will change | In the try-out, the owner is surprised by what a save changed |
| 11 | The browser test runs reliably on GitHub | It fails there without a change in the code |
| 12 | The owner rarely wants the same target, or a new name, for a whole group | They miss either one in use. The program's rule then has to be widened together with the form |

## 11. Open questions

| # | Question | Who answers | Blocks |
|---|---|---|---|
| Q-9 | Does the minimum saving belong in the group form? *Assumed here and recommended by the author and the product review:* yes. *Against:* a second setting, more lookups, and alerts for small savings. If no, it is removed, and the form must say from what normal price a percentage can take effect | Owner | **Approval of this spec** |
| Q-5 | Are the ASVS deviations in section 7 and the limits in section 5 acceptable? *Recommended:* yes | Owner | Approval of this spec |
| Q-4 | Code style: no formatter in milestone 1? README: name `main` in the download steps? *Recommended:* yes to both | Owner | Activation |
| Q-8 | May the kit be published as part of this repository? *Recommended:* yes | Owner | A-2, second part |
| Q-2 | May personal details in published feedback become placeholders (section 6)? *Recommended:* yes | Owner | First entry in `FEEDBACK.md` |

Answered: Q-7, on 29 December 2026. *Settings for all* offers only the group-wide percentage.

## 12. Open objections

Reviews of version 0.5, with the minimum saving in the form: product, pass;
engineering, pass with one condition, which A-6 is meant to meet. The
reviewers have not seen version 0.6.

**Nothing from the reviews is disputed.** The strongest objection to this version is the author's own: it takes away the only way to rename a group in one step.

## 13. Changes

| Version | Date | What changed | Decision |
|---|---|---|---|
| 0.1 | 29 December 2026 | First draft: verdicts on alerts | none |
| 0.2 | 29 December 2026 | After both reviews. Now a separate draft | none |
| 0.3 | 29 December 2026 | New milestone 1: the group settings fix | Subject: D-033. Text: none |
| 0.4 | 29 December 2026 | After both reviews: two items, overwriting first; zero refused on every route; empty group name means unchanged; same names told apart; exact try-out steps. Smaller: no reformatting (A-3), no browser tool (A-5), no protection against old pages, R-19 is a *should*. New: Q-7, Q-8, authors and reviewers for activation | none |
| 0.5 | 29 December 2026 | Simpler, after the owner's answer to Q-7: the group form changes only the percentage, one backlog item instead of two. R-18 and R-19 withdrawn. Protection against old pages restored for groups. New: whether to add the minimum saving (Q-9). Answers to earlier findings are no longer repeated | none |
| 0.6 | 29 December 2026 | After the checks of 0.5: minimum saving assumed in the form; A-6, automatic checks for `main`; corrected demo example; cost in lookups; a try-out step that sends a real alert; small clarifications in R-15 to R-20 | D-038 |
