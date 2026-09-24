"""Gateway wrapper: the ONLY code allowed to spend simulator credits.

Guarantees
  * Resets use fresh uuid4 idempotency keys (a replayed reset key could return a cached run).
  * Step keys are uuid5(run_id / t / action-hash): a crash-resend is never double-charged,
    and a step can never collide with a step of a different run.
  * Write-ahead log per run: 'sent' is fsynced before the POST, 'ok' after the response.
  * Per-system lock (one live run per system) and a long-run guard: resets are refused
    while a long run is open on that system unless allow_long_reset=True.
  * Budget reconciliation: server remaining must equal 2000 - logged charged steps.

Credentials come from the environment (GROUNDTRUTH_GATEWAY_URL, GROUNDTRUTH_KEY) or from
~/.groundtruth.env, either as KEY=VALUE lines or as the portal's JSON download
("gateway_url": ..., "gateway_key": ...).

CLI
  python src/gw.py status                     # budgets, logged steps, open long runs
  python src/gw.py fetch-static               # brief() + documents() for all 10 -> static/<sys>/
  python src/gw.py resume <system> <run_id>   # finish a crashed run from its WAL
"""
import hashlib
import json
import os
import re
import sys
import time
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from kitmeta import SYSTEMS  # noqa: E402

TORONTO = ZoneInfo("America/Toronto")
BUDGET_TOTAL = 2000
NAMESPACE = uuid.UUID("6f1c2b4e-9a7d-4c1e-8f3a-2d5b7e9c0a11")
RETRY_BACKOFF = [1, 2, 4, 8, 16, 32]
DATA = Path(os.environ.get("GT_DATA_DIR", ROOT / "data"))
DEFAULT_TRANSPORT = None  # tests inject a fake gateway here


class GatewayError(RuntimeError):
    def __init__(self, status, body, path):
        super().__init__(f"{path} -> HTTP {status}: {body[:300]}")
        self.status, self.body, self.path = status, body, path


def now():
    return datetime.now(TORONTO).isoformat(timespec="milliseconds")


# Field names in the portal's credential download, mapped to the env-var names the kit uses.
CREDENTIAL_ALIASES = {"gateway_url": "GROUNDTRUTH_GATEWAY_URL", "gateway_key": "GROUNDTRUTH_KEY"}
SECRET_FIELDS = ("GROUNDTRUTH_KEY", "GEMMA_API_KEY", "portal_credential")


def read_credentials_file(path=None):
    """Parse ~/.groundtruth.env in either format:
    shell style  GROUNDTRUTH_KEY=...  (optionally 'export ')
    portal JSON  "gateway_key": "...",  (with or without the surrounding braces)
    """
    path = path or Path.home() / ".groundtruth.env"
    env = {}
    if not path.exists():
        return env
    for line in path.read_text().splitlines():
        m = re.match(r"""^\s*(?:export\s+)?["']?([A-Za-z_][A-Za-z0-9_]*)["']?\s*[:=]\s*["']?(.*?)["']?\s*,?\s*$""", line)
        if m and m.group(2):
            env[m.group(1)] = m.group(2)
    for alias, canonical in CREDENTIAL_ALIASES.items():
        if alias in env and canonical not in env:
            env[canonical] = env[alias]
    return env


def secret_values():
    """Every credential value we know of (for scanning submissions); never printed."""
    env = read_credentials_file()
    vals = [os.environ.get(k) or env.get(k) for k in SECRET_FIELDS]
    return [v for v in vals if v and len(v) >= 8]


def load_credentials():
    env = read_credentials_file()
    url = os.environ.get("GROUNDTRUTH_GATEWAY_URL") or env.get("GROUNDTRUTH_GATEWAY_URL")
    key = os.environ.get("GROUNDTRUTH_KEY") or env.get("GROUNDTRUTH_KEY")
    if not url or not key:
        raise SystemExit("Missing gateway URL / key (env GROUNDTRUTH_GATEWAY_URL + GROUNDTRUTH_KEY, "
                         "or gateway_url + gateway_key in ~/.groundtruth.env)")
    return url.rstrip("/"), key


def action_hash(action):
    canon = json.dumps({k: float(v) for k, v in sorted(action.items())}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha1(canon.encode()).hexdigest()[:16]


def step_key(run_id, t, action):
    return str(uuid.uuid5(NAMESPACE, f"{run_id}/{t}/{action_hash(action)}"))


def append_jsonl(path, record):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps(record) + "\n")
        f.flush()
        os.fsync(f.fileno())


def read_jsonl(path):
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


