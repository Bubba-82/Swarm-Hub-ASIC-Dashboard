"""Swarm Hub v1.18.0: find the mining pool that uses a node, and read its statistics (stdlib only).

When Node Monitoring watches a Bitcoin-style node, Swarm Hub looks for a ckpool (solo or pooled) that gets
its work from that node, so the node card can show the machines mining on it and their total hashrate:

1. Docker: running containers whose image or name looks like ckpool are inspected (read only: ``docker ps``,
   ``docker inspect``, and ``docker cp <container>:<file> -`` to read a file; nothing is started, stopped or changed).
   Through the docker command (Windows / Linux / macOS) or, without it, the Docker Engine socket
   (/var/run/docker.sock on Linux). The container's ckpool.conf is read for its ``btcd`` node addresses and
   ``logdir``; a pool whose btcd port (and host: 127.0.0.1, localhost, host.docker.internal, the Docker
   bridge, this PC's own addresses, or the node's address) matches the node's RPC port belongs to the node.
2. Common folders when ckpool runs without Docker (~/ckpool, /opt/ckpool, /var/log/ckpool, C:\\ckpool, ...).
3. A folder set by hand on the node ("Pool log folder"), when 1 and 2 find nothing.

Read from ckpool's log folder: ``pool/pool.status`` (users, workers, idle, hashrate 1m ... 7d, shares per second,
accepted / rejected, best share, round progress), ``users/<user>`` (per user and per worker hashrate, last share,
best share) and the tail of ``<name>.log`` (blocks the pool solved).

Never shown to a browser or written to a log: ckpool's ``pass`` / ``auth`` (the node's RPC credentials), the pool
signature and payout address from ckpool.conf, or any container environment variable. Payout addresses that
ckpool uses as user names are shortened (``ecash:qr12…ab34``)."""
from __future__ import annotations

import io
import json
import logging
import os
import re
import shutil
import socket
import tarfile
import threading
import time
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Optional

LOG = logging.getLogger("autotune.minerhearth.poolstats")

SUFFIX = {"": 1.0, "K": 1e3, "M": 1e6, "G": 1e9, "T": 1e12, "P": 1e15, "E": 1e18, "Z": 1e21}
HASHRATE_KEYS = ("hashrate1m", "hashrate5m", "hashrate15m", "hashrate1hr", "hashrate6hr", "hashrate1d", "hashrate7d")
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1", "[::1]", "0.0.0.0", "host.docker.internal", "gateway.docker.internal",
               "172.17.0.1", "host-gateway"}
POOL_WORDS = ("ckpool", "ckproxy", "ckpassthrough", "cksolo", "solo-pool", "solopool")
DETECT_EVERY_SEC = 600.0
ACTIVE_WORKER_SEC = 600
MAX_READ = 4 * 1024 * 1024
MAX_WORKERS_SHOWN = 50
DOCKER_TIMEOUT = 8.0

RunFn = Callable[[list, float], tuple]  # (cmd, timeout) -> (returncode, stdout bytes)


# ---------------------------------------------------------------------------
# ckpool formats
# ---------------------------------------------------------------------------
def parse_hashrate(v: Any) -> Optional[float]:
    """ckpool hashrate text ("1.23T", "456G", "0") to hashes per second."""
    if isinstance(v, (int, float)):
        return float(v)
    m = re.fullmatch(r"\s*([0-9]+(?:\.[0-9]+)?)\s*([KMGTPEZ]?)(?:H/?s)?\s*", str(v or ""), re.I)
    if not m:
        return None
    return float(m.group(1)) * SUFFIX[m.group(2).upper()]


def fmt_hashrate(hs: Optional[float]) -> str:
    if hs is None:
        return ""
    for suf, mul in (("EH/s", 1e18), ("PH/s", 1e15), ("TH/s", 1e12), ("GH/s", 1e9), ("MH/s", 1e6), ("kH/s", 1e3)):
        if hs >= mul:
            return f"{hs / mul:.2f} {suf}"
    return f"{hs:.0f} H/s"


