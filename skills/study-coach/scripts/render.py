"""Turn a verified record into an offline snapshot or an in-chat fragment."""
from pathlib import Path
import json

from notes import citations
from planning import history, schedule
from vault import check, ident, string

TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "session.html"


def render(vault, entries, req, day, mode):
    data = vault.data
    snapshot = {"date": day, "student": data["student"],
                "name": data["profile"].get("name", data["student"])}
    if mode == "material":
        kind = req["kind"]
        check(kind in ("guide", "lesson", "flashcards", "exam"), "Unknown material kind.")
        items = req["items"]
        check(isinstance(items, list) and 0 < len(items) <= 80, "Expected 1–80 items.")
        snapshot.update(kind=kind, title=string(req["title"], 200), items=[])
        for item in items:
            public = {"front": string(item["front"]), "back": string(item["back"], 16000),
                      "sources": citations(entries, item["sources"])}
            if item.get("hint"):
                public["hint"] = string(item["hint"])
            snapshot["items"].append(public)
    else:
        groups, _, _ = history(data, day)
        plan = schedule(data, day)
        today = plan["days"][0]
        active = [b["goal"] for b in today["blocks"]]
        questions = []
        for q in data["questions"].values():
            if not q.get("done") and q["goal"] in active:
                citations(entries, q["sources"])
                questions.append({k: q[k] for k in ("id", "goal", "concept", "prompt", "passage",
                                                     "hint", "options", "sources") if k in q})
        questions.sort(key=lambda q: active.index(q["goal"]))
        snapshot.update(kind="daily", title="Today", days=plan["days"], questions=questions,
                        progress=groups, goals=data["goals"], warnings=plan["no_preparation_time"])
    encoded = json.dumps(snapshot, ensure_ascii=True).replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    fragment = TEMPLATE.read_text(encoding="utf-8").replace("__COACH_PAYLOAD__", encoded)
    if mode == "view" and not req.get("id"):
        return dict(fragment=fragment)
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
            'style-src \'unsafe-inline\'; script-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'">'
            '<title>Study Coach</title><style>html{color-scheme:light dark}'
            'body{max-width:860px;margin:3vw auto;padding:0 12px}</style></head><body>'
            + fragment + '</body></html>')
    path = vault.material(ident(req["id"]) + ".html", page)
    return dict(saved=True, path=path, snapshot_date=day)
