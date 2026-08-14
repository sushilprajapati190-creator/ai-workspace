"""Real system resource metrics via psutil and (optionally) nvidia-smi."""
import shutil
import subprocess

try:
    import psutil
except ImportError:
    psutil = None


def _gpu():
    exe = shutil.which("nvidia-smi")
    if not exe:
        return {"available": False, "reason": "nvidia-smi not found (no NVIDIA GPU detected in this environment)"}
    try:
        out = subprocess.run(
            [exe, "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=5)
        if out.returncode != 0:
            return {"available": False, "reason": "nvidia-smi query failed"}
        gpus = []
        for line in out.stdout.strip().splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 5:
                gpus.append({
                    "name": parts[0], "utilization_pct": float(parts[1]),
                    "vram_used_mb": float(parts[2]), "vram_total_mb": float(parts[3]),
                    "vram_pct": round(float(parts[2]) / float(parts[3]) * 100, 1) if float(parts[3]) else 0,
                    "temperature_c": float(parts[4]),
                })
        return {"available": True, "gpus": gpus}
    except Exception as e:
        return {"available": False, "reason": str(e)}


def system_metrics():
    if not psutil:
        return {"available": False, "reason": "psutil not installed"}
    vm = psutil.virtual_memory()
    return {
        "available": True,
        "cpu": {
            "percent": psutil.cpu_percent(interval=0.15),
            "cores_physical": psutil.cpu_count(logical=False),
            "cores_logical": psutil.cpu_count(logical=True),
        },
        "ram": {
            "total_gb": round(vm.total / 1e9, 2),
            "used_gb": round(vm.used / 1e9, 2),
            "available_gb": round(vm.available / 1e9, 2),
            "percent": vm.percent,
        },
        "gpu": _gpu(),
        "memory_pressure": "high" if vm.percent > 85 else "medium" if vm.percent > 65 else "low",
    }
