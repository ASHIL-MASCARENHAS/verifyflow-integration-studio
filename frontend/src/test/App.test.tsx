import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import App from "../App";

const MOCK_METRICS = {
  simulation_banner: "SANDBOX / SIMULATED DATA",
  total_requests: 6,
  completed_requests: 6,
  processing_requests: 0,
  completion_rate_pct: 100.0,
  decisions: { approved: 3, manual_review: 2, rejected: 1 },
  webhook_deliveries: 6,
  webhook_success_rate_pct: 66.7,
  avg_webhook_latency_ms: 912.0,
  webhook_statuses: { delivered: 4, retrying: 1, dead_letter: 1, pending: 0 },
  onboarding_progress_pct: 100,
  onboarding_steps: [
    {
      key: "sandbox_auth",
      title: "Authenticate Sandbox Client",
      description: "API key provisioned.",
      completed: true,
    },
  ],
  recent_incidents: [],
  integration_health: "action_required",
};

describe("VerifyFlow Integration Console smoke tests", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/v1/integration/metrics")) {
          return new Response(JSON.stringify(MOCK_METRICS), { status: 200 });
        }
        if (url.includes("/v1/verifications")) {
          return new Response(
            JSON.stringify({ items: [], total: 0, limit: 50, offset: 0 }),
            { status: 200 }
          );
        }
        if (url.includes("/v1/webhook-deliveries")) {
          return new Response(
            JSON.stringify({ items: [], total: 0, limit: 50, offset: 0 }),
            { status: 200 }
          );
        }
        if (url.includes("/mode")) {
          return new Response(
            JSON.stringify({
              mode: "healthy",
              remaining_failures: 0,
              delay_seconds: 6.5,
              received_count: 0,
            }),
            { status: 200 }
          );
        }
        return new Response("{}", { status: 200 });
      })
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders sandbox banner and overview KPIs", async () => {
    render(<App />);
    expect(
      screen.getByText(/SANDBOX \/ SIMULATED ENGINE/i)
    ).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText("Integration Overview")).toBeInTheDocument();
      expect(screen.getByText("66.7%")).toBeInTheDocument();
    });
  });

  it("navigates across Playground and Integration Guide tabs", async () => {
    render(<App />);

    fireEvent.click(screen.getByRole("button", { name: /API Playground/i }));
    expect(
      screen.getByText(/How Idempotency-Key Works/i)
    ).toBeInTheDocument();
    expect(screen.getByText(/Copyable cURL Example/i)).toBeInTheDocument();

    fireEvent.click(
      screen.getByRole("button", { name: /Integration Guide/i })
    );
    expect(
      screen.getByText(/Customer Engineering Integration Guide/i)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Webhook Signature Verification/i)
    ).toBeInTheDocument();
  });
});