def _num(v: Any) -> Optional[float]:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def parse_pool_status(text: str) -> dict[str, Any]:
    """ckpool logs/pool/pool.status: one JSON object per line (users/workers, hashrates, shares)."""
    raw: dict[str, Any] = {}
    for line in (text or "").splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if isinstance(obj, dict):
            for k, v in obj.items():
                raw.setdefault(k, v)
    if not raw:
        raise ValueError("not a ckpool pool.status file")
    out: dict[str, Any] = {
        "runtime_sec": _num(raw.get("runtime")), "lastupdate": _num(raw.get("lastupdate")),
        "users": _num(raw.get("Users")), "workers": _num(raw.get("Workers")), "idle": _num(raw.get("Idle")),
        "disconnected": _num(raw.get("Disconnected")),
        "hashrate": {k[8:]: parse_hashrate(raw[k]) for k in HASHRATE_KEYS if k in raw},
        "round_pct": _num(raw.get("diff")), "accepted": _num(raw.get("accepted")), "rejected": _num(raw.get("rejected")),
        "bestshare": _num(raw.get("bestshare")), "sps1m": _num(raw.get("SPS1m")), "sps1h": _num(raw.get("SPS1h")),
    }
    for k in ("users", "workers", "idle", "disconnected", "runtime_sec", "lastupdate", "accepted", "rejected", "bestshare"):
        if out[k] is not None:
            out[k] = int(out[k])
    return out


def short_user(u: str) -> str:
    """Shorten a payout address used as a ckpool user name; keep short names as they are."""
    u = str(u or "")
    pre, _, rest = u.rpartition(":")
    body = rest if pre else u
    if len(body) > 20 and re.fullmatch(r"[A-Za-z0-9]+", body):
        return (pre + ":" if pre else "") + body[:4] + "…" + body[-4:]
    return u[:40]


def parse_user_file(text: str, now: float) -> dict[str, Any]:
    """ckpool logs/users/<user>: the user's hashrates and a "worker" list."""
    d = json.loads(text)
    if not isinstance(d, dict):
        raise ValueError("not a ckpool user file")
    workers = []
    for w in d.get("worker") or []:
        if not isinstance(w, dict):
            continue
        name = str(w.get("workername") or "")
        _user, dot, wname = name.partition(".")
        last = _num(w.get("lastshare"))
        workers.append({"name": (wname[:60] or "(default)") if dot else "(default)",
                        "hashrate_1m": parse_hashrate(w.get("hashrate1m")), "hashrate_5m": parse_hashrate(w.get("hashrate5m")),
                        "hashrate_1h": parse_hashrate(w.get("hashrate1hr")), "hashrate_1d": parse_hashrate(w.get("hashrate1d")),
                        "lastshare": int(last) if last else None, "active": bool(last and now - last <= ACTIVE_WORKER_SEC),
                        "bestshare": _num(w.get("bestshare")), "shares": _num(w.get("shares"))})
    last = _num(d.get("lastshare"))
    return {"hashrate_1m": parse_hashrate(d.get("hashrate1m")), "hashrate_5m": parse_hashrate(d.get("hashrate5m")),
            "hashrate_1h": parse_hashrate(d.get("hashrate1hr")), "hashrate_1d": parse_hashrate(d.get("hashrate1d")),
            "lastshare": int(last) if last else None, "bestshare": _num(d.get("bestshare")), "bestever": _num(d.get("bestever")),
            "workers_count": int(_num(d.get("workers")) or len(workers)), "worker_list": workers}


def _strip_json_comments(text: str) -> str:
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
            out.append(c)
        elif text.startswith("//", i) or c == "#":
            while i < n and text[i] != "\n":
                i += 1
            continue
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        else:
            out.append(c)
        i += 1
    return re.sub(r",(\s*[}\]])", r"\1", "".join(out))


