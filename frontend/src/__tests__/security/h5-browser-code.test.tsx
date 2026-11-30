import fs from "node:fs";
import path from "node:path";
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";
import { JobCard } from "@/components/JobCard";
import type { Job } from "@/lib/api";
import { safeUrl } from "@/lib/safeUrl";

const ROOT = process.cwd();
const SRC = path.join(ROOT, "src");

function sourceFiles(extension: string): string[] {
  return (fs.readdirSync(SRC, { recursive: true }) as string[])
    .filter((file) => file.endsWith(extension))
    .map((file) => path.join(SRC, file));
}

function makeJob(overrides: Partial<Job> = {}): Job {
  return {
    id: "job-1",
    title: "Delivery Lead",
    company: "Example Ltd",
    location: "London",
    rate_text: "£700/day",
    rate_min: 700,
    rate_max: 700,
    currency: "GBP",
    ir35_status: "outside",
    contract_length: "6 months",
    description: "Synthetic role",
    url: "https://example.test/job",
    source: "direct",
    posted_at: null,
    scraped_at: "2026-11-30T09:00:00Z",
    skills: ["Delivery"],
    is_active: true,
    sync_status: "current",
    created_at: "2026-11-30T09:00:00Z",
    updated_at: "2026-11-30T09:00:00Z",
    employment_type: "contract",
    working_pattern: "hybrid",
    match_score: 0.9,
    match_reasons: [],
    skill_match: null,
    experience_match: null,
    rate_match: null,
    location_match: null,
    ...overrides,
  } as Job;
}

afterEach(() => {
  vi.unstubAllEnvs();
  vi.resetModules();
});

describe("safeUrl", () => {
  it.each([
    "https://example.test/job",
    "http://example.test/job",
  ])("accepts %s", (value) => {
    expect(safeUrl(value)).toBe(value);
  });

  it.each([
    "javascript:alert(1)",
    "JAVASCRIPT:alert(1)",
    " javascript:alert(1)",
    "\tjavascript:alert(1)",
    "\njavascript:alert(1)",
    "data:text/html,<script>alert(1)</script>",
    "vbscript:msgbox(1)",
    "//evil.example/job",
    "file:///etc/passwd",
    "not a url",
    "",
  ])("rejects %s", (value) => {
    expect(safeUrl(value)).toBeNull();
  });

  it("renders a stored javascript URL as plain text, not a link", () => {
    render(<JobCard job={makeJob({ url: "javascript:alert(1)" })} />);

    expect(document.querySelector('a[href^="javascript:"]')).toBeNull();
    expect(screen.getByText("Delivery Lead")).toBeInTheDocument();
  });

  it("renders a stored https URL as a link", () => {
    render(<JobCard job={makeJob({ url: "https://example.test/job" })} />);

    expect(
      document.querySelector('a[href="https://example.test/job"]'),
    ).not.toBeNull();
  });
});

