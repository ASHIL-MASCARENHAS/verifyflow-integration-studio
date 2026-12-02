import React, { useState } from "react";
import {
  Activity,
  BookOpen,
  FlaskConical,
  KeyRound,
  Menu,
  SearchCode,
  ShieldAlert,
  Webhook,
  X,
} from "lucide-react";

export type NavTab =
  | "overview"
  | "explorer"
  | "webhooks"
  | "playground"
  | "guide";

interface LayoutProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  apiKey: string;
  onUpdateApiKey: (key: string) => void;
  deadLetterCount?: number;
  children: React.ReactNode;
}

const NAV_ITEMS: {
  id: NavTab;
  label: string;
  subtitle: string;
  icon: React.FC<{ className?: string }>;
}[] = [
  {
    id: "overview",
    label: "Overview",
    subtitle: "KPIs & onboarding",
    icon: Activity,
  },
  {
    id: "explorer",
    label: "Verification Explorer",
    subtitle: "Requests & timelines",
    icon: SearchCode,
  },
  {
    id: "webhooks",
    label: "Webhook Deliveries",
    subtitle: "Retries & signatures",
    icon: Webhook,
  },
  {
    id: "playground",
    label: "API Playground",
    subtitle: "Live sandbox tester",
    icon: FlaskConical,
  },
  {
    id: "guide",
    label: "Integration Guide",
    subtitle: "Runbook & checklist",
    icon: BookOpen,
  },
];

export const Layout: React.FC<LayoutProps> = ({
  activeTab,
  onSelectTab,
  apiKey,
  onUpdateApiKey,
  deadLetterCount = 0,
  children,
}) => {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [editingKey, setEditingKey] = useState(false);
  const [draftKey, setDraftKey] = useState(apiKey);

  const saveKey = (e: React.FormEvent) => {
    e.preventDefault();
    if (draftKey.trim()) {
      onUpdateApiKey(draftKey.trim());
    }
    setEditingKey(false);
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-slate-950 text-slate-200">
      <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-500 font-mono text-xs font-bold text-white">
              VF
            </span>
            <span className="text-sm font-semibold tracking-tight text-white">
              VerifyFlow Studio
            </span>
          </div>
          <p className="mt-1 font-mono text-[11px] text-slate-400">
            Integration Console v1.0
          </p>
        </div>
        <button
          type="button"
          aria-label="Close navigation"
          onClick={() => setMobileOpen(false)}
          className="rounded p-1 text-slate-400 hover:bg-slate-800 lg:hidden"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav aria-label="Primary navigation" className="flex-1 space-y-1 px-3 py-4">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = activeTab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                onSelectTab(item.id);
                setMobileOpen(false);
              }}
              className={`flex w-full items-center justify-between rounded-lg px-3 py-2.5 text-left transition ${
                active
                  ? "bg-indigo-600/20 text-white ring-1 ring-indigo-500/40"
                  : "text-slate-300 hover:bg-slate-900 hover:text-white"
              }`}
            >
              <div className="flex items-center gap-3">
                <Icon
                  className={`h-4 w-4 shrink-0 ${
                    active ? "text-indigo-400" : "text-slate-400"
                  }`}
                />
                <div>
                  <div className="text-sm font-medium leading-tight">
                    {item.label}
                  </div>
                  <div className="text-[11px] text-slate-400">
                    {item.subtitle}
                  </div>
                </div>
              </div>
              {item.id === "webhooks" && deadLetterCount > 0 ? (
                <span className="rounded-full bg-rose-500/20 px-2 py-0.5 font-mono text-[11px] font-semibold text-rose-300 ring-1 ring-rose-500/40">
                  {deadLetterCount}
                </span>
              ) : null}
            </button>
          );
        })}
      </nav>

      <div className="border-t border-slate-800 p-4">
        <div className="rounded-lg border border-slate-800 bg-slate-900/70 p-3">
          <div className="flex items-center justify-between">
            <span className="flex items-center gap-1.5 text-xs font-medium text-slate-300">
              <KeyRound className="h-3.5 w-3.5 text-indigo-400" />
              Sandbox API Key
            </span>
            <button
              type="button"
              onClick={() => {
                setDraftKey(apiKey);
                setEditingKey(!editingKey);
              }}
              className="text-[11px] font-medium text-indigo-400 hover:text-indigo-300"
            >
              {editingKey ? "Cancel" : "Change"}
            </button>
          </div>
          {editingKey ? (
            <form onSubmit={saveKey} className="mt-2 space-y-2">
              <input
                type="text"
                aria-label="Sandbox API Key"
                value={draftKey}
                onChange={(e) => setDraftKey(e.target.value)}
                className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1 font-mono text-xs text-slate-100 focus:border-indigo-500 focus:outline-none"
              />
              <button
                type="submit"
                className="w-full rounded bg-indigo-600 px-2 py-1 text-xs font-medium text-white hover:bg-indigo-500"
              >
                Apply Key
              </button>
            </form>
          ) : (
            <p className="mt-1.5 truncate font-mono text-xs text-slate-400">
              {apiKey.slice(0, 12)}••••••••
            </p>
          )}
        </div>
        <p className="mt-3 text-[11px] leading-relaxed text-slate-500">
          Portfolio integration simulator. Synthetic metadata only — never
          submit real government IDs or PII.
        </p>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      <aside className="hidden w-64 shrink-0 lg:block">{sidebarContent}</aside>

      {mobileOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/60"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 w-72 max-w-[85vw]">
            {sidebarContent}
          </aside>
        </div>
      ) : null}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
          <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 sm:px-6">
            <div className="flex items-center gap-3">
              <button
                type="button"
                aria-label="Open navigation"
                onClick={() => setMobileOpen(true)}
                className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden"
              >
                <Menu className="h-5 w-5" />
              </button>
              <div className="flex items-center gap-2 rounded-full border border-amber-300 bg-amber-50 px-3 py-1 text-xs font-medium text-amber-900">
                <ShieldAlert className="h-3.5 w-3.5 shrink-0 text-amber-600" />
                <span>
                  SANDBOX / SIMULATED ENGINE — Synthetic Demo Data Only
                </span>
              </div>
            </div>
            <div className="flex items-center gap-3 text-xs text-slate-500">
              <span className="hidden font-mono sm:inline">
                Client: FinNova Lending Sandbox
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-0.5 font-medium text-emerald-700 ring-1 ring-inset ring-emerald-600/20">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                API v1
              </span>
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6">
          {children}
        </main>
      </div>
    </div>
  );
};