class Gateway:
    def __init__(self, url=None, key=None, timeout=360.0, transport=None):
        if url is None or key is None:
            url, key = load_credentials()
        transport = transport or DEFAULT_TRANSPORT
        self.http = httpx.Client(base_url=url, headers={"Authorization": "Bearer " + key},
                                 timeout=timeout, transport=transport)
        self.meta = json.loads((ROOT / "static" / "kit_meta.json").read_text())

    def close(self):
        self.http.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # ---------------------------------------------------------------- HTTP
    def _request(self, method, path, payload=None, idem_key=None, retry=True):
        headers = {"Idempotency-Key": idem_key} if idem_key else {}
        last = None
        for pause in [0] + (RETRY_BACKOFF if retry else []):
            if pause:
                time.sleep(pause)
            try:
                resp = self.http.request(method, path, json=payload, headers=headers)
            except httpx.TransportError as exc:
                last = exc
                if not retry:
                    raise
                continue
            if resp.status_code == 429 or resp.status_code >= 500:
                last = GatewayError(resp.status_code, resp.text, path)
                if not retry:
                    raise last
                continue
            if resp.status_code >= 400:
                raise GatewayError(resp.status_code, resp.text, path)
            return resp.json()
        raise RuntimeError(f"{path}: retries exhausted") from last

    # ------------------------------------------------------------- free calls
    def budget(self, system):
        b = self._request("GET", f"/budget/{system}")
        return int(b.get("simulator_steps_remaining", b.get("remaining")))

    def brief(self, system):
        return self._request("GET", f"/brief/{system}")

    def documents(self, system):
        return self._request("GET", f"/documents/{system}")

    # ---------------------------------------------------------------- guards
    @staticmethod
    def _longrun_marker(system):
        return DATA / "locks" / f"{system}.longrun"

    def open_long_run(self, system):
        m = self._longrun_marker(system)
        return json.loads(m.read_text()) if m.exists() else None

    @contextmanager
    def lock(self, system):
        path = DATA / "locks" / f"{system}.lock"
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            raise SystemExit(f"{system} is locked by {path.read_text().strip()} (stale? delete {path} only if no run is active)")
        try:
            os.write(fd, f"pid={os.getpid()} since={now()}".encode())
            os.close(fd)
            yield
        finally:
            path.unlink(missing_ok=True)

    # ---------------------------------------------------------------- resets
    def reset(self, system, purpose, allow_long_reset=False):
        """Free. Replaces the live run on this system. Every reset is logged as a census sample."""
        open_long = self.open_long_run(system)
        if open_long and not allow_long_reset:
            raise SystemExit(f"REFUSED: long run {open_long['run_id']} is open on {system}; finish or abandon it first")
        t0 = time.monotonic()
        res = self._request("POST", "/reset", {"system_id": system}, idem_key=str(uuid.uuid4()))
        append_jsonl(DATA / "census" / f"{system}.jsonl", {
            "ts": now(), "system": system, "run_id": res["run_id"], "observation": res["observation"],
            "purpose": purpose, "latency_s": round(time.monotonic() - t0, 3)})
        return res

    def reroll(self, system, purpose, target=None, max_tries=60, tol=1.0):
        """Reset until the initial observation is close to `target` = {obs: (center, scale)}.

        Each reset REPLACES the previous run, so best-of-N is impossible; instead accept the
        first draw whose normalized distance <= tol * (1 + 3k/max_tries) (loosens over the try budget).
        """
        if not target:
            return self.reset(system, purpose)
        for k in range(max_tries):
            res = self.reset(system, purpose + ":reroll")
            obs = res["observation"]
            d = sum(((float(obs[o]) - c) / s) ** 2 for o, (c, s) in target.items()) ** 0.5
            if d <= tol * (1 + 3 * k / max_tries) or k == max_tries - 1:
                res["reroll"] = {"tries": k + 1, "distance": round(d, 3)}
                return res

    # ----------------------------------------------------------------- steps
    def _check_action(self, system, action):
        bounds = self.meta[system]["bounds"]
        if set(action) != set(bounds):
            raise ValueError(f"{system}: action keys {sorted(action)} != controls {sorted(bounds)}")
        for c, v in action.items():
            lo, hi = bounds[c]
            if not (lo <= float(v) <= hi):
                raise ValueError(f"{system}: {c}={v} outside [{lo}, {hi}]")

    def _wal(self, system, run_id):
        return DATA / "runs" / system / f"{run_id}.jsonl"

    def _step(self, system, run_id, t, action):
        key = step_key(run_id, t, action)
        wal = self._wal(system, run_id)
        append_jsonl(wal, {"kind": "sent", "t": t, "key": key, "action": action, "ts": now()})
        t0 = time.monotonic()
        res = self._request("POST", "/step", {"run_id": run_id, "intervention": action}, idem_key=key)
        append_jsonl(wal, {"kind": "ok", "t": t, "key": key, "observation": res["observation"],
                           "raw": res, "ts": now(), "latency_s": round(time.monotonic() - t0, 3)})
        return res["observation"]

    def run(self, system, actions, exp_id, purpose, long=False, reroll_target=None, reroll_tol=1.0,
            max_cumulative=None, reroll_max_tries=60):
        """Execute a whole schedule from a fresh reset. Returns (run_id, initial, observations)."""
        for a in actions:
            self._check_action(system, a)
        with self.lock(system):
            remaining = self.budget(system)
            spent_after = BUDGET_TOTAL - remaining + len(actions)
            if len(actions) > remaining:
                raise SystemExit(f"REFUSED: {system} needs {len(actions)} steps, {remaining} remain")
            if max_cumulative is not None and spent_after > max_cumulative:
                raise SystemExit(f"REFUSED: {system} would reach {spent_after} > daily cap {max_cumulative}")
            self.reconcile(system, remaining)
            res = self.reroll(system, f"{exp_id}:{purpose}", reroll_target, max_tries=reroll_max_tries, tol=reroll_tol)
            run_id, initial = res["run_id"], res["observation"]
            append_jsonl(self._wal(system, run_id), {
                "kind": "header", "system": system, "run_id": run_id, "exp_id": exp_id, "purpose": purpose,
                "long": long, "initial": initial, "reroll": res.get("reroll"), "n_steps": len(actions),
                "actions": actions, "ts": now()})
            if long:
                self._longrun_marker(system).write_text(json.dumps({"run_id": run_id, "exp_id": exp_id, "since": now()}))
            observations = self._continue(system, run_id, actions, start_t=1)
            if long:
                self._longrun_marker(system).unlink(missing_ok=True)
            self.reconcile(system)
        return run_id, initial, observations

    def _continue(self, system, run_id, actions, start_t):
        out = []
        for t in range(start_t, len(actions) + 1):
            out.append(self._step(system, run_id, t, actions[t - 1]))
            if t % 100 == 0:
                print(f"  {system} {run_id[:8]} t={t}/{len(actions)}", flush=True)
        return out

    def resume(self, system, run_id):
        """Finish a crashed run: resend any 'sent' step without 'ok' (same key, no double charge), then continue."""
        log = read_jsonl(self._wal(system, run_id))
        header = next(r for r in log if r["kind"] == "header")
        done = {r["t"] for r in log if r["kind"] == "ok"}
        with self.lock(system):
            last_ok = max(done, default=0)
            pending = [r for r in log if r["kind"] == "sent" and r["t"] not in done]
            for r in pending:
                if r["t"] != last_ok + 1:
                    raise SystemExit(f"WAL gap at t={r['t']} (last ok {last_ok}); inspect manually")
            self._continue(system, run_id, header["actions"], start_t=last_ok + 1)
            if header.get("long"):
                self._longrun_marker(system).unlink(missing_ok=True)
            self.reconcile(system)

    # ------------------------------------------------------------- accounting
    def logged_charged_steps(self, system):
        keys = set()
        for wal in (DATA / "runs" / system).glob("*.jsonl"):
            for r in read_jsonl(wal):
                if r["kind"] == "ok":
                    keys.add(r["key"])
        return len(keys)

    def reconcile(self, system, remaining=None):
        remaining = self.budget(system) if remaining is None else remaining
        logged = self.logged_charged_steps(system)
        if BUDGET_TOTAL - remaining != logged:
            raise SystemExit(f"RECONCILE FAIL {system}: server spent {BUDGET_TOTAL - remaining}, logged {logged}. Halt and inspect.")
        return remaining


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    with Gateway() as gw:
        if cmd == "status":
            for s in SYSTEMS:
                remaining = gw.budget(s)
                logged = gw.logged_charged_steps(s)
                flag = "" if BUDGET_TOTAL - remaining == logged else "  <-- RECONCILE MISMATCH"
                long = gw.open_long_run(s)
                print(f"{s:17s} remaining={remaining:5d} logged={logged:5d}{flag}"
                      + (f"  OPEN LONG RUN {long['run_id'][:8]}" if long else ""))
        elif cmd == "fetch-static":
            for s in SYSTEMS:
                d = ROOT / "static" / s
                d.mkdir(parents=True, exist_ok=True)
                (d / "brief.json").write_text(json.dumps(gw.brief(s), indent=2))
                (d / "documents.json").write_text(json.dumps(gw.documents(s), indent=2))
                print(f"{s}: brief + documents saved")
        elif cmd == "resume":
            gw.resume(sys.argv[2], sys.argv[3])
        else:
            raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
