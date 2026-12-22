"""Persian typography and RTL analysis (standard library only).

Used by the QA engine, the Persian RTL Studio and the preview renderer. Rules are
deterministic and explainable; the UI shows every finding with a message and an index.
"""
import re

ZWNJ = "\u200c"
ZWNJ_NAME = "ZWNJ"
ARABIC_YEH = "\u064a"
PERSIAN_YEH = "\u06cc"
ARABIC_KAF = "\u0643"
PERSIAN_KAF = "\u06a9"
ARABIC_HEH = "\u0647"
ARABIC_TATWEEL = "\u0640"
ARABIC_COMMA = "\u060c"
PERSIAN_QUESTION = "\u061f"
PERSIAN_SEMICOLON = "\u061b"
ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩"
PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
ASCII_DIGITS = "0123456789"

_FA_LETTERS = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
_RTL = re.compile(r"[\u0590-\u08FF\uFB1D-\uFDFF\uFE70-\uFEFF]")
_LTR_LETTER = re.compile(r"[A-Za-z\u00C0-\u024F]")

ISSUES = {
    "arabic_yeh": ("warning", "Arabic Yeh (ي) used instead of Persian Yeh (ی)"),
    "arabic_kaf": ("warning", "Arabic Kaf (ك) used instead of Persian Kaf (ک)"),
    "arabic_digits": ("warning", "Arabic-Indic digits used instead of Persian digits"),
    "arabic_punctuation": ("info", "Arabic comma/question mark used instead of the Persian form"),
    "ascii_punctuation": ("info", "ASCII punctuation next to Persian text"),
    "zwnj_after_prefix": ("warning", "Prefix «می/نمی» written with a space; Persian uses ZWNJ (نیم‌فاصله)"),
    "zwnj_bad_place": ("warning", "ZWNJ at an invalid position (start/end or next to a space)"),
    "tatweel": ("info", "Arabic tatweel/kashida character found"),
    "digit_mix": ("info", "Latin and Persian digits are mixed in one string"),
    "bidi_mixed": ("info", "Mixed RTL/LTR text without bidi control characters"),
    "bidi_unbalanced": ("warning", "Unbalanced parentheses in mixed-direction text"),
    "double_space": ("info", "Repeated spaces"),
    "edge_space": ("info", "Leading or trailing whitespace"),
    "control_char": ("error", "Unexpected control character"),
    "latin_digits_in_fa": ("info", "Latin digits inside Persian text"),
}

_FIXABLE = {"arabic_yeh", "arabic_kaf", "arabic_digits", "arabic_punctuation", "tatweel",
            "zwnj_after_prefix", "double_space", "edge_space", "latin_digits_in_fa"}


def has_persian(text):
    return bool(text) and bool(_FA_LETTERS.search(text))


def persian_ratio(text):
    if not text:
        return 0.0
    rtl = len(_RTL.findall(text))
    letters = sum(1 for c in text if c.isalpha())
    return rtl / letters if letters else 0.0


def has_rtl(text):
    return bool(_RTL.search(text))


def has_ltr(text):
    return bool(_LTR_LETTER.search(text)) or bool(re.search(r"[0-9]", text or ""))


def to_persian_digits(text):
    return text.translate(str.maketrans(ASCII_DIGITS + ARABIC_DIGITS, PERSIAN_DIGITS + PERSIAN_DIGITS))


def to_latin_digits(text):
    return text.translate(str.maketrans(PERSIAN_DIGITS + ARABIC_DIGITS, ASCII_DIGITS + ASCII_DIGITS))


def normalize_persian(text):
    """Safe character-level normalization. Does not change ZWNJ or digits."""
    t = text.replace(ARABIC_YEH, PERSIAN_YEH).replace(ARABIC_KAF, PERSIAN_KAF)
    t = t.replace(ARABIC_TATWEEL, "")
    t = re.sub(r"(^|[^\w\u0600-\u06FF])نمی\s+", r"\1نمی" + ZWNJ, t)
    t = re.sub(r"(^|[^\w\u0600-\u06FF])می\s+", r"\1می" + ZWNJ, t)
    return t


def _is_rtl_char(c):
    return bool(_RTL.match(c))


def _runs(text):
    """Split into direction runs: R (Arabic/Hebrew), L (Latin letters/digits) or N (other)."""
    kinds = []
    for c in text:
        if _is_rtl_char(c):
            kinds.append("R")
        elif c.isalnum() or 0xE000 <= ord(c) <= 0xF8FF:
            kinds.append("L")
        else:
            kinds.append("N")
    runs, cur, ck = [], "", None
    for c, k in zip(text, kinds):
        if k != ck and cur:
            runs.append((ck, cur))
            cur = ""
        cur += c
        ck = k
    if cur:
        runs.append((ck, cur))
    return runs


