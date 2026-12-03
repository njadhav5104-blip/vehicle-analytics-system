import { useCallback, useEffect, useState } from "react";
import {
  createStream,
  extractErrorMessage,
  fetchAnalyticsSummary,
  fetchHealth,
  fetchStreams,
  fetchStreamStatus,
  fetchVehicles,
  startStream,
  stopStream,
  switchStream,
  syncSampleStreams,
  uploadVideoStream,
} from "./api/client";
import { AnalyticsCharts } from "./components/AnalyticsCharts";
import { RadarIcon, RefreshIcon } from "./components/Icons";
import { KpiCards } from "./components/KpiCards";
import { RecentDetectionsTable } from "./components/RecentDetectionsTable";
import { StreamPanel } from "./components/StreamPanel";
import { useAnalyticsSocket } from "./hooks/useAnalyticsSocket";
import type {
  AnalyticsSummary,
  HealthResponse,
  StreamConfig,
  StreamConnectionStatus,
  VehicleEvent,
  WsMessage,
} from "./types/analytics";

export function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [streams, setStreams] = useState<StreamConfig[]>([]);
  const [selectedStreamId, setSelectedStreamId] = useState<string>("");
  const [streamStatus, setStreamStatus] = useState<StreamConnectionStatus | null>(null);
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [events, setEvents] = useState<VehicleEvent[]>([]);

  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [directionFilter, setDirectionFilter] = useState("");
  const [scopeToStream, setScopeToStream] = useState(false);

  const [busyAction, setBusyAction] = useState(false);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);

  const activeStreamFilter = scopeToStream && selectedStreamId ? selectedStreamId : undefined;

  const refreshAnalytics = useCallback(async () => {
    try {
      const [summaryRes, vehiclesRes] = await Promise.all([
        fetchAnalyticsSummary({
          stream_id: activeStreamFilter,
          start_date: startDate || undefined,
          end_date: endDate || undefined,
        }),
        fetchVehicles({
          stream_id: activeStreamFilter,
          vehicle_type: typeFilter || undefined,
          direction: directionFilter || undefined,
          start_date: startDate || undefined,
          end_date: endDate || undefined,
          limit: 40,
        }),
      ]);
      setSummary(summaryRes);
      setEvents(vehiclesRes.items);
    } catch (err) {
      setErrorBanner(extractErrorMessage(err));
    }
  }, [activeStreamFilter, startDate, endDate, typeFilter, directionFilter]);

  const refreshCore = useCallback(async () => {
    try {
      const [healthRes, streamsRes] = await Promise.all([fetchHealth(), fetchStreams()]);
      setHealth(healthRes);
      setStreams(streamsRes);
      setSelectedStreamId((prev) => {
        if (prev && streamsRes.some((s) => s.id === prev)) return prev;
        return streamsRes[0]?.id ?? "";
      });
      setErrorBanner(null);
    } catch (err) {
      setErrorBanner(extractErrorMessage(err));
    }
  }, []);

  useEffect(() => {
    void refreshCore();
  }, [refreshCore]);

  useEffect(() => {
    void refreshAnalytics();
  }, [refreshAnalytics]);

  useEffect(() => {
    if (!selectedStreamId) {
      setStreamStatus(null);
      return;
    }
    let cancelled = false;
    const poll = async () => {
      try {
        const status = await fetchStreamStatus(selectedStreamId);
        if (!cancelled) setStreamStatus(status);
      } catch {
        // Ignore transient polling errors
      }
    };
    void poll();
    const timer = window.setInterval(poll, 4000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [selectedStreamId]);

  const handleWsMessage = useCallback(
    (msg: WsMessage) => {
      if (msg.type === "snapshot") {
        if (!activeStreamFilter && !startDate && !endDate) {
          setSummary(msg.summary);
        }
        return;
      }
      if (msg.type === "stream_status") {
        setStreams((prev) =>
          prev.some((s) => s.id === msg.stream.id)
            ? prev.map((s) => (s.id === msg.stream.id ? msg.stream : s))
            : [...prev, msg.stream]
        );
        return;
      }
      if (msg.type === "vehicle_event") {
        const matchesFilter =
          (!activeStreamFilter || msg.event.stream_id === activeStreamFilter) &&
          (!typeFilter || msg.event.vehicle_type === typeFilter) &&
          (!directionFilter || msg.event.direction === directionFilter);

        if (matchesFilter) {
          setEvents((prev) => [msg.event, ...prev.filter((e) => e.id !== msg.event.id)].slice(0, 40));
        }
        void refreshAnalytics();
      }
    },
    [activeStreamFilter, startDate, endDate, typeFilter, directionFilter, refreshAnalytics]
  );

  const socketState = useAnalyticsSocket(handleWsMessage);

  const handleStart = async (streamId: string) => {
    setBusyAction(true);
    setErrorBanner(null);
    try {
      const updated = await startStream(streamId);
      setStreams((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
      const status = await fetchStreamStatus(streamId);
      setStreamStatus(status);
    } catch (err) {
      setErrorBanner(extractErrorMessage(err));
      await refreshCore();
    } finally {
      setBusyAction(false);
    }
  };

  const handleStop = async (streamId: string) => {
    setBusyAction(true);
    setErrorBanner(null);
    try {
      const updated = await stopStream(streamId);
      setStreams((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
      const status = await fetchStreamStatus(streamId);
      setStreamStatus(status);
    } catch (err) {
      setErrorBanner(extractErrorMessage(err));
    } finally {
      setBusyAction(false);
    }
  };

  const handleSwitch = async (streamId: string) => {
    setBusyAction(true);
    setErrorBanner(null);
    try {
      const updated = await switchStream(streamId);
      await refreshCore();
      const status = await fetchStreamStatus(updated.id);
      setStreamStatus(status);
    } catch (err) {
      setErrorBanner(extractErrorMessage(err));
      await refreshCore();
    } finally {
      setBusyAction(false);
    }
  };

  const handleSyncSamples = async () => {
    setBusyAction(true);
    setErrorBanner(null);
    try {
      const list = await syncSampleStreams();
      setStreams(list);
      if (!selectedStreamId && list.length > 0) {
        setSelectedStreamId(list[0].id);
      }
    } catch (err) {
      setErrorBanner(extractErrorMessage(err));
    } finally {
      setBusyAction(false);
    }
  };

  const handleCreateRtsp = async (payload: { name: string; source_uri: string }) => {
    setBusyAction(true);
    setErrorBanner(null);
    try {
      const created = await createStream({
        name: payload.name,
        source_type: "rtsp",
        source_uri: payload.source_uri,
      });
      setStreams((prev) => [...prev, created]);
      setSelectedStreamId(created.id);
    } catch (err) {
      setErrorBanner(extractErrorMessage(err));
    } finally {
      setBusyAction(false);
    }
  };

  const handleUploadMp4 = async (file: File, name: string) => {
    setBusyAction(true);
    setErrorBanner(null);
    try {
      const created = await uploadVideoStream(file, name);
      setStreams((prev) => [...prev, created]);
      setSelectedStreamId(created.id);
    } catch (err) {
      setErrorBanner(extractErrorMessage(err));
    } finally {
      setBusyAction(false);
    }
  };

  return (
    <div className="app-shell">
      <header className="top-bar">
        <div className="brand">
          <div className="brand-badge">
            <RadarIcon width={22} height={22} />
          </div>
          <div>
            <h1>Real-Time Vehicle Analytics</h1>
            <p className="brand-sub">
              YOLO Detection · SORT Tracking · Colour Classification · PostgreSQL
            </p>
          </div>
        </div>

        <div className="header-controls">
          <label className="scope-toggle">
            <input
              type="checkbox"
              checked={scopeToStream}
              onChange={(e) => setScopeToStream(e.target.checked)}
              disabled={!selectedStreamId}
            />
            <span>Filter analytics by selected stream</span>
          </label>

          <div className="header-badges">
            <span className="badge badge-mode">
              Mode: {(health?.execution_mode ?? "cpu").toUpperCase()}
            </span>
            <span
              className={`badge ${
                health?.database_status === "connected" ? "badge-ok" : "badge-warn"
              }`}
            >
              DB: {health?.database_status ?? "checking"}
            </span>
            <span
              className={`badge ${socketState === "connected" ? "badge-ok" : "badge-warn"}`}
            >
              <span className={`badge-dot ${socketState === "connected" ? "pulse" : ""}`} />
              WS: {socketState}
            </span>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => {
                void refreshCore();
                void refreshAnalytics();
              }}
            >
              <RefreshIcon width={14} height={14} />
              <span>Refresh</span>
            </button>
          </div>
        </div>
      </header>

      {errorBanner && (
        <div className="error-banner" role="alert">
          <span>{errorBanner}</span>
          <button type="button" onClick={() => setErrorBanner(null)}>
            ×
          </button>
        </div>
      )}

      <main className="dashboard-content">
        <KpiCards summary={summary} />

        <div className="main-grid">
          <StreamPanel
            streams={streams}
            selectedStreamId={selectedStreamId}
            onSelectStream={setSelectedStreamId}
            streamStatus={streamStatus}
            busyAction={busyAction}
            onStart={handleStart}
            onStop={handleStop}
            onSwitch={handleSwitch}
            onSyncSamples={handleSyncSamples}
            onCreateRtsp={handleCreateRtsp}
            onUploadMp4={handleUploadMp4}
          />

          <AnalyticsCharts
            summary={summary}
            startDate={startDate}
            endDate={endDate}
            onStartDateChange={setStartDate}
            onEndDateChange={setEndDate}
            onClearDates={() => {
              setStartDate("");
              setEndDate("");
            }}
          />
        </div>

        <RecentDetectionsTable
          events={events}
          typeFilter={typeFilter}
          directionFilter={directionFilter}
          onTypeFilterChange={setTypeFilter}
          onDirectionFilterChange={setDirectionFilter}
        />
      </main>
    </div>
  );
}

export default App;
