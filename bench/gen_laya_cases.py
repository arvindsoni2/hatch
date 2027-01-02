"""Generate cached Laya fit-training and grounding benchmark cases with a remote teacher."""
from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import re
import sys
from typing import Any, Literal

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from bench.case_schema import FitExpected, Provenance, StrictModel  # noqa: E402
from bench.gen_cases import (  # noqa: E402
    INDUSTRY_PROFILES,
    _fit_job_input,
    _fit_profile,
    _job_fields,
    _parse_teacher_json,
    _require_text,
    load_candidate,
)
from bench.remote_client import OpenAICompatibleClient, RemoteClientError  # noqa: E402

PROMPTS_DIR = _REPO_ROOT / "bench" / "prompts"
CASES_DIR = _REPO_ROOT / "bench" / "cases"
CANDIDATES_DIR = CASES_DIR / "candidates"

FIT_TRAIN_FILENAME = "laya_fit_train.jsonl"
FIT_TEST_FILENAME = "fit.jsonl"
GROUNDING_FILENAME = "grounding_pairs.jsonl"

FIT_ROWS_PER_INDUSTRY = 24
FIT_MIN_ROWS = 200
FIT_MIN_INDUSTRIES = 8
GROUNDING_GROUNDED_COUNT = 32
GROUNDING_FABRICATED_TYPES = (
    "invented_employer",
    "invented_number",
    "invented_skill",
    "inflated_scope",
)
GROUNDING_PAIRS_PER_TYPE = 8
GROUNDING_MIN_PAIRS = 60

STYLES = (
    "concise startup",
    "formal enterprise",
    "public-sector structured",
    "agency contract",
    "research-led scale-up",
    "regional SME",
)

_NUMERIC_RE = re.compile(
    r"(?:[£$€¥]\s?[\d,]+(?:\.\d+)?\s?[KMBkm]?|"
    r"\b\d[\d,]*(?:\.\d+)?\s?(?:%|[KMBkm]\b|\+)?)"
)


def numeric_tokens(text: str) -> list[str]:
    """Return normalised numeric tokens in text (order preserved, unique)."""
    tokens: list[str] = []
    for match in _NUMERIC_RE.finditer(text):
        token = normalise_numeric_token(match.group(0))
        if token and token not in tokens:
            tokens.append(token)
    return tokens


def normalise_numeric_token(token: str) -> str:
    value = token.strip().casefold().replace(",", "").replace(" ", "")
    value = re.sub(r"^[£$€¥]", "", value)
    value = value.rstrip("+")
    return value


def missing_numeric_tokens(bullet: str, master_evidence: str) -> list[str]:
    """Numeric tokens in the bullet that are absent from the master evidence."""
    evidence_tokens = set(numeric_tokens(master_evidence))
    return [token for token in numeric_tokens(bullet) if token not in evidence_tokens]


def _normalise_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().casefold()


class LayaFitRow(StrictModel):
    case_id: str
    job: Literal["fit"] = "fit"
    industry: str
    locale: Literal["uk", "us"]
    candidate_id: str
    inputs: dict[str, Any]
    expected: FitExpected
    provenance: Provenance


class GroundingPair(StrictModel):
    pair_id: str
    industry: str
    locale: Literal["uk", "us"]
    inputs: dict[str, str]
    expected: dict[str, str]
    provenance: Provenance


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{line_number}: {exc}") from exc
    return rows


