import fs from "node:fs";
import path from "node:path";
import { NextRequest } from "next/server";
import { afterEach, describe, expect, it, vi } from "vitest";

const DEFAULT_HOSTS = "localhost,127.0.0.1,[::1],backend,frontend";

async function loadProxy(
  hosts = DEFAULT_HOSTS,
  token = "boundary-token",
) {
  vi.resetModules();
  vi.stubEnv("HATCH_TRUSTED_HOSTS", hosts);
  vi.stubEnv("HATCH_AUTH_TOKEN", token);
  return await import("@/proxy");
}

function request(url: string, host?: string) {
  return new NextRequest(url, host ? { headers: { host } } : undefined);
}

afterEach(() => {
  vi.unstubAllEnvs();
  vi.resetModules();
});

describe("frontend local boundary middleware", () => {
  it("rejects an untrusted host before adding the bearer token", async () => {
    const { proxy } = await loadProxy();

    const response = proxy(
      request("http://evil.example:3000/api/jobs", "evil.example:3000"),
    );

    expect(response.status).toBe(400);
    await expect(response.json()).resolves.toEqual({
      error: { code: "untrusted_host" },
    });
    expect(response.headers.get("x-middleware-request-authorization")).toBeNull();
  });

  it.each([
    "http://localhost:3000/api/jobs",
    "http://127.0.0.1:3000/api/jobs",
    "http://[::1]:3000/api/jobs",
    "http://backend:3000/api/jobs",
    "http://frontend:3000/api/jobs",
  ])("accepts the default trusted host %s", async (url) => {
    const { proxy } = await loadProxy();

    const response = proxy(request(url));

    expect(response.status).toBe(200);
    expect(response.headers.get("x-middleware-request-authorization")).toBe(
      "Bearer boundary-token",
    );
  });

  it("rejects an untrusted host on a page request", async () => {
    const { proxy } = await loadProxy();

    const response = proxy(request("http://evil.example:3000/"));

    expect(response.status).toBe(400);
  });

  it("rejects a host header containing multiple values", async () => {
    const { proxy } = await loadProxy();

    const response = proxy(
      request("http://localhost:3000/api/jobs", "localhost,evil.example"),
    );

    expect(response.status).toBe(400);
  });

  it("accepts a configured extra host", async () => {
    const { proxy } = await loadProxy(
      "localhost,127.0.0.1,[::1],backend,frontend,proxy.example",
    );

    const response = proxy(
      request("http://proxy.example:8443/api/jobs", "proxy.example:8443"),
    );

    expect(response.status).toBe(200);
  });

  it("does not inject the bearer token into non-API pages", async () => {
    const { proxy } = await loadProxy();

    const response = proxy(request("http://localhost:3000/today"));

    expect(response.status).toBe(200);
    expect(response.headers.get("x-middleware-request-authorization")).toBeNull();
  });

  it("does not inject the bearer token into health checks", async () => {
    const { proxy } = await loadProxy();

    const response = proxy(request("http://localhost:3000/api/health"));

    expect(response.status).toBe(200);
    expect(response.headers.get("x-middleware-request-authorization")).toBeNull();
  });
});

describe("Next.js 16 proxy file convention", () => {
  it("exports proxy and no middleware", async () => {
    const proxyModule: Record<string, unknown> = await loadProxy();

    expect(typeof proxyModule.proxy).toBe("function");
    expect(proxyModule).not.toHaveProperty("middleware");
    expect(fs.existsSync(path.join(process.cwd(), "src", "proxy.ts"))).toBe(true);
    expect(fs.existsSync(path.join(process.cwd(), "src", "middleware.ts"))).toBe(false);
  });

  it("matcher still covers every path", async () => {
    const { config } = await loadProxy();

    expect(config).toEqual({ matcher: "/:path*" });
  });
});
