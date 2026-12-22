"""Deterministic QA engine.

Every rule is explainable from the source/target pair alone (no model involved). Findings
are classified critical / error / warning / info. Model-based review lives elsewhere and is
labelled as advisory.
"""
import re
from collections import Counter

from . import persian
from .protect import protect

SEVERITIES = ("critical", "error", "warning", "info")
SEVERITY_RANK = {s: i for i, s in enumerate(SEVERITIES)}

_TAG_RE = re.compile(r"^(?:</?[A-Za-z][^<>\n]*>|\[/?[a-z][a-z0-9]{0,15}(?:[= ][^\[\]\n]*)?\])$")
_NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)?")
_TAG_PAIR = re.compile(r"^<\s*(/?)\s*([A-Za-z][\w:-]*)|^\[\s*(/?)\s*([a-z][a-z0-9]{0,15})")


def _tags(codes):
    out = []
    for c in codes:
        m = _TAG_PAIR.match(c)
        if m:
            closing = bool(m.group(1) or m.group(3))
            name = (m.group(2) or m.group(4) or "").lower()
            out.append((closing, name))
    return out


def _balanced(tags):
    stack = []
    for closing, name in tags:
        if not closing:
            stack.append(name)
        else:
            if not stack or stack[-1] != name:
                return False
            stack.pop()
    return not stack


def _finding(line_id, code, severity, message, **extra):
    d = {"line_id": line_id, "code": code, "severity": severity, "message": message}
    d.update(extra)
    return d


def analyze_line(row, glossary=None, target="fa", check_persian=True):
    """row: {id, src, tr, status}. Returns a list of findings for this line."""
    out = []
    lid = row.get("id")
    src = row.get("src") or ""
    tr = row.get("tr")
    status = row.get("status") or ""
    if not isinstance(tr, str) or not tr.strip():
        if status in ("skip",):
            return out
        out.append(_finding(lid, "empty", "error", "Translation is empty", fixable=False))
        return out
    src_masked, src_codes = protect(src)
    tr_masked, tr_codes = protect(tr)

    # ---- placeholders / codes
    sc, tc = Counter(src_codes), Counter(tr_codes)
    missing = sc - tc
    extra = tc - sc
    non_nl_missing = [c for c in missing.elements() if c.strip() not in ("\n", "\r\n", "\r", "\t")]
    non_nl_extra = [c for c in extra.elements() if c.strip() not in ("\n", "\r\n", "\r", "\t")]
    if non_nl_missing:
        out.append(_finding(lid, "placeholder_missing", "critical",
                            "Missing placeholder(s): %s" % ", ".join(sorted(set(non_nl_missing))),
                            data=sorted(set(non_nl_missing)), fixable=False))
    if non_nl_extra:
        out.append(_finding(lid, "placeholder_extra", "critical",
                            "Extra placeholder(s) not in the source: %s" % ", ".join(sorted(set(non_nl_extra))),
                            data=sorted(set(non_nl_extra)), fixable=False))
    if not non_nl_missing and not non_nl_extra and src_codes != tr_codes and sorted(src_codes) == sorted(tr_codes):
        out.append(_finding(lid, "placeholder_order", "warning",
                            "Placeholder order differs from the source", fixable=False))

    # ---- newlines and escapes
    s_nl = sum(c.count("\n") + c.count("\\n") for c in src_codes)
    t_nl = sum(c.count("\n") + c.count("\\n") for c in tr_codes)
    if s_nl != t_nl:
        out.append(_finding(lid, "newline_changed", "warning",
                            "Line breaks changed (source %d, translation %d)" % (s_nl, t_nl), fixable=False))
    if re.search(r"(?<!\\)(?:\\\\)*\\$", tr.rstrip()):
        out.append(_finding(lid, "escape_broken", "warning", "Translation ends with a dangling backslash"))

    # ---- markup
    s_tags, t_tags = _tags(src_codes), _tags(tr_codes)
    if not _balanced(t_tags):
        out.append(_finding(lid, "markup_broken", "error", "Markup tags are not balanced", fixable=False))
    elif s_tags and len(s_tags) != len(t_tags):
        out.append(_finding(lid, "markup_changed", "warning", "Number of markup tags differs from the source"))

    # ---- numbers (masked text: numbers inside placeholders are already excluded)
    s_nums, t_nums = Counter(_NUMBER_RE.findall(persian.to_latin_digits(src_masked))), \
        Counter(_NUMBER_RE.findall(persian.to_latin_digits(tr_masked)))
    if s_nums != t_nums:
        out.append(_finding(lid, "numbers_changed", "warning",
                            "Numbers differ: source %s, translation %s" % (sorted(s_nums.elements()), sorted(t_nums.elements())),
                            fixable=False))

    # ---- untranslated / length
    if src.strip() and tr.strip() == src.strip() and any(c.isalpha() for c in src_masked):
        out.append(_finding(lid, "untranslated", "warning", "Translation is identical to the source"))
    slen = len(src_masked.strip())
    tlen = len(tr_masked.strip())
    if slen >= 8:
        ratio = tlen / max(1, slen)
        if ratio > 3.5 and tlen > 60:
            out.append(_finding(lid, "length_long", "warning",
                                "Translation is %.1fx longer than the source; UI text may overflow" % ratio))
        elif ratio < 0.2 and slen > 25:
            out.append(_finding(lid, "length_short", "warning",
                                "Translation is much shorter than the source (%.0f%%)" % (ratio * 100)))

    # ---- characters
    if "\ufffd" in tr:
        out.append(_finding(lid, "invalid_unicode", "error", "Replacement character U+FFFD found"))
    for ch in tr:
        if ord(ch) < 32 and ch not in "\n\r\t":
            out.append(_finding(lid, "control_char", "error", "Unexpected control character U+%04X" % ord(ch)))
            break
    try:
        tr.encode("utf-8")
    except UnicodeEncodeError:
        out.append(_finding(lid, "invalid_unicode", "error", "Text contains invalid Unicode surrogates"))

    # ---- glossary
    if glossary:
        for g in glossary:
            term, gtr, kind = g.get("term"), g.get("tr") or "", g.get("kind", "preferred")
            if not term or not gtr:
                continue
            cs = g.get("case_sensitive", True)
            hay_src = src if cs else src.lower()
            needle = term if cs else term.lower()
            if kind == "forbidden":
                if gtr in tr and (cs or gtr.lower() in tr.lower()):
                    out.append(_finding(lid, "glossary_forbidden", "error",
                                        "Forbidden translation «%s» for «%s»" % (gtr, term), fixable=False))
            elif needle in hay_src and src.strip() != term.strip():
                if gtr not in tr and (cs or gtr.lower() not in tr.lower()):
                    out.append(_finding(lid, "glossary_missing", "warning",
                                        "Glossary term «%s» should be translated as «%s»" % (term, gtr),
                                        fixable=False))

    # ---- Persian typography
    if check_persian and (target in ("fa", "ar", "ur") or persian.has_persian(tr)):
        for issue in persian.find_issues(tr, "fa"):
            if issue["code"] in ("edge_space", "control_char"):
                continue  # already covered above
            out.append(_finding(lid, "fa_" + issue["code"], issue["severity"], issue["message"],
                                index=issue["index"], fixable=issue["fixable"]))
    return out


