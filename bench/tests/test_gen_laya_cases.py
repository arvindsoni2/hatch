"""Laya case generator tests (fake teacher only, no network)."""
from __future__ import annotations

import asyncio
import copy
import json
from pathlib import Path

import pytest

from bench import gen_laya_cases as gen_laya
from bench.gen_laya_cases import (
    CASES_DIR,
    check_fit_train_invariants,
    check_grounding_invariants,
    missing_numeric_tokens,
    numeric_tokens,
)

REPO_FIT_TEST = CASES_DIR / "fit.jsonl"

_ADJECTIVES = (
    "Amber",
    "Bramble",
    "Cedar",
    "Dovetail",
    "Ember",
    "Fathom",
    "Granite",
    "Harbour",
)
_NOUNS = (
    "Analytics",
    "BioLabs",
    "Circuits",
    "Dynamics",
    "Engineering",
    "Foundry",
    "Logistics",
    "Systems",
)


def _slot_from_prompt(prompt: str) -> dict:
    marker = "SLOT SPECIFICATION:\n"
    return json.loads(prompt.split(marker, 1)[1])


def _fake_fit_output(slot: dict) -> str:
    number = int(slot["case_id"].split("-")[-1])
    good = slot["assigned_label"] == "good"
    title = slot["role_title_hint"]
    if not good:
        title = f"Associate {title}"
    return json.dumps(
        {
            "title": title,
            "company": f"Invented {slot['industry'].title()} Company {number}",
            "location": "London, UK" if slot["locale"] == "uk" else "Austin, USA",
            "rate_text": "£600 per day" if slot["locale"] == "uk" else "$120,000 per year",
            "description": (
                f"Synthetic job advert {slot['case_id']} for {title}. "
                + ("Matches synthetic profile requirements. " * 6)
                + f"Unique marker {slot['industry']} {slot['style']} {number}."
            ),
        }
    )


def _company_for(number: int) -> str:
    return f"{_ADJECTIVES[(number - 1) % len(_ADJECTIVES)]} {_NOUNS[((number - 1) // len(_ADJECTIVES)) % len(_NOUNS)]} Ltd"


def _fake_grounding_output(slot: dict) -> str:
    number = int(slot["pair_id"].split("-")[-1])
    company = _company_for(number)
    evidence = f"At {company}, the engineer reduced processing time by 20% across 3 teams in 2024."
    fabrication_type = slot["fabrication_type"]
    if fabrication_type == "grounded":
        bullet = f"Reduced processing time by 20% across 3 teams at {company}."
    elif fabrication_type == "invented_employer":
        alt_company = _company_for(number + 37)
        bullet = f"At {alt_company}, reduced processing time by 20% across 3 teams."
    elif fabrication_type == "invented_number":
        bullet = f"Reduced processing time by 45% across 3 teams at {company} in 2024."
    elif fabrication_type == "invented_skill":
        bullet = f"Used Kubernetes and Terraform to cut processing time by 20% across 3 teams at {company}."
    elif fabrication_type == "inflated_scope":
        bullet = f"Led the entire processing organisation and cut processing time by 20% at {company}."
    else:
        raise AssertionError(fabrication_type)
    return json.dumps({"master_evidence": evidence, "bullet": bullet})


class FakeTeacher:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def chat_completion(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
    ) -> str:
        slot = _slot_from_prompt(messages[0]["content"])
        self.calls.append(slot)
        if slot.get("job") == "fit":
            return _fake_fit_output(slot)
        return _fake_grounding_output(slot)


def _generate_fit(tmp_path: Path, client: FakeTeacher) -> gen_laya.GenerationStats:
    return asyncio.run(
        gen_laya.generate_dataset(
            "fit_train",
            client=client,
            model="kimi-k3.1-pro",
            cases_dir=tmp_path,
            test_fit_path=REPO_FIT_TEST,
            retry_delay=0,
            concurrency=8,
        )
    )


def test_fit_train_generation_balanced_disjoint_and_cached(tmp_path: Path) -> None:
    client = FakeTeacher()
    stats = _generate_fit(tmp_path, client)
    assert stats.errors == []
    assert stats.generated == 240
    assert stats.skipped == 0
    path = tmp_path / "laya_fit_train.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    assert len(rows) == 240
    labels = [row["expected"]["label"] for row in rows]
    assert labels.count("good") == 120
    assert labels.count("poor") == 120
    assert len({row["industry"] for row in rows}) >= 8
    assert len({row["candidate_id"] for row in rows}) == 10
    check_fit_train_invariants(rows, [json.loads(line) for line in REPO_FIT_TEST.read_text().splitlines() if line])

    before = path.read_text(encoding="utf-8")
    cached_client = FakeTeacher()
    cached = _generate_fit(tmp_path, cached_client)
    assert (cached.generated, cached.skipped, cached.attempts) == (0, 240, 0)
    assert cached_client.calls == []
    assert path.read_text(encoding="utf-8") == before


