import React, { useEffect, useState } from "react";
import { CheckSquare, Square } from "lucide-react";
import { JsonViewer } from "../components/JsonViewer";

const PYTHON_VERIFY_SNIPPET = `import hmac
import hashlib
import time

def verify_verifyflow_signature(secret: str, raw_body: bytes, header: str, tolerance: int = 300) -> bool:
    parts = dict(item.strip().split("=", 1) for item in header.split(",") if "=" in item)
    ts = int(parts["t"])
    provided_sig = parts["v1"]
    if abs(int(time.time()) - ts) > tolerance:
        raise ValueError("Webhook timestamp outside replay tolerance")
    signed_payload = f"{ts}.".encode("utf-8") + raw_body
    expected_sig = hmac.new(secret.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(provided_sig, expected_sig)`;

const NODE_VERIFY_SNIPPET = `import crypto from "node:crypto";

export function verifyVerifyFlowSignature(
  secret: string,
  rawBody: string,
  signatureHeader: string,
  toleranceSeconds = 300
): boolean {
  const parts = Object.fromEntries(
    signatureHeader.split(",").map((s) => s.trim().split("=", 2))
  );
  const ts = Number(parts.t);
  if (!ts || Math.abs(Math.floor(Date.now() / 1000) - ts) > toleranceSeconds) {
    throw new Error("Webhook timestamp outside replay tolerance");
  }
  const expected = crypto
    .createHmac("sha256", secret)
    .update(\`\${ts}.\${rawBody}\`, "utf8")
    .digest("hex");
  return crypto.timingSafeEqual(Buffer.from(parts.v1), Buffer.from(expected));
}`;

const CHECKLIST_ITEMS = [
  {
    id: "api_key_vault",
    label: "Store X-API-Key and WEBHOOK_SIGNING_SECRET in a secrets manager (never client-side bundles).",
  },
  {
    id: "idempotency_keys",
    label: "Generate a deterministic Idempotency-Key per onboarding step and handle 409 Conflict cleanly.",
  },
  {
    id: "hmac_verify",
    label: "Verify X-VerifyFlow-Signature using raw request bytes and enforce a 300s timestamp window.",
  },
  {
    id: "fast_ack",
    label: "Return HTTP 2xx within 5 seconds from your webhook handler and enqueue downstream work.",
  },
  {
    id: "synthetic_only",
    label: "Confirm sandbox payloads use synthetic customer_reference tokens and zero real PII.",
  },
];

const STORAGE_KEY = "verifyflow_sandbox_checklist_v1";

