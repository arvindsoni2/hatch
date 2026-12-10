import type {
  PendingApproval,
  PipelineStats,
  ApplicationListItem,
  AgentPerformance,
  PaginatedResponse,
  ProfileStatus,
  FollowUp,
  InterviewRound,
  Application,
} from "@/lib/api";
import { serverApiFetch } from "@/lib/server-api";
import type { ReadinessNextAction } from "@/lib/coachReadinessApi";
import { parseInterviewTime } from "@/lib/formatInterviewTime";
import { TodayPageClient } from "./TodayPageClient";
import type { HatchJob } from "@/components/hatch/screens/TodayScreen";

export const revalidate = 30;

type SetupStatus = {
  ai?: {
    configured?: boolean;
    healthy?: boolean;
    action_required?: string | null;
  };
};

function pendingToHatchJob(a: PendingApproval): HatchJob {
  const hasDims = a.skill_match != null || a.experience_match != null || a.rate_match != null || a.location_match != null;
  return {
    id: a.application_id,
    jobPostingId: a.job_id ?? undefined,
    title: a.job_title ?? "Untitled Role",
    company: a.company ?? "—",
    loc: "—",
    rate: a.rate_text ?? "—",
    score: a.overall_score ?? 0,
    // Pending approvals have match evidence, not a generated CV pack. A prior
    // document score must not make this pre-generation state look complete.
    ats: undefined,
    dims: hasDims ? {
      Skills: a.skill_match ?? 0,
      Experience: a.experience_match ?? 0,
      Rate: a.rate_match ?? 0,
      Location: a.location_match ?? 0,
    } : undefined,
    state: "ready",
  };
}

function readyToApplyToHatchJob(a: ApplicationListItem): HatchJob {
  return {
    id: a.id,
    jobPostingId: a.job_id ?? undefined,
    title: a.job_title ?? "Untitled Role",
    company: a.job_company ?? "—",
    loc: a.job_location ?? "—",
    rate: a.job_rate_text ?? "—",
    score: a.agent_score ?? 0,
    ats: a.latest_cv_ats_score ?? undefined,
    state: "ready_to_apply",
  };
}

function watchedCompanyToHatchJob(a: ApplicationListItem): HatchJob {
  return {
    id: a.id,
    jobPostingId: a.job_id ?? undefined,
    title: a.job_title ?? "Untitled Role",
    company: a.job_company ?? "—",
    loc: a.job_location ?? "—",
    rate: a.job_rate_text ?? "—",
    score: a.agent_score ?? 0,
    state: "ready",
    jobUrl: a.job_url ?? undefined,
    source: "watched_company",
  };
}

function daysUntilInterview(scheduledAt: string): number {
  return Math.ceil(
    (parseInterviewTime(scheduledAt).getTime() - Date.now()) / (1000 * 60 * 60 * 24),
  );
}

export default async function TodayPage() {
  const [approvals, readyToApplyPage, discoveredPage, pipeline, profile, overdueFollowUps, agentPerf, upcomingInterviews, readinessActions] = await Promise.all([
    serverApiFetch<PendingApproval[]>("/api/agents/approvals/pending"),
    serverApiFetch<PaginatedResponse<ApplicationListItem>>("/api/applications?status=ready_to_apply&skip=0&limit=20"),
    serverApiFetch<PaginatedResponse<ApplicationListItem>>("/api/applications?status=discovered&skip=0&limit=50"),
    serverApiFetch<PipelineStats>("/api/agents/dashboard/pipeline"),
    serverApiFetch<ProfileStatus>("/api/v2/profile/status"),
    serverApiFetch<FollowUp[]>("/api/interviews/follow-ups/overdue"),
    serverApiFetch<AgentPerformance>("/api/analytics/agent-performance"),
    serverApiFetch<InterviewRound[]>("/api/interviews/upcoming?days=14"),
    serverApiFetch<ReadinessNextAction[]>("/api/coach/readiness/next-actions").catch(() => []),
  ]);

  let setupStatus: SetupStatus | null = null;
  try {
    setupStatus = await serverApiFetch<SetupStatus>("/api/setup/status");
  } catch {
    setupStatus = null;
  }

  // Build upcoming interview card data if a real interview is scheduled
  let upcomingInterview: { scheduledAt: string; title: string; company: string; daysUntil: number } | null = null;
  const next = upcomingInterviews[0] ?? null;
  if (next?.scheduled_at) {
    const daysUntil = daysUntilInterview(next.scheduled_at);
    if (daysUntil >= 0) {
      let title = "Interview";
      let company = "";
      try {
        const app = await serverApiFetch<Application>(`/api/applications/${next.application_id}`);
        title = app.job?.title ?? "Interview";
        company = app.job?.company ?? "";
      } catch {
        // use defaults
      }
      upcomingInterview = { scheduledAt: next.scheduled_at, title, company, daysUntil };
    }
  }

  const jobs: HatchJob[] = [
    ...approvals.map(pendingToHatchJob),
    ...readyToApplyPage.items.map(readyToApplyToHatchJob),
  ];
  const watchedCompanyJobs = discoveredPage.items
    .filter((item) => item.job_source === "watched_company")
    .map(watchedCompanyToHatchJob);

  // funnel.scorer = scored (jobs Scorer evaluated); arrow out = shortlisted (passed threshold)
  const funnel = {
    scout:  pipeline?.discovered  ?? 0,
    scorer: pipeline?.scored      ?? 0,
    tailor: pipeline?.tailored    ?? 0,
    coach:  pipeline?.coach_sessions ?? 0,
  };

  // transit = jobs moving between stages
  const transit = {
    scout_to_scorer:  pipeline?.scored      ?? 0,  // jobs Scorer evaluated
    scorer_to_tailor: pipeline?.shortlisted ?? 0,  // shortlisted → sent to tailor
    tailor_to_coach:  pipeline?.coach_sessions ?? 0,  // generated Coach sessions
  };

  return (
    <TodayPageClient
      jobs={jobs}
      watchedCompanyJobs={watchedCompanyJobs}
      funnel={funnel}
      transit={transit}
      profileName={profile?.candidate_name}
      followUpCount={overdueFollowUps.length}
      readinessActions={readinessActions}
      agentPerf={agentPerf}
      upcomingInterview={upcomingInterview}
      aiSetupIncomplete={setupStatus?.ai ? !setupStatus.ai.healthy : false}
      aiActionRequired={setupStatus?.ai?.action_required ?? null}
    />
  );
}
