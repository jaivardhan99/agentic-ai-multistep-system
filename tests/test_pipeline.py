import pytest

from agentic_system.models import EventType
from agentic_system.pipeline import AgentPipeline, PipelineConfig
from agentic_system.planner import Planner


@pytest.mark.asyncio
async def test_planner_creates_retrieval_analysis_write_and_validation_steps():
    steps = Planner().create_plan(
        "Research queues and retries, compare risks, and write a plan."
    )

    assert [step.id for step in steps][:2] == ["retrieve_1", "retrieve_2"]
    assert steps[-3].id == "analyze_1"
    assert steps[-2].id == "write_1"
    assert steps[-1].id == "validate_1"
    assert steps[-3].dependencies == ("retrieve_1", "retrieve_2")


@pytest.mark.asyncio
async def test_pipeline_streams_and_completes_successfully():
    pipeline = AgentPipeline(config=PipelineConfig(max_batch_size=2, max_retries=0))
    events = [
        event
        async for event in pipeline.run(
            "Research queues and retries, compare risks, and write a plan."
        )
    ]

    assert any(event.type == EventType.STEP_TOKEN for event in events)
    assert events[-1].type == EventType.PIPELINE_COMPLETED
    assert "write_1" in events[-1].data["results"]


@pytest.mark.asyncio
async def test_recoverable_step_uses_fallback_after_retry():
    pipeline = AgentPipeline(
        config=PipelineConfig(max_batch_size=2, max_retries=1, fail_step="retrieve_1")
    )
    events = [
        event
        async for event in pipeline.run(
            "Research availability and recovery, compare risks, and write a plan."
        )
    ]

    event_types = [event.type for event in events]
    assert EventType.STEP_FAILED in event_types
    assert EventType.STEP_RETRYING in event_types
    assert EventType.STEP_FALLBACK in event_types
    assert events[-1].type == EventType.PIPELINE_COMPLETED
    assert "retrieve_1" in events[-1].data["errors"]
