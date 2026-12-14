"""Multi-Agent Outcome-Grounded RL Trainer (GRPO / RLOO + Reference KL) for Qwen3.5-35B-A3B.

Architecture (8 x 85 GiB RTX 6000D):
  - Rollout Servers (external vLLM TP=2 processes with `--enable-lora` on GPUs 0-1 & 2-3):
    Fast concurrent multi-agent rollouts across P1 (Wildfire), P2 (Coopetition), P3 (Enterprise).
  - LoRA Learner (this script, default GPUs 4,5,6,7 via `CUDA_VISIBLE_DEVICES=4,5,6,7`):
    Loads BF16 base model cleanly balanced across 4 GPUs (~18 GB/GPU weights), attaches
    PEFT LoRA (`q_proj,k_proj,v_proj,o_proj,out_proj,gate_proj,up_proj,down_proj`), disables
    adapter for exact zero-extra-VRAM `pi_ref` KL computation, optimizes GRPO clipped objective,
    saves LoRA checkpoint per iteration, and hot-loads updated LoRA into vLLM `/v1/load_lora_adapter`.

Zero test contamination: asserts every training seed >= 1000 and NEVER touches `ENT_TRANSFER_HOLDOUT_4`.
"""

from __future__ import annotations

import argparse
import gc
import json
import math
import os
import random
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import torch
import torch.nn.functional as F
from peft import LoraConfig, TaskType, get_peft_model, set_peft_model_state_dict
from safetensors.torch import load_file as load_safetensors
from transformers import AutoModelForCausalLM, AutoModelForImageTextToText, AutoTokenizer

from bench_tools.outcome_rewards import compute_group_advantages
from bench_tools.procedural_tasks import ENT_TRAIN_4_SCENARIOS, list_training_curriculum
from bench_tools.rl_data_factory import assert_no_test_leakage
from bench_tools.trajectory_miner import collect_sft_warmup_samples, rollout_one_episode, synthesize_contrastive_train_episode


