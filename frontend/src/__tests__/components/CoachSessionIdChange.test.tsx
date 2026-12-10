import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import SessionPage from "@/app/coach/session/[id]/page";

const route = vi.hoisted(() => ({ id: "session-1" }));

vi.mock("next/navigation", () => ({
  useParams: () => ({ id: route.id }),
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
}));

const api = vi.hoisted(() => ({
  getSession: vi.fn(),
}));

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return {
    ...actual,
    getSession: (...args: unknown[]) => api.getSession(...args),
  };
});

describe("Coach session route parameter changes", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    route.id = "session-1";
  });

  it("clears the previous session error when the id changes", async () => {
    api.getSession.mockRejectedValueOnce(new Error("backend unavailable"));

    const { rerender } = render(<SessionPage />);

    expect(await screen.findByText(/We could not load this interview/i)).toBeVisible();

    route.id = "session-2";
    api.getSession.mockReturnValue(new Promise(() => {}));
    rerender(<SessionPage />);

    await waitFor(() => {
      expect(screen.queryByText(/We could not load this interview/i)).not.toBeInTheDocument();
    });
    expect(screen.getByLabelText("Loading interview")).toBeVisible();
  });
});
