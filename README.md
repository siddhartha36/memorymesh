# MemoryMesh: Conflict-Aware Long-Term AI Memory

SNH'26 submission for problem statement SNH-AI-03.

AI agents store facts, but facts become outdated, contradictory, duplicated or context-dependent. MemoryMesh decides whether each new piece of information should replace, merge with, coexist with, or be rejected against existing memory, and it explains every decision.

## Features

- Memory graph: each fact stores subject, attribute, value, validity window, source, source reliability, confidence, context and dependencies.
- Contradiction engine: decisions are ADD, MERGE, COEXIST, REPLACE, REJECT or DISPUTE, each with a readable reason.
- Temporal reasoning: replaced facts become historical (with a valid_to date) instead of being deleted. A time-travel slider shows what was true on any date.
- Provenance and confidence: confidence starts from source reliability, and duplicate reports raise it.
- Dependency propagation: when a fact is replaced, everything built on it is flagged stale.
- Context-aware retrieval: production and staging can hold different values for the same fact.

## How to run

1. python -m venv venv
2. venv\Scripts\activate (Mac/Linux: source venv/bin/activate)
3. pip install -r requirements.txt
4. python -m pytest -q (runs 8 tests)
5. python -m demo.scenario (command-line demo with conflicting facts)
6. streamlit run app.py (interactive UI)

## Project structure

- memorymesh/models.py: data model
- memorymesh/engine.py: decision engine and dependency propagation
- memorymesh/retrieval.py: current, time-travel, history and stale queries
- demo/scenario.py: scripted conflicting-facts demo
- app.py: Streamlit UI
- tests/: unit tests

## Tech stack

Python, Pydantic, Streamlit (Graphviz rendering), pytest.
