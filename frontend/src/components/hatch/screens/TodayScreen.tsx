"use client";
import React from 'react';
import Link from 'next/link';
import { useClientValue } from '@/hooks/useClientValue';
import { AgentBadge } from '../AgentBadge';
import { Btn } from '../Btn';
import { Card } from '../Card';
import { Chip } from '../Chip';
import { Dot } from '../Dot';
import { HatchIcon } from '../HatchIcon';
import { ScorePill } from '../ScorePill';
import { UserAvatar } from '../UserAvatar';
import { AGENT_DEFS, PIPELINE } from '../agents';
import { TimeGreeting } from '@/components/TimeGreeting';
import { safeUrl } from '@/lib/safeUrl';
import type { ReadinessNextAction } from '@/lib/coachReadinessApi';

export interface HatchJob {
  id: string;
  jobPostingId?: string;  // JobPosting UUID — used for the approve API call
  title: string;
  company: string;
  loc: string;
  rate: string;
  score: number;
  ats?: number;
  dims?: { Skills: number; Experience: number; Rate: number; Location: number };
  state: 'ready' | 'ready_to_apply' | 'tailoring' | 'tailoring_failed' | 'parked' | 'applied' | 'rejected' | 'interview';
  jobUrl?: string;
  failureReason?: string;
  when?: string;
  source?: 'watched_company' | string;
}

interface FunnelCounts {
  scout: number;
  scorer: number;
  tailor: number;
  coach: number;
}

interface TransitCounts {
  scout_to_scorer: number;
  scorer_to_tailor: number;
  tailor_to_coach: number;
}

interface UpcomingInterview {
  scheduledAt: string;
  title: string;
  company: string;
  daysUntil: number;
}

interface TodayScreenProps {
  jobs: HatchJob[];
  watchedCompanyJobs?: HatchJob[];
  funnel: FunnelCounts;
  transit?: TransitCounts;
  profileName: string;
  followUpCount?: number;
  readinessActions?: ReadinessNextAction[];
  upcomingInterview?: UpcomingInterview | null;
  onReview?: (ids: string[]) => void;
  onMarkApplied?: (id: string) => void;
  onRevert?: (id: string) => void;
  onOpenPrep?: () => void;
  onOpenCvStudio?: () => void;
}

const OUTPUT_LABELS: Record<string, string> = {
  scout: 'Jobs stored',
  scorer: 'Jobs scored',
  tailor: 'CV packs ready',
  coach: 'Sessions ready',
};

const dateLabelStore = {
  subscribe: (onChange: () => void) => {
    const id = window.setInterval(onChange, 60_000);
    return () => window.clearInterval(id);
  },
  getSnapshot: () => new Date().toLocaleDateString('en-GB', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  }),
  getServerSnapshot: () => '',
};

function FunnelStep({ agent, count }: { agent: string; count: number }) {
  const a = AGENT_DEFS[agent as keyof typeof AGENT_DEFS];
  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 5, flex: 1 }}>
      <AgentBadge agent={agent as never} size={34} />
      <div style={{ fontFamily: 'var(--font-mono)', fontSize: 18, fontWeight: 700, color: 'var(--text)', lineHeight: 1 }}>{count}</div>
      <div style={{ fontSize: 10, fontWeight: 600, color: a.color }}>{a.name}</div>
      <div style={{ fontSize: 9.5, color: 'var(--text-muted)', textAlign: 'center' }}>{OUTPUT_LABELS[agent]}</div>
    </div>
  );
}

function FunnelArrow({ count }: { count: number }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 3, paddingBottom: 28, flexShrink: 0 }}>
      {count > 0 && (
        <span style={{ fontSize: 9.5, fontFamily: 'var(--font-mono)', color: 'var(--text-muted)', lineHeight: 1 }}>
          {count}
        </span>
      )}
      <HatchIcon name="arrowR" size={13} color="var(--text-dim)" strokeWidth={2} />
    </div>
  );
}

