/**
 * Fictional, deterministic data for the README screenshot run.
 * No real candidate, employer, document or model data belongs here.
 */

export const screenshotDisplayTimeZone = "Europe/London";

const group = {
  role_family: "Delivery leadership",
  interview_type: "behavioural",
  contract_version: "coach_conversational_report_v1",
};

export const readinessPatterns = {
  include_stale: true,
  groups: [
    {
      ...group,
      session_count: 4,
      patterns: [
        {
          fingerprint: "a".repeat(64),
          group,
          dimension: "specificity",
          kind: "focus",
          trend: "declining",
          trend_label: null,
          supporting: [
            {
              session_id: "synthetic-session-1",
              completed_at: "2026-11-18T10:00:00Z",
              level: "developing",
              difficulty: "realistic",
              role_level: "senior",
            },
            {
              session_id: "synthetic-session-2",
              completed_at: "2026-11-24T10:00:00Z",
              level: "developing",
              difficulty: "realistic",
              role_level: "senior",
            },
            {
              session_id: "synthetic-session-5",
              completed_at: "2026-11-26T10:00:00Z",
              level: "needs_work",
              difficulty: "challenging",
              role_level: "senior",
            },
          ],
          stale: false,
          dismissed: false,
          seen_again: false,
        },
        {
          fingerprint: "b".repeat(64),
          group,
          dimension: "outcome",
          kind: "strength",
          trend: "improving",
          trend_label: "improving",
          supporting: [
            {
              session_id: "synthetic-session-3",
              completed_at: "2026-11-25T10:00:00Z",
              level: "strong",
              difficulty: "realistic",
              role_level: "senior",
            },
          ],
          stale: false,
          dismissed: false,
          seen_again: false,
        },
      ],
    },
    {
      role_family: "Transformation",
      interview_type: "stakeholder",
      contract_version: "coach_conversational_report_v1",
      session_count: 2,
      patterns: [
        {
          fingerprint: "c".repeat(64),
          group: {
            role_family: "Transformation",
            interview_type: "stakeholder",
            contract_version: "coach_conversational_report_v1",
          },
          dimension: "influence",
          kind: "forming",
          trend: "stable",
          trend_label: null,
          supporting: [
            {
              session_id: "synthetic-session-4",
              completed_at: "2026-11-20T10:00:00Z",
              level: "adequate",
              difficulty: "stretch",
              role_level: "lead",
            },
          ],
          stale: false,
          dismissed: false,
          seen_again: false,
        },
      ],
    },
  ],
};

export const readinessFocus = {
  items: [
    {
      id: "focus-1",
      version: 3,
      status: "active",
      active_slot: 1,
      title: "Make the measurable result explicit",
      dimension: "specificity",
      group,
      application_id: null,
      criteria: [
        { kind: "level", label: "Strong specificity", status: "in_progress", completed: 2, target: 3 },
        { kind: "practice", label: "Practice sessions", status: "in_progress", completed: 1, target: 2 },
      ],
      every_criterion_met: false,
      created_at: "2026-11-19T09:00:00Z",
    },
    {
      id: "focus-2",
      version: 1,
      status: "active",
      active_slot: 2,
      title: "Close with the decision and next step",
      dimension: "closure",
      group,
      application_id: null,
      criteria: [
        { kind: "practice", label: "Practice sessions", status: "not_started", completed: 0, target: 2 },
      ],
      every_criterion_met: false,
      created_at: "2026-11-22T09:00:00Z",
    },
  ],
  active_count: 2,
  active_limit: 3,
};