def parse_ckpool_conf(text: str) -> dict[str, Any]:
    """ckpool.conf (JSON). Keeps only what Swarm Hub needs: never the RPC auth / pass, btcsig or btcaddress."""
    try:
        d = json.loads(text)
    except ValueError:
        d = json.loads(_strip_json_comments(text))
    if not isinstance(d, dict):
        raise ValueError("ckpool.conf is not a JSON object")
    btcd = []
    for b in d.get("btcd") or []:
        if isinstance(b, dict) and b.get("url"):
            host, port = split_hostport(str(b["url"]))
            if port:
                btcd.append({"host": host, "port": port})
    servers = d.get("serverurl") or []
    servers = [servers] if isinstance(servers, str) else [str(s) for s in servers if isinstance(s, (str, int))]
    return {"btcd": btcd, "logdir": str(d.get("logdir") or "logs"), "serverurl": servers[:8],
            "mindiff": _num(d.get("mindiff")), "startdiff": _num(d.get("startdiff"))}


def split_hostport(url: str) -> tuple[str, Optional[int]]:
    u = re.sub(r"^[a-z+]+://", "", url.strip(), flags=re.I).split("/")[0]
    if "@" in u:
        u = u.rsplit("@", 1)[1]
    m = re.fullmatch(r"\[([0-9A-Fa-f:]+)\]:(\d+)", u) or re.fullmatch(r"([^:]+):(\d+)", u)
    if not m:
        return u.lower(), None
    return m.group(1).lower(), int(m.group(2))


BLOCK_RE = re.compile(r"^\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)[^\]]*\].*Solved and confirmed block(?: (\d+))?", re.M)


# v1.18.1.7: ckpool logs this on every new block template ("Block hash changed to 0000..."); the last one is the marker
# Swarm Hub uses to tell whether the pool keeps getting new work from its node.
BLOCKCHG_RE = re.compile(r"Block hash changed to ([0-9a-fA-F]{16,64})")


def parse_blocks(log_tail: str) -> dict[str, Any]:
    chg = BLOCKCHG_RE.findall(log_tail or "")
    extra: dict[str, Any] = {"work_marker": chg[-1][-24:], "work_changes": len(chg)} if chg else {}
    found = BLOCK_RE.findall(log_tail or "")
    if not found:
        return dict({"blocks_found": 0}, **extra)
    ts, height = found[-1]
    return dict({"blocks_found": len(found), "last_block_time": ts, "last_block_height": int(height) if height else None}, **extra)


# ---------------------------------------------------------------------------
# Matching a pool to a node
# ---------------------------------------------------------------------------
def local_addresses() -> set[str]:
    out = set(LOCAL_HOSTS)
    try:
        name = socket.gethostname()
        out.add(name.lower())
        for a in socket.gethostbyname_ex(name)[2]:
            out.add(a)
    except OSError:
        pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("192.0.2.1", 9))  # no packet is sent; picks the LAN address
            out.add(s.getsockname()[0])
        finally:
            s.close()
    except OSError:
        pass
    return out


def match_score(node_host: str, node_port: int, btcd: list[dict[str, Any]], local: set[str]) -> int:
    """3 = same host and port, 2 = both on this PC and same port, 1 = same port only (e.g. a Docker network name)."""
    nh = str(node_host or "").lower().strip("[]")
    best = 0
    for b in btcd:
        if int(b.get("port") or 0) != int(node_port or 0):
            continue
        bh = str(b.get("host") or "").lower().strip("[]")
        if bh == nh:
            best = max(best, 3)
        elif bh in local and nh in local:
            best = max(best, 2)
        else:
            best = max(best, 1)
    return best


# ---------------------------------------------------------------------------
# Docker (read only)
# ---------------------------------------------------------------------------
def _docker_exe() -> Optional[str]:
    exe = shutil.which("docker")
    if exe:
        return exe
    for p in (r"C:\Program Files\Docker\Docker\resources\bin\docker.exe", "/usr/local/bin/docker", "/usr/bin/docker",
              "/opt/homebrew/bin/docker"):
        if os.path.isfile(p):
            return p
    return None


