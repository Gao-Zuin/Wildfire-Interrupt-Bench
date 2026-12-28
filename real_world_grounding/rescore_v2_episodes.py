#!/usr/bin/env python3
"""Recompute historical scores only from versioned, unrounded terminal inputs."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from real_world_grounding.real_world_evaluator_v2 import score_triage_inputs


def rescore_row(run_dir: Path, row: dict) -> dict:
    if row.get("status") != "OK":
        return dict(row)
    result = dict(row)
    result["triage_legacy"] = result.pop("triage", None)
    try:
        episode = row
        if "triage_inputs" in row:
            inputs = row["triage_inputs"]
        else:
            path = (run_dir / row["episode_file"]).resolve()
            if run_dir.resolve() not in path.parents:
                raise ValueError("Episode outside run directory")
            episode = json.loads(path.read_text(encoding="utf-8"))
            if episode["topology"] != row["arch"] or episode.get("run_config") != row.get("run_config"):
                raise ValueError("Episode belongs to another method or configuration")
            for key in ("scenario_id", "seed", "noise_level"):
                if key in episode and row[key] != episode[key]:
                    raise ValueError(f"Episode {key} mismatch")
            inputs = episode["triage_inputs"]
        for key in ("scenario_id", "seed", "noise_level"):
            if row[key] != inputs[key]:
                raise ValueError(f"Episode {key} mismatch")
        if row.get("run_config", {}).get("runner") == "v2" or "reference_inputs" in episode:
            for field in ("witness_triage", "ifelse_triage"):
                source = episode["reference_inputs"][field]
                if any(source[k] != inputs[k] for k in ("scenario_id", "seed", "noise_level")):
                    raise ValueError(f"Inconsistent {field} inputs")
                result[field] = score_triage_inputs(source)["triage_score"]
        result["triage"] = score_triage_inputs(inputs)
        result["rescore_status"] = "exact"
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError) as error:
        # Rounded category counts cannot reconstruct per-region weights or deadlines.
        for field in ("witness_triage", "ifelse_triage"):
            result.pop(field, None)
        result.update(status="UNSCORABLE", rescore_status="insufficient_or_invalid_inputs",
                      rescore_error=str(error))
    return result


def rescore_dir(run_dir: Path, in_summary_name: str, out_summary_name: str, ver_by_sid=None) -> list:
    """Keep the run's own control scores. Older callers may still pass ver_by_sid."""
    source = run_dir / in_summary_name
    target = run_dir / out_summary_name
    if source.resolve() == target.resolve():
        raise ValueError("Write a separate rescored summary")
    rows = json.loads(source.read_text(encoding="utf-8"))
    rescored = [rescore_row(run_dir, r) for r in rows]
    target.write_text(json.dumps(rescored, indent=2, ensure_ascii=False), encoding="utf-8")
    return rescored


def verified_table(summary: Path, expected_scenarios, methods, *, seed, noise_level):
    """Rescore table cells from their own episodes and reject incomplete or mixed batches."""
    rows = json.loads(summary.read_text(encoding="utf-8"))
    table, expected_config = {}, None
    for row in rows:
        sid, arch = row["scenario_id"], row["arch"]
        if sid not in expected_scenarios or arch not in methods:
            continue
        checked = rescore_row(summary.parent, row)
        config = checked.get("run_config") or {}
        if (checked.get("status") != "OK" or checked.get("rescore_status") != "exact" or
                config.get("runner") != "v2" or checked.get("seed") != seed or
                checked.get("noise_level") != noise_level):
            raise ValueError(f"Missing or incompatible terminal inputs for {sid}, {arch}")
        if expected_config is None:
            expected_config = config
        if config != expected_config:
            raise ValueError("Cannot combine different configurations in a table")
        peers = table.setdefault(sid, {})
        if arch in peers:
            raise ValueError(f"Duplicate row for {sid}, {arch}")
        if any(checked[k] != other[k] for other in peers.values()
               for k in ("witness_triage", "ifelse_triage")):
            raise ValueError(f"Different control scores for {sid}")
        peers[arch] = checked
    for sid in expected_scenarios:
        for arch in methods:
            if arch not in table.get(sid, {}):
                raise ValueError(f"Missing episode for {sid}, {arch}")
    return table


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("summaries", nargs="*", type=Path, default=[
        ROOT / "runs/v2_authentic_llm_nt_s42/summary_v2_clean.json",
        ROOT / "runs/v2_authentic_llm_nt_realistic_s42/summary_v2_realistic.json",
    ])
    args = ap.parse_args()
    failed = False
    for path in args.summaries:
        rows = rescore_dir(path.parent, path.name, path.stem + "_rescored.json")
        ok = sum(r.get("rescore_status") == "exact" for r in rows)
        print(f"{path}: {ok}/{len(rows)} exactly rescored")
        failed |= ok != len(rows)
    if failed:
        sys.exit("Some episodes cannot be reconstructed. See the per-row status.")


if __name__ == "__main__":
    main()
