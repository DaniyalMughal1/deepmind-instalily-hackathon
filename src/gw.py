"""Gateway wrapper: the ONLY code allowed to spend simulator credits.

Guarantees
  * Resets use fresh uuid4 idempotency keys (a replayed reset key could return a cached run).
  * Step keys are uuid5(run_id / t / action-hash): a crash-resend is never double-charged,
    and a step can never collide with a step of a different run.
  * Write-ahead log per run: 'sent' is fsynced before the POST, 'ok' after the response.
  * Per-system lock (one live run per system) and a long-run guard: resets are refused
    while a long run is open on that system unless allow_long_reset=True.
  * Budget reconciliation: server remaining must equal 2000 - logged charged steps (data/runs + data/reserve).
  * Long-run extension (reserve, 2026-09-26): `extend` continues a GUARDED long run from its last logged step with a
    sealed design (no reset). Extension steps are logged in their own segment file under data/reserve/<system>/,
    never appended to the original run log; step keys continue the run's t numbering, so they never collide.
    data/reserve/ is a separate data version: the v1 loaders (l2v1.load_runs, recipes) read data/runs/ only, so
    every deployed layer refits exactly as before. A design may be sent in parts (the 1-step probe, then the rest).

Credentials come from the environment (GROUNDTRUTH_GATEWAY_URL, GROUNDTRUTH_KEY) or from
~/.groundtruth.env, either as KEY=VALUE lines or as the portal's JSON download
("gateway_url": ..., "gateway_key": ...).

CLI
  python src/gw.py status                     # budgets, logged steps, open long runs
  python src/gw.py fetch-static               # brief() + documents() for all 10 -> static/<sys>/
  python src/gw.py resume <system> <run_id>   # finish a crashed run from its WAL
  python src/gw.py extend <design.json> [--steps N]   # continue a guarded long run with a sealed design (N: probe)
  python src/gw.py release-long-run <system> <run_id>  # lift the guard (only after an extension was refused)
  python src/gw.py run-design <fallback.json>          # a sealed fresh-reset reserve design (fallback), data/reserve/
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


def actions_sha256(actions):
    """Content hash of a schedule (canonical floats, sorted keys); a sealed design records it."""
    canon = [{k: float(v) for k, v in sorted(a.items())} for a in actions]
    return hashlib.sha256(json.dumps(canon, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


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

    def reroll(self, system, purpose, target=None, max_tries=60, tol=1.0, accept=None):
        """Reset until the initial observation is close to `target` = {obs: (center, scale)}.

        Each reset REPLACES the previous run, so best-of-N is impossible; instead accept the
        first draw whose normalized distance <= tol * (1 + 3k/max_tries) (loosens over the try budget).
        accept = {obs: (lo, hi)} instead: a strict box, never loosened; if no draw lands inside it within max_tries,
        raise SystemExit before any step is sent (resets are free).
        """
        if accept:
            for k in range(max_tries):
                res = self.reset(system, purpose + ":reroll")
                obs = res["observation"]
                if all(lo <= float(obs[o]) <= hi for o, (lo, hi) in accept.items()):
                    res["reroll"] = {"tries": k + 1, "accept": {o: list(b) for o, b in accept.items()}}
                    return res
            raise SystemExit(f"REROLL FAILED {system}: no initial observation inside {accept} in {max_tries} "
                             f"resets; no step sent")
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

    def _wal(self, system, run_id, store="runs"):
        return DATA / store / system / f"{run_id}.jsonl"

    def _step(self, system, run_id, t, action, wal=None):
        key = step_key(run_id, t, action)
        wal = wal or self._wal(system, run_id)
        append_jsonl(wal, {"kind": "sent", "t": t, "key": key, "action": action, "ts": now()})
        t0 = time.monotonic()
        res = self._request("POST", "/step", {"run_id": run_id, "intervention": action}, idem_key=key)
        append_jsonl(wal, {"kind": "ok", "t": t, "key": key, "observation": res["observation"],
                           "raw": res, "ts": now(), "latency_s": round(time.monotonic() - t0, 3)})
        return res["observation"]

    def run(self, system, actions, exp_id, purpose, long=False, reroll_target=None, reroll_tol=1.0,
            max_cumulative=None, reroll_max_tries=60, store="runs", reroll_accept=None):
        """Execute a whole schedule from a fresh reset. Returns (run_id, initial, observations).
        store="reserve" logs the run under data/reserve/ (the reserve data version; see the module docstring)."""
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
            res = self.reroll(system, f"{exp_id}:{purpose}", reroll_target, max_tries=reroll_max_tries, tol=reroll_tol,
                              accept=reroll_accept)
            run_id, initial = res["run_id"], res["observation"]
            wal = self._wal(system, run_id, store)
            append_jsonl(wal, {
                "kind": "header", "system": system, "run_id": run_id, "exp_id": exp_id, "purpose": purpose,
                "long": long, "initial": initial, "reroll": res.get("reroll"), "n_steps": len(actions),
                "actions": actions, "ts": now()})
            if long:
                self._longrun_marker(system).write_text(json.dumps({"run_id": run_id, "exp_id": exp_id, "since": now()}))
            observations = self._continue(system, run_id, actions, start_t=1, wal=wal)
            if long:
                self._longrun_marker(system).unlink(missing_ok=True)
            self.reconcile(system)
        return run_id, initial, observations

    def _continue(self, system, run_id, actions, start_t, wal=None):
        out = []
        for t in range(start_t, len(actions) + 1):
            out.append(self._step(system, run_id, t, actions[t - 1], wal=wal))
            if t % 100 == 0:
                print(f"  {system} {run_id[:8]} t={t}/{len(actions)}", flush=True)
        return out

    def resume(self, system, run_id):
        """Finish a crashed run: resend any 'sent' step without 'ok' (same key, no double charge), then continue."""
        wal = self._wal(system, run_id)
        if not wal.exists():
            wal = self._wal(system, run_id, "reserve")
        log = read_jsonl(wal)
        header = next(r for r in log if r["kind"] == "header")
        done = {r["t"] for r in log if r["kind"] == "ok"}
        with self.lock(system):
            last_ok = max(done, default=0)
            pending = [r for r in log if r["kind"] == "sent" and r["t"] not in done]
            for r in pending:
                if r["t"] != last_ok + 1:
                    raise SystemExit(f"WAL gap at t={r['t']} (last ok {last_ok}); inspect manually")
            self._continue(system, run_id, header["actions"], start_t=last_ok + 1, wal=wal)
            if header.get("long"):
                self._longrun_marker(system).unlink(missing_ok=True)
            self.reconcile(system)

    # ------------------------------------------------- long-run extension (reserve)
    def extend(self, design, max_steps=None):
        """Continue the GUARDED long run design["parent_run_id"] with a sealed design, without any reset.

        design: {system, design_id, parent_run_id, start_t, actions, actions_sha256, ...}. The run must be the one the
        long-run guard protects, the schedule must match its sealed hash, and start_t must be the run's next step.
        Steps are logged in data/reserve/<system>/<run_id>.<design_id>.jsonl with the run's global t, so the keys
        continue the run's key space. max_steps: send at most this many NEW steps now (the 1-step probe); calling
        again continues where it stopped (a lost response is resent with the same key: no double charge). If the
        server says the run is closed or superseded, the refusal is logged, nothing is charged, and SystemExit is
        raised. The guard stays in place afterwards (the run may be extended again)."""
        system, run_id, actions = design["system"], design["parent_run_id"], design["actions"]
        if actions_sha256(actions) != design.get("actions_sha256"):
            raise SystemExit("REFUSED: design actions do not match their sealed actions_sha256")
        guard = self.open_long_run(system)
        if not guard or guard.get("run_id") != run_id:
            raise SystemExit(f"REFUSED: {run_id} is not the guarded long run on {system}")
        for a in actions:
            self._check_action(system, a)
        start_t, design_id = int(design["start_t"]), str(design["design_id"])
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", design_id):
            raise SystemExit(f"REFUSED: bad design_id {design_id!r}")
        parent = read_jsonl(self._wal(system, run_id))
        if not parent:
            raise SystemExit(f"REFUSED: no log for run {run_id} on {system}")
        wal = DATA / "reserve" / system / f"{run_id}.{design_id}.jsonl"
        last_t = max((r["t"] for r in parent if r["kind"] == "ok"), default=0)
        for seg in (DATA / "reserve" / system).glob(f"{run_id}.*.jsonl"):
            if seg != wal:
                last_t = max([last_t] + [r["t"] for r in read_jsonl(seg) if r["kind"] == "ok"])
        log = read_jsonl(wal)
        if log:
            header = next(r for r in log if r["kind"] == "header")
            if header["actions_sha256"] != design["actions_sha256"] or header["start_t"] != start_t:
                raise SystemExit(f"REFUSED: segment {wal.name} belongs to a different design")
            if any(r["kind"] == "refused" for r in log):
                raise SystemExit(f"REFUSED: {system} run {run_id} already refused an extension step")
        elif start_t != last_t + 1:
            raise SystemExit(f"REFUSED: design starts at t={start_t} but run {run_id} is at t={last_t}")
        done = {r["t"] for r in log if r["kind"] == "ok"}
        last_ok = max(done, default=start_t - 1)
        for r in log:
            if r["kind"] == "sent" and r["t"] not in done and r["t"] != last_ok + 1:
                raise SystemExit(f"WAL gap at t={r['t']} (last ok {last_ok}); inspect {wal} manually")
        in_flight = int(any(r["kind"] == "sent" and r["t"] == last_ok + 1 for r in log))   # resent with its own key
        end_t = start_t + len(actions) - 1
        n_new = end_t - last_ok if max_steps is None else min(int(max_steps), end_t - last_ok)
        if n_new <= 0:
            return []
        out = []
        with self.lock(system):
            remaining = self.budget(system)
            if n_new - in_flight > remaining:
                raise SystemExit(f"REFUSED: {system} needs {n_new} steps, {remaining} remain")
            self.reconcile(system, remaining, pending=in_flight)
            if not log:
                append_jsonl(wal, {
                    "kind": "header", "segment": "extension", "system": system, "run_id": run_id,
                    "parent_exp_id": guard.get("exp_id"), "design_id": design_id,
                    "actions_sha256": design["actions_sha256"], "start_t": start_t, "n_steps": len(actions),
                    "actions": actions, "ts": now()})
            for t in range(last_ok + 1, last_ok + 1 + n_new):
                try:
                    out.append(self._step(system, run_id, t, actions[t - start_t], wal=wal))
                except GatewayError as exc:
                    if exc.status in (404, 409, 410):
                        append_jsonl(wal, {"kind": "refused", "t": t, "status": exc.status, "body": exc.body[:300],
                                           "ts": now()})
                        self.reconcile(system)
                        raise SystemExit(f"EXTENSION REFUSED on {system} at t={t}: HTTP {exc.status} "
                                         f"(run closed or superseded; reconciled, nothing charged)")
                    raise
            self.reconcile(system)
        return out

    def release_long_run(self, system, run_id):
        """Deliberately lift the guard (e.g. before a fresh-reset reserve design). Only for the exact guarded run."""
        guard = self.open_long_run(system)
        if not guard or guard.get("run_id") != run_id:
            raise SystemExit(f"REFUSED: {run_id} is not the guarded long run on {system}")
        self._longrun_marker(system).unlink()

    def run_design(self, design):
        """Run a sealed fresh-reset reserve design (a Wave fallback) from a fresh reset, logged under data/reserve/.

        design: {system, design_id, actions, actions_sha256, reroll} with reroll None, {"target": {obs: [center,
        scale]}, "tol", "max_tries"} or {"accept": {obs: [lo, hi]}, "max_tries"}. The reset is refused while a
        long-run guard is open (lift it with release_long_run only after the extension was refused). A design_id
        runs at most once: a crashed run is finished with `resume`, never restarted."""
        system, actions, design_id = design["system"], design["actions"], str(design["design_id"])
        if actions_sha256(actions) != design.get("actions_sha256"):
            raise SystemExit("REFUSED: design actions do not match their sealed actions_sha256")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", design_id):
            raise SystemExit(f"REFUSED: bad design_id {design_id!r}")
        for wal in (DATA / "reserve" / system).glob("*.jsonl"):
            head = next((r for r in read_jsonl(wal) if r["kind"] == "header"), {})
            if head.get("exp_id") == design_id:
                raise SystemExit(f"REFUSED: {design_id} already has run {wal.stem}; finish it with `resume`, never rerun")
        rr = design.get("reroll") or {}
        target = {o: tuple(v) for o, v in rr["target"].items()} if rr.get("target") else None
        accept = {o: tuple(v) for o, v in rr["accept"].items()} if rr.get("accept") else None
        return self.run(system, actions, design_id, "reserve fresh-reset design", reroll_target=target,
                        reroll_tol=float(rr.get("tol", 1.0)), reroll_max_tries=int(rr.get("max_tries", 60)),
                        store="reserve", reroll_accept=accept)

    # ------------------------------------------------------------- accounting
    def logged_charged_steps(self, system):
        keys = set()
        for wal in list((DATA / "runs" / system).glob("*.jsonl")) + list((DATA / "reserve" / system).glob("*.jsonl")):
            for r in read_jsonl(wal):
                if r["kind"] == "ok":
                    keys.add(r["key"])
        return len(keys)

    def reconcile(self, system, remaining=None, pending=0):
        """Server spend must equal the logged charged steps. pending: steps logged as 'sent' with no 'ok' that are
        about to be resent with the same key (a lost response may already have been charged); spend may exceed the
        log by at most that many."""
        remaining = self.budget(system) if remaining is None else remaining
        logged = self.logged_charged_steps(system)
        if not 0 <= (BUDGET_TOTAL - remaining) - logged <= pending:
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
        elif cmd == "extend":
            design = json.loads(Path(sys.argv[2]).read_text())
            steps = int(sys.argv[sys.argv.index("--steps") + 1]) if "--steps" in sys.argv else None
            obs = gw.extend(design, max_steps=steps)
            print(f"{design['system']}: {len(obs)} extension step(s) sent and logged; "
                  f"remaining={gw.budget(design['system'])}")
            if obs:
                print(f"  first observation: {json.dumps(obs[0])}\n  last observation:  {json.dumps(obs[-1])}")
        elif cmd == "release-long-run":
            gw.release_long_run(sys.argv[2], sys.argv[3])
            print(f"{sys.argv[2]}: long-run guard lifted for {sys.argv[3]}")
        elif cmd == "run-design":
            design = json.loads(Path(sys.argv[2]).read_text())
            run_id, initial, obs = gw.run_design(design)
            print(f"{design['system']}: {design['design_id']} run {run_id}: {len(obs)} step(s) from initial "
                  f"{json.dumps(initial)}; remaining={gw.budget(design['system'])}")
        else:
            raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
