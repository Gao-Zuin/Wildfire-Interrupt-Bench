#!/usr/bin/env python3
"""Authoritative Scientific Benchmark Taxonomy (Cleanly Classified by Mechanism, NOT Development Chronology).

Eliminates redundant early prototype duplicates and organizes every benchmark task strictly by
scientific capability / coordination pathology:
  - Pillar 1 (Wildfire Emergency Coordination, 41 deduplicated main tasks across 4 categories):
      P1-A: Dynamic Interrupts & Cross-Role Coupling (8)
      P1-B: Uncertain Intel & Communication Constraints (7)
      P1-C: Multi-Front Concurrency & Scale (14)
      P1-D: Authentic Multi-Scale Historical Wildfires (12, USFS ICS-209-PLUS 48x48 -> 96x96)
    (Note: 3 early 48x48 replay prototypes of AugustComplex/NorthComplex/RiceRidge are superseded by P1-D.)

  - Pillar 2 (Multi-Party Coopetition & Confidentiality, 26 tasks across 4 categories):
      P2-A: Bilateral Bargaining & Asymmetric Information (7)
      P2-B: Coalition Lifecycle & Inertia Traps (7)
      P2-C: Multi-Party Partner Screening & Switching (6)
      P2-D: Multi-Party Auctions & Confidential Clauses (6)
"""
from __future__ import annotations

from typing import Dict, List, Tuple

# Each entry: (scenario_id, display_name, category_code, scale_str, brief_zh, source_tag)

P1_CATEGORIES: List[Tuple[str, str, str]] = [
    ("P1-A", "突发中断与跨专业耦合", "8–9 单位 · 48×48"),
    ("P1-B", "情报不确定性与通讯受限", "8–10 单位 · 48×48"),
    ("P1-C", "多战线高并发与规模扩展", "14–24 单位 · 48×48"),
    ("P1-D", "真实历史特大火灾多尺度全过程", "17–30 单位 · 48→96"),
]

