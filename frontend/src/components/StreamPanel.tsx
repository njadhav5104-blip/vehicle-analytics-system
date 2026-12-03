import { FormEvent, useState } from "react";
import { getStreamMjpegUrl } from "../api/client";
import type { StreamConfig, StreamConnectionStatus } from "../types/analytics";
import {
  PlayIcon,
  PlusIcon,
  RefreshIcon,
  ScanIcon,
  StopIcon,
  SwitchIcon,
  VideoIcon,
} from "./Icons";

interface StreamPanelProps {
  streams: StreamConfig[];
  selectedStreamId: string;
  onSelectStream: (streamId: string) => void;
  streamStatus: StreamConnectionStatus | null;
  busyAction: boolean;
  onStart: (streamId: string) => Promise<void>;
  onStop: (streamId: string) => Promise<void>;
  onSwitch: (streamId: string) => Promise<void>;
  onSyncSamples: () => Promise<void>;
  onCreateRtsp: (payload: { name: string; source_uri: string }) => Promise<void>;
  onUploadMp4: (file: File, name: string) => Promise<void>;
}

export function StreamPanel({
  streams,
  selectedStreamId,
  onSelectStream,
  streamStatus,
  busyAction,
  onStart,
  onStop,
  onSwitch,
  onSyncSamples,
  onCreateRtsp,
  onUploadMp4,
}: StreamPanelProps) {
  const [showAddForm, setShowAddForm] = useState(false);
  const [formTab, setFormTab] = useState<"upload" | "rtsp">("upload");
  const [streamName, setStreamName] = useState("");
  const [rtspUri, setRtspUri] = useState("rtsp://mediamtx:8554/traffic");
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [frameNonce, setFrameNonce] = useState(() => Date.now());
  const [mjpegError, setMjpegError] = useState(false);

  const selectedStream = streams.find((s) => s.id === selectedStreamId) ?? null;
  const isRunning = selectedStream?.status === "running";
  const anotherRunning = streams.some((s) => s.id !== selectedStreamId && s.status === "running");

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (formTab === "rtsp") {
      if (!streamName.trim() || !rtspUri.trim()) return;
      await onCreateRtsp({ name: streamName.trim(), source_uri: rtspUri.trim() });
    } else {
      if (!uploadFile) return;
      await onUploadMp4(uploadFile, streamName.trim() || uploadFile.name.replace(/\.[^.]+$/, ""));
    }
    setStreamName("");
    setUploadFile(null);
    setShowAddForm(false);
  };

  return (
    <section className="panel stream-panel">
      <div className="panel-header">
        <div className="panel-title-row">
          <span className="panel-icon">
            <VideoIcon width={17} height={17} />
          </span>
          <div>
            <h2>Live Video Stream &amp; Controls</h2>
            <p className="panel-subtitle">
              RTSP / MP4 feed with YOLO bounding boxes, tracking IDs &amp; counting line
            </p>
          </div>
        </div>
        <div className="btn-group">
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            disabled={busyAction}
            onClick={() => void onSyncSamples()}
            title="Scan video/samples folder for new videos"
          >
            <ScanIcon width={14} height={14} />
            <span>Scan Videos</span>
          </button>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => setShowAddForm((prev) => !prev)}
          >
            <PlusIcon width={14} height={14} />
            <span>{showAddForm ? "Close Form" : "Add / Upload"}</span>
          </button>
        </div>
      </div>

      {showAddForm && (
        <form className="stream-form" onSubmit={handleSubmit}>
          <div className="tab-row">
            <button
              type="button"
              className={`tab-btn ${formTab === "upload" ? "active" : ""}`}
              onClick={() => setFormTab("upload")}
            >
              Upload MP4 Video
            </button>
            <button
              type="button"
              className={`tab-btn ${formTab === "rtsp" ? "active" : ""}`}
              onClick={() => setFormTab("rtsp")}
            >
              Register RTSP URL
            </button>
          </div>
          <div className="form-grid">
            <input
              type="text"
              placeholder="Stream display name (e.g. Highway Cam 02)"
              value={streamName}
              onChange={(e) => setStreamName(e.target.value)}
              required={formTab === "rtsp"}
            />
            {formTab === "rtsp" ? (
              <input
                type="text"
                placeholder="rtsp://localhost:8554/traffic"
                value={rtspUri}
                onChange={(e) => setRtspUri(e.target.value)}
                required
              />
            ) : (
              <input
                type="file"
                accept=".mp4,.avi,.mov,.mkv,video/*"
                onChange={(e) => setUploadFile(e.target.files?.[0] ?? null)}
                required
              />
            )}
            <button type="submit" className="btn btn-primary" disabled={busyAction}>
              {busyAction ? "Saving..." : formTab === "upload" ? "Upload & Register" : "Register"}
            </button>
          </div>
        </form>
      )}

      <div className="stream-toolbar">
        <select
          aria-label="Select stream"
          value={selectedStreamId}
          onChange={(e) => {
            setMjpegError(false);
            setFrameNonce(Date.now());
            onSelectStream(e.target.value);
          }}
          disabled={streams.length === 0}
        >
          {streams.length === 0 ? (
            <option value="">No streams registered</option>
          ) : (
            streams.map((stream) => (
              <option key={stream.id} value={stream.id}>
                {stream.name} ({stream.id}) — {stream.status}
              </option>
            ))
          )}
        </select>

        <div className="btn-group">
          {anotherRunning && !isRunning ? (
            <button
              type="button"
              className="btn btn-primary"
              disabled={!selectedStream || busyAction}
              onClick={() => {
                if (!selectedStream) return;
                setMjpegError(false);
                setFrameNonce(Date.now());
                void onSwitch(selectedStream.id);
              }}
            >
              <SwitchIcon width={15} height={15} />
              <span>Switch &amp; Start</span>
            </button>
          ) : (
            <button
              type="button"
              className="btn btn-success"
              disabled={!selectedStream || isRunning || busyAction}
              onClick={() => {
                if (!selectedStream) return;
                setMjpegError(false);
                setFrameNonce(Date.now());
                void onStart(selectedStream.id);
              }}
            >
              <PlayIcon width={15} height={15} />
              <span>Start Stream</span>
            </button>
          )}
          <button
            type="button"
            className="btn btn-danger"
            disabled={!selectedStream || !isRunning || busyAction}
            onClick={() => selectedStream && void onStop(selectedStream.id)}
          >
            <StopIcon width={15} height={15} />
            <span>Stop Stream</span>
          </button>
        </div>
      </div>

      <div className={`video-stage ${isRunning ? "is-live" : ""}`}>
        {selectedStream && (
          <div className={`video-hud ${isRunning ? "live" : "idle"}`}>
            <span className={`live-dot ${isRunning ? "pulse" : ""}`} />
            <span>{isRunning ? "LIVE STREAM" : selectedStream.status.toUpperCase()}</span>
          </div>
        )}
        {selectedStream && isRunning && !mjpegError ? (
          <img
            key={`${selectedStream.id}-${frameNonce}`}
            src={`${getStreamMjpegUrl(selectedStream.id)}?t=${frameNonce}`}
            alt={`Live stream ${selectedStream.name}`}
            className="video-feed"
            onError={() => setMjpegError(true)}
          />
        ) : (
          <div className="video-placeholder">
            <div className="placeholder-icon">
              <VideoIcon width={28} height={28} />
            </div>
            <div className="placeholder-title">
              {selectedStream
                ? isRunning
                  ? "Connecting to annotated video frames..."
                  : `Stream '${selectedStream.name}' is ${selectedStream.status}`
                : "No Stream Selected"}
            </div>
            <p className="placeholder-sub">
              {selectedStream
                ? isRunning
                  ? "Waiting for first decoded RTSP frame from the CV pipeline."
                  : "Click Start Stream to begin RTSP publishing, YOLO detection, tracking, and counting."
                : "Upload a traffic MP4 or register an RTSP endpoint above to begin."}
            </p>
            {isRunning && mjpegError && (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => {
                  setMjpegError(false);
                  setFrameNonce(Date.now());
                }}
              >
                <RefreshIcon width={14} height={14} />
                <span>Retry Video Preview</span>
              </button>
            )}
          </div>
        )}
      </div>

      {selectedStream && (
        <div className="status-pills">
          <span className={`pill pill-${selectedStream.status}`}>
            <span className={`pill-dot ${isRunning ? "pulse" : ""}`} />
            Pipeline: {selectedStream.status.toUpperCase()}
          </span>
          <span className={`pill ${streamStatus?.rtsp_reachable ? "pill-ok" : "pill-muted"}`}>
            RTSP: {streamStatus?.rtsp_reachable ? "Reachable" : "Offline"}
          </span>
          <span
            className={`pill ${streamStatus?.mediamtx_api_reachable ? "pill-ok" : "pill-muted"}`}
          >
            MediaMTX API: {streamStatus?.mediamtx_api_reachable ? "Connected" : "Offline"}
          </span>
          <span className={`pill ${streamStatus?.publisher_running ? "pill-ok" : "pill-muted"}`}>
            FFmpeg Publisher: {streamStatus?.publisher_running ? "Active" : "Idle"}
          </span>
          {selectedStream.last_error && (
            <span className="pill pill-error">{selectedStream.last_error}</span>
          )}
        </div>
      )}
    </section>
  );
}
