"""Pinned llama-server container control and cgroup v2 memory sampling."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

import httpx

from bench.ports import validate_endpoint

PINNED_IMAGE = (
    "ghcr.io/ggml-org/llama.cpp:server-b12124"
    "@sha256:c0a11067c72bb1eb330b8bddbf9869274c195e596bf4fae55fd527102e644b85"
)
IMAGE_DIGEST = (
    "sha256:c0a11067c72bb1eb330b8bddbf9869274c195e596bf4fae55fd527102e644b85"
)
CONTAINER_PREFIX = "hatch-bench-"
MODEL_CONTAINER_PATH = "/models/model.gguf"
SAMPLE_INTERVAL_SECONDS = 0.2
CGROUP_CURRENT = "/sys/fs/cgroup/memory.current"
CGROUP_PEAK = "/sys/fs/cgroup/memory.peak"


class LlamaServerError(RuntimeError):
    """Base error for the bench llama-server container."""


class CgroupUnavailableError(LlamaServerError):
    """Raised when the container has no readable cgroup v2 memory accounting."""


class ServerStartupError(LlamaServerError):
    """Raised when llama-server never becomes healthy."""


@dataclass(frozen=True)
class RoleSettings:
    ctx_size: int
    parallel: int


ROLE_SETTINGS: dict[str, RoleSettings] = {
    "primary": RoleSettings(ctx_size=16384, parallel=1),
    "triage": RoleSettings(ctx_size=4096, parallel=2),
}


def container_name_for_run(run_id: str) -> str:
    if not run_id or any(char.isspace() for char in run_id):
        raise ValueError("run_id must be a non-empty value without whitespace")
    return f"{CONTAINER_PREFIX}{run_id}"


def _validate_port(port: int | str | None) -> int:
    if port is None or isinstance(port, bool):
        raise ValueError("an explicit port is required")
    try:
        numeric = int(port)
    except (TypeError, ValueError) as exc:
        raise ValueError("port must be an integer") from exc
    if str(port).strip() != str(numeric):
        raise ValueError("port must be an integer")
    if not 1 <= numeric <= 65535:
        raise ValueError("port must be between 1 and 65535")
    validate_endpoint(f"http://127.0.0.1:{numeric}")
    return numeric


def endpoint_for_port(port: int | str | None) -> str:
    numeric = _validate_port(port)
    return f"http://127.0.0.1:{numeric}"


def build_run_command(
    *,
    run_id: str,
    model_path: str | Path,
    port: int | str | None,
    role: str,
    threads: int | None = None,
) -> list[str]:
    """Build the exact pinned-image docker run command."""
    numeric_port = _validate_port(port)
    if role not in ROLE_SETTINGS:
        raise ValueError(f"unknown role {role!r}; expected primary or triage")
    if threads is not None:
        if isinstance(threads, bool) or not isinstance(threads, int) or threads <= 0:
            raise ValueError("threads must be a positive integer")
    settings = ROLE_SETTINGS[role]
    container_name = container_name_for_run(run_id)
    resolved_model = str(Path(model_path).expanduser().resolve())
    command = [
        "docker",
        "run",
        "--detach",
        "--name",
        container_name,
        "--publish",
        f"127.0.0.1:{numeric_port}:{numeric_port}",
        "--volume",
        f"{resolved_model}:{MODEL_CONTAINER_PATH}:ro,Z",
        PINNED_IMAGE,
        "--model",
        MODEL_CONTAINER_PATH,
        "--ctx-size",
        str(settings.ctx_size),
        "--parallel",
        str(settings.parallel),
        "--reasoning",
        "off",
        "--host",
        "0.0.0.0",
        "--port",
        str(numeric_port),
    ]
    if threads is not None:
        command.extend(["--threads", str(threads)])
    return command


def default_runner(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, check=False)


def _require_success(
    result: subprocess.CompletedProcess[str] | Any,
    *,
    action: str,
) -> str:
    if getattr(result, "returncode", 1) != 0:
        stderr = str(getattr(result, "stderr", "") or "").strip()
        raise LlamaServerError(f"{action} failed: {stderr[:500]}")
    return str(getattr(result, "stdout", "") or "")


def _default_health_check(endpoint: str) -> bool:
    url = endpoint.rstrip("/") + "/health"
    try:
        response = httpx.get(url, timeout=5.0)
    except httpx.HTTPError:
        return False
    return response.status_code == 200


def wait_for_health(
    endpoint: str,
    *,
    timeout_seconds: float = 180.0,
    interval_seconds: float = 0.5,
    health_check: Callable[[str], bool] | None = None,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> None:
    """Poll only GET <endpoint>/health until it returns healthy or timeout."""
    check = health_check or _default_health_check
    deadline = clock() + timeout_seconds
    while True:
        healthy = check(endpoint)
        if healthy:
            return
        if clock() >= deadline:
            raise ServerStartupError(
                f"llama-server did not become healthy at {endpoint}/health"
            )
        sleep(interval_seconds)


def fetch_build_info(
    endpoint: str,
    *,
    props_fetcher: Callable[[str], Mapping[str, Any]] | None = None,
) -> str:
    """Read the llama.cpp build string from the running server's /props."""
    if props_fetcher is None:
        response = httpx.get(endpoint.rstrip("/") + "/props", timeout=10.0)
        if response.status_code >= 400:
            raise LlamaServerError(
                f"GET /props returned HTTP {response.status_code}"
            )
        try:
            props = response.json()
        except (ValueError, TypeError) as exc:
            raise LlamaServerError("GET /props returned invalid JSON") from exc
    else:
        props = props_fetcher(endpoint)
    if not isinstance(props, Mapping):
        raise LlamaServerError("GET /props did not return an object")
    for key in ("build_info", "build", "version"):
        value = props.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    raise LlamaServerError("GET /props did not include a llama.cpp build string")


