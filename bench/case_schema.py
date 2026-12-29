"""Schema and JSONL helpers for synthetic benchmark cases."""
from __future__ import annotations

from datetime import datetime, timedelta
import json
from pathlib import Path
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from benchmarks.contracts import ExpectedFacts

JOBS = (
    "triage",
    "jd_analysis",
    "ats_keywords",
    "fit",
    "cv_tailoring",
    "cover_letter",
    "question_generation",
    "answer_evaluation",
)
LOCALES = ("uk", "us")
CASE_COUNT_PER_JOB = 20

REQUIRED_INPUT_KEYS: dict[str, frozenset[str]] = {
    "triage": frozenset({"jobs_json", "candidate_profile", "prompt_contract"}),
    "jd_analysis": frozenset({"job_description", "prompt_contract"}),
    "ats_keywords": frozenset(
        {
            "cv_content",
            "evidence_bank",
            "target_keywords",
            "must_have",
            "skill_instructions",
            "approved_evidence",
            "prompt_contract",
            "candidate_contract",
        }
    ),
    "fit": frozenset({"job", "profile"}),
    "cv_tailoring": frozenset(
        {
            "master_cv",
            "jd_analysis",
            "variant",
            "custom_instructions",
            "best_summary_variant",
            "skill_instructions",
            "approved_evidence",
            "shared_factuality_contract",
            "shared_numeric_fidelity_contract",
            "prompt_metadata",
            "final_compliance_reminder",
        }
    ),
    "cover_letter": frozenset(
        {
            "jd_analysis",
            "tailored_cv",
            "personal",
            "variant",
            "trim_instruction",
            "skill_instructions",
            "approved_evidence",
            "content_plan",
            "unused_approved_evidence",
            "shared_factuality_contract",
            "shared_numeric_fidelity_contract",
            "prompt_metadata",
            "final_compliance_reminder",
        }
    ),
    "question_generation": frozenset(
        {
            "question_count",
            "role_title",
            "company_name",
            "company_research",
            "jd_text",
            "candidate_summary",
            "difficulty",
            "requirements",
            "prompt_contract",
        }
    ),
    "answer_evaluation": frozenset(
        {
            "question",
            "category",
            "transcript",
            "speech_metrics",
            "model_answer",
            "prompt_contract",
        }
    ),
}

