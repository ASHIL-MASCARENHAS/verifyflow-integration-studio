import React, { useCallback, useEffect, useState } from "react";
import {
  ApiClientError,
  createVerifyFlowClient,
  DEFAULT_SANDBOX_API_KEY,
} from "./api/client";
import { Layout, type NavTab } from "./components/Layout";
import { ExplorerPage } from "./pages/ExplorerPage";
import { GuidePage } from "./pages/GuidePage";
import { OverviewPage } from "./pages/OverviewPage";
import { PlaygroundPage } from "./pages/PlaygroundPage";
import { WebhooksPage } from "./pages/WebhooksPage";
import type { IntegrationMetrics } from "./types/api";

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<NavTab>("overview");
  const [apiKey, setApiKey] = useState(DEFAULT_SANDBOX_API_KEY);
  const [metrics, setMetrics] = useState<IntegrationMetrics | null>(null);
  const [loadingMetrics, setLoadingMetrics] = useState(true);
  const [metricsError, setMetricsError] = useState<{
    message: string;
    remediation?: string;
  } | null>(null);
  const [selectedVerificationId, setSelectedVerificationId] = useState<
    string | null
  >(null);

  const loadMetrics = useCallback(async () => {
    setLoadingMetrics(true);
    setMetricsError(null);
    const client = createVerifyFlowClient(apiKey);
    try {
      const data = await client.getMetrics();
      setMetrics(data);
    } catch (err) {
      if (err instanceof ApiClientError) {
        setMetricsError({
          message: err.message,
          remediation: err.remediation,
        });
      } else {
        setMetricsError({
          message:
            "Unable to connect to VerifyFlow API. Ensure the backend is running on port 8000.",
        });
      }
    } finally {
      setLoadingMetrics(false);
    }
  }, [apiKey]);

  useEffect(() => {
    loadMetrics();
  }, [loadMetrics]);

  return (
    <Layout
      activeTab={activeTab}
      onSelectTab={(tab) => {
        setActiveTab(tab);
        if (tab === "overview") {
          loadMetrics();
        }
      }}
      apiKey={apiKey}
      onUpdateApiKey={setApiKey}
      deadLetterCount={metrics?.webhook_statuses.dead_letter ?? 0}
    >
      {activeTab === "overview" ? (
        <OverviewPage
          metrics={metrics}
          loading={loadingMetrics}
          error={metricsError}
          onRefresh={loadMetrics}
          onNavigate={setActiveTab}
        />
      ) : null}

      {activeTab === "explorer" ? (
        <ExplorerPage
          apiKey={apiKey}
          initialVerificationId={selectedVerificationId}
        />
      ) : null}

      {activeTab === "webhooks" ? (
        <WebhooksPage apiKey={apiKey} onDeliveriesChanged={loadMetrics} />
      ) : null}

      {activeTab === "playground" ? (
        <PlaygroundPage
          apiKey={apiKey}
          onVerificationCreated={(id) => {
            setSelectedVerificationId(id);
            setActiveTab("explorer");
          }}
        />
      ) : null}

      {activeTab === "guide" ? <GuidePage /> : null}
    </Layout>
  );
};

export default App;
