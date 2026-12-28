"""Configuration-aware local episode storage shared by the wildfire CLIs."""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from functools import lru_cache
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from real_world_grounding.real_world_evaluator_v2 import SCORE_VERSION, score_triage_inputs

ROOT = Path(__file__).resolve().parents[1]


def _digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@lru_cache(maxsize=256)
def _file_hash(path, size, mtime_ns):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _hash_files(paths):
    hashes = {}
    for path in paths:
        info = path.stat()
        hashes[path.parent.name + "/" + path.name] = _file_hash(path, info.st_size, info.st_mtime_ns)
    return _digest(hashes)


def run_config(args, runner, *, historical=False, **settings):
    files = [f for d in ("wildfire_bench", "real_world_grounding", "baselines")
             for f in (ROOT / d).glob("*.py") if not f.name.startswith("test_")]
    files.extend(f for f in (ROOT / "real_world_grounding").glob("*.json")
                 if f.name in ("distilled_priors.json", "real_ics209_extracted_cases.json"))
    try:
        langgraph = version("langgraph")
    except PackageNotFoundError:
        langgraph = None
    config = {
        "schema": 2, "runner": runner, "model": args.model, "max_tokens": args.max_tokens,
        "endpoint_sha256": _digest(args.base_url.rstrip("/")), "enable_thinking": args.enable_thinking,
        "seed": args.seed, "noise_level": args.noise_level, "score_version": SCORE_VERSION,
        "code_sha256": _hash_files(files), "python": sys.version.split()[0], "langgraph": langgraph,
        **settings,
    }
    if historical:
        from real_world_grounding.ics209_stream_compiler import ICS_DIR
        config["reports_sha256"] = _hash_files(
            ICS_DIR / f"ics209-plus-wf_{part}_1999to2020.csv"
            for part in ("incidents", "sitreps", "complex_associations"))
    return config


def write_json(path, obj):
    """Publish only complete files. A partial run remains explicitly incomplete."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False)
    try:
        with temp:
            json.dump(obj, temp, ensure_ascii=False, indent=2, allow_nan=False)
        os.replace(temp.name, path)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def _load(path):
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
        return obj if isinstance(obj, dict) else {}
    except (OSError, ValueError):
        return {}


def valid_result(res, sid, arch, config):
    if (res.get("run_config") != config or res.get("scenario_id") != sid or
            res.get("topology") != arch or res.get("seed") != config["seed"] or
            res.get("noise_level") != config["noise_level"]):
        return False
    try:
        ev, usage = res["evaluation"], res["llm_usage"]
        if not isinstance(ev["strict_success"], bool) or len(res["step_trace"]) != ev["step"]:
            return False
        if (sum(len(step["calls"]) for step in res["step_trace"]) != usage["calls"] or
                any(step["woken_count"] != len(step["decisions"]) for step in res["step_trace"])):
            return False
        if sid.startswith("WF_V2_"):
            raw = res["triage_inputs"]
            if any(raw[k] != res[k] for k in ("scenario_id", "seed", "noise_level")):
                return False
            if score_triage_inputs(raw) != res["real_world_triage"]:
                return False
            if config["runner"] == "v2":
                for field in ("witness_triage", "ifelse_triage"):
                    source = res["reference_inputs"][field]
                    if any(source[k] != raw[k] for k in ("scenario_id", "seed", "noise_level")):
                        return False
                    if score_triage_inputs(source)["triage_score"] != res["reference_scores"][field]:
                        return False
    except (KeyError, TypeError, AttributeError, ValueError, OverflowError):
        return False
    return True


class RunBook:
    """Keep batches under a common configuration and retain old configurations separately."""

    def __init__(self, directory, config, tasks, *, prefix, resume, summary_name=None):
        self.directory = Path(directory)
        self.config = config
        self.key = _digest(config)[:20]
        self.manifest = self.directory / "manifests" / (self.key + ".json")
        self.summary_name = summary_name
        if Path(prefix).name != prefix:
            raise ValueError("Run tag must be a filename component")
        old = _load(self.manifest)
        self.rows = {}
        if old.get("run_config") == config:
            for row in old["episodes"]:
                key = row["scenario_id"], row["topology"]
                self.rows[key] = dict(row, execution="previous_batch", new_calls=0)
        self.cached = {}
        for sid, arch in tasks:
            key = sid, arch
            if Path(sid).name != sid or Path(arch).name != arch:
                raise ValueError("Unsafe scenario or architecture name")
            name = f"{prefix}__{self.key}__{arch}__{sid}__s{config['seed']}.json"
            prior = self.rows.get(key, {})
            row = {"scenario_id": sid, "topology": arch, "arch": arch,
                   "seed": config["seed"], "noise_level": config["noise_level"],
                   "episode_file": name, "run_config": config, "status": "PENDING",
                   "execution": "pending", "new_calls": 0}
            self.rows[key] = row
            if resume and prior.get("status") == "OK":
                rec = _load(self.directory / name)
                if valid_result(rec, sid, arch, config):
                    self.cached[key] = rec
                    self._complete(row, rec, "cached")
        # Never leave a success row pointing at a removed or invalid earlier batch.
        for key, row in self.rows.items():
            if row["status"] == "OK" and row["execution"] == "previous_batch":
                fp = self.directory / row["episode_file"]
                if not valid_result(_load(fp), *key, config):
                    row.update(status="INCOMPLETE" if fp.exists() else "MISSING")
                    for field in ("triage", "llm_usage", "witness_triage", "ifelse_triage"):
                        row.pop(field, None)
        self.save()

    def _complete(self, row, res, execution):
        row.update(status="OK", llm_usage=res["llm_usage"], execution=execution,
                   new_calls=res["llm_usage"]["calls"] if execution == "executed" else 0)
        if "real_world_triage" in res:
            row["triage"] = res["real_world_triage"]
        row.update(res.get("reference_scores", {}))

    def start(self, sid, arch):
        self.rows[sid, arch].update(status="RUNNING", execution="running", new_calls=None)
        self.save()

    def complete(self, sid, arch, res):
        res["run_config"] = self.config
        if not valid_result(res, sid, arch, self.config):
            raise ValueError(f"Inconsistent episode for {sid} and {arch}")
        row = self.rows[sid, arch]
        write_json(self.directory / row["episode_file"], res)
        self._complete(row, res, "executed")
        self.save()

    def fail(self, sid, arch, exc):
        status = "TIMEOUT" if isinstance(exc, TimeoutError) else "ERROR"
        self.rows[sid, arch].update(status=status, execution="failed",
                                    error_type=type(exc).__name__, new_calls=None)
        self.save()

    def save(self):
        rows = [self.rows[key] for key in sorted(self.rows)]
        manifest = {"run_config": self.config, "configuration_id": self.key, "episodes": rows}
        write_json(self.manifest, manifest)
        write_json(self.directory / "run_manifest.json", manifest)
        if self.summary_name:
            # The stable name is a view of a single configuration, never a mixed leaderboard.
            write_json(self.directory / ("summary__" + self.key + ".json"), rows)
            write_json(self.directory / self.summary_name, rows)
