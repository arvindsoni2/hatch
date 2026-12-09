"use client";

import { useEffect, useState, useSyncExternalStore } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { listSessions, getCoachCapabilities, getSession, getConversationalReport,
  getConversationalProgress, type ConversationalProgressRead,
  type SessionListItem, type SessionResponse } from "@/lib/api";
import { ConversationalProgress } from "@/components/coach/conversation/ConversationalProgress";
import { SessionLauncherDialog } from "@/components/coach/SessionLauncher";
import { Brain, BookOpen, ChevronRight, Loader2, Plus, Zap } from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/button";
import { PageContainer, PageHeader } from "@/components/ui/page-layout";
import { StatusBadge } from "@/components/ui/status-badge";
import { cn } from "@/lib/utils";

const STATUS_TONES: Record<string, "info" | "success" | "warning" | "danger" | "neutral"> = {
  active: "info",
  completed: "success",
  setup: "warning",
  abandoned: "danger",
};

const STATUS_LABELS: Record<string, string> = {
  setup: "Generating…",
  active: "In progress",
  completed: "Completed",
  abandoned: "Failed",
};

// Read ?launch=1 after hydration: the server renders an empty search.
function subscribeToLocation(): () => void {
  return () => {};
}

function getLocationSearch(): string {
  return window.location.search;
}

function getServerLocationSearch(): string {
  return "";
}

