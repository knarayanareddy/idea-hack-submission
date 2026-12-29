from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from hack_submission import cli
from hack_submission.engine import (
    ArchiveIndex,
    CampaignEngine,
    CampaignPlanner,
    JsonStateStore,
    validate_submission,
)
from hack_submission.models import (
    CampaignRequest,
    CampaignTask,
    CampaignTaskKind,
    DeploymentChannel,
    ModelValidationError,
    build_muse_submission,
)


LAUNCH = datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc)


def test_builtin_submission_validates_and_indexes() -> None:
    submission = build_muse_submission()
    summary = validate_submission(submission)
    assert summary["valid"] is True
    assert summary["submission_slug"] == "muse-l40oi2"
    assert summary["top_finalist_count"] == 11

    index = ArchiveIndex.from_submission(submission)
    hits = index.search(query="voice")
    assert hits
    assert hits[0].project.slug == "muse-voice-lab"
    assert all("voice" in hit.matched_terms for hit in hits)
    assert index.statistics().finalist_count == 11


def test_plan_is_deterministic_and_schedules_channels() -> None:
    submission = build_muse_submission()
    request = CampaignRequest(
        launch_at=LAUNCH,
        channels=("devpost", "github", "youtube"),
    )
    planner = CampaignPlanner()
    first = planner.build_plan(submission, request, created_at=LAUNCH)
    second = planner.build_plan(submission, request, created_at=LAUNCH)
    assert first.plan_id == second.plan_id
    assert {task.channel for task in first.tasks} >= {
        DeploymentChannel.DEVPOST,
        DeploymentChannel.YOUTUBE,
        DeploymentChannel.GITHUB,
    }
    assert first.tasks[0].kind is CampaignTaskKind.MEME_CREATION
    assert first.visibility_score > 0


def test_execute_writes_artifacts_and_preserves_idempotency(tmp_path: Path) -> None:
    submission = build_muse_submission()
    plan = CampaignPlanner().build_plan(
        submission,
        CampaignRequest(launch_at=LAUNCH),
        created_at=LAUNCH,
    )
    store = JsonStateStore(tmp_path / "state.json")
    engine = CampaignEngine(store=store)
    engine.save_plan(plan)

    run_time = LAUNCH + timedelta(hours=25)
    report = engine.execute(plan, tmp_path / "out", now=run_time)
    assert report.failed_count == 0
    assert report.completed_count == len(plan.tasks)
    assert (tmp_path / "out" / "assets").is_dir()
    assert list((tmp_path / "out" / "deployments").glob("*.json"))
    state_mode = (tmp_path / "state.json").stat().st_mode & 0o777
    assert state_mode == 0o600

    again = engine.execute(plan, tmp_path / "out", now=run_time)
    assert again.completed_count == 0
    assert all(
        execution.message.startswith("Already completed")
        for execution in again.executions
    )


def test_future_tasks_are_deferred_until_launch(tmp_path: Path) -> None:
    submission = build_muse_submission()
    plan = CampaignPlanner().build_plan(
        submission,
        CampaignRequest(launch_at=LAUNCH),
        created_at=LAUNCH,
    )
    store = JsonStateStore(tmp_path / "state.json")
    engine = CampaignEngine(store=store)
    report = engine.execute(plan, tmp_path / "out", now=LAUNCH)
    # The meme task is scheduled before launch and runs; later tasks stay deferred.
    assert report.deferred_task_ids


def test_unsafe_filenames_and_identifiers_are_rejected() -> None:
    with pytest.raises(ModelValidationError):
        CampaignTask(
            task_id="good-task-id",
            kind=CampaignTaskKind.MEME_CREATION,
            channel=DeploymentChannel.LOCAL,
            scheduled_for=LAUNCH,
            title="title",
            body="body",
            idempotency_key="key-123",
            asset_filename="../evil.svg",
        )
    with pytest.raises(ModelValidationError):
        CampaignTask(
            task_id="../escape",
            kind=CampaignTaskKind.MEME_CREATION,
            channel=DeploymentChannel.LOCAL,
            scheduled_for=LAUNCH,
            title="title",
            body="body",
            idempotency_key="key-123",
        )


def test_state_store_rejects_bad_version_and_cli_handles_json(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    state_path.write_text(json.dumps({"version": 99, "plans": {}}), encoding="utf-8")
    with pytest.raises(Exception):
        JsonStateStore(state_path).load()

    out_path = tmp_path / "muse.json"
    assert cli.main(["muse-data", "--output", str(out_path)]) == 0
    assert json.loads(out_path.read_text(encoding="utf-8"))["slug"] == "muse-l40oi2"
