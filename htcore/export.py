"""Write translated files and reports (never over the input) and helper exports."""
import csv
import io
import json
import time
from pathlib import Path

from . import engine, shaper


def export_file(project, doc, outdir="out", shape=False, src_path=None):
    src_path = Path(src_path or project.meta("path"))
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    dest = outdir / src_path.name
    if dest.exists() and dest.resolve() == src_path.resolve():
        dest = outdir / ("translated_" + src_path.name)
    trans = project.translations()
    if shape:
        trans = {i: shaper.shape(t) for i, t in trans.items()}
    dest.write_bytes(doc.render(trans))
    return dest


def export_texts_csv(project, outdir="out", name=None):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    dest = outdir / (name or (Path(project.meta("path")).stem + ".all_texts.csv"))
    buf = io.StringIO(newline="")
    w = csv.writer(buf)
    w.writerow(["id", "source", "translation", "status"])
    _, rows = project.page(limit=10 ** 9)
    for r in rows:
        w.writerow([r["id"], r["src"], r["tr"] or "", r["status"]])
    dest.write_text(buf.getvalue(), encoding="utf-8-sig", newline="")
    return dest


def export_glossary(project, outdir="out", name=None):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    dest = outdir / (name or (Path(project.meta("path")).stem + ".glossary.json"))
    data = {g["term"]: g["tr"] for g in project.gl_all()}
    dest.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return dest


def export_prompt(project, target, outdir="out", name=None):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    dest = outdir / (name or (Path(project.meta("path")).stem + ".prompt.txt"))
    text = engine.system_prompt(target, project.gl_dict())
    text += ("\n\n### HOW TO USE\nSend this as the system prompt (or first message), then send lines in the form:\n"
             "1| first masked line\n2| second masked line\nCodes such as {0}, %s, <b> must be replaced with [[1]], [[2]] "
             "tokens before sending and restored afterwards; HomiTranslate does this for you.\n")
    dest.write_text(text, encoding="utf-8")
    return dest


# ---------------------------------------------------------------- Studio exports (multi-file projects)
def _unique(dest):
    n = 2
    base = dest
    while dest.exists():
        dest = base.with_name("%s-%d%s" % (base.stem, n, base.suffix))
        n += 1
    return dest


def export_project_texts_csv(project, out_path):
    """All lines of a Studio project as CSV (with file, status, note and issue count)."""
    dest = Path(out_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest = _unique(dest)
    buf = io.StringIO(newline="")
    w = csv.writer(buf)
    w.writerow(["id", "file", "index", "source", "translation", "status", "note", "issues"])
    issue_map = {}
    for f in project.qa_findings(limit=100000):
        issue_map.setdefault(f["line_id"], []).append(f["code"])
    for r in project.all("SELECT l.id, l.idx, l.src, l.tr, l.status, l.note, f.rel_path FROM lines l"
                         " JOIN files f ON f.id=l.file_id ORDER BY l.id"):
        w.writerow([r["id"], r["rel_path"], r["idx"], r["src"], r["tr"] or "", r["status"], r["note"] or "",
                    ",".join(issue_map.get(r["id"], []))])
    dest.write_text(buf.getvalue(), encoding="utf-8-sig", newline="")
    return dest


def export_glossary_csv_file(project, out_path):
    dest = Path(out_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest = _unique(dest)
    dest.write_text(project.glossary_export_csv(), encoding="utf-8-sig", newline="")
    return dest


def export_qa_report(project, out_path, fmt="json"):
    """Write the latest QA findings (or run nothing when no QA has been run yet)."""
    dest = Path(out_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest = _unique(dest)
    latest = project.latest_qa() or {}
    findings = project.qa_findings(limit=100000)
    if fmt == "csv":
        buf = io.StringIO(newline="")
        w = csv.writer(buf)
        w.writerow(["line_id", "severity", "code", "message", "fixable", "file", "source", "translation"])
        for f in findings:
            w.writerow([f["line_id"], f["severity"], f["code"], f["message"], int(f["fixable"]),
                        f.get("rel_path", ""), f.get("src", ""), f.get("tr") or ""])
        dest.write_text(buf.getvalue(), encoding="utf-8-sig", newline="")
    else:
        payload = {"generated_at": time.time(), "project": project.folder.name,
                   "target": project.meta("target", ""), "latest_run": latest,
                   "findings": findings}
        dest.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return dest


def export_tm_csv_file(tm, out_path):
    """Export a TranslationMemory to CSV {source, target, lang, approved, ...}."""
    dest = Path(out_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest = _unique(dest)
    tm.export_csv(dest)
    return dest
