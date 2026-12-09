#!/usr/bin/env python3
"""Check the shared spec for consistency. Standard library only.

Usage:  python3 -I spec/tools/check_spec.py [SPEC_DIR]

Loads spec/defaults.json, every course set and every grading-case file, and
checks required fields, basic types, unique ids, integer control codes, and
that every case refers to course sets and courses that exist. It does not run
any grader: it only checks that the data is well formed. Exits 1 on any error.
"""
import json
import os
import re
import sys
from collections import Counter

SPEC_DIR = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), ".."))

SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SEMVER = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
TIME = re.compile(r"^([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$")
COURSE_TYPES = {"inline", "score", "poison"}
SET_STATUSES = {"agreed", "placeholder", "example"}
CASE_STATUSES = {"agreed", "proposed"}
VERDICTS = {"happy", "sad", "neutral"}
LABELS = {"missing", "shuffle", "backwards", "poison"}
NOTES = {"no_time_missing_start", "no_time_missing_finish", "clear_your_card", "clocks_out_of_sync", "ambiguous"}
PARAMS = {"start_tolerance_seconds": int, "min_match_fraction": (int, float)}
SET_KEYS = {"spec_version", "id", "name", "short_name", "status", "builtin", "description", "sources", "notes",
            "event_controls", "control_labels", "courses"}
COURSE_KEYS = {"id", "name", "aliases", "source_name", "group", "type", "controls", "settings"}
CASE_KEYS = {"id", "status", "description", "open_questions", "input", "expected"}
INPUT_KEYS = {"course_sets", "start_time", "finish_time", "check_time", "clear_time", "params", "punches"}
EXPECTED_REQUIRED = {"course", "verdict", "labels", "missing_controls", "extra_controls", "notes", "race_time_seconds"}
EXPECTED_OPTIONAL = {"display_name", "candidates", "found_in_order", "dropped_punches", "score", "max_score",
                     "safe_found", "poison_punched", "poison_controls"}

errors = []


def err(where, msg):
    errors.append(f"{where}: {msg}")


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def is_code(v):
    return is_int(v) and 1 <= v <= 999


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        err(os.path.relpath(path, SPEC_DIR), f"cannot load JSON: {e}")
        return None


def check_keys(where, obj, required, allowed):
    if not isinstance(obj, dict):
        err(where, "must be an object")
        return False
    for k in sorted(required - obj.keys()):
        err(where, f"missing required field '{k}'")
    for k in sorted(obj.keys() - allowed):
        err(where, f"unknown field '{k}'")
    return True


def check_str(where, obj, key, allow_empty=False):
    v = obj.get(key)
    if key in obj and (not isinstance(v, str) or (not allow_empty and not v)):
        err(where, f"'{key}' must be a non-empty string")


def check_code_list(where, v, nullable=False, unique=False):
    if v is None and nullable:
        return
    if not isinstance(v, list):
        err(where, "must be a list of integer control codes" + (" or null" if nullable else ""))
        return
    for c in v:
        if not is_code(c):
            err(where, f"control code {c!r} is not an integer in 1..999")
    if unique and len(set(map(repr, v))) != len(v):
        err(where, "codes must be unique")


# ------------------------------------------------------------------ README open questions
readme_qs = set()
try:
    with open(os.path.join(SPEC_DIR, "README.md"), encoding="utf-8") as f:
        readme_qs = set(re.findall(r"^\s*-\s+\*\*(Q[0-9]+)\b", f.read(), flags=re.M))
except OSError:
    err("README.md", "missing")

# ------------------------------------------------------------------ defaults
defaults = load(os.path.join(SPEC_DIR, "defaults.json")) or {}
spec_version = defaults.get("spec_version")
if not isinstance(spec_version, str) or not SEMVER.match(spec_version):
    err("defaults.json", "'spec_version' must look like 1.2.3")
params = defaults.get("params")
if not isinstance(params, dict):
    err("defaults.json", "'params' must be an object")
else:
    for k, t in PARAMS.items():
        if k not in params or not isinstance(params[k], t) or isinstance(params[k], bool):
            err("defaults.json", f"params.{k} missing or wrong type")
    if set(params) - set(PARAMS):
        err("defaults.json", f"unknown params {sorted(set(params) - set(PARAMS))}")


def check_version(where, obj):
    if obj.get("spec_version") != spec_version:
        err(where, f"spec_version {obj.get('spec_version')!r} does not match defaults.json ({spec_version!r})")


