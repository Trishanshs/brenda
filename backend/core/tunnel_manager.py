import subprocess
import time
import os
import logging
import platform
import tarfile
import shutil
import threading
import queue
import re
import hashlib
from typing import Optional
import urllib.request

logger = logging.getLogger(__name__)

# Pinned release hashes for bore v0.5.2 (SEC-02)
BORE_RELEASE_HASHES = {
    "bore-v0.5.2-aarch64-apple-darwin.tar.gz": "ea2b1b405815d03557ac4d4b8eea87ebec5b5528f5c45045d1892a85c372cdb7",
    "bore-v0.5.2-x86_64-apple-darwin.tar.gz": "d135431d102005086b95b8ee94828383a15ec2352b99aa3f3fafe3e2bb9e530d",
    "bore-v0.5.2-x86_64-unknown-linux-musl.tar.gz": "e2baeb8b62569527ecb8fcf6d64998797f267926715fbc79a7852b7ba1292fa0"
}

# Pinned executable binary SHA-256 allowlist (populated on verified download or explicit pin)
BORE_BINARY_HASHES = {
    # Bundled backend/bore (darwin arm64 bore v0.5.2)
    "93b6777935984502c8a10b61ebf79bc4680254764d1d450083d8b6b2661be099",
}

class TunnelManager:
    """Manages bore tunnel for exposing local server publicly"""
    
    def __init__(self):
        self.process: Optional[subprocess.Popen] = None
        self.public_url: Optional[str] = None
        self.is_running = False
        self.bore_binary_path = self._get_bore_path()

    def _tunnels_dir(self) -> str:
        from core.app_paths import get_data_dir

        tdir = str(get_data_dir() / "tunnels")
        os.makedirs(tdir, exist_ok=True)
        return tdir

    def _get_bore_path(self) -> str:
        """Get path to bore binary, installing if necessary"""
        # Check system path first
        if shutil.which("bore"):
            return "bore"

        # Check writable data dir first, then read-only bundled binary
        writable_path = os.path.join(self._tunnels_dir(), "bore")
        if os.path.exists(writable_path):
            return writable_path
        bundled_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bore")
        if os.path.exists(bundled_path):
            return bundled_path

        return writable_path

    def _download_bore(self) -> bool:
        """Download bore binary for the current platform"""
        try:
            system = platform.system().lower()
            machine = platform.machine().lower()
            
            base_url = "https://github.com/ekzhang/bore/releases/download/v0.5.2"
            filename = None
            
            if system == "darwin":
                # Check for Apple Silicon (arm64) vs Intel (x86_64)
                if machine == "arm64":
                    filename = "bore-v0.5.2-aarch64-apple-darwin.tar.gz"
                else:
                    filename = "bore-v0.5.2-x86_64-apple-darwin.tar.gz"
            elif system == "linux":
                filename = "bore-v0.5.2-x86_64-unknown-linux-musl.tar.gz"
            else:
                logger.error(f"Unsupported platform for auto-download: {system} {machine}")
                return False

            url = f"{base_url}/{filename}"
            tdir = self._tunnels_dir()
            target_path = os.path.join(tdir, "bore_download.tar.gz")
            
            logger.info(f"Downloading bore from {url}...")
            urllib.request.urlretrieve(url, target_path)
            
            # Verify SHA-256 integrity (SEC-02)
            hasher = hashlib.sha256()
            with open(target_path, "rb") as f:
                while chunk := f.read(65536):
                    hasher.update(chunk)
            computed_hash = hasher.hexdigest()

            expected_hash = BORE_RELEASE_HASHES.get(filename)
            if expected_hash and computed_hash != expected_hash:
                os.remove(target_path)
                logger.error(f"SHA-256 mismatch for {filename}: expected {expected_hash}, got {computed_hash}")
                return False

            # Extract safely with TarSlip protection
            abs_dest = os.path.abspath(tdir)
            with tarfile.open(target_path, "r:gz") as tar:
                for member in tar.getmembers():
                    dest_path = os.path.abspath(os.path.join(abs_dest, member.name))
                    if not (dest_path == abs_dest or dest_path.startswith(abs_dest + os.sep)):
                        os.remove(target_path)
                        raise ValueError(f"TarSlip path traversal detected in member: '{member.name}'")
                tar.extractall(path=abs_dest)
                
            # Cleanup
            os.remove(target_path)
            
            # Make executable and register verified binary hash
            bore_path = self._get_bore_path()
            if bore_path != "bore":
                os.chmod(bore_path, 0o755)
            resolved_bore = shutil.which(bore_path) or bore_path
            if os.path.exists(resolved_bore):
                BORE_BINARY_HASHES.add(self._sha256_file(resolved_bore))
                
            return True
            
        except Exception as e:
            logger.error(f"Failed to download bore: {e}")
            return False

    def _sha256_file(self, path: str) -> str:
        hasher = hashlib.sha256()
        with open(path, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        return hasher.hexdigest()

    def _start_cloudflared_fallback(self, port: int) -> dict:
        """Start Cloudflare Tunnel: named tunnel if CLOUDFLARED_TUNNEL_TOKEN is set, else free quick tunnel."""
        cf_bin = (
            shutil.which("cloudflared")
            or next((p for p in (os.path.join(self._tunnels_dir(), "cloudflared"), os.path.join(os.path.dirname(os.path.abspath(__file__)), "cloudflared")) if os.path.exists(p)), None)
            or os.path.join(self._tunnels_dir(), "cloudflared")
        )
        if not os.path.exists(cf_bin):
            return {"status": "error", "error": "cloudflared binary not found", "is_running": False}

        token = os.environ.get("CLOUDFLARED_TUNNEL_TOKEN", "").strip()
        named_url = os.environ.get("CLOUDFLARED_TUNNEL_URL", "").strip()
        if token:
            cf_cmd = [cf_bin, "tunnel", "--no-autoupdate", "--protocol", "http2", "run", "--token", token]
        else:
            cf_cmd = [cf_bin, "tunnel", "--url", f"http://127.0.0.1:{port}", "--no-autoupdate", "--protocol", "http2"]
        try:
            self.process = subprocess.Popen(
                cf_cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True,
            )
            line_queue: queue.Queue[Optional[str]] = queue.Queue()

            def _read_cf():
                try:
                    assert self.process is not None and self.process.stdout is not None
                    for line in self.process.stdout:
                        line_queue.put(line)
                except Exception:
                    pass
                finally:
                    line_queue.put(None)

            threading.Thread(target=_read_cf, daemon=True).start()

            deadline = time.time() + 15
            output_lines: list[str] = []
            while time.time() < deadline:
                remaining = max(0.1, deadline - time.time())
                try:
                    line = line_queue.get(timeout=min(0.5, remaining))
                except queue.Empty:
                    if self.process.poll() is not None:
                        break
                    continue
                if line is None:
                    break
                stripped = line.strip()
                if stripped:
                    output_lines.append(stripped)
                if token:
                    if "Registered tunnel connection" in line:
                        self.public_url = named_url or "https://named-cloudflare-tunnel.configured"
                    else:
                        continue
                else:
                    match = re.search(r"(https://(?!api\.|www\.)[a-zA-Z0-9-]+\.trycloudflare\.com)", line)
                    if not match:
                        continue
                    self.public_url = match.group(1)

                if True:
                    self.is_running = True

                    def _drain():
                        while self.process and self.process.poll() is None:
                            try:
                                if line_queue.get(timeout=1.0) is None:
                                    break
                            except queue.Empty:
                                continue

                    threading.Thread(target=_drain, daemon=True).start()
                    logger.info(f"Cloudflare quick tunnel started: {self.public_url}")
                    return {
                        "status": "success",
                        "public_url": self.public_url,
                        "local_port": port,
                        "is_running": True,
                    }

            err_detail = " | ".join(output_lines[-2:]) if output_lines else "Timeout waiting for trycloudflare.com URL"
            self.stop_tunnel()
            return {"status": "error", "error": err_detail, "is_running": False}
        except Exception as e:
            self.stop_tunnel()
            return {"status": "error", "error": str(e), "is_running": False}

    def start_tunnel(self, port: int = 8000) -> dict:
        """
        Start bore tunnel
        
        Args:
            port: Local port to expose (default: 8000)
            
        Returns:
            Dict with tunnel info
        """
        try:
            # Stop existing tunnel if any
            if self.is_running:
                self.stop_tunnel()

            # Prefer configured named Cloudflare Tunnel if token is provided
            if os.environ.get("CLOUDFLARED_TUNNEL_TOKEN", "").strip():
                return self._start_cloudflared_fallback(port)

            # Ensure binary exists
            if not shutil.which("bore") and not os.path.exists(self.bore_binary_path):
                logger.info("Bore binary not found, attempting download...")
                if not self._download_bore():
                    return {
                        "status": "error",
                        "error": "Failed to download bore binary",
                        "is_running": False
                    }

            resolved_bin = shutil.which(self.bore_binary_path) or self.bore_binary_path
            if not os.path.exists(resolved_bin):
                return {"status": "error", "error": "Bore binary not found", "is_running": False}

            bin_hash = self._sha256_file(resolved_bin)
            if bin_hash not in BORE_BINARY_HASHES:
                logger.error(f"Refusing to execute unpinned bore binary ({resolved_bin}, sha256={bin_hash})")
                return {
                    "status": "error",
                    "error": f"Bore binary SHA-256 verification failed (unpinned binary)",
                    "is_running": False
                }

            bore_cmd = [resolved_bin, "local", str(port), "--to", "bore.pub"]
            
            # Merge stderr into stdout so both URL output and connection errors are captured
            self.process = subprocess.Popen(
                bore_cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True
            )

            line_queue: queue.Queue[Optional[str]] = queue.Queue()

            def _read_output():
                try:
                    assert self.process is not None and self.process.stdout is not None
                    for line in self.process.stdout:
                        line_queue.put(line)
                except Exception:
                    pass
                finally:
                    line_queue.put(None)

            threading.Thread(target=_read_output, daemon=True).start()

            # Watch output for the public URL (or early exit/error)
            deadline = time.time() + 15
            found_url = False
            output_lines: list[str] = []

            while time.time() < deadline:
                remaining = max(0.1, deadline - time.time())
                try:
                    line = line_queue.get(timeout=min(0.5, remaining))
                except queue.Empty:
                    if self.process.poll() is not None:
                        break
                    continue

                if line is None:
                    break

                stripped = line.strip()
                if stripped:
                    output_lines.append(stripped)

                # Example: "2023-01-01T12:00:00Z INFO  bore_cli::client] connected to server listening at bore.pub:35623"
                if "listening at" in line:
                    match = re.search(r"listening at ([\w\.-]+:\d+)", line)
                    if match:
                        self.public_url = "http://" + match.group(1)
                        found_url = True
                        break

            if found_url:
                self.is_running = True

                # Drain remaining output to prevent pipe buffer from filling
                def monitor_output():
                    while self.process and self.process.poll() is None:
                        try:
                            if line_queue.get(timeout=1.0) is None:
                                break
                        except queue.Empty:
                            continue

                threading.Thread(target=monitor_output, daemon=True).start()

                logger.info(f"Tunnel started: {self.public_url}")
                return {
                    "status": "success",
                    "public_url": self.public_url,
                    "local_port": port,
                    "is_running": True
                }
            else:
                # Drain any queued error lines before stopping
                while not line_queue.empty():
                    extra = line_queue.get_nowait()
                    if extra and extra.strip():
                        output_lines.append(extra.strip())
                err_detail = " | ".join(output_lines[-3:]) if output_lines else "Timeout waiting for tunnel URL (bore.pub:7835 unreachable)"
                logger.warning(f"Bore tunnel failed ({err_detail}), trying Cloudflare Quick Tunnel fallback...")
                self.stop_tunnel()

                # Fallback to Cloudflare Quick Tunnel (free, no account, HTTPS/443) when bore.pub:7835 is unreachable
                fallback = self._start_cloudflared_fallback(port)
                if fallback.get("status") == "success":
                    return fallback

                fallback_err = fallback.get("error", "")
                combined_err = f"{err_detail} (cloudflared fallback also failed: {fallback_err})" if fallback_err else err_detail
                logger.error(f"All tunnel methods failed: {combined_err}")
                return {
                    "status": "error",
                    "error": combined_err,
                    "is_running": False
                }
            
        except Exception as e:
            logger.error(f"Failed to start tunnel: {e}")
            self.stop_tunnel()
            return {
                "status": "error",
                "error": str(e),
                "is_running": False
            }
    
    def stop_tunnel(self) -> dict:
        """Stop the bore tunnel"""
        try:
            if self.process:
                self.process.terminate()
                try:
                    self.process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    
            self.process = None
            self.public_url = None
            self.is_running = False
            
            try:
                logger.info("Tunnel stopped")
            except Exception:
                pass
            
            return {
                "status": "success",
                "is_running": False
            }
            
        except Exception as e:
            try:
                logger.error(f"Failed to stop tunnel: {e}")
            except NameError:
                # Logging module already torn down during shutdown
                pass
            return {
                "status": "error",
                "error": str(e)
            }
    
    def get_status(self) -> dict:
        """Get current tunnel status"""
        # Check if process is still running
        if self.process:
            if self.process.poll() is not None:
                self.is_running = False
                self.public_url = None
                self.process = None
                
        return {
            "is_running": self.is_running,
            "public_url": self.public_url if self.is_running else None
        }
    
    def __del__(self):
        """Cleanup on deletion"""
        self.stop_tunnel()