def analyze_lines(rows, glossary=None, target="fa", check_persian=True):
    """Run all deterministic rules over a list of rows. Returns a report dict."""
    findings, seen_src = [], {}
    glossary = glossary or []
    for r in rows:
        findings.extend(analyze_line(r, glossary, target, check_persian))
        src, tr = (r.get("src") or "").strip(), r.get("tr")
        if src and isinstance(tr, str) and tr.strip():
            seen_src.setdefault(src, set()).add(tr.strip())
    for src, trs in seen_src.items():
        if len(trs) > 1:
            ids = [r["id"] for r in rows if (r.get("src") or "").strip() == src]
            findings.append({"line_id": None, "code": "duplicate_conflict", "severity": "warning",
                             "message": "Same source text has %d different translations" % len(trs),
                             "data": {"source": src[:120], "line_ids": ids}, "fixable": False})
    summary = {s: 0 for s in SEVERITIES}
    by_code, by_line = Counter(), {}
    for f in findings:
        summary[f["severity"]] = summary.get(f["severity"], 0) + 1
        by_code[f["code"]] += 1
        if f["line_id"] is not None:
            by_line.setdefault(f["line_id"], []).append(f)
    return {"findings": findings, "summary": summary, "by_code": dict(by_code), "by_line": by_line,
            "total": len(findings)}


def fix_preview(rows, findings=None, target="fa"):
    """Compute safe automatic fixes per line (Persian characters, spacing). Nothing is applied."""
    rows_by_id = {r["id"]: r for r in rows}
    ids = {f["line_id"] for f in (findings or []) if f.get("fixable") and f.get("line_id") is not None}
    out = []
    for lid in sorted(ids):
        row = rows_by_id.get(lid)
        if not row or not isinstance(row.get("tr"), str):
            continue
        before = row["tr"]
        codes = [f["code"][3:] for f in (findings or []) if f.get("line_id") == lid and f.get("fixable")
                 and f["code"].startswith("fa_")]
        after, applied = persian.autofix(before, set(codes) if codes else None)
        if after != before:
            out.append({"line_id": lid, "before": before, "after": after, "applied": applied})
    return out


def summarize(report, limit=200):
    """Serialize a QA report for JSON export / UI (line ids stay JSON friendly)."""
    return {
        "target": report.get("target", ""),
        "total": report["total"], "summary": report["summary"], "by_code": report["by_code"],
        "findings": report["findings"][:limit],
        "truncated": report["total"] > limit,
    }
