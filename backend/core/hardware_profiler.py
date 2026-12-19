"""
Deterministic Hardware Profiling & Tier Assignment Engine (Brenda OSS v1.0).
Detects RAM, VRAM, compute backend (Metal, CUDA, ROCm, CPU), and disk space
to assign safe memory budgets, model tiers, swap modes, and context ceilings.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional

DEFAULT_BRENDA_DIR = Path.home() / ".brenda"


def _detect_total_ram_gb() -> float:
    """Return total physical RAM in GiB using psutil or OS-native fallbacks."""
    try:
        import psutil  # type: ignore

        return round(psutil.virtual_memory().total / (1024 ** 3), 1)
    except Exception:
        pass

    sys_name = platform.system()
    if sys_name == "Darwin":
        try:
            out = subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True, timeout=2)
            return round(int(out.strip()) / (1024 ** 3), 1)
        except Exception:
            pass
    elif sys_name == "Linux":
        try:
            pages = os.sysconf("SC_PHYS_PAGES")
            page_size = os.sysconf("SC_PAGE_SIZE")
            return round((pages * page_size) / (1024 ** 3), 1)
        except Exception:
            pass
    elif sys_name == "Windows":
        try:
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(stat)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):  # type: ignore[attr-defined]
                return round(stat.ullTotalPhys / (1024 ** 3), 1)
        except Exception:
            pass
    return 16.0


def _detect_nvidia_vram_gb() -> Optional[float]:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
            text=True,
            timeout=2,
            stderr=subprocess.DEVNULL,
        )
        first_line = next((ln.strip() for ln in out.splitlines() if ln.strip()), "")
        if first_line:
            return round(float(first_line) / 1024.0, 1)
    except Exception:
        pass
    return None


def _has_rocm() -> bool:
    try:
        out = subprocess.check_output(["rocminfo"], text=True, timeout=2, stderr=subprocess.DEVNULL)
        return "Agent" in out
    except Exception:
        return False


def _detect_compute_and_budget(total_ram_gb: float, os_name: str, arch: str) -> Dict[str, Any]:
    """Determine compute backend, VRAM, and safe memory budget in GiB."""
    if os_name == "darwin" and arch in ("arm64", "aarch64"):
        return {
            "backend": "Metal (MPS)",
            "vram_gb": total_ram_gb,
            "safe_budget_gb": round(total_ram_gb * 0.65, 1),
            "unified_memory": True,
        }

    nvidia_vram = _detect_nvidia_vram_gb()
    if nvidia_vram is not None and nvidia_vram > 0:
        return {
            "backend": "CUDA",
            "vram_gb": nvidia_vram,
            "safe_budget_gb": round(nvidia_vram * 0.85, 1),
            "unified_memory": False,
        }

    if _has_rocm():
        return {
            "backend": "ROCm",
            "vram_gb": round(total_ram_gb * 0.5, 1),
            "safe_budget_gb": round(total_ram_gb * 0.6, 1),
            "unified_memory": False,
        }

    return {
        "backend": "CPU (AVX-512 / AVX2)",
        "vram_gb": 0.0,
        "safe_budget_gb": round(total_ram_gb * 0.55, 1),
        "unified_memory": False,
    }


def classify_hardware(total_ram_gb: float, vram_gb: float, unified_memory: bool = False) -> str:
    """Map RAM/VRAM telemetry to PRD hardware classes."""
    if unified_memory:
        if total_ram_gb > 36.0:
            return "workstation_36gb"
        if total_ram_gb > 20.0:
            return "pro_24gb"
        if total_ram_gb > 10.0:
            return "standard_16gb"
        return "entry_8gb"

    if total_ram_gb > 36.0 or vram_gb >= 24.0:
        return "workstation_36gb"
    if total_ram_gb > 20.0 or vram_gb >= 12.0:
        return "pro_24gb"
    if total_ram_gb > 10.0 or vram_gb >= 6.0:
        return "standard_16gb"
    return "entry_8gb"


def build_tier_matrix(profile_class: str) -> Dict[str, Any]:
    """Return policy and tier model assignments for a hardware class."""
    tier_1 = {"model": "brenda-operator-1.5b-4bit", "filename": "brenda-operator-1.5b-4bit.gguf", "status": "queued", "size_gb": 1.6}
    tier_4 = {"model": "nomic-embed-text-v1.5", "filename": "nomic-embed-text-v1.5-Q4_K_M.gguf", "status": "ready", "size_gb": 0.3}
    tier_5 = {"enabled": True, "status": "ready"}

    if profile_class == "entry_8gb":
        return {
            "policy": {
                "swap_mode": "dynamic_swap",
                "max_chat_tokens": 8192,
                "router_max_tokens": 4096,
                "kv_cache_quant": "q8_0",
                "tier_3_aliased_to": "tier_2",
                "tier_6_requires_risk_ack": True,
            },
            "tiers": {
                "tier_1": tier_1,
                "tier_2": {"model": "Qwen3-4B-Instruct-2507-Q4_K_M", "filename": "Qwen3-4B-Instruct-2507-Q4_K_M.gguf", "status": "queued", "size_gb": 2.5},
                "tier_3": {"alias": "tier_2", "status": "consolidated", "model": "Qwen3-4B-Instruct-2507-Q4_K_M", "size_gb": 0.0},
                "tier_4": tier_4,
                "tier_5": tier_5,
                "tier_6": {"enabled": False, "model": "stabilityai/sdxl-turbo", "status": "locked"},
            },
        }

    if profile_class == "standard_16gb":
        return {
            "policy": {
                "swap_mode": "dynamic_swap",
                "max_chat_tokens": 16384,
                "router_max_tokens": 4096,
                "kv_cache_quant": "off",
                "tier_3_aliased_to": None,
                "tier_6_requires_risk_ack": False,
            },
            "tiers": {
                "tier_1": tier_1,
                "tier_2": {"model": "Qwen3-4B-Instruct-2507-Q4_K_M", "filename": "Qwen3-4B-Instruct-2507-Q4_K_M.gguf", "status": "queued", "size_gb": 2.5},
                "tier_3": {"model": "Qwen2.5-Coder-14B-Instruct-Q3_K_S", "filename": "Qwen2.5-Coder-14B-Instruct-Q3_K_S.gguf", "status": "queued", "size_gb": 8.5},
                "tier_4": tier_4,
                "tier_5": tier_5,
                "tier_6": {"enabled": True, "model": "stabilityai/sdxl-turbo", "status": "on_demand"},
            },
        }

    if profile_class == "pro_24gb":
        return {
            "policy": {
                "swap_mode": "balanced",
                "max_chat_tokens": 32768,
                "router_max_tokens": 4096,
                "kv_cache_quant": "off",
                "tier_3_aliased_to": None,
                "tier_6_requires_risk_ack": False,
            },
            "tiers": {
                "tier_1": tier_1,
                "tier_2": {"model": "Qwen2.5-14B-Instruct-Q4_K_M", "filename": "Qwen2.5-14B-Instruct-Q4_K_M.gguf", "status": "queued", "size_gb": 9.0},
                "tier_3": {"model": "Qwen2.5-Coder-14B-Instruct-Q5_K_M", "filename": "Qwen2.5-Coder-14B-Instruct-Q5_K_M.gguf", "status": "queued", "size_gb": 10.5},
                "tier_4": tier_4,
                "tier_5": tier_5,
                "tier_6": {"enabled": True, "model": "black-forest-labs/FLUX.1-schnell", "status": "on_demand"},
            },
        }

    return {
        "policy": {
            "swap_mode": "all_resident",
            "max_chat_tokens": 32768,
            "router_max_tokens": 4096,
            "kv_cache_quant": "off",
            "tier_3_aliased_to": None,
            "tier_6_requires_risk_ack": False,
        },
        "tiers": {
            "tier_1": tier_1,
            "tier_2": {"model": "Qwen2.5-32B-Instruct-Q4_K_M", "filename": "Qwen2.5-32B-Instruct-Q4_K_M.gguf", "status": "queued", "size_gb": 19.5},
            "tier_3": {"model": "Qwen2.5-Coder-32B-Instruct-Q4_K_M", "filename": "Qwen2.5-Coder-32B-Instruct-Q4_K_M.gguf", "status": "queued", "size_gb": 19.5},
            "tier_4": tier_4,
            "tier_5": tier_5,
            "tier_6": {"enabled": True, "model": "city96/FLUX.1-dev-gguf", "status": "on_demand"},
        },
    }


def has_sufficient_disk_space(models_dir: Path, bundle_size_gb: float, multiplier: float = 1.2) -> bool:
    """Require at least 1.2x the target tier bundle size in free disk space."""
    models_dir.mkdir(parents=True, exist_ok=True)
    free_gb = shutil.disk_usage(models_dir).free / (1024 ** 3)
    return free_gb >= (bundle_size_gb * multiplier)


def apply_sequential_disk_guard(
    tiers: Dict[str, Any],
    free_disk_gb: float,
    is_present_fn: Any = None,
) -> Dict[str, Any]:
    """Evaluate disk space sequentially across tier_1..tier_4; skip tiers exceeding 1.2x remaining free space."""
    remaining_gb = float(free_disk_gb)
    for tier_key in ("tier_1", "tier_2", "tier_3", "tier_4"):
        t_cfg = tiers.get(tier_key)
        if not isinstance(t_cfg, dict) or t_cfg.get("alias"):
            continue
        filename = t_cfg.get("filename") or ""
        if t_cfg.get("status") == "ready" or (is_present_fn and filename and is_present_fn(filename)):
            continue
        size_gb = float(t_cfg.get("size_gb") or 0.0)
        required_gb = round(size_gb * 1.2, 2)
        if remaining_gb >= required_gb:
            remaining_gb = max(0.0, remaining_gb - size_gb)
        else:
            t_cfg["status"] = "skipped_insufficient_disk"
            t_cfg["free_disk_gb"] = round(remaining_gb, 2)
            t_cfg["required_disk_gb"] = required_gb
    return tiers


class HardwareProfiler:
    """Scans host hardware and writes ~/.brenda/hardware_profile.json + SQLite system_config."""

    @staticmethod
    def scan(
        *,
        models_dir: Optional[Path] = None,
        profile_path: Optional[Path] = None,
        db: Any = None,
        override_ram_gb: Optional[float] = None,
        override_vram_gb: Optional[float] = None,
        override_free_disk_gb: Optional[float] = None,
    ) -> Dict[str, Any]:
        base_dir = Path(os.environ.get("BRENDA_HOME", str(DEFAULT_BRENDA_DIR)))
        m_dir = models_dir or Path(os.environ.get("BRENDA_MODELS_DIR", str(base_dir / "models")))
        m_dir.mkdir(parents=True, exist_ok=True)
        p_path = profile_path or (base_dir / "hardware_profile.json")
        p_path.parent.mkdir(parents=True, exist_ok=True)

        os_name = platform.system().lower()
        arch = platform.machine().lower()
        cpu_cores = os.cpu_count() or 4
        total_ram_gb = override_ram_gb if override_ram_gb is not None else _detect_total_ram_gb()
        compute = _detect_compute_and_budget(total_ram_gb, os_name, arch)
        vram_gb = override_vram_gb if override_vram_gb is not None else compute["vram_gb"]
        if override_ram_gb is not None and compute.get("unified_memory"):
            compute["safe_budget_gb"] = round(total_ram_gb * 0.65, 1)
            if override_vram_gb is None:
                vram_gb = total_ram_gb

        free_disk_gb = override_free_disk_gb if override_free_disk_gb is not None else round(shutil.disk_usage(m_dir).free / (1024 ** 3), 1)
        profile_class = classify_hardware(
            total_ram_gb,
            vram_gb,
            unified_memory=bool(compute.get("unified_memory")),
        )
        matrix = build_tier_matrix(profile_class)
        apply_sequential_disk_guard(matrix["tiers"], free_disk_gb)

        result: Dict[str, Any] = {
            "hardware": {
                "os": os_name,
                "arch": arch,
                "cpu_cores": cpu_cores,
                "total_ram_gb": total_ram_gb,
                "vram_gb": vram_gb,
                "backend": compute["backend"],
                "safe_budget_gb": compute["safe_budget_gb"],
                "free_disk_gb": free_disk_gb,
                "profile_class": profile_class,
            },
            "policy": matrix["policy"],
            "tiers": matrix["tiers"],
        }

        try:
            p_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        except Exception:
            pass

        if db is not None:
            try:
                db.set_setting("system_config", result)
            except Exception:
                pass

        return result
