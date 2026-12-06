#!/usr/bin/env python3
"""Host-side Hatch easy-install command line interface."""
from __future__ import annotations

import argparse
from collections.abc import Callable
import getpass
import hashlib
import json
import os
import platform
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
HATCH_HOME_INPUT = Path(os.getenv("HATCH_HOME", Path.home() / ".hatch")).expanduser()
HATCH_HOME = HATCH_HOME_INPUT.resolve()
CONFIG_DIR = HATCH_HOME / "config"
MODELS_DIR = HATCH_HOME / "models"
PROBE_DIR = HATCH_HOME / "probe"
LOGS_DIR = HATCH_HOME / "logs"
BACKUPS_DIR = HATCH_HOME / "backups"
CATALOG_PATH = ROOT / "backend" / "app" / "config" / "model_catalog.json"
DISCOVERY_POLICY_PATH = ROOT / "backend" / "app" / "config" / "model_discovery_policy.json"
RUNTIME_PATH = CONFIG_DIR / "ai_runtime.json"
INTENT_PATH = CONFIG_DIR / "ai_setup_intent.json"
MODEL_VERIFICATION_PATH = CONFIG_DIR / "model_verification.json"
SECRETS_PATH = CONFIG_DIR / "secrets.env"
INSTALL_PATH = CONFIG_DIR / "install.json"
BACKEND_CAPABILITIES_PATH = CONFIG_DIR / "backend_capabilities.json"
PROVIDERS = {
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "google": "GOOGLE_API_KEY",
    "google_genai": "GOOGLE_API_KEY",
    "google_gemini": "GOOGLE_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "groq": "GROQ_API_KEY",
    "azure_openai": "AZURE_OPENAI_API_KEY",
}
PROVIDER_ALIASES = {
    "google": "google_genai",
    "google_gemini": "google_genai",
}
BACKEND_PROFILE_ENABLED = {
    "core": [],
    "browser": ["browser"],
    "local-embeddings": ["local-embeddings"],
    "full": ["browser", "local-embeddings", "perception", "advanced-coach"],
}
BACKEND_PROFILE_COMPOSE = {
    "core": None,
    "browser": "docker-compose.browser.yml",
    "local-embeddings": "docker-compose.local-embeddings.yml",
    "full": "docker-compose.full.yml",
}


def enabled_capabilities_for_profile(profile: str) -> list[str]:
    try:
        return list(BACKEND_PROFILE_ENABLED[profile])
    except KeyError:
        fail(f"Unsupported backend capability profile: {profile}")


def default_backend_capabilities() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "profile": "core",
        "enabled": [],
        "updated_at": None,
        "updated_by": "default",
    }