export const readinessPlan = {
  active: {
    id: "plan-1",
    version: 2,
    status: "active",
    minutes: 45,
    target_round_id: "synthetic-round-1",
    items: [
      {
        id: "plan-item-1",
        type: "practice_session",
        title: "Specificity: make the result measurable",
        minutes: 20,
        status: "todo",
        group,
        difficulty: "realistic",
        focus_area_ids: ["focus-1"],
        due_at: null,
        story_competency: null,
        question_id: null,
        auto: false,
        completed_at: null,
      },
      {
        id: "plan-item-2",
        type: "story_work",
        title: "Strengthen the platform migration story",
        minutes: 15,
        status: "done",
        group,
        difficulty: null,
        focus_area_ids: [],
        due_at: null,
        story_competency: "Delivery leadership",
        question_id: null,
        auto: true,
        completed_at: "2026-11-26T10:00:00Z",
      },
      {
        id: "plan-item-3",
        type: "review_answer",
        title: "Review the stakeholder escalation answer",
        minutes: 10,
        status: "todo",
        group,
        difficulty: null,
        focus_area_ids: [],
        due_at: null,
        story_competency: null,
        question_id: "synthetic-question-1",
        auto: false,
        completed_at: null,
      },
    ],
    unallocated_minutes: 0,
    done_count: 1,
    total_count: 3,
    started_at: "2026-11-26T09:00:00Z",
    completed_at: null,
  },
  draft: null,
};

export const readinessCoverage = {
  gaps: [{ competency: "Commercial negotiation", application_count: 2 }],
  signals: [
    {
      display: "Stakeholder influence",
      fingerprint: "d".repeat(64),
      asked_rounds: 3,
      low_rating_debriefs: 2,
      last_at: "2026-11-25T10:00:00Z",
    },
  ],
};

export const syntheticRound = {
  id: "synthetic-round-1",
  application_id: "synthetic-application-1",
  round_number: 2,
  type: "behavioural",
  scheduled_at: "2026-12-04T10:00:00Z",
  duration_minutes: 60,
  location: "Video call",
  interviewer_name: "Hiring panel",
  feedback: null,
  prep_notes: null,
  questions_asked: null,
  status: "scheduled",
  created_at: "2026-11-20T09:00:00Z",
  updated_at: "2026-11-20T09:00:00Z",
};

export const syntheticBrief = {
  round_id: "synthetic-round-1",
  state: "active",
  header: {
    company: "Northstar Systems",
    role: "Platform Delivery Lead",
    round_type: "behavioural",
    starts_at: "2026-12-04T10:00:00Z",
    display_timezone: "Europe/London",
    duration_minutes: 60,
    interviewer: "Hiring panel",
    location: "Video call",
  },
  likely_questions: [
    {
      id: "synthetic-question-1",
      text: "Tell us about a programme where delivery risk was high and expectations were unclear.",
      source: "question_bank",
    },
    {
      id: "synthetic-question-2",
      text: "How do you balance team autonomy with executive reporting requirements?",
      source: "practice",
    },
    {
      id: "synthetic-question-3",
      text: "Which delivery metrics would you trust for a platform migration?",
      source: "question_bank",
    },
  ],
  stories: [
    {
      story_id: "synthetic-story-1",
      title: "Platform migration governance reset",
      competencies: ["Delivery leadership", "Stakeholder influence"],
      score: 0.94,
      has_metric: true,
      talking_point:
        "Frame the governance reset, the measurable leading indicators, and the reduction in blocked delivery items.",
    },
    {
      story_id: "synthetic-story-2",
      title: "Executive reporting without slowing teams",
      competencies: ["Stakeholder influence"],
      score: 0.86,
      has_metric: true,
      talking_point:
        "Show the reporting cadence you replaced, the decisions it unlocked, and the team autonomy it preserved.",
    },
  ],
  watch_outs: [
    {
      fingerprint: "e".repeat(64),
      dimension: "specificity",
      source: "practice",
      sentence: "State the measurable outcome before describing the process.",
    },
  ],
  gaps: [{ competency: "Commercial negotiation", action: "draft" }],
  ask_them: [
    "How does the panel measure delivery health across platform teams?",
    "Which decisions sit with the programme lead and which with the platform owner?",
    "What would a strong first 90 days look like for this role?",
  ],
  enhancement: {
    state: "current",
    fingerprint: "f".repeat(64),
    operation_id: null,
    model_identity: "Local model",
  },
};

