"""Tests for agent orchestration system."""

import pytest

from ats.agents.state_machine import PipelineContext, PipelineState


def test_initial_state():
    ctx = PipelineContext()
    assert ctx.state == PipelineState.INIT
    assert ctx.iteration == 0


def test_valid_transitions():
    ctx = PipelineContext()
    ctx.transition(PipelineState.PLANNING)
    assert ctx.state == PipelineState.PLANNING
    assert ctx.iteration == 1


def test_invalid_transition():
    ctx = PipelineContext()
    with pytest.raises(ValueError, match="Invalid transition"):
        ctx.transition(PipelineState.RANKING)


def test_iteration_cap():
    ctx = PipelineContext(max_iterations=3)
    ctx.transition(PipelineState.PLANNING)
    ctx.transition(PipelineState.EXTRACTING)
    ctx.transition(PipelineState.RETRIEVING)
    assert ctx.is_over_limit() is True


def test_checkpoint():
    ctx = PipelineContext()
    ctx.transition(PipelineState.PLANNING)
    ctx.checkpoint()
    assert len(ctx.checkpoints) == 1
    assert ctx.checkpoints[0].state == PipelineState.PLANNING


def test_trace_dict():
    ctx = PipelineContext(job_id="test-job")
    ctx.transition(PipelineState.PLANNING)
    trace = ctx.to_trace_dict()
    assert trace["run_id"] == ctx.run_id
    assert trace["final_state"] == "planning"
    assert trace["total_iterations"] == 1


def test_full_pipeline_transitions():
    ctx = PipelineContext()
    transitions = [
        PipelineState.PLANNING,
        PipelineState.EXTRACTING,
        PipelineState.RETRIEVING,
        PipelineState.RANKING,
        PipelineState.CRITIQUING,
        PipelineState.COMPLIANCE_CHECK,
    ]
    for t in transitions:
        ctx.transition(t)
    assert ctx.state == PipelineState.COMPLIANCE_CHECK
    assert ctx.iteration == 6


def test_critic_can_loop_back_to_ranking():
    ctx = PipelineContext()
    ctx.transition(PipelineState.PLANNING)
    ctx.transition(PipelineState.EXTRACTING)
    ctx.transition(PipelineState.RETRIEVING)
    ctx.transition(PipelineState.RANKING)
    ctx.transition(PipelineState.CRITIQUING)
    ctx.transition(PipelineState.RANKING)
    assert ctx.state == PipelineState.RANKING
