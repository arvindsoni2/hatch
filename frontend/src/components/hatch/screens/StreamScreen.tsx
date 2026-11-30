"use client";
import { useState } from 'react';
import Link from 'next/link';
import { Card } from '../Card';
import { Chip } from '../Chip';
import { ScorePill } from '../ScorePill';
import { StageTrack } from '../StageTrack';
import { Btn } from '../Btn';
import { Dot } from '../Dot';
import { HatchIcon } from '../HatchIcon';
import { useIsMobile } from '@/hooks/useMediaQuery';
import { safeUrl } from '@/lib/safeUrl';
import type { HatchJob } from './TodayScreen';

type StreamFilter = 'all' | 'ready' | 'tailoring' | 'apply' | 'parked';

const STATUS_META: Record<string, { label: string; color: string; dot: boolean; pulse?: boolean }> = {
  ready:           { label: 'Ready to review', color: 'var(--success)', dot: true },
  tailoring:       { label: 'Preparing CV pack…', color: 'var(--warning)', dot: true, pulse: true },
  tailoring_failed:{ label: 'CV pack was not generated', color: 'var(--danger)', dot: true },
  ready_to_apply:  { label: 'Ready to apply', color: 'var(--warning)', dot: true },
  parked:          { label: 'Below match bar', color: 'var(--warning)', dot: false },
  applied:         { label: 'Applied', color: 'var(--accent)', dot: false },
  rejected:        { label: 'Dismissed', color: 'var(--text-muted)', dot: false },
};

function stageOf(job: HatchJob): number {
  if (job.state === 'ready_to_apply') return 4;
  if (job.state === 'ready')          return 3;
  if (job.state === 'tailoring')      return 2;
  if (job.state === 'tailoring_failed') return 2;
  return 1;
}

interface StreamScreenProps {
  jobs: HatchJob[];
  defaultFilter?: StreamFilter;
  onReview?: (ids: string[]) => void;
  onApprove?: (id: string, jobPostingId?: string) => void;
  onBulkApprove?: (jobs: HatchJob[]) => void | Promise<void>;
  approvingIds?: string[];
  bulkNotice?: string | null;
  bulkRunning?: boolean;
}

function isBulkEligible(job: HatchJob) {
  return job.state === 'ready' || job.state === 'tailoring_failed';
}

