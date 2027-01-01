from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import httpx
import pytest
import yaml

from bench.case_schema import load_cases, write_cases
from bench.run import (
    ModelHashError,
    RunOptions,
    load_models_yaml,
    run_benchmark,
)
from bench.result_schema import load_results

CASES = Path(__file__).resolve().parents[1] / "cases"


class FakeServer:
    def __init__(self, *, peak: int = 987_654_321) -> None:
        self.endpoint = "http://127.0.0.1:18096"
        self.container_name = "hatch-bench-test-run"
        self.peak = peak
        self.entered = False
        self.exited = False
        self.checked_cgroup = False

    def __enter__(self) -> "FakeServer":
        self.entered = True
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> bool:
        self.exited = True
        return False

    def ensure_cgroup_v2(self) -> tuple[int, int]:
        self.checked_cgroup = True
        return 100, 200

    def build_info(self) -> str:
        return "b12124-synthetic"

    def read_memory_peak(self) -> int:
        return self.peak


class FakeSampler:
    def __init__(self, peak: int, events: list[str]) -> None:
        self.peak_bytes = peak
        self._events = events

    def __enter__(self) -> "FakeSampler":
        self._events.append("enter")
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> bool:
        self._events.append("exit")
        return False


def _write_setup(tmp_path: Path) -> tuple[RunOptions, Path]:
    model_dir = tmp_path / "models"
    model_dir.mkdir()
    model_bytes = b"synthetic-gguf-bytes"
    filename = "synthetic.gguf"
    (model_dir / filename).write_bytes(model_bytes)
    sha256 = hashlib.sha256(model_bytes).hexdigest()
    models_path = tmp_path / "models.yaml"
    models_path.write_text(
        yaml.safe_dump(
            {
                "models": {
                    "synthetic-model": {
                        "repo": "synthetic/model",
                        "revision": "a" * 40,
                        "filename": filename,
                        "sha256": sha256,
                        "license": "mit",
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    cases_dir = tmp_path / "cases"
    cases_dir.mkdir()
    source_cases = load_cases(CASES / "triage.jsonl")[:2]
    write_cases(cases_dir / "triage.jsonl", source_cases)
    results_dir = tmp_path / "results"
    options = RunOptions(
        model="synthetic-model",
        job="triage",
        role="triage",
        port=18096,
        run_id="test-run",
        model_dir=model_dir,
        models_path=models_path,
        cases_dir=cases_dir,
        results_dir=results_dir,
        threads=4,
    )
    return options, results_dir


def _student_transport(requests: list[dict[str, Any]]) -> httpx.MockTransport:
    count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal count
        count += 1
        payload = json.loads(request.content)
        requests.append(
            {
                "url": str(request.url),
                "payload": payload,
            }
        )
        relevant = count == 1
        content = json.dumps(
            {"relevant": relevant, "reason": "Synthetic match."}
        )
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
                "timings": {
                    "prompt_n": 10,
                    "predicted_n": 5,
                    "prompt_ms": 100.0,
                    "predicted_ms": 50.0,
                    "predicted_per_second": 100.0,
                },
            },
        )

    return httpx.MockTransport(handler)


def test_run_py_end_to_end_with_mock_transport_and_fake_sampler(
    tmp_path: Path,
) -> None:
    options, results_dir = _write_setup(tmp_path)
    requests: list[dict[str, Any]] = []
    server = FakeServer()
    sampler_events: list[str] = []
    peaks = iter([11_000_000, 22_000_000])
    sampler_count = 0

    def sampler_factory(active_server: Any) -> FakeSampler:
        nonlocal sampler_count
        sampler_count += 1
        assert active_server is server
        return FakeSampler(next(peaks), sampler_events)

    header, results = __import__("asyncio").run(
        run_benchmark(
            options,
            transport=_student_transport(requests),
            server=server,
            sampler_factory=sampler_factory,
            cpu_model="Synthetic CPU",
            git_sha="b" * 40,
        )
    )

    assert server.entered is True
    assert server.exited is True
    assert server.checked_cgroup is True
    assert sampler_count == 2
    assert sampler_events == ["enter", "exit", "enter", "exit"]
    assert len(requests) == 2
    for request in requests:
        assert request["url"] == "http://127.0.0.1:18096/v1/chat/completions"
        payload = request["payload"]
        assert payload["temperature"] == 0.3
        assert payload["max_tokens"] == 256
        assert payload["response_format"] == {"type": "json_object"}
        assert payload["chat_template_kwargs"] == {"enable_thinking": False}
        assert payload["reasoning_format"] == "none"
        assert payload["model"] == "synthetic.gguf"
        assert payload["messages"][0]["role"] == "system"
        assert "relevant" in payload["messages"][0]["content"]
        assert payload["messages"][1]["role"] == "user"
        assert "PROMPT METADATA" in payload["messages"][1]["content"]

    assert header.run_id == "test-run"
    assert header.model_id == "synthetic-model"
    assert header.model_file == "synthetic.gguf"
    assert header.model_sha256 == hashlib.sha256(b"synthetic-gguf-bytes").hexdigest()
    assert header.image_digest.startswith("sha256:")
    assert header.llama_cpp_build == "b12124-synthetic"
    assert header.role == "triage"
    assert header.ctx_size == 4096
    assert header.parallel == 2
    assert header.threads == 4
    assert header.temperature == 0.3
    assert header.max_tokens == 256
    assert header.cpu_model == "Synthetic CPU"
    assert header.git_sha == "b" * 40
    assert header.judge_model is None
    assert header.judge_version is None
    assert header.run_peak_ram_bytes == 987_654_321

    assert len(results) == 2
    assert [row.peak_ram_bytes for row in results] == [11_000_000, 22_000_000]
    for row in results:
        assert row.checks["schema_valid"]["valid"] is True
        assert row.checks["label_correct"]["correct"] is True
        assert row.error_code is None
        assert row.time_to_first_token_ms == 110.0
        assert row.tokens_per_second == 100.0
        assert row.total_latency_ms is not None and row.total_latency_ms >= 0
        assert row.judge is None

    jsonl_path = results_dir / "test-run.jsonl"
    markdown_path = results_dir / "test-run.md"
    assert jsonl_path.is_file()
    assert markdown_path.is_file()
    loaded_header, loaded_cases = load_results(jsonl_path)
    assert loaded_header == header
    assert loaded_cases == results
    markdown = markdown_path.read_text(encoding="utf-8")
    assert "# Bench run `test-run`" in markdown
    assert "Synthetic CPU" in markdown
    assert "Run peak RAM (cgroup memory.peak)" in markdown
    assert "| triage |" in markdown
    raw_jsonl = jsonl_path.read_text(encoding="utf-8")
    assert "api_key" not in raw_jsonl
    assert "sk-" not in raw_jsonl


def test_run_py_refuses_bad_model_hash_before_starting_server(
    tmp_path: Path,
) -> None:
    options, _ = _write_setup(tmp_path)
    (options.model_dir / "synthetic.gguf").write_bytes(b"tampered")
    server = FakeServer()
    with pytest.raises(ModelHashError):
        __import__("asyncio").run(
            run_benchmark(
                options,
                transport=httpx.MockTransport(
                    lambda request: pytest.fail("network must not be called")
                ),
                server=server,
                sampler_factory=lambda active: FakeSampler(1, []),
                cpu_model="Synthetic CPU",
                git_sha="b" * 40,
            )
        )
    assert server.entered is False


def test_load_models_yaml_includes_catalogue_entries() -> None:
    models = load_models_yaml(CASES.parent / "models.yaml")
    assert "qwen3.5-0.8b-q8-triage" in models
    entry = models["qwen3.5-0.8b-q8-triage"]
    assert entry.repo == "bartowski/Qwen_Qwen3.5-0.8B-GGUF"
    assert entry.filename == "Qwen_Qwen3.5-0.8B-Q8_0.gguf"
    assert entry.license == "apache-2.0"
    assert len(entry.sha256) == 64
