#!/usr/bin/env python3
"""Study Coach. One JSON request via stdin, one verified result via stdout."""
import argparse
import json
import os
from pathlib import Path
import sys
from datetime import date, datetime
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from vault import HOME, Vault, check, ident, string
from notes import citations, excerpt, preview, refresh, search
from planning import history, schedule

EDIT = {"profile", "goal", "ask", "hint", "skip", "answer", "correct", "material"}


def minutes(number):
    check(type(number) is int and 0 <= number <= 1440, "Expected minutes between 0 and 1440.")
    return number


def validate_date(day):
    check(date.fromisoformat(day).isoformat() == day, "Expected YYYY-MM-DD.")
    return day


def profile(payload, current=None):
    result = dict(current or {"exclude": [], "availability": {}, "preferences": ""})
    fields = {"timezone", "weekly", "availability", "preferences", "sources", "exclude",
              "include", "level", "name"}
    result.update({k: v for k, v in payload.items() if k in fields})
    if "name" in result:
        result["name"] = string(result["name"], 80).strip()
        check(result["name"].isprintable(), "Choose a name on one line.")
    ZoneInfo(result["timezone"])
    check(isinstance(result["weekly"], list) and len(result["weekly"]) == 7,
          "Provide seven daily minute totals, starting Monday.")
    for n in result["weekly"]:
        minutes(n)
    if current:
        result["availability"] = {**current["availability"], **result["availability"]}
    for day, n in list(result["availability"].items()):
        validate_date(day)
        if n is None:
            del result["availability"][day]
        else:
            minutes(n)
    return result


def values(req, fields):
    return {k: req[k] for k in fields.split() if k in req}


def mutate(data, cmd, req, notes, day):
    if cmd == "profile":
        data["profile"] = profile(req, data["profile"])
        return data["profile"]
    key = ident(req["id"])
    if cmd == "goal":
        rec = values(req, "id subject scope test format closed")
        string(rec["subject"], 120)
        string(rec["scope"], 1000)
        if rec.get("test") is not None:
            validate_date(rec["test"])
        if "closed" in rec:
            check(isinstance(rec["closed"], bool), "closed must be true or false.")
        data["goals"][key] = rec
        return rec
    if cmd == "ask":
        check(key not in data["questions"], "Question ID already exists.")
        g = data["goals"][ident(req["goal"])]
        check(not g.get("closed"), "Goal is closed.")
        rec = values(req, "id goal concept prompt criteria sources method hint passage options revision_of")
        for k in ("concept", "prompt", "method"):
            string(rec[k])
        check(isinstance(rec["criteria"], list) and rec["criteria"], "Define assessment criteria first.")
        for item in rec["criteria"]:
            string(item, 500)
        if "options" in rec:
            check(isinstance(rec["options"], list) and 2 <= len(rec["options"]) <= 8,
                  "Give two to eight choices.")
            for item in rec["options"]:
                string(item, 600)
        if "revision_of" in rec:
            prev = data["attempts"][rec["revision_of"]]
            original = data["questions"][prev["question"]]
            check(original["goal"] == rec["goal"] and original["concept"] == rec["concept"],
                  "A revision must refer to the same goal and concept.")
        citations(notes, rec["sources"])
        rec["source_stamps"] = {s["path"]: notes[s["path"]]["stamp"] for s in rec["sources"]}
        rec.update(day=day, hinted=False)
        data["questions"][key] = rec
        return rec
    if cmd in ("skip", "hint"):
        q = data["questions"][key]
        check(not q.get("done"), "This question is closed.")
        if cmd == "hint":
            q["hinted"] = True
        else:
            q["done"] = "skipped"
        return q
    if cmd == "correct":
        rec = data["attempts"][key]
        check(req["result"] in ("demonstrated", "partial", "missed", "unclear"), "Unknown result.")
        previous = values(rec, "result evidence gap next_check")
        previous.update(corrected_on=day, reason=string(req["reason"]))
        rec.setdefault("corrections", []).append(previous)
        gap = "" if req["result"] == "demonstrated" else string(req["gap"])
        rec.update(result=req["result"], evidence=string(req["evidence"]),
                   gap=gap, next_check=string(req["next_check"]))
        return rec
    if cmd == "answer":
        check(key not in data["attempts"], "Attempt ID already exists.")
        q = data["questions"][ident(req["question"])]
        check(not q.get("done"), "This question has been closed. Use a new question for a revision.")
        rec = values(req, "id question answer result evidence gap next_check minutes support confidence")
        for k in ("answer", "evidence", "next_check"):
            string(rec[k], 50000)
        minutes(rec["minutes"])
        check(rec["result"] in ("demonstrated", "partial", "missed", "unclear"), "Unknown result.")
        if rec["result"] != "demonstrated":
            string(rec["gap"])
        check(rec["support"] in ("independent", "hint", "example", "revision"), "Unknown support.")
        if q.get("revision_of"):
            rec["support"] = "revision"
        elif q["hinted"] and rec["support"] == "independent":
            rec["support"] = "hint"
        rec["day"] = day
        data["attempts"][key] = rec
        q["done"] = key
        return rec
    raise ValueError("Unknown action.")


