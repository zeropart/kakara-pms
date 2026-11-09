"""Medex drug list: autocomplete ranking (port of the mockup's acSearch), form abbreviations,
and frequency/timing/days suggestion (clinic history first, then the dosage text)."""
from __future__ import annotations

import re
import threading
import time
from collections import Counter

from sqlalchemy import text

# ---------- mockup ports ----------

def form_abbr(f: str) -> str:
    x = (f or "").lower()
    if re.search(r"tablet", x): return "Tab."
    if re.search(r"capsule", x) and not re.search(r"inhal", x): return "Cap."
    if re.match(r"syrup", x): return "Syp."
    if re.search(r"powder for suspension|suspension", x) and not re.search(r"ophthalmic|nasal", x): return "Susp."
    if re.search(r"inhaler|inhalation", x): return "Inhaler"
    if re.search(r"ophthalmic solution|eye drops", x): return "Eye drops"
    if re.search(r"ophthalmic ointment", x): return "Eye oint."
    if re.search(r"ophthalmic", x): return "Eye"
    if re.search(r"drops", x): return "Drops"
    if re.search(r"injection|infusion", x): return "Inj."
    if re.search(r"ointment", x): return "Oint."
    if re.search(r"cream", x): return "Cream"
    if re.search(r"oral solution|solution", x): return "Soln."
    if re.search(r"powder", x): return "Powder"
    if re.search(r"suppository", x): return "Supp."
    if re.search(r"nasal", x): return "Nasal"
    if re.search(r"gel", x): return "Gel"
    if re.search(r"lotion", x): return "Lotion"
    if re.search(r"sachet", x): return "Sachet"
    return f or ""


def form_rank(f: str) -> int:
    x = (f or "").lower()
    if "tablet" in x: return 0
    if "capsule" in x: return 1
    if re.search(r"syrup|suspension|solution|drops", x): return 2
    if "inhal" in x: return 3
    if re.search(r"cream|ointment|gel", x): return 4
    return 5


def norm_q(q: str) -> str:
    return re.sub(r"^(tab|cap|syp|susp|inj|soln)\.?\s+", "", (q or "").lower()).strip()


def _num_key(s: str):
    # approximates localeCompare(..., {numeric:true})
    return [(0, int(t), "") if t.isdigit() else (1, 0, t.lower()) for t in re.findall(r"\d+|\D+", s or "")]


# ---------- in-memory search cache ----------

class DrugIndex:
    def __init__(self):
        self.rows: list[tuple] = []  # (id, brand, brand_lc, strength, form, generic_lc, generic, manufacturer, price)
        self.sig = None
        self.checked = 0.0
        self.lock = threading.Lock()

    def ensure(self, conn, force=False):
        if not force and time.monotonic() - self.checked < 30 and self.rows:
            return
        sig = tuple(conn.execute(text("SELECT count(*), coalesce(max(id),0) FROM drugs")).one())
        self.checked = time.monotonic()
        if sig == self.sig and not force:
            return
        with self.lock:
            rows = conn.execute(text(
                "SELECT id, brand, brand_lc, strength, form, generic, manufacturer, unit_price FROM drugs")).all()
            self.rows = [(r[0], r[1], r[2], r[3] or "", r[4] or "", (r[5] or "").lower(), r[5] or "", r[6] or "",
                          r[7] or "") for r in rows]
            self.sig = sig

    def search(self, q: str, limit: int = 10) -> list[dict]:
        q = norm_q(q)
        if len(q) < 2:
            return []
        starts, incl, gen = [], [], []
        sp = " " + q
        for r in self.rows:
            b = r[2]
            if b.startswith(q):
                starts.append(r); continue
            if q in b:
                if len(incl) < 40: incl.append(r)
                continue
            g = r[5]
            if len(gen) < 40 and (g.startswith(q) or sp in g):
                gen.append(r)
        key = lambda r: (len(r[1]), form_rank(r[4]), _num_key(r[3]))
        out = sorted(starts, key=key) + sorted(incl, key=key) + sorted(gen, key=key)
        return [{"id": r[0], "b": r[1], "s": r[3], "f": r[4], "g": r[6], "c": r[7], "p": r[8]} for r in out[:limit]]


INDEX = DrugIndex()

# ---------- dose suggestion ----------

_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
        "ten": 10, "twelve": 12, "fourteen": 14, "fifteen": 15, "twenty": 20, "thirty": 30}
_N = r"(\d+|" + "|".join(_NUM) + r")"

