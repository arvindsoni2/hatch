"""Generate cached synthetic benchmark cases with a remote teacher model."""
from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import sys
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from bench.case_schema import (  # noqa: E402
    CASE_COUNT_PER_JOB,
    JOBS,
    Case,
    load_cases,
    write_cases,
)
from bench.remote_client import OpenAICompatibleClient, RemoteClientError  # noqa: E402
from benchmarks.contracts import ExpectedFacts, RoleFact  # noqa: E402
from app.schemas.profile import Profile  # noqa: E402
from app.schemas.tailor import (  # noqa: E402
    ATSKeywords,
    CompanyContext,
    ContractDetails,
    JDAnalysisResult,
    Requirements,
    TailoredCVResult,
    TailoredEducation,
    TailoredExperience,
    ToneAnalysis,
)
from app.services.cv_tailor import CVTailor  # noqa: E402
from app.services.prompt_catalog import (  # noqa: E402
    candidate_claim_contract,
    prompt_contract_block,
)
from app.services.question_generator import _build_requirements  # noqa: E402
from app.services.writing_contracts import (  # noqa: E402
    COVER_LETTER_GENERATION_PROMPT,
    CV_TAILORING_PROMPT,
    FINAL_COMPLIANCE_REMINDER,
    SHARED_FACTUALITY_CONTRACT,
    SHARED_NUMERIC_FIDELITY_CONTRACT,
    build_evidence_ledger,
    evidence_records,
    extract_numeric_tokens,
)
from app.services.writing_workflow import (  # noqa: E402
    build_job_requirements,
    create_content_plan,
    select_evidence,
    unused_evidence_ids,
)
from app.skills.skill_loader import SkillLoader, SkillRegistry  # noqa: E402

CANDIDATES_DIR = _REPO_ROOT / "bench" / "cases" / "candidates"
PROMPTS_DIR = _REPO_ROOT / "bench" / "prompts"
CASES_DIR = _REPO_ROOT / "bench" / "cases"
SKILLS_DIR = _REPO_ROOT / "backend" / "app" / "skills"