def read_container_cgroup_file(
    container_name: str,
    path: str,
    *,
    runner: Callable[[list[str]], Any] | None = None,
) -> int:
    run = runner or default_runner
    result = run(["docker", "exec", container_name, "cat", path])
    if getattr(result, "returncode", 1) != 0:
        stderr = str(getattr(result, "stderr", "") or "").strip()
        raise CgroupUnavailableError(
            f"cgroup v2 memory file {path} is unavailable in {container_name}: "
            f"{stderr[:300]}"
        )
    raw = str(getattr(result, "stdout", "") or "").strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise CgroupUnavailableError(
            f"cgroup v2 memory file {path} returned {raw[:80]!r}, not an integer"
        ) from exc
    if value < 0:
        raise CgroupUnavailableError(
            f"cgroup v2 memory file {path} returned a negative value"
        )
    return value


class LlamaServer:
    """Own one bench container and guarantee it is removed on exit or error."""

    def __init__(
        self,
        *,
        run_id: str,
        model_path: str | Path,
        port: int | str | None,
        role: str,
        threads: int | None = None,
        runner: Callable[[list[str]], Any] | None = None,
        health_check: Callable[[str], bool] | None = None,
        props_fetcher: Callable[[str], Mapping[str, Any]] | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        health_timeout_seconds: float = 180.0,
        health_interval_seconds: float = 0.5,
    ) -> None:
        self._numeric_port = _validate_port(port)
        self.endpoint = f"http://127.0.0.1:{self._numeric_port}"
        if role not in ROLE_SETTINGS:
            raise ValueError(f"unknown role {role!r}; expected primary or triage")
        self.role = role
        self.role_settings = ROLE_SETTINGS[role]
        self.threads = threads
        self.run_id = run_id
        self.container_name = container_name_for_run(run_id)
        self.model_path = Path(model_path)
        self._runner = runner or default_runner
        self._health_check = health_check
        self._props_fetcher = props_fetcher
        self._sleep = sleep
        self._clock = clock
        self._health_timeout_seconds = health_timeout_seconds
        self._health_interval_seconds = health_interval_seconds
        self._build_info: str | None = None
        self._started = False

    @property
    def port(self) -> int:
        return self._numeric_port

    @property
    def runner(self) -> Callable[[list[str]], Any]:
        return self._runner

    def run_command(self) -> list[str]:
        return build_run_command(
            run_id=self.run_id,
            model_path=self.model_path,
            port=self._numeric_port,
            role=self.role,
            threads=self.threads,
        )

    def start(self) -> None:
        try:
            if not self.model_path.is_file():
                raise LlamaServerError(f"model file not found: {self.model_path}")
            result = self._runner(self.run_command())
            _require_success(result, action="docker run")
            self._started = True
            wait_for_health(
                self.endpoint,
                timeout_seconds=self._health_timeout_seconds,
                interval_seconds=self._health_interval_seconds,
                health_check=self._health_check,
                sleep=self._sleep,
                clock=self._clock,
            )
        except BaseException:
            self.stop()
            raise

    def stop(self) -> None:
        try:
            self._runner(["docker", "rm", "-f", self.container_name])
        except Exception:
            pass
        self._started = False

    def __enter__(self) -> "LlamaServer":
        # start() stops the container on any failure.
        self.start()
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> bool:
        self.stop()
        return False

    def build_info(self) -> str:
        if self._build_info is None:
            self._build_info = fetch_build_info(
                self.endpoint, props_fetcher=self._props_fetcher
            )
        return self._build_info

    def read_memory_current(self) -> int:
        return read_container_cgroup_file(
            self.container_name,
            CGROUP_CURRENT,
            runner=self._runner,
        )

    def read_memory_peak(self) -> int:
        return read_container_cgroup_file(
            self.container_name,
            CGROUP_PEAK,
            runner=self._runner,
        )

    def ensure_cgroup_v2(self) -> tuple[int, int]:
        """Fail before cases run when cgroup v2 memory.peak/current are missing."""
        current = self.read_memory_current()
        peak = self.read_memory_peak()
        return current, peak


