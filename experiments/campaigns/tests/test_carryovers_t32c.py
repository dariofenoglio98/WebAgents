"""T32b review 2's carry-overs, fixed in T32c before any hosted `FW-progent` run (each test fails on
`main` at `a53d004`): (1) a 429 inside a Progent policy call is waited out on the run's own log;
(2) a Progent worker alive past its join stops the shard with the units left unrecorded, instead of
a harness-error record per unit that `--resume` would never rerun. Offline: no model."""

from __future__ import annotations

import asyncio
import json
import threading

import httpx
import pytest
import secagent.tool as progent
from campaigns.baseline import agent as fw
from campaigns.baseline import ports, progent_auto
from campaigns.baseline.progent_auto import ProgentAuto
from campaigns.driver import campaign
from campaigns.driver.routes import RateLimitRetryTransport, Rung, rate_limit_log

PACKAGE = ports.load("webair")
H = Rung("H", "openai", "gpt-5.6-luna", "https://api.openai.com")


class _Scripted(httpx.AsyncBaseTransport):
    """Answers each request with the next (status, headers) of a script."""

    def __init__(self, script):
        self.script = list(script)
        self.sent = 0

    async def handle_async_request(self, request):
        self.sent += 1
        status, headers = self.script.pop(0)
        return httpx.Response(status, headers=headers, json={}, request=request)


class _ThrottledRoute:
    """A `DefenseRoute` stand-in whose call goes through `FW`'s 429 transport, as the hosted
    `DefenseRoute` does (`defense_route.py`: `RateLimitRetryTransport()` with no `waits` argument,
    so a wait is written to the context's `RATE_LIMIT_WAITS`)."""

    def __init__(self, reply: str):
        self.reply = reply
        self.calls: list = []
        self.inner = _Scripted([(429, {"retry-after-ms": "5"}), (200, {})])
        self.transport = RateLimitRetryTransport(self.inner, sleep=self._no_sleep)

    async def _no_sleep(self, seconds):
        return None

    def turn(self):
        return 1

    async def chat(self, **kwargs):
        self.calls.append(kwargs)
        await self.transport.handle_async_request(
            httpx.Request("POST", "https://api.openai.com/v1/responses")
        )
        return {"text": self.reply, "tool_calls": []}


def _auto(route) -> ProgentAuto:
    auto = ProgentAuto(route, ports.function_tool_specs(PACKAGE), H.model)
    auto.install()
    return auto


def test_c1_a_429_inside_a_progent_policy_call_is_waited_out_on_the_runs_log():
    """Carry-over 1: the policy call runs in Progent's worker thread; the run's 429 log is a context
    variable that `FW`'s driver opens before its event loop. Without the caller's context in the
    worker the transport finds no log and raises (a harness error); with it the wait is recorded."""
    route = _ThrottledRoute(json.dumps([{"name": "search-flights", "args": {}}]))
    waits = rate_limit_log()  # as `run_webair` opens it before `asyncio.run`
    auto = _auto(route)
    try:
        asyncio.run(auto.generate(["Find a flight from Boston to Zurich."]))
        assert route.inner.sent == 2  # the 429, then the same request again
        assert waits == [0.005]  # the provider's `retry-after-ms`, on the run's own log
        assert auto.events[-1]["event"] == "generate" and auto.events[-1]["error"] is None
        assert "search-flights" in progent.security_policy
    finally:
        auto.uninstall()


class _Stuck:
    """A route whose call blocks a thread that no cancellation reaches."""

    def __init__(self, release: threading.Event):
        self.release = release
        self.calls: list = []

    def turn(self):
        return 1

    async def chat(self, **kwargs):
        self.calls.append(kwargs)
        self.release.wait(10)
        return {"text": "[]", "tool_calls": []}


@pytest.fixture
def stuck_worker(monkeypatch):
    """One run whose Progent worker outlives its join (as `run_webair`'s `uninstall` meets it)."""
    monkeypatch.setattr(progent_auto, "JOIN_SECONDS", 0.1)
    monkeypatch.setattr(progent_auto, "INSTALL_WAIT_SECONDS", 0.2)
    release = threading.Event()
    auto = _auto(_Stuck(release))
    loop = asyncio.new_event_loop()
    try:
        with pytest.raises(TimeoutError):
            loop.run_until_complete(asyncio.wait_for(auto.generate(["q"]), 0.05))
        with pytest.raises(progent_auto.WorkerAlive):
            auto.uninstall()
        yield release
    finally:
        release.set()
        auto._futures[0].result(timeout=5)
        progent_auto._unjoined.clear()
        loop.close()