def read_backend_capabilities() -> dict[str, Any]:
    try:
        payload = json.loads(BACKEND_CAPABILITIES_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default_backend_capabilities()
    except (json.JSONDecodeError, OSError) as exc:
        print(f"[hatch] Invalid backend capability config; using core: {exc}", file=sys.stderr)
        return default_backend_capabilities()

    profile = payload.get("profile", "core")
    if profile not in BACKEND_PROFILE_ENABLED:
        print(
            f"[hatch] Unsupported backend capability profile '{profile}'; using core.",
            file=sys.stderr,
        )
        return default_backend_capabilities()
    return {
        "schema_version": 1,
        "profile": profile,
        "enabled": enabled_capabilities_for_profile(profile),
        "updated_at": payload.get("updated_at"),
        "updated_by": payload.get("updated_by", "unknown"),
    }


def write_backend_capabilities(profile: str, *, updated_by: str) -> None:
    if profile not in BACKEND_PROFILE_ENABLED:
        fail(
            "Unsupported backend capability profile: "
            f"{profile}. Choose: {', '.join(BACKEND_PROFILE_ENABLED)}"
        )
    write_json(BACKEND_CAPABILITIES_PATH, {
        "schema_version": 1,
        "profile": profile,
        "enabled": enabled_capabilities_for_profile(profile),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "updated_by": updated_by,
    })


def ensure_home() -> None:
    for path in (CONFIG_DIR, MODELS_DIR, PROBE_DIR, LOGS_DIR, BACKUPS_DIR, HATCH_HOME / "bin"):
        path.mkdir(mode=0o700, parents=True, exist_ok=True)


def read_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return default


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def _fallback_catalog() -> list[dict[str, Any]]:
    models = read_json(CATALOG_PATH, [])
    for model in models:
        model["download_url"] = model["download_url_template"].format(
            source_revision=model["source_revision"]
        )
    return models


def _discovered_catalog() -> list[dict[str, Any]]:
    raw = read_json(CONFIG_DIR / "model_discovery_cache.json", {})
    try:
        created = datetime.fromisoformat(str(raw["created_at"]).replace("Z", "+00:00"))
        ttl = float(read_json(DISCOVERY_POLICY_PATH, {})["cache_ttl_hours"])
        age_seconds = (datetime.now(timezone.utc) - created).total_seconds()
        if age_seconds < 0 or age_seconds > ttl * 3600:
            return []
    except (KeyError, TypeError, ValueError):
        return []
    models: list[dict[str, Any]] = []
    for value in raw.get("models", []):
        if not isinstance(value, dict):
            continue
        sha = str(value.get("sha256") or "")
        revision = str(value.get("revision") or "")
        filename = str(value.get("filename") or "")
        url = str(value.get("download_url") or "")
        model_id = str(value.get("catalog_id") or "")
        if not (
            len(sha) == 64 and all(character in "0123456789abcdef" for character in sha)
            and len(revision) == 40 and all(character in "0123456789abcdef" for character in revision)
            and filename == Path(filename).name and filename.lower().endswith(".gguf")
            and url.startswith("https://huggingface.co/") and f"/resolve/{revision}/" in url
            and model_id
        ):
            continue
        models.append({
            **value,
            "id": model_id,
            "display_name": value.get("display_name") or filename,
            "source_revision": revision,
            "download_size_gb": float(value.get("download_size_gb") or 0),
            "size_bytes": int(value.get("size_bytes") or 0),
            "role": "discovered",
        })
    return models


def catalog() -> list[dict[str, Any]]:
    fallback = _fallback_catalog()
    if not fallback:
        fail(f"Model catalogue is unavailable: {CATALOG_PATH}")
    merged = {model["id"]: model for model in fallback}
    merged.update({model["id"]: model for model in _discovered_catalog()})
    return list(merged.values())


def fail(message: str, code: int = 1) -> None:
    print(f"[hatch] {message}", file=sys.stderr)
    raise SystemExit(code)


def run(
    command: list[str],
    *,
    check: bool = True,
    capture: bool = False,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command, cwd=ROOT, check=check, text=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
        env=env,
    )


def compose_files(local: bool | None = None, backend_profile: str | None = None) -> list[str]:
    if local is None:
        local = read_json(RUNTIME_PATH, {}).get("ai_mode") == "local"
    profile = backend_profile or read_backend_capabilities()["profile"]
    if profile not in BACKEND_PROFILE_COMPOSE:
        print(
            f"[hatch] Unsupported backend capability profile '{profile}'; using core.",
            file=sys.stderr,
        )
        profile = "core"
    files = ["-f", str(ROOT / "docker-compose.easy.yml")]
    compose_file = BACKEND_PROFILE_COMPOSE[profile]
    if compose_file:
        files += ["-f", str(ROOT / compose_file)]
    if local:
        files += ["-f", str(ROOT / "docker-compose.local-ai.yml")]
    install = read_json(INSTALL_PATH, {})
    if isinstance(install, dict) and install.get("container_engine") == "podman-rootless":
        files += ["-f", str(ROOT / "docker-compose.podman.yml")]
    if local:
        runtime = read_json(RUNTIME_PATH, {})
        if runtime.get("primary_model_id"):
            files += ["--profile", "local-primary"]
        if runtime.get("triage_model_id"):
            files += ["--profile", "local-triage"]
    return files


def classify_container_engine(
    components: list[dict[str, Any]], security_options: list[str]
) -> str:
    podman = any(
        isinstance(component, dict) and component.get("Name") == "Podman Engine"
        for component in components
    )
    if not podman:
        return "docker"
    return "podman-rootless" if "name=rootless" in security_options else "podman"


def detect_container_engine() -> str:
    try:
        version = run(
            ["docker", "version", "--format", "json"], check=False, capture=True
        )
        info = run(["docker", "info", "--format", "json"], check=False, capture=True)
    except OSError:
        return "docker"
    if version.returncode != 0 or info.returncode != 0:
        return "docker"
    try:
        version_data = json.loads(version.stdout or "{}")
        info_data = json.loads(info.stdout or "{}")
    except (json.JSONDecodeError, TypeError):
        return "docker"
    server = version_data.get("Server") if isinstance(version_data, dict) else None
    components = server.get("Components", []) if isinstance(server, dict) else []
    options = info_data.get("SecurityOptions", []) if isinstance(info_data, dict) else []
    if not isinstance(components, list) or not isinstance(options, list):
        return "docker"
    return classify_container_engine(components, options)


def record_container_engine() -> str:
    install = read_json(INSTALL_PATH, {})
    recorded = install.get("container_engine") if isinstance(install, dict) else None
    if not docker_running():
        return recorded if isinstance(recorded, str) and recorded else "docker"
    engine = detect_container_engine()
    if not isinstance(install, dict):
        install = {}
    install["container_engine"] = engine
    write_json(INSTALL_PATH, install)
    return engine


def _is_foreign_owned(path: Path, uid: int) -> bool:
    try:
        return path.lstat().st_uid != uid
    except OSError:
        return False


def foreign_owned_paths() -> list[Path]:
    if not hasattr(os, "getuid"):
        return []
    uid = os.getuid()
    found: list[Path] = []
    for base in (ROOT / "data", CONFIG_DIR, PROBE_DIR, MODELS_DIR):
        if not base.exists():
            continue
        if _is_foreign_owned(base, uid):
            found.append(base)
            continue
        for current, directories, files in os.walk(base):
            current_path = Path(current)
            kept: list[str] = []
            for name in directories:
                path = current_path / name
                if _is_foreign_owned(path, uid):
                    found.append(path)
                else:
                    kept.append(name)
            directories[:] = kept
            for name in files:
                path = current_path / name
                if _is_foreign_owned(path, uid):
                    found.append(path)
    return found


def repair_ownership(
    paths: list[Path],
    *,
    assume_yes: bool,
    confirm: Callable[[], bool] | None = None,
) -> bool:
    allowed = tuple(
        path.resolve() for path in (ROOT / "data", CONFIG_DIR, PROBE_DIR, MODELS_DIR)
    )
    resolved = [Path(path).resolve() for path in paths]
    for path in resolved:
        if not any(path == root or path.is_relative_to(root) for root in allowed):
            fail(f"Refusing to repair ownership outside Hatch paths: {path}")
    if not resolved:
        return True
    if not assume_yes and (confirm is None or not confirm()):
        return False
    run(["podman", "unshare", "chown", "-R", "0:0", *(str(path) for path in resolved)])
    return True


def compose(action: str, extra: list[str] | None = None) -> None:
    environment = os.environ.copy()
    models = {model["id"]: model for model in catalog()}
    runtime = read_json(RUNTIME_PATH, {})
    primary = models.get(runtime.get("primary_model_id"))
    triage = models.get(runtime.get("triage_model_id"))
    if primary:
        environment["HATCH_PRIMARY_MODEL_FILE"] = primary["filename"]
    if triage:
        environment["HATCH_TRIAGE_MODEL_FILE"] = triage["filename"]
    run(
        ["docker", "compose", *compose_files(), action, *(extra or [])],
        env=environment,
    )


def host_os() -> str:
    value = platform.system().lower()
    return {"darwin": "macos"}.get(value, value if value in {"linux", "windows"} else "unknown")


def host_arch() -> str:
    value = platform.machine().lower()
    return {"amd64": "x86_64", "aarch64": "arm64"}.get(value, value)


def total_ram_gb() -> float:
    if sys.platform.startswith("linux"):
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                return round(int(line.split()[1]) / 1024 / 1024, 2)
    if sys.platform == "darwin":
        return round(int(run(["sysctl", "-n", "hw.memsize"], capture=True).stdout) / 1024**3, 2)
    if os.name == "nt":
        import ctypes  # noqa: PLC0415
        class MemoryStatus(ctypes.Structure):
            _fields_ = [
                ("length", ctypes.c_ulong), ("memory_load", ctypes.c_ulong),
                ("total_phys", ctypes.c_ulonglong), ("avail_phys", ctypes.c_ulonglong),
                ("total_page", ctypes.c_ulonglong), ("avail_page", ctypes.c_ulonglong),
                ("total_virtual", ctypes.c_ulonglong), ("avail_virtual", ctypes.c_ulonglong),
                ("avail_extended", ctypes.c_ulonglong),
            ]
        status = MemoryStatus()
        status.length = ctypes.sizeof(status)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        return round(status.total_phys / 1024**3, 2)
    return 0


def port_status(port: int) -> str:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.2)
        return "available" if sock.connect_ex(("127.0.0.1", port)) != 0 else "occupied"


