# Post-Mortem

## Scaling Issue

The current scheduler keeps all step results and streamed events in memory. That is acceptable for a small demonstration, but large tasks with many retrieval branches or large intermediate artifacts would create memory pressure and make replay/debugging harder. A production version should persist step outputs and event logs to durable storage, then pass references between agents instead of embedding full text in memory.

## Design Change in Hindsight

I would separate the planner into two layers: a deterministic parser for obvious structure and a pluggable planning policy for domain-specific decomposition. The current heuristic planner is transparent and easy to test, but it is limited when the input has nested goals, conditional requirements, or implicit dependencies.

## Trade-Off 1: Heuristic Planner vs LLM Planner

I used a heuristic planner to keep the control flow inspectable and deterministic. This avoids hiding decomposition behind an LLM call and makes the tests stable. The trade-off is weaker natural-language coverage. A production system could add an LLM planner, but it should emit a typed plan that is validated before execution.

## Trade-Off 2: Fallback Continuation vs Strict Abort

Retriever steps are recoverable and continue with request-derived fallback content. This demonstrates graceful degradation and lets the rest of the pipeline run. The trade-off is that downstream output may be less complete. Analyzer and writer steps are marked non-recoverable because continuing without synthesis or final writing would create misleading output.
