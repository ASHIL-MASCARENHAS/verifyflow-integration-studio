import React from "react";
import {
  Activity,
  AlertOctagon,
  ArrowRight,
  CheckCircle2,
  Circle,
  Clock,
  RefreshCw,
  ShieldCheck,
  Webhook,
} from "lucide-react";
import { ErrorBanner, LoadingState } from "../components/EmptyState";
import { StatusBadge } from "../components/StatusBadge";
import type { NavTab } from "../components/Layout";
import type { IntegrationMetrics } from "../types/api";

interface OverviewPageProps {
  metrics: IntegrationMetrics | null;
  loading: boolean;
  error: { message: string; remediation?: string } | null;
  onRefresh: () => void;
  onNavigate: (tab: NavTab) => void;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({
  metrics,
  loading,
  error,
  onRefresh,
  onNavigate,
}) => {
  if (loading && !metrics) {
    return <LoadingState message="Loading integration health and metrics..." />;
  }

  if (error && !metrics) {
    return (
      <ErrorBanner
        title="Unable to load integration overview"
        message={error.message}
        remediation={error.remediation}
        onRetry={onRefresh}
      />
    );
  }

  if (!metrics) return null;

  const totalDecisions =
    metrics.decisions.approved +
    metrics.decisions.manual_review +
    metrics.decisions.rejected;

  const decisionRows = [
    {
      label: "Approved (Simulated)",
      count: metrics.decisions.approved,
      barColor: "bg-emerald-500",
    },
    {
      label: "Manual Review (Simulated)",
      count: metrics.decisions.manual_review,
      barColor: "bg-amber-500",
    },
    {
      label: "Rejected (Simulated)",
      count: metrics.decisions.rejected,
      barColor: "bg-rose-500",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">
            Integration Overview
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Monitor sandbox onboarding readiness, simulated decision outcomes,
            and outbound webhook reliability.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <StatusBadge value={metrics.integration_health} prefix="Health" />
          <button
            type="button"
            onClick={onRefresh}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 shadow-sm hover:bg-slate-50"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
          <button
            type="button"
            onClick={() => onNavigate("playground")}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white shadow-sm hover:bg-indigo-500"
          >
            Test in Playground
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Total Verifications</span>
            <Activity className="h-4 w-4 text-indigo-500" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="font-mono text-2xl font-semibold text-slate-900">
              {metrics.total_requests}
            </span>
            <span className="text-xs text-slate-500">
              ({metrics.processing_requests} active)
            </span>
          </div>
          <p className="mt-2 text-xs text-slate-500">
            Completion rate:{" "}
            <span className="font-mono font-medium text-slate-800">
              {metrics.completion_rate_pct}%
            </span>
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Webhook Success Rate</span>
            <Webhook className="h-4 w-4 text-emerald-500" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="font-mono text-2xl font-semibold text-slate-900">
              {metrics.webhook_success_rate_pct}%
            </span>
            <span className="text-xs text-slate-500">
              of {metrics.webhook_deliveries} deliveries
            </span>
          </div>
          <p className="mt-2 text-xs text-slate-500">
            Delivered:{" "}
            <span className="font-mono font-medium text-emerald-700">
              {metrics.webhook_statuses.delivered}
            </span>{" "}
            · Retrying:{" "}
            <span className="font-mono font-medium text-amber-700">
              {metrics.webhook_statuses.retrying}
            </span>
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Avg Webhook Latency</span>
            <Clock className="h-4 w-4 text-sky-500" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="font-mono text-2xl font-semibold text-slate-900">
              {metrics.avg_webhook_latency_ms}
            </span>
            <span className="text-xs text-slate-500">ms</span>
          </div>
          <p className="mt-2 text-xs text-slate-500">
            Across all recorded HTTPX attempts
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Dead-Letter Queue</span>
            <AlertOctagon
              className={`h-4 w-4 ${
                metrics.webhook_statuses.dead_letter > 0
                  ? "text-rose-500"
                  : "text-slate-400"
              }`}
            />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span
              className={`font-mono text-2xl font-semibold ${
                metrics.webhook_statuses.dead_letter > 0
                  ? "text-rose-600"
                  : "text-slate-900"
              }`}
            >
              {metrics.webhook_statuses.dead_letter}
            </span>
            <span className="text-xs text-slate-500">require triage</span>
          </div>
          <p className="mt-2 text-xs text-slate-500">
            {metrics.webhook_statuses.dead_letter > 0
              ? "Inspect failures in Webhook Deliveries"
              : "No permanently failed webhooks"}
          </p>
        </div>
      </div>

      {/* Onboarding + Decision Distribution */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-7">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">
                Customer Onboarding Progress
              </h2>
              <p className="text-xs text-slate-500">
                Live milestone tracking derived from sandbox integration events.
              </p>
            </div>
            <span className="font-mono text-sm font-semibold text-indigo-600">
              {metrics.onboarding_progress_pct}%
            </span>
          </div>
          <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-slate-100">
            <div
              className="h-full rounded-full bg-indigo-600 transition-all"
              style={{ width: `${metrics.onboarding_progress_pct}%` }}
            />
          </div>
          <ul className="mt-4 divide-y divide-slate-100">
            {metrics.onboarding_steps.map((step) => (
              <li key={step.key} className="flex items-start gap-3 py-2.5">
                {step.completed ? (
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
                ) : (
                  <Circle className="mt-0.5 h-4 w-4 shrink-0 text-slate-300" />
                )}
                <div>
                  <p className="text-xs font-medium text-slate-900">
                    {step.title}
                  </p>
                  <p className="text-xs text-slate-500">{step.description}</p>
                </div>
              </li>
            ))}
          </ul>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-5">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">
                Simulated Decision Distribution
              </h2>
              <p className="text-xs text-slate-500">
                Deterministic rules simulator — no ML/AI claims.
              </p>
            </div>
            <ShieldCheck className="h-4 w-4 text-slate-400" />
          </div>

          <div className="mt-5 space-y-4">
            {decisionRows.map((row) => {
              const pct = totalDecisions
                ? Math.round((row.count / totalDecisions) * 100)
                : 0;
              return (
                <div key={row.label}>
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium text-slate-700">
                      {row.label}
                    </span>
                    <span className="font-mono text-slate-600">
                      {row.count} ({pct}%)
                    </span>
                  </div>
                  <div className="mt-1.5 h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
                    <div
                      className={`h-full rounded-full ${row.barColor}`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>

          <div className="mt-6 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600">
            <span className="font-semibold text-slate-800">
              Delivery Pipeline:
            </span>{" "}
            {metrics.webhook_statuses.delivered} delivered ·{" "}
            {metrics.webhook_statuses.retrying} retrying ·{" "}
            {metrics.webhook_statuses.dead_letter} dead-letter ·{" "}
            {metrics.webhook_statuses.pending} pending
          </div>
        </section>
      </div>

      {/* Recent Incidents */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Recent Webhook Incidents & Action Queue
            </h2>
            <p className="text-xs text-slate-500">
              Deliveries currently in exponential backoff or dead-letter state.
            </p>
          </div>
          <button
            type="button"
            onClick={() => onNavigate("webhooks")}
            className="text-xs font-medium text-indigo-600 hover:text-indigo-500"
          >
            Open Webhook Deliveries →
          </button>
        </div>

        {metrics.recent_incidents.length === 0 ? (
          <div className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50/60 p-4 text-xs text-emerald-800">
            All webhook deliveries are healthy. Use the Webhook Deliveries view
            to simulate receiver outages and observe retry recovery.
          </div>
        ) : (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="pb-2 font-medium">Delivery / Verification</th>
                  <th className="pb-2 font-medium">Status</th>
                  <th className="pb-2 font-medium">Classification</th>
                  <th className="pb-2 font-medium">Attempts</th>
                  <th className="pb-2 font-medium">Remediation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {metrics.recent_incidents.map((inc) => (
                  <tr key={inc.delivery_id} className="align-top">
                    <td className="py-3 pr-4">
                      <div className="font-mono font-medium text-slate-900">
                        {inc.delivery_id}
                      </div>
                      <div className="font-mono text-[11px] text-slate-500">
                        {inc.verification_id}
                      </div>
                    </td>
                    <td className="py-3 pr-4">
                      <StatusBadge value={inc.status} />
                    </td>
                    <td className="py-3 pr-4 font-mono text-slate-700">
                      {inc.error_classification || "unknown"}
                    </td>
                    <td className="py-3 pr-4 font-mono text-slate-700">
                      {inc.attempt_count}
                    </td>
                    <td className="py-3 text-slate-600">
                      {inc.remediation_hint || inc.error_message}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
};
