"""Video ingestion and FFmpeg/MediaMTX RTSP publishing manager."""

import logging
import os
import shutil
import socket
import subprocess
import time
from pathlib import Path
from threading import RLock
from urllib.parse import urlparse

import httpx

from app.core.config import PROJECT_ROOT
from app.core.exceptions import AppError

logger = logging.getLogger(__name__)


class VideoIngestionManager:
    """Manages FFmpeg RTSP publishing subprocesses and MediaMTX connectivity checks."""

    def __init__(
        self,
        *,
        ffmpeg_path: str = "ffmpeg",
        mediamtx_api_url: str = "http://localhost:9997",
        enabled: bool = True,
    ) -> None:
        self._lock = RLock()
        self._ffmpeg_path = ffmpeg_path
        self._mediamtx_api_url = mediamtx_api_url.rstrip("/")
        self._enabled = enabled
        self._processes: dict[str, subprocess.Popen[bytes]] = {}

    @property
    def enabled(self) -> bool:
        """Whether live FFmpeg/RTSP subprocess control is active."""
        return self._enabled

    def configure(
        self,
        *,
        ffmpeg_path: str | None = None,
        mediamtx_api_url: str | None = None,
        enabled: bool | None = None,
    ) -> None:
        """Update runtime configuration (used during app startup and tests)."""
        with self._lock:
            if ffmpeg_path is not None:
                self._ffmpeg_path = ffmpeg_path
            if mediamtx_api_url is not None:
                self._mediamtx_api_url = mediamtx_api_url.rstrip("/")
            if enabled is not None:
                self._enabled = enabled

    def resolve_ffmpeg(self) -> str | None:
        """Return resolved FFmpeg binary path if available."""
        candidate = Path(self._ffmpeg_path)
        if candidate.is_file():
            return str(candidate)
        found = shutil.which(self._ffmpeg_path)
        if found:
            return found
        if self._ffmpeg_path.lower() in ("ffmpeg", "ffmpeg.exe"):
            local_app_data = os.environ.get("LOCALAPPDATA")
            if local_app_data:
                winget_link = Path(local_app_data) / "Microsoft/WinGet/Links/ffmpeg.exe"
                if winget_link.is_file():
                    return str(winget_link)
                pkg_root = Path(local_app_data) / "Microsoft/WinGet/Packages"
                if pkg_root.is_dir():
                    matches = list(pkg_root.glob("Gyan.FFmpeg*/**/ffmpeg.exe"))
                    if matches:
                        return str(matches[0])
        return None

    def resolve_video_path(self, source_uri: str) -> Path:
        """Resolve a local video path relative to PROJECT_ROOT if not absolute."""
        path = Path(source_uri)
        if not path.is_absolute():
            path = Path(PROJECT_ROOT) / path
        return path.resolve()

    def check_rtsp_endpoint(self, rtsp_url: str, timeout: float = 1.5) -> bool:
        """Verify TCP reachability of an RTSP host and port."""
        parsed = urlparse(rtsp_url)
        host = parsed.hostname
        if not host:
            return False
        port = parsed.port or 554
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except OSError:
            return False

    def check_mediamtx_api(self, timeout: float = 1.0) -> bool:
        """Check whether the MediaMTX HTTP control API is responding."""
        try:
            response = httpx.get(f"{self._mediamtx_api_url}/v3/paths/list", timeout=timeout)
            return response.status_code == 200
        except httpx.HTTPError:
            return False

    def is_publisher_running(self, stream_id: str) -> bool:
        """Return True when an FFmpeg publisher subprocess is currently alive."""
        with self._lock:
            proc = self._processes.get(stream_id)
            if proc is None:
                return False
            if proc.poll() is not None:
                self._processes.pop(stream_id, None)
                return False
            return True

    def start_file_publisher(self, stream_id: str, source_uri: str, rtsp_url: str) -> None:
        """Launch FFmpeg to loop and publish a local MP4 file to an RTSP endpoint."""
        if not self._enabled:
            logger.debug("VideoIngestionManager disabled; skipping FFmpeg start for '%s'.", stream_id)
            return

        ffmpeg_bin = self.resolve_ffmpeg()
        if not ffmpeg_bin:
            raise AppError(
                "FFmpeg executable was not found. Install FFmpeg and ensure it is on PATH.",
                status_code=503,
                code="ffmpeg_not_found",
            )

        video_path = self.resolve_video_path(source_uri)
        if not video_path.is_file():
            raise AppError(
                f"Source video file not found: {video_path}",
                status_code=400,
                code="source_file_missing",
            )

        if not self.check_rtsp_endpoint(rtsp_url):
            raise AppError(
                f"RTSP server at '{rtsp_url}' is unreachable. Start MediaMTX before starting the stream.",
                status_code=503,
                code="rtsp_server_unreachable",
            )

        self.stop_publisher(stream_id)

        command = [
            ffmpeg_bin,
            "-hide_banner",
            "-loglevel",
            "error",
            "-re",
            "-stream_loop",
            "-1",
            "-i",
            str(video_path),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-tune",
            "zerolatency",
            "-pix_fmt",
            "yuv420p",
            "-g",
            "30",
            "-an",
            "-f",
            "rtsp",
            "-rtsp_transport",
            "tcp",
            rtsp_url,
        ]

        logger.info("Starting FFmpeg publisher for stream '%s' -> %s", stream_id, rtsp_url)
        proc = subprocess.Popen(
            command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        time.sleep(0.4)
        exit_code = proc.poll()
        if exit_code is not None:
            stderr_output = ""
            if proc.stderr:
                stderr_output = proc.stderr.read().decode("utf-8", errors="replace").strip()
            raise AppError(
                f"FFmpeg publisher exited immediately (code={exit_code}): {stderr_output or 'unknown error'}",
                status_code=502,
                code="ffmpeg_publish_failed",
            )

        with self._lock:
            self._processes[stream_id] = proc

    def verify_rtsp_source(self, rtsp_url: str) -> None:
        """Ensure an external RTSP stream endpoint is reachable when starting."""
        if not self._enabled:
            return
        if not self.check_rtsp_endpoint(rtsp_url):
            raise AppError(
                f"RTSP endpoint '{rtsp_url}' is unreachable.",
                status_code=503,
                code="rtsp_server_unreachable",
            )

    def stop_publisher(self, stream_id: str) -> None:
        """Terminate an active FFmpeg publisher process if present."""
        with self._lock:
            proc = self._processes.pop(stream_id, None)

        if proc is None:
            return

        if proc.poll() is None:
            logger.info("Stopping FFmpeg publisher for stream '%s'", stream_id)
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=2)

    def stop_all(self) -> None:
        """Terminate all running FFmpeg subprocesses during application shutdown."""
        with self._lock:
            stream_ids = list(self._processes.keys())
        for stream_id in stream_ids:
            self.stop_publisher(stream_id)
