from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass

from .agents import AGENTS, AgentExecutionError
from .models import (
    AgentResult,
    EventType,
    ExecutionState,
    PipelineEvent,
    StepStatus,
    TaskStep,
)
from .planner import Planner


@dataclass(frozen=True)
class PipelineConfig:
    max_batch_size: int = 2
    max_retries: int = 1
    fail_step: str | None = None


class AgentPipeline:
    def __init__(
        self,
        planner: Planner | None = None,
        config: PipelineConfig | None = None,
    ) -> None:
        self.planner = planner or Planner()
        self.config = config or PipelineConfig()

    async def run(self, request: str) -> AsyncIterator[PipelineEvent]:
        steps = self.planner.create_plan(request)
        state = ExecutionState(request=request, steps=steps)
        yield PipelineEvent(
            type=EventType.PLAN_CREATED,
            message=f"Created {len(steps)} steps.",
            data={"steps": [step.__dict__ for step in steps]},
        )

        while True:
            ready_batch = self._next_ready_batch(state)
            if not ready_batch:
                if all(
                    status in (StepStatus.COMPLETE, StepStatus.SKIPPED)
                    for status in state.statuses.values()
                ):
                    yield PipelineEvent(
                        type=EventType.PIPELINE_COMPLETED,
                        message="Pipeline completed.",
                        data={
                            "results": {
                                step_id: result.content
                                for step_id, result in state.results.items()
                            },
                            "errors": dict(state.errors),
                        },
                    )
                    return

                blocked = [
                    step.id
                    for step in state.steps
                    if state.statuses[step.id] == StepStatus.PENDING
                ]
                yield PipelineEvent(
                    type=EventType.PIPELINE_ABORTED,
                    message="Pipeline aborted because pending steps are blocked.",
                    data={"blocked_steps": blocked, "errors": dict(state.errors)},
                )
                return

            yield PipelineEvent(
                type=EventType.BATCH_STARTED,
                message=f"Starting batch: {', '.join(step.id for step in ready_batch)}",
                data={"step_ids": [step.id for step in ready_batch]},
            )

            queue: asyncio.Queue[PipelineEvent] = asyncio.Queue()
            tasks = [
                asyncio.create_task(self._run_step(step, state, queue))
                for step in ready_batch
            ]

            pending = set(tasks)
            while pending:
                get_event = asyncio.create_task(queue.get())
                done, pending_tasks = await asyncio.wait(
                    pending | {get_event},
                    return_when=asyncio.FIRST_COMPLETED,
                )
                if get_event in done:
                    yield get_event.result()
                else:
                    get_event.cancel()

                pending = {task for task in pending_tasks if task in pending}

            while not queue.empty():
                yield queue.get_nowait()

    def _next_ready_batch(self, state: ExecutionState) -> list[TaskStep]:
        completed = state.completed_dependency_ids()
        ready = [
            step
            for step in state.steps
            if state.statuses[step.id] == StepStatus.PENDING
            and set(step.dependencies).issubset(completed)
        ]
        return ready[: self.config.max_batch_size]

    async def _run_step(
        self,
        step: TaskStep,
        state: ExecutionState,
        queue: asyncio.Queue[PipelineEvent],
    ) -> None:
        state.statuses[step.id] = StepStatus.RUNNING
        await queue.put(
            PipelineEvent(
                type=EventType.STEP_STARTED,
                step_id=step.id,
                role=step.role,
                message=f"{step.role.value} started {step.title}",
            )
        )

        for attempt in range(1, self.config.max_retries + 2):
            try:
                agent = AGENTS[step.role]
                async for item in agent.run(step, state, self.config.fail_step):
                    if isinstance(item, PipelineEvent):
                        await queue.put(item)
                    else:
                        state.results[step.id] = item
                state.statuses[step.id] = StepStatus.COMPLETE
                await queue.put(
                    PipelineEvent(
                        type=EventType.STEP_COMPLETED,
                        step_id=step.id,
                        role=step.role,
                        message=f"{step.id} completed.",
                        data={"result": state.results[step.id].content},
                    )
                )
                return
            except AgentExecutionError as exc:
                state.errors[step.id] = str(exc)
                await queue.put(
                    PipelineEvent(
                        type=EventType.STEP_FAILED,
                        step_id=step.id,
                        role=step.role,
                        message=str(exc),
                        data={"attempt": attempt},
                    )
                )
                if attempt <= self.config.max_retries:
                    await asyncio.sleep(0.05 * attempt)
                    await queue.put(
                        PipelineEvent(
                            type=EventType.STEP_RETRYING,
                            step_id=step.id,
                            role=step.role,
                            message=f"Retrying {step.id}.",
                            data={"next_attempt": attempt + 1},
                        )
                    )
                    continue
                break

        if step.recoverable:
            fallback = self._fallback_result(step, state)
            state.results[step.id] = fallback
            state.statuses[step.id] = StepStatus.COMPLETE
            await queue.put(
                PipelineEvent(
                    type=EventType.STEP_FALLBACK,
                    step_id=step.id,
                    role=step.role,
                    message=f"Using fallback result for {step.id}.",
                    data={"result": fallback.content},
                )
            )
            await queue.put(
                PipelineEvent(
                    type=EventType.STEP_COMPLETED,
                    step_id=step.id,
                    role=step.role,
                    message=f"{step.id} completed with fallback.",
                    data={"result": fallback.content},
                )
            )
            return

        state.statuses[step.id] = StepStatus.FAILED

    def _fallback_result(self, step: TaskStep, state: ExecutionState) -> AgentResult:
        return AgentResult(
            step_id=step.id,
            role=step.role,
            content=(
                f"Fallback for {step.title}: the primary agent failed, so this step "
                f"uses request-derived context only. Original request: {state.request}"
            ),
            from_fallback=True,
            metadata={"fallback_reason": state.errors.get(step.id, "unknown error")},
        )