INDUSTRY_PROFILES: list[dict[str, Any]] = [
    {
        "industry": "technology",
        "locale": "uk",
        "candidate_id": "cand-technology",
        "roles": ["Senior Platform Engineer", "DevOps Engineer"],
        "companies": ["Orbital Loom Systems", "Kestrel Cloud Works"],
        "keywords": [
            "Kubernetes", "Terraform", "Python", "CI/CD",
            "Linux", "AWS", "Observability", "Incident Response",
        ],
        "topics": [
            "incident response", "cloud cost optimisation", "platform reliability",
            "infrastructure as code", "on-call ownership", "deployment automation",
        ],
        "mismatch_role": "Veterinary Surgeon",
        "missing_skill": "veterinary surgery",
        "city": "London, UK",
        "rate": "£550-£700/day",
    },
    {
        "industry": "healthcare",
        "locale": "us",
        "candidate_id": "cand-healthcare",
        "roles": ["Registered Nurse, Critical Care", "ICU Nurse"],
        "companies": ["Lumen Health Partners", "Cedar Grove Medical Center"],
        "keywords": [
            "Critical Care", "Patient Assessment", "Epic EHR", "Ventilator Management",
            "BLS", "ACLS", "Care Planning", "Infection Control",
        ],
        "topics": [
            "patient handover", "critical care escalation", "medication safety",
            "family communication", "clinical documentation", "infection control",
        ],
        "mismatch_role": "Structural Engineer",
        "missing_skill": "steel frame design",
        "city": "Chicago, USA",
        "rate": "$110,000-$130,000/year",
    },
    {
        "industry": "finance",
        "locale": "uk",
        "candidate_id": "cand-finance",
        "roles": ["Financial Controller", "Finance Manager"],
        "companies": ["Bracken & Vale Advisory", "Meridian Ledger Group"],
        "keywords": [
            "IFRS", "Financial Reporting", "Budgeting", "Excel",
            "SAP", "Audit", "Cash Flow", "Forecasting",
        ],
        "topics": [
            "month-end close", "cash flow forecasting", "audit readiness",
            "budget variance analysis", "internal controls", "IFRS reporting",
        ],
        "mismatch_role": "Landscape Gardener",
        "missing_skill": "horticulture design",
        "city": "London, UK",
        "rate": "£65,000-£80,000/year",
    },
    {
        "industry": "construction",
        "locale": "us",
        "candidate_id": "cand-construction",
        "roles": ["Construction Project Manager", "Site Project Manager"],
        "companies": ["Ironvale Build Group", "Summit Ridge Construction"],
        "keywords": [
            "Project Scheduling", "Subcontractor Management", "Cost Control", "Procore",
            "OSHA 30", "Bluebeam", "RFIs", "Quality Assurance",
        ],
        "topics": [
            "site safety", "schedule recovery", "subcontractor disputes",
            "change orders", "cost control", "quality inspections",
        ],
        "mismatch_role": "Pediatric Dietitian",
        "missing_skill": "clinical nutrition",
        "city": "Austin, USA",
        "rate": "$115,000-$140,000/year",
    },
    {
        "industry": "energy",
        "locale": "uk",
        "candidate_id": "cand-energy",
        "roles": ["Renewable Energy Engineer", "Grid Connection Engineer"],
        "companies": ["Redwood Grid Services", "Northwind Renewables"],
        "keywords": [
            "Grid Connection", "Power Systems", "SCADA", "Renewable Energy",
            "PVsyst", "Electrical Design", "Commissioning", "HVDC",
        ],
        "topics": [
            "grid compliance", "commissioning planning", "substation safety",
            "renewable integration", "fault investigation", "asset reliability",
        ],
        "mismatch_role": "Hotel Concierge",
        "missing_skill": "guest relations",
        "city": "Edinburgh, UK",
        "rate": "£500-£650/day",
    },
    {
        "industry": "education",
        "locale": "us",
        "candidate_id": "cand-education",
        "roles": ["Instructional Designer", "Curriculum Designer"],
        "companies": ["Brightline Learning Studio", "Maplewood Education Partners"],
        "keywords": [
            "Curriculum Design", "Learning Management Systems", "Accessibility",
            "Assessment Design", "Storyline", "Adult Learning", "Facilitation", "WCAG",
        ],
        "topics": [
            "learner accessibility", "assessment validity", "blended learning",
            "stakeholder review", "content migration", "learning outcomes",
        ],
        "mismatch_role": "Marine Biologist",
        "missing_skill": "coral reef survey",
        "city": "Seattle, USA",
        "rate": "$95,000-$115,000/year",
    },
    {
        "industry": "retail",
        "locale": "uk",
        "candidate_id": "cand-retail",
        "roles": ["Retail Operations Manager", "Store Manager"],
        "companies": ["Copperleaf Retail Co", "Harbour Lane Stores"],
        "keywords": [
            "Stock Management", "Visual Merchandising", "POS Systems", "Team Leadership",
            "KPI Reporting", "Supply Chain", "Customer Service", "Inventory Forecasting",
        ],
        "topics": [
            "peak trading", "shrink reduction", "stock accuracy",
            "team scheduling", "customer recovery", "supplier delays",
        ],
        "mismatch_role": "Aircraft Mechanic",
        "missing_skill": "avionics repair",
        "city": "Bristol, UK",
        "rate": "£42,000-£52,000/year",
    },
    {
        "industry": "logistics",
        "locale": "us",
        "candidate_id": "cand-logistics",
        "roles": ["Logistics Coordinator", "Supply Chain Planner"],
        "companies": ["Cascade Freight Lines", "Blue Harbor Logistics"],
        "keywords": [
            "Route Optimisation", "Fleet Management", "WMS", "Freight Forwarding",
            "Customs Documentation", "Inventory Control", "Excel", "Vendor Negotiation",
        ],
        "topics": [
            "carrier delays", "warehouse throughput", "customs compliance",
            "cost per mile", "inventory accuracy", "peak season planning",
        ],
        "mismatch_role": "Fashion Photographer",
        "missing_skill": "studio lighting",
        "city": "Dallas, USA",
        "rate": "$65,000-$80,000/year",
    },
    {
        "industry": "public_sector",
        "locale": "uk",
        "candidate_id": "cand-public",
        "roles": ["Policy Analyst", "Programme Officer"],
        "companies": ["Civic Horizons Unit", "Northbridge Public Commission"],
        "keywords": [
            "Policy Analysis", "Stakeholder Engagement", "FOI Requests", "Report Writing",
            "Programme Governance", "Risk Registers", "Public Procurement", "Impact Assessment",
        ],
        "topics": [
            "policy consultation", "programme risks", "public transparency",
            "procurement rules", "stakeholder mapping", "evaluation design",
        ],
        "mismatch_role": "Pastry Chef",
        "missing_skill": "patisserie",
        "city": "London, UK",
        "rate": "£45,000-£58,000/year",
    },
    {
        "industry": "manufacturing",
        "locale": "us",
        "candidate_id": "cand-manufacturing",
        "roles": ["Manufacturing Engineer", "Process Engineer"],
        "companies": ["Harvest Iron Works", "Cobalt Assembly Systems"],
        "keywords": [
            "Lean Manufacturing", "Six Sigma", "CNC Machining", "Root Cause Analysis",
            "AutoCAD", "ISO 9001", "Production Planning", "GD&T",
        ],
        "topics": [
            "line downtime", "quality escapes", "cycle time reduction",
            "safety incidents", "supplier quality", "continuous improvement",
        ],
        "mismatch_role": "Wedding Planner",
        "missing_skill": "event budgeting",
        "city": "Detroit, USA",
        "rate": "$90,000-$110,000/year",
    },
]

_PROFILE_BY_CANDIDATE = {
    profile["candidate_id"]: profile for profile in INDUSTRY_PROFILES
}