def model_buckets(ram: float, disk: float) -> dict[str, list[str]]:
    result = {"recommended": [], "compatible": [], "not_recommended": []}
    for model in catalog():
        # Candidates are bench-only: `models install --primary/--triage <id>` still
        # accepts them by id, but a hardware probe never recommends one.
        if model.get("status", "promoted") != "promoted":
            continue
        supported = host_os() in model["supported_os"] and host_arch() in {
            "arm64" if arch == "aarch64" else arch for arch in model["supported_arch"]
        }
        if not supported or ram < model["min_ram_gb"] or disk < model["disk_required_gb"]:
            result["not_recommended"].append(model["id"])
        elif ram >= model["recommended_ram_gb"]:
            result["recommended"].append(model["id"])
        else:
            result["compatible"].append(model["id"])
    return result


def migrate_legacy_probe() -> bool:
    """Copy a valid legacy probe into the canonical directory once."""
    canonical = PROBE_DIR / "hardware_probe_latest.json"
    legacy = CONFIG_DIR / "hardware_probe_latest.json"
    if canonical.exists() or not legacy.is_file():
        return False
    snapshot = read_json(legacy, None)
    if not isinstance(snapshot, dict) or snapshot.get("sanitised") is not True:
        return False
    write_json(canonical, snapshot)
    return True


def cmd_probe(_: argparse.Namespace) -> None:
    ensure_home()
    migrate_legacy_probe()
    disk = round(shutil.disk_usage(MODELS_DIR).free / 1024**3, 2)
    ram = total_ram_gb()
    generated_at = datetime.now(timezone.utc).isoformat()
    buckets = model_buckets(ram, disk)
    snapshot = {
        "schema_version": 1, "generated_at": generated_at,
        "source": "hatch_host_probe", "sanitised": True,
        "platform": {
            "os_family": host_os(), "os_name": platform.system(),
            "os_version_major": platform.release().split(".")[0], "arch": host_arch(),
        },
        "cpu": {
            "logical_cores": os.cpu_count() or 0, "physical_cores": 0,
            "model_summary": platform.processor() or None,
        },
        "memory": {"total_gb": ram, "available_gb": 0},
        "storage": {"hatch_home_free_gb": disk, "models_dir_free_gb": disk},
        "gpu": {
            "detected": False, "vendor": None, "model_summary": None,
            "vram_gb": 0, "detection_confidence": "unknown",
        },
        "docker": {
            "docker_available": shutil.which("docker") is not None,
            "docker_running": docker_running(),
            "compose_available": compose_available(),
        },
        "ports": {
            str(port): {"status": port_status(port), "purpose": purpose}
            for port, purpose in {
                3000: "frontend", 8000: "backend",
                8080: "llm_primary", 8081: "llm_triage",
            }.items()
        },
        "model_support": {
            "recommended_model_ids": buckets["recommended"],
            "compatible_model_ids": buckets["compatible"],
            "not_recommended_model_ids": buckets["not_recommended"],
        },
        "warnings": [],
    }
    write_json(PROBE_DIR / "hardware_probe_latest.json", snapshot)
    print(f"Hardware probe saved. RAM: {ram} GB; model storage free: {disk} GB")


def docker_running() -> bool:
    if not shutil.which("docker"):
        return False
    return run(["docker", "info"], check=False, capture=True).returncode == 0


def compose_available() -> bool:
    if not shutil.which("docker"):
        return False
    return run(["docker", "compose", "version"], check=False, capture=True).returncode == 0


class _HTTPSOnlyRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(newurl).scheme.lower() != "https":
            raise urllib.error.HTTPError(
                newurl, code, "Model downloads require HTTPS redirects", headers, fp
            )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _download_to_partial(url: str, partial: Path) -> None:
    if urlsplit(url).scheme.lower() != "https":
        fail("Model download URLs must use HTTPS.")
    partial.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.close(fd)
    os.chmod(partial, 0o600)
    opener = urllib.request.build_opener(_HTTPSOnlyRedirectHandler())
    with opener.open(url, timeout=30) as response:
        if urlsplit(response.geturl()).scheme.lower() != "https":
            fail("Model download redirected away from HTTPS.")
        with partial.open("wb") as handle:
            while chunk := response.read(1024 * 1024):
                handle.write(chunk)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def cmd_models_list(_: argparse.Namespace) -> None:
    snapshot = read_json(PROBE_DIR / "hardware_probe_latest.json", {})
    if not snapshot:
        snapshot = read_json(CONFIG_DIR / "hardware_probe_latest.json", {})
    support = snapshot.get("model_support", {})
    models = catalog()
    available = {model["id"]: model for model in models}
    for model in models:
        bucket = next(
            (name for name, ids in support.items() if model["id"] in ids),
            "not_probed",
        ).replace("_model_ids", "")
        status = "verified" if verified_model(model["id"], available) else "not installed"
        print(f"{model['id']}: {bucket}; {status}; {model['download_size_gb']} GB")


