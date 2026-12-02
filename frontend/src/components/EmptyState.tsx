import React from "react";
import { AlertTriangle, Inbox, Loader2, RefreshCw } from "lucide-react";

export const LoadingState: React.FC<{ message?: string }> = ({
  message = "Loading sandbox telemetry...",
}) => (
  <div
    role="status"
    className="flex flex-col items-center justify-center rounded-xl border border-slate-200 bg-white px-6 py-14 text-center"
  >
    <Loader2 className="h-7 w-7 animate-spin text-indigo-600" />
    <p className="mt-3 text-sm font-medium text-slate-600">{message}</p>
  </div>
);

export const EmptyState: React.FC<{
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ title, description, action }) => (
  <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center">
    <div className="flex h-11 w-11 items-center justify-center rounded-full bg-slate-100 text-slate-500">
      <Inbox className="h-5 w-5" />
    </div>
    <h3 className="mt-3 text-sm font-semibold text-slate-900">{title}</h3>
    <p className="mt-1 max-w-md text-xs text-slate-500">{description}</p>
    {action ? <div className="mt-4">{action}</div> : null}
  </div>
);

export const ErrorBanner: React.FC<{
  title?: string;
  message: string;
  remediation?: string;
  onRetry?: () => void;
}> = ({ title = "Request Failed", message, remediation, onRetry }) => (
  <div
    role="alert"
    className="rounded-xl border border-rose-200 bg-rose-50/80 p-4 text-rose-900"
  >
    <div className="flex items-start justify-between gap-4">
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
        <div>
          <h3 className="text-sm font-semibold">{title}</h3>
          <p className="mt-0.5 text-sm text-rose-800">{message}</p>
          {remediation ? (
            <p className="mt-1.5 text-xs text-rose-700">
              <span className="font-semibold">Remediation:</span> {remediation}
            </p>
          ) : null}
        </div>
      </div>
      {onRetry ? (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-rose-300 bg-white px-3 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-100"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Retry
        </button>
      ) : null}
    </div>
  </div>
);