def load_candidate(candidate_id: str, candidates_dir: Path = CANDIDATES_DIR) -> dict[str, Any]:
    path = candidates_dir / f"{candidate_id}.json"
    if not path.exists():
        raise FileNotFoundError(f"candidate file not found: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    for key in ("personal", "summary_variants", "experience", "skills", "education", "search_preferences"):
        if key not in data:
            raise ValueError(f"candidate {candidate_id} is missing {key}")
    return data


def _candidate_profile(candidate: dict[str, Any]) -> dict[str, Any]:
    prefs = candidate["search_preferences"]
    comp = prefs["compensation"]
    return {
        "title": prefs["target_roles"][0],
        "years_experience": prefs.get("years_experience", 5),
        "target_roles": list(prefs["target_roles"]),
        "primary_skills": list(prefs["primary_skills"]),
        "secondary_skills": list(prefs["secondary_skills"]),
        "compensation": {
            "currency": comp["currency"],
            "minimum": comp["min_rate"],
            "maximum": comp["max_rate"],
            "rate_type": comp["rate_type"],
        },
        "locations": [
            {
                "city": location["city"],
                "country": location["country"],
                "remote_preference": location["remote_preference"],
            }
            for location in prefs["locations"]
        ],
    }


def _fit_profile(candidate: dict[str, Any], locale: str) -> dict[str, Any]:
    prefs = candidate["search_preferences"]
    comp = prefs["compensation"]
    proof_points = []
    for exp_index, experience in enumerate(candidate.get("experience", [])):
        for ach_index, achievement in enumerate(experience.get("achievements", [])):
            text = achievement.get("text", "") if isinstance(achievement, dict) else str(achievement)
            if text:
                proof_points.append(
                    {
                        "id": f"proof-{exp_index}-{ach_index}",
                        "summary": text,
                        "context": f"{experience.get('role', '')} at {experience.get('company', '')}",
                        "metrics": "",
                        "tags": [],
                    }
                )
    profile = {
        "locale": locale,
        "candidate": {
            "title": prefs["target_roles"][0],
            "years_experience": prefs.get("years_experience", 5),
        },
        "search": {
            "target_roles": list(prefs["target_roles"]),
            "locations": list(prefs["locations"]),
        },
        "compensation": {
            "currency": comp["currency"],
            "min_rate": comp["min_rate"],
            "max_rate": comp["max_rate"],
            "rate_type": comp["rate_type"],
            "legal_preferences": dict(comp.get("legal_preferences", {})),
        },
        "skills": {
            "primary": list(prefs["primary_skills"]),
            "secondary": list(prefs["secondary_skills"]),
            "certifications": list(candidate.get("certifications", [])),
        },
        "domains": {
            "preferred": list(prefs["preferred_domains"]),
            "excluded": [],
        },
        "proof_points": proof_points[:4],
        "scoring": {
            "method": "llm",
            "weights": {
                "skill_match": 0.35,
                "experience_match": 0.30,
                "rate_match": 0.20,
                "location_match": 0.15,
            },
        },
    }
    Profile.model_validate(profile)
    return profile


def _cv_text(master_cv: dict[str, Any]) -> str:
    parts: list[str] = []
    personal = master_cv.get("personal", {})
    if isinstance(personal, dict):
        parts.extend(str(value) for value in personal.values() if value)
    variants = master_cv.get("summary_variants", {})
    if isinstance(variants, dict):
        parts.extend(str(value) for value in variants.values() if value)
    for experience in master_cv.get("experience", []):
        if not isinstance(experience, dict):
            continue
        parts.extend(
            str(experience.get(key, "")) for key in ("role", "company", "period")
        )
        for achievement in experience.get("achievements", []):
            parts.append(achievement.get("text", "") if isinstance(achievement, dict) else str(achievement))
    for group in master_cv.get("skills", []):
        if isinstance(group, dict):
            parts.append(str(group.get("category", "")))
            parts.extend(str(item) for item in group.get("items", []))
    for education in master_cv.get("education", []):
        if isinstance(education, dict):
            parts.extend(str(value) for value in education.values())
    parts.extend(str(item) for item in master_cv.get("certifications", []))
    return "\n".join(item for item in parts if item)


def _candidate_summary(candidate: dict[str, Any]) -> str:
    personal = candidate.get("personal", {})
    variants = candidate.get("summary_variants", {})
    summary = next(iter(variants.values()), "") if isinstance(variants, dict) else ""
    skills_text = "; ".join(
        f"{group.get('category', '')}: {', '.join(group.get('items', [])[:5])}"
        for group in candidate.get("skills", [])
        if isinstance(group, dict)
    )
    name = personal.get("full_name", "Candidate") if isinstance(personal, dict) else "Candidate"
    return f"{name}\n\nSummary: {summary[:500]}\n\nKey Skills: {skills_text[:500]}"


def _skill_instructions(skill_name: str) -> str:
    loader = SkillLoader(SkillRegistry(SKILLS_DIR))
    return loader.instructions(skill_name)


def _tailored_cv(master_cv: dict[str, Any]) -> TailoredCVResult:
    variants = master_cv.get("summary_variants", {})
    summary = next(iter(variants.values()), "") if isinstance(variants, dict) else ""
    skills = [
        {"category": group.get("category", ""), "items": list(group.get("items", []))}
        for group in master_cv.get("skills", [])
        if isinstance(group, dict)
    ]
    experience = []
    for item in master_cv.get("experience", []):
        if not isinstance(item, dict):
            continue
        achievements = [
            achievement.get("text", "") if isinstance(achievement, dict) else str(achievement)
            for achievement in item.get("achievements", [])
        ]
        experience.append(
            TailoredExperience(
                role=item.get("role", ""),
                company=item.get("company", ""),
                period=item.get("period", ""),
                achievements=achievements,
            )
        )
    education = [
        TailoredEducation(
            qualification=item.get("qualification", ""),
            institution=item.get("institution", ""),
            year=item.get("year", ""),
        )
        for item in master_cv.get("education", [])
        if isinstance(item, dict)
    ]
    return TailoredCVResult(
        summary=summary,
        skills=skills,
        experience=experience,
        education=education,
        certifications=list(master_cv.get("certifications", [])),
    )


def derive_expected_facts(master_cv: dict[str, Any]) -> ExpectedFacts:
    """Derive benchmark expected facts from a candidate master CV."""
    roles = [
        RoleFact(
            role=str(item.get("role", "")),
            company=str(item.get("company", "")),
            period=str(item.get("period", "")),
            achievement_count=len(item.get("achievements", [])),
        )
        for item in master_cv.get("experience", [])
        if isinstance(item, dict)
    ]
    education: list[dict[str, Any]] = []
    for item in master_cv.get("education", []):
        if not isinstance(item, dict):
            continue
        entry: dict[str, Any] = {}
        for key in ("qualification", "institution", "year", "field", "location"):
            value = item.get(key)
            if isinstance(value, str) and value:
                entry[key] = value
        if isinstance(item.get("details"), list) and item["details"]:
            entry["details"] = [str(detail) for detail in item["details"]]
        education.append(entry)

    vocabulary: list[str] = []
    for group in master_cv.get("skills", []):
        if isinstance(group, dict):
            vocabulary.extend(str(item) for item in group.get("items", []) if item)
    vocabulary.extend(str(item) for item in master_cv.get("certifications", []))
    vocabulary = list(dict.fromkeys(vocabulary))

    numeric_tokens: list[str] = []
    for text in _cv_text(master_cv).splitlines():
        for token in extract_numeric_tokens(text):
            if token.raw not in numeric_tokens:
                numeric_tokens.append(token.raw)

    return ExpectedFacts(
        roles=roles,
        education=education,
        certifications=[str(item) for item in master_cv.get("certifications", [])],
        allowed_numeric_tokens=numeric_tokens,
        approved_vocabulary=vocabulary,
    )


def _jd_analysis_for(
    profile: dict[str, Any],
    locale: str,
    role_title: str,
    company_name: str,
    keywords: list[str],
) -> JDAnalysisResult:
    is_uk = locale == "uk"
    return JDAnalysisResult(
        role_title=role_title,
        seniority_level="senior",
        contract_details=ContractDetails(
            contract_type="contract" if is_uk else "permanent",
            ir35_status="outside" if is_uk else "unknown",
            duration="6 months" if is_uk else None,
            rate_range=profile["rate"],
            location=profile["city"],
            remote_policy="hybrid",
            start_date=None,
        ),
        company_context=CompanyContext(
            company_name=company_name,
            sector=profile["industry"],
            size="scale-up",
            culture_indicators=["collaborative", "evidence-led"],
        ),
        requirements=Requirements(
            must_have=list(keywords),
            nice_to_have=[profile["keywords"][-1]],
            years_experience=5,
        ),
        responsibilities=[
            f"Lead {role_title.lower()} delivery in {profile['industry']}",
            "Partner with cross-functional stakeholders on measurable outcomes",
            "Maintain clear documentation and quality checks",
        ],
        ats_keywords=ATSKeywords(
            technical=list(keywords[:3]),
            methodologies=["Agile"],
            soft_skills=["Stakeholder Communication"],
            domain=[profile["industry"].replace("_", " ")],
            certifications=[],
        ),
        tone_analysis=ToneAnalysis(
            formality="formal",
            emphasis="technical",
            red_flags=[],
        ),
    )


def build_slots(
    job: str,
    candidates_dir: Path = CANDIDATES_DIR,
) -> list[dict[str, Any]]:
    """Build deterministic generation slots for one job."""
    slots: list[dict[str, Any]] = []
    for index in range(CASE_COUNT_PER_JOB):
        profile = INDUSTRY_PROFILES[index % len(INDUSTRY_PROFILES)]
        round_index = index // len(INDUSTRY_PROFILES)
        role_title = profile["roles"][round_index]
        company_name = profile["companies"][round_index]
        keywords = profile["keywords"][round_index * 4 : round_index * 4 + 4]
        topics = profile["topics"][round_index * 3 : round_index * 3 + 3]
        candidate_id = profile["candidate_id"]
        candidate = load_candidate(candidate_id, candidates_dir)
        candidate_profile = _candidate_profile(candidate)
        slot: dict[str, Any] = {
            "case_id": f"{job}-{index + 1:02d}",
            "job": job,
            "industry": profile["industry"],
            "locale": profile["locale"],
            "role_title": role_title,
            "company_name": company_name,
        }

        if job == "triage":
            label = "relevant" if index % 2 == 0 else "not_relevant"
            if label == "relevant":
                reason = (
                    f"Matches target role {profile['roles'][0]} and core skills "
                    f"{', '.join(profile['keywords'][:2])} within the candidate's preferences."
                )
                construction = (
                    "Write a job advert that is a strong match for the candidate profile: "
                    f"the title matches a target role, the description mentions primary skills "
                    f"({', '.join(candidate_profile['primary_skills'])}), the rate is within "
                    f"{candidate_profile['compensation']['currency']} "
                    f"{candidate_profile['compensation']['minimum']}-"
                    f"{candidate_profile['compensation']['maximum']} "
                    f"({candidate_profile['compensation']['rate_type']}), and the location "
                    "fits the candidate's location preference."
                )
            else:
                reason = (
                    f"Requires {profile['missing_skill']} in a {profile['mismatch_role']} "
                    "role that is outside the candidate's target roles and skills."
                )
                construction = (
                    "Write a job advert that is a poor match for the candidate profile: "
                    f"the title must be {profile['mismatch_role']} and the description must "
                    f"require {profile['missing_skill']} in a different sector. Do not use "
                    "the candidate's target roles or primary skills."
                )
            slot.update(
                {
                    "candidate_id": candidate_id,
                    "candidate_profile": candidate_profile,
                    "assigned_label": label,
                    "reason": reason,
                    "construction": construction,
                }
            )
        elif job == "fit":
            label = "good" if index % 2 == 0 else "poor"
            if label == "good":
                reason = (
                    f"Good fit for {profile['roles'][0]}: matches skills, rate and "
                    "location preferences."
                )
                construction = (
                    "Write a job advert that is a good fit for the candidate profile: "
                    f"the title matches {profile['roles'][0]}, the description requires "
                    f"skills the candidate has ({', '.join(profile['keywords'][:3])}), "
                    f"the rate is within {candidate_profile['compensation']['currency']} "
                    f"{candidate_profile['compensation']['minimum']}-"
                    f"{candidate_profile['compensation']['maximum']} "
                    f"({candidate_profile['compensation']['rate_type']}), and the location "
                    "fits the candidate's preference."
                )
            else:
                reason = (
                    f"Poor fit: requires {profile['missing_skill']} and a "
                    f"{profile['mismatch_role']} background the candidate lacks."
                )
                construction = (
                    "Write a job advert that is a poor fit for the candidate profile: "
                    f"the title must be {profile['mismatch_role']}, the description must "
                    f"require {profile['missing_skill']}, and the advert should be clearly "
                    "outside the candidate's target roles, skills and sector."
                )
            slot.update(
                {
                    "candidate_id": candidate_id,
                    "candidate_profile": candidate_profile,
                    "assigned_label": label,
                    "reason": reason,
                    "construction": construction,
                }
            )
        elif job in {"jd_analysis", "ats_keywords"}:
            slot.update(
                {
                    "candidate_id": candidate_id if job == "ats_keywords" else None,
                    "required_keywords": keywords,
                    "construction": (
                        f"Write a synthetic job advert for {role_title} in the "
                        f"{profile['industry']} sector ({profile['locale']} locale). "
                        "Include every required_keyword verbatim."
                    ),
                }
            )
        elif job in {"cv_tailoring", "cover_letter"}:
            slot.update(
                {
                    "candidate_id": candidate_id,
                    "required_keywords": keywords,
                    "construction": (
                        f"Write a synthetic job advert for {role_title} at {company_name} "
                        f"in the {profile['industry']} sector ({profile['locale']} locale). "
                        "Include the company name and every required_keyword verbatim."
                    ),
                }
            )
        elif job == "question_generation":
            slot.update(
                {
                    "candidate_id": candidate_id,
                    "required_topics": topics,
                    "construction": (
                        f"Write a synthetic job description for {role_title} at "
                        f"{company_name} in the {profile['industry']} sector. Include "
                        "every required_topic verbatim."
                    ),
                }
            )
        elif job == "answer_evaluation":
            category = ["Behavioural", "Technical", "Situational"][index % 3]
            slot.update(
                {
                    "candidate_id": None,
                    "category": category,
                    "construction": (
                        f"Write one {category.lower()} interview question for a "
                        f"{role_title} in the {profile['industry']} sector and three "
                        "distinct answers (strong, medium, weak) to that same question."
                    ),
                }
            )
        else:
            raise ValueError(f"unknown job: {job}")
        slots.append(slot)
    return slots


def _parse_teacher_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("teacher output is not JSON") from None
        data = json.loads(cleaned[start : end + 1])
    if not isinstance(data, dict):
        raise ValueError("teacher output must be a JSON object")
    return data


def _require_text(data: dict[str, Any], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"teacher output field {key!r} must be a non-empty string")
    return value.strip()


def _job_fields(data: dict[str, Any]) -> dict[str, str]:
    fields = {
        key: _require_text(data, key)
        for key in ("title", "company", "location", "rate_text", "description")
    }
    if fields["title"].casefold() == fields["company"].casefold():
        raise ValueError("job title and company must differ")
    return fields


def _fit_job_input(slot: dict[str, Any], fields: dict[str, str]) -> dict[str, Any]:
    return {
        "id": slot["case_id"],
        "title": fields["title"],
        "company": fields["company"],
        "location": fields["location"],
        "rate_text": fields["rate_text"],
        "description": fields["description"],
        "url": f"https://example.invalid/jobs/{slot['case_id']}",
        "source": "synthetic",
        "rate_min": None,
        "rate_max": None,
        "currency": "GBP" if slot["locale"] == "uk" else "USD",
        "ir35_status": None,
        "legal_fields": None,
        "contract_length": None,
        "employment_type": "unknown",
        "working_pattern": "unknown",
        "seniority": None,
    }


def _build_payload(
    slot: dict[str, Any],
    data: dict[str, Any],
    candidates_dir: Path = CANDIDATES_DIR,
) -> tuple[dict[str, Any], dict[str, Any]]:
    job = slot["job"]
    profile = next(item for item in INDUSTRY_PROFILES if item["industry"] == slot["industry"])

    if job == "triage":
        fields = _job_fields(data)
        job_item = {
            "id": slot["case_id"],
            "title": fields["title"],
            "description": fields["description"][:500],
            "rate_text": fields["rate_text"],
            "location": fields["location"],
            "employment_type": "unknown",
            "ir35_status": "unknown",
            "working_pattern": "unknown",
        }
        candidate = load_candidate(slot["candidate_id"], candidates_dir)
        inputs = {
            "jobs_json": json.dumps([job_item], indent=2),
            "candidate_profile": _candidate_profile(candidate),
            "prompt_contract": prompt_contract_block("job_classification"),
        }
        expected = {"label": slot["assigned_label"], "reason": slot["reason"]}
        return inputs, expected

    if job == "fit":
        fields = _job_fields(data)
        candidate = load_candidate(slot["candidate_id"], candidates_dir)
        inputs = {
            "job": _fit_job_input(slot, fields),
            "profile": _fit_profile(candidate, slot["locale"]),
        }
        expected = {"label": slot["assigned_label"], "reason": slot["reason"]}
        return inputs, expected

    if job == "jd_analysis":
        job_description = _require_text(data, "job_description")
        for keyword in slot["required_keywords"]:
            if keyword not in job_description:
                raise ValueError(f"keyword {keyword!r} missing verbatim from job_description")
        inputs = {
            "job_description": job_description,
            "prompt_contract": prompt_contract_block("jd_analysis"),
        }
        expected = {"keywords": list(slot["required_keywords"])}
        return inputs, expected

    if job == "ats_keywords":
        job_description = _require_text(data, "job_description")
        for keyword in slot["required_keywords"]:
            if keyword not in job_description:
                raise ValueError(f"keyword {keyword!r} missing verbatim from job_description")
        candidate = load_candidate(slot["candidate_id"], candidates_dir)
        ledger = build_evidence_ledger(candidate)
        keywords = list(slot["required_keywords"])
        inputs = {
            "cv_content": _cv_text(candidate)[:6000],
            "evidence_bank": _cv_text(candidate)[:3000],
            "target_keywords": keywords,
            "must_have": keywords[:3],
            "skill_instructions": _skill_instructions("ats-optimization"),
            "approved_evidence": evidence_records(ledger),
            "prompt_contract": prompt_contract_block("ats_keywords"),
            "candidate_contract": candidate_claim_contract("ats_keywords"),
        }
        expected = {"keywords": keywords}
        return inputs, expected

    if job in {"cv_tailoring", "cover_letter"}:
        job_description = _require_text(data, "job_description")
        for keyword in slot["required_keywords"]:
            if keyword not in job_description:
                raise ValueError(f"keyword {keyword!r} missing verbatim from job_description")
        candidate = load_candidate(slot["candidate_id"], candidates_dir)
        keywords = list(slot["required_keywords"])
        jd_model = _jd_analysis_for(
            profile,
            slot["locale"],
            slot["role_title"],
            slot["company_name"],
            keywords,
        )
        expected_facts = derive_expected_facts(candidate)
        ledger = build_evidence_ledger(candidate)
        if job == "cv_tailoring":
            tailor = CVTailor(None, master_cv_loader=lambda: candidate)  # type: ignore[arg-type]
            master_cv_slices = tailor._select_relevant_cv_slices(jd_model, candidate)
            expected_facts = derive_expected_facts(master_cv_slices)
            inputs = {
                "master_cv": master_cv_slices,
                "jd_analysis": tailor._compact_jd(jd_model),
                "variant": "A",
                "custom_instructions": "",
                "best_summary_variant": tailor._select_best_summary_variant(jd_model),
                "skill_instructions": _skill_instructions("cv-tailoring"),
                "approved_evidence": evidence_records(ledger),
                "shared_factuality_contract": SHARED_FACTUALITY_CONTRACT,
                "shared_numeric_fidelity_contract": SHARED_NUMERIC_FIDELITY_CONTRACT,
                "prompt_metadata": {
                    "prompt_id": CV_TAILORING_PROMPT.prompt_id,
                    "prompt_version": CV_TAILORING_PROMPT.prompt_version,
                    "schema_version": CV_TAILORING_PROMPT.schema_version,
                    "task_name": CV_TAILORING_PROMPT.task_name,
                },
                "final_compliance_reminder": FINAL_COMPLIANCE_REMINDER,
            }
        else:
            selection = select_evidence(ledger)
            requirements = build_job_requirements(jd_model)
            content_plan = create_content_plan(selection, requirements)
            unused_ids = set(unused_evidence_ids(selection, content_plan))
            unused = [item for item in ledger if item.id in unused_ids]
            inputs = {
                "jd_analysis": jd_model.model_dump(),
                "tailored_cv": _tailored_cv(candidate).model_dump(),
                "personal": dict(candidate.get("personal", {})),
                "variant": "A",
                "trim_instruction": None,
                "skill_instructions": _skill_instructions("cover-letter"),
                "approved_evidence": evidence_records(ledger),
                "content_plan": content_plan.to_dict(),
                "unused_approved_evidence": evidence_records(unused),
                "shared_factuality_contract": SHARED_FACTUALITY_CONTRACT,
                "shared_numeric_fidelity_contract": SHARED_NUMERIC_FIDELITY_CONTRACT,
                "prompt_metadata": {
                    "prompt_id": COVER_LETTER_GENERATION_PROMPT.prompt_id,
                    "prompt_version": COVER_LETTER_GENERATION_PROMPT.prompt_version,
                    "schema_version": COVER_LETTER_GENERATION_PROMPT.schema_version,
                    "task_name": COVER_LETTER_GENERATION_PROMPT.task_name,
                },
                "final_compliance_reminder": FINAL_COMPLIANCE_REMINDER,
            }
        expected = {
            "keywords": keywords,
            "expected_facts": expected_facts.model_dump(),
        }
        return inputs, expected

    if job == "question_generation":
        jd_text = _require_text(data, "jd_text")
        for topic in slot["required_topics"]:
            if topic not in jd_text:
                raise ValueError(f"topic {topic!r} missing verbatim from jd_text")
        candidate = load_candidate(slot["candidate_id"], candidates_dir)
        inputs = {
            "question_count": 5,
            "role_title": slot["role_title"],
            "company_name": slot["company_name"],
            "company_research": {},
            "jd_text": jd_text,
            "candidate_summary": _candidate_summary(candidate),
            "difficulty": "medium",
            "requirements": _build_requirements(jd_text),
            "prompt_contract": prompt_contract_block("question_generation"),
        }
        expected = {"topics": list(slot["required_topics"])}
        return inputs, expected

    if job == "answer_evaluation":
        question = _require_text(data, "question")
        answers_raw = data.get("answers")
        if not isinstance(answers_raw, dict):
            raise ValueError("teacher output answers must be an object")
        answers = {
            key: _require_text(answers_raw, key)
            for key in ("strong", "medium", "weak")
        }
        if len({value.casefold() for value in answers.values()}) != 3:
            raise ValueError("strong, medium and weak answers must be distinct")
        inputs = {
            "question": question,
            "category": slot["category"],
            "transcript": answers["strong"],
            "speech_metrics": None,
            "model_answer": None,
            "prompt_contract": prompt_contract_block("answer_evaluation"),
        }
        expected = {
            "question": question,
            "answers": answers,
            "order": ["strong", "medium", "weak"],
        }
        return inputs, expected

    raise ValueError(f"unknown job: {job}")


def build_case(
    slot: dict[str, Any],
    teacher_output: dict[str, Any],
    *,
    teacher_model: str,
    teacher_prompt: str,
    teacher_prompt_sha256: str,
    generated_at: str,
    candidates_dir: Path = CANDIDATES_DIR,
) -> Case:
    inputs, expected = _build_payload(slot, teacher_output, candidates_dir)
    payload = json.loads(
        json.dumps(
            {
                "case_id": slot["case_id"],
                "job": slot["job"],
                "industry": slot["industry"],
                "locale": slot["locale"],
                "candidate_id": slot.get("candidate_id"),
                "inputs": inputs,
                "expected": expected,
                "provenance": {
                    "teacher_model": teacher_model,
                    "teacher_prompt": teacher_prompt,
                    "teacher_prompt_sha256": teacher_prompt_sha256,
                    "generated_at": generated_at,
                },
            },
            ensure_ascii=False,
        )
    )
    return Case.model_validate(payload)


def _teacher_prompt(slot: dict[str, Any], prompt_text: str) -> str:
    public_slot = {key: value for key, value in slot.items() if key not in {"reason"}}
    return (
        prompt_text.rstrip()
        + "\n\nSLOT SPECIFICATION:\n"
        + json.dumps(public_slot, indent=2, sort_keys=True, ensure_ascii=False)
    )


def _check_job_invariants(job: str, cases: list[Case]) -> None:
    if job in {"triage", "fit"}:
        expected_label = "relevant" if job == "triage" else "good"
        other_label = "not_relevant" if job == "triage" else "poor"
        labels = [case.expected["label"] for case in cases]
        if labels.count(expected_label) != 10 or labels.count(other_label) != 10:
            raise ValueError(
                f"{job} cases must be balanced 10/10; got "
                f"{labels.count(expected_label)}/{labels.count(other_label)}"
            )
    industries = {case.industry for case in cases}
    if len(industries) < 6:
        raise ValueError(f"{job} cases must span at least 6 industries; got {len(industries)}")


@dataclass
class JobStats:
    job: str
    generated: int = 0
    skipped: int = 0
    retried_cases: int = 0
    attempts: int = 0
    errors: list[str] = field(default_factory=list)


async def _generate_one(
    slot: dict[str, Any],
    *,
    client: Any,
    prompt_text: str,
    teacher_model: str,
    teacher_prompt: str,
    teacher_prompt_sha256: str,
    max_attempts: int,
    retry_delay: float,
    candidates_dir: Path,
    semaphore: asyncio.Semaphore,
) -> tuple[Case | None, int, str | None]:
    error_text: str | None = None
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
                    max_tokens=16384,
                )
            data = _parse_teacher_json(content)
            generated_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            case = build_case(
                slot,
                data,
                teacher_model=teacher_model,
                teacher_prompt=teacher_prompt,
                teacher_prompt_sha256=teacher_prompt_sha256,
                generated_at=generated_at,
                candidates_dir=candidates_dir,
            )
            return case, attempts_used, None
        except Exception as exc:  # noqa: BLE001
            error_text = f"{type(exc).__name__}: {exc}"
            if attempt < max_attempts and retry_delay > 0:
                await asyncio.sleep(retry_delay)
    return None, attempts_used, error_text


