"""The gap between full site builds (scripts/build_gap.py), and the ways round it for an urgent correction."""
import importlib.util
import re
from datetime import UTC, datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_gap", ROOT / "scripts" / "build_gap.py")
bg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bg)
WF = (ROOT / ".github" / "workflows" / "site.yml").read_text()
T0 = 1_800_000_000.0


def stamp(t):
    return datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def run(i, status="completed", event="push", message="A change", title=None, ended=T0):
    return {"id": i, "status": status, "event": event, "display_title": title or message, "updated_at": stamp(ended),
            "head_commit": {"message": message}}


def jobs(ended, build="success", save="success"):
    return {"jobs": [{"name": "build", "steps": [
        {"name": bg.BUILD_STEP, "conclusion": build, "completed_at": stamp(ended)},
        {"name": bg.SAVE_STEP, "conclusion": save, "completed_at": stamp(ended)}]}]}


class World:
    """GitHub's answers and a clock that only sleeping moves."""

    def __init__(self, runs, job_answers, later=None):
        self.t, self.runs, self.jobs, self.later, self.said, self.asked = T0, runs, job_answers, later or {}, [], 0

    def get(self, path):
        self.asked += 1
        if "/jobs" in path:
            return self.jobs[int(path.split("/runs/")[1].split("/")[0])]
        return {"workflow_runs": self.runs + [r for at, r in self.later.items() if self.t >= T0 + at]}

    def sleep(self, s):
        assert s > 0
        self.t += s

    def wait(self, **env):
        return bg.wait({"GITHUB_REPOSITORY": "o/r", "GITHUB_RUN_ID": "9", **env}, self.get, lambda: self.t, self.sleep, self.said.append)


def test_a_build_straight_after_a_full_one_waits_out_the_gap():
    w = World([run(9, "in_progress"), run(8)], {8: jobs(T0 - 60)})
    assert w.wait() == pytest.approx(5 * 60)


@pytest.mark.parametrize("answer", [jobs(T0 - 6 * 60), jobs(T0 - 60, save="skipped"), jobs(T0 - 60, build="skipped"), {"jobs": []}])
def test_no_wait_after_an_old_a_page_only_or_an_empty_build(answer):
    assert World([run(8)], {8: answer}).wait() == 0


def test_a_failed_or_stopped_full_build_counts_as_it_asked_the_providers_too():
    for how in ("failure", "cancelled"):
        assert World([run(8)], {8: jobs(T0 - 60, build=how)}).wait() == pytest.approx(5 * 60)


def test_the_latest_full_build_counts_whatever_order_the_runs_come_in():
    w = World([run(8), run(7)], {8: jobs(T0 - 240), 7: jobs(T0 - 60)})
    assert w.wait() == pytest.approx(5 * 60)


@pytest.mark.parametrize("env", [{"URGENT": "true"}, {"MESSAGE": "Merge pull request #1 from a/b\n\n[URGENT] Wrong level"},
                                 {"GAP_MIN": "0"}])
def test_an_urgent_build_or_a_gap_of_nought_does_not_wait_or_ask(env):
    w = World([run(8)], {8: jobs(T0 - 1)})
    assert w.wait(**env) == 0 and w.asked == 0


@pytest.mark.parametrize("urgent", [run(10, "pending", message="[urgent] Fix"),
                                    run(10, "queued", event="workflow_dispatch", title=bg.URGENT_NAME)])
def test_an_urgent_run_that_queues_ends_another_builds_wait(urgent):
    w = World([run(8)], {8: jobs(T0)}, later={30: urgent})
    assert 30 <= w.wait() <= 30 + bg.LOOK_S


def test_a_later_push_that_replaced_a_waiting_urgent_run_does_not_wait():
    gone = {**run(7, message="[urgent] Fix", ended=T0 - 120), "conclusion": "cancelled"}
    assert World([run(8), gone], {8: jobs(T0 - 60), 7: {"jobs": []}}).wait() == 0


def test_an_ordinary_or_a_finished_urgent_run_does_not_end_the_wait():
    w = World([run(8), run(10, "pending"), run(6, message="[urgent] Old", ended=T0 - 9999)], {8: jobs(T0)})
    assert w.wait() == pytest.approx(6 * 60)


def test_whatever_cannot_be_read_means_no_wait():
    assert World([run(8)], {}).wait() == 0
    assert World([{"id": 8}], {}).wait() == 0


def test_a_failure_part_way_ends_the_wait():
    w = World([run(8)], {8: jobs(T0)}, later={40: {"id": 10}})
    assert w.wait() == 40


def test_the_gap_is_read_from_the_variable_and_kept_in_bounds():
    assert [bg.gap_minutes(x) for x in ("", None, "abc", "nan", "3", "-2", "600")] == [6, 6, 6, 6, 3, 0, bg.MAX_GAP_MIN]
    ahead = World([run(8, ended=T0 + 900)], {8: jobs(T0 + 900)})   # a clock that disagrees
    assert ahead.wait() == pytest.approx(6 * 60)


def test_the_workflow_runs_it_before_a_full_build_only_and_it_can_never_stop_one():
    step = WF.split("      - name: Leave a gap since the last full build\n", 1)[1].split("\n      - ", 1)[0]
    assert WF.index("Leave a gap since the last full build") < WF.index(f"      - name: {bg.BUILD_STEP}\n")
    assert "if: steps.published.outputs.ready != 'true'" in step and "continue-on-error: true" in step
    assert int(re.search(r"timeout-minutes: (\d+)", step).group(1)) > bg.MAX_GAP_MIN
    assert "URGENT: ${{ inputs.urgent }}" in step and "MESSAGE: ${{ github.event.head_commit.message }}" in step
    assert "GAP_MIN: ${{ vars.BUILD_GAP_MIN }}" in step
    assert f"inputs.urgent && '{bg.URGENT_NAME}' || ''" in WF
    for name in (bg.BUILD_STEP, bg.SAVE_STEP):
        assert WF.count(f"      - name: {name}\n") == 1