export function TodayScreen({ jobs, watchedCompanyJobs = [], funnel, transit, profileName, followUpCount = 2, readinessActions = [], upcomingInterview, onReview, onMarkApplied, onRevert, onOpenPrep, onOpenCvStudio }: TodayScreenProps) {
  const ready = jobs.filter((j) => j.state === 'ready');
  const readyToApply = jobs.filter((j) => j.state === 'ready_to_apply');
  const isFirstUse =
    jobs.length === 0 &&
    followUpCount === 0 &&
    !upcomingInterview &&
    funnel.scout === 0 &&
    funnel.scorer === 0 &&
    funnel.tailor === 0 &&
    funnel.coach === 0;
  const initials = profileName.split(' ').map((w) => w[0]).slice(0, 2).join('').toUpperCase();
  const todayLabel = useClientValue(dateLabelStore);

  return (
    <div>
      {/* Mobile header */}
      <div
        className="md:hidden flex items-start justify-between"
        style={{ padding: '8px 0 14px' }}
      >
        <div>
          <h1 style={{ margin: 0, fontSize: 26, fontWeight: 700, letterSpacing: '-0.03em', color: 'var(--text)' }}>Today</h1>
          <div style={{ fontSize: 12.5, color: 'var(--text-muted)', marginTop: 2 }}>Your next job-search actions</div>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <UserAvatar size={32} initials={initials} />
        </div>
      </div>

      {/* Mobile date subtitle */}
      <div className="md:hidden" style={{ fontSize: 12.5, color: 'var(--text-muted)', marginTop: -8, marginBottom: 10 }}>
        {todayLabel}
      </div>

      {/* Desktop greeting */}
      <div className="hidden md:block" style={{ marginBottom: 20 }}>
        <h1 style={{ margin: 0, fontSize: 28, fontWeight: 800, letterSpacing: '-0.03em', color: 'var(--text)' }}>
          <TimeGreeting name={profileName} />
        </h1>
        <div style={{ fontSize: 13.5, color: 'var(--text-muted)', marginTop: 4 }}>
          {todayLabel ? `${todayLabel} — ` : ''}here is what needs your attention
        </div>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        {/* One recommended action, before supporting telemetry. */}
        <Card accent={ready.length > 0} style={{ padding: 18 }}>
          <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--accent)', marginBottom: 6 }}>Recommended next action</div>
          <h2 style={{ margin: 0, fontSize: 20, lineHeight: 1.3, color: 'var(--text)' }}>
            {isFirstUse
              ? 'No actions yet'
              : ready.length > 0
              ? `${ready.length} role${ready.length === 1 ? ' is' : 's are'} ready to review`
              : readyToApply.length > 0
                ? `${readyToApply.length} application${readyToApply.length === 1 ? ' is' : 's are'} ready to finish`
                : followUpCount > 0
                  ? `${followUpCount} follow-up${followUpCount === 1 ? ' is' : 's are'} overdue`
                  : 'You are caught up for now'}
          </h2>
          <p style={{ margin: '6px 0 16px', fontSize: 14, lineHeight: 1.55, color: 'var(--text-dim)' }}>
            {isFirstUse
              ? 'Start by uploading your Master CV or running Job Scout.'
              : ready.length > 0
              ? 'Review the match evidence before deciding whether to generate a CV pack.'
              : readyToApply.length > 0
                ? 'Open the application, submit it on the employer site, then record the outcome here.'
                : followUpCount > 0
                  ? 'Review the application before deciding whether to contact the employer.'
                  : 'New work will appear here when a CV pack or follow-up needs your attention.'}
          </p>
          {ready.length > 0 && (
            <Btn kind="primary" iconR="arrowR" onClick={() => onReview?.(ready.map((j) => j.id))}>
              Review roles
            </Btn>
          )}
          {isFirstUse && (
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
              <Btn kind="primary" iconR="arrowR" onClick={onOpenCvStudio}>
                Open CV Studio
              </Btn>
              <Link
                href="/jobs"
                className="hatch-interactive"
                style={{ color: 'var(--accent)', fontSize: 13, fontWeight: 700, textDecoration: 'none' }}
              >
                Browse Jobs
              </Link>
            </div>
          )}
          {!isFirstUse && ready.length === 0 && readyToApply.length === 0 && followUpCount === 0 && (
            <Btn kind="primary" iconR="arrowR" onClick={onOpenCvStudio}>
              Open CV Studio
            </Btn>
          )}
        </Card>

        {readinessActions.length > 0 && (
          <Card style={{ padding: 16 }}>
            <h2 style={{ margin: 0, fontSize: 16, fontWeight: 700, color: 'var(--text)' }}>Coach</h2>
            <div style={{ marginTop: 8, display: 'flex', flexDirection: 'column', gap: 8 }}>
              {readinessActions.map((action) => (
                <Link
                  key={`${action.kind}-${action.round_id}`}
                  href={`/applications/${action.application_id}`}
                  className="hatch-interactive"
                  style={{ display: 'flex', justifyContent: 'space-between', gap: 12, color: 'var(--text)', textDecoration: 'none', fontSize: 14 }}
                >
                  <span>{action.action}</span>
                  <span style={{ color: 'var(--text-dim)', fontSize: 12 }}>{action.reason}</span>
                </Link>
              ))}
            </div>
          </Card>
        )}

        {watchedCompanyJobs.length > 0 && (
          <Card accent style={{ padding: 16 }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12, marginBottom: 12 }}>
              <div>
                <h2 style={{ margin: 0, fontSize: 16, fontWeight: 700, color: 'var(--text)' }}>New roles from watched companies</h2>
                <div style={{ marginTop: 2, fontSize: 12, color: 'var(--text-muted)' }}>Review roles Scout found from your explicit company list.</div>
              </div>
              <Link
                href="/tracker/watched-companies"
                className="hatch-interactive"
                style={{ color: 'var(--accent)', fontSize: 12.5, fontWeight: 700, textDecoration: 'none', whiteSpace: 'nowrap' }}
              >
                Open watched companies
              </Link>
            </div>
            <div style={{ display: 'grid', gap: 8 }}>
              {watchedCompanyJobs.slice(0, 5).map((job) => (
                <button
                  key={job.id}
                  className="hatch-interactive"
                  onClick={() => onReview?.([job.id])}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 10,
                    border: '1px solid var(--border)',
                    borderRadius: 10,
                    background: 'var(--surface-2)',
                    padding: '9px 10px',
                    textAlign: 'left',
                  }}
                  type="button"
                >
                  <ScorePill score={job.score} />
                  <span style={{ flex: 1, minWidth: 0 }}>
                    <span style={{ display: 'block', color: 'var(--text)', fontSize: 13, fontWeight: 700, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{job.title}</span>
                    <span style={{ display: 'block', color: 'var(--text-muted)', fontSize: 11.5 }}>{job.company} · Watched company</span>
                  </span>
                  <span style={{ color: 'var(--accent)', fontSize: 12, fontWeight: 700 }}>Review role</span>
                </button>
              ))}
            </div>
          </Card>
        )}

        {/* Ready work */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <h2 style={{ margin: 0, fontSize: 16, fontWeight: 700, color: 'var(--text)', whiteSpace: 'nowrap' }}>Ready for you</h2>
          <Chip color="var(--accent)" bg="var(--accent-soft)">{ready.length + (followUpCount > 0 ? 1 : 0)}</Chip>
        </div>

        {/* Approve card */}
        {ready.length > 0 ? (
          <Card accent style={{ padding: 15 }}>
            <div style={{ display: 'flex', gap: 11, marginBottom: 12 }}>
              <AgentBadge agent="tailor" size={34} ring />
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: 15, fontWeight: 700, color: 'var(--text)' }}>
                  {ready.length} role{ready.length !== 1 ? 's' : ''} ready for review
                </div>
                <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 1 }}>Match evidence is ready. Documents have not been generated yet.</div>
              </div>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6, marginBottom: 13 }}>
              {ready.map((job) => (
                <button
                  key={job.id}
                  onClick={() => onReview?.([job.id])}
                  className="hatch-interactive"
                  style={{
                    display: 'flex', alignItems: 'center', gap: 9,
                    padding: '7px 9px', borderRadius: 9,
                    background: 'var(--surface-2)', border: 'none',
                    cursor: 'pointer', textAlign: 'left',
                  }}
                >
                  <ScorePill score={job.score} />
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ fontSize: 12.5, fontWeight: 600, color: 'var(--text)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                      {job.title}
                    </div>
                    <div style={{ fontSize: 10.5, color: 'var(--text-muted)' }}>{job.company}</div>
                  </div>
                </button>
              ))}
            </div>
          </Card>
        ) : (
          <Card style={{ padding: 20, textAlign: 'center' }}>
            <div style={{ width: 38, height: 38, borderRadius: 999, margin: '0 auto 10px', display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'var(--success-soft)' }}>
              <HatchIcon name="checkCircle" size={20} color="var(--success)" />
            </div>
            <div style={{ fontSize: 14, fontWeight: 700, color: 'var(--text)' }}>No roles need review</div>
            <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 2 }}>New roles will appear here after Scorer finishes.</div>
          </Card>
        )}

        {/* Finish applying section */}
        {readyToApply.length > 0 && (
          <>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginTop: 4 }}>
              <span style={{ fontSize: 13, fontWeight: 700, color: 'var(--text)' }}>Finish applying</span>
              <Chip color="var(--warning)" bg="var(--warning-soft)">{readyToApply.length}</Chip>
            </div>
            {readyToApply.map((job) => (
              <Card key={job.id} style={{ padding: '12px 15px' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 11, marginBottom: 10 }}>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ fontSize: 14, fontWeight: 700, color: 'var(--text)' }}>{job.title}</div>
                    <div style={{ fontSize: 11.5, color: 'var(--text-muted)', marginTop: 1 }}>{job.company} · {job.loc}</div>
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
                <div style={{ display: 'flex', gap: 8 }}>
                  {job.jobUrl && (
                    <Btn
                      kind="soft"
                      size="sm"
                      iconR="arrowR"
                      disabled={!safeUrl(job.jobUrl)}
                      onClick={() => {
                        const url = safeUrl(job.jobUrl);
                        if (url) window.open(url, '_blank', 'noopener,noreferrer');
                      }}
                    >
                      Open application
                    </Btn>
                  )}
                  <Btn kind="success" size="sm" icon="check" onClick={() => onMarkApplied?.(job.id)}>
                    Mark as applied
                  </Btn>
                </div>
              </Card>
            ))}
          </>
        )}

        {/* Interview prep card — only shown when a real interview is scheduled */}
        {upcomingInterview && (
          <button
            type="button"
            className="hatch-interactive"
            onClick={onOpenPrep}
            style={{ width: '100%', padding: 0, border: 0, background: 'transparent', textAlign: 'left', cursor: 'pointer' }}
          >
            <Card style={{ padding: 15 }}>
              <div style={{ display: 'flex', gap: 11 }}>
                <AgentBadge agent="coach" size={34} />
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                    <span style={{ fontSize: 15, fontWeight: 700, color: 'var(--text)' }}>
                      Interview {new Date(upcomingInterview.scheduledAt).toLocaleDateString('en-GB', { weekday: 'long', hour: 'numeric', minute: '2-digit' })}
                    </span>
                    {upcomingInterview.daysUntil <= 7 && (
                      <Chip color="var(--warning)" bg="var(--warning-soft)">
                        {upcomingInterview.daysUntil === 0 ? 'today' : upcomingInterview.daysUntil === 1 ? 'tomorrow' : `in ${upcomingInterview.daysUntil} days`}
                      </Chip>
                    )}
                  </div>
                  {(upcomingInterview.title || upcomingInterview.company) && (
                    <div style={{ fontSize: 12, color: 'var(--text-dim)', marginTop: 3 }}>
                      {upcomingInterview.title}{upcomingInterview.company ? ` · ${upcomingInterview.company}` : ''}
                    </div>
                  )}
                  <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 1 }}>Coach prepared questions and STAR answers</div>
                  <div style={{ marginTop: 11, color: 'var(--accent)', fontSize: 13, fontWeight: 700 }}>Review interview prep →</div>
                </div>
              </div>
            </Card>
          </button>
        )}

        {/* Follow-ups */}
        {followUpCount > 0 && (
          <Card style={{ padding: '13px 15px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 11 }}>
              <div style={{ width: 34, height: 34, borderRadius: 10, flexShrink: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'var(--danger-soft)' }}>
                <HatchIcon name="clock" size={17} color="var(--danger)" />
              </div>
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: 14, fontWeight: 700, color: 'var(--text)' }}>{followUpCount} follow-up{followUpCount !== 1 ? 's' : ''} overdue</div>
                <div style={{ fontSize: 11.5, color: 'var(--text-muted)', marginTop: 1 }}>Sent 12 &amp; 14 days ago — no reply yet</div>
              </div>
              <Btn kind="soft" size="sm" icon="send">Nudge {followUpCount > 1 ? 'both' : 'them'}</Btn>
            </div>
          </Card>
        )}

        {/* Historical evidence follows decisions. */}
        <Card style={{ padding: 16 }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
              <Dot color="var(--text-muted)" size={8} />
              <h2 style={{ margin: 0, fontSize: 14, fontWeight: 700, color: 'var(--text)' }}>Agent progress</h2>
            </div>
            <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>All-time totals</span>
          </div>
          <p style={{ margin: 0, fontSize: 14, lineHeight: 1.55, color: 'var(--text-dim)' }}>
            <strong style={{ color: 'var(--text)' }}>{funnel.scout} roles</strong> are in your workspace.
            These totals show recorded progress, not live agent activity.
          </p>
          {(() => {
            const transitArr = [
              transit?.scout_to_scorer ?? 0,
              transit?.scorer_to_tailor ?? 0,
              transit?.tailor_to_coach ?? 0,
            ];
            return (
              <div style={{ display: 'flex', alignItems: 'center', marginTop: 16, padding: '4px 2px 0', overflowX: 'auto' }}>
                {PIPELINE.map((k, i) => (
                  <React.Fragment key={k}>
                    <FunnelStep agent={k} count={funnel[k as keyof FunnelCounts]} />
                    {i < PIPELINE.length - 1 && <FunnelArrow count={transitArr[i]} />}
                  </React.Fragment>
                ))}
              </div>
            );
          })()}
        </Card>
      </div>
    </div>
  );
}