export const GuidePage: React.FC = () => {
  const [lang, setLang] = useState<"python" | "typescript">("python");
  const [checked, setChecked] = useState<Record<string, boolean>>(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      return saved ? JSON.parse(saved) : {};
    } catch {
      return {};
    }
  });

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(checked));
    } catch {
      // ignore storage errors
    }
  }, [checked]);

  const toggleItem = (id: string) => {
    setChecked((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const completedCount = CHECKLIST_ITEMS.filter((i) => checked[i.id]).length;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-slate-900">
          Customer Engineering Integration Guide
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          Reference implementation patterns for authentication, idempotency,
          HMAC-SHA256 webhook verification, and sandbox readiness.
        </p>
      </div>

      {/* Auth & Idempotency */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900">
            1. Authentication & Correlation
          </h2>
          <p className="mt-1.5 text-xs leading-relaxed text-slate-600">
            Every partner request requires an{" "}
            <code className="rounded bg-slate-100 px-1 py-0.5 font-mono">
              X-API-Key
            </code>{" "}
            header. Keys are compared in constant time against SHA-256 hashes
            in PostgreSQL. Pass an optional{" "}
            <code className="rounded bg-slate-100 px-1 py-0.5 font-mono">
              X-Correlation-ID
            </code>{" "}
            header to trace logs across your gateway and VerifyFlow.
          </p>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900">
            2. Idempotency & Safe Retries
          </h2>
          <p className="mt-1.5 text-xs leading-relaxed text-slate-600">
            Include{" "}
            <code className="rounded bg-slate-100 px-1 py-0.5 font-mono">
              Idempotency-Key
            </code>{" "}
            on{" "}
            <code className="rounded bg-slate-100 px-1 py-0.5 font-mono">
              POST /v1/verifications
            </code>
            . VerifyFlow hashes the canonical request body per client: identical
            retries replay the original{" "}
            <code className="rounded bg-slate-100 px-1 py-0.5 font-mono">
              202
            </code>{" "}
            response, while modified payloads return{" "}
            <code className="rounded bg-slate-100 px-1 py-0.5 font-mono">
              409 Conflict
            </code>
            .
          </p>
        </section>
      </div>

      {/* Webhook Signature Verification */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              3. Webhook Signature Verification (HMAC-SHA256)
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Header format:{" "}
              <code className="font-mono text-slate-800">
                X-VerifyFlow-Signature: t=&lt;unix_ts&gt;,v1=&lt;hmac_hex&gt;
              </code>{" "}
              signed over{" "}
              <code className="font-mono text-slate-800">
                {`"{ts}.{raw_body}"`}
              </code>
              .
            </p>
          </div>
          <div className="flex rounded-lg border border-slate-200 bg-slate-50 p-0.5">
            {(["python", "typescript"] as const).map((option) => (
              <button
                key={option}
                type="button"
                onClick={() => setLang(option)}
                className={`rounded-md px-3 py-1 text-xs font-medium capitalize transition ${
                  lang === option
                    ? "bg-white text-slate-900 shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                {option}
              </button>
            ))}
          </div>
        </div>

        <JsonViewer
          data={
            lang === "python" ? PYTHON_VERIFY_SNIPPET : NODE_VERIFY_SNIPPET
          }
          title={
            lang === "python"
              ? "verify_webhook.py"
              : "verifyWebhook.ts"
          }
          maxHeightClass="max-h-96"
        />
      </section>

      {/* Common Errors */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-sm font-semibold text-slate-900">
          4. Common Errors & Triage Playbook
        </h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500">
                <th className="pb-2 pr-4 font-medium">Status / Code</th>
                <th className="pb-2 pr-4 font-medium">Root Cause</th>
                <th className="pb-2 font-medium">Recommended Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-slate-700">
              <tr>
                <td className="py-2.5 pr-4 font-mono">401 INVALID_API_KEY</td>
                <td className="py-2.5 pr-4">
                  Missing or mismatched X-API-Key header
                </td>
                <td className="py-2.5">
                  Confirm sandbox key in sidebar or .env configuration
                </td>
              </tr>
              <tr>
                <td className="py-2.5 pr-4 font-mono">
                  409 IDEMPOTENCY_CONFLICT
                </td>
                <td className="py-2.5 pr-4">
                  Same Idempotency-Key reused with altered JSON body
                </td>
                <td className="py-2.5">
                  Mint a new Idempotency-Key for distinct verification attempts
                </td>
              </tr>
              <tr>
                <td className="py-2.5 pr-4 font-mono">
                  422 REQUEST_VALIDATION_FAILED
                </td>
                <td className="py-2.5 pr-4">
                  Invalid country/doc type or blocked PII pattern detected
                </td>
                <td className="py-2.5">
                  Use synthetic customer_reference tokens (e.g. SYNTH-CUST-1024)
                </td>
              </tr>
              <tr>
                <td className="py-2.5 pr-4 font-mono">
                  Webhook timeout / http_5xx
                </td>
                <td className="py-2.5 pr-4">
                  Partner receiver exceeded 5s timeout or returned 5xx
                </td>
                <td className="py-2.5">
                  Acknowledge with 200 OK immediately; use Manual Retry after
                  fix
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      {/* Sandbox Checklist */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-900">
            5. Sandbox Go-Live Readiness Checklist
          </h2>
          <span className="font-mono text-xs font-semibold text-indigo-600">
            {completedCount}/{CHECKLIST_ITEMS.length} verified
          </span>
        </div>
        <div className="mt-3 space-y-2">
          {CHECKLIST_ITEMS.map((item) => {
            const done = !!checked[item.id];
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => toggleItem(item.id)}
                className="flex w-full items-start gap-3 rounded-lg border border-slate-200 px-3.5 py-2.5 text-left text-xs transition hover:bg-slate-50"
              >
                {done ? (
                  <CheckSquare className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                ) : (
                  <Square className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
                )}
                <span
                  className={
                    done ? "text-slate-500 line-through" : "text-slate-800"
                  }
                >
                  {item.label}
                </span>
              </button>
            );
          })}
        </div>
      </section>
    </div>
  );
};
