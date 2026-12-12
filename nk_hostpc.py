"""Swarm Hub v1.18.1.4 (test build): the "This PC" card - the computer Swarm Hub runs on.

Off by default (Settings → This PC). Nothing here needs administrator rights except the optional CPU temperature.

* **GPU** (NVIDIA): temperature, fan, power and load from ``nvidia-smi`` (installed with the NVIDIA driver). If
  nvidia-smi is not found or fails, the card says "unavailable".
* **CPU temperature** (optional, separate opt-in): read with the bundled LibreHardwareMonitor library
  (``hostpc/lhm/`` next to SwarmHub.exe, MPL-2.0). Windows only reads CPU sensors for programs started *as
  administrator*, and the library needs the PawnIO driver (installed separately). Otherwise: "unavailable".
* **Local miner**: nheqminer's API (start nheqminer with ``-a <port>``; enter that port here). Shows Sol/s and
  accepted / rejected shares (nheqminer reports them per minute; the totals are counted by Swarm Hub).
* **Alerts**: GPU temperature at or above a limit (default 83 °C), and the local miner going offline (no API answer
  for a while). Both go through the normal alert channels (banner, sound, toast, webhooks).

No addresses, worker names or file paths are stored or shown: only the port the user typed."""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import socket
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Optional

import nk_proc

LOG = logging.getLogger("autotune.minerhearth.hostpc")

