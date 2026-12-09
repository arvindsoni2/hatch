"use client";

import { useState, useEffect, useCallback } from "react";
import {
  fetchJobs,
  fetchRawProfile,
  fetchScoringInsights,
  runArchive,
  rescoreUnscored,
  type Job,
  type ScrapeResult,
  type ScoringInsights,
} from "@/lib/api";
import { JobCard } from "@/components/JobCard";
import { FilterPanel, type FilterValues } from "@/components/FilterPanel";
import { ErrorBanner } from "@/components/ErrorBanner";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/EmptyState";
import { ChevronLeft, ChevronRight, Eye, Archive, Zap } from "lucide-react";

const PAGE_SIZE = 50;

function JobsLoadingSkeleton() {
  return (
    <div className="space-y-3" role="status" aria-live="polite" aria-label="Loading jobs">
      <span className="sr-only">Loading jobs…</span>
      {[0, 1, 2].map((index) => (
        <div
          key={index}
          className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4"
          data-testid="jobs-loading-skeleton"
        >
          <div className="flex items-start justify-between gap-4">
            <div className="min-w-0 flex-1 space-y-3">
              <div className="h-4 w-2/3 animate-pulse rounded bg-[var(--surface-3)]" />
              <div className="h-3 w-1/2 animate-pulse rounded bg-[var(--surface-2)]" />
              <div className="h-3 w-5/6 animate-pulse rounded bg-[var(--surface-2)]" />
            </div>
            <div className="h-8 w-16 animate-pulse rounded-full bg-[var(--surface-3)]" />
          </div>
        </div>
      ))}
    </div>
  );
}