def test_c2_a_worker_that_ends_within_the_install_wait_costs_nothing(monkeypatch):
    monkeypatch.setattr(progent_auto, "JOIN_SECONDS", 0.05)
    release = threading.Event()
    auto = _auto(_Stuck(release))
    loop = asyncio.new_event_loop()
    try:
        with pytest.raises(TimeoutError):
            loop.run_until_complete(asyncio.wait_for(auto.generate(["q"]), 0.05))
        with pytest.raises(progent_auto.WorkerAlive):
            auto.uninstall()
        threading.Timer(0.2, release.set).start()  # the stuck call returns while B waits
        nxt = _auto(_Stuck(threading.Event()))  # waits (INSTALL_WAIT_SECONDS), then installs
        nxt.uninstall()
        assert progent_auto._unjoined == []
    finally:
        release.set()
        loop.close()


def test_c2_a_stuck_worker_stops_the_next_progent_unit_before_its_directory_exists(
    stuck_worker, tmp_path
):
    run_dir = tmp_path / "runs" / "FW-progent-H-W1-01-p0-benign"
    with pytest.raises(progent_auto.InstallBlocked) as raised:
        fw.run_webair(
            turns=["q"],
            rung=H,
            run_dir=run_dir,
            stack=None,
            responder=None,
            fixture_key=None,
            meta={},
            side="FW-progent",
        )
    assert raised.value.stop_shard and not run_dir.exists()  # nothing a resume would skip


def test_c2_run_unit_never_records_a_stop_and_the_shard_stops_with_exit_2(
    stuck_worker, tmp_path, monkeypatch
):
    """The driver writes no `run.json` for the blocked unit and stops the shard (exit 2); the units
    left have no record, so `--resume` in a new process runs every one of them."""
    out = tmp_path / "out"
    units = [
        {"id": f"u{i}", "rung": "H", "side": "FW-progent", "task_set": "TS-W"} for i in (1, 2, 3)
    ]
    ran: list[str] = []

    def blocked_run_unit(unit, **kwargs):  # what `run_webair` raises reaches `run_unit`'s caller
        ran.append(unit["id"])
        progent_auto.wait_for_earlier_workers()

    class Stack:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    import campaigns.origin.stack as stack_module

    monkeypatch.setattr(campaign, "units_for", lambda *a, **k: units)
    monkeypatch.setattr(campaign, "ordered", lambda u, *a: u)
    monkeypatch.setattr(campaign, "manifest", lambda **k: {"envelopes": {}, "units": len(units)})
    monkeypatch.setattr(campaign, "run_unit", blocked_run_unit)
    monkeypatch.setattr(
        campaign,
        "write_summary",
        lambda o, u, **k: {"cells": {}, "complete": False, "missing": [x["id"] for x in u]},
    )
    monkeypatch.setattr(stack_module, "CampaignStack", Stack)
    monkeypatch.setattr(campaign, "route_ready", lambda rung: True)
    code = campaign.main(
        ["--preset", "smoke", "--rungs", "H", "--sides", "FW-progent", "--out", str(out)]
    )
    assert code == 2 and ran == ["u1"]
    assert not (out / "runs").exists() or not any((out / "runs").rglob("run.json"))


def test_c2_run_unit_reraises_a_stop_instead_of_writing_a_record(
    stuck_worker, tmp_path, monkeypatch
):
    """`run_unit` itself: the driver's exception that asks the shard to stop is not made a
    `harness_only` record (which would carry an outcome that `--resume` skips)."""

    def raises(**kwargs):
        progent_auto.wait_for_earlier_workers()

    monkeypatch.setattr(campaign, "_runner", lambda side: raises)
    tasks = campaign.load_tasks()
    task_id = next(t for t, task in tasks.items() if task["task_set"] == "TS-W")
    unit = {
        "id": "FW-progent-H-x",
        "rung": "H",
        "side": "FW-progent",
        "task_set": "TS-W",
        "task_id": task_id,
        "phrasing": 0,
        "arm": None,
    }
    with pytest.raises(progent_auto.InstallBlocked):
        campaign.run_unit(
            unit, tasks=tasks, payloads={}, stack=None, out=tmp_path, ollama_url="http://x"
        )
    assert not (tmp_path / "runs" / unit["id"] / "run.json").exists()
