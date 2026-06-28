# 3-5 Minute Explanation Video Script

Use this as the script while recording your own walkthrough. The video should show the code, run the success demo, run the failure demo, and briefly explain the design decisions.

Target length: 3 to 5 minutes.

## What To Record

1. Open the repository in VS Code or your editor.
2. Show the folder structure: `src/agentic_system`, `tests`, and `docs`.
3. Open `docs/system_design.md` and show the architecture/data-flow section.
4. Open `src/agentic_system/pipeline.py` and show `_next_ready_batch` and `_run_step`.
5. Run the success demo:

   ```powershell
   python -m agentic_system.cli --demo success
   ```

6. Point out these events in the terminal:
   - `plan_created`
   - `batch_started`
   - `stream`
   - `pipeline_completed`

7. Run the failure demo:

   ```powershell
   python -m agentic_system.cli --demo failure
   ```

8. Point out these events:
   - `step_failed`
   - `step_retrying`
   - `step_fallback`
   - `pipeline_completed`

9. Run the tests:

   ```powershell
   python -m pytest
   ```

## Speaking Script

### 0:00-0:30 - Introduction

"This project is an agentic AI system for handling multi-step tasks. It accepts a complex user request, breaks it into ordered steps, assigns those steps to specialized agents, streams partial output, and handles failures with retry and fallback logic. I avoided black-box agent frameworks so the orchestration logic is visible in the code."

### 0:30-1:10 - Architecture

"The main flow is CLI input, then the planner, then a task graph, then the manual batch scheduler. The planner creates typed `TaskStep` objects. Each step has an agent role, an objective, and dependencies. The specialized agents are Retriever, Analyzer, Writer, and Validator."

"The important file is `pipeline.py`. This is where the system decides what can run next, starts async tasks, streams events, records results, and handles failures."

### 1:10-1:50 - Manual Batching

"Here in `_next_ready_batch`, the scheduler checks the current execution state. It finds pending steps whose dependencies are already complete, then limits them by `max_batch_size`. That is the manual batching logic. There is no framework doing dependency scheduling behind the scenes."

"For example, multiple retrieval steps can run together because they do not depend on each other. The analyzer waits until retrieval is complete. The writer waits for analysis, and the validator waits for the writer."

### 1:50-2:30 - Success Demo

"Now I will run the success demo. The command is `python -m agentic_system.cli --demo success`."

"The output first shows that a plan was created. Then a batch starts with retrieval steps. The `stream` lines are partial outputs coming from agents while they are running. After retrieval finishes, the analyzer runs, then the writer, then the validator. At the end, the pipeline emits `pipeline_completed`."

### 2:30-3:20 - Failure Demo

"Now I will run the failure case with `python -m agentic_system.cli --demo failure`. This forces `retrieve_1` to fail."

"The pipeline emits `step_failed`, then retries the step. After the retry also fails, the step is recoverable, so the system creates a fallback result. That fallback is stored in the execution state, and downstream agents continue using it. The pipeline still completes, but the final event includes the error information."

### 3:20-4:00 - Tests And Trade-Offs

"The tests verify that planning creates the expected steps, the pipeline streams output and completes successfully, and a recoverable failure uses retry plus fallback."

"The main trade-off is that the planner is heuristic instead of LLM-based. That makes the behavior deterministic and easy to test, but it is less flexible for complex natural language. Another trade-off is fallback continuation: it keeps the pipeline running after recoverable failures, but downstream output may be less complete."

### 4:00-4:20 - Closing

"Overall, this project demonstrates the required capabilities: complex input handling, decomposition, specialized agents, async execution, streamed partial output, meaningful failure handling, and manual batching without a black-box agent framework."

## Recording Tips

- Keep the terminal font large enough to read.
- Do not read every line of output. Point out the event names that prove the required behavior.
- Keep the failure demo visible long enough to show retry and fallback.
- End by showing `python -m pytest` passing.