export default function JobsPage() {
  const [threshold, setThreshold] = useState(0.75);
  const [thresholdLoaded, setThresholdLoaded] = useState(false);
  const [showAll, setShowAll] = useState(() =>
    typeof window !== "undefined" && new URLSearchParams(window.location.search).get("view") === "all"
  );
  const [showArchived, setShowArchived] = useState(false);
  const [archiving, setArchiving] = useState(false);
  const [archiveResult, setArchiveResult] = useState<{ archived: number } | null>(null);
  const [scraperError, setScraperError] = useState<string | null>(null);
  const [rescoring, setRescoring] = useState(false);
  const [rescoreResult, setRescoreResult] = useState<{ queued: number } | null>(null);
  const [sortBy, setSortBy] = useState<"newest" | "fit" | "opportunity" | "rate">(() => {
    if (typeof window === "undefined") return "newest";
    const value = new URLSearchParams(window.location.search).get("sort");
    return value === "fit" || value === "opportunity" || value === "rate" ? value : "newest";
  });

  const [filters, setFilters] = useState<FilterValues>({
    search: typeof window !== "undefined"
      ? new URLSearchParams(window.location.search).get("search") ?? ""
      : "",
    ir35_status: "",
    source: "",
    min_rate: "",
    hide_ghosts: true,
  });

  const [page, setPage] = useState(0);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [insights, setInsights] = useState<ScoringInsights | null>(null);

  // Load threshold from profile once
  useEffect(() => {
    fetchRawProfile()
      .then((p) => {
        setThreshold(p.scoring?.shortlist_threshold ?? 0.75);
      })
      .catch(() => {})
      .finally(() => setThresholdLoaded(true));
  }, []);

  const loadJobs = useCallback(() => {
    return fetchJobs(
      {
        search: filters.search || undefined,
        legal_fields: filters.ir35_status ? { ir35_status: filters.ir35_status } : undefined,
        source: filters.source || undefined,
        min_rate: filters.min_rate ? parseFloat(filters.min_rate) : undefined,
        hide_ghosts: showArchived ? false : filters.hide_ghosts,
        min_match_score: showAll || showArchived ? undefined : threshold,
        sort_by: sortBy,
      },
      page,
      PAGE_SIZE,
    )
      .then((res) => {
        setError(null);
        setJobs(res.items);
        setTotal(res.total);
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : "Failed to load jobs");
      })
      .finally(() => {
        setLoading(false);
      });
  }, [filters, page, threshold, showAll, showArchived, sortBy]);

  function handleSortChange(value: "newest" | "fit" | "opportunity" | "rate") {
    setSortBy(value);
    setPage(0);
    setLoading(true);
    setError(null);
    const url = new URL(window.location.href);
    if (value === "newest") url.searchParams.delete("sort");
    else url.searchParams.set("sort", value);
    window.history.replaceState(null, "", url);
  }

  // Load scoring insights when not in archive/show-all mode
  useEffect(() => {
    if (!showAll && !showArchived) {
      fetchScoringInsights().then(setInsights).catch(() => {});
    }
  }, [showAll, showArchived]);

  useEffect(() => {
    if (thresholdLoaded) void loadJobs();
  }, [loadJobs, thresholdLoaded]);

  function handleFilterChange(newFilters: FilterValues) {
    setFilters(newFilters);
    setPage(0);
    setLoading(true);
    const url = new URL(window.location.href);
    if (newFilters.search.trim()) url.searchParams.set("search", newFilters.search.trim());
    else url.searchParams.delete("search");
    window.history.replaceState(null, "", url);
  }

  function handleScrapeComplete(results: ScrapeResult[]) {
    const hadErrors = results.some((r) => r.errors > 0);
    if (hadErrors) {
      setScraperError("One or more scrapers reported errors on this run.");
    } else {
      setScraperError(null);
    }
    setLoading(true);
    void loadJobs();
  }

  async function handleRescore() {
    setRescoring(true);
    setRescoreResult(null);
    try {
      const result = await rescoreUnscored();
      setRescoreResult(result);
      setLoading(true);
      void loadJobs();
    } catch {
      // non-critical
    } finally {
      setRescoring(false);
    }
  }

  async function handleRunArchive() {
    setArchiving(true);
    try {
      const result = await runArchive();
      setArchiveResult(result);
      setLoading(true);
      void loadJobs();
    } catch {
      // silently ignore archive errors — non-critical
    } finally {
      setArchiving(false);
    }
  }

  const totalPages = Math.ceil(total / PAGE_SIZE);
  const startItem = page * PAGE_SIZE + 1;
  const endItem = Math.min((page + 1) * PAGE_SIZE, total);
  const thresholdPct = Math.round(threshold * 100);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-[28px] font-semibold" style={{ color: "var(--text)", letterSpacing: "-0.025em" }}>Jobs</h1>
          <p className="mt-0.5 text-sm" style={{ color: "var(--text-muted)" }}>
            Review discovered roles and choose which opportunities to pursue.
          </p>
          <p className="mt-1 text-xs" style={{ color: "var(--text-muted)" }} aria-live="polite" aria-atomic="true">
            {showArchived
              ? `Archived jobs. ${total.toLocaleString()} total`
              : !showAll
              ? `Showing matches ≥ ${thresholdPct}%, ${total.toLocaleString()} jobs`
              : `All ${total.toLocaleString()} jobs`}
          </p>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <Button
            variant="outline"
            size="sm"
            onClick={() => { setLoading(true); setShowArchived((v) => !v); setPage(0); }}
            className="flex items-center gap-2 min-h-[44px]"
          >
            <Archive className="h-4 w-4" />
            {showArchived ? "Active jobs" : "Archived"}
          </Button>
          {!showArchived && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => { setLoading(true); setShowAll((v) => !v); setPage(0); }}
              className="flex items-center gap-2"
            >
              <Eye className="h-4 w-4" />
              {showAll ? `Show ≥${thresholdPct}% only` : "Show all"}
            </Button>
          )}
          {showArchived && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => void handleRunArchive()}
              disabled={archiving}
              className="flex items-center gap-2 text-amber-700 border-amber-300 hover:bg-amber-50"
            >
              {archiving ? "Archiving…" : "Run archive now"}
            </Button>
          )}
        </div>
      </div>

      {/* Scraper error banner */}
      {scraperError && (
        <ErrorBanner
          variant="scraper_failure"
          message={scraperError}
          onDismiss={() => setScraperError(null)}
        />
      )}

      {/* Archive result notice */}
      {archiveResult && (
        <div className="flex items-center gap-2 text-sm rounded-lg px-4 py-2.5" style={{ background: "var(--surface-2)", color: "var(--text-dim)" }}>
          <Archive className="h-4 w-4 text-slate-400" />
          Archived {archiveResult.archived} job{archiveResult.archived !== 1 ? "s" : ""}.
          <button onClick={() => setArchiveResult(null)} className="ml-auto text-xs underline">Dismiss</button>
        </div>
      )}

      {/* Rescore result notice */}
      {rescoreResult && (
        <div className="flex items-center gap-2 text-sm rounded-lg px-4 py-2.5" style={{ background: "var(--surface-2)", color: "var(--text-dim)" }}>
          <Zap className="h-4 w-4" style={{ color: "var(--accent)" }} />
          {rescoreResult.queued > 0
            ? `${rescoreResult.queued} job${rescoreResult.queued !== 1 ? "s" : ""} queued for scoring. Results will appear within the next scrape cycle.`
            : "All jobs are already scored."}
          <button onClick={() => setRescoreResult(null)} className="ml-auto text-xs underline">Dismiss</button>
        </div>
      )}

      {/* Unscored jobs banner (visible in Show All mode) */}
      {showAll && !loading && (() => {
        const unscoredCount = jobs.filter((j) => j.match_score == null).length;
        if (unscoredCount === 0) return null;
        return (
          <div className="flex items-center gap-3 rounded-xl px-4 py-3 text-sm" style={{ background: "var(--warning-soft, #fef3c7)", border: "1px solid var(--warning, #f59e0b)", color: "var(--text-dim)" }}>
            <Zap className="h-4 w-4 shrink-0" style={{ color: "var(--warning, #f59e0b)" }} />
            <span><strong>{unscoredCount}</strong> job{unscoredCount !== 1 ? "s" : ""} {unscoredCount !== 1 ? "haven't" : "hasn't"} been scored yet. They were stored before the scoring pipeline ran.</span>
            <button
              onClick={() => void handleRescore()}
              disabled={rescoring}
              className="ml-auto shrink-0 flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold"
              style={{ background: "var(--warning, #f59e0b)", color: "#fff" }}
            >
              <Zap className="h-3 w-3" />
              {rescoring ? "Queuing…" : "Score now"}
            </button>
          </div>
        );
      })()}

      {/* Filter panel */}
      <FilterPanel
        filters={filters}
        onFilterChange={handleFilterChange}
        onScrapeComplete={handleScrapeComplete}
      />

      <div className="flex items-center justify-end gap-2">
        <label htmlFor="job-sort" className="text-xs" style={{ color: "var(--text-muted)" }}>Sort by</label>
        <select
          id="job-sort"
          value={sortBy}
          onChange={(event) => handleSortChange(event.target.value as typeof sortBy)}
          className="rounded-md px-3 py-2 text-sm"
          style={{ background: "var(--surface)", border: "1px solid var(--border)", color: "var(--text)" }}
        >
          <option value="newest">Newest</option>
          <option value="fit">Best fit</option>
          <option value="opportunity">Best opportunity</option>
          <option value="rate">Highest compensation</option>
        </select>
      </div>

      {/* Score band legend — all bounds derived from threshold */}
      {!showAll && (() => {
        const midPct = Math.max(1, Math.round(thresholdPct / 2));
        return (
          <div className="flex items-center gap-4 text-xs" style={{ color: "var(--text-muted)" }}>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full inline-block" style={{ background: "var(--success)" }} />
              ≥{thresholdPct}% auto-shortlisted
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full inline-block" style={{ background: "var(--warning)" }} />
              {midPct}-{thresholdPct - 1}% parked
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full inline-block" style={{ background: "var(--border)" }} />
              &lt;{midPct}% hidden
            </span>
          </div>
        );
      })()}

      {/* Results */}
      {loading ? (
        <JobsLoadingSkeleton />
      ) : error ? (
        <div className="rounded-xl border border-[var(--danger)] bg-[var(--danger-soft)] p-8 text-center">
          <p className="font-medium text-[var(--danger)]">{error}</p>
          <p className="mx-auto mt-2 max-w-md text-sm text-[var(--text-dim)]">
            Try again, or open Diagnostics if the backend or scraper keeps failing.
          </p>
          <div className="mt-4 flex flex-col items-center justify-center gap-2 sm:flex-row">
            <Button onClick={() => { setLoading(true); void loadJobs(); }} variant="outline" size="sm">
              Retry
            </Button>
            <a
              href="/settings/system"
              className="inline-flex min-h-11 items-center rounded-[var(--radius-control)] px-3 text-sm font-semibold text-[var(--accent)] underline-offset-4 hover:underline sm:min-h-9"
            >
              Open Diagnostics
            </a>
          </div>
        </div>
      ) : jobs.length === 0 ? (
        (() => {
          if (showArchived) return <EmptyState cause="generic" />;
          if (showAll) return <EmptyState cause="no-results" onAction={() => { setLoading(true); setShowAll(false); }} />;
          if ((insights?.total_jobs_in_db ?? 0) === 0) {
            return (
              <EmptyState
                cause="no-scrape"
                secondaryHref="/settings/preferences"
                secondaryLabel="Review Job Preferences"
              />
            );
          }
          if ((insights?.total_scored ?? 0) === 0) return <EmptyState cause="scraped-unscored" onAction={() => { setLoading(true); void loadJobs(); }} />;
          return <EmptyState cause="no-results" onAction={() => { setLoading(true); setShowAll(true); }} />;
        })()
      ) : (
        <>
          <div className="space-y-2">
            {jobs.map((job) => (
              <JobCard key={job.id} job={job} threshold={threshold} />
            ))}
          </div>

          {total > PAGE_SIZE && (
            <div className="flex items-center justify-between">
              <p className="text-sm text-slate-500">
                Showing {startItem}-{endItem} of {total.toLocaleString()} jobs
              </p>
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => { setLoading(true); setPage((p) => Math.max(0, p - 1)); }}
                  disabled={page === 0}
                >
                  <ChevronLeft className="h-4 w-4" /> Previous
                </Button>
                <span className="text-sm text-slate-600">
                  Page {page + 1} of {totalPages}
                </span>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => { setLoading(true); setPage((p) => Math.min(totalPages - 1, p + 1)); }}
                  disabled={page >= totalPages - 1}
                >
                  Next <ChevronRight className="h-4 w-4" />
                </Button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