def find_issues(text, target="fa"):
    """Return a list of {code, severity, message, index, fixable} for one string."""
    out = []
    if not isinstance(text, str) or not text:
        return out
    fa = has_persian(text) or target == "fa"

    def add(code, index, extra=None):
        sev, msg = ISSUES[code]
        item = {"code": code, "severity": sev, "message": msg + ((": " + extra) if extra else ""),
                "index": index, "fixable": code in _FIXABLE}
        out.append(item)

    if ARABIC_YEH in text:
        add("arabic_yeh", text.index(ARABIC_YEH))
    if ARABIC_KAF in text:
        add("arabic_kaf", text.index(ARABIC_KAF))
    if any(c in text for c in ARABIC_DIGITS):
        add("arabic_digits", min(text.index(c) for c in text if c in ARABIC_DIGITS))
    if ARABIC_TATWEEL in text:
        add("tatweel", text.index(ARABIC_TATWEEL))
    if fa:
        for pref in ("نمی", "می"):
            m = re.search(r"(^|[^\w\u0600-\u06FF])%s\s+([\u0600-\u06FF])" % pref, text)
            if m:
                add("zwnj_after_prefix", m.start(), m.group(0).strip())
        if (text.startswith(ZWNJ) or text.endswith(ZWNJ) or (" " + ZWNJ) in text or (ZWNJ + " ") in text
                or (ZWNJ + ZWNJ) in text):
            add("zwnj_bad_place", max(0, text.find(ZWNJ)))
        m = re.search(r"[\u0600-\u06FF][,;?]", text)
        if m:
            add("ascii_punctuation", m.start(), m.group(0))
        if re.search(r"[0-9]", text) and re.search(r"[۰-۹]", text):
            add("digit_mix", 0)
        elif re.search(r"[0-9]", text) and _FA_LETTERS.search(text):
            add("latin_digits_in_fa", text.index(next(c for c in text if c.isdigit())))
        if re.search(r"[\u0600-\u06FF][\u060c\u061f]", text):
            add("arabic_punctuation", 0)
    if has_rtl(text) and has_ltr(text):
        if not any(c in text for c in ("\u200e", "\u200f", "\u2066", "\u2067", "\u2068", "\u2069")):
            add("bidi_mixed", 0)
        if text.count("(") != text.count(")") or text.count("«") != text.count("»"):
            add("bidi_unbalanced", 0)
    if re.search(r"[ \t]{2,}", text):
        add("double_space", re.search(r"[ \t]{2,}", text).start())
    if text != text.strip() and not text.strip() == "":
        add("edge_space", 0)
    for i, c in enumerate(text):
        if ord(c) < 32 and c not in "\n\r\t":
            add("control_char", i, "U+%04X" % ord(c))
            break
    return out


def autofix(text, codes=None, to_persian_digits_opt=True):
    """Apply safe fixes for the given codes (or all fixable ones). Returns (new_text, applied)."""
    applied = []
    want = set(codes) if codes else set(_FIXABLE)
    t = text
    if "edge_space" in want and t.strip():
        t = t.strip(); applied.append("edge_space")
    if "double_space" in want:
        n = re.sub(r"[ \t]{2,}", " ", t)
        if n != t:
            t = n; applied.append("double_space")
    if "arabic_yeh" in want and ARABIC_YEH in t:
        t = t.replace(ARABIC_YEH, PERSIAN_YEH); applied.append("arabic_yeh")
    if "arabic_kaf" in want and ARABIC_KAF in t:
        t = t.replace(ARABIC_KAF, PERSIAN_KAF); applied.append("arabic_kaf")
    if "tatweel" in want and ARABIC_TATWEEL in t:
        t = t.replace(ARABIC_TATWEEL, ""); applied.append("tatweel")
    if "arabic_digits" in want and any(c in t for c in ARABIC_DIGITS):
        t = t.translate(str.maketrans(ARABIC_DIGITS, PERSIAN_DIGITS)); applied.append("arabic_digits")
    if "zwnj_after_prefix" in want:
        n = re.sub(r"(^|[^\w\u0600-\u06FF])(نمی|می)\s+(?=[\u0600-\u06FF])", r"\1\2" + ZWNJ, t)
        if n != t:
            t = n; applied.append("zwnj_after_prefix")
    if "latin_digits_in_fa" in want and to_persian_digits_opt and has_persian(t):
        n = re.sub(r"[0-9]", lambda m: PERSIAN_DIGITS[int(m.group(0))], t)
        if n != t:
            t = n; applied.append("latin_digits_in_fa")
    return t, applied


def report(text, target="fa"):
    """Structured analysis used by the Persian RTL Studio."""
    issues = find_issues(text, target)
    fixed, applied = autofix(text)
    counts = {}
    for i in issues:
        counts[i["severity"]] = counts.get(i["severity"], 0) + 1
    return {
        "text": text, "persian": has_persian(text), "rtl": has_rtl(text), "ltr": has_ltr(text),
        "persian_ratio": round(persian_ratio(text), 3),
        "runs": [{"dir": k, "text": s} for k, s in _runs(text)],
        "issues": issues, "counts": counts, "normalized": fixed,
        "fixes_applied": applied,
        "digits_persian": to_persian_digits(text),
    }
