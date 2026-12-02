import re
from datetime import datetime
from typing import Optional

from . import retrieval
from .engine import MemoryEngine
from .models import Memory, Status

TECH = "python|node|nodejs|java|postgres|postgresql|mysql|ubuntu|django|numpy|react"
CONTEXTS = {"production": "production", "prod": "production", "staging": "staging",
            "dev": "dev", "development": "dev", "test": "test"}


def _parse_iso(text: str) -> Optional[datetime]:
    try:
        return datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        return None


def parse_statement(text, valid_from, source="user", reliability=0.8, known_subjects=()):
    """Turn a sentence into a Memory. Returns None if the sentence is not understood."""
    s = text.strip().rstrip(".!")
    context = "global"

    m = re.search(r"\s+(?:in|on)\s+(production|prod|staging|dev|development|test)\b", s, re.I)
    if m:
        context = CONTEXTS[m.group(1).lower()]
        s = (s[:m.start()] + s[m.end():]).strip()

    d = re.search(r"\s+(?:on|since|from)\s+(\d{4}-\d{2}-\d{2})\b", s)
    if d and _parse_iso(d.group(1)):
        valid_from = _parse_iso(d.group(1))
        s = (s[:d.start()] + s[d.end():]).strip()

    patterns = [
        rf"^(?P<subject>.+?)\s+(?:has\s+|have\s+)?(?:migrated|upgraded|moved|switched|updated)\s+to\s+(?P<tech>{TECH})\s*(?P<value>[\w.\-]+)$",
        rf"^(?P<subject>.+?)\s+(?:now\s+)?(?:uses|runs|is running|is on|is using)\s+(?P<tech>{TECH})\s*(?P<value>[\w.\-]+)$",
    ]
    subject = attribute = value = None
    for p in patterns:
        mt = re.match(p, s, re.I)
        if mt:
            subject = mt.group("subject")
            attribute = mt.group("tech").lower() + "_version"
            value = mt.group("value")
            break

    if subject is None:
        mt = re.match(r"^(?P<subject>.+?)'s\s+(?P<attr>[\w ]+?)\s+is\s+(?P<value>.+)$", s, re.I)
        if mt:
            subject = mt.group("subject")
            attribute = re.sub(r"\s+", "_", mt.group("attr").strip().lower())
            value = mt.group("value").strip()

    if subject is None:
        return None

    subject = subject.strip()
    for k in known_subjects:
        if k.lower() == subject.lower():
            subject = k
            break

    return Memory(subject=subject, attribute=attribute, value=value, valid_from=valid_from,
                  source=source, source_reliability=reliability, context=context)


def _fmt(m: Memory) -> str:
    stale = ", STALE" if m.stale else ""
    return (f"{m.value} ({m.status.value}, context: {m.context}, "
            f"sources: {', '.join(m.sources) or m.source}, confidence {m.confidence:.2f}{stale})")


def answer_question(engine: MemoryEngine, question: str) -> str:
    q = question.strip().rstrip("?").lower()
    mems = list(engine.memories.values())
    if not mems:
        return "Memory is empty."

    if "stale" in q:
        stale = retrieval.stale_memories(engine)
        if not stale:
            return "No memories are stale."
        return "Stale memories that need re-verification:\n" + "\n".join(
            f"- {m.subject} {m.attribute} = {m.value}" for m in stale)

    if any(w in q for w in ("disput", "conflict", "contradict", "reject")):
        items = [m for m in mems if m.status in (Status.DISPUTED, Status.REJECTED)]
        if not items:
            return "No disputed or rejected memories."
        lines = []
        for m in items:
            other = ", ".join(engine.memories[i].value for i in m.contradicts if i in engine.memories)
            lines.append(f"- {m.subject} {m.attribute} = {m.value} ({m.status.value}, "
                         f"source: {m.source}) conflicts with: {other or 'n/a'}")
        return "Conflicts:\n" + "\n".join(lines)

    subjects = sorted({m.subject for m in mems})
    found = [s for s in subjects if s.lower() in q]
    if found:
        subject = found[0]
    elif len(subjects) == 1:
        subject = subjects[0]
    else:
        return "Which subject do you mean? Known subjects: " + ", ".join(subjects)

    attrs = sorted({m.attribute for m in mems if m.subject == subject})

    def score(a):
        return sum(1 for t in a.split("_") if t in q)

    best = max(attrs, key=score)
    targets = [best] if score(best) > 0 else attrs

    names = set(CONTEXTS) | {m.context.lower() for m in mems}
    ctx = None
    for n in sorted(names, key=len, reverse=True):
        if n != "global" and re.search(rf"\b{re.escape(n)}\b", q):
            ctx = CONTEXTS.get(n, n)
            break

    label = subject + (f" in {ctx}" if ctx else "")
    d = re.search(r"\d{4}-\d{2}-\d{2}", q)
    when = _parse_iso(d.group(0)) if d else None
    wants_history = any(w in q for w in ("history", "used to", "previous", "before", "past"))

    out = []
    for a in targets:
        if when:
            res = retrieval.as_of(engine, subject, a, when, ctx)
            head = f"On {d.group(0)}, {a} of {label} was:"
        elif wants_history:
            res = retrieval.history(engine, subject, a)
            head = f"History of {a} for {subject}:"
        else:
            res = retrieval.current(engine, subject, a, ctx)
            head = f"Currently, {a} of {label} is:"
        body = "\n".join(f"- {_fmt(m)}" for m in res) or "- nothing recorded"
        out.append(head + "\n" + body)
    return "\n\n".join(out)