def download_model(model: dict[str, Any]) -> None:
    ensure_home()
    destination = MODELS_DIR / model["filename"]
    if destination.exists() and sha256(destination) == model["sha256"]:
        record_model_verification(model, destination)
        print(f"{model['display_name']} is already ready.")
        return
    url = model["download_url"]
    partial = destination.with_suffix(destination.suffix + ".part")
    print(f"Downloading {model['display_name']} ({model['download_size_gb']} GB)…")
    try:
        _download_to_partial(url, partial)
        if sha256(partial) != model["sha256"]:
            fail(f"Checksum verification failed for {model['filename']}")
        expected_size = int(model.get("size_bytes") or 0)
        if expected_size and partial.stat().st_size != expected_size:
            fail(f"Size verification failed for {model['filename']}")
        os.replace(partial, destination)
        record_model_verification(model, destination)
    finally:
        partial.unlink(missing_ok=True)


def record_model_verification(model: dict[str, Any], path: Path) -> None:
    manifest = read_json(MODEL_VERIFICATION_PATH, {})
    manifest[model["id"]] = {
        "path": str(path.resolve()),
        "filename": path.name,
        "revision": model["source_revision"],
        "sha256": model["sha256"],
        "size_bytes": path.stat().st_size,
        "verified_at": datetime.now(timezone.utc).isoformat(),
    }
    write_json(MODEL_VERIFICATION_PATH, manifest)