def default_run(cmd: list, timeout: float) -> tuple[int, bytes]:
    import subprocess

    import nk_proc
    try:
        r = nk_proc.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout)
        return r.returncode, (r.stdout or b"")[: MAX_READ * 2]
    except (OSError, subprocess.SubprocessError):
        return -1, b""


class _UnixHTTP:
    """Minimal HTTP/1.0 GET over the Docker Engine unix socket."""

    def __init__(self, path: str, timeout: float = DOCKER_TIMEOUT):
        self.path, self.timeout = path, timeout

    def get(self, url: str) -> tuple[int, bytes]:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)  # type: ignore[attr-defined]
        s.settimeout(self.timeout)
        try:
            s.connect(self.path)
            s.sendall(f"GET {url} HTTP/1.0\r\nHost: docker\r\n\r\n".encode())
            buf = bytearray()
            while len(buf) < MAX_READ * 2:
                chunk = s.recv(65536)
                if not chunk:
                    break
                buf += chunk
        finally:
            s.close()
        head, _, body = bytes(buf).partition(b"\r\n\r\n")
        try:
            status = int(head.split(b" ", 2)[1])
        except (IndexError, ValueError):
            status = 0
        return status, body


class Docker:
    """Read-only Docker access through the CLI or the Engine socket. Every method returns empty results when
    Docker isn't installed, isn't running or isn't reachable (e.g. inside the Umbrel container)."""

    def __init__(self, run: Optional[RunFn] = None, exe: Optional[str] = None, socket_path: str = "/var/run/docker.sock",
                 http: Optional[Any] = None):
        self.run = run or default_run
        self.exe = exe if exe is not None else _docker_exe()
        self.http = http
        if self.http is None and not self.exe and hasattr(socket, "AF_UNIX") and os.path.exists(socket_path):
            self.http = _UnixHTTP(socket_path)
        self.error = ""

    @property
    def available(self) -> bool:
        return bool(self.exe or self.http)

    def containers(self) -> list[dict[str, Any]]:
        if self.exe:
            rc, out = self.run([self.exe, "ps", "--no-trunc", "--format", "{{json .}}"], DOCKER_TIMEOUT)
            if rc != 0:
                self.error = "Docker isn't running (or this user may not use it)"
                return []
            res = []
            for line in out.decode("utf-8", "replace").splitlines():
                try:
                    c = json.loads(line)
                except ValueError:
                    continue
                if isinstance(c, dict) and c.get("ID"):
                    res.append({"id": str(c["ID"]), "name": str(c.get("Names") or "").split(",")[0], "image": str(c.get("Image") or "")})
            return res
        if self.http:
            try:
                st, body = self.http.get("/containers/json")
                arr = json.loads(body) if st == 200 else []
            except (OSError, ValueError):
                self.error = "the Docker socket did not answer"
                return []
            return [{"id": str(c.get("Id")), "name": str((c.get("Names") or [""])[0]).lstrip("/"), "image": str(c.get("Image") or "")}
                    for c in arr if isinstance(c, dict) and c.get("Id")]
        self.error = "Docker not found on this computer"
        return []

    def inspect(self, cid: str) -> dict[str, Any]:
        """Only the parts needed (mounts, command, working folder); environment variables are dropped here."""
        d: Any = None
        if self.exe:
            rc, out = self.run([self.exe, "inspect", "--type", "container", cid], DOCKER_TIMEOUT)
            if rc == 0:
                try:
                    d = (json.loads(out) or [None])[0]
                except (ValueError, IndexError):
                    d = None
        elif self.http:
            try:
                st, body = self.http.get(f"/containers/{cid}/json")
                d = json.loads(body) if st == 200 else None
            except (OSError, ValueError):
                d = None
        if not isinstance(d, dict):
            return {}
        cfg = d.get("Config") or {}
        args = [str(x) for x in (cfg.get("Entrypoint") or [])] + [str(x) for x in (cfg.get("Cmd") or [])]
        if not args:
            args = [str(d.get("Path") or "")] + [str(x) for x in (d.get("Args") or [])]
        return {"id": cid, "name": str(d.get("Name") or "").lstrip("/"), "image": str(cfg.get("Image") or ""),
                "args": args[:40], "workdir": str(cfg.get("WorkingDir") or "/"),
                "mounts": [{"source": str(m.get("Source") or ""), "dest": str(m.get("Destination") or ""), "type": str(m.get("Type") or "")}
                           for m in (d.get("Mounts") or []) if isinstance(m, dict)]}

    def read_files(self, cid: str, path: str) -> dict[str, bytes]:
        """``docker cp <id>:<path> -`` (a tar stream): {relative name: bytes}. Read only."""
        data = b""
        if self.exe:
            rc, out = self.run([self.exe, "cp", f"{cid}:{path}", "-"], DOCKER_TIMEOUT)
            data = out if rc == 0 else b""
        elif self.http:
            try:
                from urllib.parse import quote
                st, body = self.http.get(f"/containers/{cid}/archive?path={quote(path)}")
                data = body if st == 200 else b""
            except OSError:
                data = b""
        if not data:
            return {}
        out: dict[str, bytes] = {}
        try:
            with tarfile.open(fileobj=io.BytesIO(data[: MAX_READ * 2])) as tf:
                for m in tf.getmembers():
                    if m.isfile() and m.size <= MAX_READ:
                        f = tf.extractfile(m)
                        if f is not None:
                            out[m.name] = f.read()
        except (tarfile.TarError, EOFError, OSError):
            return {}
        return out


