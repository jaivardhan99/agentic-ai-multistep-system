from __future__ import annotations

import argparse
import asyncio

from .models import EventType, PipelineEvent
from .pipeline import AgentPipeline, PipelineConfig


SUCCESS_TASK = (
    "Research async queues and retry strategies, compare operational risks, "
    "and write a concise implementation plan."
)
FAILURE_TASK = (
    "Research source availability and failure recovery, compare the impact, "
    "and write a concise implementation plan."
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the manual multi-agent task pipeline.")
    parser.add_argument("--task", help="Complex multi-part task to execute.")
    parser.add_argument(
        "--demo",
        choices=("success", "failure"),
        help="Run a built-in success or failure demonstration.",
    )
    parser.add_argument(
        "--fail-step",
        help="Force a specific step to fail, for example retrieve_1.",
    )
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--retries", type=int, default=1)
    args = parser.parse_args()

    task = args.task or SUCCESS_TASK
    fail_step = args.fail_step
    if args.demo == "success":
        task = SUCCESS_TASK
    elif args.demo == "failure":
        task = FAILURE_TASK
        fail_step = fail_step or "retrieve_1"

    config = PipelineConfig(
        max_batch_size=args.batch_size,
        max_retries=args.retries,
        fail_step=fail_step,
    )
    asyncio.run(_run(task, config))


async def _run(task: str, config: PipelineConfig) -> None:
    print(f"INPUT: {task}", flush=True)
    print(
        f"CONFIG: batch_size={config.max_batch_size}, retries={config.max_retries}, "
        f"fail_step={config.fail_step or 'none'}",
        flush=True,
    )
    pipeline = AgentPipeline(config=config)
    async for event in pipeline.run(task):
        _print_event(event)


def _print_event(event: PipelineEvent) -> None:
    prefix = event.type.value
    if event.step_id:
        prefix = f"{prefix}:{event.step_id}"

    if event.type == EventType.STEP_TOKEN:
        print(f"[stream:{event.step_id}] {event.message}", flush=True)
        return

    print(f"[{prefix}] {event.message}", flush=True)
    if event.type in {
        EventType.STEP_FALLBACK,
        EventType.PIPELINE_COMPLETED,
        EventType.PIPELINE_ABORTED,
    }:
        print(f"  data={event.data}", flush=True)


if __name__ == "__main__":
    main()
