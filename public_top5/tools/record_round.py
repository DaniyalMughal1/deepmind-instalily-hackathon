"""Reconcile one scored PUBLIC_TOP5 round: experiment rows, public-max state, latest-upload tracking.

  python public_top5/tools/record_round.py --round R1 --zip PUBLIC_0927_0122_b0a61062.zip [--verdict sys=TEXT ...]

Reads the ledger's 'built' and 'scored' events for the ZIP. For each system: delta vs the row's base score; the
public-max base is replaced only when the new score is strictly higher (ties keep the base). state["latest"] records
every system's latest public upload (folder sha + score) so the restore ZIP can be built from what differs.
Rewrites public_top5/EXPERIMENTS.md from experiments.jsonl.
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "public_top5"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", required=True)
    ap.add_argument("--zip", required=True)
    ap.add_argument("--verdict", action="append", default=[])
    a = ap.parse_args()
    led = [json.loads(line) for line in (ROOT / "subs" / "ledger.jsonl").read_text().splitlines() if line.strip()]
    built = [e for e in led if e.get("zip") == a.zip and e.get("event") == "built"][-1]
    scored = {e["system"]: e for e in led if e.get("zip") == a.zip and e.get("event") == "scored"}
    state = json.loads((P / "state.json").read_text())
    latest = state.setdefault("latest", {s: {"folder_sha": v["folder_sha"], "score": v["score"], "zip": v["zip"]}
                                         for s, v in state["systems"].items()})
    verdicts = dict(v.split("=", 1) for v in a.verdict)
    rows = [json.loads(line) for line in (P / "experiments.jsonl").read_text().splitlines() if line.strip()]
    for r in rows:
        if r["round"] != a.round or r["system"] not in scored:
            continue
        e = scored[r["system"]]
        r["new_score"] = e["score"]
        r["receipt"] = e.get("receipt")
        r["delta"] = round(e["score"] - r["base_score"], 4)
        r["delta_pct"] = round(100 * r["delta"] / r["base_score"], 2)
        r["verdict"] = verdicts.get(r["system"], "WIN" if r["delta"] > 0 else ("TIE" if r["delta"] == 0 else "LOSS"))
        latest[r["system"]] = {"folder_sha": e["folder_sha"], "score": e["score"], "zip": a.zip}
        if e["score"] > state["systems"][r["system"]]["score"]:
            state["systems"][r["system"]] = {"score": e["score"], "version": f"top5-{a.round}", "folder_sha": e["folder_sha"],
                                             "source": f"{built['source']}/{r['system']}", "receipt": e.get("receipt"),
                                             "zip": a.zip, "change": r["change"]}
    state["mean"] = round(sum(x["score"] for x in state["systems"].values()) / 10, 5)
    state["latest_mean"] = round(sum(x["score"] for x in latest.values()) / 10, 5)
    (P / "state.json").write_text(json.dumps(state, indent=1))
    (P / "experiments.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    md = ["# PUBLIC_TOP5_PUSH experiment ledger", "",
          "Base = public-max per system at upload time (public_top5/state.json; no margin). Δ = new − base.", "",
          "| Round | System | Change | Base | New | Δ | Δ% | Verdict | Receipt | Next |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        new = f"{r['new_score']:.4f}" if r.get("new_score") is not None else "pending"
        d = f"{r['delta']:+.4f}" if r.get("delta") is not None else ""
        dp = f"{r['delta_pct']:+.2f}%" if r.get("delta_pct") is not None else ""
        md.append(f"| {r['round']} | {r['system']} | {r['change']} | {r['base_score']:.4f} | {new} | {d} | {dp} | "
                  f"{r.get('verdict') or ''} | {r.get('receipt') or ''} | {r.get('next') or ''} |")
    md += ["", f"Public-max mean: **{state['mean']:.5f}**. Mean of latest uploads (what the leaderboard shows): "
               f"**{state['latest_mean']:.5f}**."]
    (P / "EXPERIMENTS.md").write_text("\n".join(md) + "\n")
    print(json.dumps({"mean": state["mean"], "latest_mean": state["latest_mean"],
                      "restore_needed": sorted(s for s in state["systems"]
                                               if latest[s]["folder_sha"] != state["systems"][s]["folder_sha"]
                                               and latest[s]["score"] < state["systems"][s]["score"])}))


if __name__ == "__main__":
    main()