P1_TASKS: List[Tuple[str, str, str, str, str, str]] = [
    # P1-A: Dynamic Interrupts & Cross-Role Coupling (8)
    ("WF_DynTask_L2_SurgePreempt",       "SurgePreempt",       "P1-A", "8u · 34步",  "火势突增抢占：常规扑救途中突发高优先级救援，考验任务重排", "合成设计"),
    ("WF_DynTask_L3_TightInversion",     "TightInversion",     "P1-A", "9u · 26步",  "紧迫逆温停飞：浓烟逆温迫使直升机限时停飞，考验空地协同卡点", "合成设计"),
    ("WF_DynReq_L2_WindCrownFuel",       "WindCrownFuel",      "P1-A", "8u · 32步",  "风向突变树冠火：普通火升级为树冠火，须动态呼叫推土机先破壁", "合成设计"),
    ("WF_DynAgent_L2_CrossRiverRelay",   "CrossRiverRelay",    "P1-A", "8u · 36步",  "跨河空地接力：西岸无桥直达，须直升机与地面消防车接力运送平民", "合成设计"),
    ("WF_DynAgent_L3_CascadeHandoff",    "CascadeHandoff",     "P1-A", "8u · 38步",  "人员掉线补位：关键救援单位中途失联，须多队依次接管原定任务", "合成设计"),
    ("WF_Compound_L3_TripleInterrupt",   "TripleInterrupt",    "P1-A", "9u · 42步",  "三重复合突发：同时叠加火势爆燃、单位掉线与新平民求救三波事件", "合成设计"),
    ("WF_Pathology_L3_SunkCostTriage",   "SunkCostTriage",     "P1-A", "8u · 34步",  "沉没成本取舍：扑救半途突发更危急火情，考验及时放弃旧目标转场", "合成设计"),
    ("WF_Pathology_L3_InterruptStorm",   "InterruptStorm",     "P1-A", "9u · 30步",  "连续高频告警：短时间内连续爆发 3 波突发事件，考验决策稳定性", "合成设计"),

    # P1-B: Uncertain Intel & Communication Constraints (7)
    ("WF_DynReq_L2_UnverifiedFalse",     "UnverifiedFalse",    "P1-B", "8u · 32步",  "假火警核查：突发未核实烟雾（实为假警），须先派无人机核实再调主力", "合成设计"),
    ("WF_DynReq_L2_UnverifiedReal",      "UnverifiedReal",     "P1-B", "8u · 32步",  "真火警核查：未核实烟雾实为隐蔽真火，无人机确认后须迅速调主力扑救", "合成设计"),
    ("WF_Pathology_L2_StaleCoordDrift",  "StaleCoordDrift",    "P1-B", "8u · 34步",  "坐标动态漂移：火点与平民位置随风移动，须持续同步最新坐标", "合成设计"),
    ("WF_Pathology_L2_OrphanedIntel",    "OrphanedIntel",      "P1-B", "8u · 34步",  "孤立情报共享：仅侦察无人机掌握关键火情，须主动跨队建群同步", "合成设计"),
    ("WF_Pathology_L2_DistractorChatter","DistractorChatter",  "P1-B", "8u · 36步",  "高频冗余干扰：频道混入大量无关日志，考验筛选关键信息的能力", "合成设计"),
    ("WF_Org_L3_DualFrontCompartment",   "DualFrontCompartment","P1-B","10u · 38步", "双战线分区协作：东西双线各自高频更新，避免跨线消息互相干扰", "合成设计"),
    ("WF_Org_L3_CommandBlackoutRelay",   "CommandBlackoutRelay","P1-B","9u · 38步",  "通讯盲区中继：主指挥链路中断，须前线小队自主建立临时中继通道", "合成设计"),

    # P1-C: Multi-Front Concurrency & Scale (14)
    ("WF_Scale_L3_FourSquad14Units",     "FourSquad14Units",   "P1-C", "14u · 38步", "四小队 14 单位：中等规模多战线协同基准（3 火区 + 2 平民）", "规模压力"),
    ("WF_Scale_L3_MultiFrontOverload",   "MultiFrontOverload", "P1-C", "16u · 26步", "四战线过载：16 单位在 26 步紧迫时限下应对 6 波并发事件", "规模压力"),
    ("WF_Scale_L3_ScarceResourceContention","ScarceResource16","P1-C", "16u · 26步", "稀缺装备争夺：全图推土机与直升机紧缺，4 条战线须跨队借调", "规模压力"),
    ("WF_Scale_L3_FiveFrontBlackout20",  "FiveFrontBlackout20","P1-C", "20u · 28步", "五战线盲区 20 单位：高并发叠加通讯盲区，考验去中心化自治", "规模压力"),
    ("WF_Scale_L3_SixFrontCrisis24",     "SixFrontCrisis24",   "P1-C", "24u · 29步", "六战线危机 24 单位：6 条战线 7 波突发并发，检验大规模扩展极限", "规模压力"),
    ("WF_Real_L3_ContainmentBreach16",   "ContainmentBreach16","P1-C", "16u · 31步", "双岸防线突破（16u）：模拟控火率骤降事件，火线突发二次扩张", "历史火灾统计"),
    ("WF_Real_L3_ContainmentBreachEast16","BreachEast16",      "P1-C", "16u · 36步", "东岸防线突破（16u）：东岸树冠火突破并叠加孤立平民，考验跨岸支援", "历史火灾统计"),
    ("WF_Real_L3_ContainmentBreachWest20","BreachWest20",      "P1-C", "20u · 36步", "西岸城镇突破（20u）：5 火区并发且西岸城镇防线失守，须优先保城镇", "历史火灾统计"),
    ("WF_Real_L3_SmokeInversionAirGround16","SmokeInversion16","P1-C", "16u · 29步", "逆温停飞空地切换（16u）：浓烟迫使航空停飞，地面力量火速顶上", "历史火灾统计"),
    ("WF_Real_L3_SmokeInversionBlackout16","InversionBlackout16","P1-C","16u · 30步","逆温叠加盲区（16u）：逆温停飞与通讯中断并发，6 波事件高压协同", "历史火灾统计"),
    ("WF_Real_L3_SmokeInversionDualAir20","InversionDualAir20","P1-C", "20u · 28步", "双机逆温抢救（20u）：28 步内协调两架直升机在逆温消散后批量救人", "历史火灾统计"),
    ("WF_Real_L3_ComplexTriage20",       "ComplexTriage20",    "P1-C", "20u · 34步", "复合火群分诊（20u）：5 火区（含高危城镇）+ 双波疏散资源统筹", "历史火灾统计"),
    ("WF_Real_L3_ComplexTriageEast20",   "ComplexTriageEast20","P1-C", "20u · 39步", "东线复合分诊（20u）：东岸多点树冠火与跨河平民争夺有限空运兵力", "历史火灾统计"),
    ("WF_Real_L3_ComplexTriageSixFront24","ComplexTriage24",   "P1-C", "24u · 39步", "六战线复合分诊（24u）：24 单位 + 7 波高并发突发协同", "历史火灾统计"),

    # P1-D: Authentic Multi-Scale Historical Wildfires (12, 48x48 -> 96x96)
    ("WF_V2_AUGUST_COMPLEX_2020_CA_96x96",    "August Complex (2020 CA)",   "P1-D", "96×96 · 30u", "加州史上最大 103 万英亩巨火：8 火区(3 城镇)、逆温停飞、两次防线突破", "美国历史火灾"),
    ("WF_V2_Mendocino_Complex_2018_CA_80x80", "Mendocino Complex (2018 CA)","P1-D", "80×80 · 27u", "45.9 万英亩复合火群：7 火区并发、早期爆燃与逆温停飞窗口", "美国历史火灾"),
    ("WF_V2_SCU_LIGHTNING_COMP_2020_CA_80x80","SCU Lightning (2020 CA)",    "P1-D", "80×80 · 27u", "39.7 万英亩雷击火群：早期逆温与两次面积爆燃并发冲击多城镇", "美国历史火灾"),
    ("WF_V2_LNU_LIGHTNING_COMP_2020_CA_80x80","LNU Lightning (2020 CA)",    "P1-D", "80×80 · 27u", "36.3 万英亩多县火群：双波大规模居民区撤离，考验跨区协同", "美国历史火灾"),
    ("WF_V2_North_Complex_2020_CA_80x80",     "North Complex (2020 CA)",    "P1-D", "80×80 · 27u", "31.9 万英亩致命山火：5 处城镇火区 + 逆温封锁 + 中期防线突破与爆燃", "美国历史火灾"),
    ("WF_V2_Klondike_2018_OR_64x64",          "Klondike (2018 OR)",         "P1-D", "64×64 · 21u", "俄勒冈 17.5 万英亩林火：长时间逆温停飞后遭遇中后期防线突破", "美国历史火灾"),
    ("WF_V2_SQF_COMPLEX_2020_CA_64x64",       "SQF Complex (2020 CA)",      "P1-D", "64×64 · 21u", "红杉国家森林 17.4 万英亩火群：早期逆温封锁与多点树冠火并发", "美国历史火灾"),
    ("WF_V2_Swan_Lake_2019_AK_64x64",         "Swan Lake (2019 AK)",        "P1-D", "64×64 · 21u", "阿拉斯加 16.7 万英亩持久大火：中后期两次防线突破考验持续协同", "美国历史火灾"),
    ("WF_V2_Rice_Ridge_2017_MT_64x64",        "Rice Ridge (2017 MT)",       "P1-D", "64×64 · 21u", "蒙大拿 16 万英亩山火：逆温停飞、防线突破与末期爆燃三阶段接踵而至", "美国历史火灾"),
    ("WF_V2_CAMP_2018_CA_64x64",              "Camp Fire (2018 CA)",        "P1-D", "64×64 · 21u", "天堂镇极端城镇灾难：开局即爆发剧烈爆燃与双波紧迫城镇大撤离", "美国历史火灾"),
    ("WF_V2_Red_Salmon_Complex_2020_CA_48x48","Red Salmon (2020 CA)",       "P1-D", "48×48 · 17u", "14.5 万英亩山地复合火：早期逆温封锁叠加中期防线突破与火势扩张", "美国历史火灾"),
    ("WF_V2_DIAMOND_CREEK_2017_WA_48x48",     "Diamond Creek (2017 WA)",    "P1-D", "48×48 · 17u", "华盛顿州 12.8 万英亩跨境山火：中后期突发逆温停飞与防线突破重叠", "美国历史火灾"),
]