def practice_by_note(data):
    counts = {}
    for attempt in data["attempts"].values():
        question = data["questions"][attempt["question"]]
        for path in {ref["path"] for ref in question["sources"]}:
            row = counts.setdefault(path, dict(answers=0, independent=0, last=""))
            row["answers"] += 1
            row["independent"] += int(attempt["support"] == "independent")
            row["last"] = max(row["last"], attempt["day"])
    return counts


def resume(data, summary, day, notes):
    pending = [q for q in data["questions"].values() if not q.get("done")
               and not data["goals"][q["goal"]].get("closed")]
    stale = []
    for q in pending:
        try:
            citations(notes, q["sources"])
            if any(notes[path]["stamp"] != stamp for path, stamp in q.get("source_stamps", {}).items()):
                stale.append(q["id"])
        except ValueError:
            stale.append(q["id"])
    groups, _, methods = history(data, day)
    summary["practiced"] = len(notes.keys() & practice_by_note(data).keys())
    return dict(name=data["profile"].get("name", data["student"]),
                profile=data["profile"], index=summary, goals=list(data["goals"].values()),
                pending=pending, recheck_sources=stale, progress=groups, methods=methods,
                today=schedule(data, day, 1)["days"][0])


def run(path, cmd, req, as_of=None):
    vault = Vault(path)
    if cmd in ("probe", "preview"):
        with vault.connect(cmd, None):
            if cmd == "preview":
                return preview(vault, req)
            state = vault.probe()
            target = vault.path if state == "new" else vault.path / HOME
            return dict(folder=state, writable=os.access(target, os.W_OK | os.X_OK))
    owner = string(req["student"], 80)
    with vault.connect(cmd, owner):
        if cmd == "init":
            vault.data = dict(version=1, revision=0, student=owner, profile=profile(req),
                              goals={}, questions={}, attempts={})
        data = vault.data
        day = validate_date(as_of) if as_of else datetime.now(ZoneInfo(data["profile"]["timezone"])).date().isoformat()
        result = {}
        if cmd == "answer" and req["id"] in data["attempts"]:
            prev = data["attempts"][req["id"]]
            check(prev["question"] == req["question"] and prev["answer"] == req["answer"],
                  "Attempt ID belongs to a different response.")
            return dict(saved=True, duplicate=True, record=prev, revision=data["revision"])
        if cmd in EDIT:
            check(req.get("revision") == data["revision"], "Record changed. Resume and reconcile before retrying.")
        if cmd == "profile":
            mutate(data, cmd, req, {}, day)
        entries, stats = refresh(vault, cmd in ("init", "profile", "rebuild"),
                                 cmd == "init" or (cmd == "profile" and "include" in req))
        if cmd == "init":
            check(entries, "No readable Markdown notes. Check the approved folders before setup.")
        if cmd in ("resume", "init", "profile", "rebuild"):
            result = resume(data, stats, day, entries)
        elif cmd == "find":
            result = search(entries, req)
            practiced = practice_by_note(data)
            for note in result["notes"]:
                note["practice"] = practiced.get(note["path"], dict(answers=0, independent=0, last=None))
        elif cmd == "read":
            result = excerpt(vault, entries, req)
        elif cmd == "week":
            horizon = req.get("days", 7)
            check(type(horizon) is int and 1 <= horizon <= 90, "Use 1 to 90 days.")
            result = schedule(data, day, horizon)
        elif cmd == "record":
            a = data["attempts"][ident(req["id"])]
            result = dict(attempt=a, question=data["questions"][a["question"]])
        elif cmd in ("material", "view"):
            from render import render
            result = render(vault, entries, req, day, cmd)
        elif cmd in EDIT:
            result["record"] = mutate(data, cmd, req, entries, day)
            result["today"] = schedule(data, day, 1)["days"][0]
        else:
            raise ValueError("Unknown action.")
        if cmd == "init" or cmd in EDIT - {"material"}:
            data["revision"] += 1
            vault.save()
            result["saved"] = True
        return dict(result, revision=data["revision"], day=day)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vault", required=True)
    parser.add_argument("action", choices=sorted(EDIT | {"init", "probe", "preview", "resume", "week", "find",
                                                         "read", "record", "view", "rebuild"}))
    args = parser.parse_args()
    try:
        req = {} if args.action == "probe" else json.load(sys.stdin)
        check(isinstance(req, dict), "Expected a JSON object.")
        result = run(args.vault, args.action, req)
        print(json.dumps(result, ensure_ascii=False))
    except (ValueError, OSError, KeyError, TypeError, AttributeError, OverflowError) as error:
        print(json.dumps({"error": str(error), "verified": False,
                          "action": "Check access or input. Resume before retrying a write."}), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