HOST_NAME = "This PC"
NVSMI_FIELDS = ["index", "name", "temperature.gpu", "fan.speed", "power.draw", "power.limit", "utilization.gpu", "clocks.sm"]
NVSMI_CANDIDATES = [r"C:\Windows\System32\nvidia-smi.exe", r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe"]
LHM_DLL = "LibreHardwareMonitorLib.dll"
CPU_POLL_SEC = 30.0

LHM_SCRIPT = r"""param([string]$Lib)
$ErrorActionPreference = "Stop"
$o = [ordered]@{ok = $false; error = ""; sensors = @()}
try {
  Get-ChildItem -LiteralPath $Lib -Filter *.dll | ForEach-Object { try { [void][Reflection.Assembly]::LoadFrom($_.FullName) } catch {} }
  $c = New-Object LibreHardwareMonitor.Hardware.Computer
  $c.IsCpuEnabled = $true
  $c.Open()
  $list = @()
  foreach ($hw in $c.Hardware) {
    $hw.Update()
    foreach ($s in $hw.Sensors) {
      if ($s.SensorType -eq [LibreHardwareMonitor.Hardware.SensorType]::Temperature) {
        $v = $null; if ($s.Value -ne $null) { $v = [double]$s.Value }
        $list += [ordered]@{hw = [string]$hw.Name; name = [string]$s.Name; value = $v}
      }
    }
  }
  $c.Close()
  $o.ok = $true; $o.sensors = $list
} catch { $o.error = [string]$_.Exception.Message }
$o | ConvertTo-Json -Compress -Depth 4
"""


def default_settings() -> dict[str, Any]:
    return {"enabled": False, "gpu": True, "cpu_temp": False, "poll_sec": 15,
            "miner": {"enabled": False, "host": "127.0.0.1", "port": 0, "label": "Local miner (nheqminer)"},
            "alerts": {"gpu_hot_c": 83, "gpu_hot": True, "miner_offline": True, "offline_after_sec": 120}}


def _b(v: Any, d: bool) -> bool:
    if v is None:
        return d
    if isinstance(v, bool):
        return v
    return str(v).strip().lower() in {"1", "true", "yes", "on"}


def _i(v: Any, d: int, lo: int, hi: int) -> int:
    try:
        return max(lo, min(hi, int(float(v))))
    except (TypeError, ValueError):
        return d


def normalize_settings(raw: Any) -> dict[str, Any]:
    r = raw if isinstance(raw, dict) else {}
    d = default_settings()
    d["enabled"] = _b(r.get("enabled"), False)
    d["gpu"] = _b(r.get("gpu"), True)
    d["cpu_temp"] = _b(r.get("cpu_temp"), False)
    d["poll_sec"] = _i(r.get("poll_sec"), 15, 5, 300)
    m = r.get("miner") if isinstance(r.get("miner"), dict) else {}
    host = str(m.get("host") or "127.0.0.1").strip()[:100]
    d["miner"] = {"enabled": _b(m.get("enabled"), False),
                  "host": host if re.fullmatch(r"[A-Za-z0-9.:\-\[\]]+", host) else "127.0.0.1",
                  "port": _i(m.get("port"), 0, 0, 65535),
                  "label": re.sub(r"[<>\"'`]", "", str(m.get("label") or d["miner"]["label"]))[:40] or d["miner"]["label"]}
    a = r.get("alerts") if isinstance(r.get("alerts"), dict) else {}
    d["alerts"] = {"gpu_hot_c": _i(a.get("gpu_hot_c"), 83, 50, 105), "gpu_hot": _b(a.get("gpu_hot"), True),
                   "miner_offline": _b(a.get("miner_offline"), True), "offline_after_sec": _i(a.get("offline_after_sec"), 120, 30, 3600)}
    return d


# ---------------------------------------------------------------------------
# GPU: nvidia-smi
# ---------------------------------------------------------------------------
def find_nvidia_smi(which: Callable[[str], Optional[str]] = shutil.which, exists: Callable[[str], bool] = os.path.isfile) -> str:
    p = which("nvidia-smi")
    if p:
        return p
    if os.name == "nt":
        for c in NVSMI_CANDIDATES:
            if exists(c):
                return c
    return ""


def _nv_num(v: str) -> Optional[float]:
    v = (v or "").strip()
    if not v or v.startswith("[") or v.lower() in {"n/a", "not supported"}:
        return None
    try:
        return float(v)
    except ValueError:
        return None


def parse_nvidia_csv(text: str) -> list[dict[str, Any]]:
    out = []
    for line in str(text or "").splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < len(NVSMI_FIELDS):
            continue
        idx = _nv_num(parts[0])
        out.append({"index": int(idx) if idx is not None else len(out), "name": parts[1][:60],
                    "temp_c": _nv_num(parts[2]), "fan_pct": _nv_num(parts[3]), "power_w": _nv_num(parts[4]),
                    "power_limit_w": _nv_num(parts[5]), "util_pct": _nv_num(parts[6]), "clock_mhz": _nv_num(parts[7])})
    return out


def query_gpus(runner: Callable[..., Any] = nk_proc.run, smi: Optional[str] = None) -> dict[str, Any]:
    exe = find_nvidia_smi() if smi is None else smi
    if not exe:
        return {"state": "unavailable", "note": "nvidia-smi not found (it comes with the NVIDIA driver)", "gpus": []}
    try:
        cp = runner([exe, "--query-gpu=" + ",".join(NVSMI_FIELDS), "--format=csv,noheader,nounits"],
                    capture_output=True, text=True, timeout=10)
    except Exception as exc:  # noqa: BLE001
        return {"state": "unavailable", "note": f"nvidia-smi did not run ({exc.__class__.__name__})", "gpus": []}
    if getattr(cp, "returncode", 1) != 0:
        return {"state": "unavailable", "note": "nvidia-smi reported an error (no NVIDIA GPU or driver problem)", "gpus": []}
    gpus = parse_nvidia_csv(getattr(cp, "stdout", "") or "")
    if not gpus:
        return {"state": "unavailable", "note": "nvidia-smi found no GPU", "gpus": []}
    return {"state": "ok", "note": "", "gpus": gpus}


# ---------------------------------------------------------------------------
# CPU temperature: bundled LibreHardwareMonitor (opt-in, administrator)
# ---------------------------------------------------------------------------
def lhm_dir_candidates() -> list[Path]:
    out = []
    if getattr(sys, "frozen", False):
        out.append(Path(sys.executable).resolve().parent / "hostpc" / "lhm")
    out.append(Path(__file__).resolve().parent / "hostpc" / "lhm")
    try:
        out.append(Path.cwd() / "hostpc" / "lhm")
    except OSError:
        pass
    return out


def find_lhm_dir() -> Optional[Path]:
    for c in lhm_dir_candidates():
        if (c / LHM_DLL).is_file():
            return c
    return None


def is_admin() -> bool:
    if os.name != "nt":
        try:
            return os.geteuid() == 0  # type: ignore[attr-defined]
        except AttributeError:
            return False
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        return False


def pick_cpu_temp(sensors: list[dict[str, Any]]) -> tuple[Optional[float], str, str]:
    """(°C, sensor name, cpu name) from LHM temperature sensors: package / Tctl / Tdie first, else the hottest core."""
    vals = [s for s in sensors or [] if isinstance(s, dict) and isinstance(s.get("value"), (int, float)) and 0 < float(s["value"]) < 130]
    if not vals:
        return None, "", ""
    for pat in (r"package", r"tctl|tdie", r"core max", r"core average"):
        hit = [s for s in vals if re.search(pat, str(s.get("name") or ""), re.I)]
        if hit:
            s = max(hit, key=lambda x: float(x["value"]))
            return float(s["value"]), str(s.get("name") or ""), str(s.get("hw") or "")[:60]
    s = max(vals, key=lambda x: float(x["value"]))
    return float(s["value"]), str(s.get("name") or ""), str(s.get("hw") or "")[:60]


def query_cpu(script_dir: Optional[Path], runner: Callable[..., Any] = nk_proc.run, admin: Optional[bool] = None,
              lib: Optional[Path] = None, windows: Optional[bool] = None) -> dict[str, Any]:
    win = (os.name == "nt") if windows is None else windows
    if not win:
        return {"state": "unavailable", "note": "CPU temperature is only read on Windows", "temp_c": None}
    lib = find_lhm_dir() if lib is None else lib
    if not lib:
        return {"state": "unavailable", "note": "LibreHardwareMonitor library not found (hostpc\\lhm comes with the portable zip)", "temp_c": None}
    if not (is_admin() if admin is None else admin):
        return {"state": "unavailable", "note": "needs Swarm Hub started as administrator", "temp_c": None}
    if not script_dir:
        return {"state": "unavailable", "note": "no userdata folder", "temp_c": None}
    try:
        script_dir.mkdir(parents=True, exist_ok=True)
        sp = script_dir / "hostpc_lhm.ps1"
        if not sp.exists() or sp.read_text(encoding="utf-8", errors="replace") != LHM_SCRIPT:
            sp.write_text(LHM_SCRIPT, encoding="utf-8")
        cp = runner(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(sp), "-Lib", str(lib)],
                    capture_output=True, text=True, timeout=25)
        data = json.loads((getattr(cp, "stdout", "") or "").strip() or "{}")
    except Exception as exc:  # noqa: BLE001
        return {"state": "unavailable", "note": f"CPU sensor read failed ({exc.__class__.__name__})", "temp_c": None}
    if not isinstance(data, dict) or not data.get("ok"):
        err = (data or {}).get("error") if isinstance(data, dict) else None
        if not err:
            return {"state": "unavailable", "note": "CPU sensor library gave no answer (it needs Windows PowerShell 5.1 and .NET Framework 4.7.2 or newer)", "temp_c": None}
        return {"state": "unavailable", "note": "CPU sensor library error: " + str(err)[:160], "temp_c": None}
    sensors = data.get("sensors")
    if isinstance(sensors, dict):
        sensors = [sensors]
    t, sname, cname = pick_cpu_temp(sensors if isinstance(sensors, list) else [])
    if t is None:
        return {"state": "unavailable", "note": "no CPU temperature readings (the PawnIO driver is missing or blocked)", "temp_c": None}
    return {"state": "ok", "note": "", "temp_c": round(t, 1), "sensor": sname[:40], "cpu_name": cname}