export default function CoachPage() {
  const router = useRouter();
  const [sessions, setSessions] = useState<SessionListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [showLauncher, setShowLauncher] = useState(false);
  const [launcherInitial, setLauncherInitial] = useState<{
    role?: string; difficulty?: "easy" | "medium" | "hard";
  }>({});
  const [progressEnabled, setProgressEnabled] = useState(false);
  const [progressSessionId, setProgressSessionId] = useState("");
  const [comparison, setComparison] = useState<"format" | "application">("format");
  const [progress, setProgress] = useState<ConversationalProgressRead | null>(null);
  const [progressStatus, setProgressStatus] = useState<"idle" | "loading" | "error" | "unlinked">("idle");
  const [progressRetry, setProgressRetry] = useState(0);
  const eligible = sessions.filter((session) => session.experience_version === "conversational_v1"
    && session.status === "completed" && session.conversation_state === "completed");
  const selectedIsVisible = eligible.some((session) => session.id === progressSessionId);

  const search = useSyncExternalStore(
    subscribeToLocation,
    getLocationSearch,
    getServerLocationSearch,
  );
  const [appliedSearch, setAppliedSearch] = useState("");
  if (search !== appliedSearch) {
    setAppliedSearch(search);
    const params = new URLSearchParams(search);
    if (params.get("launch") === "1") {
      const difficulty = params.get("difficulty");
      setLauncherInitial({
        role: params.get("role") ?? "",
        difficulty: difficulty === "easy" || difficulty === "hard" ? difficulty : "medium",
      });
      setShowLauncher(true);
    }
  }

  const fetchSessions = () =>
    listSessions(20)
      .then(setSessions)
      .catch(console.error)
      .finally(() => setLoading(false));

  useEffect(() => {
    fetchSessions();
  }, []);

  useEffect(() => {
    let ignore = false;
    getCoachCapabilities().then((capabilities) => {
      if (!ignore) setProgressEnabled(capabilities.conversational_interview ?? capabilities.conversational ?? false);
    }).catch(() => { /* Existing conversational history remains readable if capability discovery fails. */ });
    return () => { ignore = true; };
  }, []);

  const progressKey = `${progressSessionId}|${selectedIsVisible}|${comparison}|${progressRetry}`;
  const [appliedProgressKey, setAppliedProgressKey] = useState(progressKey);
  if (progressKey !== appliedProgressKey) {
    setAppliedProgressKey(progressKey);
    setProgress(null);
    setProgressStatus(progressSessionId && selectedIsVisible ? "loading" : "idle");
  }

  useEffect(() => {
    let ignore = false;
    if (!progressSessionId || !selectedIsVisible) return () => { ignore = true; };
    async function loadProgress() {
      try {
        const [session, report] = await Promise.all([
          getSession(progressSessionId), getConversationalReport(progressSessionId),
        ]);
        if (ignore) return;
        if (comparison === "application" && !session.application_id) {
          setProgressStatus("unlinked");
          return;
        }
        const result = await getConversationalProgress(comparison === "application"
          ? { application_id: session.application_id! }
          : { compatibility_key: report.compatibility_key });
        if (!ignore) {
          setProgress(result);
          setProgressStatus("idle");
        }
      } catch {
        if (!ignore) setProgressStatus("error");
      }
    }
    void loadProgress();
    return () => { ignore = true; };
  }, [progressSessionId, selectedIsVisible, comparison, progressRetry]);

  // Poll while any session is still generating so the list auto-updates
  useEffect(() => {
    const hasGenerating = sessions.some((s) => s.status === "setup");
    if (!hasGenerating) return;
    const id = setInterval(fetchSessions, 10_000);
    return () => clearInterval(id);
  }, [sessions]);

  const handleSessionCreated = (session: SessionResponse) => {
    router.push(`/coach/session/${session.id}`);
  };

  return (
    <PageContainer width="default" className="px-4 py-8">
      <PageHeader
        title="Interview Coach"
        description="Run live mock interviews and score answers. Use Interview Prep when you want saved research, likely questions, and calendar material before practice."
        actions={(
          <div className="flex flex-wrap items-center gap-2">
            <Link
              href="/prep"
              className={cn(buttonVariants({ variant: "outline", size: "sm" }), "min-h-11 sm:min-h-9")}
            >
              <BookOpen className="h-4 w-4" />
              Review Prep Materials
            </Link>
            <Button onClick={() => setShowLauncher(true)} className="gap-2" size="sm">
              <Plus className="h-4 w-4" />
              New Session
            </Button>
          </div>
        )}
      />

      <div className="mb-6 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <div className="flex items-center gap-2 text-sm font-semibold text-[var(--text)]">
              <BookOpen className="h-4 w-4 text-[var(--accent)]" />
              Interview Prep
            </div>
            <p className="mt-1 text-sm text-[var(--text-dim)]">
              Prepared material for confirmed interviews: research, likely questions, and saved session notes.
            </p>
          </div>
          <div>
            <div className="flex items-center gap-2 text-sm font-semibold text-[var(--text)]">
              <Brain className="h-4 w-4 text-[var(--accent)]" />
              Interview Coach
            </div>
            <p className="mt-1 text-sm text-[var(--text-dim)]">
              Live mock interviews that evaluate answers, generate feedback, and build follow-up practice.
            </p>
          </div>
        </div>
      </div>

      {/* Sub-navigation */}
      <div className="mb-6 flex gap-1 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] p-1">
        <span
          aria-current="page"
          className="flex items-center gap-1.5 rounded-lg bg-[var(--accent)] px-4 py-1.5 text-sm font-medium text-[var(--on-accent)]"
        >
          <Brain className="h-3.5 w-3.5" /> Sessions
        </span>
        <Link
          href="/coach/stories"
          className="flex items-center gap-1.5 rounded-lg px-4 py-1.5 text-sm font-medium text-[var(--text-dim)] hover:bg-[var(--surface)] hover:text-[var(--text)] transition-colors"
        >
          <BookOpen className="h-3.5 w-3.5" /> Story Bank
        </Link>
        <Link
          href="/coach/readiness"
          className="flex items-center gap-1.5 rounded-lg px-4 py-1.5 text-sm font-medium text-[var(--text-dim)] hover:bg-[var(--surface)] hover:text-[var(--text)] transition-colors"
        >
          <Zap className="h-3.5 w-3.5" /> Readiness
        </Link>
      </div>

      {/* Launcher modal */}
      {showLauncher && (
        <SessionLauncherDialog
          onClose={() => setShowLauncher(false)}
          onSessionCreated={handleSessionCreated}
          initialRoleTitle={launcherInitial.role}
          initialDifficulty={launcherInitial.difficulty}
        />
      )}

      {/* Session history */}
      {loading ? (
        <div className="space-y-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-16 animate-pulse rounded-xl bg-[var(--surface-2)]" />
          ))}
        </div>
      ) : sessions.length === 0 ? (
        <div className="flex flex-col items-center gap-4 rounded-xl border border-dashed border-[var(--border)] bg-[var(--surface)] px-4 py-16 text-center">
          <Brain className="h-10 w-10 text-[var(--text-muted)]" />
          <div>
            <p className="font-semibold text-[var(--text)]">No live practice sessions yet</p>
            <p className="mt-1 max-w-md text-sm text-[var(--text-dim)]">
              Start a mock interview when you are ready to answer questions out loud or in writing.
            </p>
          </div>
          <Button onClick={() => setShowLauncher(true)} className="gap-2">
            <Plus className="h-4 w-4" />
            New Session
          </Button>
        </div>
      ) : (
        <div className="space-y-3">
          {sessions.map((session) => {
            const isGenerating = session.status === "setup";
            const isFailed = session.status === "abandoned";
            return (
              <div
                key={session.id}
                className={`flex items-center justify-between rounded-xl border bg-[var(--surface)] px-4 py-3 shadow-sm transition-colors ${
                  isGenerating
                    ? "border-[var(--warning)] cursor-default"
                    : isFailed
                    ? "border-[var(--danger)] cursor-default opacity-70"
                    : "border-[var(--border)] cursor-pointer hover:border-[var(--accent)] hover:shadow-sm"
                }`}
                onClick={() => {
                  if (isGenerating || isFailed) return;
                  session.status === "completed"
                    ? router.push(`/coach/report/${session.id}`)
                    : router.push(`/coach/session/${session.id}`);
                }}
              >
                <div className="flex items-center gap-3 min-w-0">
                  {isGenerating && (
                    <Loader2 className="h-4 w-4 flex-shrink-0 animate-spin text-amber-500" />
                  )}
                  <div className="flex flex-col gap-0.5 min-w-0">
                    {isGenerating || isFailed ? <p className="font-medium text-[var(--text)] truncate">
                      {session.role_title} - {session.company_name}
                    </p> : <Link href={session.status === "completed" ? `/coach/report/${encodeURIComponent(session.id)}` : `/coach/session/${encodeURIComponent(session.id)}`}
                      onClick={(event) => event.stopPropagation()}
                      className="font-medium text-[var(--text)] truncate focus-visible:outline focus-visible:outline-2 focus-visible:outline-[var(--accent)]">
                      {session.role_title} - {session.company_name}
                    </Link>}
                    <p className="text-xs text-[var(--text-muted)]">
                      {isGenerating
                        ? "Questions being generated — check the notification bell when ready"
                        : new Date(session.created_at).toLocaleDateString("en-GB", {
                            day: "numeric",
                            month: "short",
                            year: "numeric",
                          })}
                    </p>
                  </div>
                </div>
                <div className="flex flex-shrink-0 items-center gap-3">
                  <StatusBadge tone={STATUS_TONES[session.status] ?? "neutral"}>
                    {STATUS_LABELS[session.status] ?? session.status}
                  </StatusBadge>
                  {session.experience_version !== "conversational_v1" && session.overall_score != null && (
                    <span className={`text-sm font-bold ${session.overall_score >= 8 ? "text-[var(--success)]" : session.overall_score >= 6 ? "text-[var(--warning)]" : "text-[var(--danger)]"}`}>
                      {session.overall_score.toFixed(1)}/10
                    </span>
                  )}
                  {!isGenerating && !isFailed && (
                    <ChevronRight className="h-4 w-4 text-[var(--text-muted)]" />
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {progressEnabled || eligible.length > 0 ? <section aria-labelledby="progress-context-title" className="mt-8 space-y-4 border-t border-[var(--border)] pt-6">
        <h2 id="progress-context-title" className="text-xl font-semibold text-[var(--text)]">Conversational progress</h2>
        {eligible.length === 0 ? <p className="text-sm text-[var(--text-muted)]">
          Complete a conversational interview to select a progress context.
        </p> : <>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="space-y-2 text-sm text-[var(--text-dim)]">Progress interview
              <select value={progressSessionId} onChange={(event) => setProgressSessionId(event.target.value)}
                className="block min-h-11 w-full rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-2)] px-3 focus-visible:outline focus-visible:outline-2 focus-visible:outline-[var(--accent)]">
                <option value="">Select a completed interview</option>
                {eligible.map((session) => <option key={session.id} value={session.id}>
                  {session.role_title} — {session.company_name} ({session.created_at.slice(0, 10)})
                </option>)}
              </select>
            </label>
            <label className="space-y-2 text-sm text-[var(--text-dim)]">Compare interviews
              <select value={comparison} onChange={(event) => setComparison(event.target.value as "format" | "application")}
                disabled={!progressSessionId}
                className="block min-h-11 w-full rounded-[var(--radius-control)] border border-[var(--border)] bg-[var(--surface-2)] px-3 focus-visible:outline focus-visible:outline-2 focus-visible:outline-[var(--accent)]">
                <option value="format">This exact interview format</option>
                <option value="application">This application, grouped by format</option>
              </select>
            </label>
          </div>
          {!progressSessionId ? <p className="text-sm text-[var(--text-muted)]">Select an interview to view compatible progress.</p> : null}
          {progressStatus === "loading" ? <p role="status" className="text-sm text-[var(--text-muted)]">Loading progress…</p> : null}
          {progressStatus === "error" ? <div className="space-y-3">
            <p role="alert" className="text-sm text-[var(--danger)]">Progress could not be loaded. Retry or select another interview.</p>
            <Button type="button" variant="outline" onClick={() => setProgressRetry((value) => value + 1)}>Retry progress</Button>
          </div> : null}
          {progressStatus === "unlinked" ? <p className="text-sm text-[var(--text-muted)]">This interview is not linked to an application. Compare its exact format instead.</p> : null}
          {progress ? <ConversationalProgress progress={progress} /> : null}
        </>}
      </section> : null}
    </PageContainer>
  );
}
