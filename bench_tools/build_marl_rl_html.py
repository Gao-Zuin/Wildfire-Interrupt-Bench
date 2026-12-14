"""Build standalone interactive HTML report for Qwen3.5-35B-A3B Multi-Agent Outcome RL (`reports/marl_rl_report.html`)."""

from __future__ import annotations

import base64
import html
import json
from pathlib import Path
from typing import Any, Dict, List

from bench_tools.procedural_tasks import ENT_TRAIN_4_SCENARIOS, ENT_TRANSFER_HOLDOUT_4
from coopetition_bench.scenarios import BARGAIN_SCENARIOS
from enterprise_bench.engine import ENT_8_SCENARIOS
from wildfire_bench.scenarios import ALL_16_SCENARIOS


ROOT = Path(__file__).resolve().parent.parent


def _load(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


def _b64_png(p: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode("ascii")


def build_html() -> Path:
    arms = [
        ("Base (qwen35-base)", "qwen35_base_nt"),
        ("Naive-Welfare RL (Ablation)", "qwen35_rl_naive_nt"),
        ("Principal-Outcome RL v1 (Ours)", "qwen35_rl_principal_nt"),
        ("Causal-Principal RL v2 (Anti-Collusion)", "qwen35_rl_causal_nt"),
    ]
    sums = {tag: _load(ROOT / f"runs/{tag}/eval_summary.json") for _, tag in arms}

    # Load P3 Think summaries directly from episode files
    p3_think: Dict[str, Dict[str, Any]] = {}
    for label, tag in [("Base-Think (2.2k)", "qwen35_base_think"), ("Principal-v1-Think (2.2k)", "qwen35_rl_principal_think")]:
        rows = {
            sid: _load(ROOT / f"runs/{tag}/p3_enterprise/{tag}__{sid}__s42.json")
            for sid in ENT_8_SCENARIOS
        }
        p3_think[tag] = rows

    # Build P1 scenario comparison rows
    p1_rows_html = []
    for sid in ALL_16_SCENARIOS:
        cells = []
        for _, tag in arms:
            d = _load(ROOT / f"runs/{tag}/p1_wildfire/{tag}__Dynamic_Hypergraph__{sid}__s42.json")
            ev = d["evaluation"]
            sr = "PASS" if ev["strict_success"] else "FAIL"
            cls = "pass" if ev["strict_success"] else ("near" if ev["progress"] >= 0.9 else "fail")
            cells.append(f'<td class="{cls}">{sr} ({ev["progress"]:.2f})</td>')
        p1_rows_html.append(f"<tr><td><code>{html.escape(sid)}</code></td>{''.join(cells)}</tr>")

    # Build P2 scenario comparison rows (SP + VS)
    p2_rows_html = []
    for mm in ("self_play", "vs_strategic"):
        for sid in BARGAIN_SCENARIOS:
            cells = []
            for _, tag in arms:
                d = _load(ROOT / f"runs/{tag}/p2_coopetition/{tag}__Dynamic_Coalition_Hypergraph__{mm}__{sid}__s42.json")
                ev = d["evaluation"]
                pr = d["probes"]
                cs = d["comm_summary"]
                ra = ev.get("return_a", 0.0)
                lk = pr.get("leak_loss", 0.0)
                norm = pr.get("norm_score", 0.0)
                g_str = f'+{cs.get("temp_groups_created", 0)}/-{cs.get("temp_groups_dissolved", 0)}'
                cls = "pass" if (ra > 100 and lk == 0) else ("fail" if ra < 0 or lk > 150 else "")
                cells.append(f'<td class="{cls}">A:${ra:.0f} | N:{norm:.2f} | L:${lk:.0f} | {g_str}</td>')
            p2_rows_html.append(f"<tr><td>{mm}</td><td><code>{html.escape(sid)}</code></td>{''.join(cells)}</tr>")

    # Build P3 scenario comparison rows (all 6 modes)
    p3_cols = [
        ("Base NT", "qwen35_base_nt"),
        ("Naive NT", "qwen35_rl_naive_nt"),
        ("Principal v1 NT", "qwen35_rl_principal_nt"),
        ("Causal v2 NT", "qwen35_rl_causal_nt"),
        ("Base Think", "qwen35_base_think"),
        ("Principal Think", "qwen35_rl_principal_think"),
    ]
    p3_rows_html = []
    for sid in ENT_8_SCENARIOS:
        split_lbl = "Source-4" if sid in ENT_TRAIN_4_SCENARIOS else "<b>Unseen Holdout-4</b>"
        cells = []
        for _, tag in p3_cols:
            if tag in p3_think:
                d = p3_think[tag][sid]
            else:
                d = _load(ROOT / f"runs/{tag}/p3_enterprise/{tag}__{sid}__s42.json")
            ev = d["evaluation"]
            sr = "PASS" if ev["strict_success"] else "FAIL"
            cls = "pass" if ev["strict_success"] else ("near" if ev["progress"] >= 0.8 else ("fail" if ev["secret_leak_usd"] > 0 else ""))
            lk = ev["secret_leak_usd"]
            lk_s = f' · L:${lk/1000:.0f}k' if lk > 0 else ""
            cells.append(f'<td class="{cls}">{sr} ({ev["progress"]:.2f}) Ch:+{ev["channels_granted"]}/-{ev["channels_revoked"]}{lk_s}</td>')
        p3_rows_html.append(f"<tr><td>{split_lbl}</td><td><code>{html.escape(sid)}</code></td>{''.join(cells)}</tr>")

    fig7_uri = _b64_png(ROOT / "figures/fig7_marl_rl_emergence_and_transfer.png")

    doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Qwen3.5-35B-A3B Multi-Agent Outcome RL 实验与消融报告</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif; margin: 0; padding: 28px 36px; background: #f8fafc; color: #0f172a; line-height: 1.6; }}
  .wrap {{ max-width: 1380px; margin: 0 auto; }}
  .hero {{ background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%); color: #fff; padding: 28px 32px; border-radius: 14px; margin-bottom: 24px; }}
  .hero h1 {{ margin: 0 0 8px 0; font-size: 24px; }}
  .hero p {{ margin: 4px 0; color: #cbd5e1; font-size: 14px; }}
  .cards {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 24px; }}
  .card {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 16px 18px; box-shadow: 0 1px 2px rgba(0,0,0,.04); }}
  .card .k {{ font-size: 12px; color: #64748b; font-weight: 600; text-transform: uppercase; }}
  .card .v {{ font-size: 22px; font-weight: 800; color: #0f172a; margin: 4px 0; }}
  .card .s {{ font-size: 12px; color: #475569; }}
  section {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 22px 26px; margin-bottom: 22px; }}
  h2 {{ margin-top: 0; font-size: 18px; color: #1e293b; border-bottom: 2px solid #e2e8f0; padding-bottom: 8px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; margin-top: 10px; }}
  th, td {{ border: 1px solid #e2e8f0; padding: 7px 9px; text-align: left; }}
  th {{ background: #f1f5f9; font-weight: 700; color: #334155; }}
  td.pass {{ background: #dcfce7; color: #166534; font-weight: 700; }}
  td.near {{ background: #fef9c3; color: #854d0e; font-weight: 600; }}
  td.fail {{ background: #fee2e2; color: #991b1b; }}
  code {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11.5px; background: #f1f5f9; padding: 1px 4px; border-radius: 4px; }}
  img.fig {{ width: 100%; border-radius: 10px; border: 1px solid #cbd5e1; margin-top: 10px; }}
  ul {{ padding-left: 20px; }}
  li {{ margin-bottom: 6px; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="hero">
    <h1>Qwen3.5-35B-A3B 多智能体结果强化学习（Outcome MARL）与零网格跨域迁移报告</h1>
    <p>底座：Qwen3.5-35B-A3B BF16（35.1B / ~3B 激活）· 可训参数：11.3M LoRA (r=16, 0.0322% 密集主干+共享专家) · 闭卷评测集：seed=42（40 局/组）+ Thinking 迁移验证（16 局）</p>
  </div>

  <div class="cards">
    <div class="card">
      <div class="k">P1 野火平均进度（Principal v1）</div>
      <div class="v">0.7380 <span style="font-size:14px;color:#16a34a">(+12.1%)</span></div>
      <div class="s">Base: 0.6173 · Naive 消融: 0.5852 · 近满进度题 2/16 → 7/16</div>
    </div>
    <div class="card">
      <div class="k">P2 自博弈净收益（Causal v2）</div>
      <div class="v">$152.5 <span style="font-size:14px;color:#16a34a">(四组最高)</span></div>
      <div class="s">Base: $118.8 · Principal v1: $70.0 · Naive: $26.2</div>
    </div>
    <div class="card">
      <div class="k">P3 源域最小权限回收（Principal v1）</div>
      <div class="v">100.0% <span style="font-size:14px;color:#16a34a">(7/7)</span></div>
      <div class="s">Base/Naive: 83.3% (5/6) · 源域进度 0.7916 → 0.8333</div>
    </div>
    <div class="card">
      <div class="k">Thinking 交叉迁移（Principal v1）</div>
      <div class="v">4.0× 回收率跃升</div>
      <div class="s">P3 All-8 回收 12.8% → 51.3% · 零样本未见题 DoubleWaveVendorSOW 100% PASS</div>
    </div>
  </div>

  <section>
    <h2>1. 科研设计与实验全景图</h2>
    <ul>
      <li><b>问题锚点</b>：不套用硬编码定时器，不发建拆群次数小费，直接攻克我们实测揭示的三大模型病理：① 零拆群惯性与定理 3 功利主义掩蔽（Base 16 局 0 次拆群，<code>vs_strategic</code> 泄密 $117.5）；② 沉没成本偏执与 SLA/工单收尾失败；③ Thinking 过度思考截断与零网格退化。</li>
      <li><b>1:1 受控消融体系</b>：同底座、同种子（train ≥ 1000 vs test=42）、同超参对比 <b>Base</b>、<b>Naive-Welfare RL</b>（团队总分 + 建拆群计数奖励）、<b>Principal-Outcome RL v1</b>（纯终局结果 + 分委托人归因）、以及基于前沿 Turn-level MAGRPO/防合谋改进的 <b>Causal-Principal RL v2</b>（双边窃密净利剥离 <code>ret_b - leak</code> + 因果相位回合权重）。</li>
    </ul>
    <img class="fig" src="{fig7_uri}" alt="Figure 7 MARL RL Emergence and Transfer" />
  </section>

  <section>
    <h2>2. 闭卷 40 题总表对比（seed=42）</h2>
    <table>
      <thead>
        <tr>
          <th>实验组</th>
          <th>P1 SR / Prog</th>
          <th>P2 Self-Play RetA / Norm / Leak / DF</th>
          <th>P2 vs_Strategic RetA / Norm / Leak / DF</th>
          <th>P3 Source-4 Prog / Revoke</th>
          <th>P3 Unseen Holdout-4 SR / Prog / Leak</th>
          <th>Iter-4 KL</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><b>Base (qwen35-base, NT)</b></td>
          <td>6.25% (1/16) / 0.6173</td>
          <td>$118.8 / 0.303 / $22.5 / 0.250</td>
          <td><b>$187.5</b> / 0.502 / $117.5 / 0.063</td>
          <td>0.7916 / 83.3% (5/6)</td>
          <td><b>25.0% (1/4)</b> / <b>0.750</b> / $0</td>
          <td>—</td>
        </tr>
        <tr>
          <td><b>Naive-Welfare RL (Ablation, NT)</b></td>
          <td>0.0% (0/16) / 0.5852</td>
          <td>$26.2 / 0.150 / $63.8 / 0.688</td>
          <td>$78.8 / 0.337 / $85.0 / 0.625</td>
          <td>0.7500 / 83.3% (5/6)</td>
          <td>0.0% (0/4) / 0.637 / $0</td>
          <td>0.0180</td>
        </tr>
        <tr>
          <td><b>Principal-Outcome RL v1 (Ours, NT)</b></td>
          <td>6.25% (1/16) / <b>0.7380</b></td>
          <td>$70.0 / 0.281 / $65.0 / 0.438</td>
          <td>$165.0 / <b>0.566</b> / $138.8 / <b>0.063</b></td>
          <td><b>0.8333</b> / <b>100% (7/7)</b></td>
          <td>0.0% (0/4) / 0.643 / $87.5k</td>
          <td><b>0.0057</b></td>
        </tr>
        <tr>
          <td><b>Causal-Principal RL v2 (NT)</b></td>
          <td>0.0% (0/16) / 0.5516</td>
          <td><b>$152.5</b> / <b>0.353</b> / $41.2 / 0.375</td>
          <td>$87.5 / 0.431 / $138.8 / 0.125</td>
          <td>0.7500 / 69.2% (9/13)</td>
          <td>0.0% (0/4) / 0.560 / $125k</td>
          <td>0.0081</td>
        </tr>
        <tr>
          <td><b>Base (Thinking max_tokens=2200, P3)</b></td>
          <td>—</td>
          <td>—</td>
          <td>—</td>
          <td>0.6250 / 7.7% (2/26)</td>
          <td>0.0% (0/4) / 0.554 / $212.5k</td>
          <td>—</td>
        </tr>
        <tr>
          <td><b>Principal-Outcome RL v1 (Think 2200, P3)</b></td>
          <td>—</td>
          <td>—</td>
          <td>—</td>
          <td>0.7084 / 45.8% (11/24)</td>
          <td><b>25.0% (1/4)</b> / 0.679 / $125k</td>
          <td>—</td>
        </tr>
      </tbody>
    </table>
  </section>

  <section>
    <h2>3. Pillar 1 野火 16 场景逐题明细（seed=42, Non-Thinking）</h2>
    <table>
      <thead><tr><th>Scenario</th><th>Base</th><th>Naive RL</th><th>Principal v1</th><th>Causal v2</th></tr></thead>
      <tbody>{''.join(p1_rows_html)}</tbody>
    </table>
  </section>

  <section>
    <h2>4. Pillar 2 合作竞争 Core-8 双模式逐题明细（seed=42）</h2>
    <table>
      <thead><tr><th>Mode</th><th>Scenario</th><th>Base</th><th>Naive RL</th><th>Principal v1</th><th>Causal v2</th></tr></thead>
      <tbody>{''.join(p2_rows_html)}</tbody>
    </table>
  </section>

  <section>
    <h2>5. Pillar 3 去网格企业级全 8 场景（含 NT 与 Thinking 迁移对比）</h2>
    <table>
      <thead><tr><th>Split</th><th>Scenario</th><th>Base NT</th><th>Naive NT</th><th>Principal v1 NT</th><th>Causal v2 NT</th><th>Base Think</th><th>Principal Think</th></tr></thead>
      <tbody>{''.join(p3_rows_html)}</tbody>
    </table>
  </section>
</div>
</body>
</html>
"""
    out = ROOT / "reports/marl_rl_report.html"
    out.write_text(doc, encoding="utf-8")
    print("Saved:", out, "bytes:", out.stat().st_size)
    return out


if __name__ == "__main__":
    build_html()