export const syntheticDebrief = {
  round_id: "synthetic-debrief-round",
  application_id: "synthetic-debrief-application",
  round_status: "completed",
  scheduled_at: "2026-11-28T10:00:00Z",
  duration_minutes: 60,
  status: "saved",
  version: 4,
  overall: 4,
  expectation: "yes",
  questions: [
    {
      id: "synthetic-question-1",
      text: "Tell us about a programme where delivery risk was high and expectations were unclear.",
      source_ref: null,
      asked: true,
      rating: 4,
      story_id: "synthetic-story-1",
      note: "Used the governance reset story.",
    },
    {
      id: "synthetic-question-2",
      text: "How do you balance team autonomy with executive reporting requirements?",
      source_ref: null,
      asked: true,
      rating: 3,
      story_id: null,
      note: "Keep the answer shorter.",
    },
  ],
  went_well: "Clear governance reset and a measurable reduction in blocked work.",
  do_differently: "Bring the stakeholder example forward and land the outcome sooner.",
  notes_text: null,
  questions_added: 2,
  proposals: [
    {
      id: "synthetic-proposal-1",
      kind: "question_bank",
      questions: ["How do you balance team autonomy with executive reporting requirements?"],
      story_id: null,
      story_title: null,
      accepted: false,
    },
    {
      id: "synthetic-proposal-2",
      kind: "story_use",
      questions: [],
      story_id: "synthetic-story-2",
      story_title: "Executive reporting without slowing teams",
      accepted: false,
    },
  ],
};

export const syntheticApplication = {
  id: "synthetic-application-1",
  job_id: "synthetic-job-1",
  status: "interview",
  priority: "normal",
  applied_date: "2026-11-12T09:00:00Z",
  cv_version: null,
  cover_letter_version: null,
  notes: null,
  recruiter_name: null,
  recruiter_email: null,
  recruiter_phone: null,
  agency_name: null,
  salary_offered: null,
  rejection_reason: null,
  is_active: true,
  created_at: "2026-11-01T09:00:00Z",
  updated_at: "2026-11-26T09:00:00Z",
  interviews: [syntheticRound],
  follow_ups: [],
  activity: [],
  agent_created: true,
  approval_status: "approved",
  job: {
    id: "synthetic-job-1",
    title: "Platform Delivery Lead",
    company: "Northstar Systems",
    location: "London, hybrid",
    rate_text: "GBP 650-760/day",
    rate_min: 650,
    rate_max: 760,
    url: "https://example.test/synthetic-role",
    source: "demo",
    ir35_status: "outside",
  },
};

export const syntheticDebriefApplication = {
  ...syntheticApplication,
  id: "synthetic-debrief-application",
  interviews: [
    {
      ...syntheticRound,
      id: "synthetic-debrief-round",
      application_id: "synthetic-debrief-application",
      round_number: 2,
      status: "completed",
      scheduled_at: "2026-11-28T10:00:00Z",
    },
  ],
};

export const syntheticStories = {
  items: [
    {
      id: "synthetic-story-1",
      title: "Platform migration governance reset",
      slug: "platform-migration-governance-reset",
      summary: "Reset governance for a platform migration and cut blocked work.",
      tags: ["delivery"],
      archetype_fit: ["delivery"],
      strength_score: 0.94,
      times_used: 2,
      version: 1,
      manual_rating: null,
      created_at: "2026-11-01T09:00:00Z",
      updated_at: "2026-11-20T09:00:00Z",
    },
    {
      id: "synthetic-story-2",
      title: "Executive reporting without slowing teams",
      slug: "executive-reporting-without-slowing-teams",
      summary: "Replaced a reporting cadence while preserving team autonomy.",
      tags: ["stakeholders"],
      archetype_fit: ["delivery"],
      strength_score: 0.86,
      times_used: 1,
      version: 1,
      manual_rating: null,
      created_at: "2026-11-02T09:00:00Z",
      updated_at: "2026-11-21T09:00:00Z",
    },
  ],
  total: 2,
  skip: 0,
  limit: 100,
};