export function StreamScreen({
  jobs,
  defaultFilter = 'all',
  onReview,
  onApprove,
  onBulkApprove,
  approvingIds = [],
  bulkNotice = null,
  bulkRunning = false,
}: StreamScreenProps) {
  const [filter, setFilter] = useState<StreamFilter>(() => {
    if (typeof window === 'undefined') return defaultFilter;
    const stage = new URLSearchParams(window.location.search).get('stage');
    return stage === 'ready' || stage === 'tailoring' || stage === 'apply' || stage === 'parked' || stage === 'all'
      ? stage
      : defaultFilter;
  });
  const [bulkMode, setBulkMode] = useState(false);
  const [selectedBulkIds, setSelectedBulkIds] = useState<Set<string>>(() => new Set());
  const isMobile = useIsMobile();

  const counts = {
    all:      jobs.filter((j) => j.state !== 'applied' && j.state !== 'rejected').length,
    ready:    jobs.filter((j) => j.state === 'ready').length,
    tailoring:jobs.filter((j) => j.state === 'tailoring' || j.state === 'tailoring_failed').length,
    apply:    jobs.filter((j) => j.state === 'ready_to_apply').length,
    parked:   jobs.filter((j) => j.state === 'parked').length,
  };

  const filtered = jobs.filter((j) => {
    if (j.state === 'applied' || j.state === 'rejected') return false;
    if (filter === 'all') return true;
    if (filter === 'apply') return j.state === 'ready_to_apply';
    if (filter === 'tailoring') return j.state === 'tailoring' || j.state === 'tailoring_failed';
    return j.state === filter;
  });
  const selectedBulkJobs = filtered.filter((job) => selectedBulkIds.has(job.id) && isBulkEligible(job));
  const bulkEligibleCount = filtered.filter(isBulkEligible).length;
  const showBulkPrep = Boolean(onBulkApprove) && bulkEligibleCount > 1;

  const CHIPS: { key: StreamFilter; label: string }[] = [
    { key: 'all',      label: 'All'      },
    { key: 'ready',    label: 'Ready'    },
    { key: 'tailoring',label: 'Tailoring'},
    { key: 'apply',    label: 'Apply'    },
    { key: 'parked',   label: 'Parked'   },
  ];

  function selectFilter(next: StreamFilter) {
    setFilter(next);
    if (typeof window === 'undefined') return;
    const url = new URL(window.location.href);
    if (next === 'all') {
      url.searchParams.delete('stage');
    } else {
      url.searchParams.set('stage', next);
    }
    window.history.pushState(null, '', `${url.pathname}${url.search}${url.hash}`);
  }

  function toggleBulkMode() {
    setBulkMode((current) => !current);
    setSelectedBulkIds(new Set());
  }

  function toggleBulkSelection(jobId: string) {
    setSelectedBulkIds((current) => {
      const next = new Set(current);
      if (next.has(jobId)) next.delete(jobId);
      else next.add(jobId);
      return next;
    });
  }

  function generateBulkPacks() {
    if (selectedBulkJobs.length === 0) return;
    void onBulkApprove?.(selectedBulkJobs);
    setBulkMode(false);
    setSelectedBulkIds(new Set());
  }

  const emptyState = (
    <div role="status" aria-label="No roles in this Pipeline stage" style={{ textAlign: 'center', padding: '40px 0', color: 'var(--text-muted)', fontSize: 13 }}>
      <div style={{ fontSize: 15, fontWeight: 700, color: 'var(--text)' }}>No roles match this stage</div>
      <p style={{ margin: '6px auto 14px', maxWidth: 360, lineHeight: 1.5 }}>
        Choose another stage to see more of your pipeline.
      </p>
      <Link
        href="/jobs?view=all"
        className="hatch-interactive"
        style={{ color: 'var(--accent)', fontSize: 13, fontWeight: 700, textDecoration: 'none' }}
      >
        View all jobs
      </Link>
    </div>
  );

  return (
    <div>
      {/* Mobile header */}
      {isMobile && <div style={{ padding: '8px 0 14px' }}>
        <h1 style={{ margin: 0, fontSize: 26, fontWeight: 700, letterSpacing: '-0.03em', color: 'var(--text)' }}>Pipeline</h1>
        <div style={{ fontSize: 12.5, color: 'var(--text-muted)', marginTop: 2 }}>Roles moving from discovery to application</div>
      </div>}

      {/* Filter chips */}
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 12, marginBottom: 14, flexWrap: 'wrap' }}>
        <div style={{ display: 'flex', gap: 8, overflowX: 'auto', paddingBottom: 2 }}>
          {CHIPS.map(({ key, label }) => {
            const active = key === filter;
            return (
              <button
                key={key}
                type="button"
                className="hatch-interactive"
                aria-pressed={active}
                onClick={() => selectFilter(key)}
                style={{
                  display: 'inline-flex', alignItems: 'center', gap: 6,
                  padding: '7px 12px', borderRadius: 999, cursor: 'pointer',
                  fontSize: 12.5, fontWeight: 600, whiteSpace: 'nowrap',
                  background: active ? 'var(--accent-soft)' : 'var(--surface)',
                  color: active ? 'var(--accent)' : 'var(--text-dim)',
                  border: `1px solid ${active ? 'transparent' : 'var(--border)'}`,
                }}
              >
                {label}
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: 11, opacity: 0.8 }}>
                  {counts[key]}
                </span>
              </button>
            );
          })}
        </div>
        {(showBulkPrep || bulkNotice) && (
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'flex-end', gap: 8, flexWrap: 'wrap' }}>
            {bulkNotice ? (
              <span role="status" style={{ fontSize: 12, color: 'var(--text-muted)' }}>{bulkNotice}</span>
            ) : null}
            {showBulkPrep && (
              bulkMode ? (
                <>
                  <Btn kind="success" size="sm" icon="check" disabled={selectedBulkJobs.length === 0 || bulkRunning} onClick={generateBulkPacks}>
                    Generate {selectedBulkJobs.length} CV {selectedBulkJobs.length === 1 ? 'pack' : 'packs'}
                  </Btn>
                  <Btn kind="ghost" size="sm" onClick={toggleBulkMode} disabled={bulkRunning}>Cancel</Btn>
                </>
              ) : (
                <Btn kind="soft" size="sm" icon="check" onClick={toggleBulkMode} disabled={bulkRunning}>
                  Select CV packs
                </Btn>
              )
            )}
          </div>
        )}
      </div>

      {/* ── Desktop table (md+) ── */}
      {!isMobile && <div>
        {filtered.length === 0 ? emptyState : (
          <div>
            {/* Table header */}
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: `${bulkMode ? '32px ' : ''}minmax(180px, 1.35fr) minmax(64px, 72px) minmax(160px, 210px) minmax(124px, 148px) minmax(104px, 110px)`,
                gap: '0 12px',
                padding: '0 14px 8px',
                fontSize: 10.5,
                fontWeight: 700,
                letterSpacing: '0.07em',
                color: 'var(--text-muted)',
              }}
            >
              {bulkMode && <span aria-hidden="true" />}
              <span>ROLE</span>
              <span>MATCH</span>
              <span>PIPELINE STAGE</span>
              <span>STATUS</span>
              <span style={{ textAlign: 'right' }}>ACTION</span>
            </div>

            {/* Table rows */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, paddingBottom: 18 }}>
              {filtered.map((job) => {
                const ready = job.state === 'ready';
                const reviewable = job.state === 'ready' || job.state === 'parked';
                const retryable = job.state === 'tailoring_failed';
                const approving = approvingIds.includes(job.id);
                const m = STATUS_META[job.state] ?? STATUS_META.tailoring;
                return (
                  <div
                    key={job.id}
                    style={{
                      display: 'grid',
                      gridTemplateColumns: `${bulkMode ? '32px ' : ''}minmax(180px, 1.35fr) minmax(64px, 72px) minmax(160px, 210px) minmax(124px, 148px) minmax(104px, 110px)`,
                      gap: '0 12px',
                      alignItems: 'center',
                      padding: '12px 14px',
                      borderRadius: 12,
                      background: ready ? 'color-mix(in srgb, var(--accent) 6%, var(--surface))' : 'var(--surface)',
                      border: `1px solid ${ready ? 'var(--accent-soft)' : 'var(--border)'}`,
                    }}
                  >
                    {bulkMode && (
                      <label style={{ display: 'inline-flex', alignItems: 'center', justifyContent: 'center' }}>
                        <input
                          aria-label={`Select ${job.title}`}
                          type="checkbox"
                          checked={selectedBulkIds.has(job.id)}
                          disabled={!isBulkEligible(job) || approving}
                          onChange={() => toggleBulkSelection(job.id)}
                          style={{ accentColor: 'var(--accent)' }}
                        />
                      </label>
                    )}
                    {/* ROLE */}
                    <div style={{ minWidth: 0 }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                        <span style={{ fontSize: 14, fontWeight: 700, color: 'var(--text)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                          {job.title}
                        </span>
                        {safeUrl(job.jobUrl) && (
                          <a
                            href={safeUrl(job.jobUrl) ?? undefined}
                            target="_blank"
                            rel="noopener noreferrer"
                            aria-label={`Open ${job.title} job posting`}
                            style={{ flexShrink: 0, color: 'var(--text-muted)', lineHeight: 1 }}
                          >
                            <HatchIcon name="externalLink" size={12} color="var(--text-muted)" />
                          </a>
                        )}
                      </div>
                      <div style={{ fontSize: 11.5, color: 'var(--text-muted)', marginTop: 2 }}>
                        {job.company} · {job.loc}
                        {job.rate && job.rate !== '—' ? <span style={{ color: 'var(--text-dim)', fontWeight: 600 }}> · {job.rate}</span> : null}
                      </div>
                      {job.failureReason && <div style={{ fontSize: 11, color: 'var(--danger, #ef4444)', marginTop: 4 }}>{job.failureReason}</div>}
                    </div>

                    {/* MATCH */}
                    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: 5 }}>
                      <ScorePill score={job.score} />
                      {job.ats != null && (
                        <Chip color="var(--success)" bg="var(--success-soft)" icon="check" style={{ fontSize: 10.5, padding: '2px 6px' }}>
                          CV ATS {job.ats}%
                        </Chip>
                      )}
                    </div>

                    {/* PIPELINE STAGE */}
                    <div style={{ display: 'flex', alignItems: 'center' }}>
                      <StageTrack stage={stageOf(job)} pct={Math.round(job.score * 100)} compact />
                    </div>

                    {/* STATUS */}
                    <div style={{ display: 'flex', alignItems: 'center', gap: 5, fontSize: 12, fontWeight: 600, color: m.color }}>
                      {m.dot && <Dot color={m.color} size={6} pulse={m.pulse} />}
                      {m.label}
                    </div>

                    {/* ACTION */}
                    <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
                      {ready || retryable ? (
                        <Btn
                          kind="success"
                          size="sm"
                          icon="check"
                          disabled={approving}
                          onClick={(e) => { e.stopPropagation(); onApprove?.(job.id, job.jobPostingId); }}
                        >
                          {approving ? 'Preparing…' : retryable ? 'Retry CV pack' : 'Generate CV pack'}
                        </Btn>
                      ) : reviewable ? (
                        <Btn kind="soft" size="sm" iconR="chevronR" onClick={() => onReview?.([job.id])}>
                          Review
                        </Btn>
                      ) : (
                        <Btn kind="soft" size="sm" disabled>
                          {job.state === 'tailoring' ? 'In progress' : 'CV pack ready'}
                        </Btn>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>}

      {/* ── Mobile cards ── */}
      {isMobile && <div style={{ display: 'flex', flexDirection: 'column', gap: 11, paddingBottom: 18 }}>
        {filtered.length === 0 ? emptyState : filtered.map((job) => {
          const ready = job.state === 'ready';
          const reviewable = job.state === 'ready' || job.state === 'parked';
          const retryable = job.state === 'tailoring_failed';
          const m = STATUS_META[job.state] ?? STATUS_META.tailoring;
          return (
            <Card key={job.id} accent={ready} style={{ padding: 14 }}>
              <div>
                <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10, marginBottom: 10 }}>
                  {bulkMode && (
                    <input
                      aria-label={`Select ${job.title}`}
                      type="checkbox"
                      checked={selectedBulkIds.has(job.id)}
                      disabled={!isBulkEligible(job) || approvingIds.includes(job.id)}
                      onChange={() => toggleBulkSelection(job.id)}
                      style={{ marginTop: 3, accentColor: 'var(--accent)' }}
                    />
                  )}
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                      <span style={{ fontSize: 14.5, fontWeight: 700, color: 'var(--text)' }}>{job.title}</span>
                      {safeUrl(job.jobUrl) && (
                        <a
                          href={safeUrl(job.jobUrl) ?? undefined}
                          target="_blank"
                          rel="noopener noreferrer"
                          aria-label={`Open ${job.title} job posting`}
                        >
                          <HatchIcon name="externalLink" size={13} color="var(--text-muted)" />
                        </a>
                      )}
                    </div>
                    <div style={{ fontSize: 11.5, color: 'var(--text-muted)', marginTop: 3 }}>
                      {job.company} · {job.loc} · <span style={{ color: 'var(--text-dim)', fontWeight: 600 }}>{job.rate}</span>
                    </div>
                    {job.failureReason && <div style={{ fontSize: 11, color: 'var(--danger, #ef4444)', marginTop: 4 }}>{job.failureReason}</div>}
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 5 }}>
                    <ScorePill score={job.score} />
                    {job.ats != null && (
                      <Chip color="var(--success)" bg="var(--success-soft)" icon="check" style={{ fontSize: 10.5, padding: '2px 6px' }}>
                        CV ATS {job.ats}%
                      </Chip>
                    )}
                  </div>
                </div>
                <StageTrack stage={stageOf(job)} pct={Math.round(job.score * 100)} />
              </div>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: 12 }}>
                <span style={{ fontSize: 11.5, fontWeight: 600, color: m.color, display: 'inline-flex', alignItems: 'center', gap: 5 }}>
                  {m.dot && <Dot color={m.color} size={6} pulse={m.pulse} />}{m.label}
                </span>
                {ready || retryable
                  ? <Btn kind="success" size="sm" icon="check" disabled={approvingIds.includes(job.id)} onClick={() => onApprove?.(job.id, job.jobPostingId)}>{approvingIds.includes(job.id) ? 'Preparing…' : retryable ? 'Retry CV pack' : 'Generate CV pack'}</Btn>
                  : reviewable
                    ? <Btn kind="soft" size="sm" iconR="chevronR" onClick={() => onReview?.([job.id])}>Review</Btn>
                    : <span style={{ fontSize: 11.5, color: 'var(--text-muted)', fontWeight: 600 }}>
                        {job.state === 'tailoring' ? 'Tailor is preparing this pack' : 'CV pack ready'}
                      </span>
                }
              </div>
            </Card>
          );
        })}
      </div>}
    </div>
  );
}
