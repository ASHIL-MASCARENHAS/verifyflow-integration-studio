import React, { useMemo, useState } from "react";
import { Check, Copy, Play, RefreshCw, Sparkles } from "lucide-react";
import {
  ApiClientError,
  createVerifyFlowClient,
  DEFAULT_API_BASE_URL,
  DEFAULT_RECEIVER_URL,
} from "../api/client";
import { ErrorBanner } from "../components/EmptyState";
import { JsonViewer } from "../components/JsonViewer";
import { StatusBadge } from "../components/StatusBadge";
import type {
  CreateVerificationPayload,
  DocumentType,
  SimulatedRisk,
  Verification,
} from "../types/api";

interface PlaygroundPageProps {
  apiKey: string;
  onVerificationCreated: (verificationId: string) => void;
}

const randomIdemKey = () =>
  `idem-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`;

export const PlaygroundPage: React.FC<PlaygroundPageProps> = ({
  apiKey,
  onVerificationCreated,
}) => {
  const [customerRef, setCustomerRef] = useState("SYNTH-USER-2048");
  const [documentType, setDocumentType] = useState<DocumentType>("passport");
  const [countryCode, setCountryCode] = useState("IN");
  const [simulatedRisk, setSimulatedRisk] = useState<SimulatedRisk>("low");
  const [webhookUrl, setWebhookUrl] = useState(
    `${DEFAULT_RECEIVER_URL}/webhook`
  );
  const [idempotencyKey, setIdempotencyKey] = useState(randomIdemKey);

  const [submitting, setSubmitting] = useState(false);
  const [copiedCurl, setCopiedCurl] = useState(false);
  const [result, setResult] = useState<{
    verification: Verification;
    status: number;
    idempotentReplay: boolean;
    correlationId: string | null;
  } | null>(null);
  const [error, setError] = useState<{
    message: string;
    code?: string;
    remediation?: string;
    status?: number;
  } | null>(null);

  const payload: CreateVerificationPayload = {
    customer_reference: customerRef,
    document_type: documentType,
    country_code: countryCode.toUpperCase(),
    webhook_url: webhookUrl,
    simulated_risk: simulatedRisk,
    synthetic_metadata: { channel: "playground_ui", synthetic: "true" },
  };

  const curlCommand = useMemo(() => {
    const body = JSON.stringify(payload, null, 2);
    return `curl -i -X POST "${DEFAULT_API_BASE_URL}/v1/verifications" \\
  -H "Content-Type: application/json" \\
  -H "X-API-Key: ${apiKey}" \\
  -H "Idempotency-Key: ${idempotencyKey}" \\
  -d '${body}'`;
  }, [payload, apiKey, idempotencyKey]);

  const applyPreset = (
    preset: "low" | "medium" | "high" | "conflict_demo"
  ) => {
    if (preset === "conflict_demo") {
      // Keep the current idempotencyKey intentionally while changing risk to trigger 409!
      setSimulatedRisk((prev) => (prev === "low" ? "high" : "low"));
      return;
    }
    setIdempotencyKey(randomIdemKey());
    setSimulatedRisk(preset);
    setCustomerRef(
      preset === "low"
        ? "SYNTH-LOAN-8801"
        : preset === "medium"
        ? "SYNTH-LOAN-8802"
        : "SYNTH-LOAN-8803"
    );
    setDocumentType(
      preset === "low"
        ? "passport"
        : preset === "medium"
        ? "drivers_license"
        : "national_id"
    );
  };

  const handleCopyCurl = async () => {
    try {
      await navigator.clipboard.writeText(curlCommand);
      setCopiedCurl(true);
      setTimeout(() => setCopiedCurl(false), 1800);
    } catch {
      // ignore
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    const client = createVerifyFlowClient(apiKey);
    try {
      const res = await client.createVerification(payload, idempotencyKey);
      setResult(res);
    } catch (err) {
      setResult(null);
      if (err instanceof ApiClientError) {
        setError({
          message: err.message,
          code: err.code,
          remediation: err.remediation,
          status: err.status,
        });
      } else {
        setError({ message: "Failed to reach VerifyFlow API." });
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">
            API Playground
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Execute live synthetic verification requests, inspect idempotent
            replays, and test 409 payload-conflict guards.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => applyPreset("low")}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Preset: Low Risk
          </button>
          <button
            type="button"
            onClick={() => applyPreset("medium")}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Preset: Medium Risk
          </button>
          <button
            type="button"
            onClick={() => applyPreset("high")}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Preset: High Risk
          </button>
          <button
            type="button"
            onClick={() => applyPreset("conflict_demo")}
            className="rounded-lg border border-amber-300 bg-amber-50 px-2.5 py-1.5 text-xs font-medium text-amber-900 hover:bg-amber-100"
          >
            Mutate Payload (Test 409)
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Request Builder */}
        <form
          onSubmit={handleSubmit}
          className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-6"
        >
          <div className="rounded-lg border border-indigo-200 bg-indigo-50/70 p-3 text-xs text-indigo-950">
            <div className="flex items-center gap-1.5 font-semibold">
              <Sparkles className="h-3.5 w-3.5 text-indigo-600" />
              How Idempotency-Key Works
            </div>
            <p className="mt-1 text-indigo-900">
              Re-sending the exact same payload with the same{" "}
              <code className="font-mono font-semibold">Idempotency-Key</code>{" "}
              returns the original verification with{" "}
              <code className="font-mono">X-Idempotent-Replay: true</code>.
              Changing any field while reusing the key returns{" "}
              <code className="font-mono font-semibold">409 Conflict</code>.
            </p>
          </div>

          <div>
            <label
              htmlFor="idem-key"
              className="block text-xs font-medium text-slate-700"
            >
              Idempotency-Key Header
            </label>
            <div className="mt-1 flex gap-2">
              <input
                id="idem-key"
                type="text"
                required
                value={idempotencyKey}
                onChange={(e) => setIdempotencyKey(e.target.value)}
                className="flex-1 rounded-lg border border-slate-200 px-3 py-1.5 font-mono text-xs focus:border-indigo-500 focus:outline-none"
              />
              <button
                type="button"
                onClick={() => setIdempotencyKey(randomIdemKey())}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                New
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="customer-ref"
                className="block text-xs font-medium text-slate-700"
              >
                Customer Reference (Synthetic)
              </label>
              <input
                id="customer-ref"
                type="text"
                required
                value={customerRef}
                onChange={(e) => setCustomerRef(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-1.5 font-mono text-xs focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <div>
              <label
                htmlFor="country-code"
                className="block text-xs font-medium text-slate-700"
              >
                Country Code (ISO Alpha-2)
              </label>
              <input
                id="country-code"
                type="text"
                required
                maxLength={2}
                value={countryCode}
                onChange={(e) => setCountryCode(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-1.5 font-mono text-xs uppercase focus:border-indigo-500 focus:outline-none"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="doc-type"
                className="block text-xs font-medium text-slate-700"
              >
                Document Type
              </label>
              <select
                id="doc-type"
                value={documentType}
                onChange={(e) => setDocumentType(e.target.value as DocumentType)}
                className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-800"
              >
                <option value="passport">passport</option>
                <option value="drivers_license">drivers_license</option>
                <option value="national_id">national_id</option>
              </select>
            </div>
            <div>
              <label
                htmlFor="sim-risk"
                className="block text-xs font-medium text-slate-700"
              >
                Simulated Risk Path
              </label>
              <select
                id="sim-risk"
                value={simulatedRisk}
                onChange={(e) =>
                  setSimulatedRisk(e.target.value as SimulatedRisk)
                }
                className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-800"
              >
                <option value="low">low (→ approved)</option>
                <option value="medium">medium (→ manual_review)</option>
                <option value="high">high (→ rejected)</option>
              </select>
            </div>
          </div>

          <div>
            <label
              htmlFor="webhook-url"
              className="block text-xs font-medium text-slate-700"
            >
              Webhook Callback URL
            </label>
            <input
              id="webhook-url"
              type="url"
              required
              value={webhookUrl}
              onChange={(e) => setWebhookUrl(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-1.5 font-mono text-xs focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-indigo-500 disabled:opacity-60"
          >
            <Play className="h-4 w-4" />
            {submitting
              ? "Sending POST /v1/verifications..."
              : "Send Verification Request"}
          </button>
        </form>

        {/* cURL + Response */}
        <div className="space-y-4 lg:col-span-6">
          <div className="overflow-hidden rounded-xl border border-slate-200 bg-slate-950 text-slate-100">
            <div className="flex items-center justify-between border-b border-slate-800 bg-slate-900 px-4 py-2.5">
              <span className="font-mono text-xs font-medium text-slate-300">
                Copyable cURL Example
              </span>
              <button
                type="button"
                onClick={handleCopyCurl}
                className="inline-flex items-center gap-1.5 rounded border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs font-medium text-slate-200 hover:bg-slate-700"
              >
                {copiedCurl ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-emerald-400" />
                    Copied
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5" />
                    Copy cURL
                  </>
                )}
              </button>
            </div>
            <pre className="overflow-x-auto p-4 font-mono text-xs leading-relaxed text-slate-100">
              {curlCommand}
            </pre>
          </div>

          {error ? (
            <ErrorBanner
              title={`HTTP ${error.status ?? "Error"} (${error.code ?? "ERROR"})`}
              message={error.message}
              remediation={error.remediation}
            />
          ) : null}

          {result ? (
            <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="rounded bg-emerald-50 px-2 py-0.5 font-mono text-xs font-semibold text-emerald-700 ring-1 ring-emerald-600/20">
                    HTTP {result.status}
                  </span>
                  <StatusBadge
                    value={result.verification.status}
                    prefix="Status"
                  />
                  {result.idempotentReplay ? (
                    <span className="rounded bg-indigo-50 px-2 py-0.5 font-mono text-xs font-medium text-indigo-700 ring-1 ring-indigo-600/20">
                      X-Idempotent-Replay: true
                    </span>
                  ) : null}
                </div>
                <button
                  type="button"
                  onClick={() => onVerificationCreated(result.verification.id)}
                  className="text-xs font-medium text-indigo-600 hover:text-indigo-500"
                >
                  Inspect in Explorer →
                </button>
              </div>
              <JsonViewer
                data={result.verification}
                title={`Response · Correlation ${result.correlationId ?? result.verification.correlation_id}`}
              />
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
};
