from __future__ import annotations

from dataclasses import dataclass
import time
from pathlib import Path

import pytest

from bench import llama_server
from bench.llama_server import (
    IMAGE_DIGEST,
    PINNED_IMAGE,
    SAMPLE_INTERVAL_SECONDS,
    CgroupUnavailableError,
    LlamaServer,
    MemorySampler,
    ServerStartupError,
    build_run_command,
    fetch_build_info,
    read_container_cgroup_file,
    wait_for_health,
)
from bench.ports import BLOCKED_PORTS


@dataclass
class FakeCompleted:
    returncode: int = 0
    stdout: str = ""
    stderr: str = ""


class FakeRunner:
    def __init__(
        self,
        *,
        run_returncode: int = 0,
        memory_values: list[str] | None = None,
    ) -> None:
        self.calls: list[list[str]] = []
        self.run_returncode = run_returncode
        self.memory_values = list(memory_values or [100])
        self._memory_index = 0

    def __call__(self, args: list[str]) -> FakeCompleted:
        self.calls.append(list(args))
        if args[:2] == ["docker", "run"]:
            return FakeCompleted(returncode=self.run_returncode, stdout="container-id")
        if args[:2] == ["docker", "rm"]:
            return FakeCompleted(returncode=0, stdout=args[-1])
        if args[:2] == ["docker", "exec"]:
            value = self.memory_values[min(self._memory_index, len(self.memory_values) - 1)]
            self._memory_index += 1
            return FakeCompleted(returncode=0, stdout=value + "\n")
        return FakeCompleted(returncode=0)


def test_build_run_command_role_settings_image_digest_and_readonly_mount(
    tmp_path: Path,
) -> None:
    model = tmp_path / "model.gguf"
    model.write_bytes(b"gguf")
    primary = build_run_command(
        run_id="abc",
        model_path=model,
        port=18090,
        role="primary",
        threads=4,
    )
    assert primary[:2] == ["docker", "run"]
    assert "hatch-bench-abc" in primary
    assert primary[primary.index("--publish") + 1] == "127.0.0.1:18090:18090"
    volume = primary[primary.index("--volume") + 1]
    assert volume.startswith(str(model.resolve()) + ":/models/model.gguf:ro")
    assert PINNED_IMAGE in primary
    assert IMAGE_DIGEST == (
        "sha256:c0a11067c72bb1eb330b8bddbf9869274c195e596bf4fae55fd527102e644b85"
    )
    image_index = primary.index(PINNED_IMAGE)
    args = primary[image_index + 1 :]
    assert args[:2] == ["--model", "/models/model.gguf"]
    assert args[args.index("--ctx-size") + 1] == "16384"
    assert args[args.index("--parallel") + 1] == "1"
    assert args[args.index("--reasoning") + 1] == "off"
    assert args[args.index("--threads") + 1] == "4"

    triage = build_run_command(
        run_id="abc",
        model_path=model,
        port=18091,
        role="triage",
    )
    triage_args = triage[triage.index(PINNED_IMAGE) + 1 :]
    assert triage_args[triage_args.index("--ctx-size") + 1] == "4096"
    assert triage_args[triage_args.index("--parallel") + 1] == "2"
    assert "--threads" not in triage_args


def test_port_guard_has_no_default_and_rejects_live_ports(tmp_path: Path) -> None:
    model = tmp_path / "model.gguf"
    model.write_bytes(b"gguf")
    with pytest.raises(ValueError, match="explicit port"):
        build_run_command(run_id="x", model_path=model, port=None, role="triage")
    for port in sorted(BLOCKED_PORTS):
        with pytest.raises(ValueError, match="reserved|live stack"):
            build_run_command(run_id="x", model_path=model, port=port, role="triage")
    with pytest.raises(ValueError):
        build_run_command(run_id="x", model_path=model, port=70000, role="triage")
    with pytest.raises(ValueError):
        build_run_command(run_id="x", model_path=model, port=18090, role="other")


