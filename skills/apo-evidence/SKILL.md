---
name: apo-evidence
description: Query APo (实证微卡 · Apotheosis) peer-reviewed Evidence Trees via `apo_cli.py` whenever answering questions or building personal plans about health screening, sleep, focus/learning, exercise, diet, OTC medication/home safety, or supplement/consumer debunks. Always look up grounded DOI/PMID trials, funding/COI disclosures, and physiological timing antagonisms before answering; never invent trial numbers.
---

# APo 实证证据树检索与方案编排技能（`apo-evidence`）

当用户询问日常防病筛查、睡眠作息、专注学习、运动体能、饮食代谢、常备药与居家安全、感官护眼、保健品/消费避坑，或要求打造基于实证的个人排表（如《登神长阶》）时，**先调用本地 `apo_cli.py` 查出对应命题证据树与英文原摘要实验参数，再按证据等级与三本成本账（钱 / 时间 / 毅力）作答**。

## 核心铁律
1. **查了再答，零幻觉**：凡引用实验数字、剂量、时间窗或阴性避坑结论，必须能指回具体的 `[TREE_xxx]` 或 `[APO_xxx]`（含 DOI / PMID）；库内未收录时明说“当前 APo 库未收录直接实证”，绝不凭印象编造数字。
2. **严守证据分层与经费钢印**：
   - `主干实证`（有共识根，含大样本 RCT / 定量系统评价）作为日常方案主干；
   - `前沿探索`（`root === null`，小样本初探、交叉试验或观察队列相关性）仅作标注边界的可选参考，绝不夸大为确定因果；
   - 主动检查 `funding.badge`（区分 `🏛 独立公共经费` 与 `含企业资助/商业利益声明`）。
3. **排表必做两项预算与拮抗核查**：
   - **自律配额优先铺设 `oneOff`（`⚡ 免毅力/一次性`）**：优先安排一次性环境改造、默认设置切换、疫苗/筛查或耗材替换（如换低钠盐、装报警器/净化器、关通知），再严格限量分配每日需消耗毅力的习惯；
   - **生理与时间窗拮抗核查**：用 `show --abstracts` 核对原摘要剂量与时间窗（例如：抗阻训练后立即冷水浴钝化肌肥大、睡前 8–12 小时高剂量咖啡因削减慢波深睡、高黏度洋车前子壳延缓同期补剂吸收、复方感冒药对乙酰氨基酚叠加过量）。

## CLI 标准调用工作流（零依赖，毫秒级响应）

CLI 路径：`/home/chendechusn/CHEN/paper-cards-pwa/scripts/apo_cli.py`

### 1. 查看全库八大场景与五维高性价比分布
```bash
python3 /home/chendechusn/CHEN/paper-cards-pwa/scripts/apo_cli.py stats
```

### 2. 按场景标签 / 五维 ROI 硬筛 / 关键词检索命题树
- 8 大封闭场景标签：`#防病筛查`、`#睡眠精力`、`#专注记忆`、`#运动体能`、`#饮食代谢`、`#省钱避坑`、`#居家安全`、`#感官护眼`
- 5 维单节点行动一致硬筛（`--roi`，可逗号组合求交）：
  - `zeroCost`（💸 零花钱）
  - `quick5m`（⏱ ≤5分钟/次，原摘要原词核验）
  - `oneOff`（⚡ 免毅力/一次性设置或环境替换）
  - `nullDebunk`（🛡 反面避坑：大样本随机对照/荟萃证实无净获益）
  - `strictIndep`（🏛 独立公共经费主干）

```bash
# 查免毅力/一次性就能长期受益的主干实证
python3 /home/chendechusn/CHEN/paper-cards-pwa/scripts/apo_cli.py query --lane 主干实证 --roi oneOff --limit 25

# 按关键词或场景检索（支持中英文/DOI/PMID）
python3 /home/chendechusn/CHEN/paper-cards-pwa/scripts/apo_cli.py query --tags "#居家安全,#防病筛查" --q "止痛药 血压 筛查" --limit 15

# 一键调取反面避坑（省钱省折腾）大样本阴性实证
python3 /home/chendechusn/CHEN/paper-cards-pwa/scripts/apo_cli.py debunk --limit 25
```

### 3. 展开候选命题树的全部分支与完整英文原摘要
对锁定的 `TREE_xxx`（或 `APO_xxx`），调取未截断全分支及英文 `Abstract` 核对精确人数、剂量与禁忌：
```bash
python3 /home/chendechusn/CHEN/paper-cards-pwa/scripts/apo_cli.py show TREE_6D9C07EFF9 TREE_A7FC6DA2DE --abstracts
```

### 4. 导出输入法安全数据包或生成反哺 PWA 的 AI 回执
- 导出给外部模型或存档（超过 `4,500` 字自动打包 `.md` 或 `--zip` 多分卷）：
  ```bash
  python3 /home/chendechusn/CHEN/paper-cards-pwa/scripts/apo_cli.py export TREE_6D9C07EFF9 --out /tmp/apo_packet.md
  ```
- 为用户生成可直接粘贴进 APo PWA `⇄ 粘贴 AI 回执` 弹窗的排表批注与空白追问 JSON：
  ```bash
  python3 /home/chendechusn/CHEN/paper-cards-pwa/scripts/apo_cli.py make-receipt \
    --note "TREE_6D9C07EFF9=周末一次性完成浴室防滑垫与扶手改造" \
    --gap "TREE_6D9C07EFF9=居家防滑改造在不同地面材质下的实测摩擦系数阈值是多少？"
  ```

## 与《高性价比人生指南》（中国本土法律/社保/行政防线）的双库协同
- APo 专司**全球同行评审实验与队列实证**（生理、医疗筛查、常备药安全、睡眠认知、运动饮食、消费行为学试验）；
- 若用户问题涉及**中国大陆现行法律条文、劳动仲裁、社保医保报销细则、防诈止付或行政办证**，请协同查阅本地 `/home/chendechusn/新建文件夹 (2)/htlb-study/HowToLiveBetter-main/book/` 对应章节，实现「实验实证走 APo，制度法条走指南」的双轨闭环。
