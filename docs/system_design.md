# System Design

## Objective

The system accepts a complex task, decomposes it into ordered work, assigns each step to a specialized agent, streams partial progress, and handles recoverable failures without using a black-box orchestration framework.

## Architecture

```mermaid
flowchart TD
    A["CLI input"] --> B["Planner"]
    B --> C["TaskStep graph"]
    C --> D["Manual batch scheduler"]
    D --> E["Retriever agents"]
    D --> F["Analyzer agent"]
    D --> G["Writer agent"]
    D --> H["Validator agent"]
    E --> I["ExecutionState"]
    F --> I
    G --> I
    H --> I
    I --> J["Streaming events"]
    J --> K["CLI output"]
```

## Data Flow

1. The CLI receives a user request and builds a `PipelineConfig`.
2. `Planner.create_plan` converts the request into `TaskStep` objects.
3. `AgentPipeline.run` stores steps and results in `ExecutionState`.
4. `_next_ready_batch` manually selects pending steps whose dependencies are complete.
5. Each step is executed with `asyncio.create_task`.
6. Agents yield `STEP_TOKEN` events while they work, then return an `AgentResult`.
7. The pipeline writes results back to `ExecutionState`, emits completion events, and schedules the next batch.
8. On failure, the pipeline emits failure and retry events. If retries are exhausted and the step is recoverable, it emits a fallback result and continues.

## Specialized Agents

- `RetrieverAgent`: produces request-derived working facts for each retrieval target.
- `AnalyzerAgent`: synthesizes retrieval output and records whether any fallback was used.
- `WriterAgent`: writes the final answer from the original request and analysis.
- `ValidatorAgent`: checks that the final response and dependencies are present.

## Manual Batching

Batching is intentionally explicit in `AgentPipeline._next_ready_batch`. The scheduler:

- Reads the current `ExecutionState`.
- Finds pending steps whose dependencies are complete.
- Slices that ready list to `max_batch_size`.
- Runs the selected steps concurrently with `asyncio.create_task`.

No framework is hiding the dependency checks, queue handling, retries, or event streaming.

## Failure Handling

Failures are simulated with `--fail-step retrieve_1`. The selected agent raises `AgentExecutionError`. The pipeline then:

1. Emits `STEP_FAILED`.
2. Retries up to `max_retries`.
3. Emits `STEP_RETRYING` before the next attempt.
4. Uses a fallback result if the failed step is recoverable.
5. Continues downstream steps with fallback context.

Non-recoverable failures, such as analyzer or writer failures, leave dependent steps blocked and cause `PIPELINE_ABORTED`.
