"""Explicit state machine for agent orchestration."""

import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class PipelineState(str, Enum):
    INIT = "init"
    PLANNING = "planning"
    EXTRACTING = "extracting"
    RETRIEVING = "retrieving"
    RANKING = "ranking"
    CRITIQUING = "critiquing"
    COMPLIANCE_CHECK = "compliance_check"
    COMPLETED = "completed"
    FAILED = "failed"


TRANSITIONS: dict[PipelineState, list[PipelineState]] = {
    PipelineState.INIT: [PipelineState.PLANNING],
    PipelineState.PLANNING: [PipelineState.EXTRACTING, PipelineState.FAILED],
    PipelineState.EXTRACTING: [PipelineState.RETRIEVING, PipelineState.FAILED],
    PipelineState.RETRIEVING: [PipelineState.RANKING, PipelineState.FAILED],
    PipelineState.RANKING: [PipelineState.CRITIQUING, PipelineState.FAILED],
    PipelineState.CRITIQUING: [PipelineState.RANKING, PipelineState.COMPLIANCE_CHECK, PipelineState.FAILED],
    PipelineState.COMPLIANCE_CHECK: [PipelineState.COMPLETED, PipelineState.FAILED],
    PipelineState.COMPLETED: [],
    PipelineState.FAILED: [],
}


@dataclass
class AgentTraceEntry:
    agent_name: str
    state: str
    iteration: int
    input_summary: str
    output_summary: str
    duration_ms: float
    model_id: str | None = None
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    checkpoint_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    error: str | None = None


@dataclass
class PipelineCheckpoint:
    state: PipelineState
    iteration: int
    data: dict[str, Any]
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class PipelineContext:
    run_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    state: PipelineState = PipelineState.INIT
    iteration: int = 0
    max_iterations: int = 10

    job_id: str = ""
    job_description: str = ""
    requirements: list[str] = field(default_factory=list)
    must_haves: list[str] = field(default_factory=list)

    extracted_criteria: dict = field(default_factory=dict)
    retrieved_candidates: list = field(default_factory=list)
    ranked_results: list = field(default_factory=list)
    critique_results: dict = field(default_factory=dict)
    compliance_results: dict = field(default_factory=dict)
    final_results: list = field(default_factory=list)

    traces: list[AgentTraceEntry] = field(default_factory=list)
    checkpoints: list[PipelineCheckpoint] = field(default_factory=list)
    models_used: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def transition(self, new_state: PipelineState):
        allowed = TRANSITIONS.get(self.state, [])
        if new_state not in allowed:
            raise ValueError(
                f"Invalid transition: {self.state.value} -> {new_state.value}. "
                f"Allowed: {[s.value for s in allowed]}"
            )
        self.state = new_state
        self.iteration += 1

    def add_trace(self, entry: AgentTraceEntry):
        self.traces.append(entry)
        if entry.model_id and entry.model_id not in self.models_used:
            self.models_used.append(entry.model_id)

    def checkpoint(self):
        cp = PipelineCheckpoint(
            state=self.state,
            iteration=self.iteration,
            data={
                "n_retrieved": len(self.retrieved_candidates),
                "n_ranked": len(self.ranked_results),
                "has_critique": bool(self.critique_results),
                "has_compliance": bool(self.compliance_results),
            },
        )
        self.checkpoints.append(cp)

    def is_over_limit(self) -> bool:
        return self.iteration >= self.max_iterations

    def to_trace_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "final_state": self.state.value,
            "total_iterations": self.iteration,
            "models_used": self.models_used,
            "traces": [
                {
                    "agent": t.agent_name,
                    "state": t.state,
                    "iteration": t.iteration,
                    "input": t.input_summary,
                    "output": t.output_summary,
                    "duration_ms": t.duration_ms,
                    "model_id": t.model_id,
                    "timestamp": t.timestamp,
                    "checkpoint_id": t.checkpoint_id,
                    "error": t.error,
                }
                for t in self.traces
            ],
            "checkpoints": [
                {
                    "state": cp.state.value,
                    "iteration": cp.iteration,
                    "data": cp.data,
                    "timestamp": cp.timestamp,
                }
                for cp in self.checkpoints
            ],
            "errors": self.errors,
        }