# ---------------------------------------------------------------------------
# Local miner: nheqminer API (-a <port>)
# ---------------------------------------------------------------------------
def query_nheqminer(host: str, port: int, timeout: float = 3.0,
                    connect: Callable[..., Any] = socket.create_connection) -> dict[str, Any]:
    """{"ok", "sols", "ips", "accepted_pm", "rejected_pm", "error"} from nheqminer's 'status' request."""
    try:
        with connect((host, int(port)), timeout=timeout) as sk:
            sk.settimeout(timeout)
            sk.sendall(b"status\n")
            buf = b""
            while b"\n" not in buf and len(buf) < 65536:
                chunk = sk.recv(4096)
                if not chunk:
                    break
                buf += chunk
    except (OSError, ValueError) as exc:
        return {"ok": False, "error": "no answer from the miner API" + (" (connection refused)" if isinstance(exc, ConnectionRefusedError) else "")}
    try:
        data = json.loads(buf.split(b"\n", 1)[0].decode("utf-8", "replace"))
        res = data.get("result") or {}
        return {"ok": True, "sols": float(res.get("speed_sps") or 0.0), "ips": float(res.get("speed_ips") or 0.0),
                "accepted_pm": max(0.0, float(res.get("accepted_per_minute") or 0.0)),
                "rejected_pm": max(0.0, float(res.get("rejected_per_minute") or 0.0)),
                "interval_sec": res.get("interval_seconds"), "error": ""}
    except (ValueError, AttributeError, TypeError):
        return {"ok": False, "error": "the miner API answered something unexpected (is this nheqminer's -a port?)"}


