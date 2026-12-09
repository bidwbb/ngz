# Shared spec: course sets and grading cases

This directory is a language-neutral spec for SI-card readout at Navigation Games events. It holds **data and test cases only**, no application code.

It is shared by:

- **NGZ** (TypeScript/Electron, this repo)
- **EasySnec** (Python/Slint)
- any future implementation

**Every implementation must pass every case.** Cases marked `"status": "proposed"` cover behavior that is not decided yet (see [Open questions](#open-questions)). An implementation may mark those as expected failures until the question is settled, but it should not silently skip them.

The rules come from `OVERVIEW.md` §0 "Decisions & desired behavior" (2026-11-19). Where §0 settles something, the cases are `agreed`. Where it doesn't, this README writes down a proposed rule and the cases that depend on it are `proposed`.

## Layout

```
spec/
  README.md                       this file
  defaults.json                   spec_version and default grading parameters
  schema/
    course-set.schema.json        JSON Schema (draft 2020-12) for course-sets/*.json
    grading-case.schema.json      JSON Schema (draft 2020-12) for grading-cases/*.json
  course-sets/                    one file per course set
    animal-o-new.json             New Animal-O, 31-40 (built in)
    animal-o-old.json             Old Animal-O, 31-40 and 41-50 (built in)
    score-o-31-40.json            Score-O over 31-40 (built in)
    basketball-o.json             placeholder: codes not provided yet (built in, empty)
    example-score-points.json     test fixture: Score-O with varied point values
    example-poison-o.json         test fixture: two Poison-O maps
  grading-cases/                  test cases, one file per topic
    inline-basic.json
    extras-and-repeats.json
    order-shuffle-backwards.json
    start-finish.json
    uncleared-cards.json
    clock-drift.json
    course-detection.json
    score-o.json
    poison-o.json
  tools/
    check_spec.py                 consistency checker (Python standard library only)
```

Run the checker after any change:

```bash
python3 -I spec/tools/check_spec.py
```

It checks required fields and types, unique ids, integer control codes, that every case only uses course sets and courses that exist, and that every proposed case names an open question listed below. It does not grade anything: grading is each implementation's job.

All JSON uses 2-space indentation and UTF-8.

## Parameters

`defaults.json` holds the default grading parameters. A case can override them in `input.params`.

| Parameter | Default | Meaning |
|---|---|---|
| `start_tolerance_seconds` | `300` | How far a control's clock may be behind the start clock and still count as part of this run. Used only to find the run boundary on an uncleared card. §0 says "a few minutes"; 300 s is a proposal (Q18). |
| `min_match_fraction` | `0.5` | A course is only a candidate if at least this fraction of its controls is found (in order, for inline courses). §0 recommends "at least half (3 of 5, 5 of 10)" and asks for it to be a setting. |

## Course set format (`course-sets/*.json`)

See `schema/course-set.schema.json`. Fields:

| Field | Type | Notes |
|---|---|---|
| `spec_version` | string | Must equal `defaults.json` `spec_version`. |
| `id` | slug | Unique; must equal the file name without `.json`. |
| `name` | string | E.g. "New Animal-O". |
| `short_name` | string | Prefix when several sets are enabled: "New: Lion", "Old: Lion". |
| `status` | `agreed` \| `placeholder` \| `example` | `example` sets are test fixtures, not real courses. A `placeholder` has no courses. |
| `builtin` | bool | Ship as a built-in default that organizers can switch on and off. |
| `description` | string | |
| `sources` | string[] | Where the data came from. Optional. |
| `notes` | string[] | Anything a reader should know (data slips, naming conflicts). Optional. |
| `event_controls` | int[] | Every control code placed for this set. Poison-O uses it to tell poison from stray codes. |
| `control_labels` | object | Optional. Key = code as a string; value = `{ "animal": "...", "emoji": "..." }`. |
| `courses` | course[] | |

Course fields:

| Field | Type | Notes |
|---|---|---|
| `id` | slug | Unique within the set. Cases refer to a course as `"<set id>/<course id>"`, e.g. `"animal-o-new/lion"`. |
| `name` | string | Shown to the child. |
| `aliases` | string[] | Optional. Other names for the same course (e.g. "Blue Jay"). |
| `source_name` | string | Optional. The name in the source data, if different. |
| `group` | string | Optional display grouping ("5s", "10s 41-50"). |
| `type` | `inline` \| `score` \| `poison` | More types will be added. Each type has its own grader and its own case file. |
| `controls` | see below | |
| `settings` | object | Optional type-specific settings. Today only `poison_controls` for `poison`. |

`controls` by type:

- **inline**: integer codes in the order they must be visited, e.g. `[31, 33, 36, 38, 39]`.
- **score**: objects `{ "code": 31, "points": 1 }`; `points` defaults to 1. Order is not significant.
- **poison**: integer codes of the *safe* controls (those on the runner's map). Order is not significant (proposed, Q9). The poison controls are `settings.poison_controls` if given, otherwise the set's `event_controls` minus the safe controls.

Control codes are always JSON integers (not strings) in 1..999.

## Grading case format (`grading-cases/*.json`)

See `schema/grading-case.schema.json`. A file is `{ spec_version, topic, description, cases: [...] }`, where `topic` equals the file name. Each case:

| Field | Notes |
|---|---|
| `id` | Slug, unique across **all** case files. |
| `status` | `agreed` or `proposed`. |
| `description` | What the case shows, in plain words. |
| `open_questions` | Ids from the list below (e.g. `["Q6"]`). Required for proposed cases. |
| `input` | See below. |
| `expected` | See below. |

### Input

| Field | Notes |
|---|---|
| `course_sets` | Ids of the sets switched on for this read. All courses of these sets compete. |
| `start_time`, `finish_time` | `"HH:MM:SS"` or `null` when not punched. |
| `check_time`, `clear_time` | Optional, `"HH:MM:SS"` or `null`. Recorded on the card; **not used for grading** today (Q19). |
| `params` | Optional overrides of `defaults.json` params. |
| `punches` | List of `{ "code": 31, "time": "10:01:00" }` in **card memory order**. Never sort it. |

**Times** are 24-hour `"HH:MM:SS"` strings, all on one day. Convert to seconds since midnight to compare. (Real SI5 cards use a 12-hour clock and some punches have no time; see Q16.)

### Expected

Every case has these fields:

| Field | Notes |
|---|---|
| `course` | Detected course as `"set-id/course-id"`, or `"unknown"`. |
| `verdict` | `happy`, `sad` or `neutral`. `neutral` = "We couldn't tell which course you did" (course is `unknown`). |
| `labels` | Mistake labels for the child: `missing`, `shuffle`, `backwards`, `poison`. Empty when happy. |
| `missing_controls` | Course controls not punched at all in this run, in course order. `null` when the course is unknown. |
| `extra_controls` | Codes punched in this run that are not on the course (and, for Poison-O, not poison), distinct, in card order of first appearance. `null` when the course is unknown. |
| `notes` | Compared as a set. `no_time_missing_start`, `no_time_missing_finish` (child-facing "we can't give you a time"); `clear_your_card`, `clocks_out_of_sync` (organizer notes, shown small); `ambiguous` (tie). |
| `race_time_seconds` | Finish minus start in seconds, or `null`. |

Optional fields (checked only when present):

| Field | Notes |
|---|---|
| `display_name` | E.g. `"New: Lion"` when several sets are enabled. |
| `candidates` | With the `ambiguous` note: the tied courses. Compared as a set. |
| `found_in_order` | Inline: length of the longest common subsequence of course and punches. Score/Poison: distinct course controls found. |
| `dropped_punches` | Number of punches dropped as an earlier run. |
| `score`, `max_score` | Score-O: sum of points for distinct controls found, and the total available. Poison-O: `score` only. |
| `safe_found`, `poison_punched`, `poison_controls` | Poison-O. `poison_controls` is distinct, in card order of first appearance. |

**A test harness compares only the fields present in `expected`.** Lists are compared in order, except `notes` and `candidates`, which are compared as sets.

Note messages (wording for the UI, from §0):

| Note | Message |
|---|---|
| `no_time_missing_start` | "We can't give you a time because you didn't punch Start" |
| `no_time_missing_finish` | "... because you didn't punch Finish" (both missing: "... Start or Finish") |
| `clear_your_card` | "Please clear your card before your next run" |
| `clocks_out_of_sync` | "Station clocks look out of sync — please synchronize the controls" |
| `ambiguous` | "Lion or Dog?" plus the regrade dropdown |

## Grading rules (what the cases encode)

Steps marked *(proposed)* are not settled by §0.

1. **Find this run (uncleared cards).**
   - With a start time: walk the punches in card order and find the first punch whose time is `>= start_time - start_tolerance_seconds`. That punch and everything after it is this run, in card order. Everything before it is an earlier run and is dropped. If any punch is dropped, add `clear_your_card`. The finish time never trims punches. If no punch qualifies, every punch is dropped *(proposed, Q13)*.
   - Without a start time: use all punches, and for matching keep only the **latest occurrence of each code** (card order preserved) *(interpretation proposed, Q10)*.
2. **Clock note.** If any punch in this run has an earlier time than the punch before it (in card order), add `clocks_out_of_sync`. Start and finish times are not part of this comparison *(proposed, Q11)*. Times never change correctness.
3. **Measure every course** in the enabled sets against the run:
   - inline: `found_in_order` = longest common subsequence of the course and the run. *Complete* if it equals the course length. *Reverse-complete* if the reversed course is fully found in order.
   - score, poison: found = distinct course controls in the run. Complete if all are found.
   - match fraction = found / course length.
4. **Choose the course.**
   1. If any course is complete: take the longest. If still tied, prefer inline over other types *(proposed, Q8)*. If still tied: ambiguous *(proposed, Q6, Q15)*.
   2. Else, if any inline course is reverse-complete: take it (same tie rules), label `backwards`.
   3. Else take the highest match fraction, breaking ties by the larger `found_in_order`. If it is below `min_match_fraction` (or nothing is found): `unknown`, verdict `neutral`. If still tied: ambiguous *(ranking proposed, Q21)*.
   - **Ambiguous** *(proposed, Q6)*: course `unknown`, verdict `neutral`, note `ambiguous`, `candidates` listing the tied courses, `missing_controls`/`extra_controls` `null`.
5. **Grade the chosen course** (one grader per type):
   - **inline**: happy if complete. Otherwise sad, with one label: `backwards` (chosen in step 4.2); else `missing` if any course control was never punched; else `shuffle` (all punched, wrong order). When controls are missing *and* others are out of order, only `missing` is shown (Q17). Extra and repeated punches never fail a run.
     - *Same course twice:* if the run contains the complete course twice in a row (as a subsequence), add `clear_your_card` (§0 "extra check").
   - **score**: `score` = sum of points for distinct controls found; `max_score` = sum of all points. Happy if all controls found; otherwise sad with `missing` *(proposed, Q7)*. Repeats count once.
   - **poison** *(all proposed, Q9)*: `safe_found` = distinct safe controls found; `poison_controls` = distinct poison codes punched; `score` = `safe_found - poison_punched`. Happy if every safe control is found and no poison was punched; otherwise sad with labels `missing` and/or `poison`. Codes that are neither safe nor poison are stray `extra_controls` and do not count against the child.
6. **Time.** `no_time_missing_start` if there is no start; `no_time_missing_finish` if there is no finish, or the finish is earlier than the start *(proposed, Q12)*. `race_time_seconds` = finish - start when both exist and finish >= start, else `null`. These notes never change the verdict: a correct run without start or finish is still happy. Time is computed even when the course is unknown.

## Adding a course set

1. Create `course-sets/<id>.json` (the id is lower-case-with-dashes and equals the file name). Copy an existing set as a template.
2. Fill in `event_controls` with every code placed for the set, and the courses. Use integer codes.
3. If the data comes from another file, parse it with a script rather than copying codes by hand, and record the source in `sources`.
4. Add at least one grading case that detects a course from the new set.
5. Run `python3 -I spec/tools/check_spec.py`.

## Adding a grading case

1. Pick the topic file in `grading-cases/` (or add a new topic file whose `topic` equals its file name).
2. Give the case a unique id and a description a non-programmer can follow.
3. Write the punches in card memory order, with times.
4. Fill in every required `expected` field. Add optional fields where they make the point of the case.
5. If the expected value follows a rule that is not settled, set `"status": "proposed"`, add the question below if it is new, and list it in `open_questions`.
6. Run the checker, then run the case in each implementation.

A new course type gets its own case file (e.g. `grading-cases/<type>.json`).

## Versioning

`spec_version` (semantic versioning) is in `defaults.json` and repeated in every data file; the checker makes sure they match.

- **Patch** (0.1.x): new cases or course sets, wording fixes. Existing expected values don't change.
- **Minor** (0.x.0): a rule changes an expected value, or a proposed case becomes agreed with a different answer, or a new optional field is added.
- **Major** (x.0.0): a breaking format change (renamed or removed fields).

Before 1.0.0, treat minor bumps as possibly breaking. Each implementation should record which spec version it passes.

Current version: **0.1.0**.

## Open questions

Each question is referenced by id from the cases that depend on it.

- **Q1** Course name for 36 34 31 38 37 in New Animal-O: NGZ says "Blue Jay", EasySnec says "Bird". The id is `bird` and "Blue Jay" is an alias. Which name should the child see?
- **Q2** Is there a New Animal-O on 41-50 (e.g. the 31-40 courses shifted by 10, as the old set does)?
- **Q3** Basketball-O control codes. None found in any repo (EasyGecNG, EasySnec, NGZ, curriculum, website). Is it the same in the new and old kits?
- **Q4** Actual point values used on the current Score-O maps (the set uses 1 for every control). Is a built-in Score-O 41-50 set wanted? The old EasyGecNG file has one, with a stray code 32 (and its Score 31-40 has a stray 42); both were left out of `animal-o-old.json` as probable data-entry slips. Confirm.
- **Q5** Per-control animal/emoji labels for the Old Animal-O kit. The New labels (31 lion ... 40 sheep) come from EasySnec and may not match the old kit's control flags.
- **Q6** Ties. Proposed: neutral face, course unknown, `ambiguous` note with the candidates ("Lion or Dog?"), and the organizer picks from the dropdown. Alternatives: show the face if all candidates give the same verdict; or pick by a fixed order.
- **Q7** Score-O verdict and threshold. Proposed: happy only when every control is found; otherwise sad with the score and missing list (as EasyGecNG and EasySnec do now). And the same `min_match_fraction` applies, so finding 3 of 10 gives "unknown". Partial Score-O runs are normal, so both may be wrong: maybe Score-O is always happy with a score, and the threshold applies only to inline courses.
- **Q8** When an inline course and a Score-O course are both complete and the same length (Sheep visits all ten of 31-40), proposed: prefer the inline course.
- **Q9** Poison-O (OVERVIEW §5 Q8): scoring "safe found - poison punched", happy only with all safe and no poison, safe controls in any order, each poison control counted once however often it is punched, and poison = the event's controls minus the safe ones. All to confirm. Does a Poison-O event have one list of all controls?
- **Q10** "If there's no start punch, use all punches and match against the latest occurrences of each code." Interpreted as: keep only the last occurrence of each code, then match. This lets an uncleared card without a start still find today's course, but it turns a legitimate "went back to a control" run into a shuffle (case `missing-start-repeat-breaks-order`). Is that acceptable, or should the rule be different?
- **Q11** Should `clocks_out_of_sync` also fire when a punch is earlier than the start time (inside the tolerance) or later than the finish time? Proposed: compare punches with each other only.
- **Q12** Finish earlier than start (possible on an uncleared card when the finish slot still holds an old finish). Proposed: treat as a missing finish.
- **Q13** Start later than every punch (e.g. Start punched again at the end). The boundary rule drops everything. Proposed: unknown course plus `clear_your_card`.
- **Q14** A run that is backwards but not complete (reverse with a control missing). Proposed: no `backwards` label; it is graded like any other weak match (here, unknown).
- **Q15** Two different courses both complete on one card after the start. Proposed: ambiguous. Should it also say `clear_your_card`?
- **Q16** Punches without a time (SI5 punches beyond the 30th; some card modes) and the SI5 12-hour clock. How should the boundary rule treat them?
- **Q17** When some controls are missing and others are out of order, only `missing` is shown. Should `shuffle` be added too?
- **Q18** `start_tolerance_seconds` default: §0 says "a few minutes". Proposed 300 s.
- **Q19** Should the clear or check time be used (e.g. as an extra hint for the run boundary)? Today they are ignored.
- **Q20** The known cost of the boundary rule: if the *first* control's clock is far behind the start clock, that real punch is dropped and the child gets "missing" plus a false `clear_your_card` (case `control-clock-far-behind-start`). Accepted?
- **Q21** Ranking when no course is complete: highest match fraction, ties broken by more controls found in order. §0 sets the threshold but not the ranking. Confirm.
