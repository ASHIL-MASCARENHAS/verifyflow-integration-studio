import React, { useEffect, useState } from "react";
import { RefreshCw, Search, ShieldAlert } from "lucide-react";
import { createVerifyFlowClient, ApiClientError } from "../api/client";
import { EmptyState, ErrorBanner, LoadingState } from "../components/EmptyState";
import { JsonViewer } from "../components/JsonViewer";
import { StatusBadge } from "../components/StatusBadge";
import type { AuditEvent, Verification } from "../types/api";

interface ExplorerPageProps {
  apiKey: string;
  initialVerificationId?: string | null;
}

export const ExplorerPage: React.FC<ExplorerPageProps> = ({
  apiKey,
  initialVerificationId,
}) => {
  const [items, setItems] = useState<Verification[]>([]);
  const [selected, setSelected] = useState<Verification | null>(null);
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [decisionFilter, setDecisionFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [eventsLoading, setEventsLoading] = useState(false);
  const [error, setError] = useState<{ message: string; remediation?: string } | null>(null);

  const client = createVerifyFlowClient(apiKey);

  const loadList = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await client.listVerifications({
        search: search || undefined,
        status: statusFilter || undefined,
        decision: decisionFilter || undefined,
      });
      setItems(res.items);
      if (initialVerificationId) {
        const match = res.items.find((v) => v.id === initialVerificationId);
        if (match) setSelected(match);
      } else if (res.items.length > 0 && !selected) {
        setSelected(res.items[0]);
      } else if (selected) {
        const refreshed = res.items.find((v) => v.id === selected.id);
        if (refreshed) setSelected(refreshed);
      }
    } catch (err) {
      if (err instanceof ApiClientError) {
        setError({ message: err.message, remediation: err.remediation });
      } else {
        setError({ message: "Failed to load verification requests." });
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadList();
  }, [apiKey, statusFilter, decisionFilter]);

  useEffect(() => {
    if (!selected) {
      setEvents([]);
      return;
    }
    let cancelled = false;
    setEventsLoading(true);
    client
      .getVerificationEvents(selected.id)
      .then((data) => {
        if (!cancelled) setEvents(data);
      })
      .catch(() => {
        if (!cancelled) setEvents([]);
      })
      .finally(() => {
        if (!cancelled) setEventsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selected?.id, apiKey]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    loadList();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">
            Verification Explorer
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Search synthetic verification requests, inspect simulated decisions,
            and trace end-to-end audit timelines.
          </p>
        </div>
        <button
          type="button"
          onClick={loadList}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 shadow-sm hover:bg-slate-50"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      {/* Filters */}
      <form
        onSubmit={handleSearchSubmit}
        className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-3.5 shadow-sm"
      >
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            aria-label="Search verifications"
            placeholder="Search by vrf_id, customer_reference, or idempotency key..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full rounded-lg border border-slate-200 py-1.5 pl-9 pr-3 text-sm focus:border-indigo-500 focus:outline-none"
          />
        </div>
        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
        >
          <option value="">All Statuses</option>
          <option value="accepted">Accepted</option>
          <option value="processing">Processing</option>
          <option value="completed">Completed</option>
        </select>
        <select
          aria-label="Filter by simulated decision"
          value={decisionFilter}
          onChange={(e) => setDecisionFilter(e.target.value)}
          className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
        >
          <option value="">All Decisions</option>
          <option value="approved">Approved (Simulated)</option>
          <option value="manual_review">Manual Review (Simulated)</option>
          <option value="rejected">Rejected (Simulated)</option>
        </select>
        <button
          type="submit"
          className="rounded-lg bg-slate-900 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
        >
          Apply
        </button>
      </form>

      {error ? (
        <ErrorBanner
          message={error.message}
          remediation={error.remediation}
          onRetry={loadList}
        />
      ) : null}

      {loading ? (
        <LoadingState message="Loading verification requests..." />
      ) : items.length === 0 ? (
        <EmptyState
          title="No matching verification requests"
          description="Try clearing your filters or submit a new synthetic request from the API Playground."
        />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Request Table */}
          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm lg:col-span-6">
            <div className="divide-y divide-slate-100">
              {items.map((item) => {
                const isSelected = selected?.id === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setSelected(item)}
                    className={`block w-full px-4 py-3.5 text-left transition ${
                      isSelected
                        ? "bg-indigo-50/70 ring-1 ring-inset ring-indigo-500/30"
                        : "hover:bg-slate-50"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-semibold text-slate-900">
                        {item.id}
                      </span>
                      <div className="flex items-center gap-1.5">
                        <StatusBadge value={item.status} />
                        {item.decision ? (
                          <StatusBadge value={item.decision} />
                        ) : null}
                      </div>
                    </div>
                    <div className="mt-1.5 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                      <span>
                        Ref:{" "}
                        <span className="font-mono text-slate-700">
                          {item.customer_reference}
                        </span>{" "}
                        · {item.document_type} ({item.country_code})
                      </span>
                      <span className="font-mono text-[11px]">
                        risk: {item.simulated_risk}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Detail Panel */}
          <div className="space-y-4 lg:col-span-6">
            {selected ? (
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-5">
                <div className="flex flex-wrap items-start justify-between gap-2 border-b border-slate-100 pb-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <h2 className="font-mono text-base font-semibold text-slate-900">
                        {selected.id}
                      </h2>
                      <StatusBadge value={selected.decision} />
                    </div>
                    <p className="mt-1 font-mono text-xs text-slate-500">
                      Idempotency: {selected.idempotency_key} · Correlation:{" "}
                      {selected.correlation_id}
                    </p>
                  </div>
                  <StatusBadge value={selected.simulated_risk} prefix="Risk" />
                </div>

                <div className="flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50/70 p-3 text-xs text-amber-900">
                  <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                  <div>
                    <p className="font-semibold">Simulated Decision Engine</p>
                    <p className="mt-0.5 text-amber-800">
                      {selected.decision_reason || selected.simulation_notice}
                    </p>
                  </div>
                </div>

                {selected.risk_signals.length > 0 ? (
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                      Simulated Risk Signals
                    </h3>
                    <div className="mt-2 space-y-1.5">
                      {selected.risk_signals.map((sig) => (
                        <div
                          key={sig.code}
                          className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
                        >
                          <span className="text-slate-700">{sig.label}</span>
                          <span className="font-mono text-[11px] text-slate-500">
                            {sig.code}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                ) : null}

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Event Timeline
                  </h3>
                  {eventsLoading ? (
                    <p className="mt-2 text-xs text-slate-500">
                      Loading audit events...
                    </p>
                  ) : events.length === 0 ? (
                    <p className="mt-2 text-xs text-slate-500">
                      No audit events recorded yet.
                    </p>
                  ) : (
                    <ol className="mt-2.5 space-y-2.5 border-l-2 border-slate-200 pl-4">
                      {events.map((evt) => (
                        <li key={evt.id} className="relative text-xs">
                          <span className="absolute -left-[21px] top-1 h-2.5 w-2.5 rounded-full border-2 border-white bg-indigo-500" />
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-mono font-medium text-slate-900">
                              {evt.event_type}
                            </span>
                            <span className="font-mono text-[11px] text-slate-400">
                              {new Date(evt.created_at).toLocaleTimeString()}
                            </span>
                          </div>
                          <p className="text-[11px] text-slate-500">
                            Actor: {evt.actor}
                          </p>
                        </li>
                      ))}
                    </ol>
                  )}
                </div>

                <div>
                  <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Verification Record Payload
                  </h3>
                  <JsonViewer
                    data={selected}
                    title={`GET /v1/verifications/${selected.id}`}
                  />
                </div>
              </div>
            ) : null}
          </div>
        </div>
      )}
    </div>
  );
};
