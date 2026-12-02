from datetime import date, datetime, time

import streamlit as st

from memorymesh import retrieval
from memorymesh.engine import MemoryEngine
from memorymesh.models import Memory, Status
from memorymesh.nlp import answer_question, parse_statement

st.set_page_config(page_title="MemoryMesh", layout="wide")

COLORS = {"current": "#2e7d32", "historical": "#757575",
          "disputed": "#f9a825", "rejected": "#c62828"}


def ingest_logged(engine, log, memory, title=""):
    result = engine.ingest(memory)
    log.append({
        "step": len(log) + 1,
        "title": title or "Manual entry",
        "incoming": f"{memory.subject} / {memory.attribute} = {memory.value}",
        "source": f"{memory.source} ({memory.source_reliability})",
        "context": memory.context,
        "decision": result.decision.value.upper(),
        "reason": result.reason,
    })
    return result


def load_demo():
    e, log = MemoryEngine(), []

    def add(title, **kw):
        m = Memory(**kw)
        ingest_logged(e, log, m, title)
        return m

    py = add("First fact", subject="Server A", attribute="python_version", value="3.10",
             valid_from=datetime(2024, 1, 1), source="infra-docs", source_reliability=0.9)
    npy = add("Depends on Python", subject="Server A", attribute="numpy_version", value="1.26",
              valid_from=datetime(2024, 1, 1), source="infra-docs", source_reliability=0.9,
              depends_on=[py.id])
    add("Depends on numpy", subject="Server A", attribute="nightly_job", value="enabled",
        valid_from=datetime(2024, 1, 1), source="infra-docs", source_reliability=0.9,
        depends_on=[npy.id])
    add("Duplicate, weaker source", subject="Server A", attribute="python_version", value="3.10",
        valid_from=datetime(2024, 3, 1), source="team-wiki", source_reliability=0.6)
    add("Different context", subject="Server A", attribute="python_version", value="3.12",
        valid_from=datetime(2024, 9, 1), source="staging-notes", source_reliability=0.8,
        context="staging")
    add("Reliable migration", subject="Server A", attribute="python_version", value="3.12",
        valid_from=datetime(2025, 6, 1), source="ops-team", source_reliability=0.95)
    add("Old unreliable blog", subject="Server A", attribute="python_version", value="3.8",
        valid_from=datetime(2023, 1, 1), source="old-blog", source_reliability=0.3)
    add("Newer unreliable rumor", subject="Server A", attribute="python_version", value="3.13",
        valid_from=datetime(2025, 9, 1), source="chat-rumor", source_reliability=0.4)
    return e, log


def build_dot(e, when):
    out = ['digraph G { rankdir=LR; bgcolor="transparent"; '
           'node [shape=box, style="rounded,filled", fontname="Helvetica"];']
    for m in e.memories.values():
        if m.valid_from > when:
            continue
        if m.status in (Status.DISPUTED, Status.REJECTED):
            fill, font = COLORS[m.status.value], "white"
        else:
            valid_now = m.valid_to is None or when < m.valid_to
            fill = COLORS[m.status.value] if valid_now else "#e0e0e0"
            font = "white" if valid_now else "#777777"
            if m.status == Status.HISTORICAL and valid_now:
                fill = "#2e7d32"
        label = (f"{m.subject}\\n{m.attribute} = {m.value}\\n"
                 f"{m.status.value} | ctx: {m.context}\\nconf {m.confidence:.2f}")
        extra = ', penwidth=4, color="#d32f2f"' if m.stale else ""
        out.append(f'"{m.id}" [label="{label}", fillcolor="{fill}", fontcolor="{font}"{extra}];')
    for m in e.memories.values():
        if m.valid_from > when:
            continue
        for other in m.contradicts:
            if other in e.memories and m.status in (Status.DISPUTED, Status.REJECTED):
                out.append(f'"{m.id}" -> "{other}" [label="contradicts", color="#f9a825", style=bold, fontcolor="#f9a825"];')
        for dep in m.depends_on:
            if dep in e.memories:
                out.append(f'"{dep}" -> "{m.id}" [label="supports", style=dashed];')
        if m.status == Status.HISTORICAL and m.valid_to:
            for n in e.memories.values():
                if (n.status == Status.CURRENT and n.subject == m.subject
                        and n.attribute == m.attribute and n.context == m.context
                        and n.valid_from == m.valid_to and n.valid_from <= when):
                    out.append(f'"{m.id}" -> "{n.id}" [label="replaced by", color="#d32f2f"];')
    out.append("}")
    return "\n".join(out)


def rows(memories):
    return [{
        "subject": m.subject, "attribute": m.attribute, "value": m.value,
        "status": m.status.value, "stale": m.stale, "context": m.context,
        "valid_from": m.valid_from.date(),
        "valid_to": m.valid_to.date() if m.valid_to else "",
        "sources": ", ".join(m.sources), "reliability": m.source_reliability, "conflicts_with": ", ".join(m.contradicts),
        "confidence": round(m.confidence, 2),
    } for m in memories]


if "engine" not in st.session_state:
    st.session_state.engine, st.session_state.log = load_demo()

engine = st.session_state.engine
log = st.session_state.log

st.title("MemoryMesh: Conflict-Aware Long-Term AI Memory")
st.caption("Every new fact is replaced, merged, coexisted, rejected or disputed, with a reason.")

