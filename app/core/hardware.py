# -*- coding: utf-8 -*-
"""Donanım algılama: CPU, RAM, GPU, CUDA."""
import ctypes
import os
import platform
import subprocess

from app.core.applog import log


def _cpu_name() -> str:
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
        return winreg.QueryValueEx(key, "ProcessorNameString")[0]
    except OSError:
        return platform.processor() or "Bilinmeyen işlemci"


def _ram_gb() -> float:
    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    stat = MEMORYSTATUSEX()
    stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
    return round(stat.ullTotalPhys / (1024 ** 3), 1)


def _nvidia_smi() -> dict | None:
    for exe in ("nvidia-smi", os.path.join(
            os.environ.get("ProgramFiles", r"C:\Program Files"),
            "NVIDIA Corporation", "NVSMI", "nvidia-smi.exe")):
        try:
            out = subprocess.run(
                [exe, "--query-gpu=name,memory.total,driver_version",
                 "--format=csv,noheader"],
                capture_output=True, text=True, timeout=10,
                creationflags=subprocess.CREATE_NO_WINDOW)
            if out.returncode == 0 and out.stdout.strip():
                parts = [p.strip() for p in out.stdout.strip().splitlines()[0].split(",")]
                vram = 0.0
                try:
                    vram = float(parts[1].replace(" MiB", ""))
                except (ValueError, IndexError):
                    pass
                return {"name": parts[0], "vram_mb": vram,
                        "driver": parts[2] if len(parts) > 2 else ""}
        except (OSError, subprocess.SubprocessError):
            continue
    return None


def cuda_device_count() -> int:
    """CTranslate2 üzerinden kullanılabilir CUDA aygıtı sayısı."""
    try:
        import ctranslate2
        return ctranslate2.get_cuda_device_count()
    except Exception as e:  # noqa: BLE001
        log.info(f"CTranslate2 CUDA sorgusu başarısız: {e}")
        return 0


def detect_hardware() -> dict:
    gpu = _nvidia_smi()
    cuda = cuda_device_count()
    return {
        "cpu": _cpu_name(),
        "cpu_arch": platform.machine(),
        "os": f"Windows {platform.release()} ({platform.version()})",
        "ram_gb": _ram_gb(),
        "python": platform.python_version(),
        "gpu_name": gpu["name"] if gpu else None,
        "gpu_vram_mb": gpu["vram_mb"] if gpu else 0,
        "gpu_driver": gpu["driver"] if gpu else "",
        "cuda_available": cuda > 0,
        "cuda_devices": cuda,
        "supported_precisions": _precisions(cuda > 0),
    }


def _precisions(has_gpu: bool) -> list[str]:
    if has_gpu:
        return ["float16 (GPU)", "int8_float16 (GPU)", "int8 (CPU)"]
    return ["int8 (CPU)"]


_cached = None


def hardware_info() -> dict:
    global _cached
    if _cached is None:
        _cached = detect_hardware()
        log.info(f"Donanım: {_cached}")
    return _cached
