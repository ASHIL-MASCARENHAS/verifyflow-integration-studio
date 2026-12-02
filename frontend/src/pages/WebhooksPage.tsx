import React, { useEffect, useState } from "react";
import {
  CheckCircle2,
  RefreshCw,
  RotateCw,
  ShieldCheck,
  Terminal,
  XCircle,
} from "lucide-react";
import {
  ApiClientError,
  createVerifyFlowClient,
  receiverClient,
} from "../api/client";
import { EmptyState, ErrorBanner, LoadingState } from "../components/EmptyState";
import { JsonViewer } from "../components/JsonViewer";
import { StatusBadge } from "../components/StatusBadge";
import type {
  ReceiverModeState,
  VerifySignatureResponse,
  WebhookDelivery,
} from "../types/api";

interface WebhooksPageProps {
  apiKey: string;
  onDeliveriesChanged?: () => void;
}

export const WebhooksPage: React.FC<WebhooksPageProps> = ({
  apiKey,
  onDeliveriesChanged,
}) => {
  const [deliveries, setDeliveries] = useState<WebhookDelivery[]>([]);
  const [selected, setSelected] = useState<WebhookDelivery | null>(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [retryingId, setRetryingId] = useState<string | null>(null);
  const [retryNotice, setRetryNotice] = useState<string | null>(null);
  const [sigCheck, setSigCheck] = useState<VerifySignatureResponse | null>(null);
  const [error, setError] = useState<{ message: string; remediation?: string } | null>(null);

  const [receiverMode, setReceiverMode] = useState<ReceiverModeState | null>(null);
  const [receiverOffline, setReceiverOffline] = useState(false);

  const client = createVerifyFlowClient(apiKey);

  const loadDeliveries = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await client.listDeliveries({
        status: statusFilter || undefined,
      });
      setDeliveries(res.items);
      if (selected) {
        const updated = res.items.find((d) => d.id === selected.id);
        setSelected(updated || res.items[0] || null);
      } else if (res.items.length > 0) {
        setSelected(res.items[0]);
      }
    } catch (err) {
      if (err instanceof ApiClientError) {
        setError({ message: err.message, remediation: err.remediation });
      } else {
        setError({ message: "Unable to load webhook deliveries." });
      }
    } finally {
      setLoading(false);
    }
  };

  const loadReceiverState = async () => {
    try {
      const mode = await receiverClient.getMode();
      setReceiverMode(mode);
      setReceiverOffline(false);
    } catch {
      setReceiverOffline(true);
    }
  };

  useEffect(() => {
    loadDeliveries();
    loadReceiverState();
  }, [apiKey, statusFilter]);

  const handleManualRetry = async (deliveryId: string) => {
    setRetryingId(deliveryId);
    setRetryNotice(null);
    setError(null);
    try {
      const res = await client.retryDelivery(deliveryId);
      setRetryNotice(res.message);
      setSelected(res.delivery);
      await loadDeliveries();
      await loadReceiverState();
      onDeliveriesChanged?.();
    } catch (err) {
      if (err instanceof ApiClientError) {
        setError({ message: err.message, remediation: err.remediation });
      } else {
        setError({ message: "Manual retry failed." });
      }
    } finally {
      setRetryingId(null);
    }
  };

  const handleVerifySignature = async (delivery: WebhookDelivery) => {
    try {
      const res = await client.verifySignature(
        delivery.payload,
        delivery.signature_header
      );
      setSigCheck(res);
    } catch {
      setSigCheck({
        valid: false,
        reason: "Signature verification API call failed.",
        timestamp: null,
      });
    }
  };

  const handleModeChange = async (mode: ReceiverModeState["mode"]) => {
    try {
      const updated = await receiverClient.setMode(mode, 2);
      setReceiverMode(updated);
      setReceiverOffline(false);
    } catch {
      setReceiverOffline(true);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">
            Webhook Deliveries
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Inspect signed HTTPX attempts, exponential-backoff schedules,
            dead-letter triage, and manual replays.
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            loadDeliveries();
            loadReceiverState();
          }}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 shadow-sm hover:bg-slate-50"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      {/* Local Demo Receiver Mode Strip */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Terminal className="h-4 w-4 text-indigo-600" />
            <div>
              <h2 className="text-xs font-semibold text-slate-900">
                Local Demo Webhook Receiver (port 8001)
              </h2>
              <p className="text-xs text-slate-500">
                {receiverOffline
                  ? "Receiver service offline locally — start webhook_receiver or Docker Compose to test live delivery failures."
                  : `Current mode: ${receiverMode?.mode} · Received events: ${receiverMode?.received_count}`}
              </p>
            </div>
          </div>

          {!receiverOffline && receiverMode ? (
            <div className="flex flex-wrap gap-1.5">
              {(
                [
                  { id: "healthy", label: "Healthy (200)" },
                  { id: "flaky", label: "Flaky (2x 502)" },
                  { id: "server_error", label: "503 Outage" },
                  { id: "bad_request", label: "400 Bad Sig/Req" },
                  { id: "slow_timeout", label: "Timeout (>5s)" },
                ] as const
              ).map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => handleModeChange(opt.id)}
                  className={`rounded-lg px-2.5 py-1 text-xs font-medium transition ${
                    receiverMode.mode === opt.id
                      ? "bg-slate-900 text-white"
                      : "border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          ) : null}
        </div>
      </div>

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center gap-2">
        {["", "delivered", "retrying", "dead_letter", "pending"].map((st) => (
          <button
            key={st || "all"}
            type="button"
            onClick={() => setStatusFilter(st)}
            className={`rounded-lg px-3 py-1.5 text-xs font-medium capitalize transition ${
              statusFilter === st
                ? "bg-indigo-600 text-white"
                : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
            }`}
          >
            {st ? st.replace(/_/g, " ") : "All Deliveries"}
          </button>
        ))}
      </div>

      {retryNotice ? (
        <div className="rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-xs font-medium text-indigo-900">
          {retryNotice}
        </div>
      ) : null}

      {error ? (
        <ErrorBanner
          message={error.message}
          remediation={error.remediation}
          onRetry={loadDeliveries}
        />
      ) : null}

      {loading ? (
        <LoadingState message="Loading webhook deliveries..." />
      ) : deliveries.length === 0 ? (
        <EmptyState
          title="No webhook deliveries found"
          description="Submit a synthetic verification request in the API Playground to observe signed webhook dispatch."
        />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Left queue */}
          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm lg:col-span-5">
            <div className="divide-y divide-slate-100">
              {deliveries.map((d) => {
                const isSelected = selected?.id === d.id;
                return (
                  <button
                    key={d.id}
                    type="button"
                    onClick={() => {
                      setSelected(d);
                      setSigCheck(null);
                    }}
                    className={`block w-full px-4 py-3.5 text-left transition ${
                      isSelected
                        ? "bg-indigo-50/70 ring-1 ring-inset ring-indigo-500/30"
                        : "hover:bg-slate-50"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-semibold text-slate-900">
                        {d.id}
                      </span>
                      <StatusBadge value={d.status} />
                    </div>
                    <p className="mt-1 truncate font-mono text-[11px] text-slate-500">
                      {d.destination_url}
                    </p>
                    <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-500">
                      <span>Verification: {d.verification_id}</span>
                      <span className="font-mono">
                        Attempts: {d.attempt_count}/{d.max_attempts}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Right detail */}
          <div className="space-y-4 lg:col-span-7">
            {selected ? (
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-5">
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <h2 className="font-mono text-base font-semibold text-slate-900">
                        {selected.id}
                      </h2>
                      <StatusBadge value={selected.status} />
                    </div>
                    <p className="mt-1 font-mono text-xs text-slate-500">
                      {selected.destination_url}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => handleVerifySignature(selected)}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      <ShieldCheck className="h-3.5 w-3.5 text-indigo-600" />
                      Verify Signature
                    </button>
                    <button
                      type="button"
                      disabled={retryingId === selected.id}
                      onClick={() => handleManualRetry(selected.id)}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-500 disabled:opacity-60"
                    >
                      <RotateCw
                        className={`h-3.5 w-3.5 ${
                          retryingId === selected.id ? "animate-spin" : ""
                        }`}
                      />
                      Manual Retry
                    </button>
                  </div>
                </div>

                {sigCheck ? (
                  <div
                    className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-xs ${
                      sigCheck.valid
                        ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                        : "border-rose-200 bg-rose-50 text-rose-800"
                    }`}
                  >
                    {sigCheck.valid ? (
                      <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                    ) : (
                      <XCircle className="h-4 w-4 text-rose-600" />
                    )}
                    <span>{sigCheck.reason}</span>
                  </div>
                ) : null}

                {selected.remediation_hint ? (
                  <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                    <span className="font-semibold">
                      Failure Classification ({selected.last_error_classification}
                      ):
                    </span>{" "}
                    {selected.remediation_hint}
                    {selected.next_retry_at ? (
                      <p className="mt-1 font-mono text-[11px] text-amber-800">
                        Next automatic retry scheduled:{" "}
                        {new Date(selected.next_retry_at).toLocaleString()}
                      </p>
                    ) : null}
                  </div>
                ) : null}

                {/* Signature Headers */}
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
                  <div className="font-semibold text-slate-700">
                    HMAC-SHA256 Signature Metadata
                  </div>
                  <div className="mt-1.5 space-y-1 font-mono text-[11px] text-slate-600 break-all">
                    <div>
                      <span className="text-slate-400">
                        X-VerifyFlow-Timestamp:
                      </span>{" "}
                      {selected.signature_timestamp}
                    </div>
                    <div>
                      <span className="text-slate-400">
                        X-VerifyFlow-Signature:
                      </span>{" "}
                      {selected.signature_header}
                    </div>
                  </div>
                </div>

                {/* Attempt Timeline */}
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Delivery Attempt Timeline ({selected.attempts.length})
                  </h3>
                  {selected.attempts.length === 0 ? (
                    <p className="mt-2 text-xs text-slate-500">
                      No attempts recorded yet.
                    </p>
                  ) : (
                    <div className="mt-2 space-y-2">
                      {selected.attempts.map((att) => (
                        <div
                          key={att.id}
                          className="rounded-lg border border-slate-200 p-3 text-xs"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-mono font-semibold text-slate-900">
                              Attempt #{att.attempt_number}
                            </span>
                            <div className="flex items-center gap-2 font-mono text-[11px]">
                              <span
                                className={
                                  att.response_status &&
                                  att.response_status < 300
                                    ? "text-emerald-700"
                                    : "text-rose-700"
                                }
                              >
                                HTTP {att.response_status ?? "N/A"}
                              </span>
                              <span className="text-slate-400">·</span>
                              <span className="text-slate-600">
                                {att.latency_ms} ms
                              </span>
                              <span className="text-slate-400">·</span>
                              <span className="text-slate-600">
                                {att.error_classification}
                              </span>
                            </div>
                          </div>
                          {att.error_message ? (
                            <p className="mt-1 text-rose-700">
                              {att.error_message}
                            </p>
                          ) : null}
                          {att.response_body ? (
                            <pre className="mt-1.5 overflow-x-auto rounded bg-slate-100 p-2 font-mono text-[11px] text-slate-700">
                              {att.response_body}
                            </pre>
                          ) : null}
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <JsonViewer
                  data={selected.payload}
                  title="Signed Event Payload"
                />
              </div>
            ) : null}
          </div>
        </div>
      )}
    </div>
  );
};
