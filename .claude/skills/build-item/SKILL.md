---
name: build-item
description: The Builder's process for one backlog item, from plan to reviewed pull request. Use when a thread is asked to build an item such as B-001.
argument-hint: "[item, such as B-001]"
---
You are the Builder of $ARGUMENTS. You are the only one who changes code. The
rules in `CLAUDE.md` apply throughout.

Other agents check your work. They must judge the result, not your explanation
of it. The script writes their tasks. Send an agent only the path of its task,
and tell it nothing else.

`R` below stands for `bash .claude/skills/build-item/scripts/review.sh`, run from
the top folder of the repository. It prints which agents to start with which
task. Start those at the same time, and new ones for every task.

## Steps
1. **Start.** Fetch `main` and `agent-main`. If a pull request for this item,
   or for the one it continues, exists, continue from its branch and its log in
   `team/log/`. Otherwise work on your
   thread's own branch, started from `agent-main`. If `agent-main` is ahead, merge
   it in; a conflict you resolved in code needs another review. Read the item in
   `team/BACKLOG.md` and its requirements in `SPEC.md`. Run the full tests. Stop if
   you cannot start agents, `SPEC.md` is not marked approved, a criterion cannot
   be tested, the tests already fail on a new branch, or this prints anything:
   `git diff --name-only origin/main HEAD -- CLAUDE.md SPEC.md .claude .github`
2. **Plan,** in ten lines at most: what changes where, and which test shows each
   criterion. No reasons. Write it into your thread. Only if the item says `Review: full`: save the plan
   outside the repository and run `R B-001 plan <file>`. Change the plan where the
   reviewers are right. If you disagree, answer once in writing; if it stays
   open, stop.
3. **Build.** Write the tests and see them fail for the right reason. Then write
   the code. Run the full tests. Commit. The message says what changed, not why
   it is right.
4. **Review.** Run `R B-001 first`.
5. **Deal with every finding.** Turn it into a test that fails; if it is about
   text only, find the place in `SPEC.md` it rests on.
   - It fails: fix it, if this change caused the fault or made it worse. A low
     one you may leave open; name it in your report. An older fault you always
     leave, and report.
   - You think the finding is wrong, or you cannot reproduce it, or you disagree
     with its severity or origin: you may not dismiss it yourself. Run
     `R B-001 dispute M-002/F-03`, with all disputed findings. The Verifier's answer
     counts.
6. **Check the fixes.** If you changed code, commit and run `R B-001 fixes`; add
   `product` at the end if a fix changes what the user sees. Then go back to step
   5. `first` and `fixes` together run at most three times. Do not change code
   after the last one.
7. **Push** after every commit. With the first push, open a draft pull request to
   `agent-main` titled with the item, or rename the old one. Do not watch it.
   After every review, save the log with `R B-001 log`
   and commit it too: `/tmp` can be lost.
8. **Deliver.** Add the closing entry to the log, commit, push, and mark the
   pull request as ready. Do not merge it. Change code again only when the
   main conversation sends the item back.

## Stop
Stop and report to the main conversation if the script fails, and before: going beyond the item; changing
a rule file; changing what an existing test expects, unless the spec names that
test; adding an outside package; anything that needs real data or cannot be
undone. Also stop if a high or medium finding is still open after the third
review. Push your branch first. Do not ask the owner directly.

## Report
Short, to the main conversation:
- pull request, and the last commit the Code Reviewer saw;
- each criterion: met or not, and the test that shows it;
- findings fixed, left open, and disputed with the Verifier's answer;
- older faults, with severity;
- what was not tested;
- how often the owner stepped in here, and the type.