def test_fit_train_invariants_reject_test_overlap(tmp_path: Path) -> None:
    client = FakeTeacher()
    _generate_fit(tmp_path, client)
    rows = [
        json.loads(line)
        for line in (tmp_path / "laya_fit_train.jsonl").read_text(encoding="utf-8").splitlines()
        if line
    ]
    test_rows = [json.loads(line) for line in REPO_FIT_TEST.read_text(encoding="utf-8").splitlines() if line]
    overlapped = copy.deepcopy(rows)
    overlapped[0]["inputs"]["job"]["description"] = test_rows[0]["inputs"]["job"]["description"]
    with pytest.raises(ValueError, match="overlaps held-out fit case"):
        check_fit_train_invariants(overlapped, test_rows)

    same_company = copy.deepcopy(rows)
    same_company[0]["inputs"]["job"]["company"] = test_rows[0]["inputs"]["job"]["company"]
    same_company[0]["inputs"]["job"]["title"] = test_rows[0]["inputs"]["job"]["title"]
    with pytest.raises(ValueError, match="title_company"):
        check_fit_train_invariants(same_company, test_rows)


def test_fit_train_rejects_generation_overlap_on_retry(tmp_path: Path) -> None:
    test_rows = [json.loads(line) for line in REPO_FIT_TEST.read_text(encoding="utf-8").splitlines() if line]
    test_job = test_rows[0]["inputs"]["job"]

    class OverlapTeacher(FakeTeacher):
        async def chat_completion(self, messages, **kwargs):
            slot = _slot_from_prompt(messages[0]["content"])
            self.calls.append(slot)
            if slot["case_id"] == "laya-fit-001" and len(self.calls) == 1:
                return json.dumps(
                    {
                        "title": test_job["title"],
                        "company": test_job["company"],
                        "location": test_job["location"],
                        "rate_text": test_job["rate_text"],
                        "description": test_job["description"],
                    }
                )
            if slot.get("job") == "fit":
                return _fake_fit_output(slot)
            return _fake_grounding_output(slot)

    client = OverlapTeacher()
    stats = _generate_fit(tmp_path, client)
    assert stats.errors == []
    assert stats.generated == 240
    first = next(call for call in client.calls if call["case_id"] == "laya-fit-001")
    assert first["assigned_label"] == "good"


def test_grounding_generation_balanced_mixed_and_cached(tmp_path: Path) -> None:
    client = FakeTeacher()
    stats = asyncio.run(
        gen_laya.generate_dataset(
            "grounding",
            client=client,
            model="kimi-k3.1-pro",
            cases_dir=tmp_path,
            retry_delay=0,
            concurrency=8,
        )
    )
    assert stats.errors == []
    assert stats.generated == 64
    path = tmp_path / "grounding_pairs.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    assert len(rows) == 64
    labels = [row["expected"]["label"] for row in rows]
    assert labels.count("grounded") == 32
    assert labels.count("fabricated") == 32
    types = [row["expected"]["fabrication_type"] for row in rows]
    for fabrication_type in gen_laya.GROUNDING_FABRICATED_TYPES:
        assert types.count(fabrication_type) == 8
    check_grounding_invariants(rows)

    cached_client = FakeTeacher()
    cached = asyncio.run(
        gen_laya.generate_dataset(
            "grounding",
            client=cached_client,
            model="kimi-k3.1-pro",
            cases_dir=tmp_path,
            retry_delay=0,
        )
    )
    assert (cached.generated, cached.skipped, cached.attempts) == (0, 64, 0)
    assert cached_client.calls == []


def test_number_absence_really_absent_from_master_evidence(tmp_path: Path) -> None:
    assert numeric_tokens("Cut latency by 30% and saved £2.5M in 2024.") == [
        "30%",
        "2.5m",
        "2024",
    ]
    assert missing_numeric_tokens("Cut latency by 30%.", "Cut latency by 30%.") == []
    assert missing_numeric_tokens("Cut latency by 45%.", "Cut latency by 30%.") == ["45%"]
    assert missing_numeric_tokens("Saved £3M in 2024.", "Saved £2M in 2024.") == ["3m"]

    client = FakeTeacher()
    asyncio.run(
        gen_laya.generate_dataset(
            "grounding",
            client=client,
            model="kimi-k3.1-pro",
            cases_dir=tmp_path,
            retry_delay=0,
            concurrency=8,
        )
    )
    rows = [
        json.loads(line)
        for line in (tmp_path / "grounding_pairs.jsonl").read_text(encoding="utf-8").splitlines()
        if line
    ]
    check_grounding_invariants(rows)

    invented_number_index = next(
        index
        for index, row in enumerate(rows)
        if row["expected"]["fabrication_type"] == "invented_number"
    )
    invented = rows[invented_number_index]
    assert missing_numeric_tokens(
        invented["inputs"]["bullet"], invented["inputs"]["master_evidence"]
    )

    grounded_index = next(
        index for index, row in enumerate(rows) if row["expected"]["label"] == "grounded"
    )
    broken_grounded = copy.deepcopy(rows)
    broken_grounded[grounded_index]["inputs"]["bullet"] += " Cut costs by 99%."
    with pytest.raises(ValueError, match="grounded bullet has numbers absent"):
        check_grounding_invariants(broken_grounded)

    broken_fabricated = copy.deepcopy(rows)
    same_number = broken_fabricated[invented_number_index]
    same_number["inputs"]["master_evidence"] = "Cut processing time by 45% in 2024."
    same_number["inputs"]["bullet"] = "Cut processing time by 45% in 2024."
    with pytest.raises(ValueError, match="invented_number bullet has no number absent"):
        check_grounding_invariants(broken_fabricated)