# ---------------------------------------------------------------------------
# Monitor
# ---------------------------------------------------------------------------
class HostPCMonitor:
    def __init__(self, ud: Optional[Path], settings_fn: Callable[[], dict[str, Any]],
                 alert: Optional[Callable[[str, str, str, str, bool], Any]] = None, clock: Callable[[], float] = time.time,
                 gpu_fn: Optional[Callable[[], dict[str, Any]]] = None, cpu_fn: Optional[Callable[[], dict[str, Any]]] = None,
                 miner_fn: Optional[Callable[[str, int], dict[str, Any]]] = None):
        self.ud = Path(ud) if ud else None
        self.settings_fn = settings_fn
        self.alert = alert
        self.clock = clock
        self.gpu_fn = gpu_fn or query_gpus
        self.cpu_fn = cpu_fn or (lambda: query_cpu(self.ud))
        self.miner_fn = miner_fn or (lambda h, p: query_nheqminer(h, p))
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self.gpu: dict[str, Any] = {"state": "off", "note": "", "gpus": []}
        self.cpu: dict[str, Any] = {"state": "off", "note": "", "temp_c": None}
        self.miner: dict[str, Any] = {"configured": False}
        self.ts = 0.0
        self._last_poll = 0.0
        self._last_cpu = 0.0
        self._gpu_hot: set[int] = set()
        self._m_last_ok = 0.0
        self._m_first_try = 0.0
        self._m_offline_alerted = False
        self._m_was_online = False
        self._m_acc = 0.0
        self._m_rej = 0.0
        self._m_last_ts = 0.0
        self._m_key: tuple[str, int] = ("", 0)

    def start(self) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self._loop, name="mh-hostpc", daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()

    def wake(self) -> None:
        self._last_poll = 0.0
        self._last_cpu = 0.0
        self._wake.set()

    def _loop(self) -> None:
        time.sleep(3.0)
        while not self._stop.is_set():
            try:
                self.tick()
            except Exception:  # noqa: BLE001
                LOG.exception("This PC monitor failed")
            self._wake.wait(5.0)
            self._wake.clear()

    def _emit(self, kind: str, level: str, title: str, message: str, sound: bool = True) -> None:
        if self.alert is not None:
            try:
                self.alert(kind, level, title, message, sound)
            except Exception:  # noqa: BLE001
                LOG.exception("This PC alert failed")

    def tick(self, now: Optional[float] = None, force: bool = False) -> None:
        now = self.clock() if now is None else now
        s = normalize_settings(self.settings_fn())
        if not s["enabled"]:
            with self._lock:
                self.gpu = {"state": "off", "note": "", "gpus": []}
                self.cpu = {"state": "off", "note": "", "temp_c": None}
                self.miner = {"configured": False}
            self._gpu_hot.clear()
            self._m_first_try = 0.0
            return
        if not force and now - self._last_poll < s["poll_sec"]:
            return
        self._last_poll = now
        gpu = self.gpu_fn() if s["gpu"] else {"state": "off", "note": "", "gpus": []}
        cpu = self.cpu
        if not s["cpu_temp"]:
            cpu = {"state": "off", "note": "", "temp_c": None}
        elif force or now - self._last_cpu >= CPU_POLL_SEC or cpu.get("state") == "off":
            self._last_cpu = now
            cpu = self.cpu_fn()
        miner = self._poll_miner(s, now)
        self._gpu_alerts(gpu, s, now)
        with self._lock:
            self.gpu, self.cpu, self.miner, self.ts = gpu, cpu, miner, now

    def _gpu_alerts(self, gpu: dict[str, Any], s: dict[str, Any], now: float) -> None:
        lim = float(s["alerts"]["gpu_hot_c"])
        for g in gpu.get("gpus") or []:
            t = g.get("temp_c")
            idx = int(g.get("index") or 0)
            g["hot"] = bool(t is not None and t >= lim)
            if t is None:
                continue
            if t >= lim and idx not in self._gpu_hot:
                self._gpu_hot.add(idx)
                if s["alerts"]["gpu_hot"]:
                    self._emit("hostpc_gpu_hot", "problem", f"{HOST_NAME}: GPU is hot",
                               f"GPU {idx} ({g.get('name') or 'NVIDIA'}) is at {t:.0f} °C (alert at {lim:.0f} °C). Check its fans and airflow, "
                               "or lower the GPU miner's load.")
            elif t <= lim - 5 and idx in self._gpu_hot:
                self._gpu_hot.discard(idx)
                if s["alerts"]["gpu_hot"]:
                    self._emit("hostpc_gpu_ok", "info", f"{HOST_NAME}: GPU cooled down", f"GPU {idx} is back to {t:.0f} °C.", False)

    def _poll_miner(self, s: dict[str, Any], now: float) -> dict[str, Any]:
        m = s["miner"]
        if not (m["enabled"] and m["port"]):
            self._m_first_try = 0.0
            self._m_was_online = False
            self._m_offline_alerted = False
            return {"configured": False, "label": m["label"], "note": "" if not m["enabled"] else "enter nheqminer's API port (-a)"}
        key = (m["host"], int(m["port"]))
        if key != self._m_key:  # new target: start counting again
            self._m_key = key
            self._m_acc = self._m_rej = 0.0
            self._m_last_ts = 0.0
            self._m_last_ok = 0.0
            self._m_first_try = now
            self._m_was_online = False
            self._m_offline_alerted = False
        if not self._m_first_try:
            self._m_first_try = now
        r = self.miner_fn(m["host"], int(m["port"]))
        out: dict[str, Any] = {"configured": True, "label": m["label"], "port": int(m["port"]),
                               "host_local": m["host"] in {"127.0.0.1", "localhost", "::1"}}
        if r.get("ok"):
            if self._m_last_ts and self._m_was_online:
                dt = max(0.0, min(600.0, now - self._m_last_ts))
                self._m_acc += float(r.get("accepted_pm") or 0.0) * dt / 60.0
                self._m_rej += float(r.get("rejected_pm") or 0.0) * dt / 60.0
            self._m_last_ts = now
            if self._m_offline_alerted and s["alerts"]["miner_offline"]:
                self._emit("hostpc_miner_online", "info", f"{HOST_NAME}: {m['label']} is back", "The local miner answers again.", False)
            self._m_offline_alerted = False
            self._m_was_online = True
            self._m_last_ok = now
            out.update(online=True, sols=round(float(r.get("sols") or 0.0), 2), ips=round(float(r.get("ips") or 0.0), 2),
                       accepted_pm=round(float(r.get("accepted_pm") or 0.0), 2), rejected_pm=round(float(r.get("rejected_pm") or 0.0), 2),
                       accepted_est=int(round(self._m_acc)), rejected_est=int(round(self._m_rej)), last_ok_ts=now, error="")
            return out
        self._m_last_ts = 0.0
        since = self._m_last_ok or self._m_first_try
        out.update(online=False, error=str(r.get("error") or "no answer"), last_ok_ts=self._m_last_ok or None,
                   accepted_est=int(round(self._m_acc)), rejected_est=int(round(self._m_rej)))
        if now - since >= s["alerts"]["offline_after_sec"] and not self._m_offline_alerted:
            self._m_offline_alerted = True
            if s["alerts"]["miner_offline"]:
                what = "stopped answering" if self._m_was_online else "is not answering"
                self._emit("hostpc_miner_offline", "problem", f"{HOST_NAME}: {m['label']} is offline",
                           f"The local miner {what} on port {int(m['port'])} for {int(now - since)} s. Is it still running, "
                           f"and was it started with -a {int(m['port'])}?")
        return out

    def public_status(self) -> dict[str, Any]:
        s = normalize_settings(self.settings_fn())
        with self._lock:
            return {"enabled": s["enabled"], "ts": self.ts, "gpu": dict(self.gpu), "gpus": [dict(g) for g in self.gpu.get("gpus") or []],
                    "cpu": dict(self.cpu), "miner": dict(self.miner), "gpu_hot_c": s["alerts"]["gpu_hot_c"]}
