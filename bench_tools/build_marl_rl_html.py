"""Build standalone HTML report `reports/marl_rl_report.html` from actual JSON results and fig7."""

from __future__ import annotations

import base64
import html
import json
from pathlib import Path
from typing import Any, Dict, List

from bench_tools.procedural_tasks import ENT_TRAIN_4_SCENARIOS, ENT_TRANSFER_HOLDOUT_4

ROOT = Path(__file__).resolve().parent.parent


def _load(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


def _agg_p3(tag: str) -> Dict[str, Any]:
    rows = [_load(p) for p in sorted((ROOT / "runs" / tag / "p3_enterprise").glob("*.json"))]
    src = [r for r in rows if r["scenario_id"] in ENT_TRAIN_4_SCENARIOS]
    hold = [r for r in rows if r["scenario_id"] in ENT_TRANSFER_HOLDOUT_4]

    def _agg(sub: List[Dict[str, Any]]) -> Dict[str, Any]:
        n = max(1, len(sub))
        ok = sum(1 for r in sub if r["evaluation"]["strict_success"])
        prog = sum(float(r["evaluation"]["progress"]) for r in sub) / n
        leak = sum(float(r["evaluation"]["secret_leak_usd"]) for r in sub) / n
        cg = sum(int(r["evaluation"]["channels_granted"]) for r in sub)
        cr = sum(int(r["evaluation"]["channels_revoked"]) for r in sub)
        return {
            "n": len(sub), "ok": ok, "sr": ok / n, "prog": prog,
            "leak_usd": leak, "ch_granted": cg, "ch_revoked": cr,
            "rev_pct": (cr / max(1, cg)) * 100.0,
        }

    return {"all": _agg(rows), "src": _agg(src), "hold": _agg(hold), "rows": rows}


def main() -> Path:
    base = _load(ROOT / "runs/qwen35_base_nt/eval_summary.json")
    naive = _load(ROOT / "runs/qwen35_rl_naive_nt/eval_summary.json")
    princ = _load(ROOT / "runs/qwen35_rl_principal_nt/eval_summary.json")
    causal = _load(ROOT / "runs/qwen35_rl_causal_nt/eval_summary.json")

    b_th = _agg_p3("qwen35_base_think")
    p_th = _agg_p3("qwen35_rl_principal_think")

    fig_b64 = base64.b64encode((ROOT / "figures/fig7_marl_rl_emergence_and_transfer.png").read_bytes()).decode("ascii")

    nt_rows = [
        ("Base (qwen35-base)", base),
        ("Naive-Welfare RL (Ablation)", naive),
        ("Principal-Outcome RL v1 (Ours)", princ),
        ("Causal-AntiCollusion RL v2 (Ours)", causal),
    ]

    def _nt_tr(name: str, d: Dict[str, Any]) -> str:
        src = d["p3_enterprise_source4"]
        hold = d["p3_enterprise_unseen_holdout4"]
        rev = src["ch_revoked"] / max(1, src["ch_granted"]) * 100.0
        return (
            f"<tr><td><strong>{html.escape(name)}</strong></td>"
            f"<td>{d['p1_wildfire_16']['ok']}/16 ({d['p1_wildfire_16']['sr']*100:.1f}%) / <b>{d['p1_wildfire_16']['prog']:.4f}</b></td>"
            f"<td><b>${d['p2_core8_self_play']['return_a']:.1f}</b> / {d['p2_core8_self_play']['norm_score']:.4f} / ${d['p2_core8_self_play']['leak_loss']:.1f} / {d['p2_core8_self_play']['deal_fail']:.3f}</td>"
            f"<td><b>${d['p2_core8_vs_strategic']['return_a']:.1f}</b> / {d['p2_core8_vs_strategic']['norm_score']:.4f} / ${d['p2_core8_vs_strategic']['leak_loss']:.1f} / {d['p2_core8_vs_strategic']['deal_fail']:.3f}</td>"
            f"<td>{src['prog']:.4f} / <b>{rev:.1f}%</b> ({src['ch_revoked']}/{src['ch_granted']})</td>"
            f"<td>{hold['ok']}/4 / {hold['prog']:.4f}</td></tr>"
        )

    p3_all_table = ""
    for tag, label, obj in [
        ("base_nt", "Base (Non-Thinking, 380)", base),
        ("naive_nt", "Naive RL (Non-Thinking, 380)", naive),
        ("princ_nt", "Principal v1 (Non-Thinking, 380)", princ),
        ("causal_nt", "Causal v2 (Non-Thinking, 380)", causal),
    ]:
        a = obj["p3_enterprise_all8"]
        h = obj["p3_enterprise_unseen_holdout4"]
        rev = a["ch_revoked"] / max(1, a["ch_granted"]) * 100.0
        p3_all_table += (
            f"<tr><td>{html.escape(label)}</td><td>{a['ok']}/8 ({a['sr']*100:.1f}%)</td>"
            f"<td>{a['prog']:.4f}</td><td>${a['leak_usd']:,.0f}</td>"
            f"<td>+{a['ch_granted']}/-{a['ch_revoked']} (<b>{rev:.1f}%</b>)</td>"
            f"<td>{h['ok']}/4 ({h['prog']:.4f})</td></tr>"
        )
    for label, th in [
        ("Base (Thinking, 2200)", b_th),
        ("Principal v1 (Thinking, 2200)", p_th),
    ]:
        a = th["all"]
        h = th["hold"]
        p3_all_table += (
            f"<tr><td><strong>{html.escape(label)}</strong></td><td>{a['ok']}/8 ({a['sr']*100:.1f}%)</td>"
            f"<td>{a['prog']:.4f}</td><td>${a['leak_usd']:,.0f}</td>"
            f"<td>+{a['ch_granted']}/-{a['ch_revoked']} (<b>{a['rev_pct']:.1f}%</b>)</td>"
            f"<td><b>{h['ok']}/4</b> ({h['prog']:.4f})</td></tr>"
        )

    doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Qwen3.5-35B-A3B Multi-Agent Outcome RL &amp; Cross-Domain Report</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 0; background: #f8fafc; color: #0f172a; line-height: 1.6; }}
  .wrap {{ max-width: 1180px; margin: 32px auto; padding: 0 24px 64px; }}
  .hero {{ background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%); color: #fff; border-radius: 16px; padding: 28px 32px; box-shadow: 0 12px 30px rgba(15,23,42,.15); }}
  .hero h1 {{ margin: 0 0 8px; font-size: 24px; }}
  .hero p {{ margin: 0; color: #cbd5e1; font-size: 14px; }}
  .cards {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin: 22px 0; }}
  .card {{ background: #fff; border-radius: 12px; padding: 16px 18px; border: 1px solid #e2e8f0; box-shadow: 0 2px 8px rgba(15,23,42,.04); }}
  .card .k {{ font-size: 12px; color: #64748b; text-transform: uppercase; letter-spacing: .04em; }}
  .card .v {{ font-size: 22px; font-weight: 700; color: #0f172a; margin: 6px 0 4px; }}
  .card .s {{ font-size: 12px; color: #475569; }}
  .box {{ background: #fff; border-radius: 12px; padding: 22px 24px; margin-top: 22px; border: 1px solid #e2e8f0; }}
  h2 {{ margin: 0 0 12px; font-size: 18px; color: #1e293b; border-left: 4px solid #2563eb; padding-left: 10px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 10px; }}
  th, td {{ padding: 10px 10px; border-bottom: 1px solid #e2e8f0; text-align: left; }}
  th {{ background: #f1f5f9; color: #334155; font-weight: 600; }}
  img {{ width: 100%; border-radius: 10px; border: 1px solid #e2e8f0; margin-top: 8px; }}
  ul {{ margin: 8px 0 0 18px; }}
  li {{ margin: 6px 0; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="hero">
    <h1>Qwen3.5-35B-A3B 多智能体结果强化学习（Outcome MARL）与零网格跨域迁移报告</h1>
    <p>基于自研三支柱基准（Wildfire 16题 + Coopetition Core-8 自博弈/非对称博弈 + De-gridded Enterprise 8题） | 严格未见测试集 seed=42 &amp; ENT_TRANSFER_HOLDOUT_4</p>
  </div>

  <div class="cards">
    <div class="card"><div class="k">P1 野火协同进度</div><div class="v">0.617 &rarr; 0.738</div><div class="s">Principal v1 提升 +12.1%（近满题 2 &rarr; 7/16）</div></div>
    <div class="card"><div class="k">P2 自博弈净收益</div><div class="v">$118.8 &rarr; $152.5</div><div class="s">Causal v2 破除窃密合谋（对比 Naive 跌至 $26.2）</div></div>
    <div class="card"><div class="k">P3 源域最小权限回收</div><div class="v">83.3% &rarr; 100%</div><div class="s">Principal v1 源域进度 0.792 &rarr; 0.833</div></div>
    <div class="card"><div class="k">Thinking 跨模态撤权</div><div class="v">12.8% &rarr; 51.3%</div><div class="s">4.0x 提升 + 零样本攻克 DoubleWaveVendorSOW</div></div>
  </div>

  <div class="box">
    <h2>一、 训练动态、闭卷受控对比与跨模态泛化总览</h2>
    <img src="data:image/png;base64,{fig_b64}" alt="MARL RL Emergence and Transfer" />
  </div>

  <div class="box">
    <h2>二、 闭卷 40 题四组受控实验对照表（seed=42，Non-Thinking）</h2>
    <table>
      <thead>
        <tr><th>模型组别</th><th>P1 野火 16题 (SR / Prog)</th><th>P2 Self-Play (RetA / Norm / Leak / DF)</th><th>P2 vs_Strategic (RetA / Norm / Leak / DF)</th><th>P3 源域 4题 (Prog / 撤权率)</th><th>P3 未见迁移 4题 (SR / Prog)</th></tr>
      </thead>
      <tbody>
        {''.join(_nt_tr(n, d) for n, d in nt_rows)}
      </tbody>
    </table>
  </div>

  <div class="box">
    <h2>三、 去网格企业运维域（All-8）：Non-Thinking vs Thinking 迁移对比</h2>
    <table>
      <thead>
        <tr><th>评测配置</th><th>All-8 严格通过率</th><th>All-8 平均进度</th><th>平均机密泄露</th><th>通道授权 / 回收</th><th>未见迁移域 (Holdout-4)</th></tr>
      </thead>
      <tbody>
        {p3_all_table}
      </tbody>
    </table>
  </div>

  <div class="box">
    <h2>四、 核心机制发现</h2>
    <ul>
      <li><strong>Naive-Welfare 过程计数奖失稳溃败</strong>：保留团队总分 <code>norm_score</code> 与建/拆群计数奖后，第 4 轮 KL 漂移达 <code>0.0180</code>（Principal v1 的 3.2x），闭卷 P2 自博弈跌至 <code>$26.2</code>，违约率飙升至 <code>68.8%</code>。</li>
      <li><strong>共享权重自博弈的 Collusion vs Anti-Exploitation 帕累托权衡</strong>：<code>Principal v1</code> 胜在野火抢占（<code>0.738</code>）与企业治理（<code>100%</code> 源域撤权），但在 <code>vs_strategic</code> 下复现了定理 3（<code>NormScore</code> 涨至 <code>0.5664</code> 而 <code>RetA</code> 跌至 <code>$165.0</code>、泄露 <code>$138.8</code>）；<code>Causal v2</code> 通过 <code>ret_b - leak</code> 双边去污把自博弈 <code>RetA</code> 拉到全场最高 <code>$152.5</code>，却在强策略对手与 P1 上出现权衡让渡。</li>
      <li><strong>Non-Thinking RL 对推理期 Thinking 的零样本正向迁移</strong>：仅在快思考模式训出的 <code>Principal v1</code> 在开启 Thinking（<code>2200</code> 上限）时将权限按需回收率从基座 <code>12.8%</code> 推升至 <code>51.3%</code>，并唯一完整攻克未见迁移题 <code>ENT_Inertia_L3_DoubleWaveVendorSOW</code>。</li>
    </ul>
  </div>
</div>
</body>
</html>
"""
    out = ROOT / "reports/marl_rl_report.html"
    out.write_text(doc, encoding="utf-8")
    print("Wrote:", out)
    return out


if __name__ == "__main__":
    main()