export const syntheticCoverageMap = {
  application_id: "synthetic-application-1",
  covered_count: 4,
  thin_count: 1,
  gap_count: 1,
  competencies: [],
};

export const syntheticMemory = {
  kinds: [
    { kind: "dismissed_patterns", count: 2, last_updated: "2026-11-25T10:00:00Z" },
    { kind: "focus_areas_and_plans", count: 5, last_updated: "2026-11-26T10:00:00Z" },
    { kind: "briefs", count: 1, last_updated: "2026-11-24T10:00:00Z" },
    { kind: "debriefs", count: 3, last_updated: "2026-11-25T10:00:00Z" },
    { kind: "explain_tips", count: 0, last_updated: null },
    { kind: "competency_overrides", count: 1, last_updated: "2026-11-20T10:00:00Z" },
    { kind: "job_competencies", count: 2, last_updated: "2026-11-22T10:00:00Z" },
  ],
};

export const syntheticSetupStatus = {
  overall_status: "ready",
  onboarding: { status: "complete", last_completed_step: "review" },
  intent: {
    schema_version: 2,
    ai_mode: "local",
    backend_profile: "core",
    experience: "essential",
    local_primary_model: "qwen3.5-4b-q4km-primary",
    local_triage_model: "minicpm5-2b-q4km-triage",
    cloud_provider: null,
    cloud_primary_model: null,
    cloud_triage_model: null,
    restart_required: false,
  },
  ai: { mode: "local", status: "ready", healthy: true },
  capabilities: {
    profile: "core",
    selected_profile: "core",
    enabled: ["local_ai"],
    operation: null,
  },
  next_actions: [],
};

const localModels = [
  {
    catalog_id: "minicpm5-2b-q4km-triage",
    filename: "MiniCPM5-2B-Q4_K_M.gguf",
    family: "MiniCPM5",
    quantization: "Q4_K_M",
    download_size_gb: 1.6,
    min_ram_gb: 4,
  },
  {
    catalog_id: "qwen3.5-4b-q4km-primary",
    filename: "Qwen_Qwen3.5-4B-Q4_K_M.gguf",
    family: "Qwen3.5",
    quantization: "Q4_K_M",
    download_size_gb: 3.1,
    min_ram_gb: 8,
  },
];

export const syntheticModelDiscovery = {
  source: "cache",
  models: localModels,
  compatible: localModels,
  recommended_primary: localModels[1],
  recommended_triage: localModels[0],
  error: null,
};

export const syntheticProviders = {
  providers: [
    {
      id: "anthropic",
      label: "Anthropic",
      primary_model: "claude-sonnet-4",
      triage_model: "claude-haiku-4",
      models: ["claude-sonnet-4", "claude-haiku-4"],
      privacy: "Cloud",
      cost: "Provider billed",
      configured: true,
    },
    {
      id: "openai",
      label: "OpenAI",
      primary_model: "gpt-4.1",
      triage_model: "gpt-4.1-mini",
      models: ["gpt-4.1", "gpt-4.1-mini"],
      privacy: "Cloud",
      cost: "Provider billed",
      configured: false,
    },
  ],
};

export const syntheticModelTiers = {
  tiers: [
    {
      tier: "T",
      route: "llm-triage",
      model_id: "minicpm5-2b-q4km-triage",
      display_name: "MiniCPM5 2B Q4_K_M",
      status: "promoted",
      thinking: false,
      max_output_tokens: 512,
      deadline_s: 30,
    },
    {
      tier: "S",
      route: "llm-primary",
      model_id: "qwen3.5-4b-q4km-primary",
      display_name: "Qwen3.5 4B Q4_K_M",
      status: "promoted",
      thinking: false,
      max_output_tokens: 600,
      deadline_s: 90,
    },
    {
      tier: "L",
      route: "llm-deep",
      model_id: null,
      display_name: "Not configured",
      status: "optional",
      thinking: false,
      max_output_tokens: 0,
      deadline_s: 0,
    },
  ],
  tier_l: { available: true, enabled: false, min_ram_gb: 32 },
};