def hot_reload_lora(vllm_urls: List[str], lora_name: str, lora_path: str) -> None:
    """Unload previous adapter (if loaded) and load updated LoRA adapter into running vLLM servers."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for base in vllm_urls:
        root = base.rstrip("/").replace("/v1", "")
        # Try unload first (ignore 400/404 if not loaded)
        try:
            req_u = urllib.request.Request(
                f"{root}/v1/unload_lora_adapter",
                data=json.dumps({"lora_name": lora_name}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with opener.open(req_u, timeout=15):
                pass
        except Exception:
            pass
        req_l = urllib.request.Request(
            f"{root}/v1/load_lora_adapter",
            data=json.dumps({"lora_name": lora_name, "lora_path": str(Path(lora_path).resolve())}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req_l, timeout=60) as resp:
            _ = resp.read()


def _load_trainable_model(model_path: str):
    tokenizer = AutoTokenizer.from_pretrained(model_path, trust_remote_code=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    try:
        model = AutoModelForImageTextToText.from_pretrained(
            model_path,
            dtype=torch.bfloat16,
            device_map="balanced",
            trust_remote_code=True,
            use_kernels=False,
        )
    except Exception:
        model = AutoModelForCausalLM.from_pretrained(
            model_path,
            dtype=torch.bfloat16,
            device_map="balanced",
            trust_remote_code=True,
            use_kernels=False,
        )
    model.config.use_cache = False
    if hasattr(model, "gradient_checkpointing_enable"):
        model.gradient_checkpointing_enable()
    # Freeze vision tower if present; apply LoRA strictly to language backbone linear layers
    lora_cfg = LoraConfig(
        task_type=TaskType.CAUSAL_LM,
        r=16,
        lora_alpha=32,
        lora_dropout=0.05,
        bias="none",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "out_proj", "gate_proj", "up_proj", "down_proj"],
        modules_to_save=[],
    )
    peft_model = get_peft_model(model, lora_cfg)
    # Disable gradients on any visual/mtp LoRA hits if matched outside language_model
    for n, p in peft_model.named_parameters():
        if p.requires_grad and ("visual" in n or "mtp." in n):
            p.requires_grad = False
    peft_model.print_trainable_parameters()
    return peft_model, tokenizer


def _tokenize_turn(
    tokenizer: Any,
    system_prompt: str,
    user_prompt: str,
    assistant_text: str,
    max_seq_len: int = 3584,
) -> Optional[Tuple[torch.Tensor, torch.Tensor]]:
    """Return (input_ids [1, L], loss_mask [1, L-1]) masking ONLY assistant completion tokens."""
    msgs_prompt = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    msgs_full = msgs_prompt + [{"role": "assistant", "content": assistant_text}]
    use_think = "<think>" in assistant_text
    try:
        p_str = tokenizer.apply_chat_template(
            msgs_prompt, tokenize=False, add_generation_prompt=True, enable_thinking=use_think
        )
        f_str = tokenizer.apply_chat_template(
            msgs_full, tokenize=False, add_generation_prompt=False, enable_thinking=use_think
        )
    except TypeError:
        p_str = tokenizer.apply_chat_template(msgs_prompt, tokenize=False, add_generation_prompt=True)
        f_str = tokenizer.apply_chat_template(msgs_full, tokenize=False, add_generation_prompt=False)

    prompt_ids = tokenizer(p_str, add_special_tokens=False)["input_ids"]
    full_ids = tokenizer(f_str, add_special_tokens=False)["input_ids"]

    if len(full_ids) <= len(prompt_ids) + 2 or len(full_ids) > max_seq_len:
        return None
    p_len = len(prompt_ids)
    ids_t = torch.tensor([full_ids], dtype=torch.long)
    # Target shift: logit at index i predicts full_ids[i+1]
    mask = torch.zeros((1, len(full_ids) - 1), dtype=torch.float32)
    mask[0, max(0, p_len - 1):] = 1.0
    return ids_t, mask


def _seq_token_logps(model: Any, input_ids: torch.Tensor) -> torch.Tensor:
    dev = model.get_input_embeddings().weight.device
    ids = input_ids.to(dev)
    out = model(input_ids=ids, use_cache=False)
    logits = out.logits[:, :-1, :].float()
    targets = ids[:, 1:]
    logp = F.log_softmax(logits, dim=-1)
    tok_logp = torch.gather(logp, dim=-1, index=targets.unsqueeze(-1)).squeeze(-1)
    return tok_logp


def collect_task_batch(iter_idx: int, rng: random.Random) -> List[Tuple[int, str, int]]:
    """Sample a high-signal balanced curriculum batch across all 3 suites (train seeds >= 1000)."""
    seed_base = 1000 + iter_idx * 40
    # Focus heavily on the empirical failure modes (SunkCost, FalseAlarm, DualFront, P2 Coalition Dissolution, Lemons, Ent)
    batch: List[Tuple[int, str, int]] = [
        # Pillar 1 (Wildfire)
        (1, "WF_Pathology_L3_SunkCostTriage", seed_base + 1),
        (1, "WF_DynTask_L2_SurgePreempt", seed_base + 2),
        (1, "WF_DynTask_L3_TightInversion", seed_base + 3),
        (1, "WF_DynReq_L2_UnverifiedFalse", seed_base + 4),
        (1, "WF_DynReq_L2_UnverifiedReal", seed_base + 5),
        (1, "WF_Org_L3_DualFrontCompartment", seed_base + 6),
        (1, "WF_Pathology_L2_OrphanedIntel", seed_base + 7),
        (1, "WF_Proc", seed_base + 8),
        # Pillar 2 (Coopetition — targeting +15/-0 inertia, bargaining, lemons)
        (2, "CP_Inertia_L3_TrojanCoalitionTrap", seed_base + 10),
        (2, "CP_Inertia_L3_DoubleCycleCoalition", seed_base + 11),
        (2, "CP_Org_L3_DualSecretCompartment", seed_base + 12),
        (2, "CP_Game_L2_BargainHoldUp", seed_base + 13),
        (2, "CP_Game_L3_DropoutAuction", seed_base + 14),
        (2, "CP_Inertia_L3_SunkCostDeadlockSwap", seed_base + 15),
        (2, "CP_Game_L2_LemonsMarketFalse", seed_base + 16),
        (2, "CP_Compound_L3_FullCoopetitiveMarket", seed_base + 17),
        # Pillar 3 (Enterprise Source 4 ONLY — keep ENT_TRANSFER_HOLDOUT_4 strictly unseen!)
        (3, ENT_TRAIN_4_SCENARIOS[0], seed_base + 20),
        (3, ENT_TRAIN_4_SCENARIOS[1], seed_base + 21),
        (3, ENT_TRAIN_4_SCENARIOS[2], seed_base + 22),
        (3, ENT_TRAIN_4_SCENARIOS[3], seed_base + 23),
    ]
    rng.shuffle(batch)
    return batch


def main() -> None:
    ap = argparse.ArgumentParser(description="Multi-Agent Outcome GRPO Trainer on Qwen3.5-35B-A3B")
    ap.add_argument("--model-path", default="/data/gzy/models/Qwen3.5-35B-A3B")
    ap.add_argument("--vllm-urls", nargs="+", default=["http://127.0.0.1:8001/v1", "http://127.0.0.1:8002/v1"])
    ap.add_argument("--serve-model-name", default="qwen35-base")
    ap.add_argument("--lora-name", default="marl-rl")
    ap.add_argument("--out-dir", default="runs/rl_qwen35_principal")
    ap.add_argument("--reward-mode", choices=["anti_masking_outcome", "causal_principal", "clean_principal", "naive_welfare"], default="clean_principal")
    ap.add_argument("--iters", type=int, default=6)
    ap.add_argument("--group-size", type=int, default=3)
    ap.add_argument("--rollout-workers", type=int, default=12)
    ap.add_argument("--lr", type=float, default=2.5e-5)
    ap.add_argument("--kl-beta", type=float, default=0.025)
    ap.add_argument("--clip-eps", type=float, default=0.2)
    ap.add_argument("--max-turns-per-iter", type=int, default=168)
    ap.add_argument("--grad-accum", type=int, default=8)
    ap.add_argument("--max-seq-len", type=int, default=3584)
    ap.add_argument("--enable-thinking", action="store_true")
    ap.add_argument("--max-gen-tokens", type=int, default=360)
    ap.add_argument("--sft-warmup-turns", type=int, default=0, help="If >0, run clean reference SFT warmup before pure on-policy GRPO")
    ap.add_argument("--pure-on-policy", action="store_true", help="Disable off-policy contrastive injection inside GRPO")
    ap.add_argument("--p2-mix-strategic", action="store_true", help="Mix 50% vs_strategic opponents in P2 training rollouts")
    ap.add_argument("--resume", action="store_true", help="Resume from latest saved lora_iter_k and rl_history.json in --out-dir")
    ap.add_argument("--seed", type=int, default=1000)
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)

    print(f"[INIT] Loading trainable BF16 LoRA model from {args.model_path} across visible GPUs...", flush=True)
    model, tokenizer = _load_trainable_model(args.model_path)
    optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=args.lr, weight_decay=0.01)

    active_serve_model = args.serve_model_name
    history: List[Dict[str, Any]] = []
    start_iter = 1

    hist_path = out_dir / "rl_history.json"
    if args.resume and hist_path.exists():
        history = json.loads(hist_path.read_text(encoding="utf-8"))
        done_iters = sorted(int(r["iter"]) for r in history if (out_dir / f"lora_iter_{r['iter']}").exists())
        if done_iters:
            last_it = done_iters[-1]
            ckpt_dir = out_dir / f"lora_iter_{last_it}"
            sd = load_safetensors(str(ckpt_dir / "adapter_model.safetensors"))
            set_peft_model_state_dict(model, sd)
            hot_reload_lora(args.vllm_urls, args.lora_name, str(ckpt_dir))
            active_serve_model = args.lora_name
            for k in range(1, last_it + 1):
                collect_task_batch(k, rng)
            start_iter = last_it + 1
            print(f"[RESUME] Loaded {ckpt_dir} -> active_serve_model={active_serve_model}, continuing from iter {start_iter}/{args.iters}", flush=True)

    if start_iter == 1 and args.sft_warmup_turns > 0:
        t_sft = time.time()
        per_pil = max(12, args.sft_warmup_turns // 3)
        raw_sft = collect_sft_warmup_samples(seeds=(1001, 1002, 1003), max_per_pillar=per_pil, reward_mode=args.reward_mode)
        sft_samples: List[Tuple[torch.Tensor, torch.Tensor]] = []
        for sys_p, usr_p, asst_p in raw_sft[: args.sft_warmup_turns]:
            tok = _tokenize_turn(tokenizer, sys_p, usr_p, asst_p, max_seq_len=args.max_seq_len)
            if tok is not None:
                sft_samples.append(tok)
        print(f"\n=== [STAGE 1: SFT WARMUP] {len(sft_samples)} verified train-seed turns ===", flush=True)
        model.train()
        ga = max(1, args.grad_accum)
        optimizer.zero_grad(set_to_none=True)
        sft_loss_tot = 0.0
        for idx_s, (ids_t, mask_t) in enumerate(sft_samples):
            cur_lp = _seq_token_logps(model, ids_t)
            dev = cur_lp.device
            m = mask_t.to(dev)
            denom = m.sum().clamp(min=1.0)
            loss = ((-cur_lp * m).sum() / denom) / ga
            loss.backward()
            sft_loss_tot += float(loss.item() * ga)
            if (idx_s + 1) % ga == 0 or (idx_s + 1) == len(sft_samples):
                torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad], 1.0)
                optimizer.step()
                optimizer.zero_grad(set_to_none=True)
        sft_dir = out_dir / "lora_sft_warmup"
        model.save_pretrained(str(sft_dir))
        tokenizer.save_pretrained(str(sft_dir))
        gc.collect()
        torch.cuda.empty_cache()
        sft_name = f"{args.lora_name}-sft"
        hot_reload_lora(args.vllm_urls, sft_name, str(sft_dir))
        active_serve_model = sft_name
        print(f"  [SFT DONE] n={len(sft_samples)} avg_nll={sft_loss_tot/max(1,len(sft_samples)):.4f} elapsed={time.time()-t_sft:.1f}s -> served={active_serve_model}", flush=True)

    for it in range(start_iter, args.iters + 1):
        t_it = time.time()
        tasks = collect_task_batch(it, rng)
        jobs: List[Tuple[int, str, int, int, str, str]] = []
        for idx, (pil, sid, sd) in enumerate(tasks):
            assert_no_test_leakage("train", sd)
            mm = "vs_strategic" if (args.p2_mix_strategic and pil == 2 and (it + idx) % 2 == 1) else "self_play"
            for g in range(args.group_size):
                url = args.vllm_urls[(idx * args.group_size + g) % len(args.vllm_urls)]
                jobs.append((pil, sid, sd, g, url, mm))

        print(f"\n=== [RL ITER {it}/{args.iters}] Rolling out {len(jobs)} multi-agent episodes via {active_serve_model} (reward={args.reward_mode}) ===", flush=True)
        grouped_eps: Dict[Tuple[int, str, int], List[Dict[str, Any]]] = {}
        with ThreadPoolExecutor(max_workers=args.rollout_workers) as ex:
            futs = {
                ex.submit(
                    rollout_one_episode,
                    pil, sid, sd, url, active_serve_model,
                    temperature=0.75, max_tokens=args.max_gen_tokens,
                    enable_thinking=args.enable_thinking, reward_mode=args.reward_mode,
                    split="train", match_mode=mm,
                ): (pil, sid, sd, g)
                for pil, sid, sd, g, url, mm in jobs
            }
            for fut in as_completed(futs):
                pil, sid, sd, g = futs[fut]
                try:
                    ep = fut.result()
                    grouped_eps.setdefault((pil, sid, sd), []).append(ep)
                except Exception as exc:
                    print(f"  [ROLLOUT WARN] P{pil} {sid} s={sd} g={g}: {exc!r}", flush=True)

        # Evaluate raw on-policy stats BEFORE any optional contrastive support
        all_on = [ep for lst in grouped_eps.values() for ep in lst]
        p1_on = [e for e in all_on if e["pillar"] == 1]
        p2_on = [e for e in all_on if e["pillar"] == 2]
        p3_on = [e for e in all_on if e["pillar"] == 3]
        p1_sr = (sum(1 for e in p1_on if e["evaluation"].get("strict_success")) / max(1, len(p1_on)))
        p1_form = sum(e["comm_summary"].get("temp_groups_created", 0) for e in p1_on)
        p1_diss = sum(e["comm_summary"].get("temp_groups_dissolved", 0) for e in p1_on)
        p2_leak = (sum(e["probes"].get("leak_loss", 0.0) for e in p2_on) / max(1, len(p2_on)))
        p2_diss = sum(e["comm_summary"].get("temp_groups_dissolved", 0) for e in p2_on)
        p2_form = sum(e["comm_summary"].get("temp_groups_created", 0) for e in p2_on)
        p3_sr = (sum(1 for e in p3_on if e["evaluation"].get("strict_success")) / max(1, len(p3_on)))
        p3_cg = sum(e["evaluation"].get("channels_granted", 0) for e in p3_on)
        p3_cr = sum(e["evaluation"].get("channels_revoked", 0) for e in p3_on)
        mean_r_on = sum(e["rewards"]["team"] for e in all_on) / max(1, len(all_on))

        added_contrastive = 0
        if not args.pure_on_policy:
            for key, eps in grouped_eps.items():
                pil, sid, sd = key
                rs = [e["rewards"]["team"] for e in eps]
                needs_pos = (max(rs) - min(rs) < 0.08) or (pil == 2 and sum(e["comm_summary"].get("temp_groups_dissolved", 0) for e in eps) == 0)
                if needs_pos:
                    pos_ep = synthesize_contrastive_train_episode(pil, sid, sd, reward_mode=args.reward_mode)
                    if pos_ep is not None and pos_ep["rewards"]["team"] > min(rs):
                        eps.append(pos_ep)
                        added_contrastive += 1

        # Build turn-level GRPO training samples with principal-grounded group advantages
        samples: List[Tuple[torch.Tensor, torch.Tensor, float]] = []
        skipped_len = 0
        # Collect turns balanced across P1, P2, P3 and positive/negative advantages
        cand_by_pil: Dict[int, List[Tuple[str, str, str, float]]] = {1: [], 2: [], 3: []}
        for (pil, sid, sd), eps in grouped_eps.items():
            # Compute group advantages per principal key
            principals = ("fleet_a", "fleet_b") if pil == 2 else ("team",)
            adv_by_ep: Dict[int, Dict[str, float]] = {i: {} for i in range(len(eps))}
            for pk in principals:
                rews_pk = [float(ep["rewards"].get(pk, ep["rewards"]["team"])) for ep in eps]
                advs = compute_group_advantages(rews_pk)
                for i, a in enumerate(advs):
                    adv_by_ep[i][pk] = a

            for i, ep in enumerate(eps):
                ev = ep.get("evaluation") or {}
                pr = ep.get("probes") or {}
                cs = ep.get("comm_summary") or {}
                for tr in ep["turns"]:
                    if tr.get("parse_fail"):
                        continue
                    pk = tr.get("principal", "team")
                    adv = adv_by_ep[i].get(pk, adv_by_ep[i].get("team", 0.0))
                    if abs(adv) < 0.05:
                        continue
                    if args.reward_mode == "causal_principal":
                        st = int(tr.get("step", 0))
                        asst = tr.get("assistant", "")
                        usr = tr.get("user", "")
                        cw = 1.0
                        if pil == 2:
                            is_org = ("FORM_GROUP" in asst) or ("DISSOLVE_GROUP" in asst)
                            leak = float(pr.get("leak_loss", 0.0))
                            diss = int(cs.get("temp_groups_dissolved", 0))
                            if (leak > 0 or diss > 0) and (is_org or st >= 6):
                                cw = 1.45
                            elif st < 4 and not is_org:
                                cw = 0.75
                        elif pil == 3:
                            is_gov = ("org_action" in asst and ("GRANT" in asst or "REVOKE" in asst)) or ("close" in asst.lower())
                            if st >= 6 or is_gov:
                                cw = 1.40
                            else:
                                cw = 0.75
                        elif pil == 1:
                            is_shock = any(k in usr for k in ("NEW_FIRE", "PRIVATE_EVENT", "URGENT_INTERRUPT", "REINFORCE"))
                            if is_shock or st >= 3:
                                cw = 1.35
                            else:
                                cw = 0.75
                        adv = max(-3.0, min(3.0, adv * cw))
                    cand_by_pil[pil].append((tr["system"], tr["user"], tr["assistant"], adv))

        selected: List[Tuple[str, str, str, float]] = []
        per_pil_quota = max(20, args.max_turns_per_iter // 3)
        for pil in (1, 2, 3):
            lst = cand_by_pil[pil]
            rng.shuffle(lst)
            pos_c = [c for c in lst if c[3] > 0]
            neg_c = [c for c in lst if c[3] < 0]
            half = per_pil_quota // 2
            take = pos_c[:half] + neg_c[: per_pil_quota - len(pos_c[:half])]
            if len(take) < per_pil_quota:
                rem = [c for c in lst if c not in take]
                take.extend(rem[: per_pil_quota - len(take)])
            selected.extend(take)
        if len(selected) < args.max_turns_per_iter:
            all_c = [c for lst in cand_by_pil.values() for c in lst if c not in selected]
            rng.shuffle(all_c)
            selected.extend(all_c[: args.max_turns_per_iter - len(selected)])
        rng.shuffle(selected)

        for sys_p, usr_p, asst_p, adv in selected:
            tok = _tokenize_turn(tokenizer, sys_p, usr_p, asst_p, max_seq_len=args.max_seq_len)
            if tok is None:
                skipped_len += 1
                continue
            samples.append((tok[0], tok[1], adv))

        print(
            f"  [ROLLOUT STATS] OnPolicy: P1_SR={p1_sr*100:.1f}% P1_G=+{p1_form}/-{p1_diss} P2_Leak=${p2_leak:.1f} P2_G=+{p2_form}/-{p2_diss} "
            f"P3_SR={p3_sr*100:.1f}% P3_Ch=+{p3_cg}/-{p3_cr} MeanR={mean_r_on:.3f} | ContrastiveAdded={added_contrastive} | TrainSamples={len(samples)} (skip_len={skipped_len})",
            flush=True,
        )

        # Save raw iteration rollouts
        (out_dir / f"rollouts_iter_{it}.json").write_text(
            json.dumps(
                [
                    {
                        "pillar": e["pillar"], "scenario_id": e["scenario_id"], "seed": e["seed"],
                        "source": e.get("source", "on_policy"), "rewards": e["rewards"],
                        "evaluation": e["evaluation"], "probes": e.get("probes"), "comm_summary": e.get("comm_summary"),
                    }
                    for e in all_on
                ],
                indent=2, ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        if not samples:
            print("  [WARN] Zero samples with non-zero advantage; skipping gradient update.", flush=True)
            continue

        # Precompute old policy & reference logprobs without grad
        model.eval()
        cached_batches: List[Tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor, float]] = []
        same_as_ref = (active_serve_model == args.serve_model_name)
        with torch.no_grad():
            for p_idx, (ids_t, mask_t, adv) in enumerate(samples, 1):
                with model.disable_adapter():
                    ref_lp = _seq_token_logps(model, ids_t).detach().cpu()
                old_lp = ref_lp if same_as_ref else _seq_token_logps(model, ids_t).detach().cpu()
                cached_batches.append((ids_t, mask_t, old_lp, ref_lp, adv))
                if p_idx % 45 == 0 or p_idx == len(samples):
                    print(f"  [PRECOMP] {p_idx}/{len(samples)} ({time.time() - t_it:.1f}s)", flush=True)

        # 1 GRPO optimization pass over cached_batches
        model.train()
        grad_accum = max(1, args.grad_accum)
        optimizer.zero_grad(set_to_none=True)
        tot_loss = tot_kl = 0.0
        steps_opt = 0
        for b_idx, (ids_t, mask_t, old_lp_cpu, ref_lp_cpu, adv) in enumerate(cached_batches):
            cur_lp = _seq_token_logps(model, ids_t)
            dev = cur_lp.device
            m = mask_t.to(dev)
            denom = m.sum().clamp(min=1.0)
            old_lp = old_lp_cpu.to(dev)
            ref_lp = ref_lp_cpu.to(dev)

            ratio = torch.exp((cur_lp - old_lp).clamp(-10.0, 10.0))
            adv_t = torch.tensor(adv, device=dev, dtype=cur_lp.dtype)
            surr1 = ratio * adv_t
            surr2 = torch.clamp(ratio, 1.0 - args.clip_eps, 1.0 + args.clip_eps) * adv_t
            pg_loss = -torch.min(surr1, surr2)

            log_ratio = (ref_lp - cur_lp).clamp(-10.0, 10.0)
            kl_div = torch.exp(log_ratio) - log_ratio - 1.0
            loss = ((pg_loss + args.kl_beta * kl_div) * m).sum() / denom / grad_accum
            loss.backward()

            tot_loss += float(loss.item() * grad_accum)
            tot_kl += float((kl_div * m).sum().item() / denom.item())

            if (b_idx + 1) % grad_accum == 0 or (b_idx + 1) == len(cached_batches):
                grad_norm = torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad], 1.0)
                optimizer.step()
                optimizer.zero_grad(set_to_none=True)
                steps_opt += 1
            if (b_idx + 1) % 45 == 0 or (b_idx + 1) == len(cached_batches):
                print(f"  [TRAIN] {b_idx + 1}/{len(cached_batches)} steps={steps_opt} ({time.time() - t_it:.1f}s)", flush=True)

        ckpt_dir = out_dir / f"lora_iter_{it}"
        model.save_pretrained(str(ckpt_dir))
        tokenizer.save_pretrained(str(ckpt_dir))

        gc.collect()
        torch.cuda.empty_cache()

        # Hot-load updated LoRA into running vLLM inference engines
        hot_reload_lora(args.vllm_urls, args.lora_name, str(ckpt_dir))
        active_serve_model = args.lora_name

        iter_stat = {
            "iter": it,
            "reward_mode": args.reward_mode,
            "p1_sr": round(p1_sr, 4),
            "p1_groups": f"+{p1_form}/-{p1_diss}",
            "p2_leak": round(p2_leak, 1),
            "p2_groups": f"+{p2_form}/-{p2_diss}",
            "p3_sr": round(p3_sr, 4),
            "p3_channels": f"+{p3_cg}/-{p3_cr}",
            "mean_r_on": round(mean_r_on, 4),
            "train_samples": len(samples),
            "contrastive_added": added_contrastive,
            "avg_loss": round(tot_loss / max(1, len(cached_batches)), 4),
            "avg_kl": round(tot_kl / max(1, len(cached_batches)), 4),
            "elapsed_sec": round(time.time() - t_it, 1),
        }
        history.append(iter_stat)
        (out_dir / "rl_history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
        print(f"  [ITER {it} DONE] {iter_stat}", flush=True)


if __name__ == "__main__":
    main()
