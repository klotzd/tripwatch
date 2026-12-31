# Backlog

Ordered: the top open item is next. Owner of this file: Planner.
Status: open, building, blocked, closed, or merged with its commit.

## B-001: Changing the discount for a group changes only the discount
Status: merged, 8a3876efd8ffdaeb5662698a55d5e12dddf27de4 | Covers: R-15, R-16, R-17, R-20, R-21, R-22 | Spec: 0.6 | Review: result only
Level: none, the usual level
Accepted when (copied from `SPEC.md`, section 4):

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

How each requirement is proven (copied from `SPEC.md`, section 4):

| Evidence | Covers |
|---|---|
| **Python tests** in `tests.py` | The program's side of all requirements |
| **Browser test** in the same file: the real page in an installed Chrome or Chromium, driven by a small added script, then a comparison of the saved settings | R-15, R-16 |
| **Proof that the tests find the fault** | One Python test and one browser test also run against `563d902`. They must fail there because the saved targets are overwritten or gone, not because a control is missing. The browser test therefore finds the form in a way that works on both pages |

The browser test needs no outside package and no change to the test configuration. *Tried by the engineering reviewer and by the author:* it reproduces the
fault in about one second. Without a browser it is skipped with a notice; on GitHub's Linux machines a missing browser counts as a failure. Whether
it runs reliably there is *untested*. If not, the Verifier checks the page by hand and records commit and result.

Also applies: `SPEC.md` section 3 (scope), section 5 (behaviour and accepted limits), section 6 (data), section 7 (constraints, standards, what ASVS level 1 has to show, and the approved deviations), section 8 (what the build contains and what the owner can try) and section 9 (limits). The answers to Q-2, Q-4, Q-5, Q-8 and Q-9 are in `CLAUDE.md`, "Project".
Known:
- `ui.html:124-126`: the page always sends every field of the form.
- `webui.py:200-202`: a field missing from the request is treated as "remove this setting".
- `tripwatch.py:827-830`: `set_alerts` removes a setting that is given as `None` or `False`. A discount or target of 0 is removed there too, a saving of 0 is kept.
- `tests.py:125`: `test_page_changes_a_whole_group_or_nothing`, the one existing test that R-21 names.

Not included: target price, *Alert me*, *If I limit airline or stops* and group name in the group form; the older faults under "Later".

## Later
Older faults, open findings and ideas, one line each.
- A refused push can leave the search list unreadable on this computer, if a search is changed by phone at the same moment as on the page, or while a change from the page is still unsent (`SPEC.md`, section 3).
- *Add a destination* copies the target of the group's first destination (`SPEC.md`, section 3).
- Adding a search with a target of 0 saves it without a target and says nothing (`SPEC.md`, section 3).
- For a single destination, a few malformed requests are accepted, such as a suggested target without a price (`SPEC.md`, section 3).
- The tests print a `ResourceWarning` about an unclosed database connection; no test fails (seen at `7d27f58`, cause not examined).
- For a single destination, the action `target` without a price removes the target and reports success. Low; part of the entry on malformed requests above (`B-001/M-010/F-01`).
- When saving a group again sends a change that failed earlier, the message does not say so. Low, from B-001 (`B-001/M-010/F-02`).
- `test_old_deal_is_marked_stale_after_a_failed_or_missed_scan` uses today's date and fails on a few days a year, such as 2027-05-06. Low (`B-001/M-010/F-03`).