def looks_like_pool(c: dict[str, Any]) -> bool:
    t = (c.get("name", "") + " " + c.get("image", "")).lower()
    return any(w in t for w in POOL_WORDS)


def host_path(container_path: str, mounts: list[dict[str, Any]]) -> Optional[str]:
    """Map a path inside a container to the host folder of the bind mount / volume that holds it."""
    p = str(PurePosixPath(container_path))
    best = None
    for m in mounts:
        dest = str(PurePosixPath(m.get("dest") or "/")) if m.get("dest") else ""
        if not dest:
            continue
        if p == dest or p.startswith(dest.rstrip("/") + "/"):
            if best is None or len(dest) > len(best[0]):
                best = (dest, m.get("source") or "")
    if not best or not best[1]:
        return None
    rest = p[len(best[0]):].lstrip("/")
    return _windows_source(best[1]) + (("/" + rest) if rest else "")


def _windows_source(src: str) -> str:
    """Docker Desktop shows Windows folders as /run/desktop/mnt/host/c/... or /host_mnt/c/...."""
    m = re.match(r"^/(?:run/desktop/mnt/host|host_mnt|mnt/host)/([a-zA-Z])(/.*)?$", src)
    if m and os.name == "nt":
        return f"{m.group(1).upper()}:{(m.group(2) or '/')}".replace("/", "\\")
    return src


def _container_conf_path(info: dict[str, Any]) -> str:
    args = info.get("args") or []
    for i, a in enumerate(args):
        if a in {"-c", "--config"} and i + 1 < len(args):
            return _abs_in(args[i + 1], info.get("workdir") or "/")
        if a.startswith("--config="):
            return _abs_in(a.split("=", 1)[1], info.get("workdir") or "/")
    for m in info.get("mounts") or []:
        if m.get("dest", "").endswith(".conf") and "ck" in m.get("dest", "").lower():
            return m["dest"]
    return _abs_in("ckpool.conf", info.get("workdir") or "/")


def _abs_in(p: str, workdir: str) -> str:
    return p if p.startswith("/") else str(PurePosixPath(workdir or "/") / p)