def _write_jsonl(path: Path, rows: list[StrictModel]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(rows, key=lambda row: row.case_id if hasattr(row, "case_id") else row.pair_id)
    path.write_text(
        "".join(json.dumps(row.model_dump(mode="json"), ensure_ascii=False) + "\n" for row in ordered),
        encoding="utf-8",
    )


def _test_fit_rows(test_fit_path: Path) -> list[dict[str, Any]]:
    rows = _load_jsonl(test_fit_path)
    if not rows:
        raise FileNotFoundError(f"fit test set not found or empty: {test_fit_path}")
    return rows


def _job_from_case(case: dict[str, Any]) -> dict[str, Any]:
    inputs = case.get("inputs", {})
    job = inputs.get("job") if isinstance(inputs, dict) else None
    return job if isinstance(job, dict) else {}


def fit_overlap_reasons(row: dict[str, Any], test_row: dict[str, Any]) -> list[str]:
    """Reasons a fit advert overlaps a held-out fit test case."""
    reasons: list[str] = []
    if row.get("case_id") == test_row.get("case_id"):
        reasons.append("case_id")
    row_job = _job_from_case(row)
    test_job = _job_from_case(test_row)
    if not row_job or not test_job:
        return reasons
    if _normalise_text(str(row_job.get("description", ""))) == _normalise_text(
        str(test_job.get("description", ""))
    ):
        reasons.append("description")
    row_title_company = (
        _normalise_text(str(row_job.get("title", ""))),
        _normalise_text(str(row_job.get("company", ""))),
    )
    test_title_company = (
        _normalise_text(str(test_job.get("title", ""))),
        _normalise_text(str(test_job.get("company", ""))),
    )
    if row_title_company == test_title_company:
        reasons.append("title_company")
    return reasons


def check_fit_train_invariants(
    cases: list[LayaFitRow | dict[str, Any]],
    test_cases: list[dict[str, Any]],
    *,
    candidates_dir: Path = CANDIDATES_DIR,
) -> None:
    """Check balance, industry/candidate coverage, uniqueness and test-set disjointness."""
    parsed = [case if isinstance(case, LayaFitRow) else LayaFitRow.model_validate(case) for case in cases]
    if len(parsed) < FIT_MIN_ROWS:
        raise ValueError(f"laya_fit_train needs at least {FIT_MIN_ROWS} rows; got {len(parsed)}")
    labels = [case.expected.label for case in parsed]
    if labels.count("good") != labels.count("poor"):
        raise ValueError(
            f"laya_fit_train must be balanced good/poor; got "
            f"{labels.count('good')} good / {labels.count('poor')} poor"
        )
    industries = {case.industry for case in parsed}
    if len(industries) < FIT_MIN_INDUSTRIES:
        raise ValueError(
            f"laya_fit_train needs at least {FIT_MIN_INDUSTRIES} industries; got {len(industries)}"
        )
    expected_candidates = {path.stem for path in sorted(candidates_dir.glob("cand-*.json"))}
    if expected_candidates and {case.candidate_id for case in parsed} != expected_candidates:
        raise ValueError(
            "laya_fit_train must use the existing synthetic candidates: "
            f"missing={sorted(expected_candidates - {case.candidate_id for case in parsed})}, "
            f"extra={sorted({case.candidate_id for case in parsed} - expected_candidates)}"
        )
    case_ids = [case.case_id for case in parsed]
    if len(set(case_ids)) != len(case_ids):
        raise ValueError("laya_fit_train contains duplicate case_ids")

    seen_descriptions: dict[str, str] = {}
    seen_title_company: dict[tuple[str, str], str] = {}
    for case in parsed:
        job = _job_from_case(case.model_dump(mode="json"))
        description_key = _normalise_text(str(job.get("description", "")))
        if description_key in seen_descriptions:
            raise ValueError(
                f"laya_fit_train has duplicate advert description: "
                f"{case.case_id} and {seen_descriptions[description_key]}"
            )
        seen_descriptions[description_key] = case.case_id
        title_company = (
            _normalise_text(str(job.get("title", ""))),
            _normalise_text(str(job.get("company", ""))),
        )
        if title_company in seen_title_company:
            raise ValueError(
                f"laya_fit_train repeats title/company: "
                f"{case.case_id} and {seen_title_company[title_company]}"
            )
        seen_title_company[title_company] = case.case_id
        for test_case in test_cases:
            reasons = fit_overlap_reasons(case.model_dump(mode="json"), test_case)
            if reasons:
                raise ValueError(
                    f"laya_fit_train case {case.case_id} overlaps held-out fit case "
                    f"{test_case.get('case_id')} on {', '.join(reasons)}"
                )


def check_grounding_invariants(pairs: list[GroundingPair | dict[str, Any]]) -> None:
    """Check grounding pair balance, fabrication-type mix and number absence."""
    parsed = [
        pair if isinstance(pair, GroundingPair) else GroundingPair.model_validate(pair)
        for pair in pairs
    ]
    if len(parsed) < GROUNDING_MIN_PAIRS:
        raise ValueError(f"grounding_pairs needs at least {GROUNDING_MIN_PAIRS} pairs; got {len(parsed)}")
    grounded = sum(1 for pair in parsed if pair.expected["label"] == "grounded")
    fabricated = len(parsed) - grounded
    if grounded != fabricated:
        raise ValueError(
            f"grounding_pairs must be half grounded and half fabricated; got {grounded}/{fabricated}"
        )
    type_counts: dict[str, int] = {}
    pair_ids: list[str] = []
    seen_bullets: set[str] = set()
    for pair in parsed:
        pair_ids.append(pair.pair_id)
        label = pair.expected["label"]
        fabrication_type = pair.expected["fabrication_type"]
        if label == "grounded" and fabrication_type != "grounded":
            raise ValueError(f"{pair.pair_id}: grounded label needs grounded fabrication_type")
        if label == "fabricated":
            if fabrication_type not in GROUNDING_FABRICATED_TYPES:
                raise ValueError(f"{pair.pair_id}: unknown fabrication_type {fabrication_type!r}")
        type_counts[fabrication_type] = type_counts.get(fabrication_type, 0) + 1
        evidence = pair.inputs.get("master_evidence", "")
        bullet = pair.inputs.get("bullet", "")
        if not evidence.strip() or not bullet.strip():
            raise ValueError(f"{pair.pair_id}: master_evidence and bullet must be non-empty")
        bullet_key = _normalise_text(bullet)
        if bullet_key in seen_bullets:
            raise ValueError(f"{pair.pair_id}: duplicate bullet text")
        seen_bullets.add(bullet_key)
        missing = missing_numeric_tokens(bullet, evidence)
        if label == "grounded" and missing:
            raise ValueError(
                f"{pair.pair_id}: grounded bullet has numbers absent from evidence: {missing}"
            )
        if fabrication_type == "invented_number" and not missing:
            raise ValueError(
                f"{pair.pair_id}: invented_number bullet has no number absent from master_evidence"
            )
    if len(set(pair_ids)) != len(pair_ids):
        raise ValueError("grounding_pairs contains duplicate pair_ids")
    for fabrication_type in GROUNDING_FABRICATED_TYPES:
        if type_counts.get(fabrication_type, 0) < 1:
            raise ValueError(f"grounding_pairs is missing fabrication type {fabrication_type!r}")


def build_fit_slots(
    *,
    candidates_dir: Path = CANDIDATES_DIR,
    test_fit_rows: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Deterministic fit-training generation slots across the 10 synthetic candidates."""
    test_rows = test_fit_rows or []
    test_companies = sorted(
        {
            str(_job_from_case(row).get("company", "")).strip()
            for row in test_rows
            if str(_job_from_case(row).get("company", "")).strip()
        }
    )
    slots: list[dict[str, Any]] = []
    for profile in INDUSTRY_PROFILES:
        candidate = load_candidate(profile["candidate_id"], candidates_dir)
        candidate_profile = _fit_profile(candidate, profile["locale"])
        candidate_companies = [
            str(item.get("company", "")).strip()
            for item in candidate.get("experience", [])
            if isinstance(item, dict) and str(item.get("company", "")).strip()
        ]
        avoid_companies = sorted(set(test_companies) | set(candidate_companies))
        for local_index in range(FIT_ROWS_PER_INDUSTRY):
            label = "good" if local_index % 2 == 0 else "poor"
            style = STYLES[(local_index // 2 + len(slots)) % len(STYLES)]
            role_title = profile["roles"][(local_index // 2) % len(profile["roles"])]
            slot: dict[str, Any] = {
                "case_id": f"laya-fit-{len(slots) + 1:03d}",
                "job": "fit",
                "industry": profile["industry"],
                "locale": profile["locale"],
                "candidate_id": profile["candidate_id"],
                "candidate_profile": candidate_profile,
                "assigned_label": label,
                "style": style,
                "avoid_companies": avoid_companies,
                "role_title_hint": role_title,
            }
            if label == "good":
                slot["reason"] = (
                    f"Good fit for {profile['roles'][0]}: matches target role, primary skills, "
                    "compensation and location preferences."
                )
                slot["construction"] = (
                    "Write a good-fit advert for the candidate profile. The title must match "
                    f"one of the target roles (prefer {role_title}). The description must "
                    f"require at least three of the primary skills "
                    f"({', '.join(candidate_profile['skills']['primary'])}), stay within the "
                    f"compensation range {candidate_profile['compensation']['currency']} "
                    f"{candidate_profile['compensation']['min_rate']}-"
                    f"{candidate_profile['compensation']['max_rate']} "
                    f"({candidate_profile['compensation']['rate_type']}), and use a location "
                    "and work pattern compatible with the candidate's locations. Do not "
                    "require skills or qualifications the candidate lacks."
                )
            else:
                poor_kind = (local_index // 2) % 2
                if poor_kind == 0:
                    slot["reason"] = (
                        f"Poor fit: requires {profile['missing_skill']} in a "
                        f"{profile['mismatch_role']} role outside the candidate's target roles."
                    )
                    slot["construction"] = (
                        "Write a poor-fit advert for the candidate profile. The title must be "
                        f"{profile['mismatch_role']} and the description must require "
                        f"{profile['missing_skill']} in a different sector. Do not mention "
                        "the candidate's target roles or primary skills as requirements or "
                        "responsibilities."
                    )
                else:
                    slot["reason"] = (
                        "Poor fit: core role requires three specific capabilities the candidate "
                        "does not have."
                    )
                    slot["construction"] = (
                        "Write a poor-fit advert for the candidate profile in the same broad "
                        f"industry. The title may be an adjacent senior role (for example "
                        f"{role_title} or a neighbouring title), but the description must "
                        "require at least three specific, realistic tools, methods or "
                        "qualifications that do not appear anywhere in the candidate's skills, "
                        "and must state that the role is focused on those missing capabilities "
                        "rather than the candidate's primary skills. Do not list the "
                        "candidate's primary or secondary skills as required or desired."
                    )
            slots.append(slot)
    return slots


def build_grounding_slots() -> list[dict[str, Any]]:
    """Deterministic grounding pair slots: half grounded, half four fabricated kinds."""
    total = GROUNDING_GROUNDED_COUNT + GROUNDING_PAIRS_PER_TYPE * len(GROUNDING_FABRICATED_TYPES)
    slots: list[dict[str, Any]] = []
    for index in range(total):
        profile = INDUSTRY_PROFILES[index % len(INDUSTRY_PROFILES)]
        if index % 2 == 0:
            pair_kind = "grounded"
            fabrication_type = "grounded"
        else:
            pair_kind = "fabricated"
            fabrication_type = GROUNDING_FABRICATED_TYPES[((index // 2) % len(GROUNDING_FABRICATED_TYPES))]
        role_title = profile["roles"][(index // len(INDUSTRY_PROFILES)) % len(profile["roles"])]
        slots.append(
            {
                "pair_id": f"grounding-{index + 1:02d}",
                "industry": profile["industry"],
                "locale": profile["locale"],
                "role_title": role_title,
                "skills": list(profile["keywords"][:4]),
                "pair_kind": pair_kind,
                "fabrication_type": fabrication_type,
                "style": STYLES[index % len(STYLES)],
            }
        )
    return slots


def build_fit_case(
    slot: dict[str, Any],
    teacher_output: dict[str, Any],
    *,
    teacher_model: str,
    teacher_prompt: str,
    teacher_prompt_sha256: str,
    generated_at: str,
    candidates_dir: Path = CANDIDATES_DIR,
    test_fit_rows: list[dict[str, Any]] | None = None,
) -> LayaFitRow:
    fields = _job_fields(teacher_output)
    description = fields["description"]
    if len(description) < 200:
        raise ValueError("description must be at least 200 characters")
    candidate = load_candidate(slot["candidate_id"], candidates_dir)
    inputs = {
        "job": _fit_job_input(slot, fields),
        "profile": _fit_profile(candidate, slot["locale"]),
    }
    payload = {
        "case_id": slot["case_id"],
        "job": "fit",
        "industry": slot["industry"],
        "locale": slot["locale"],
        "candidate_id": slot["candidate_id"],
        "inputs": inputs,
        "expected": {"label": slot["assigned_label"], "reason": slot["reason"]},
        "provenance": {
            "teacher_model": teacher_model,
            "teacher_prompt": teacher_prompt,
            "teacher_prompt_sha256": teacher_prompt_sha256,
            "generated_at": generated_at,
        },
    }
    for test_case in test_fit_rows or []:
        reasons = fit_overlap_reasons(payload, test_case)
        if reasons:
            raise ValueError(
                f"advert overlaps held-out fit case {test_case.get('case_id')} on "
                f"{', '.join(reasons)}"
            )
    return LayaFitRow.model_validate(payload)


def build_grounding_pair(
    slot: dict[str, Any],
    teacher_output: dict[str, Any],
    *,
    teacher_model: str,
    teacher_prompt: str,
    teacher_prompt_sha256: str,
    generated_at: str,
) -> GroundingPair:
    evidence = _require_text(teacher_output, "master_evidence")
    bullet = _require_text(teacher_output, "bullet")
    if _normalise_text(evidence) == _normalise_text(bullet):
        raise ValueError("bullet must not be identical to master_evidence")
    missing = missing_numeric_tokens(bullet, evidence)
    if slot["pair_kind"] == "grounded" and missing:
        raise ValueError(
            f"grounded bullet contains numbers absent from master_evidence: {missing}"
        )
    if slot["fabrication_type"] == "invented_number" and not missing:
        raise ValueError(
            "invented_number bullet must contain at least one number absent from master_evidence"
        )
    payload = {
        "pair_id": slot["pair_id"],
        "industry": slot["industry"],
        "locale": slot["locale"],
        "inputs": {"master_evidence": evidence, "bullet": bullet},
        "expected": {
            "label": slot["pair_kind"],
            "fabrication_type": slot["fabrication_type"],
        },
        "provenance": {
            "teacher_model": teacher_model,
            "teacher_prompt": teacher_prompt,
            "teacher_prompt_sha256": teacher_prompt_sha256,
            "generated_at": generated_at,
        },
    }
    return GroundingPair.model_validate(payload)


def _teacher_prompt(slot: dict[str, Any], prompt_text: str) -> str:
    return (
        prompt_text.rstrip()
        + "\n\nSLOT SPECIFICATION:\n"
        + json.dumps(slot, indent=2, sort_keys=True, ensure_ascii=False)
    )


@dataclass
class GenerationStats:
    dataset: str
    generated: int = 0
    skipped: int = 0
    retried: int = 0
    attempts: int = 0
    errors: list[str] = field(default_factory=list)


async def _generate_one(
    slot: dict[str, Any],
    *,
    dataset: str,
    client: Any,
    prompt_text: str,
    teacher_model: str,
    teacher_prompt: str,
    teacher_prompt_sha256: str,
    max_attempts: int,
    retry_delay: float,
    candidates_dir: Path,
    test_fit_rows: list[dict[str, Any]],
    semaphore: asyncio.Semaphore,
    initial_error: str | None = None,
) -> tuple[StrictModel | None, int, str | None]:
    error_text: str | None = initial_error
    attempts_used = 0
    for attempt in range(1, max_attempts + 1):
        attempts_used = attempt
        attempt_slot = dict(slot)
        if error_text:
            attempt_slot["previous_attempt_error"] = error_text
        prompt = _teacher_prompt(attempt_slot, prompt_text)
        try:
            async with semaphore:
                content = await client.chat_completion(
                    [{"role": "user", "content": prompt}],
                    max_tokens=4096,
                )
            data = _parse_teacher_json(content)
            generated_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            if dataset == "fit_train":
                row = build_fit_case(
                    slot,
                    data,
                    teacher_model=teacher_model,
                    teacher_prompt=teacher_prompt,
                    teacher_prompt_sha256=teacher_prompt_sha256,
                    generated_at=generated_at,
                    candidates_dir=candidates_dir,
                    test_fit_rows=test_fit_rows,
                )
            elif dataset == "grounding":
                row = build_grounding_pair(
                    slot,
                    data,
                    teacher_model=teacher_model,
                    teacher_prompt=teacher_prompt,
                    teacher_prompt_sha256=teacher_prompt_sha256,
                    generated_at=generated_at,
                )
            else:
                raise ValueError(f"unknown dataset: {dataset}")
            return row, attempts_used, None
        except Exception as exc:  # noqa: BLE001
            error_text = f"{type(exc).__name__}: {exc}"
            if attempt < max_attempts and retry_delay > 0:
                await asyncio.sleep(retry_delay)
    return None, attempts_used, error_text


def _duplicate_repair_slots(
    dataset: str,
    slots: list[dict[str, Any]],
    resolved: dict[str, StrictModel],
) -> list[tuple[dict[str, Any], str]]:
    """Find slots whose resolved row duplicates an earlier row's key."""
    id_field = "case_id" if dataset == "fit_train" else "pair_id"
    seen: set[Any] = set()
    repairs: list[tuple[dict[str, Any], str]] = []
    for slot in slots:
        row = resolved.get(slot[id_field])
        if row is None:
            continue
        if dataset == "fit_train":
            job = _job_from_case(row.model_dump(mode="json"))
            keys: list[Any] = [
                ("title_company", _normalise_text(str(job.get("title", ""))), _normalise_text(str(job.get("company", "")))),
                ("description", _normalise_text(str(job.get("description", "")))),
            ]
        else:
            keys = [("bullet", _normalise_text(row.inputs["bullet"]))]
        duplicate = next((key for key in keys if key in seen), None)
        if duplicate is not None:
            reason = (
                "previous output duplicated another row ("
                + str(duplicate[0])
                + "); invent a different company, wording and details"
            )
            repairs.append((slot, reason))
        seen.update(keys)
    return repairs


async def generate_dataset(
    dataset: str,
    *,
    client: Any | None,
    model: str,
    cases_dir: Path = CASES_DIR,
    prompts_dir: Path = PROMPTS_DIR,
    candidates_dir: Path = CANDIDATES_DIR,
    test_fit_path: Path | None = None,
    force: bool = False,
    dry_run: bool = False,
    max_attempts: int = 3,
    retry_delay: float = 1.0,
    concurrency: int = 4,
) -> GenerationStats:
    if dataset == "fit_train":
        prompt_path = prompts_dir / "teacher_fit_train.md"
        filename = FIT_TRAIN_FILENAME
        id_field = "case_id"
        row_model: type[StrictModel] = LayaFitRow
    elif dataset == "grounding":
        prompt_path = prompts_dir / "teacher_grounding.md"
        filename = GROUNDING_FILENAME
        id_field = "pair_id"
        row_model = GroundingPair
    else:
        raise ValueError(f"unknown dataset: {dataset}")
    if not prompt_path.exists():
        raise FileNotFoundError(f"teacher prompt not found: {prompt_path}")
    prompt_text = prompt_path.read_text(encoding="utf-8")
    prompt_sha = hashlib.sha256(prompt_text.encode("utf-8")).hexdigest()
    teacher_prompt = f"bench/prompts/{prompt_path.name}"
    stats = GenerationStats(dataset=dataset)

    test_path = test_fit_path or (cases_dir / FIT_TEST_FILENAME)
    test_fit_rows = _test_fit_rows(test_path) if dataset == "fit_train" else []
    slots = (
        build_fit_slots(candidates_dir=candidates_dir, test_fit_rows=test_fit_rows)
        if dataset == "fit_train"
        else build_grounding_slots()
    )

    if dry_run:
        print(f"===== {teacher_prompt} ({len(slots)} slots) =====", flush=True)
        for slot in slots:
            public_slot = {key: value for key, value in slot.items() if key != "reason"}
            print(f"----- {slot[id_field]} slot -----")
            print(json.dumps(public_slot, indent=2, sort_keys=True, ensure_ascii=False))
        return stats

    path = cases_dir / filename
    existing: dict[str, StrictModel] = {}
    if path.exists():
        for raw in _load_jsonl(path):
            row = row_model.model_validate(raw)
            existing[getattr(row, id_field)] = row

    pending: list[dict[str, Any]] = []
    resolved: dict[str, StrictModel] = {}
    for slot in slots:
        key = slot[id_field]
        current = existing.get(key)
        if (
            current is not None
            and not force
            and current.provenance.teacher_prompt_sha256 == prompt_sha
        ):
            resolved[key] = current
            stats.skipped += 1
        else:
            pending.append(slot)

    if pending:
        if client is None:
            raise ValueError("client is required unless --dry-run is set")
        semaphore = asyncio.Semaphore(max(1, concurrency))
        tasks = [
            _generate_one(
                slot,
                dataset=dataset,
                client=client,
                prompt_text=prompt_text,
                teacher_model=model,
                teacher_prompt=teacher_prompt,
                teacher_prompt_sha256=prompt_sha,
                max_attempts=max_attempts,
                retry_delay=retry_delay,
                candidates_dir=candidates_dir,
                test_fit_rows=test_fit_rows,
                semaphore=semaphore,
            )
            for slot in pending
        ]
        outcomes = await asyncio.gather(*tasks)
        for slot, (row, attempts_used, error) in zip(pending, outcomes, strict=True):
            stats.attempts += attempts_used
            key = slot[id_field]
            if row is not None:
                resolved[key] = row
                stats.generated += 1
                if attempts_used > 1:
                    stats.retried += 1
                print(f"generated {key} in {attempts_used} attempt(s)", flush=True)
            else:
                stats.errors.append(f"{key}: {error}")
                if key in existing:
                    resolved[key] = existing[key]

    rows = [resolved[slot[id_field]] for slot in slots if slot[id_field] in resolved]
    if rows:
        # Persist partial or complete rows before invariant checks so a later run reuses
        # teacher calls from cache and only repairs missing or duplicate slots.
        _write_jsonl(path, rows)
    for _ in range(2):
        repairs = _duplicate_repair_slots(dataset, slots, resolved)
        if not repairs:
            break
        if client is None:
            raise ValueError("client is required to repair duplicate rows")
        semaphore = asyncio.Semaphore(max(1, concurrency))
        for slot, reason in repairs:
            key = slot[id_field]
            row, attempts_used, error = await _generate_one(
                slot,
                dataset=dataset,
                client=client,
                prompt_text=prompt_text,
                teacher_model=model,
                teacher_prompt=teacher_prompt,
                teacher_prompt_sha256=prompt_sha,
                max_attempts=max_attempts,
                retry_delay=retry_delay,
                candidates_dir=candidates_dir,
                test_fit_rows=test_fit_rows,
                semaphore=semaphore,
                initial_error=reason,
            )
            stats.attempts += attempts_used
            if row is not None:
                resolved[key] = row
                stats.retried += 1
                print(f"regenerated duplicate {key} in {attempts_used} attempt(s)", flush=True)
            else:
                stats.errors.append(f"{key} duplicate repair: {error}")
        rows = [resolved[slot[id_field]] for slot in slots if slot[id_field] in resolved]
        if rows:
            _write_jsonl(path, rows)
    rows = [resolved[slot[id_field]] for slot in slots if slot[id_field] in resolved]
    if len(rows) == len(slots):
        if dataset == "fit_train":
            check_fit_train_invariants(rows, test_fit_rows, candidates_dir=candidates_dir)
        else:
            check_grounding_invariants(rows)
    if rows:
        _write_jsonl(path, rows)
    return stats


async def _run(args: argparse.Namespace) -> int:
    datasets = ["fit_train", "grounding"] if args.dataset == "all" else [args.dataset]
    if args.concurrency < 1:
        raise ValueError("--concurrency must be at least 1")
    if not args.dry_run:
        if not args.base_url or not args.api_key_env:
            raise ValueError("--base-url and --api-key-env are required unless --dry-run")
        client = OpenAICompatibleClient(
            base_url=args.base_url,
            model=args.model,
            api_key_env=args.api_key_env,
            session_id="hatch-bench-s1-laya-cases",
        )
    else:
        client = None
    any_errors = False
    for dataset in datasets:
        stats = await generate_dataset(
            dataset,
            client=client,
            model=args.model,
            cases_dir=args.cases_dir,
            prompts_dir=args.prompts_dir,
            candidates_dir=args.candidates_dir,
            test_fit_path=args.test_fit_path,
            force=args.force,
            dry_run=args.dry_run,
            max_attempts=args.max_attempts,
            retry_delay=args.retry_delay,
            concurrency=args.concurrency,
        )
        if not args.dry_run:
            print(
                f"{dataset}: generated={stats.generated} skipped={stats.skipped} "
                f"retried={stats.retried} attempts={stats.attempts} errors={len(stats.errors)}",
                flush=True,
            )
            for error in stats.errors:
                print(f"  ERROR {error}", flush=True)
                any_errors = True
    return 1 if any_errors else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="")
    parser.add_argument("--model", required=True)
    parser.add_argument("--api-key-env", default="")
    parser.add_argument("--dataset", choices=("fit_train", "grounding", "all"), default="all")
    parser.add_argument("--cases-dir", type=Path, default=CASES_DIR)
    parser.add_argument("--prompts-dir", type=Path, default=PROMPTS_DIR)
    parser.add_argument("--candidates-dir", type=Path, default=CANDIDATES_DIR)
    parser.add_argument("--test-fit-path", type=Path, default=None)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--max-attempts", type=int, default=3)
    parser.add_argument("--retry-delay", type=float, default=1.0)
    parser.add_argument("--concurrency", type=int, default=4)
    args = parser.parse_args(argv)
    try:
        return asyncio.run(_run(args))
    except (ValueError, RemoteClientError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
