import { beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, getAppLockStatus } from "@/lib/api";

function errorResponse(body: string, status = 400): Response {
  return {
    ok: false,
    status,
    statusText: "Bad Request",
    text: async () => body,
  } as Response;
}

describe("apiFetch error details", () => {
  beforeEach(() => {
    vi.mocked(global.fetch).mockReset();
  });

  it("uses detail.message and detail.code from a structured detail", async () => {
    const body = {
      detail: {
        code: "password_not_configured",
        message: "Protect the workspace with a password before finalizing onboarding.",
      },
    };
    vi.mocked(global.fetch).mockResolvedValue(
      errorResponse(JSON.stringify(body), 409),
    );

    await expect(getAppLockStatus()).rejects.toMatchObject({
      name: "ApiError",
      message: body.detail.message,
      code: body.detail.code,
      data: body,
    });
  });

  it("keeps a string detail as the message", async () => {
    const body = { detail: "String detail message" };
    vi.mocked(global.fetch).mockResolvedValue(errorResponse(JSON.stringify(body)));

    await expect(getAppLockStatus()).rejects.toMatchObject({
      name: "ApiError",
      message: body.detail,
      code: null,
      data: body,
    });
  });

  it("keeps the top-level error shape", async () => {
    const body = { error: { code: "top_level_code", message: "Top-level error" } };
    vi.mocked(global.fetch).mockResolvedValue(errorResponse(JSON.stringify(body)));

    await expect(getAppLockStatus()).rejects.toMatchObject({
      name: "ApiError",
      message: body.error.message,
      code: body.error.code,
      data: body,
    });
  });

  it("keeps plain-text errors as-is", async () => {
    const body = "Plain text failure";
    vi.mocked(global.fetch).mockResolvedValue(errorResponse(body, 500));

    await expect(getAppLockStatus()).rejects.toMatchObject({
      name: "ApiError",
      message: body,
      code: null,
      data: body,
    });
  });
});
