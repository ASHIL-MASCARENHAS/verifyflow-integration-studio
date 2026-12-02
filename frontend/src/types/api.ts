export type DocumentType = "passport" | "drivers_license" | "national_id";
export type SimulatedRisk = "low" | "medium" | "high";
export type VerificationStatus = "accepted" | "processing" | "completed" | "failed";
export type SimulatedDecision = "approved" | "manual_review" | "rejected";
export type DeliveryStatus = "pending" | "delivered" | "retrying" | "dead_letter";

export interface RiskSignal {
  code: string;
  severity: "info" | "warning" | "critical";
  label: string;
}

export interface Verification {
  id: string;
  client_id: string;
  idempotency_key: string;
  customer_reference: string;
  document_type: DocumentType;
  country_code: string;
  webhook_url: string;
  simulated_risk: SimulatedRisk;
  synthetic_metadata: Record<string, string>;
  status: VerificationStatus;
  decision: SimulatedDecision | null;
  decision_reason: string | null;
  confidence_band: string | null;
  risk_signals: RiskSignal[];
  simulation_notice: string;
  correlation_id: string;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
}

export interface VerificationListResponse {
  items: Verification[];
  total: number;
  limit: number;
  offset: number;
}

export interface AuditEvent {
  id: string;
  entity_type: string;
  entity_id: string;
  event_type: string;
  actor: string;
  correlation_id: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface DeliveryAttempt {
  id: string;
  delivery_id: string;
  attempt_number: number;
  request_headers: Record<string, string>;
  response_status: number | null;
  response_body: string | null;
  latency_ms: number;
  error_classification: string;
  error_message: string | null;
  attempted_at: string;
}

export interface WebhookDelivery {
  id: string;
  verification_id: string;
  destination_url: string;
  event_type: string;
  payload: Record<string, unknown>;
  signature: string;
  signature_header: string;
  signature_timestamp: number;
  status: DeliveryStatus;
  attempt_count: number;
  max_attempts: number;
  next_retry_at: string | null;
  last_http_status: number | null;
  last_error_classification: string | null;
  last_error_message: string | null;
  remediation_hint: string | null;
  delivered_at: string | null;
  created_at: string;
  updated_at: string;
  attempts: DeliveryAttempt[];
}

export interface WebhookDeliveryListResponse {
  items: WebhookDelivery[];
  total: number;
  limit: number;
  offset: number;
}

export interface ManualRetryResponse {
  delivery: WebhookDelivery;
  message: string;
}

export interface VerifySignatureResponse {
  valid: boolean;
  reason: string;
  timestamp: number | null;
}

export interface OnboardingStep {
  key: string;
  title: string;
  description: string;
  completed: boolean;
}

export interface IncidentSummary {
  delivery_id: string;
  verification_id: string;
  destination_url: string;
  status: string;
  error_classification: string | null;
  error_message: string | null;
  remediation_hint: string | null;
  attempt_count: number;
  updated_at: string;
}

export interface IntegrationMetrics {
  simulation_banner: string;
  total_requests: number;
  completed_requests: number;
  processing_requests: number;
  completion_rate_pct: number;
  decisions: {
    approved: number;
    manual_review: number;
    rejected: number;
  };
  webhook_deliveries: number;
  webhook_success_rate_pct: number;
  avg_webhook_latency_ms: number;
  webhook_statuses: {
    delivered: number;
    retrying: number;
    dead_letter: number;
    pending: number;
  };
  onboarding_progress_pct: number;
  onboarding_steps: OnboardingStep[];
  recent_incidents: IncidentSummary[];
  integration_health: "healthy" | "degraded" | "action_required";
}

export interface CreateVerificationPayload {
  customer_reference: string;
  document_type: DocumentType;
  country_code: string;
  webhook_url: string;
  simulated_risk: SimulatedRisk;
  synthetic_metadata?: Record<string, string>;
}

export interface ReceiverModeState {
  mode: "healthy" | "server_error" | "bad_request" | "slow_timeout" | "flaky";
  remaining_failures: number;
  delay_seconds: number;
  received_count: number;
}

export interface ReceiverEvent {
  id: string;
  received_at: string;
  mode: string;
  response_status: number;
  outcome: string;
  signature_verified: boolean;
  signature_reason: string;
  headers: Record<string, string | null>;
  payload: Record<string, unknown>;
}
