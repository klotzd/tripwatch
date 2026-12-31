# Standard formats

Used by headquarters and by every team. Part of the kit; changes are approved
by the owner, the person all projects belong to. If a field does not apply, write
"none" and why. Do not delete it.

## 1. Common rules
- **IDs** never change and are never reused: requirement `R-01`, backlog item
  `B-012`, message `M-003`, finding `F-01`, decision of the owner
  `D-007`, design decision of a team `P-007`. Message and finding numbers restart
  per item or review; cite them with it: `B-012/F-01`.
- **Versions.** Refer to a document by version and to code by commit. "The
  latest" is not a reference.
- **Basis.** Mark each important claim as *known* (with evidence), *inferred*
  or *untested*.
- **Severity**
  - *High:* data lost, exposed or silently wrong; a security fault; or a
    requirement not met, with no way around it.
  - *Medium:* a requirement fails in a realistic case, but there is a way
    around it.
  - *Low:* everything else.
- **No real or confidential data** in any record. Describe the case or use
  invented data.

## 2. Product spec (`SPEC.md`)
```text
# Spec: <project>
Version | Status: draft, approved, replaced | Approval: D-xxx

1. Problem and user      who has which problem, and how it is solved today
2. Goal                  what is better afterwards, and how the owner will notice
3. Scope                 included / explicitly not included
4. Requirements          R-01: statement
                         Accepted when: a case that can be tested
                         Priority: must, should or could
5. Behaviour             the main flow, empty and error cases, defaults
6. Data                  what the team may see, what is stored, what is forbidden
7. Constraints           technical limits, contracts with version
   Standards             those that apply, with version and level; deviations,
                         each with a reason
8. Milestones            requirements covered, and what the owner can try
9. Limits                usage, parallel tasks
10. Assumptions          each with what would disprove it
11. Open questions       each with who answers it, and what it blocks
12. Open objections      after the last review: in the original words, with a
                         link; until then "under review"
13. Changes              version, date, what changed (not why, and not who asked),
                         D-xxx
```

## 3. Review
```text
# Review: <subject>
Reviewer role | Date | Subject with version or commit
Received: everything the reviewer was given

Question for the owner   product review of a spec or milestone only: one question
             whose answer could change a large part; or none
Verdict      pass, pass with conditions, or block
Reason       two sentences at most

Findings, most serious first
F-01 | severity | requirement, rule or standard affected, with its number
  Case:      the exact situation that fails
  Evidence:  file and line, or command and result; "ran" or "read only"
  Effect:    what happens, and what should happen
  Settled by: what would resolve it

Conditions   only for "pass with conditions": each testable
Checked      what was examined
Not checked  what was not, and why
Assumptions  what the verdict rests on
```
"No findings" is a valid result. "Checked" and "Not checked" are always filled
in. High findings and conditions prevent a plain pass. A finding that is not a
condition may be shortened to two lines. An answer that is still missing may lead
to one verdict for each answer.

A review is not edited after delivery. The Verifier answers disputed findings in
a message of its own: confirmed, refuted or unproven, with evidence. A corrected
severity is stated there too.

## 4. Messages between agents
```text
M-003 | from role > to role | date | item or project
Type:       task, result, question, objection, request or notice
Refers to:  version, commit or ID
Authority:  approved spec version or D-xxx; "none" for information only
Content:    the message itself
Expected:   what the receiver returns, and what it is blocked by
```
- A task without authority is not carried out. It is a proposal.
- A review task contains the goal, the criteria and the result. It never
  contains the author's reasoning or opinion of the result.
- An objection is passed on unedited.

## 5. Log
- **One file per backlog item** in a project, `team/log/B-012.md`; one per
  spec or milestone in headquarters. Add to the end; never change earlier entries.
  Corrections are new entries.
- **Logged in full:** every message between roles, in the format above, and
  every review. In headquarters a long review is linked, not copied.
- **Not logged:** an agent's private working steps, raw tool output, personal or
  confidential content and, in a public repository, security faults that are not
  fixed yet: write "one finding reported to the Lead".
- **Written by** the thread that sends and receives the messages: the Builder's
  for a backlog item, the Lead's for headquarters.
- **Reviewers do not read the log** of what they review until their review is
  delivered. It contains the author's side.
- **Closing entry:** outcome, commit, number of review rounds, and findings
  fixed, left open, and disputed with the Verifier's answer.

## 6. Decision (`DECISIONS.md`)
```text
## D-007: <decision in one sentence>
Date | Decided by | Status: prepared, valid, or replaced by D-xxx
Question:    what had to be decided
Options:     those considered, including doing nothing
Reason:      why this one
Effects:     what gets easier, what gets harder
Objection:   the strongest one, and who raised it
Applies to:  project, item or version; what it does not cover
Review when: what would reopen it
Merge:       PR 17, if the decision lets an agent merge it into main; else none
Commit:      the approved version, all 40 characters, if Merge names a pull
             request; else none
Approval:    for the owner's decisions: the request, the answer word for
             word, link
```
- The owner's decisions are recorded in headquarters. Design decisions within a
  spec are recorded in the project and need no approval entry.
- Record a decision when it is hard to undo, limits later work or settles an
  objection. Other choices stay in the log.
- `Merge` names exactly one pull request, by number, with nothing else on the
  line. A check reads it. One entry covers one merge and is written before it.
- `Commit` names the version the owner was asked about. The check compares it with
  what was merged.
- A changed decision gets a new entry. The old one stays, marked as replaced.
