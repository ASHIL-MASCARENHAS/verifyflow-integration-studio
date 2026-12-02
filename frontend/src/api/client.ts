import type {
  AuditEvent,
  CreateVerificationPayload,
  IntegrationMetrics,
  ManualRetryResponse,
  ReceiverEvent,
  ReceiverModeState,
  Verification,
  VerificationListResponse,
  VerifySignatureResponse,
  WebhookDelivery,
  WebhookDeliveryListResponse,
} from "../types/api";

export const DEFAULT_API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
export const DEFAULT_RECEIVER_URL =
  import.meta.env.VITE_RECEIVER_URL || "http://localhost:8001";
export const DEFAULT_SANDBOX_API_KEY = "demo_partner_key_change_me";

export class ApiClientError extends Error {
  status: number;
  code: string;
  remediation?: string;
  correlationId?: string;
  details?: unknown;

  constructor(
    message: string,
    status: number,
    code = "API_ERROR",
    remediation?: string,
    correlationId?: string,
    details?: unknown
  ) {
    super(message);
    this.status = status;
    this.code = code;
    this.remediation = remediation;
    this.correlationId = correlationId;
    this.details = details;
  }
}

async function requestJson<T>(
  url: string,
  options: RequestInit = {}
): Promise<{ data: T; status: number; headers: Headers }> {
  const response = await fetch(url, options);
  const text = await response.text();
  let parsed: unknown = null;
  try {
    parsed = text ? JSON.parse(text) : null;
  } catch {
    parsed = text;
  }

  if (!response.ok) {
    const errObj =
      parsed && typeof parsed === "object" && "error" in parsed
        ? (parsed as { error: Record<string, unknown> }).error
        : null;
    throw new ApiClientError(
      (errObj?.message as string) || `Request failed with HTTP ${response.status}`,
      response.status,
      (errObj?.code as string) || "HTTP_ERROR",
      errObj?.remediation as string | undefined,
      errObj?.correlation_id as string | undefined,
      errObj?.details
    );
  }

  return { data: parsed as T, status: response.status, headers: response.headers };
}

export function createVerifyFlowClient(apiKey: string, baseUrl = DEFAULT_API_BASE_URL) {
  const authHeaders = () => ({
    "X-API-Key": apiKey,
    "Content-Type": "application/json",
  });

  return {
    getMetrics: async (): Promise<IntegrationMetrics> => {
      const { data } = await requestJson<IntegrationMetrics>(
        `${baseUrl}/v1/integration/metrics`,
        { headers: authHeaders() }
      );
      return data;
    },

    listVerifications: async (params: {
      search?: string;
      status?: string;
      decision?: string;
      simulated_risk?: string;
    } = {}): Promise<VerificationListResponse> => {
      const qs = new URLSearchParams();
      if (params.search) qs.set("search", params.search);
      if (params.status) qs.set("status", params.status);
      if (params.decision) qs.set("decision", params.decision);
      if (params.simulated_risk) qs.set("simulated_risk", params.simulated_risk);
      const query = qs.toString() ? `?${qs.toString()}` : "";
      const { data } = await requestJson<VerificationListResponse>(
        `${baseUrl}/v1/verifications${query}`,
        { headers: authHeaders() }
      );
      return data;
    },

    getVerification: async (id: string): Promise<Verification> => {
      const { data } = await requestJson<Verification>(
        `${baseUrl}/v1/verifications/${encodeURIComponent(id)}`,
        { headers: authHeaders() }
      );
      return data;
    },

    getVerificationEvents: async (id: string): Promise<AuditEvent[]> => {
      const { data } = await requestJson<AuditEvent[]>(
        `${baseUrl}/v1/verifications/${encodeURIComponent(id)}/events`,
        { headers: authHeaders() }
      );
      return data;
    },

    createVerification: async (
      payload: CreateVerificationPayload,
      idempotencyKey: string
    ): Promise<{
      verification: Verification;
      status: number;
      idempotentReplay: boolean;
      correlationId: string | null;
    }> => {
      const { data, status, headers } = await requestJson<Verification>(
        `${baseUrl}/v1/verifications`,
        {
          method: "POST",
          headers: {
            ...authHeaders(),
            "Idempotency-Key": idempotencyKey,
          },
          body: JSON.stringify(payload),
        }
      );
      return {
        verification: data,
        status,
        idempotentReplay: headers.get("x-idempotent-replay") === "true",
        correlationId: headers.get("x-correlation-id"),
      };
    },

    listDeliveries: async (params: {
      status?: string;
      verification_id?: string;
    } = {}): Promise<WebhookDeliveryListResponse> => {
      const qs = new URLSearchParams();
      if (params.status) qs.set("status", params.status);
      if (params.verification_id) qs.set("verification_id", params.verification_id);
      const query = qs.toString() ? `?${qs.toString()}` : "";
      const { data } = await requestJson<WebhookDeliveryListResponse>(
        `${baseUrl}/v1/webhook-deliveries${query}`,
        { headers: authHeaders() }
      );
      return data;
    },

    getDelivery: async (id: string): Promise<WebhookDelivery> => {
      const { data } = await requestJson<WebhookDelivery>(
        `${baseUrl}/v1/webhook-deliveries/${encodeURIComponent(id)}`,
        { headers: authHeaders() }
      );
      return data;
    },

    retryDelivery: async (id: string): Promise<ManualRetryResponse> => {
      const { data } = await requestJson<ManualRetryResponse>(
        `${baseUrl}/v1/webhook-deliveries/${encodeURIComponent(id)}/retry`,
        {
          method: "POST",
          headers: authHeaders(),
        }
      );
      return data;
    },

    verifySignature: async (
      payload: Record<string, unknown>,
      signatureHeader: string
    ): Promise<VerifySignatureResponse> => {
      const { data } = await requestJson<VerifySignatureResponse>(
        `${baseUrl}/v1/webhooks/verify-signature`,
        {
          method: "POST",
          headers: authHeaders(),
          body: JSON.stringify({
            payload,
            signature_header: signatureHeader,
          }),
        }
      );
      return data;
    },
  };
}

export const receiverClient = {
  getMode: async (baseUrl = DEFAULT_RECEIVER_URL): Promise<ReceiverModeState> => {
    const { data } = await requestJson<ReceiverModeState>(`${baseUrl}/mode`);
    return data;
  },
  setMode: async (
    mode: ReceiverModeState["mode"],
    failNextN = 2,
    baseUrl = DEFAULT_RECEIVER_URL
  ): Promise<ReceiverModeState> => {
    const { data } = await requestJson<ReceiverModeState>(`${baseUrl}/mode`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode, fail_next_n: failNextN }),
    });
    return data;
  },
  getEvents: async (baseUrl = DEFAULT_RECEIVER_URL): Promise<ReceiverEvent[]> => {
    const { data } = await requestJson<ReceiverEvent[]>(`${baseUrl}/events`);
    return data;
  },
};