describe("external link safeUrl coverage", () => {
  const sites: Array<[string, string]> = [
    ["src/components/JobCard.tsx", "safeUrl(job.url)"],
    ["src/components/ApplicationDetail.tsx", "safeUrl(app?.job?.url)"],
    ["src/app/jobs/[id]/page.tsx", "safeUrl(job.url)"],
    ["src/components/hatch/screens/TrackerScreen.tsx", "safeUrl(application.job_url)"],
    ["src/components/hatch/screens/StreamScreen.tsx", "safeUrl(job.jobUrl)"],
    ["src/components/hatch/screens/TodayScreen.tsx", "safeUrl(job.jobUrl)"],
    ["src/components/hatch/ApplicationReadyCard.tsx", "safeUrl(pkg.job_url)"],
    ["src/components/AssistedApplyCard.tsx", "safeUrl(pkg?.job_url ?? application.job_url)"],
    ["src/components/coach/CompanyBrief.tsx", "safeUrl(research.website)"],
  ];
  const rawPatterns = [
    /href=\{application\.job_url\}/,
    /href=\{job\.jobUrl\}/,
    /href=\{job\.url\}/,
    /href=\{app\.job\.url\}/,
    /href=\{research\.website\}/,
    /window\.open\(job\.jobUrl/,
    /window\.open\(pkg\.job_url/,
    /window\.open\(pkg\?\.job_url/,
    /window\.open\(application\.job_url/,
  ];

  it("every named external link site routes through safeUrl", () => {
    for (const [file, required] of sites) {
      const source = fs.readFileSync(path.join(ROOT, file), "utf8");
      expect(source, file).toContain(required);
      for (const pattern of rawPatterns) {
        expect(source, `${file} matches ${pattern}`).not.toMatch(pattern);
      }
    }
  });
});

describe("external-link opener safety", () => {
  it("every target=_blank has noopener noreferrer", () => {
    const failures: string[] = [];
    for (const file of sourceFiles(".tsx")) {
      const content = fs.readFileSync(file, "utf8");
      let index = content.indexOf('target="_blank"');
      while (index !== -1) {
        const window = content.slice(Math.max(0, index - 240), index + 360);
        if (!window.includes('rel="noopener noreferrer"')) {
          failures.push(`${path.relative(ROOT, file)}:${index}`);
        }
        index = content.indexOf('target="_blank"', index + 1);
      }
    }
    expect(failures).toEqual([]);
  });

  it("every window.open passes noopener,noreferrer", () => {
    const failures: string[] = [];
    for (const file of sourceFiles(".tsx")) {
      const content = fs.readFileSync(file, "utf8");
      const matches = content.matchAll(/window\.open\(([\s\S]*?)\)/g);
      for (const match of matches) {
        const args = match[1];
        if (!args.includes("noopener") || !args.includes("noreferrer")) {
          failures.push(path.relative(ROOT, file));
        }
      }
    }
    expect(failures).toEqual([]);
  });
});

describe("MediaPipe asset boundary", () => {
  it("loads the model and WASM from the app, never a CDN", () => {
    const source = fs.readFileSync(
      path.join(SRC, "components/coach/FaceCapture.tsx"),
      "utf8",
    );

    expect(source).not.toMatch(/https?:\/\//);
    expect(source).not.toContain("cdn.jsdelivr.net");
    expect(source).toContain("/mediapipe/wasm");
    expect(source).toContain("/mediapipe/face_landmarker.task");
  });
});

describe("CSP middleware", () => {
  it("returns 404 for readme preview in production without the flag", async () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("HATCH_TRUSTED_HOSTS", "localhost,127.0.0.1,[::1],backend,frontend");
    vi.stubEnv("HATCH_AUTH_TOKEN", "");
    vi.stubEnv("HATCH_README_PREVIEW", "");
    const { middleware } = await import("@/middleware");

    const response = middleware(
      new NextRequest("http://localhost:3000/readme-preview/onboarding"),
    );

    expect(response.status).toBe(404);
  });

  it("enforces a nonce policy without inline scripts or the CDN", async () => {
    vi.stubEnv("HATCH_TRUSTED_HOSTS", "localhost,127.0.0.1,[::1],backend,frontend");
    vi.stubEnv("HATCH_AUTH_TOKEN", "");
    const { middleware } = await import("@/middleware");

    const response = middleware(new NextRequest("http://localhost:3000/today"));
    const csp = response.headers.get("content-security-policy") ?? "";
    const scriptSrc = csp
      .split(";")
      .map((part) => part.trim())
      .find((part) => part.startsWith("script-src")) ?? "";

    expect(response.headers.get("content-security-policy-report-only")).toBeNull();
    expect(scriptSrc).toContain("'nonce-");
    expect(scriptSrc).toContain("'wasm-unsafe-eval'");
    expect(scriptSrc).not.toContain("'unsafe-inline'");
    expect(csp).not.toContain("cdn.jsdelivr.net");
    expect(response.headers.get("x-middleware-request-x-nonce")).toBeTruthy();
  });
});

describe("readme preview gate", () => {
  it("is guarded by development or the explicit preview flag", () => {
    const source = fs.readFileSync(
      path.join(SRC, "app/readme-preview/[screen]/page.tsx"),
      "utf8",
    );

    expect(source).toContain("HATCH_README_PREVIEW");
    expect(source).toContain("NODE_ENV");
    expect(source).toContain("notFound");
  });
});
