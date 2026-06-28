from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

from .models import AgentResult, AgentRole, ExecutionState, PipelineEvent, EventType, TaskStep


class AgentExecutionError(RuntimeError):
    """Raised by an agent when a step cannot be completed on the current attempt."""


class BaseAgent(ABC):
    role: AgentRole

    async def run(
        self,
        step: TaskStep,
        state: ExecutionState,
        fail_step: str | None = None,
    ) -> AsyncIterator[PipelineEvent | AgentResult]:
        if fail_step == step.id:
            raise AgentExecutionError(f"Forced failure for {step.id}")

        content = await self.build_content(step, state)
        emitted = []
        for token in self._tokenize(content):
            emitted.append(token)
            await asyncio.sleep(0.01)
            yield PipelineEvent(
                type=EventType.STEP_TOKEN,
                step_id=step.id,
                role=step.role,
                message=token,
            )

        yield AgentResult(
            step_id=step.id,
            role=step.role,
            content=" ".join(emitted),
        )

    @abstractmethod
    async def build_content(self, step: TaskStep, state: ExecutionState) -> str:
        raise NotImplementedError

    def _dependency_text(self, step: TaskStep, state: ExecutionState) -> str:
        return "\n".join(
            f"- {dep}: {state.results[dep].content}"
            for dep in step.dependencies
            if dep in state.results
        )

    def _tokenize(self, content: str) -> list[str]:
        words = content.split()
        chunks = []
        for index in range(0, len(words), 7):
            chunks.append(" ".join(words[index : index + 7]))
        return chunks


class RetrieverAgent(BaseAgent):
    role = AgentRole.RETRIEVER

    async def build_content(self, step: TaskStep, state: ExecutionState) -> str:
        target = step.title.replace("Retrieve context for ", "")
        return (
            f"Retrieved context for {target}: key facts are derived from the request, "
            f"success criteria are explicit coverage, ordered execution, visible streaming, "
            f"and failure behavior that can be demonstrated deterministically."
        )


class AnalyzerAgent(BaseAgent):
    role = AgentRole.ANALYZER

    async def build_content(self, step: TaskStep, state: ExecutionState) -> str:
        dependency_text = self._dependency_text(step, state)
        fallback_count = sum(
            1 for result in state.results.values() if result.from_fallback
        )
        return (
            "Analysis: the task should be handled as a dependency graph with retrievers "
            "running first, synthesis after all retrieval steps complete, and writing after "
            f"analysis. Fallback results detected: {fallback_count}. Evidence: {dependency_text}"
        )


class WriterAgent(BaseAgent):
    role = AgentRole.WRITER

    async def build_content(self, step: TaskStep, state: ExecutionState) -> str:
        analysis = state.results.get("analyze_1")
        analysis_text = analysis.content if analysis else "No analysis was available."
        return (
            f"Final answer for request '{state.request}': execute the work in planned "
            f"stages, stream progress as each agent emits chunks, and include retry/fallback "
            f"status in the final output. Supporting synthesis: {analysis_text}"
        )


class ValidatorAgent(BaseAgent):
    role = AgentRole.VALIDATOR

    async def build_content(self, step: TaskStep, state: ExecutionState) -> str:
        final = state.results.get("write_1")
        missing = [
            dep
            for dep in step.dependencies
            if dep not in state.results or not state.results[dep].content
        ]
        if final and not missing:
            return "Validation passed: final output exists, dependencies completed, and streamed steps are traceable."
        return f"Validation warning: missing dependencies {missing}."


AGENTS: dict[AgentRole, BaseAgent] = {
    AgentRole.RETRIEVER: RetrieverAgent(),
    AgentRole.ANALYZER: AnalyzerAgent(),
    AgentRole.WRITER: WriterAgent(),
    AgentRole.VALIDATOR: ValidatorAgent(),
}