# ---------------- Sidebar ----------------
with st.sidebar:
    st.header("Ingest a new fact")
    with st.form("ingest"):
        subject = st.text_input("Subject", "Server A")
        attribute = st.text_input("Attribute", "python_version")
        value = st.text_input("Value", "3.14")
        valid_from = st.date_input("Valid from", date(2026, 6, 1))
        source = st.text_input("Source", "manual")
        reliability = st.slider("Source reliability", 0.0, 1.0, 0.8, 0.05)
        context = st.text_input("Context", "global")
        deps = st.multiselect(
            "Depends on", list(engine.memories.keys()),
            format_func=lambda i: f"{engine.memories[i].attribute} = {engine.memories[i].value} ({i})")
        go = st.form_submit_button("Ingest")
    if go:
        m = Memory(subject=subject, attribute=attribute, value=value,
                   valid_from=datetime.combine(valid_from, time.min),
                   source=source, source_reliability=reliability,
                   context=context, depends_on=deps)
        r = ingest_logged(engine, log, m, "Live entry")
        st.success(f"{r.decision.value.upper()}: {r.reason}")
    if st.button("Reset to demo data"):
        st.session_state.engine, st.session_state.log = load_demo()
        st.rerun()

# ---------------- Time travel ----------------
when_date = st.slider("Time travel: show memory as of", min_value=date(2023, 1, 1),
                      max_value=date(2026, 12, 31), value=date(2026, 12, 2))
when = datetime.combine(when_date, time.min)

tab1, tab2, tab3, tab4, tab5 = st.tabs(["Memory graph", "Query", "Decision log", "Stale memories", "Chat"])

with tab1:
    st.graphviz_chart(build_dot(engine, when), width="stretch")
    st.caption("Green = valid at the chosen date. Grey = no longer valid then. Amber = disputed. "
               "Red = rejected. Red outline = stale (depends on a replaced fact). Orange arrow = contradicts.")

with tab2:
    subjects = sorted({m.subject for m in engine.memories.values()})
    attrs = sorted({m.attribute for m in engine.memories.values()})
    c1, c2, c3 = st.columns(3)
    q_sub = c1.selectbox("Subject", subjects)
    q_attr = c2.selectbox("Attribute", attrs)
    q_ctx = c3.selectbox("Context", ["(any)"] + sorted({m.context for m in engine.memories.values()}))
    ctx = None if q_ctx == "(any)" else q_ctx
    st.subheader(f"True on {when_date}")
    found = retrieval.as_of(engine, q_sub, q_attr, when, ctx)
    st.dataframe(rows(found) if found else [{"result": "nothing recorded"}], width="stretch")
    st.subheader("Currently valid")
    st.dataframe(rows(retrieval.current(engine, q_sub, q_attr, ctx)), width="stretch")
    st.subheader("Full history")
    st.dataframe(rows(retrieval.history(engine, q_sub, q_attr)), width="stretch")

with tab3:
    st.dataframe(log, width="stretch")

with tab4:
    stale = retrieval.stale_memories(engine)
    if stale:
        st.warning("These memories depend on a fact that was replaced and need re-verification.")
        st.dataframe(rows(stale), width="stretch")
    else:
        st.success("No stale memories.")



with tab5:
    st.subheader("Tell the memory something")
    if st.session_state.get("nl_msg"):
        st.success(st.session_state.pop("nl_msg"))
    c1, c2, c3 = st.columns([3, 1, 1])
    sentence = c1.text_input("Statement", "Server A migrated to Python 3.13", key="nl_statement")
    nl_src = c2.text_input("Source", "chat", key="nl_source")
    nl_rel = c3.slider("Reliability", 0.0, 1.0, 0.95, 0.05, key="nl_rel")
    nl_date = st.date_input("Effective date (a sentence can override it with 'on YYYY-MM-DD')",
                            date(2026, 12, 2), key="nl_date")
    if st.button("Remember this"):
        known = sorted({m.subject for m in engine.memories.values()})
        mem = parse_statement(sentence, datetime.combine(nl_date, time.min), nl_src, nl_rel, known)
        if mem is None:
            st.error("I could not understand that. Try: 'Server A migrated to Python 3.12', "
                     "'Server A now uses Node 20 in staging', or \"Server A's owner is Priya\".")
        else:
            r = ingest_logged(engine, log, mem, "Text entry")
            st.session_state["nl_msg"] = f"{r.decision.value.upper()}: {r.reason}"
            st.rerun()
    st.divider()
    st.subheader("Ask the memory")
    question = st.text_input("Question", "What Python version does Server A run?", key="nl_question")
    if st.button("Ask"):
        st.markdown(answer_question(engine, question))


with tab3:
    st.divider()
    st.subheader("Review queue: disputed facts")
    if st.session_state.get("review_msg"):
        st.success(st.session_state.pop("review_msg"))
    disputed = [m for m in engine.memories.values() if m.status == Status.DISPUTED]
    if not disputed:
        st.info("No disputed facts waiting for review.")
    for m in disputed:
        rivals = [engine.memories[i] for i in m.contradicts if i in engine.memories]
        rival_txt = ", ".join(f"{r.value} (source: {r.source}, reliability {r.source_reliability})"
                              for r in rivals) or "n/a"
        st.write(f"**{m.subject} / {m.attribute} = {m.value}** "
                 f"(source: {m.source}, reliability {m.source_reliability}) "
                 f"conflicts with the current value: {rival_txt}")
        b1, b2, _ = st.columns([1, 1, 5])
        for label, accept, key in (("Accept", True, "acc_"), ("Reject", False, "rej_")):
            if (b1 if accept else b2).button(label, key=key + m.id):
                r = engine.resolve(m.id, accept)
                log.append({
                    "step": len(log) + 1, "title": "Manual review",
                    "incoming": f"{m.subject} / {m.attribute} = {m.value}",
                    "source": f"{m.source} ({m.source_reliability})", "context": m.context,
                    "decision": "ACCEPTED" if accept else "REJECTED", "reason": r.reason,
                })
                st.session_state["review_msg"] = r.reason
                st.rerun()
