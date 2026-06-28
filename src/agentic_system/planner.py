from __future__ import annotations

import re

from .models import AgentRole, TaskStep


class Planner:
    """Heuristic planner that converts one complex request into ordered steps."""

    _STOP_PHRASES = (
        "compare",
        "analyze",
        "analyse",
        "write",
        "draft",
        "produce",
        "recommend",
        "summarize",
        "summarise",
    )

    def create_plan(self, request: str) -> list[TaskStep]:
        targets = self._extract_retrieval_targets(request)
        steps: list[TaskStep] = []

        for index, target in enumerate(targets, start=1):
            steps.append(
                TaskStep(
                    id=f"retrieve_{index}",
                    role=AgentRole.RETRIEVER,
                    title=f"Retrieve context for {target}",
                    objective=f"Gather working facts and constraints about {target}.",
                    dependencies=(),
                    recoverable=True,
                )
            )

        retrieval_ids = tuple(step.id for step in steps)
        steps.extend(
            [
                TaskStep(
                    id="analyze_1",
                    role=AgentRole.ANALYZER,
                    title="Analyze retrieved material",
                    objective="Synthesize the retrieved facts, identify risks, and decide the best response structure.",
                    dependencies=retrieval_ids,
                    recoverable=False,
                ),
                TaskStep(
                    id="write_1",
                    role=AgentRole.WRITER,
                    title="Write final response",
                    objective="Create a clear final response that satisfies every part of the original request.",
                    dependencies=("analyze_1",),
                    recoverable=False,
                ),
                TaskStep(
                    id="validate_1",
                    role=AgentRole.VALIDATOR,
                    title="Validate output",
                    objective="Check whether the final response references the request, analysis, and any fallbacks.",
                    dependencies=("write_1",),
                    recoverable=True,
                ),
            ]
        )
        return steps

    def _extract_retrieval_targets(self, request: str) -> list[str]:
        normalized = " ".join(request.strip().split())
        if not normalized:
            return ["the user request"]

        research_segment = normalized
        lower = normalized.lower()
        for phrase in self._STOP_PHRASES:
            match = re.search(rf"\b{phrase}\b", lower)
            if match and match.start() > 10:
                research_segment = normalized[: match.start()]
                break

        research_segment = re.sub(
            r"^(please\s+)?(research|investigate|look into|evaluate|build|create)\s+",
            "",
            research_segment,
            flags=re.IGNORECASE,
        )
        parts = [
            part.strip(" .;:")
            for part in re.split(r",|\band\b|;|\+", research_segment)
            if part.strip(" .;:")
        ]

        targets = [self._clean_target(part) for part in parts]
        unique_targets = []
        for target in targets:
            if target and target.lower() not in {item.lower() for item in unique_targets}:
                unique_targets.append(target)

        if not unique_targets:
            unique_targets = [normalized[:80]]
        return unique_targets[:4]

    def _clean_target(self, target: str) -> str:
        target = re.sub(r"\b(the|a|an)\b", "", target, flags=re.IGNORECASE)
        target = re.sub(r"\s+", " ", target).strip()
        return target or "the request"
