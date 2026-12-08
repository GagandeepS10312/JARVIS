import os
from dotenv import load_dotenv

load_dotenv()

ASSISTANT_NAME = "jarvis"
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

# Preferred IDE: "vscode", "cursor", or "antigravity"
PREFERRED_IDE = os.environ.get("PREFERRED_IDE", "vscode")

# ---------------------------------------------------------------------------
#  System profile & lite mode
#  JARVIS_LITE=auto (default) -> lite on machines with <= 16 GB RAM
#  JARVIS_LITE=1 -> always lite      JARVIS_LITE=0 -> full (S-BERT on torch + Llama 3 router)
# ---------------------------------------------------------------------------
def total_ram_gb():
    """Physical RAM in GB on macOS / Linux / Windows (0 if unknown)."""
    try:
        if hasattr(os, "sysconf") and "SC_PHYS_PAGES" in os.sysconf_names:
            return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024 ** 3
    except (ValueError, OSError):
        pass
    try:
        import platform, subprocess
        if platform.system() == "Darwin":
            out = subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, timeout=2)
            return int(out.stdout.strip()) / 1024 ** 3
        if platform.system() == "Windows":
            import ctypes

            class _MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
            ms = _MS(); ms.dwLength = ctypes.sizeof(_MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms))
            return ms.ullTotalPhys / 1024 ** 3
    except Exception:
        pass
    return 0.0


def cpu_threads():
    """Threads to give local models: half the cores (min 2) so the UI stays responsive."""
    return max(2, (os.cpu_count() or 4) // 2)


def is_lite_mode():
    v = os.environ.get("JARVIS_LITE", "auto").strip().lower()
    if v in ("1", "true", "yes", "on"):
        return True
    if v in ("0", "false", "no", "off"):
        return False
    ram = total_ram_gb()
    return ram == 0 or ram <= 16.5


LITE_MODE = is_lite_mode()