# ---------------------------------------------------------------------------
# Readers: a pool found in a container or in a folder
# ---------------------------------------------------------------------------
class PoolSource:
    """Where a pool's files are: a host folder (``logdir``) and/or a container to read them from."""

    def __init__(self, kind: str, label: str, logdir: str = "", container: str = "", c_logdir: str = "",
                 conf: Optional[dict[str, Any]] = None, docker: Optional[Docker] = None):
        self.kind, self.label, self.logdir, self.container, self.c_logdir = kind, label, logdir, container, c_logdir
        self.conf = conf or {}
        self.docker = docker

    def read(self, rel: str) -> Optional[bytes]:
        if self.logdir:
            p = Path(self.logdir) / rel
            try:
                if p.is_file():
                    with open(p, "rb") as f:
                        return f.read(MAX_READ)
            except OSError:
                pass
        if self.container and self.docker:
            files = self.docker.read_files(self.container, str(PurePosixPath(self.c_logdir) / rel))
            if files:
                return next(iter(files.values()))
        return None

    def read_users(self) -> dict[str, bytes]:
        if self.logdir and (Path(self.logdir) / "users").is_dir():
            out = {}
            try:
                for f in sorted(Path(self.logdir, "users").iterdir())[:200]:
                    if f.is_file() and f.stat().st_size <= MAX_READ:
                        out[f.name] = f.read_bytes()
            except OSError:
                pass
            return out
        if self.container and self.docker:
            files = self.docker.read_files(self.container, str(PurePosixPath(self.c_logdir) / "users"))
            return {PurePosixPath(k).name: v for k, v in list(files.items())[:200]}
        return {}

    def log_tail(self, nbytes: int = 512 * 1024) -> str:
        if not self.logdir:
            return ""
        try:
            logs = sorted(Path(self.logdir).glob("*.log"), key=lambda p: p.stat().st_size, reverse=True)
            if not logs:
                return ""
            with open(logs[0], "rb") as f:
                f.seek(max(0, logs[0].stat().st_size - nbytes))
                return f.read(nbytes).decode("utf-8", "replace")
        except OSError:
            return ""


def resolve_folder(folder: str) -> Optional[str]:
    """A ckpool log folder from what a person typed: the logs folder, its pool/ folder or pool.status itself."""
    p = Path(os.path.expandvars(os.path.expanduser(str(folder or "").strip().strip('"'))))
    if not str(folder or "").strip():
        return None
    cands = [p, p.parent.parent] if p.name == "pool.status" else [p, p.parent, p / "logs"]
    for c in cands:
        try:
            if (c / "pool" / "pool.status").is_file():
                return str(c)
        except OSError:
            continue
    return None


def common_folders() -> list[str]:
    home = Path.home()
    c = [home / "ckpool" / "logs", home / "ckpool" / "src" / "logs", home / "ckpool-solo" / "logs", home / "solo-pool" / "logs",
         Path("/opt/ckpool/logs"), Path("/var/log/ckpool"), Path("/var/lib/ckpool/logs"), Path("/srv/ckpool/logs"),
         Path("/data/ckpool/logs")]
    if os.name == "nt":
        c += [Path(r"C:\ckpool\logs"), home / "Documents" / "ckpool" / "logs", Path(r"C:\ProgramData\ckpool\logs")]
    return [str(x) for x in c]


def _conf_near(folder: str) -> dict[str, Any]:
    for c in (Path(folder).parent / "ckpool.conf", Path(folder).parent.parent / "ckpool.conf", Path(folder) / "ckpool.conf",
              Path("/etc/ckpool/ckpool.conf")):
        try:
            if c.is_file():
                return parse_ckpool_conf(c.read_text(encoding="utf-8", errors="replace")[:MAX_READ])
        except (OSError, ValueError):
            continue
    return {}