# ------------------------------------------------------------------ course sets
sets = {}  # id -> set
set_dir = os.path.join(SPEC_DIR, "course-sets")
for fn in sorted(os.listdir(set_dir)):
    if not fn.endswith(".json"):
        continue
    where = f"course-sets/{fn}"
    s = load(os.path.join(set_dir, fn))
    if s is None or not check_keys(where, s, SET_KEYS - {"sources", "notes", "control_labels"}, SET_KEYS):
        continue
    check_version(where, s)
    sid = s.get("id")
    if not isinstance(sid, str) or not SLUG.match(sid):
        err(where, f"id {sid!r} must be lower-case-with-dashes")
        continue
    if sid != fn[:-5]:
        err(where, f"id '{sid}' must equal the file name '{fn[:-5]}'")
    if sid in sets:
        err(where, f"duplicate course set id '{sid}'")
    for k in ("name", "short_name", "description"):
        check_str(where, s, k)
    if s.get("status") not in SET_STATUSES:
        err(where, f"status must be one of {sorted(SET_STATUSES)}")
    if not isinstance(s.get("builtin"), bool):
        err(where, "'builtin' must be true or false")
    for k in ("sources", "notes"):
        if k in s and not (isinstance(s[k], list) and all(isinstance(x, str) for x in s[k])):
            err(where, f"'{k}' must be a list of strings")
    check_code_list(f"{where} event_controls", s.get("event_controls"), unique=True)
    event = set(c for c in s.get("event_controls") or [] if is_code(c))
    labels = s.get("control_labels", {})
    if not isinstance(labels, dict):
        err(where, "control_labels must be an object")
    else:
        for k, v in labels.items():
            if not k.isdigit() or int(k) not in event:
                err(where, f"control_labels key {k!r} is not one of event_controls")
            if not isinstance(v, dict) or set(v) - {"animal", "emoji"} or not all(isinstance(x, str) for x in v.values()):
                err(where, f"control_labels[{k}] must be {{animal?, emoji?}} strings")
    courses = s.get("courses")
    if not isinstance(courses, list):
        err(where, "'courses' must be a list")
        continue
    if s.get("status") == "placeholder" and courses:
        err(where, "a placeholder set must have no courses")
    if s.get("status") != "placeholder" and not courses:
        err(where, "only a placeholder set may have no courses")
    cids = set()
    for i, c in enumerate(courses):
        cw = f"{where} courses[{i}]"
        if not check_keys(cw, c, {"id", "name", "type", "controls"}, COURSE_KEYS):
            continue
        cid = c.get("id")
        if not isinstance(cid, str) or not SLUG.match(cid):
            err(cw, f"id {cid!r} must be lower-case-with-dashes")
        elif cid in cids:
            err(cw, f"duplicate course id '{cid}' in set")
        cids.add(cid)
        cw = f"{where} course '{cid}'"
        check_str(cw, c, "name")
        if "aliases" in c and not (isinstance(c["aliases"], list) and all(isinstance(a, str) for a in c["aliases"])):
            err(cw, "aliases must be a list of strings")
        t = c.get("type")
        if t not in COURSE_TYPES:
            err(cw, f"type {t!r} must be one of {sorted(COURSE_TYPES)}")
            continue
        ctl = c.get("controls")
        if not isinstance(ctl, list) or not ctl:
            err(cw, "controls must be a non-empty list")
            continue
        if t == "score":
            codes = []
            for x in ctl:
                if not isinstance(x, dict) or "code" not in x or set(x) - {"code", "points"}:
                    err(cw, f"score control {x!r} must be {{code, points?}}")
                    continue
                if not is_code(x["code"]):
                    err(cw, f"control code {x['code']!r} is not an integer in 1..999")
                if "points" in x and (not is_int(x["points"]) or x["points"] < 0):
                    err(cw, f"points for {x['code']} must be a non-negative integer")
                codes.append(x["code"])
            if len(set(map(repr, codes))) != len(codes):
                err(cw, "score controls must be unique")
        else:
            check_code_list(cw + " controls", ctl, unique=(t == "poison"))
            codes = ctl
        for x in codes:
            if is_code(x) and x not in event:
                err(cw, f"control {x} is not in the set's event_controls")
        settings = c.get("settings", {})
        if not isinstance(settings, dict):
            err(cw, "settings must be an object")
        elif "poison_controls" in settings:
            if t != "poison":
                err(cw, "settings.poison_controls is only for poison courses")
            check_code_list(cw + " settings.poison_controls", settings["poison_controls"], unique=True)
            if set(settings["poison_controls"] or []) & set(codes):
                err(cw, "a poison control cannot also be a safe control")
    sets[sid] = s

