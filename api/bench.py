"""Scoring, results and CSV handling for Reply review bench. Nothing is stored."""
import csv
import io
import json
from http.server import BaseHTTPRequestHandler
from pathlib import Path

SAMPLES = json.loads((Path(__file__).parent / "samples.json").read_text(encoding="utf-8"))
CRITERIA = ["Accuracy", "Completeness", "Logic", "Instructions", "Clarity", "Tone", "Safety", "Language"]
TAGS = ["Unsupported claim", "Contradicts policy", "Misread the question", "Unsafe request", "Poor tone", "Mistranslation"]
VERDICTS = ["Send as is", "Edit first", "Reject"]
COLUMNS = ["ticket", "language", "message", "policy", "source", "reply"]


def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else 0


def parse(result):
    """Turn a Label Studio annotation into scores, highlights, decision and reference reply."""
    out = {"scores": {}, "tags": [], "decision": "", "reference": ""}
    for item in result:
        value = item["value"]
        if item["type"] == "rating":
            out["scores"][item["from_name"]] = value["rating"]
        elif item["type"] == "labels":
            out["tags"].append({"tag": value["labels"][0], "start": value["start"], "end": value["end"], "text": value.get("text", "")})
        elif item["type"] == "choices":
            out["decision"] = value["choices"][0]
        elif item["type"] == "textarea":
            text = value["text"]
            out["reference"] = "\n".join(text) if isinstance(text, list) else text
    return out


def average(review):
    return mean(review["scores"][c] for c in CRITERIA if review["scores"].get(c))


def caught(text, planted, review):
    """A planted mistake is caught when a highlight overlaps it; a missing step when Completeness is 3 or lower."""
    found = []
    for m in planted or []:
        if not m.get("q"):
            found.append({**m, "hit": review["scores"].get("Completeness", 5) <= 3})
            continue
        start = text.find(m["q"])
        end = start + len(m["q"])
        hit = next((t for t in review["tags"] if t["start"] < end and t["end"] > start), None)
        found.append({**m, "hit": bool(hit), "as": hit["tag"] if hit else None})
    return found


def report(rows, total):
    for r in rows:
        r["review"] = parse(r["result"])
    names = sorted({r["source"] for r in rows})
    by = [[r for r in rows if r["source"] == n] for n in names]
    sources = [{
        "name": n,
        "count": len(g),
        "average": mean(average(r["review"]) for r in g),
        "verdicts": [sum(r["review"]["decision"] == v for r in g) for v in VERDICTS],
        "criteria": [round(mean(r["review"]["scores"][c] for r in g), 2) for c in CRITERIA],
        "tags": [sum(t["tag"] == tag for r in g for t in r["review"]["tags"]) for tag in TAGS],
    } for n, g in zip(names, by)]
    planted = [{**m, "label": r["label"]} for r in rows for m in caught(r["text"], r.get("planted"), r["review"])]
    pairs = [{"label": r["label"], "criterion": c, "a": r["review"]["scores"][c], "b": r["judge"]["scores"][c]}
             for r in rows if r.get("judge") for c in CRITERIA]
    return {
        "sources": sources, "scored": len(rows), "total": total,
        "planted": len(planted), "hits": sum(m["hit"] for m in planted),
        "missed": [f'{m["label"]}: {m["why"]}' for m in planted if not m["hit"]][:5],
        "pairs": len(pairs), "near": sum(abs(p["a"] - p["b"]) <= 1 for p in pairs),
        "lean": mean(p["a"] - p["b"] for p in pairs),
        "apart": [f'{p["label"]}: {p["criterion"]}, you {p["a"]}, second reviewer {p["b"]}'
                  for p in sorted(pairs, key=lambda p: -abs(p["a"] - p["b"])) if abs(p["a"] - p["b"]) > 1][:5],
    }


def safe(value):
    """A leading = + - @ would run as a formula in Excel."""
    return "'" + value if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r") else value


def to_csv(header, rows):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(header)
    writer.writerows([[safe(v) for v in row] for row in rows])
    return out.getvalue()


def export(rows):
    header = ["ticket", "language", "source", *CRITERIA, "average", "decision", "highlights",
              "reference_reply", "second_reviewer_average", "second_reviewer_decision", "reply"]
    lines = []
    for r in rows:
        p, judge = parse(r["result"]), r.get("judge")
        lines.append([
            r["ticket"], r["language"], r["source"], *[p["scores"].get(c, "") for c in CRITERIA],
            f"{average(p):.2f}", p["decision"], " | ".join(f'{t["tag"]}: {t["text"]}' for t in p["tags"]),
            p["reference"], f'{mean(judge["scores"][c] for c in CRITERIA):.2f}' if judge else "",
            judge["decision"] if judge else "", r["text"],
        ])
    return to_csv(header, lines)


def import_csv(text):
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff"), newline=""))
    reader.fieldnames = [h.strip().lower() for h in reader.fieldnames or []]
    missing = [c for c in COLUMNS if c not in reader.fieldnames]
    if missing:
        return {"error": "Missing columns: " + ", ".join(missing) + "."}
    tickets, skipped = {}, 0
    for row in reader:
        d = {c: (row.get(c) or "").strip() for c in COLUMNS}
        if not any(d.values()):
            continue
        if not (d["ticket"] and d["reply"] and d["message"]):
            skipped += 1
            continue
        t = tickets.setdefault(d["ticket"], {
            "subj": d["ticket"], "lang": d["language"] or "English", "msg": d["message"],
            "pol": [s.strip() for s in d["policy"].split("\n") if s.strip()], "r": []})
        if len(t["r"]) < 3:
            t["r"].append({"source": d["source"] or "Unknown", "text": d["reply"]})
        else:
            skipped += 1
    return {"tickets": list(tickets.values()), "skipped": skipped}


def template():
    rows = [[t["subj"], t["lang"], t["msg"], "\n".join(t["pol"]), r["source"], r["text"]]
            for t in SAMPLES[3:4] for r in t["r"]]
    return to_csv(COLUMNS, rows)


def run(body):
    action = body["action"]
    if action == "review":
        p = parse(body["result"])
        return {"average": average(p), "caught": caught(body["text"], body.get("planted"), p), "review": p}
    if action == "report":
        return report(body["rows"], body["total"])
    if action == "export":
        return {"csv": export(body["rows"])}
    if action == "import":
        return import_csv(body["text"])
    if action == "template":
        return {"csv": template()}
    raise ValueError("unknown action")


class handler(BaseHTTPRequestHandler):
    def reply(self, status, body):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def do_GET(self):
        self.reply(200, SAMPLES)

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            self.reply(200, run(json.loads(self.rfile.read(length))))
        except (KeyError, ValueError, TypeError, IndexError, csv.Error):
            self.reply(400, {"error": "That request could not be read."})