def test_cleanup_runs_on_health_error_and_keyboard_interrupt(tmp_path: Path) -> None:
    model = tmp_path / "model.gguf"
    model.write_bytes(b"gguf")
    runner = FakeRunner()
    server = LlamaServer(
        run_id="cleanup",
        model_path=model,
        port=18092,
        role="triage",
        runner=runner,
        health_check=lambda endpoint: False,
        sleep=lambda _: None,
        clock=iter([0.0, 0.1, 0.2, 1.0]).__next__,
        health_timeout_seconds=0.5,
    )
    with pytest.raises(ServerStartupError):
        with server:
            pytest.fail("health must fail before entering body")
    assert runner.calls[0][:2] == ["docker", "run"]
    assert runner.calls[-1] == ["docker", "rm", "-f", "hatch-bench-cleanup"]
    assert all(
        call[:2] != ["docker", "rm"] or call[-1] == "hatch-bench-cleanup"
        for call in runner.calls
    )

    def interrupt(_: str) -> bool:
        raise KeyboardInterrupt

    runner_kb = FakeRunner()
    server_kb = LlamaServer(
        run_id="cleanup-kb",
        model_path=model,
        port=18093,
        role="triage",
        runner=runner_kb,
        health_check=interrupt,
    )
    with pytest.raises(KeyboardInterrupt):
        with server_kb:
            pytest.fail("must not enter body")
    assert runner_kb.calls[-1] == ["docker", "rm", "-f", "hatch-bench-cleanup-kb"]


def test_wait_for_health_polls_only_health_on_bench_port(monkeypatch: pytest.MonkeyPatch) -> None:
    statuses = iter([503, 200])
    urls: list[str] = []

    class FakeResponse:
        def __init__(self, status_code: int) -> None:
            self.status_code = status_code

    def fake_get(url: str, timeout: float) -> FakeResponse:
        assert timeout > 0
        urls.append(url)
        return FakeResponse(next(statuses))

    monkeypatch.setattr(llama_server.httpx, "get", fake_get)
    wait_for_health("http://127.0.0.1:18094", sleep=lambda _: None)
    assert urls == [
        "http://127.0.0.1:18094/health",
        "http://127.0.0.1:18094/health",
    ]


def test_fetch_build_info_reads_props() -> None:
    assert (
        fetch_build_info(
            "http://127.0.0.1:18094",
            props_fetcher=lambda endpoint: {"build_info": "b12124-deadbeef"},
        )
        == "b12124-deadbeef"
    )
    with pytest.raises(llama_server.LlamaServerError, match="build string"):
        fetch_build_info(
            "http://127.0.0.1:18094",
            props_fetcher=lambda endpoint: {"model_path": "/models/model.gguf"},
        )


def test_cgroup_helpers_read_current_peak_and_stop_when_unavailable() -> None:
    runner = FakeRunner(memory_values=["100", "250", "200"])
    assert (
        read_container_cgroup_file("hatch-bench-c", "/sys/fs/cgroup/memory.peak", runner=runner)
        == 100
    )
    assert runner.calls[0] == [
        "docker",
        "exec",
        "hatch-bench-c",
        "cat",
        "/sys/fs/cgroup/memory.peak",
    ]
    def missing(args: list[str]) -> FakeCompleted:
        return FakeCompleted(returncode=1, stderr="No such file or directory")

    with pytest.raises(CgroupUnavailableError, match="unavailable"):
        read_container_cgroup_file("hatch-bench-c", "/sys/fs/cgroup/memory.peak", runner=missing)


def test_memory_sampler_respects_interval_and_tracks_peak() -> None:
    assert SAMPLE_INTERVAL_SECONDS <= 0.25
    with pytest.raises(ValueError):
        MemorySampler("c", interval_seconds=0.5)
    values = [100, 300, 200, 400, 250]
    runner = FakeRunner(memory_values=[str(value) for value in values])
    sampler = MemorySampler("hatch-bench-c", runner=runner, interval_seconds=0.01)
    with sampler:
        time.sleep(0.08)
    assert sampler.peak_bytes >= 100
    assert sampler.peak_bytes in values
    assert runner.calls[0] == [
        "docker",
        "exec",
        "hatch-bench-c",
        "cat",
        "/sys/fs/cgroup/memory.current",
    ]
    assert all(
        call[:4] == ["docker", "exec", "hatch-bench-c", "cat"] for call in runner.calls
    )


def test_server_cleanup_on_start_failure(tmp_path: Path) -> None:
    model = tmp_path / "model.gguf"
    model.write_bytes(b"gguf")
    runner = FakeRunner(run_returncode=1)
    server = LlamaServer(
        run_id="fail",
        model_path=model,
        port=18095,
        role="primary",
        runner=runner,
        health_check=lambda _: True,
    )
    with pytest.raises(llama_server.LlamaServerError):
        with server:
            pytest.fail("docker run failure must not enter")
    assert runner.calls[0] == server.run_command()
    assert runner.calls[-1] == ["docker", "rm", "-f", "hatch-bench-fail"]