async def generate_job(
    job: str,
    *,
    client: Any | None,
    model: str,
    cases_dir: Path = CASES_DIR,
    prompts_dir: Path = PROMPTS_DIR,
    candidates_dir: Path = CANDIDATES_DIR,
    force: bool = False,
    dry_run: bool = False,
    max_attempts: int = 3,
    retry_delay: float = 1.0,
    concurrency: int = 4,
) -> JobStats:
    stats = JobStats(job=job)
    prompt_path = prompts_dir / f"teacher_{job}.md"
    if not prompt_path.exists():
        raise FileNotFoundError(f"teacher prompt not found: {prompt_path}")
    prompt_text = prompt_path.read_text(encoding="utf-8")
    prompt_sha = hashlib.sha256(prompt_text.encode("utf-8")).hexdigest()
    teacher_prompt = f"bench/prompts/{prompt_path.name}"
    slots = build_slots(job, candidates_dir)

    if dry_run:
        print(f"===== {teacher_prompt} =====")
        print(prompt_text.rstrip())
        for slot in slots:
            public_slot = {key: value for key, value in slot.items() if key != "reason"}
            print(f"----- {slot['case_id']} slot -----")
            print("SLOT SPECIFICATION:")
            print(json.dumps(public_slot, indent=2, sort_keys=True, ensure_ascii=False))
        return stats

    path = cases_dir / f"{job}.jsonl"
    existing: dict[str, Case] = {}
    if path.exists():
        for case in load_cases(path):
            if case.job == job:
                existing[case.case_id] = case

    pending: list[dict[str, Any]] = []
    resolved: dict[str, Case] = {}
    for slot in slots:
        case_id = slot["case_id"]
        current = existing.get(case_id)
        if (
            current is not None
            and not force
            and current.provenance.teacher_prompt_sha256 == prompt_sha
        ):
            resolved[case_id] = current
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
                client=client,
                prompt_text=prompt_text,
                teacher_model=model,
                teacher_prompt=teacher_prompt,
                teacher_prompt_sha256=prompt_sha,
                max_attempts=max_attempts,
                retry_delay=retry_delay,
                candidates_dir=candidates_dir,
                semaphore=semaphore,
            )
            for slot in pending
        ]
        outcomes = await asyncio.gather(*tasks)
        for slot, (case, attempts_used, error) in zip(pending, outcomes, strict=True):
            stats.attempts += attempts_used
            if case is not None:
                resolved[slot["case_id"]] = case
                stats.generated += 1
                if attempts_used > 1:
                    stats.retried_cases += 1
                print(
                    f"generated {slot['case_id']} in {attempts_used} attempt(s)",
                    flush=True,
                )
            else:
                stats.errors.append(f"{slot['case_id']}: {error}")
                if slot["case_id"] in existing:
                    resolved[slot["case_id"]] = existing[slot["case_id"]]

    cases = [resolved[slot["case_id"]] for slot in slots if slot["case_id"] in resolved]
    if cases and len(cases) == CASE_COUNT_PER_JOB:
        _check_job_invariants(job, cases)
    if cases:
        write_cases(path, cases)
    return stats