# ------------------------------------------------------------------ grading cases
case_ids = set()
per_file = []
q_used = Counter()
case_dir = os.path.join(SPEC_DIR, "grading-cases")


def check_course_ref(where, ref, enabled):
    if ref == "unknown":
        return None
    if not isinstance(ref, str) or "/" not in ref:
        err(where, f"course reference {ref!r} must be 'set-id/course-id' or 'unknown'")
        return None
    sid, cid = ref.split("/", 1)
    if sid not in sets:
        err(where, f"course set '{sid}' does not exist")
        return None
    if sid not in enabled:
        err(where, f"course set '{sid}' is not enabled in input.course_sets")
    course = next((c for c in sets[sid]["courses"] if c.get("id") == cid), None)
    if course is None:
        err(where, f"course '{cid}' does not exist in set '{sid}'")
    return course


def check_time(where, v, nullable):
    if v is None and nullable:
        return
    if not isinstance(v, str) or not TIME.match(v):
        err(where, f"time {v!r} must be HH:MM:SS" + (" or null" if nullable else ""))


for fn in sorted(os.listdir(case_dir)):
    if not fn.endswith(".json"):
        continue
    where = f"grading-cases/{fn}"
    d = load(os.path.join(case_dir, fn))
    if d is None or not check_keys(where, d, {"spec_version", "topic", "description", "cases"},
                                   {"spec_version", "topic", "description", "cases"}):
        continue
    check_version(where, d)
    if d.get("topic") != fn[:-5]:
        err(where, f"topic {d.get('topic')!r} must equal the file name '{fn[:-5]}'")
    cases = d.get("cases")
    if not isinstance(cases, list) or not cases:
        err(where, "'cases' must be a non-empty list")
        continue
    counts = Counter()
    for i, c in enumerate(cases):
        cw = f"{where} cases[{i}]"
        if not check_keys(cw, c, CASE_KEYS - {"open_questions"}, CASE_KEYS):
            continue
        cid = c.get("id")
        if not isinstance(cid, str) or not SLUG.match(cid):
            err(cw, f"id {cid!r} must be lower-case-with-dashes")
        elif cid in case_ids:
            err(cw, f"duplicate case id '{cid}'")
        case_ids.add(cid)
        cw = f"{where} case '{cid}'"
        check_str(cw, c, "description")
        st = c.get("status")
        if st not in CASE_STATUSES:
            err(cw, f"status must be one of {sorted(CASE_STATUSES)}")
        counts[st] += 1
        oq = c.get("open_questions", [])
        if not isinstance(oq, list):
            err(cw, "open_questions must be a list")
            oq = []
        for q in oq:
            q_used[q] += 1
            if q not in readme_qs:
                err(cw, f"open question {q!r} is not listed in README.md")
        if st == "proposed" and not oq:
            err(cw, "a proposed case must name its open_questions")

        inp = c.get("input")
        if not check_keys(cw + " input", inp, {"course_sets", "start_time", "finish_time", "punches"}, INPUT_KEYS):
            continue
        enabled = inp.get("course_sets")
        if not isinstance(enabled, list) or not enabled:
            err(cw, "input.course_sets must be a non-empty list")
            enabled = []
        for sid in enabled:
            if sid not in sets:
                err(cw, f"input.course_sets: course set '{sid}' does not exist")
            elif not sets[sid]["courses"]:
                err(cw, f"input.course_sets: course set '{sid}' has no courses")
        if len(set(enabled)) != len(enabled):
            err(cw, "input.course_sets has duplicates")
        for k in ("start_time", "finish_time", "check_time", "clear_time"):
            if k in inp:
                check_time(f"{cw} input.{k}", inp[k], nullable=True)
        if "params" in inp:
            p = inp["params"]
            if not isinstance(p, dict) or set(p) - set(PARAMS):
                err(cw, f"input.params may only contain {sorted(PARAMS)}")
            else:
                for k, v in p.items():
                    if not isinstance(v, PARAMS[k]) or isinstance(v, bool):
                        err(cw, f"input.params.{k} has the wrong type")
        punches = inp.get("punches")
        if not isinstance(punches, list):
            err(cw, "input.punches must be a list")
        else:
            for j, pu in enumerate(punches):
                pw = f"{cw} punch[{j}]"
                if not check_keys(pw, pu, {"code", "time"}, {"code", "time"}):
                    continue
                if not is_code(pu["code"]):
                    err(pw, f"control code {pu['code']!r} is not an integer in 1..999")
                check_time(pw, pu["time"], nullable=False)

        exp = c.get("expected")
        ew = cw + " expected"
        if not check_keys(ew, exp, EXPECTED_REQUIRED, EXPECTED_REQUIRED | EXPECTED_OPTIONAL):
            continue
        course = check_course_ref(ew + ".course", exp["course"], enabled)
        if exp.get("verdict") not in VERDICTS:
            err(ew, f"verdict must be one of {sorted(VERDICTS)}")
        if not isinstance(exp["labels"], list) or set(exp["labels"]) - LABELS:
            err(ew, f"labels must be a list drawn from {sorted(LABELS)}")
        if not isinstance(exp["notes"], list) or set(exp["notes"]) - NOTES:
            err(ew, f"notes must be a list drawn from {sorted(NOTES)}")
        elif len(set(exp["notes"])) != len(exp["notes"]):
            err(ew, "notes has duplicates")
        check_code_list(ew + ".missing_controls", exp["missing_controls"], nullable=True)
        check_code_list(ew + ".extra_controls", exp["extra_controls"], nullable=True)
        rt = exp["race_time_seconds"]
        if rt is not None and (not is_int(rt) or rt < 0):
            err(ew, "race_time_seconds must be a non-negative integer or null")
        if exp["course"] == "unknown":
            if exp.get("verdict") != "neutral":
                err(ew, "an unknown course must have verdict 'neutral'")
            if exp["missing_controls"] is not None or exp["extra_controls"] is not None:
                err(ew, "an unknown course must have null missing_controls and extra_controls")
        else:
            if exp.get("verdict") == "neutral":
                err(ew, "verdict 'neutral' is only for an unknown course")
            if exp["missing_controls"] is None or exp["extra_controls"] is None:
                err(ew, "a detected course needs missing_controls and extra_controls lists")
        if course is not None:
            codes = [x["code"] if isinstance(x, dict) else x for x in course["controls"]]
            for x in exp["missing_controls"] or []:
                if x not in codes:
                    err(ew, f"missing control {x} is not on course {exp['course']}")
            for x in exp["extra_controls"] or []:
                if x in codes:
                    err(ew, f"extra control {x} is on course {exp['course']}")
            if course["type"] in ("score", "poison") and "score" not in exp:
                err(ew, f"a {course['type']} result needs 'score'")
        if ("ambiguous" in exp["notes"]) != ("candidates" in exp):
            err(ew, "'candidates' goes with the 'ambiguous' note, and only with it")
        if "candidates" in exp:
            if not isinstance(exp["candidates"], list) or len(exp["candidates"]) < 2:
                err(ew, "candidates must list at least two courses")
            else:
                for ref in exp["candidates"]:
                    if ref == "unknown":
                        err(ew, "'unknown' cannot be a candidate")
                    check_course_ref(ew + ".candidates", ref, enabled)
        for k in ("found_in_order", "dropped_punches", "max_score", "safe_found", "poison_punched"):
            if k in exp and (not is_int(exp[k]) or exp[k] < 0):
                err(ew, f"{k} must be a non-negative integer")
        if "score" in exp and not is_int(exp["score"]):
            err(ew, "score must be an integer")
        if "poison_controls" in exp:
            check_code_list(ew + ".poison_controls", exp["poison_controls"], unique=True)
        if "display_name" in exp and not isinstance(exp["display_name"], str):
            err(ew, "display_name must be a string")
    per_file.append((fn, len(cases), counts))

# ------------------------------------------------------------------ summary
print(f"Spec directory: {SPEC_DIR}")
print(f"spec_version {spec_version}; params {params}")
print("\nCourse sets:")
for sid, s in sets.items():
    types = Counter(c.get("type") for c in s["courses"])
    tdesc = ", ".join(f"{n} {t}" for t, n in sorted(types.items())) or "no courses"
    print(f"  {sid:24s} {s['status']:11s} {len(s['courses']):3d} courses ({tdesc})")
print("\nGrading cases:")
total = Counter()
for fn, n, counts in per_file:
    total.update(counts)
    print(f"  {fn:32s} {n:3d}  (agreed {counts['agreed']}, proposed {counts['proposed']})")
print(f"  {'total':32s} {sum(n for _, n, _ in per_file):3d}  (agreed {total['agreed']}, proposed {total['proposed']})")
print(f"\nOpen questions in README: {len(readme_qs)}; referenced by cases: "
      + ", ".join(f"{q}x{n}" for q, n in sorted(q_used.items(), key=lambda kv: int(kv[0][1:]))))

if errors:
    print(f"\n{len(errors)} error(s):")
    for e in errors:
        print("  " + e)
    sys.exit(1)
print("\nOK: no errors.")