_CASE_ID_RE = re.compile(r"^(?P<job>[a-z_]+)-(?P<nn>\d{2})$")
_CANDIDATE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
_PROMPT_PATH_RE = re.compile(r"^bench/prompts/teacher_[a-z_]+\.md$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Provenance(StrictModel):
    teacher_model: str = Field(min_length=1)
    teacher_prompt: str
    teacher_prompt_sha256: str
    generated_at: str

    @field_validator("teacher_prompt")
    @classmethod
    def prompt_path_shape(cls, value: str) -> str:
        if not _PROMPT_PATH_RE.fullmatch(value):
            raise ValueError("teacher_prompt must match bench/prompts/teacher_*.md")
        return value

    @field_validator("teacher_prompt_sha256")
    @classmethod
    def sha256_shape(cls, value: str) -> str:
        if not _SHA256_RE.fullmatch(value):
            raise ValueError("teacher_prompt_sha256 must be 64 lowercase hex characters")
        return value

    @field_validator("generated_at")
    @classmethod
    def utc_iso8601(cls, value: str) -> str:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("generated_at must be ISO-8601") from exc
        if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
            raise ValueError("generated_at must be UTC")
        return value


class TriageExpected(StrictModel):
    label: Literal["relevant", "not_relevant"]
    reason: str = Field(min_length=1)


class FitExpected(StrictModel):
    label: Literal["good", "poor"]
    reason: str = Field(min_length=1)


class KeywordExpected(StrictModel):
    keywords: list[str] = Field(min_length=1)

    @field_validator("keywords")
    @classmethod
    def unique_non_empty_keywords(cls, value: list[str]) -> list[str]:
        if any(not item.strip() for item in value):
            raise ValueError("keywords must be non-empty strings")
        if len({item.casefold() for item in value}) != len(value):
            raise ValueError("keywords must be unique")
        return value


class WritingExpected(KeywordExpected):
    expected_facts: ExpectedFacts


class QuestionExpected(StrictModel):
    topics: list[str] = Field(min_length=1)

    @field_validator("topics")
    @classmethod
    def unique_non_empty_topics(cls, value: list[str]) -> list[str]:
        if any(not item.strip() for item in value):
            raise ValueError("topics must be non-empty strings")
        if len({item.casefold() for item in value}) != len(value):
            raise ValueError("topics must be unique")
        return value


class AnswerSet(StrictModel):
    strong: str = Field(min_length=1)
    medium: str = Field(min_length=1)
    weak: str = Field(min_length=1)

    @model_validator(mode="after")
    def distinct_answers(self) -> "AnswerSet":
        values = [self.strong.strip(), self.medium.strip(), self.weak.strip()]
        if len({value.casefold() for value in values}) != 3:
            raise ValueError("strong, medium and weak answers must be distinct")
        return self


class AnswerExpected(StrictModel):
    question: str = Field(min_length=1)
    answers: AnswerSet
    order: list[Literal["strong", "medium", "weak"]]

    @field_validator("order")
    @classmethod
    def fixed_order(
        cls, value: list[Literal["strong", "medium", "weak"]]
    ) -> list[Literal["strong", "medium", "weak"]]:
        if value != ["strong", "medium", "weak"]:
            raise ValueError("order must be ['strong', 'medium', 'weak']")
        return value


_EXPECTED_MODELS: dict[str, type[StrictModel]] = {
    "triage": TriageExpected,
    "jd_analysis": KeywordExpected,
    "ats_keywords": KeywordExpected,
    "fit": FitExpected,
    "cv_tailoring": WritingExpected,
    "cover_letter": WritingExpected,
    "question_generation": QuestionExpected,
    "answer_evaluation": AnswerExpected,
}


class Case(StrictModel):
    case_id: str
    job: Literal[
        "triage",
        "jd_analysis",
        "ats_keywords",
        "fit",
        "cv_tailoring",
        "cover_letter",
        "question_generation",
        "answer_evaluation",
    ]
    industry: str = Field(min_length=1)
    locale: Literal["uk", "us"]
    candidate_id: str | None = None
    inputs: dict[str, Any]
    expected: dict[str, Any]
    provenance: Provenance

    @field_validator("case_id")
    @classmethod
    def case_id_shape(cls, value: str) -> str:
        match = _CASE_ID_RE.fullmatch(value)
        if not match:
            raise ValueError("case_id must look like <job>-<nn>")
        number = int(match.group("nn"))
        if not 1 <= number <= CASE_COUNT_PER_JOB:
            raise ValueError("case number must be between 01 and 20")
        return value

    @field_validator("candidate_id")
    @classmethod
    def candidate_id_shape(cls, value: str | None) -> str | None:
        if value is not None and not _CANDIDATE_ID_RE.fullmatch(value):
            raise ValueError("candidate_id must be a safe file stem")
        return value

    @model_validator(mode="after")
    def validate_job_payload(self) -> "Case":
        match = _CASE_ID_RE.fullmatch(self.case_id)
        if not match or match.group("job") != self.job:
            raise ValueError("case_id prefix must match job")

        required_keys = REQUIRED_INPUT_KEYS[self.job]
        if set(self.inputs) != set(required_keys):
            missing = sorted(set(required_keys) - set(self.inputs))
            extra = sorted(set(self.inputs) - set(required_keys))
            raise ValueError(
                f"inputs keys must match the production prompt variables; "
                f"missing={missing}, extra={extra}"
            )

        expected = _EXPECTED_MODELS[self.job].model_validate(self.expected)

        if self.job == "jd_analysis":
            job_description = self.inputs["job_description"]
            if not isinstance(job_description, str) or not job_description.strip():
                raise ValueError("jd_analysis inputs.job_description must be a string")
            for keyword in expected.keywords:
                if keyword not in job_description:
                    raise ValueError(
                        f"expected keyword {keyword!r} does not appear verbatim in the job description"
                    )

        if self.job == "ats_keywords":
            target_keywords = self.inputs["target_keywords"]
            if not isinstance(target_keywords, list):
                raise ValueError("ats_keywords inputs.target_keywords must be a list")
            for keyword in expected.keywords:
                if keyword not in target_keywords:
                    raise ValueError(
                        f"expected keyword {keyword!r} is not in inputs.target_keywords"
                    )

        if self.job == "cv_tailoring":
            jd = self.inputs["jd_analysis"]
            must_have = jd.get("must_have", []) if isinstance(jd, dict) else []
            for keyword in expected.keywords:
                if keyword not in must_have:
                    raise ValueError(
                        f"expected keyword {keyword!r} is not in inputs.jd_analysis.must_have"
                    )

        if self.job == "cover_letter":
            jd = self.inputs["jd_analysis"]
            must_have = (
                jd.get("requirements", {}).get("must_have", [])
                if isinstance(jd, dict)
                else []
            )
            for keyword in expected.keywords:
                if keyword not in must_have:
                    raise ValueError(
                        f"expected keyword {keyword!r} is not in inputs.jd_analysis.requirements.must_have"
                    )

        if self.job == "question_generation":
            jd_text = self.inputs["jd_text"]
            if not isinstance(jd_text, str):
                raise ValueError("question_generation inputs.jd_text must be a string")
            for topic in expected.topics:
                if topic not in jd_text:
                    raise ValueError(
                        f"expected topic {topic!r} does not appear verbatim in inputs.jd_text"
                    )

        if self.job == "answer_evaluation":
            if self.inputs["question"] != expected.question:
                raise ValueError("answer_evaluation inputs.question must match expected.question")
            if self.inputs["transcript"] != expected.answers.strong:
                raise ValueError(
                    "answer_evaluation inputs.transcript must equal the strong answer"
                )

        return self


def parse_case(raw: str) -> Case:
    """Parse one JSONL row into a validated Case."""
    return Case.model_validate(json.loads(raw))


def dump_case(case: Case) -> str:
    """Serialize a Case as a single compact JSON line."""
    return json.dumps(case.model_dump(mode="json"), ensure_ascii=False)


def load_cases(path: Path) -> list[Case]:
    """Load and validate a JSONL case file."""
    cases: list[Case] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            cases.append(parse_case(line))
        except Exception as exc:
            raise ValueError(f"{path}:{line_number}: {exc}") from exc
    return cases


def write_cases(path: Path, cases: list[Case]) -> None:
    """Write sorted cases as JSONL."""
    path.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(cases, key=lambda case: case.case_id)
    path.write_text(
        "".join(dump_case(case) + "\n" for case in ordered),
        encoding="utf-8",
    )