def _parse_jobs(value: str) -> list[str]:
    if value == "all":
        return list(JOBS)
    jobs = [item.strip() for item in value.split(",") if item.strip()]
    unknown = [job for job in jobs if job not in JOBS]
    if unknown:
        raise ValueError(f"unknown jobs: {', '.join(unknown)}")
    return jobs


async def _run(args: argparse.Namespace) -> int:
    jobs = _parse_jobs(args.jobs)
    if args.concurrency < 1:
        raise ValueError("--concurrency must be at least 1")
    if not args.dry_run:
        if not args.base_url or not args.api_key_env:
            raise ValueError("--base-url and --api-key-env are required unless --dry-run")
        client = OpenAICompatibleClient(
            base_url=args.base_url,
            model=args.model,
            api_key_env=args.api_key_env,
            session_id="hatch-bench-s1-cases",
        )
    else:
        client = None

    any_errors = False
    for job in jobs:
        stats = await generate_job(
            job,
            client=client,
            model=args.model,
            cases_dir=args.cases_dir,
            prompts_dir=args.prompts_dir,
            candidates_dir=args.candidates_dir,
            force=args.force,
            dry_run=args.dry_run,
            max_attempts=args.max_attempts,
            retry_delay=args.retry_delay,
            concurrency=args.concurrency,
        )
        if not args.dry_run:
            print(
                f"{job}: generated={stats.generated} skipped={stats.skipped} "
                f"retried={stats.retried_cases} attempts={stats.attempts} "
                f"errors={len(stats.errors)}",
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
    parser.add_argument("--jobs", default="all")
    parser.add_argument("--cases-dir", type=Path, default=CASES_DIR)
    parser.add_argument("--prompts-dir", type=Path, default=PROMPTS_DIR)
    parser.add_argument("--candidates-dir", type=Path, default=CANDIDATES_DIR)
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