class MemorySampler:
    """Sample memory.current in a background thread for a per-case peak."""

    def __init__(
        self,
        container_name: str,
        *,
        runner: Callable[[list[str]], Any] | None = None,
        interval_seconds: float = SAMPLE_INTERVAL_SECONDS,
        sleep: Callable[[float], Any] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if not 0 < interval_seconds <= 0.25:
            raise ValueError("sample interval must be > 0 and at most 0.25 seconds")
        self.container_name = container_name
        self._runner = runner or default_runner
        self.interval_seconds = interval_seconds
        self._sleep = sleep
        self._clock = clock
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._samples: list[int] = []
        self._error: BaseException | None = None

    def _sample(self) -> int:
        value = read_container_cgroup_file(
            self.container_name,
            CGROUP_CURRENT,
            runner=self._runner,
        )
        self._samples.append(value)
        return value

    def _loop(self) -> None:
        next_sample = self._clock() + self.interval_seconds
        while not self._stop_event.is_set():
            wait_seconds = next_sample - self._clock()
            if wait_seconds > 0 and self._stop_event.wait(wait_seconds):
                break
            try:
                self._sample()
            except BaseException as exc:  # pragma: no cover - surfaced on stop
                self._error = exc
                self._stop_event.set()
                break
            next_sample += self.interval_seconds

    def start(self) -> None:
        self._samples = []
        self._error = None
        self._stop_event = threading.Event()
        self._sample()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=5.0)
            self._thread = None
        if self._error is None:
            try:
                self._sample()
            except BaseException as exc:
                self._error = exc

    @property
    def peak_bytes(self) -> int:
        return max(self._samples) if self._samples else 0

    @property
    def samples(self) -> list[int]:
        return list(self._samples)

    def __enter__(self) -> "MemorySampler":
        self.start()
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> bool:
        self.stop()
        if self._error is not None and exc is None:
            raise self._error
        return False
