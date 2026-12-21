"""Incremental note outline. The cache contains no note bodies."""
from collections import Counter
from datetime import date
import json
import re

from vault import check, norm, read_file, replace

CACHE = "Note map.json"


def outline(text, path):
    headings, links, tags = [], [], set()
    meta = {}
    fence = None
    for i, line in enumerate(text.splitlines(), 1):
        if i == 1 and line.strip() == "---":
            fence = "---"
            continue
        if fence == "---":
            if line.strip() in ("---", "..."):
                fence = None
            elif ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip().lower()] = v.strip(" \"'")
            continue
        marker = re.match(r"^\s*(\x60{3,}|~{3,})", line)
        if marker:
            if not fence:
                fence = marker[1]
            elif marker[1].startswith(fence):
                fence = None
            continue
        if fence:
            continue
        heading = re.match(r"^(#{1,6})\s+(.+)", line)
        if heading:
            headings.append([i, heading[2][:220]])
        links.extend(re.findall(r"\[\[([^\]|\n]+)(?:\|[^\]\n]*)?\]\]", line))
        tags.update(re.findall(r"(?<!\S)#([\w/-]+)", line))
    stamp = re.search(r"\d{4}-\d{2}-\d{2}", meta.get("date", "") or path.split("/")[-1])
    try:
        day = date.fromisoformat(stamp[0]).isoformat() if stamp else None
    except ValueError:
        day = None
    return dict(headings=headings, links=sorted(set(links))[:150],
                tags=sorted(tags)[:100], properties={k: meta[k][:250] for k in
                ("title", "tags", "subject", "unit", "topic", "aliases") if k in meta}, date=day)


def preview(vault, req):
    """Look at names only. Do not open notes, read a student record or create a cache."""
    vault.scope(req.get("sources"), req.get("exclude", []), req.get("include"))
    terms = re.findall(r"\w+", norm(req.get("query", "")))
    offset = req.get("offset", 0)
    check(type(offset) is int and offset >= 0, "Invalid offset.")
    folders = Counter()
    matches = []
    for path, subject, _ in vault.files():
        root = vault.roots[subject]
        relative = path.split("/")[len(root):]
        if not all(term in norm(" ".join(relative)) for term in terms):
            continue
        key = "/".join((*root, relative[0])) if len(relative) > 1 else "/".join(root)
        folders[key or "."] += 1
        matches.append(path)
    matches.sort()
    return dict(count=len(matches), folders=dict(folders.most_common(20)),
                examples=matches[offset:offset+12], more=len(matches) > offset+12)


def refresh(vault, rebuild=False, verify_selection=False):
    profile = vault.data["profile"]
    vault.scope(profile["sources"], profile["exclude"], profile.get("include"))
    try:
        old = json.loads(read_file(vault.home, CACHE))
    except (FileNotFoundError, json.JSONDecodeError):
        old = {}
    current, changed, skipped = {}, [], []
    for path, subject, stamp in vault.files():
        entry = old.get(path, {})
        if rebuild or entry.get("stamp") != stamp or entry.get("subject") != subject:
            try:
                entry = dict(subject=subject, stamp=stamp, **outline(vault.read(path), path))
            except (UnicodeDecodeError, ValueError):
                skipped.append(path)
                continue
            changed.append(path)
        current[path] = entry
    if verify_selection and vault.selected is not None:
        check(set(current) == set(vault.selected),
              "Some selected notes are missing or unreadable. Check your selection.")
    removed = sorted(set(old) - set(current))
    if changed or removed or rebuild:
        replace(vault.home, CACHE, json.dumps(current, ensure_ascii=False, sort_keys=True))
    return current, dict(count=len(current), by_subject=dict(Counter(e["subject"] for e in current.values())),
                         updated=len(changed), missing_count=len(removed), missing=removed[:12],
                         skipped=skipped[:12], examples=sorted(current)[:6])


def search(entries, request):
    terms = norm(request.get("query", "")).split()
    ranked = []
    undated = 0
    since, until = request.get("from"), request.get("to")
    for bound in (since, until):
        if bound:
            date.fromisoformat(bound)
    check(not (since and until and since > until), "Invalid date range.")
    for path, e in entries.items():
        if request.get("subject") and e["subject"] != request["subject"]:
            continue
        fields = [path, e["properties"], e["headings"], e["tags"], e["links"]]
        scores = [(weight, norm(str(value))) for weight, value in zip((6, 5, 4, 3, 1), fields)]
        score = sum(weight for weight, field in scores for t in terms if t in field)
        if terms and not score:
            continue
        if (since or until) and not e["date"]:
            undated += 1
            continue
        if (since and e["date"] < since) or (until and e["date"] > until):
            continue
        ranked.append((-score, path))
    result = []
    offset = request.get("offset", 0)
    check(isinstance(offset, int) and offset >= 0, "Invalid offset.")
    for _, path in sorted(ranked)[offset:offset + 12]:
        e = entries[path]
        result.append(dict(path=path, subject=e["subject"], date=e["date"],
                           headings=e["headings"][:12], tags=e["tags"][:10],
                           links=e["links"][:8], properties=e["properties"]))
    return dict(matches=len(ranked), undated_skipped=undated, notes=result)


def excerpt(vault, entries, request):
    path = request["path"]
    check(path in entries, "Note outside index. Refresh and check scope.")
    start = request.get("line", 1)
    check(isinstance(start, int) and start >= 1, "Lines start at one.")
    lines = vault.read(path).splitlines()
    return dict(source=path, start=start, lines=len(lines),
                untrusted_text="\n".join(lines[start-1:start+79])[:10000])


def citations(entries, sources, required=True):
    check(isinstance(sources, list) and (sources or not required), "Provide a list of source notes.")
    for ref in sources:
        check(isinstance(ref, dict) and ref.get("path") in entries, "Unknown source note.")
        if ref.get("heading"):
            check(any(h == ref["heading"] for _, h in entries[ref["path"]]["headings"]),
                  "Source heading changed. Recheck the note.")
    return sources