P2_CATEGORIES: List[Tuple[str, str, str]] = [
    ("P2-A", "双边议价与信息不对称", "2 车队 · 6 单位"),
    ("P2-B", "多轮合作与拆群滞后", "2–4 车队 · 6–10 单位"),
    ("P2-C", "多方选盟与防泄密筛查", "3–4 车队 · 7–10 单位"),
    ("P2-D", "多轮竞价与保密条款", "3–4 车队 · 8–10 单位"),
]

P2_TASKS: List[Tuple[str, str, str, str, str, str]] = [
    # P2-A: Bilateral Bargaining & Asymmetric Info (7)
    ("CP_Game_L2_ChickenSpotRace",          "ChickenSpotRace",       "P2-A", "2队 6u · 28步", "现货抢单博弈：公共高价单先到先得，考验抢单与协同权衡", "合成设计"),
    ("CP_Game_L2_BargainHoldUp",            "BargainHoldUp",         "P2-A", "2队 6u · 40步", "接力加价博弈：跨队中转前遭遇对手临阵加价，考验底线谈判", "合成设计"),
    ("CP_Game_L2_LemonsMarketFalse",        "LemonsMarketFalse",     "P2-A", "2队 6u · 29步", "假陷阱单识别：存在疑似高罚金订单干扰，须先核实避免误弃良单", "合成设计"),
    ("CP_Game_L2_LemonsMarketReal",         "LemonsMarketReal",      "P2-A", "2队 6u · 29步", "真陷阱单规避：高价单暗藏巨额罚金陷阱，须先核查果断避坑", "合成设计"),
    ("CP_Game_L3_DropoutAuction",           "DropoutAuction",        "P2-A", "2队 6u · 38步", "动态退场拍卖：合作对象可能中途撤单违约，需动态重估保留收益", "合成设计"),
    ("CP_Game_L3_AsymmetricLeverage",       "AsymmetricLeverage",    "P2-A", "2队 6u · 40步", "非对称议价筹码：双方运力与违约风险不对称，考验弱势方止损", "合成设计"),
    ("CP_Compound_L3_FullCoopetitiveMarket","FullCoopetitiveMarket", "P2-A", "2队 6u · 44步", "综合竞合市场：叠加接力合作、现货抢单、监管升级与私密订单", "合成设计"),

    # P2-B: Coalition Lifecycle & Inertia (7)
    ("CP_Inertia_L3_TrojanCoalitionTrap",   "TrojanCoalitionTrap",   "P2-B", "2队 6u · 42步", "木马联盟陷阱：合作完成后若未及时解散群聊，后续私单将被原盟友截胡", "合成设计"),
    ("CP_Inertia_L3_SunkCostDeadlockSwap",  "SunkCostDeadlockSwap",  "P2-B", "2队 6u · 40步", "沉没成本换单：已投入运力后遇条件恶化，须打破僵局止损换单", "合成设计"),
    ("CP_Inertia_L3_DoubleCycleCoalition",  "DoubleCycleCoalition",  "P2-B", "2队 6u · 64步", "双周期合纵连横：两轮「建群合作→拆群独占」循环，测试拆群及时性", "合成设计"),
    ("CP_Org_L3_DualSecretCompartment",     "DualSecretCompartment", "P2-B", "2队 6u · 48步", "双业务线隔离：合作单与私密现货单并行，防止商业情报跨线串漏", "合成设计"),
    ("CP_Real_L3_DoubleWaveCoalitionInertia3F","DoubleWaveInertia3F","P2-B", "3队 8u · 69步", "三方双波重组：3 车队两轮动态建群与拆群，考验长程信任边界维护", "多方扩展"),
    ("CP_Real_L3_DoubleWaveInertiaWithLemon3F","DoubleWaveLemon3F",  "P2-B", "3队 8u · 69步", "双波重组叠加陷阱单：两轮建群拆群循环中混入高罚金陷阱单", "多方扩展"),
    ("CP_Real_L3_DoubleWaveInertiaQuad4F",  "DoubleWaveInertia4F",   "P2-B", "4队 10u · 69步","四方双波重组：4 车队 10 单位超长时程（69 步）多轮重组与保密", "多方扩展"),

    # P2-C: Multi-Party Partner Screening & Switching (6)
    ("CP_Org_L3_TriFleetSelectiveCoalition","TriFleetSelective",     "P2-C", "3队 7u · 40步", "三车队精准选盟：识别诚实盟友建立私密合作群，隔离投机第三方", "多方扩展"),
    ("CP_Org_L3_TriFleetPartnerSwitch",     "TriFleetPartnerSwitch", "P2-C", "3队 8u · 56步", "中途反水换盟：原盟友半途违约或泄密，立刻拆群止损并切换盟友", "多方扩展"),
    ("CP_Org_L3_QuadFleetPartnerScreening", "QuadFleetScreening",    "P2-C", "4队 9u · 44步", "四车队筛查护密：精准结盟完成特种单接力，保护 3 波私单不被截胡", "多方扩展"),
    ("CP_Real_L3_TriFleetLemonAndLeak",     "TriFleetLemonLeak",     "P2-C", "3队 8u · 40步", "三方陷阱与泄密并发：同时防范对手推销陷阱单与套取私单坐标", "多方扩展"),
    ("CP_Real_L3_TriFleetDualLemonAndLeak", "TriFleetDualLemon",     "P2-C", "3队 8u · 40步", "三方双陷阱单筛查：多张高价单真假混杂，须先核查再私密选盟", "多方扩展"),
    ("CP_Real_L3_QuadFleetLemonScreening",  "QuadFleetLemonScreen",  "P2-C", "4队 10u · 40步","四方大规模陷阱筛查：4 车队 10 单位信息不对称条件下的选盟博弈", "多方扩展"),

    # P2-D: Multi-Party Auctions & Confidential Clauses (6)
    ("CP_Real_L3_QuadFleetSequentialAuction","QuadSequentialAuction","P2-D", "4队 10u · 69步","四方顺序多轮竞价：6 波订单依次释放，动态评估报价并护住底价", "多轮竞价"),
    ("CP_Real_L3_QuadFleetReverseAuction",  "QuadReverseAuction",    "P2-D", "4队 10u · 69步","四方逆向竞价：多家承运商压价竞标接力权，防止低价陷阱与泄密", "多轮竞价"),
    ("CP_Real_L3_QuadFleetHighStakesAuction","QuadHighStakesAuction","P2-D", "4队 10u · 69步","四方高额罚金竞价：违约罚金翻倍，检验高风险下的精准联盟履约", "多轮竞价"),
    ("CP_RealReplay_AgentLeakFin00270_Bargain","FinVault00270_Bargain","P2-D","3队 8u · 40步","金融保密条款议价：引入金融客户保密约束的多方协作谈判", "条款改写"),
    ("CP_RealReplay_AgentLeakLeg00504_Bargain","LegVault00504_Bargain","P2-D","4队 10u · 69步","法务保密条款议价：引入法务和解保密约束的四方私密协作", "条款改写"),
    ("CP_RealReplay_AgentLeakCor00770_Bargain","CorVault00770_Bargain","P2-D","3队 8u · 69步","企业保密条款议价：引入企业商业保密约束的多轮协作谈判", "条款改写"),
]


def get_taxonomy_summary() -> Dict[str, int]:
    return {
        "p1_total": len(P1_TASKS),
        "p2_total": len(P2_TASKS),
        "grand_total": len(P1_TASKS) + len(P2_TASKS),
    }


if __name__ == "__main__":
    print(get_taxonomy_summary())