# (regex, freq, timing-override). SOS ranges are listed so that "every 4-6 hours" is not read as "every 6 hours".
_FREQ = [
    (r"every\s+4\s*(?:to|-|–)\s*6\s*h(?:ou)?rs?|4\s*(?:to|-|–)\s*6\s*hourly", "SOS", None),
    (r"as\s+needed|when\s+required|as\s+required|if\s+required|when\s+necessary", "SOS", None),
    (r"once\s+(?:a\s+)?daily|once\s+a\s+day|once\s+per\s+day|once\s+every\s+day", "1+0+0", None),
    (r"(?<![\d\-–])2\s*(?:x\s*|times\s+)(?:a\s+day|daily|per\s+day)|twice\s+(?:a\s+)?daily|twice\s+a\s+day|twice\s+per\s+day|every\s+12\s*h(?:ou)?rs?|12\s*hourly|two\s+times\s+(?:a\s+day|daily)", "1+0+1", None),
    (r"(?<![\d\-–])(?<![\d\-–]\s)(?<!to\s)3\s*(?:x\s*|times\s+)(?:a\s+day|daily|per\s+day)|three\s+times\s+(?:a\s+)?daily|three\s+times\s+(?:a|per)\s+day|thrice\s+daily|every\s+8\s*h(?:ou)?rs?|8\s*hourly", "1+1+1", None),
    (r"(?<![\d\-–])(?<![\d\-–]\s)(?<!to\s)4\s*(?:x\s*|times\s+)(?:a\s+day|daily|per\s+day)|four\s+times\s+(?:a\s+)?daily|four\s+times\s+(?:a|per)\s+day|every\s+6\s*h(?:ou)?rs?|6\s*hourly", "1+1+1+1", None),
    (r"at\s+bed\s*time|at\s+night", "0+0+1", "At bedtime"),
]
_TIMING = [
    (r"with\s+(?:meals?|food)|after\s+(?:meals?|food)", "After meal"),
    (r"before\s+(?:meals?|food)|empty\s+stomach", "Before meal"),
]
_DAYS = re.compile(r"for\s+(?:at\s+least\s+|up\s+to\s+)?" + _N + r"(?:\s*(?:to|-|–)\s*" + _N + r")?\s*(days?|weeks?)", re.I)
# a "Children"/"Pediatric" heading: the word at the start of the text, a line or a sentence, followed by ":" soon after
_CHILD = re.compile(r"(?:^|[\n.;]\s*)(?:for\s+)?(?:children|child|paediatric|pediatric|paediatrics|pediatrics)\b[^:.\n]{0,40}:", re.I)


def _first(patterns, s):
    best = None
    for pat, *val in patterns:
        m = re.search(pat, s, re.I)
        if m and (best is None or m.start() < best[0] or (m.start() == best[0] and m.end() > best[1])):
            best = (m.start(), m.end(), val)
    return best


def _n(tok: str) -> int:
    return int(tok) if tok.isdigit() else _NUM[tok.lower()]


_ADULT = re.compile(r"\badults?\b[^:.]{0,40}:", re.I)


def _adult_part(full: str) -> str:
    """Text up to the first Children/Pediatric heading. If that leaves nothing useful (text starts with the
    child dose), fall back to the section after an "Adult:" heading, up to the next child heading."""
    m = _CHILD.search(full)
    head = full[:m.start()] if m else full
    if _first(_FREQ, head) or not m:
        return head
    a = _ADULT.search(full)
    if not a:
        return head
    rest = full[a.start():]
    m2 = _CHILD.search(rest, 1)
    return rest[:m2.start()] if m2 else rest


def parse_dosage(text_: str) -> dict:
    """Return {'freq','timing','days'} parsed from the adult part of a Medex dosage text; '' where unknown."""
    s = _adult_part(re.sub(r"\s+", " ", text_ or ""))
    out = {"freq": "", "timing": "", "days": ""}
    f = _first(_FREQ, s)
    if f:
        out["freq"] = f[2][0]
        if f[2][1]:
            out["timing"] = f[2][1]
    if not out["timing"]:
        t = _first(_TIMING, s)
        if t:
            out["timing"] = t[2][0]
    d = _DAYS.search(s)
    if d:
        n = _n(d.group(1))
        out["days"] = str(n * 7 if d.group(3).lower().startswith("week") else n)
    return out


def clinic_history(conn, brand: str, strength: str) -> dict | None:
    rows = conn.execute(text(
        "SELECT r.freq, r.timing, r.days FROM rx_items r JOIN drugs d ON d.id = r.drug_id "
        "JOIN visits v ON v.id = r.visit_id WHERE d.brand = :b AND d.strength = :s "
        "AND v.status IN ('prescribed','printed')"), {"b": brand, "s": strength}).all()
    if len(rows) < 3:
        return None
    (freq, timing, days), _ = Counter((r[0] or "", r[1] or "", r[2] or "") for r in rows).most_common(1)[0]
    return {"freq": freq, "timing": timing, "days": days, "n": len(rows)}


def suggest(conn, drug_row) -> dict:
    h = clinic_history(conn, drug_row.brand, drug_row.strength)
    if h:
        return {"freq": h["freq"], "timing": h["timing"], "days": h["days"], "source": "clinic", "n": h["n"]}
    p = parse_dosage(drug_row.dosage_text or "")
    if any(p.values()):
        return {**p, "source": "medex"}
    return {"freq": "", "timing": "", "days": "", "source": ""}
