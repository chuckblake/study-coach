"""Build fresh schedules from evidence, deadlines and one shared time budget."""
from datetime import date, timedelta


def history(data, day):
    by_skill = {}
    methods = {}
    spent = {}
    for item in data["attempts"].values():
        q = data["questions"][item["question"]]
        if item["day"] > day:
            continue
        spent[item["day"]] = spent.get(item["day"], 0) + item["minutes"]
        key = (q["goal"], q["concept"])
        group = by_skill.setdefault(key, dict(goal=q["goal"], concept=q["concept"],
                                              attempts=0, passes=[], assisted=0))
        group["attempts"] += 1
        independent = item["support"] == "independent"
        success = independent and item["result"] == "demonstrated"
        if success:
            if item["day"] not in group["passes"]:
                group["passes"].append(item["day"])
        elif item["result"] in ("partial", "missed"):
            group["passes"] = []
        if not independent:
            group["assisted"] += 1
        status = "needs practice"
        if success:
            status = "remembered on separate days" if len(group["passes"]) >= 2 else "shown once"
        elif item["result"] == "demonstrated":
            status = "shown with help"
        elif item["result"] == "unclear":
            status = "not enough evidence"
        delay = (1, 2, 5, 10, 21)[min(4, len(group["passes"]))] if success else 1
        due = (date.fromisoformat(item["day"]) + timedelta(days=delay)).isoformat()
        group.update(status=status, last=item["day"], due=due, next_check=item["next_check"],
                     evidence=item["evidence"], gap=item.get("gap", ""),
                     confidence=item.get("confidence"), latest=item["id"])
        if independent:
            method = methods.setdefault(q["method"], {"attempts": 0, "demonstrated": 0})
            method["attempts"] += 1
            method["demonstrated"] += int(success)
    return list(by_skill.values()), spent, methods


def allocate(active, available):
    """Use at most three blocks and rotate ties. Give short days a single focus."""
    count = min(len(active), 3, max(1, available // 8))
    if not available or not count:
        return []
    weights = [2] + [1] * (count - 1)
    chunks = [available * w // sum(weights) for w in weights]
    chunks[0] += available - sum(chunks)
    return list(zip(active[:count], chunks))


def stages(minutes, final, diagnosis):
    if minutes < 6:
        return [(minutes, "Answer one question from memory")]
    if minutes < 12:
        return [(minutes-3, "Try one problem without notes"), (3, "Explain one correction")]
    first = max(3, minutes // 4)
    last = max(3, minutes // 4)
    return [(first, "Quick diagnostic" if diagnosis else "Recall without notes"),
            (minutes-first-last, "Mixed practice under test conditions" if final else "Work through the hardest step"),
            (last, "Explain a correction" if final else "Try a new example without hints")]


def schedule(data, today, horizon=7):
    start = date.fromisoformat(today)
    evidence, spent, _ = history(data, today)
    profile = data["profile"]
    goals = [g for g in data["goals"].values() if not g.get("closed")]
    days = []
    allocations = {g["id"]: 0 for g in goals}
    logged = {}
    for a in data["attempts"].values():
        if a["day"] == today:
            key = data["questions"][a["question"]]["goal"]
            logged[key] = logged.get(key, 0) + a["minutes"]
    for offset in range(horizon):
        when = start + timedelta(days=offset)
        day = when.isoformat()
        budget = profile["availability"].get(day, profile["weekly"][when.weekday()])
        used = spent.get(day, 0)
        available = max(0, budget-used)
        active = []
        tests = []
        for g in goals:
            if g.get("test") == day:
                tests.append(g["id"])
            if g.get("test") and day >= g["test"]:
                continue
            related = [e for e in evidence if e["goal"] == g["id"]]
            due = sorted([e for e in related if e["due"] <= day or e["status"] == "needs practice"],
                         key=lambda e: (e["status"] != "needs practice", e["due"]))
            pending = [q for q in data["questions"].values() if q["goal"] == g["id"] and not q.get("done")]
            days_left = (date.fromisoformat(g["test"])-when).days if g.get("test") else 90
            urgent = days_left == 1
            prior_due = any(e["last"] < today for e in due)
            priority = (not urgent, allocations[g["id"]], days_left, not prior_due, g["id"])
            focus = g["scope"]
            reason = "Check what you can already do"
            if due:
                focus = due[0]["next_check"]
                reason = due[0]["gap"] or "Recall is due"
            if pending and offset == 0:
                focus = pending[0]["prompt"]
                reason = "Continue your last question"
            elif urgent:
                reason = "Test tomorrow. " + (reason if due else "Practice and correct errors")
            active.append((priority, g, focus, reason, urgent, not related))
        active.sort(key=lambda row: row[0])
        blocks, complete, deferred = [], [], []
        # Divide the whole day once. Charges already incurred belong to
        # their subject, even when the other subjects have not started.
        left = available
        slots = allocate(active, budget)
        for (_, g, focus, why, final, new), quota in slots:
            done = logged.get(g["id"], 0) if offset == 0 else 0
            allocations[g["id"]] += done
            if done >= quota:
                complete.append(g["id"])
                continue
            mins = min(left, quota - done)
            if not mins:
                deferred.append(g["id"])
                continue
            left -= mins
            allocations[g["id"]] += mins
            blocks.append(dict(goal=g["id"], subject=g["subject"], minutes=mins,
                               focus=focus, reason=why, activities=stages(mins, final, new and offset == 0)))
        if budget:
            deferred.extend(a[1]["id"] for a in active[len(slots):])
        days.append(dict(date=day, budget=budget, used=used, remaining=available,
                         tests=tests, blocks=blocks, completed=complete, deferred=deferred))
    warnings = [g["id"] for g in goals if g.get("test") and today < g["test"] <= days[-1]["date"]
                and not allocations[g["id"]] and not any(e["goal"] == g["id"] for e in evidence)]
    return dict(days=days, no_preparation_time=warnings)