def verified_model(model_id: str, available: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    model = available.get(model_id)
    evidence = read_json(MODEL_VERIFICATION_PATH, {}).get(model_id, {})
    if not model or not isinstance(evidence, dict):
        return None
    path = MODELS_DIR / model["filename"]
    if not path.is_file() or evidence.get("path") != str(path.resolve()):
        return None
    if (
        evidence.get("sha256") != model["sha256"]
        or evidence.get("revision") != model["source_revision"]
        or evidence.get("size_bytes") != path.stat().st_size
    ):
        return None
    return model


def cmd_models_install(args: argparse.Namespace) -> None:
    available = {model["id"]: model for model in catalog()}
    primary_id = args.primary
    triage_id = args.triage
    if not primary_id or not triage_id:
        cmd_models_list(args)
        fail(
            "Choose both routes explicitly: hatch models install "
            "--primary <model-id> --triage <model-id>",
            2,
        )
    ids = list(dict.fromkeys((primary_id, triage_id)))
    unknown = set(ids) - set(available)
    if unknown:
        fail(f"Unknown model IDs: {', '.join(sorted(unknown))}")
    total = sum(available[model_id]["download_size_gb"] for model_id in ids)
    if not args.yes and input(f"Download about {total:.2f} GB? [y/N] ").lower() != "y":
        fail("Cancelled.", 2)
    for model_id in ids:
        download_model(available[model_id])
    intent = read_json(INTENT_PATH, {})
    intent.update({
        "schema_version": 2,
        "ai_mode": "local",
        "local_primary_model": primary_id,
        "local_triage_model": triage_id,
        "cloud_provider": None,
        "cloud_primary_model": None,
        "cloud_triage_model": None,
        "restart_required": True,
    })
    intent.pop("selected_model_ids", None)
    intent.pop("provider", None)
    intent.pop("provider_metadata", None)
    write_json(INTENT_PATH, intent)
    print("Models are ready. Run: hatch apply-ai-config")


def cmd_models_remove(args: argparse.Namespace) -> None:
    available = {model["id"]: model for model in catalog()}
    model = available.get(args.model_id)
    if model is None:
        fail(f"Unknown model ID: {args.model_id}")
    runtime = read_json(RUNTIME_PATH, {})
    intent = read_json(INTENT_PATH, {})
    active = args.model_id in {
        runtime.get("primary_model_id"),
        runtime.get("triage_model_id"),
        intent.get("local_primary_model"),
        intent.get("local_triage_model"),
        *intent.get("selected_model_ids", []),
    }
    if active and not (args.clear_ai or args.degrade or args.replace_with):
        fail("Model is active. Use --replace-with, --degrade, or --clear-ai.")
    if active:
        primary = intent.get("local_primary_model")
        triage = intent.get("local_triage_model")
        if args.replace_with:
            replacement = available.get(args.replace_with)
            if replacement is None:
                fail(f"Unknown replacement model ID: {args.replace_with}")
            if verified_model(args.replace_with, available) is None:
                fail("Replacement model is not checksum-verified.")
            if primary == args.model_id:
                primary = args.replace_with
            if triage == args.model_id:
                triage = args.replace_with
        if args.clear_ai:
            next_intent = {**intent, "schema_version": 2, "ai_mode": "none",
                           "local_primary_model": None, "local_triage_model": None,
                           "restart_required": True}
            next_runtime = base_runtime("not_configured")
        else:
            if not args.replace_with:
                primary = None if primary == args.model_id else primary
                triage = None if triage == args.model_id else triage
            if not primary and not triage:
                fail("No valid fallback remains; use --clear-ai.")
            next_intent = {**intent, "schema_version": 2, "ai_mode": "local",
                           "local_primary_model": primary, "local_triage_model": triage,
                           "restart_required": True}
            next_runtime = runtime_for_local(primary, triage)
        next_intent.pop("selected_model_ids", None)
        next_intent.pop("provider", None)
        next_intent.pop("provider_metadata", None)
        # Persist the safe replacement/fallback before deleting the file.
        write_json(INTENT_PATH, next_intent)
        write_json(RUNTIME_PATH, next_runtime)
    path = MODELS_DIR / model["filename"]
    if not args.yes and input(f"Remove {path.name}? [y/N] ").lower() != "y":
        fail("Cancelled.", 2)
    path.unlink(missing_ok=True)
    manifest = read_json(MODEL_VERIFICATION_PATH, {})
    manifest.pop(args.model_id, None)
    write_json(MODEL_VERIFICATION_PATH, manifest)
    print(f"Removed {model['display_name']}")


def runtime_for_local(primary_id: str | list[str], triage_id: str | None = None) -> dict[str, Any]:
    available = {model["id"]: model for model in catalog()}
    if isinstance(primary_id, list):
        ids = primary_id
        primary = next(
            (value for value in ids if available.get(value, {}).get("role") == "combined_capable_primary"),
            None,
        )
        triage = next(
            (value for value in ids if available.get(value, {}).get("role") == "triage"),
            None,
        )
    else:
        primary, triage = primary_id, triage_id
    primary_ready = verified_model(primary, available) if primary else None
    triage_ready = verified_model(triage, available) if triage else None
    if primary and primary_ready is None:
        fail(f"Primary model is not checksum-verified: {primary}")
    if triage and triage_ready is None:
        fail(f"Triage model is not checksum-verified: {triage}")
    if primary:
        combined = triage is None
        quality = "balanced_local" if "8b-" in primary else "compact_local"
        if combined:
            quality = "balanced_local_combined" if "8b-" in primary else "compact_local_combined"
        return {
            "schema_version": 1, "ai_mode": "local", "quality_mode": quality,
            "primary_model_id": primary, "triage_model_id": triage,
            "effective_routing": {"primary": primary, "triage": triage or primary},
            "provider": None,
            "feature_gates": {
                "cv_tailoring": True, "cover_letter_generation": True,
                "coach_interview_prep": True,
            },
            "warnings": ["Primary model is also serving triage tasks."] if combined else [],
        }
    if triage:
        return {
            "schema_version": 1, "ai_mode": "local", "quality_mode": "triage_only",
            "primary_model_id": None, "triage_model_id": triage,
            "effective_routing": {"primary": None, "triage": triage},
            "provider": None,
            "feature_gates": {
                "cv_tailoring": False, "cover_letter_generation": False,
                "coach_interview_prep": False,
            },
            "warnings": ["Quality-sensitive features are disabled in triage-only mode."],
        }
    fail("No selected, checksum-verified model files are ready.")


def cmd_apply(args: argparse.Namespace) -> None:
    ensure_home()
    intent = read_json(INTENT_PATH, {"ai_mode": "not_configured"})
    mode = intent.get("ai_mode", "not_configured")
    if mode == "local":
        runtime = runtime_for_local(
            intent.get("local_primary_model"), intent.get("local_triage_model")
        )
    elif mode == "cloud":
        provider = canonical_provider(intent.get("cloud_provider", intent.get("provider")))
        env_name = provider_env(provider)
        if not env_name or env_name not in read_env(SECRETS_PATH):
            fail(f"Cloud secret is missing. Run: hatch secrets set {provider}")
        primary = intent.get("cloud_primary_model")
        triage = intent.get("cloud_triage_model")
        if not primary or not triage:
            fail("Cloud primary and triage models must both be selected.")
        runtime = base_runtime("cloud", provider=provider, primary=primary, triage=triage)
    elif mode == "custom":
        runtime = base_runtime("custom")
    else:
        runtime = base_runtime("none" if mode == "none" else "not_configured")
    write_json(RUNTIME_PATH, runtime)
    restart = bool(getattr(args, "restart", False))
    intent["schema_version"] = 2
    if mode == "cloud":
        intent["cloud_provider"] = provider
    intent.pop("provider", None)
    intent.pop("provider_metadata", None)
    intent.pop("selected_model_ids", None)
    intent["restart_required"] = not restart
    write_json(INTENT_PATH, intent)
    print(f"Applied AI mode: {runtime['ai_mode']}")
    if restart:
        compose("up", ["-d", "--build"])
    elif not args.no_restart:
        print("Restart required. Run: hatch restart")


def base_runtime(
    mode: str,
    provider: str | None = None,
    primary: str | None = None,
    triage: str | None = None,
) -> dict[str, Any]:
    enabled = mode in {"cloud", "custom"}
    return {
        "schema_version": 1, "ai_mode": mode, "quality_mode": mode,
        "primary_model_id": None, "triage_model_id": None,
        "effective_routing": {"primary": primary, "triage": triage},
        "provider": provider,
        "feature_gates": {
            "cv_tailoring": enabled, "cover_letter_generation": enabled,
            "coach_interview_prep": enabled,
        },
        "warnings": [],
    }


def read_env(path: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                result[key] = value
    except FileNotFoundError:
        pass
    return result


def write_env(values: dict[str, str]) -> None:
    if any("\n" in key or "\n" in value for key, value in values.items()):
        fail("Secret values must not contain newlines.")
    SECRETS_PATH.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = SECRETS_PATH.with_suffix(".tmp")
    temporary.write_text("".join(f"{key}={value}\n" for key, value in sorted(values.items())))
    os.chmod(temporary, 0o600)
    os.replace(temporary, SECRETS_PATH)


def provider_env(provider: str) -> str:
    provider = canonical_provider(provider)
    try:
        return PROVIDERS[provider]
    except KeyError:
        fail(f"Unsupported provider: {provider}. Choose: {', '.join(sorted(PROVIDERS))}")


def canonical_provider(provider: str | None) -> str:
    value = (provider or "").strip().lower()
    return PROVIDER_ALIASES.get(value, value)


def cmd_provider_test(args: argparse.Namespace) -> None:
    provider = canonical_provider(args.provider)
    provider_env(provider)
    request = urllib.request.Request(
        "http://127.0.0.1:8000/api/setup/provider/test",
        data=json.dumps({"provider": provider}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        fail(f"Provider test could not reach the local Hatch backend: {type(exc).__name__}")
    status = str(result.get("status") or "unknown")
    if not result.get("ok"):
        fail("Provider test failed. Run hatch doctor for local diagnostics.")
    print(f"Provider test: {status}")


def cmd_secrets(args: argparse.Namespace) -> None:
    values = read_env(SECRETS_PATH)
    if args.secret_action == "status":
        for provider, env_name in sorted(PROVIDERS.items()):
            print(f"{provider}: {'configured' if values.get(env_name) else 'not configured'}")
    elif args.secret_action == "set":
        provider = canonical_provider(args.provider)
        env_name = provider_env(provider)
        value = getpass.getpass(f"{env_name}: ").strip()
        if not value or "\n" in value or "\r" in value:
            fail("Secret must be non-empty and contain no newlines.")
        values[env_name] = value
        write_env(values)
        print(f"{provider}: configured")
    elif args.secret_action == "unset":
        provider = canonical_provider(args.provider)
        env_name = provider_env(provider)
        if not args.yes and input(f"Remove {provider} secret? [y/N] ").lower() != "y":
            fail("Cancelled.", 2)
        values.pop(env_name, None)
        write_env(values)
        print(f"{provider}: removed")


def cmd_status(_: argparse.Namespace) -> None:
    runtime = read_json(RUNTIME_PATH, base_runtime("not_configured"))
    capabilities = read_backend_capabilities()
    result = run(["docker", "compose", *compose_files(), "ps", "--format", "json"], check=False, capture=True)
    print("Hatch status")
    print(f"Services: {'available' if result.returncode == 0 else 'stopped or unavailable'}")
    print(f"AI mode: {runtime.get('ai_mode', 'not_configured')}")
    print(f"Backend capability profile: {capabilities['profile']}")
    print(f"Local models: {sum(1 for model in catalog() if (MODELS_DIR / model['filename']).is_file())} ready")
    print("Optional backend capabilities:")
    enabled = set(capabilities["enabled"])
    print(f"  Browser automation: {'installed' if 'browser' in enabled else 'not installed'}")
    print(f"  Local embeddings: {'installed' if 'local-embeddings' in enabled else 'not installed'}")
    print(
        "  Perception/advanced coach extras: "
        f"{'installed' if 'perception' in enabled else 'not installed'}"
    )


def cmd_capabilities_list(_: argparse.Namespace) -> None:
    current = read_backend_capabilities()["profile"]
    print("Backend capability profiles:")
    print("  core              Smallest backend image. Recommended for most users.")
    print("  browser           Adds Playwright/browser automation for supported imports.")
    print("  local-embeddings  Adds local semantic embedding packages.")
    print("  full              Adds browser, local embeddings, perception, and advanced coach packages.")
    print("")
    print(f"Current profile: {current}")


def cmd_capabilities_status(_: argparse.Namespace) -> None:
    capabilities = read_backend_capabilities()
    profile = capabilities["profile"]
    enabled = set(capabilities["enabled"])
    print(f"Backend capability profile: {profile}")
    print(
        "Enabled backend packages: "
        f"{', '.join(capabilities['enabled']) if capabilities['enabled'] else 'none'}"
    )
    print("")
    print("Available optional backend capabilities:")
    print(f"  Browser automation: {'installed' if 'browser' in enabled else 'not installed'}")
    print(f"  Local embeddings: {'installed' if 'local-embeddings' in enabled else 'not installed'}")
    print(
        "  Perception/advanced coach extras: "
        f"{'installed' if 'perception' in enabled else 'not installed'}"
    )
    print("")
    print("Enable commands:")
    print("  hatch capabilities enable browser")
    print("  hatch capabilities enable local-embeddings")
    print("  hatch capabilities enable full")


def _confirm_capability_change(current: str, target: str, args: argparse.Namespace) -> None:
    if args.yes:
        return
    print(f"This will switch the backend capability profile from {current} to {target}.")
    print("It may download/build a larger backend image with optional backend dependencies.")
    if args.restart_all:
        print("The full selected stack will be recreated.")
    elif args.no_restart:
        print("Services will not be restarted until you run hatch start or hatch restart.")
    else:
        print("The frontend and local model services will not be restarted.")
    if input("Continue? [y/N] ").lower() != "y":
        fail("Cancelled.", 2)


def cmd_capabilities_enable(args: argparse.Namespace) -> None:
    profile = args.profile
    if profile not in BACKEND_PROFILE_ENABLED:
        fail(
            "Unsupported backend capability profile: "
            f"{profile}. Choose: {', '.join(BACKEND_PROFILE_ENABLED)}"
        )
    current = read_backend_capabilities()["profile"]
    _confirm_capability_change(current, profile, args)
    write_backend_capabilities(profile, updated_by="hatch_cli")
    print(f"Backend capability profile set to: {profile}")
    if args.no_restart:
        print("Restart required. Run: hatch restart")
        return
    if args.restart_all:
        print("Recreating selected Hatch stack...")
        compose("up", ["-d", "--build"])
    else:
        print("Recreating backend with selected capability profile...")
        compose("up", ["-d", "--build", "backend"])
    cmd_capabilities_status(args)


def cmd_capabilities_disable(args: argparse.Namespace) -> None:
    args.profile = "core"
    cmd_capabilities_enable(args)


def cmd_doctor(args: argparse.Namespace) -> None:
    running = docker_running()
    engine = record_container_engine()
    suffix = "" if running else " (not checked: container engine not running)"
    print(f"Container engine: {engine}{suffix}")
    checks = {
        "Docker installed": shutil.which("docker") is not None,
        "Docker running": running,
        "Docker Compose": compose_available(),
        "Install directory": ROOT.exists(),
        "Config directory": CONFIG_DIR.exists(),
        "Profile": (ROOT / "data" / "profile.yaml").exists(),
    }
    for label, passed in checks.items():
        print(f"{label}: {'OK' if passed else 'needs attention'}")
    if engine == "podman-rootless":
        foreign = foreign_owned_paths()
        if foreign:
            print("Files not owned by the current user:")
            for path in foreign:
                print(f"  {path}")
            command = "podman unshare chown -R 0:0 " + " ".join(
                shlex.quote(str(path)) for path in foreign
            )
            print(f"Repair: {command}")
            approved = getattr(args, "yes", False)
            if not approved:
                try:
                    approved = input("Repair ownership now? [y/N] ").strip().lower() in {
                        "y",
                        "yes",
                    }
                except EOFError:
                    approved = False
            if approved:
                try:
                    repair_ownership(foreign, assume_yes=True)
                except subprocess.CalledProcessError:
                    print(
                        "Ownership repair failed; run the command above manually and check for files owned by root.",
                        file=sys.stderr,
                    )
                    raise SystemExit(1)
    if not all(checks.values()):
        raise SystemExit(1)


def _is_release_tag(tag: str) -> bool:
    parts = tag.removeprefix("v").split(".")
    return tag.startswith("v") and len(parts) == 3 and all(part.isdigit() for part in parts)


def _detached_release_tag() -> str | None:
    head = run(["git", "symbolic-ref", "-q", "HEAD"], check=False, capture=True)
    if head.returncode == 0:
        return None
    tag = run(["git", "describe", "--tags", "--exact-match"], check=False, capture=True)
    value = tag.stdout.strip()
    if tag.returncode == 0 and _is_release_tag(value):
        return value
    fail("Managed checkout is detached but not on a release tag; reinstall or check out main.")
    return None


def _tag_key(tag: str) -> tuple[int, int, int]:
    major, minor, patch = tag.removeprefix("v").split(".")
    return int(major), int(minor), int(patch)


def _release_tags(*, fetch: bool) -> list[str]:
    if fetch:
        run(["git", "fetch", "--tags", "--force"])
    tags = run(["git", "tag", "--list", "v[0-9]*"], capture=True).stdout.splitlines()
    return sorted({tag for tag in tags if _is_release_tag(tag)}, key=_tag_key)


def _target_tag(current: str, tags: list[str], requested: str | None) -> str:
    if requested is not None:
        if not _is_release_tag(requested):
            fail("--to requires a vX.Y.Z release tag.")
        if requested not in tags:
            fail(f"--to release tag is not available: {requested}.")
        if _tag_key(requested) < _tag_key(current):
            fail(f"Refusing to downgrade from {current} to {requested}.")
        return requested
    major = _tag_key(current)[0]
    candidates = [tag for tag in tags if _tag_key(tag)[0] == major]
    return max(candidates, key=_tag_key) if candidates else current


def _newer_major_notice(current: str, tags: list[str]) -> str | None:
    current_major = _tag_key(current)[0]
    newer = [tag for tag in tags if _tag_key(tag)[0] > current_major]
    if not newer:
        return None
    notice = max(newer, key=_tag_key)
    return (
        f"{notice} is available. It is a major release; read its upgrade notes, "
        f"then run hatch update --to {notice}."
    )


def cmd_update(args: argparse.Namespace) -> None:
    install = read_json(INSTALL_PATH, {})
    source = Path(install.get("source_dir", ROOT)).resolve()
    if source != ROOT or not install.get("managed", False):
        fail("This is not a managed easy-install checkout. Update it manually.")
    dirty = run(["git", "status", "--porcelain"], capture=True).stdout.strip()
    if dirty:
        fail("Managed checkout has uncommitted changes; update refused.")
    requested = getattr(args, "to", None)
    tag_checkout = _detached_release_tag()
    if requested is not None and tag_checkout is None:
        fail("--to is only available for tag installs.")
    if args.dry_run:
        profile = read_backend_capabilities()["profile"]
        if tag_checkout:
            tags = _release_tags(fetch=False)
            target = _target_tag(tag_checkout, tags, requested)
            if target == tag_checkout and requested is None:
                print(f"Already on the newest v{_tag_key(tag_checkout)[0]} release ({tag_checkout}).")
                notice = _newer_major_notice(tag_checkout, tags)
                if notice:
                    print(notice)
            else:
                print(
                    f"Would update to {target} based on local tags after backing up "
                    f"config/data and validating Compose for backend profile '{profile}'."
                )
        else:
            print(
                "Would back up config/data, fetch the configured branch, validate "
                f"Compose for backend profile '{profile}', and restart services."
            )
        return

    if tag_checkout:
        tags = _release_tags(fetch=True)
        target = _target_tag(tag_checkout, tags, requested)
        if target == tag_checkout:
            print(f"Already on the newest v{_tag_key(tag_checkout)[0]} release ({tag_checkout}).")
            if requested is None:
                notice = _newer_major_notice(tag_checkout, tags)
                if notice:
                    print(notice)
            return
    else:
        target = None

    backup = BACKUPS_DIR / f"update-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    backup.mkdir(parents=True, mode=0o700)
    for path in (CONFIG_DIR, ROOT / "data"):
        if path.exists():
            shutil.copytree(path, backup / path.name, dirs_exist_ok=True)
    if tag_checkout and target is not None:
        run(["git", "checkout", "--detach", target])
        current_major = _tag_key(tag_checkout)[0]
        newer_major = [
            tag for tag in tags if _tag_key(tag)[0] > current_major
        ] if requested is None else []
        if newer_major:
            notice = max(newer_major, key=_tag_key)
            print(
                f"{notice} is available. It is a major release; read its upgrade notes, "
                f"then run hatch update --to {notice}."
            )
    else:
        run(["git", "fetch", "--all", "--tags"])
        run(["git", "pull", "--ff-only"])
    record_container_engine()
    run(["docker", "compose", *compose_files(), "config", "--quiet"])
    if not args.no_restart:
        compose("up", ["-d", "--build"])


def _has_symlink_below_home(candidate: Path) -> bool:
    home = Path.home().expanduser()
    home_resolved = home.resolve()
    absolute = candidate if candidate.is_absolute() else candidate.absolute()
    for base in (home, home_resolved):
        try:
            relative = absolute.relative_to(base)
        except ValueError:
            continue
        current = base
        for part in relative.parts:
            current /= part
            if current.is_symlink():
                return True
        return False
    return absolute.is_symlink()


def _validate_purge_target(path: Path) -> None:
    candidate = Path(path).expanduser()
    resolved = candidate.resolve()
    home = Path.home().resolve()
    root = ROOT.resolve()
    if home.is_relative_to(resolved) or root.is_relative_to(resolved):
        fail("Refusing to purge an unsafe HATCH_HOME location.")
    if _has_symlink_below_home(candidate):
        fail("Refusing to purge an unsafe HATCH_HOME location.")


def cmd_uninstall(args: argparse.Namespace) -> None:
    run(["docker", "compose", *compose_files(), "down"], check=False)
    shim = HATCH_HOME / "bin" / ("hatch.cmd" if os.name == "nt" else "hatch")
    shim.unlink(missing_ok=True)
    purge = any((args.purge_config, args.purge_models, args.purge_secrets, args.purge_data, args.purge_all))
    if purge:
        _validate_purge_target(HATCH_HOME_INPUT)
    if not purge:
        print(f"Hatch services removed. User data preserved at {HATCH_HOME}")
        return
    if not args.yes:
        if input(f"Type DELETE HATCH DATA to remove selected data under {HATCH_HOME}: ") != "DELETE HATCH DATA":
            fail("Confirmation did not match.", 2)
    if args.purge_all:
        shutil.rmtree(HATCH_HOME)
        return
    if args.purge_models:
        shutil.rmtree(MODELS_DIR, ignore_errors=True)
    if args.purge_secrets:
        SECRETS_PATH.unlink(missing_ok=True)
    if args.purge_config:
        for path in CONFIG_DIR.glob("*"):
            if path != SECRETS_PATH:
                path.unlink(missing_ok=True)
    if args.purge_data:
        shutil.rmtree(ROOT / "data", ignore_errors=True)


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="hatch")
    sub = root.add_subparsers(dest="command", required=True)
    for name in ("start", "stop", "restart", "logs", "status", "probe"):
        sub.add_parser(name)
    doctor = sub.add_parser("doctor")
    doctor.add_argument("--yes", action="store_true")
    apply_parser = sub.add_parser("apply-ai-config")
    apply_parser.add_argument("--yes", action="store_true")
    restart = apply_parser.add_mutually_exclusive_group()
    restart.add_argument("--restart", action="store_true")
    restart.add_argument("--no-restart", action="store_true")
    models = sub.add_parser("models")
    models_sub = models.add_subparsers(dest="models_action", required=True)
    models_sub.add_parser("list")
    install = models_sub.add_parser("install")
    install.add_argument("--primary")
    install.add_argument("--triage")
    install.add_argument("--yes", action="store_true")
    remove = models_sub.add_parser("remove")
    remove.add_argument("model_id")
    removal = remove.add_mutually_exclusive_group()
    removal.add_argument("--clear-ai", action="store_true")
    removal.add_argument("--degrade", action="store_true")
    removal.add_argument("--replace-with")
    remove.add_argument("--yes", action="store_true")
    secrets = sub.add_parser("secrets")
    secrets_sub = secrets.add_subparsers(dest="secret_action", required=True)
    secrets_sub.add_parser("status")
    set_secret = secrets_sub.add_parser("set")
    set_secret.add_argument("provider")
    unset_secret = secrets_sub.add_parser("unset")
    unset_secret.add_argument("provider")
    unset_secret.add_argument("--yes", action="store_true")
    provider = sub.add_parser("provider")
    provider_sub = provider.add_subparsers(dest="provider_action", required=True)
    provider_test = provider_sub.add_parser("test")
    provider_test.add_argument("provider", choices=sorted(PROVIDERS))
    update = sub.add_parser("update")
    update.add_argument("--dry-run", action="store_true")
    update.add_argument("--no-restart", action="store_true")
    update.add_argument("--to")
    capabilities = sub.add_parser("capabilities")
    capabilities_sub = capabilities.add_subparsers(dest="capabilities_action", required=True)
    capabilities_sub.add_parser("list")
    capabilities_sub.add_parser("status")
    enable = capabilities_sub.add_parser("enable")
    enable.add_argument("profile", choices=sorted(BACKEND_PROFILE_ENABLED))
    enable.add_argument("--yes", action="store_true")
    enable_restart = enable.add_mutually_exclusive_group()
    enable_restart.add_argument("--no-restart", action="store_true")
    enable_restart.add_argument("--restart-all", action="store_true")
    disable = capabilities_sub.add_parser("disable")
    disable.add_argument("--yes", action="store_true")
    disable_restart = disable.add_mutually_exclusive_group()
    disable_restart.add_argument("--no-restart", action="store_true")
    disable_restart.add_argument("--restart-all", action="store_true")
    uninstall = sub.add_parser("uninstall")
    uninstall.add_argument("--yes", action="store_true")
    uninstall.add_argument("--purge-config", action="store_true")
    uninstall.add_argument("--purge-models", action="store_true")
    uninstall.add_argument("--purge-secrets", action="store_true")
    uninstall.add_argument("--purge-data", action="store_true")
    uninstall.add_argument("--purge-all", action="store_true")
    return root


def main() -> None:
    args = parser().parse_args()
    ensure_home()
    if args.command == "start":
        compose("up", ["-d", "--build"])
    elif args.command == "stop":
        compose("down")
    elif args.command == "restart":
        compose("up", ["-d", "--build", "--force-recreate"])
    elif args.command == "logs":
        compose("logs", ["-f"])
    elif args.command == "status":
        cmd_status(args)
    elif args.command == "doctor":
        cmd_doctor(args)
    elif args.command == "probe":
        cmd_probe(args)
    elif args.command == "models":
        {
            "list": cmd_models_list,
            "install": cmd_models_install,
            "remove": cmd_models_remove,
        }[args.models_action](args)
    elif args.command == "apply-ai-config":
        cmd_apply(args)
    elif args.command == "secrets":
        cmd_secrets(args)
    elif args.command == "provider":
        cmd_provider_test(args)
    elif args.command == "update":
        cmd_update(args)
    elif args.command == "capabilities":
        {
            "list": cmd_capabilities_list,
            "status": cmd_capabilities_status,
            "enable": cmd_capabilities_enable,
            "disable": cmd_capabilities_disable,
        }[args.capabilities_action](args)
    elif args.command == "uninstall":
        cmd_uninstall(args)


if __name__ == "__main__":
    main()
