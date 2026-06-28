# Agentic AI System for Multi-Step Tasks

This repository implements a small agentic task system without black-box agent frameworks. It accepts a complex request, plans ordered steps, dispatches specialized agents, streams partial output, retries failed work, and falls back when a recoverable agent fails.

## Quick Start

Install the project in editable mode:

```powershell
python -m pip install -e .
```

```powershell
python -m agentic_system.cli --task "Research async queues and retry strategies, compare the risks, and write a concise implementation plan."
```

Run the success demo:

```powershell
python -m agentic_system.cli --demo success
```

Run the failure demo:

```powershell
python -m agentic_system.cli --demo failure
```

Run tests:

```powershell
python -m pytest
```

## What It Demonstrates

- Complex input is decomposed into discrete `TaskStep` records.
- Retriever, Analyzer, Writer, and Validator agents are implemented as separate classes.
- The pipeline is async and streams events as each agent works.
- Manual batching identifies ready dependency-free steps and runs them concurrently.
- Failure handling includes retry events, fallback output, and dependency-aware continuation.
- No LangChain, CrewAI, AutoGen, or other black-box agent orchestration framework is used.

## Repository Structure

```text
src/agentic_system/
  agents.py      # Specialized agents and simulated failure behavior
  cli.py         # Streaming command-line interface
  models.py      # Shared dataclasses and event types
  pipeline.py    # Manual batching, retries, fallback, and event streaming
  planner.py     # Heuristic task decomposition
docs/
  system_design.md
  postmortem.md
  video_walkthrough.md
tests/
  test_pipeline.py
```
