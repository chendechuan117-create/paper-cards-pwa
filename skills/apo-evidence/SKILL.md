---
name: apo-evidence
description: Query APo (实证微卡 · Apotheosis) peer-reviewed Evidence Trees and optional CC BY 4.0 DLC packs (`first_aid` emergency protocols & `cn_rules` Mainland China legal/social-security/financial rules) via `apo_cli.py` whenever answering questions or building personal plans about health screening, sleep, focus/learning, exercise, diet, OTC medication/emergency safety, supplement/consumer debunks, or legal/financial defenses. Always look up grounded DOI/PMID trials or DLC statutory rules before answering; never invent trial numbers or statutes.
---

# APo 实证证据树与双套 DLC 检索编排技能（`apo-evidence`）

当用户询问日常防病筛查、睡眠作息、专注学习、运动体能、饮食代谢、常备药与院外急救、感官护眼、保健品/消费避坑、中国大陆法律/社保/财务防线，或要求打造基于实证的个人排表（如《登神长阶》）时，**先调用本地 `apo_cli.py` 查出对应命题证据树（及按需挂载 DLC 规程树），再按证据性质与三本成本账（钱 / 时间 / 毅力）作答**。

## 核心铁律
1. **查了再答，零幻觉**：凡引用实验数字、剂量、时间窗、阴性避坑结论或法条规程，必须能指回具体的 `[TREE_xxx]` / `[APO_xxx]`（学术主盘含 DOI/PMID；DLC 卡包标注 `TREE_FA...` 急救规程或 `TREE_CD...` 本土现行规定及 `2026-10` 同步基准）。库内未收录时明说未收录，绝不凭印象编造数字或法条号。
2. **严守主盘与 DLC 证据性质分层（零混淆）**：
   - **主盘 `主干实证`**（默认 `--dlc none`）：大样本人体 RCT / 定量系统评价，作为生理与日常行为方案主干；
   - **主盘 `前沿探索`**（`root === null`）：小样本初探、交叉试验或观察队列相关性，仅作标注边界的可选参考；
   - **扩展包 `--dlc first_aid`**（`🚑 急救与高危避险 DLC`，19 棵命题树统摄 54 条权威急救规程）：现场步骤与高危禁忌客观摘录，非个案医疗处方；
   - **扩展包 `--dlc cn_rules`**（`⚖️ 中国法律·社保·财务防线 DLC`，99 棵命题树统摄 380 条现行法条与过程成本，CC BY 4.0 改编自《高性价比人生指南》，同步基准 `2026-10`）：办理与维权前提醒核对最新地方口径，非个案法律意见。
3. **排表必做两项预算与拮抗核查**：
   - **自律配额优先铺设 `oneOff`（`⚡ 免毅力/一次性`）**：优先安排一次性环境改造、默认设置切换、疫苗/筛查、耗材替换或一次性制度防线（如换低钠盐、装报警器/净化器、关自动续费、开二次验证、办家庭医保共济），再严格限量分配每日需消耗毅力的习惯；
   - **生理与时间窗拮抗核查**：用 `show --abstracts` 核对原摘要剂量与时间窗（如抗阻训练后立即冷水浴钝化肌肥大、睡前 8–12 小时高剂量咖啡因削减慢波深睡、高黏度洋车前子壳延缓同期补剂吸收、复方感冒药对乙酰氨基酚叠加过量）。

## CLI 标准调用工作流（零依赖，毫秒级响应）

CLI 路径：`/home/chendechusn/CHEN/paper-cards-pwa/scripts/apo_cli.py`

### 1. 查看主盘或挂载全量 DLC 后的统计分布
```bash
# 仅看纯学术论文主盘（默认）
python3 /home/chendechusn/CHEN/paper-cards-pwa/scripts/apo_cli.py stats

# 挂载全部两套 DLC（主盘 + 急救避险 + 中国法律社保财务防线）
python3 /home/chendechusn/CHEN/paper-cards-pwa/scripts/apo_cli.py --dlc all stats
```

### 2. 按场景标签 / 五维 ROI 硬筛 / DLC 范围 / 关键词检索命题树
- 8 大封闭场景标签：`#防病筛查`、`#睡眠精力`、`#专注记忆`、`#运动体能`、`#饮食代谢`、`#省钱避坑`、`#居家安全`、`#感官护眼`
- 5 维单节点行动一致硬筛（`--roi`，可逗号组合求交）：`zeroCost`（💸 零花钱）、`quick5m`（⏱ ≤5分钟/次）、`oneOff`（⚡ 免毅力/一次性）、`nullDebunk`（🛡 反面避坑）、`strictIndep`（🏛 独立公共经费主干，仅命中纯学术主盘）
- 可选 DLC 挂载（`--dlc`）：`none`（默认纯学术）、`first_aid`、`cn_rules`、`all`

```bash
# 查纯学术主盘中免毅力/一次性就能长期受益的主干实证
python3 /home/chendechusn/CHEN/paper-cards-pwa/scripts/apo_cli.py query --lane 主干实证 --roi oneOff --limit 25

# 挂载本土制度 DLC 检索劳动仲裁、防诈止付、公积金、保险或程序员红线
python3 /home/chendechusn/CHEN/paper-cards-pwa/scripts/apo_cli.py --dlc cn_rules query --q "劳动仲裁 欠薪" --limit 10

# 挂载急救规程 DLC 检索窒息、狂犬、溺水、中毒或火灾处置
python3 /home/chendechusn/CHEN/paper-cards-pwa/scripts/apo_cli.py --dlc first_aid query --q "噎住 溺水 狂犬" --limit 10

# 一键调取反面避坑（省钱省折腾）大样本阴性实证
python3 /home/chendechusn/CHEN/paper-cards-pwa/scripts/apo_cli.py debunk --limit 25
```

### 3. 展开候选命题树的全部分支与原始英文摘要 / 法条溯源全文
```bash
python3 /home/chendechusn/CHEN/paper-cards-pwa/scripts/apo_cli.py --dlc all show TREE_6D9C07EFF9 --abstracts
```

### 4. 导出输入法安全数据包（`>4,500` 字自动打包 `.md` / `--zip`）或生成 PWA 回执
```bash
python3 /home/chendechusn/CHEN/paper-cards-pwa/scripts/apo_cli.py --dlc all export TREE_6D9C07EFF9 --out /tmp/apo_packet.md
```