# ---------------------------------------------------------------------------
# Finder
# ---------------------------------------------------------------------------
class PoolFinder:
    """Finds pools (cached for 10 minutes) and reads the stats for a node."""

    def __init__(self, docker: Optional[Docker] = None, clock: Callable[[], float] = time.time,
                 folders: Optional[Callable[[], list[str]]] = None, local: Optional[Callable[[], set[str]]] = None):
        self._docker = docker
        self.clock = clock
        self.folders = folders or common_folders
        self.local = local or local_addresses
        self._lock = threading.RLock()
        self._pools: list[PoolSource] = []
        self._scan_ts = -1e18
        self.scan_note = ""
        self._local: set[str] = set()

    @property
    def docker(self) -> Docker:
        if self._docker is None:
            self._docker = Docker()
        return self._docker

    def scan(self, force: bool = False) -> list[PoolSource]:
        with self._lock:
            now = self.clock()
            if not force and now - self._scan_ts < DETECT_EVERY_SEC:
                return self._pools
            self._scan_ts = now
            pools: list[PoolSource] = []
            notes = []
            dk = self.docker
            if dk.available:
                found = [c for c in dk.containers() if looks_like_pool(c)]
                for c in found[:10]:
                    try:
                        pools.append(self._from_container(dk, c))
                    except Exception as exc:  # one odd container never stops the rest
                        LOG.debug("pool container %s skipped: %s", c.get("name"), exc.__class__.__name__)
                if dk.error:
                    notes.append(dk.error)
                elif not found:
                    notes.append("no ckpool container running")
            else:
                notes.append("Docker not found on this computer")
            seen = {p.logdir for p in pools if p.logdir}
            for f in self.folders():
                r = resolve_folder(f)
                if r and r not in seen:
                    seen.add(r)
                    pools.append(PoolSource("folder", f"found in {r}", logdir=r, conf=_conf_near(r)))
            self._pools = pools
            self._local = set(self.local())
            self.scan_note = "; ".join(notes)
            return pools

    def _from_container(self, dk: Docker, c: dict[str, Any]) -> PoolSource:
        info = dk.inspect(c["id"])
        name = info.get("name") or c.get("name") or c["id"][:12]
        conf_path = _container_conf_path(info)
        conf: dict[str, Any] = {}
        hp = host_path(conf_path, info.get("mounts") or [])
        text = None
        if hp:
            try:
                text = Path(hp).read_text(encoding="utf-8", errors="replace")[:MAX_READ]
            except OSError:
                text = None
        if text is None:
            files = dk.read_files(c["id"], conf_path)
            text = next(iter(files.values())).decode("utf-8", "replace") if files else None
        if text:
            try:
                conf = parse_ckpool_conf(text)
            except ValueError:
                conf = {}
        c_logdir = _abs_in(conf.get("logdir") or "logs", info.get("workdir") or "/")
        h_logdir = host_path(c_logdir, info.get("mounts") or [])
        if h_logdir and not resolve_folder(h_logdir):
            h_logdir = ""
        return PoolSource("docker", f"container {name}", logdir=h_logdir or "", container=c["id"], c_logdir=c_logdir,
                          conf=conf, docker=dk)

    def for_node(self, node: dict[str, Any]) -> tuple[Optional[PoolSource], str]:
        """The pool feeding this node, and how it was found (or why not)."""
        manual = str(node.get("pool_dir") or "").strip()
        if manual:
            r = resolve_folder(manual)
            if r:
                return PoolSource("manual", f"folder set on this node ({r})", logdir=r, conf=_conf_near(r)), ""
            return None, "The pool log folder set on this node has no pool/pool.status in it"
        if node.get("pool_auto", True) is False:
            return None, "Pool detection is off for this node"
        pools = self.scan()
        best, score = None, 0
        for p in pools:
            s = match_score(node.get("host", ""), int(node.get("port") or 0), p.conf.get("btcd") or [], self._local)
            if s > score:
                best, score = p, s
        if best is None:
            cands = [p for p in pools if not p.conf.get("btcd")]
            if len(cands) == 1 and len(pools) == 1 and str(node.get("host", "")).lower() in self._local:
                return cands[0], ""  # one pool, its config unreadable, node on this PC: most likely this one
            if pools:
                return None, f"Found {len(pools)} pool(s), none using port {node.get('port')}. Set the pool log folder on this node."
            return None, "No ckpool found" + (f" ({self.scan_note})" if self.scan_note else "") + ". Set the pool log folder on this node."
        return best, ""

    def stats(self, node: dict[str, Any]) -> dict[str, Any]:
        src, why = self.for_node(node)
        if src is None:
            return {"found": False, "message": why}
        now = self.clock()
        raw = src.read("pool/pool.status")
        if raw is None:
            return {"found": False, "message": f"Pool {src.label}: pool/pool.status not readable", "source": src.kind}
        try:
            st = parse_pool_status(raw.decode("utf-8", "replace"))
        except ValueError:
            return {"found": False, "message": f"Pool {src.label}: pool.status is not in ckpool format", "source": src.kind}
        out: dict[str, Any] = {"found": True, "source": src.kind, "detected": f"Auto-detected from {src.label}" if src.kind != "manual" else f"From the {src.label}",
                               **st}
        hr = st.get("hashrate") or {}
        out["hashrate_hs"] = hr.get("5m") if hr.get("5m") is not None else hr.get("1m")
        out["hashrate_text"] = fmt_hashrate(out["hashrate_hs"])
        if st.get("lastupdate"):
            out["age_sec"] = max(0, int(now - st["lastupdate"]))
            out["stale"] = out["age_sec"] > 600
        users = []
        for uname, data in src.read_users().items():
            try:
                u = parse_user_file(data.decode("utf-8", "replace"), now)
            except ValueError:
                continue
            u["user"] = short_user(uname)
            u["worker_list"] = u["worker_list"][:MAX_WORKERS_SHOWN]
            users.append(u)
        users.sort(key=lambda u: -(u.get("hashrate_5m") or 0))
        if users:
            out["user_list"] = users[:20]
            out["workers_active"] = sum(1 for u in users for w in u["worker_list"] if w["active"])
            out["workers_listed"] = sum(len(u["worker_list"]) for u in users)
        out.update(parse_blocks(src.log_tail()))
        conf = src.conf or {}
        if conf.get("serverurl"):
            out["stratum"] = [s for s in conf["serverurl"]][:4]
        for k in ("mindiff", "startdiff"):
            if conf.get(k) is not None:
                out[k] = conf[k]
        return out

    def describe(self) -> dict[str, Any]:
        with self._lock:
            return {"pools": [{"kind": p.kind, "label": p.label, "btcd_ports": sorted({b["port"] for b in p.conf.get("btcd") or []})}
                              for p in self._pools], "note": self.scan_note}


# ---------------------------------------------------------------------------
# Node debug.log (optional extra)
# ---------------------------------------------------------------------------
UPDATETIP_RE = re.compile(r"^(\S+) UpdateTip: new best=\S+ height=(\d+).*?progress=([0-9.]+) cache=([0-9.]+)MiB\((\d+)txo\)", re.M)


def parse_debug_log(tail: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    tips = UPDATETIP_RE.findall(tail or "")
    if tips:
        ts, h, _prog, cache, _txo = tips[-1]
        out.update(last_tip_log=ts, cache_mib=float(cache))
    lines = (tail or "").splitlines()[-2000:]
    out["log_warnings"] = sum(1 for ln in lines if re.search(r"\b(?:ERROR|Warning|warning:)\b", ln))
    return out


def read_debug_log(path: str, nbytes: int = 256 * 1024) -> Optional[dict[str, Any]]:
    try:
        p = Path(path)
        if not p.is_file():
            return None
        size = p.stat().st_size
        with open(p, "rb") as f:
            f.seek(max(0, size - nbytes))
            tail = f.read(nbytes).decode("utf-8", "replace")
        d = parse_debug_log(tail)
        d["log_size_mb"] = round(size / 1e6, 1)
        return d
    except OSError:
        return None
