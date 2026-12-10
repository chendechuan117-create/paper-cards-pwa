(() => {
  'use strict';

  const USER_STATE_KEY = 'apotheosis_user_state_v1';
  const LEGACY_STATE_KEY = 'ep_user_state_v1';
  const DLC_PREFS_KEY = 'apotheosis_dlc_prefs_v1';
  const DLC_CATALOG = {
    first_aid: {
      id: 'first_aid',
      url: './dlc/dlc_first_aid.json',
      label: '🚑 急救与高危避险 DLC',
      badgeText: '🚑 急救规程·DLC',
      badgeClass: 'badge-dlc-fa'
    },
    cn_rules: {
      id: 'cn_rules',
      url: './dlc/dlc_cn_rules.json',
      label: '⚖️ 中国法律·社保·财务防线 DLC',
      badgeText: '⚖️ 本土制度·DLC',
      badgeClass: 'badge-dlc-cn'
    }
  };

  function loadDlcPrefs() {
    try {
      const raw = localStorage.getItem(DLC_PREFS_KEY);
      if (!raw) return new Set();
      const arr = JSON.parse(raw);
      if (!Array.isArray(arr)) return new Set();
      return new Set(arr.filter((k) => Boolean(DLC_CATALOG[k])));
    } catch {
      return new Set();
    }
  }

  function saveDlcPrefs(setObj) {
    try {
      localStorage.setItem(DLC_PREFS_KEY, JSON.stringify(Array.from(setObj || [])));
    } catch {
      // non-fatal
    }
  }
  // 可选：填入公开仓库 Issues 地址（如 'https://github.com/owner/repo/issues/new'）后自动在空白疑问旁开启一键提交公共榜
  const REPO_ISSUES_URL = '';
  const ALLOWED_TAGS = [
    '#防病筛查',
    '#睡眠精力',
    '#专注记忆',
    '#运动体能',
    '#饮食代谢',
    '#省钱避坑',
    '#居家安全',
    '#感官护眼'
  ];

  const LEGACY_TAG_MAP = {
    '#睡眠恢复': '#睡眠精力',
    '#认知专注': '#专注记忆',
    '#力量抗阻': '#运动体能',
    '#心肺耐力': '#运动体能',
    '#冷热暴露': '#运动体能',
    '#饮食策略': '#饮食代谢',
    '#补剂摄入': '#省钱避坑',
    '#用眼体态': '#感官护眼'
  };

  const ROI_FILTER_LABELS = {
    zeroCost: '零花钱',
    quick5m: '≤5分钟/次',
    oneOff: '免毅力/一次性',
    nullDebunk: '反面避坑',
    strictIndep: '独立经费主干'
  };

  const POP_CATEGORIES = [
    '常规成人',
    '运动训练者',
    '超重/亚健康',
    '中老年',
    '特种/极限环境',
    '动物/细胞'
  ];

  function normalizeLane(raw) {
    return raw === '前沿探索' || raw === '激进' ? '前沿探索' : '主干实证';
  }

  const CONFLICT_AXIS_LABELS = {
    cold_vs_hypertrophy: {
      title: '冷暴露 × 抗阻增肌信号拮抗',
      reason: '多项试验记录显示力量训练后立即全身冷水浸泡会钝化长期肌肥大增益，需核对冷暴露与抗阻训练的间隔窗口'
    },
    caffeine_vs_sleep: {
      title: '咖啡因半衰期 × 夜间睡眠结构冲突',
      reason: '实测高剂量咖啡因在睡前 8-12 小时内摄入仍可延长入睡潜伏期并削减慢波深睡时长'
    },
    fiber_gel_vs_supplements: {
      title: '凝胶膳食纤维 × 同期口服补剂吸收边界',
      reason: '洋车前子壳等高黏度可溶纤维会增稠食糜并延缓胃排空，同期合用口服营养补剂时需核查吸收间隔'
    },
    high_dose_gi_tolerance: {
      title: '单次大剂量补剂 × 胃肠渗透耐受叠加',
      reason: '大剂量肌酸冲击期与镁剂或膳食纤维同服时，原文献常见渗透性腹泻或胃肠胀气记录'
    },
    fasting_vs_heavy_rt: {
      title: '窄进食窗 × 抗阻瘦体重维持边界',
      reason: '单纯热量与时间双限试验可见瘦体重流失，而配合足量蛋白与抗阻训练试验结果分化，需核对蛋白摄入条件'
    },
    light_schedule: {
      title: '晚间强光提神 × 夜间睡眠节律边界核查',
      reason: '夜班/傍晚照光可减少困倦差错，但日常作息下晚间短波光会抑制褪黑素并影响睡眠连续性'
    },
    retr_transfer: {
      title: '闭卷提取记忆保持 × 跨前提推理边界核查',
      reason: '提取练习在原题延迟回忆上占优，但在部分需要串联前提做传递推理的任务上表现分化'
    },
    screen_breaks: {
      title: '连续看屏泪膜损伤 × 微休息症状分化核查',
      reason: '定时微休息提醒改善主观眼疲劳评分，但客观泪膜破裂时间在不同干预方案间存在测量分化'
    },
    oat_comparator: {
      title: '燕麦β-葡聚糖对照基线 × 加工黏度边界核查',
      reason: '含燕麦饮品对比无燕麦对照显著降餐后血糖，但在同含燕麦的粥品间单纯提高黏度未见额外降糖优势'
    },
    cooling_phase: {
      title: '运动前预冷 × 运动后降温阶段边界核查',
      reason: '外部降温在运动前预冷与运动后恢复期的核心体温速率及运动表现效应存在阶段与通风条件差异'
    },
    creatine_baseline: {
      title: '肌酸首周水分去脂体重 × 中长期增幅起点核查',
      reason: '不同试验分别以补充前或冲击期后作基线计算去脂体重变化，解读增幅时需核对测量起点'
    },
    ihg_ambulatory: {
      title: '等长握力静息诊室血压 × 全天动态血压分化核查',
      reason: '等长训练在多项诊室静息血压荟萃中降幅显著，但部分单次或超重人群动态血压试验未拉开差距'
    }
  };

  const CONFLICT_GAP_TEMPLATES = {
    cold_vs_hypertrophy: '力量训练后隔多久进行冷暴露，才能在不削弱长期肌肥大的前提下保留急性恢复或出勤收益？',
    caffeine_vs_sleep: '日常低剂量咖啡（约100mg）与运动前咖啡因补剂（3-6mg/kg），分别在睡前多少小时截止才不影响深睡结构？',
    fiber_gel_vs_supplements: '随餐摄入洋车前子壳等高黏度凝胶纤维时，与肌酸或镁补剂错开多少小时可避免吸收速率受影响？',
    high_dose_gi_tolerance: '肌酸冲击期单日总量拆分为多少次小剂量并与镁/纤维间隔多久，可显著降低胃肠不适发生率？',
    fasting_vs_heavy_rt: '执行 8 小时限时进食窗配合抗阻训练时，每日每公斤体重蛋白达到多少克才能避免去脂体重流失？',
    light_schedule: '日间累积多少照度与时长的自然光/亮光暴露，可缓冲晚间屏幕光照对褪黑素与入睡潜伏期的抑制？',
    retr_transfer: '在闭卷提取练习后补充何种结构化反馈或概念串联步骤，才能同时兼顾原文延迟保持与跨前提推理？',
    screen_breaks: '在 20-20-20 微休息提醒基础上叠加主动完全眨眼训练，能否同步改善主观视疲劳与客观泪膜稳定性？',
    oat_comparator: '燕麦制品在不同热加工方式下保留多少分子量与可溶β-葡聚糖含量，才是决定餐后血糖峰值下降的阈值？',
    cooling_phase: '在有自然对流风速的真实户外热环境下，外部预冷与冷饮内冷哪种方案仍保留显著耐力增益？',
    creatine_baseline: '扣除首周细胞内水合增重后，纯抗阻训练叠加肌酸在 8-12 周内的真实肌纤维横截面积净增幅是多少？',
    ihg_ambulatory: '等长靠墙静蹲与等长握力在血压偏高超重人群中的 24 小时动态血压响应率是否存在动作模态差异？'
  };

  const hasAct = (c, ...codes) => Array.isArray(c.a) && c.a.some((x) => codes.includes(x.replace(/^m_/, '')));
  const hasOut = (c, ...codes) => Array.isArray(c.o) && c.o.some((x) => codes.includes(x));
  const hasTag = (c, ...tags) => Array.isArray(c.tags) && c.tags.some((t) => tags.includes(t));

  const treeBlob = (c) => {
    const rootTxt = c.root ? c.root.statement : (c.exploreSummary || c.resultText || '');
    const brTxt = Array.isArray(c.branches) ? c.branches.map((b) => `${b.axisTag || ''} ${b.label || ''} ${b.detail || ''}`).join(' ') : '';
    return `${c.questionKey || ''} ${c.headline || ''} ${rootTxt} ${brTxt}`;
  };

  // 9 Deterministic Problem Quick-Packs aligned with the 4 High-ROI Life Ledgers
  const QUICK_PACKS = [
    {
      id: 'qp_debunk_save',
      short: '避坑反面',
      label: '保健品与体检反面清单',
      match: (c) => hasTag(c, '#省钱避坑') && /复合维生素|多维片|鱼油|维生素d|补钙|体检|防蓝光|冷疗|烟酰胺|无显著差异|无净获益|持平/i.test(treeBlob(c))
    },
    {
      id: 'qp_home_safety',
      short: '急救居家',
      label: '急救、防险与居家安全',
      match: (c) => hasTag(c, '#居家安全')
    },
    {
      id: 'qp_sleep_night',
      short: '入睡夜醒',
      label: '入睡、节律与咖啡截止',
      match: (c) => hasTag(c, '#睡眠精力') && (hasOut(c, 'SLP', 'CLK') || /睡眠|入睡|咖啡因|作息|小睡|午睡/.test(treeBlob(c)))
    },
    {
      id: 'qp_focus_memory',
      short: '专注记忆',
      label: '防打断、通风与记忆术',
      match: (c) => hasTag(c, '#专注记忆')
    },
    {
      id: 'qp_meal_glu',
      short: '餐后血糖',
      label: '进食顺序、控糖与进食窗',
      match: (c) => hasTag(c, '#饮食代谢') && (hasOut(c, 'GLU', 'BOD', 'INT', 'APP') || /血糖|进食|早餐|代糖|醋/.test(treeBlob(c)))
    },
    {
      id: 'qp_bp_screen',
      short: '防病降压',
      label: '降血压、低钠盐与防癌筛查',
      match: (c) => hasTag(c, '#防病筛查')
    },
    {
      id: 'qp_min_exercise',
      short: '省力训练',
      label: '省力训练阈值与恢复',
      match: (c) => hasTag(c, '#运动体能')
    },
    {
      id: 'qp_eye_oral',
      short: '护眼口腔',
      label: '护眼、防近视与口腔清洁',
      match: (c) => hasTag(c, '#感官护眼')
    },
    {
      id: 'qp_consumer_trap',
      short: '消费防坑',
      label: '自动续费、藏费与消费偏差',
      match: (c) => /续费|续订|包月|购票|披露费用|包装标签|甜味剂|健身/i.test(treeBlob(c))
    }
  ];

  function matchesQuickPack(card, packId) {
    if (!packId) return true;
    const spec = QUICK_PACKS.find((p) => p.id === packId);
    return spec ? Boolean(spec.match(card)) : true;
  }

  function nodeMatchesRoiSet(meta, tree, roiSet) {
    if (!roiSet || roiSet.size === 0) return true;
    const needZero = roiSet.has('zeroCost');
    const needQuick = roiSet.has('quick5m');
    const needOneOff = roiSet.has('oneOff');
    const needDebunk = roiSet.has('nullDebunk');
    const needIndep = roiSet.has('strictIndep');
    if (needIndep && (!tree || !tree.strictIndepRoot)) return false;
    if (!meta) return false;
    if (needZero && !meta.zeroCost) return false;
    if (needQuick && !meta.quick5m) return false;
    if (needOneOff && !meta.oneOff) return false;
    if (needDebunk && !meta.nullDebunk) return false;
    if (needIndep && !meta.strictIndep) return false;
    return true;
  }

  function treeMatchesRoiSet(tree, roiSet) {
    if (!roiSet || roiSet.size === 0) {
      return { hit: true, matchedBranchIdx: -1, hitLabels: [] };
    }
    const needZero = roiSet.has('zeroCost');
    const needQuick = roiSet.has('quick5m');
    const needOneOff = roiSet.has('oneOff');
    const needDebunk = roiSet.has('nullDebunk');
    const needIndep = roiSet.has('strictIndep');
    if (needIndep && !tree.strictIndepRoot) {
      return { hit: false, matchedBranchIdx: -1, hitLabels: [] };
    }
    const hitLabels = Array.from(roiSet).map((k) => ROI_FILTER_LABELS[k]).filter(Boolean);

    if (!needZero && !needQuick && !needOneOff && !needDebunk) {
      return { hit: true, matchedBranchIdx: -1, hitLabels };
    }

    if (tree.root && nodeMatchesRoiSet(tree.root.actionMeta, tree, roiSet)) {
      return { hit: true, matchedBranchIdx: -1, hitLabels };
    }
    const branches = Array.isArray(tree.branches) ? tree.branches : [];
    for (let i = 0; i < branches.length; i += 1) {
      if (nodeMatchesRoiSet(branches[i].actionMeta, tree, roiSet)) {
        return { hit: true, matchedBranchIdx: i, hitLabels };
      }
    }
    return { hit: false, matchedBranchIdx: -1, hitLabels: [] };
  }

  // Classic 5 conflict tree matchers
  const CLASSIC_CONFLICT_PATTERNS = [
    (c) => (c.allPaperIds || []).includes('APO_E618744D61') || /冷水.*病假|冲30至90秒冷水/.test(treeBlob(c)),
    (c) => (c.allPaperIds || []).includes('APO_DC615B581A') || /冷水浸泡|泡冷水.*力量/.test(treeBlob(c)),
    (c) => (c.allPaperIds || []).includes('APO_9D4E43206A') || (c.allPaperIds || []).includes('APO_97727885A3') || /睡前.*咖啡因|咖啡因.*睡眠/.test(treeBlob(c)),
    (c) => (c.allPaperIds || []).includes('APO_EB1B209F22') || /咖啡因.*耐力/.test(treeBlob(c)),
    (c) => (c.allPaperIds || []).includes('APO_BD57B390FE') || /鱼油|车前子/.test(treeBlob(c))
  ];

  function getSessionSeed() {
    try {
      const cached = sessionStorage.getItem('apo_session_seed_v15');
      if (cached && /^\d+$/.test(cached)) return Number(cached);
      const fresh = Math.floor(Math.random() * 0x7fffffff) || 1337;
      sessionStorage.setItem('apo_session_seed_v15', String(fresh));
      return fresh;
    } catch {
      return Math.floor(Math.random() * 0x7fffffff) || 1337;
    }
  }

  function hashCardSeed(cardId, seed) {
    let h = (2166136261 ^ (seed >>> 0)) >>> 0;
    const s = String(cardId || '');
    for (let i = 0; i < s.length; i += 1) {
      h ^= s.charCodeAt(i);
      h = Math.imul(h, 16777619) >>> 0;
    }
    return (h >>> 0) / 4294967296;
  }

  let pendingLegacyPersist = false;
  let lastSyncedPrimaryRaw = null;
  let lastSyncedLegacyRaw = null;

  const state = {
    cards: [],
    queue: [],
    currentIndex: 0,
    feedTier: '主干实证',
    laneCursors: { '主干实证': null, '前沿探索': null, '全部': null },
    sessionSeed: getSessionSeed(),
    seenExposureIds: new Set(),
    feedPopSet: new Set(),
    feedTagSet: new Set(),
    feedRoiSet: new Set(),
    feedPackId: null,
    feedLikedOnly: false,
    foilTrail: [],
    poolMode: 'folder',
    singleExportCardId: null,
    singleExportPaperId: null,
    singleExportScope: 'tree',
    singleIncludePrompt: true,
    baseTreesBundle: null,
    rawTreesBundle: null,
    enabledDlcs: loadDlcPrefs(),
    loadedDlcBundles: new Map(),
    lastDismissed: null,
    poolTier: '全部',
    selectedPoolTags: new Set(),
    checkedPoolIds: new Set(),
    includeAbstracts: true,
    userState: loadUserState(),
    papersMap: new Map(),
    paperToTreeMap: new Map(),
    selectedBranchByTree: new Map(),
    selectedPaperByTree: new Map(),
    drawerActivePaperId: null,
    mergedAliasMap: new Map(),
    gapResolutions: [],
    pendingGapAnchorOverride: null,
    exposureTimer: null,
    switchTimer: null,
    editingNoteCardId: null,
    editingNoteBaseText: '',
    lastWheelAt: 0,
    cardShownAt: Date.now()
  };

  // DOM helpers
  const $ = (id) => document.getElementById(id);

  function toApoId(id) {
    if (typeof id !== 'string') return '';
    return id.startsWith('PUB_') ? 'APO_' + id.slice(4) : id;
  }

  function normalizeGapQuestions(list) {
    if (!Array.isArray(list)) return [];
    return list
      .filter((g) => g && typeof g.question === 'string' && g.question.trim() && Array.isArray(g.anchorCardIds) && g.anchorCardIds.length > 0)
      .map((g) => ({
        id: String(g.id || ('GAP_' + Date.now().toString(36).toUpperCase())),
        anchorCardIds: g.anchorCardIds.map(toApoId).filter((x) => x.startsWith('APO_') || x.startsWith('TREE_')),
        question: g.question.trim(),
        createdAt: Number(g.createdAt || Date.now())
      }))
      .filter((g) => g.anchorCardIds.length > 0);
  }

  function computeLegacySig(rawStr) {
    if (!rawStr || typeof rawStr !== 'string') return '';
    let h = 2166136261 >>> 0;
    for (let i = 0; i < rawStr.length; i += 1) {
      h ^= rawStr.charCodeAt(i);
      h = Math.imul(h, 16777619) >>> 0;
    }
    return `${rawStr.length}:${h.toString(16)}`;
  }

  function resolveUcbTimestamp(uObj, outerObj = null) {
    if (Number(uObj?.ucbSnapshotAt) > 0) return Number(uObj.ucbSnapshotAt);
    if (Number(outerObj?.exportedAt) > 0) return Number(outerObj.exportedAt);
    if (Number(uObj?.schemaVersion || 0) < 2 && Number(uObj?.lastBackupAt) > 0) return Number(uObj.lastBackupAt);
    return 0;
  }

  function hasExplicitUcbTs(obj) {
    if (!obj || typeof obj !== 'object' || obj.ts === undefined || obj.ts === null) return false;
    const n = Number(obj.ts);
    return Number.isFinite(n) && n >= 0;
  }

  function pickAtomicUcbPair(pairA, tsA, pairB, tsB) {
    if (!pairA && !pairB) return { impressions: 0, rewards: 0, ts: 0 };
    if (!pairA) {
      return {
        impressions: Number(pairB?.impressions || 0),
        rewards: Number(pairB?.rewards || 0),
        ts: Math.max(0, Number(tsB || 0))
      };
    }
    if (!pairB) {
      return {
        impressions: Number(pairA?.impressions || 0),
        rewards: Number(pairA?.rewards || 0),
        ts: Math.max(0, Number(tsA || 0))
      };
    }
    const aImp = Number(pairA.impressions || 0);
    const aRew = Number(pairA.rewards || 0);
    const bImp = Number(pairB.impressions || 0);
    const bRew = Number(pairB.rewards || 0);
    const aT = Math.max(0, Number(tsA || 0));
    const bT = Math.max(0, Number(tsB || 0));
    const aActive = (aImp !== 0 || aRew !== 0 || aT > 0) ? 1 : 0;
    const bActive = (bImp !== 0 || bRew !== 0 || bT > 0) ? 1 : 0;
    if (bActive !== aActive) {
      return bActive > aActive
        ? { impressions: bImp, rewards: bRew, ts: bT }
        : { impressions: aImp, rewards: aRew, ts: aT };
    }
    if (bT !== aT) {
      return bT > aT
        ? { impressions: bImp, rewards: bRew, ts: bT }
        : { impressions: aImp, rewards: aRew, ts: aT };
    }
    if (bImp !== aImp) {
      return bImp > aImp
        ? { impressions: bImp, rewards: bRew, ts: bT }
        : { impressions: aImp, rewards: aRew, ts: aT };
    }
    return bRew > aRew
      ? { impressions: bImp, rewards: bRew, ts: bT }
      : { impressions: aImp, rewards: aRew, ts: aT };
  }

  function decomposeUcbSource(srcObj, outerObj = null) {
    const ownRaw = {};
    const delta = {};
    let hasAny = false;
    if (!srcObj || typeof srcObj !== 'object') return { ownRaw, delta, hasAny };
    const fallbackTs = resolveUcbTimestamp(srcObj, outerObj);
    const srcUcb = (srcObj.ucbStats && typeof srcObj.ucbStats === 'object') ? srcObj.ucbStats : {};
    const srcDeltas = (srcObj.ucbDeltas && typeof srcObj.ucbDeltas === 'object') ? srcObj.ucbDeltas : {};
    const srcDeltaTs = (srcObj.ucbDeltaTs && typeof srcObj.ucbDeltaTs === 'object') ? srcObj.ucbDeltaTs : {};
    if (srcObj.ucbRawSources && typeof srcObj.ucbRawSources === 'object') {
      for (const [rt, st] of Object.entries(srcObj.ucbRawSources)) {
        if (rt in LEGACY_TAG_MAP && st && typeof st === 'object') {
          const entryTs = hasExplicitUcbTs(st) ? Number(st.ts) : fallbackTs;
          const imp = Number(st.impressions || 0);
          const rew = Number(st.rewards || 0);
          if (imp !== 0 || rew !== 0 || entryTs > 0) {
            ownRaw[rt] = { impressions: imp, rewards: rew, ts: entryTs };
          }
          hasAny = true;
        }
      }
    }
    for (const [rt, st] of Object.entries(srcUcb)) {
      if (rt in LEGACY_TAG_MAP && st && typeof st === 'object') {
        const entryTs = hasExplicitUcbTs(st) ? Number(st.ts) : fallbackTs;
        const chosenRaw = pickAtomicUcbPair(ownRaw[rt], ownRaw[rt]?.ts ?? 0, st, entryTs);
        if (chosenRaw.impressions !== 0 || chosenRaw.rewards !== 0 || chosenRaw.ts > 0) {
          ownRaw[rt] = chosenRaw;
        }
        hasAny = true;
      }
    }
    const foldedFromRaw = {};
    for (const [rt, st] of Object.entries(ownRaw)) {
      const mTag = LEGACY_TAG_MAP[rt];
      if (!mTag) continue;
      const prev = foldedFromRaw[mTag] || { impressions: 0, rewards: 0 };
      foldedFromRaw[mTag] = {
        impressions: prev.impressions + st.impressions,
        rewards: prev.rewards + st.rewards
      };
    }
    const v21Keys = new Set([
      ...Object.keys(srcUcb).filter((k) => !(k in LEGACY_TAG_MAP) && ALLOWED_TAGS.includes(k)),
      ...Object.keys(srcDeltas).filter((k) => ALLOWED_TAGS.includes(k))
    ]);
    for (const tag of v21Keys) {
      const baseRaw = foldedFromRaw[tag] || { impressions: 0, rewards: 0 };
      const st = srcUcb[tag];
      const savedD = srcDeltas[tag];
      const hasStat = Boolean(st && typeof st === 'object');
      const hasSavedD = Boolean(savedD && typeof savedD === 'object');
      let dImp = 0;
      let dRew = 0;
      let entryTs = 0;
      if (hasSavedD) {
        const sImp = Number(savedD.impressions || 0);
        const sRew = Number(savedD.rewards || 0);
        const expClampedImp = Math.max(0, Number((baseRaw.impressions + sImp).toFixed(4)));
        const expClampedRew = Math.max(0, Number((baseRaw.rewards + sRew).toFixed(4)));
        const savedExplicitTs = hasExplicitUcbTs(savedD)
          ? Number(savedD.ts)
          : (Number(srcDeltaTs[tag]) > 0 ? Number(srcDeltaTs[tag]) : fallbackTs);
        if (!hasStat || (Number(st.impressions || 0) === expClampedImp && Number(st.rewards || 0) === expClampedRew)) {
          dImp = sImp;
          dRew = sRew;
          entryTs = savedExplicitTs;
        } else {
          dImp = Number((Number(st.impressions || 0) - baseRaw.impressions).toFixed(4));
          dRew = Number((Number(st.rewards || 0) - baseRaw.rewards).toFixed(4));
          entryTs = Number(srcDeltaTs[tag]) > 0 ? Number(srcDeltaTs[tag]) : savedExplicitTs;
        }
      } else if (hasStat) {
        dImp = Number((Number(st.impressions || 0) - baseRaw.impressions).toFixed(4));
        dRew = Number((Number(st.rewards || 0) - baseRaw.rewards).toFixed(4));
        entryTs = Number(srcDeltaTs[tag]) > 0
          ? Number(srcDeltaTs[tag])
          : ((dImp !== 0 || dRew !== 0 || !foldedFromRaw[tag]) ? fallbackTs : 0);
      }
      if (dImp !== 0 || dRew !== 0 || entryTs > 0) {
        delta[tag] = { impressions: dImp, rewards: dRew, ts: entryTs };
      }
      hasAny = true;
    }
    return { ownRaw, delta, hasAny, fallbackTs };
  }

  function mergeUcbStates(baseObj, baseOuter, incObj, incOuter) {
    const bDec = decomposeUcbSource(baseObj, baseOuter);
    const iDec = incObj ? decomposeUcbSource(incObj, incOuter) : { ownRaw: {}, delta: {}, hasAny: false, fallbackTs: 0 };

    const mergedRaw = {};
    let maxSeenTs = 0;
    const allRawKeys = new Set([...Object.keys(bDec.ownRaw), ...Object.keys(iDec.ownRaw)]);
    for (const rt of allRawKeys) {
      const bEntry = bDec.ownRaw[rt];
      const iEntry = iDec.ownRaw[rt];
      const chosen = pickAtomicUcbPair(bEntry, bEntry?.ts ?? 0, iEntry, iEntry?.ts ?? 0);
      if (chosen.impressions !== 0 || chosen.rewards !== 0 || chosen.ts > 0) {
        mergedRaw[rt] = chosen;
      }
      if (chosen.ts > maxSeenTs) maxSeenTs = chosen.ts;
    }

    const rawFoldedTotals = {};
    for (const [rt, st] of Object.entries(mergedRaw)) {
      const mTag = LEGACY_TAG_MAP[rt];
      if (!ALLOWED_TAGS.includes(mTag)) continue;
      const prev = rawFoldedTotals[mTag] || { impressions: 0, rewards: 0 };
      rawFoldedTotals[mTag] = {
        impressions: Number((prev.impressions + st.impressions).toFixed(4)),
        rewards: Number((prev.rewards + st.rewards).toFixed(4))
      };
    }

    const mergedUcb = {};
    const mergedDeltas = {};
    const mergedDeltaTs = {};
    for (const mTag of ALLOWED_TAGS) {
      const hasBase = Boolean(rawFoldedTotals[mTag]);
      const cD = bDec.delta[mTag];
      const iD = iDec.delta[mTag];
      if (!hasBase && !cD && !iD) continue;
      const baseImp = Number(rawFoldedTotals[mTag]?.impressions || 0);
      const baseRew = Number(rawFoldedTotals[mTag]?.rewards || 0);
      let chosen = { impressions: 0, rewards: 0, ts: 0 };
      if (cD && iD) {
        chosen = pickAtomicUcbPair(cD, Number(cD.ts || 0), iD, Number(iD.ts || 0));
      } else if (cD) {
        chosen = cD;
      } else if (iD) {
        chosen = iD;
      }
      if (chosen.impressions !== 0 || chosen.rewards !== 0 || chosen.ts > 0) {
        mergedDeltas[mTag] = { impressions: chosen.impressions, rewards: chosen.rewards, ts: Number(chosen.ts || 0) };
      }
      if (chosen.ts > 0) {
        mergedDeltaTs[mTag] = chosen.ts;
        if (chosen.ts > maxSeenTs) maxSeenTs = chosen.ts;
      }
      mergedUcb[mTag] = {
        impressions: Math.max(0, Number((baseImp + chosen.impressions).toFixed(4))),
        rewards: Math.max(0, Number((baseRew + chosen.rewards).toFixed(4)))
      };
    }
    return {
      ucbStats: mergedUcb,
      ucbRawSources: mergedRaw,
      ucbDeltas: mergedDeltas,
      ucbDeltaTs: mergedDeltaTs,
      ucbSnapshotAt: maxSeenTs
    };
  }

  function loadUserState() {
    const nowTs = Date.now();
    pendingLegacyPersist = false;
    const fallback = {
      schemaVersion: 2,
      firstUsedAt: nowTs,
      lastBackupAt: 0,
      notesSinceBackup: 0,
      theme: 'dark',
      customCards: [],
      profileTags: [],
      ucbStats: {},
      boostedCardIds: {},
      gapQuestions: [],
      paperItems: {},
      treeItems: {},
      conflictHistory: {},
      items: {}
    };
    try {
      const rawPrimary = localStorage.getItem(USER_STATE_KEY);
      const rawLegacy = localStorage.getItem(LEGACY_STATE_KEY);
      lastSyncedPrimaryRaw = rawPrimary;
      lastSyncedLegacyRaw = rawLegacy;
      if (!rawPrimary && !rawLegacy) return fallback;

      let parsedPrimary = null;
      let parsedLegacy = null;
      if (rawPrimary) {
        try { parsedPrimary = JSON.parse(rawPrimary); } catch { parsedPrimary = null; }
      }
      if (rawLegacy) {
        try { parsedLegacy = JSON.parse(rawLegacy); } catch { parsedLegacy = null; }
      }
      if (!parsedPrimary && !parsedLegacy) return fallback;

      const legacySig = parsedLegacy ? computeLegacySig(rawLegacy) : '';
      const shouldMergeLegacy = Boolean(
        parsedLegacy && (!parsedPrimary || parsedPrimary.legacyMigratedSig !== legacySig)
      );
      if (shouldMergeLegacy) {
        pendingLegacyPersist = true;
      }

      const parsed = parsedPrimary || parsedLegacy;
      const extraLegacy = (parsedPrimary && shouldMergeLegacy) ? parsedLegacy : null;

      const conflictHistory = (parsed.conflictHistory && typeof parsed.conflictHistory === 'object')
        ? JSON.parse(JSON.stringify(parsed.conflictHistory))
        : {};
      if (extraLegacy && extraLegacy.conflictHistory && typeof extraLegacy.conflictHistory === 'object') {
        for (const [ck, cv] of Object.entries(extraLegacy.conflictHistory)) {
          if (Array.isArray(cv)) pushConflictSnapsIntoMap(conflictHistory, toApoId(ck), cv);
        }
      }

      const reconcileStartupDuplicate = (bucket, normK, itemObj, isPaper) => {
        mergeItemIntoBucketCRDT(bucket, normK, itemObj, isPaper, conflictHistory, true);
      };

      const paperItems = {};
      const treeItems = {};
      const ingestSourceBuckets = (src) => {
        if (!src || typeof src !== 'object') return;
        if (src.paperItems && typeof src.paperItems === 'object') {
          for (const [k, v] of Object.entries(src.paperItems)) {
            reconcileStartupDuplicate(paperItems, toApoId(k), v, true);
          }
        }
        if (src.treeItems && typeof src.treeItems === 'object') {
          for (const [k, v] of Object.entries(src.treeItems)) {
            reconcileStartupDuplicate(treeItems, k, v, false);
          }
        }
        if (src.items && typeof src.items === 'object') {
          for (const [rawK, v] of Object.entries(src.items)) {
            const k = toApoId(rawK);
            if (k.startsWith('APO_')) {
              reconcileStartupDuplicate(paperItems, k, v, true);
            } else if (k.startsWith('TREE_')) {
              reconcileStartupDuplicate(treeItems, k, v, false);
            }
          }
        }
      };

      // Ingest primary store first, then reconcile any un-migrated legacy store (ep_user_state_v1) losslessly!
      ingestSourceBuckets(parsed);
      if (extraLegacy) {
        ingestSourceBuckets(extraLegacy);
      }

      const {
        ucbStats: migratedUcb,
        ucbRawSources,
        ucbDeltas,
        ucbDeltaTs,
        ucbSnapshotAt: resolvedUcbSnapshotAt
      } = mergeUcbStates(parsed, null, extraLegacy, null);

      const migratedBoosts = {};
      if (extraLegacy && extraLegacy.boostedCardIds && typeof extraLegacy.boostedCardIds === 'object') {
        for (const [k, v] of Object.entries(extraLegacy.boostedCardIds)) {
          migratedBoosts[toApoId(k)] = v;
        }
      }
      if (parsed.boostedCardIds && typeof parsed.boostedCardIds === 'object') {
        for (const [k, v] of Object.entries(parsed.boostedCardIds)) {
          migratedBoosts[toApoId(k)] = v;
        }
      }

      const customMap = new Map();
      const pushCustomList = (arr) => {
        if (!Array.isArray(arr)) return;
        for (const c of arr) {
          if (c && c.id) {
            const normId = toApoId(c.id);
            customMap.set(normId, { ...c, id: normId });
          }
        }
      };
      if (extraLegacy) pushCustomList(extraLegacy.customCards);
      pushCustomList(parsed.customCards);
      const migratedCustom = Array.from(customMap.values());

      const pTagMap = new Map();
      const pushProfileTags = (arr) => {
        if (!Array.isArray(arr)) return;
        for (const t of arr) {
          if (t && typeof t === 'object' && t.text && !pTagMap.has(t.text)) {
            pTagMap.set(t.text, t);
          } else if (typeof t === 'string' && t && !pTagMap.has(t)) {
            pTagMap.set(t, t);
          }
        }
      };
      pushProfileTags(parsed.profileTags);
      if (extraLegacy) pushProfileTags(extraLegacy.profileTags);

      const gapMap = new Map();
      for (const g of normalizeGapQuestions(parsed.gapQuestions)) {
        gapMap.set(g.id, g);
      }
      if (extraLegacy) {
        for (const g of normalizeGapQuestions(extraLegacy.gapQuestions)) {
          if (!gapMap.has(g.id)) gapMap.set(g.id, g);
        }
      }

      const pFirst = Number(parsed.firstUsedAt || 0);
      const lFirst = extraLegacy ? Number(extraLegacy.firstUsedAt || 0) : 0;
      const resolvedFirst = (pFirst > 0 && lFirst > 0) ? Math.min(pFirst, lFirst) : (pFirst || lFirst || nowTs);
      const resolvedTheme = (parsed.theme === 'light' || parsed.theme === 'dark')
        ? parsed.theme
        : (extraLegacy && extraLegacy.theme === 'light' ? 'light' : 'dark');

      const outState = {
        schemaVersion: 2,
        firstUsedAt: resolvedFirst,
        lastBackupAt: Math.max(Number(parsed.lastBackupAt || 0), extraLegacy ? Number(extraLegacy.lastBackupAt || 0) : 0),
        notesSinceBackup: Math.max(Number(parsed.notesSinceBackup || 0), extraLegacy ? Number(extraLegacy.notesSinceBackup || 0) : 0),
        theme: resolvedTheme,
        customCards: migratedCustom,
        profileTags: Array.from(pTagMap.values()),
        ucbStats: migratedUcb,
        ucbRawSources,
        ucbDeltas,
        ucbDeltaTs,
        ucbSnapshotAt: resolvedUcbSnapshotAt,
        boostedCardIds: migratedBoosts,
        gapQuestions: Array.from(gapMap.values()),
        paperItems,
        treeItems,
        conflictHistory,
        items: { ...paperItems, ...treeItems }
      };
      if (legacySig) {
        outState.legacyMigratedSig = legacySig;
      } else if (parsed.legacyMigratedSig) {
        outState.legacyMigratedSig = parsed.legacyMigratedSig;
      }
      return outState;
    } catch {
      lastSyncedPrimaryRaw = null;
      lastSyncedLegacyRaw = null;
      return fallback;
    }
  }

  function getNormVote(obj) {
    if (!obj || typeof obj !== 'object') return 0;
    return obj.vote === 1 ? 1 : (obj.vote === -1 ? -1 : 0);
  }

  function getVoteTs(obj) {
    if (!obj || typeof obj !== 'object') return -1;
    let vTs = -1;
    if (
      Object.prototype.hasOwnProperty.call(obj, 'voteUpdatedAt') &&
      obj.voteUpdatedAt !== null &&
      obj.voteUpdatedAt !== undefined &&
      Number.isFinite(Number(obj.voteUpdatedAt))
    ) {
      vTs = Number(obj.voteUpdatedAt);
    } else if (
      Object.prototype.hasOwnProperty.call(obj, 'vote') &&
      obj.vote !== undefined &&
      obj.vote !== null &&
      !obj.voteImplicit
    ) {
      vTs = Number(obj.updatedAt || 0);
    }
    if (
      obj.voteNeutralizedTs !== undefined &&
      obj.voteNeutralizedTs !== null &&
      Number.isFinite(Number(obj.voteNeutralizedTs))
    ) {
      vTs = Math.max(vTs, Number(obj.voteNeutralizedTs));
    }
    return vTs;
  }

  function getPoolTs(obj) {
    if (!obj || typeof obj !== 'object') return -1;
    if (obj.poolImplicit) return -1;
    if (
      Object.prototype.hasOwnProperty.call(obj, 'poolUpdatedAt') &&
      obj.poolUpdatedAt !== null &&
      obj.poolUpdatedAt !== undefined &&
      Number.isFinite(Number(obj.poolUpdatedAt))
    ) {
      return Number(obj.poolUpdatedAt);
    }
    if (
      Object.prototype.hasOwnProperty.call(obj, 'inPool') &&
      obj.inPool !== undefined &&
      obj.inPool !== null
    ) {
      return Number(obj.updatedAt || 0);
    }
    return -1;
  }

  function getNoteTs(obj) {
    if (!obj || typeof obj !== 'object') return -1;
    if (
      Object.prototype.hasOwnProperty.call(obj, 'noteUpdatedAt') &&
      obj.noteUpdatedAt !== null &&
      obj.noteUpdatedAt !== undefined &&
      Number.isFinite(Number(obj.noteUpdatedAt))
    ) {
      return Number(obj.noteUpdatedAt);
    }
    if (String(obj.note || '').trim().length > 0) {
      return Number(obj.updatedAt || 0);
    }
    return -1;
  }

  function getOwnPoolVal(obj) {
    if (!obj || typeof obj !== 'object') return false;
    if (
      Object.prototype.hasOwnProperty.call(obj, 'treeOwnInPool') &&
      obj.treeOwnInPool !== null &&
      obj.treeOwnInPool !== undefined
    ) {
      return Boolean(obj.treeOwnInPool);
    }
    return Boolean(obj.inPool);
  }

  function getEffectivePoolEntry(obj) {
    const rawPTs = getPoolTs(obj);
    const rawVTs = getVoteTs(obj);
    const rawVVal = getNormVote(obj);
    if (rawVTs >= 0 && rawVVal === -1 && rawVTs > rawPTs) {
      return { ts: rawVTs, val: false };
    }
    if (rawPTs >= 0) {
      return { ts: rawPTs, val: getOwnPoolVal(obj) };
    }
    return { ts: -1, val: Boolean(obj?.inPool) };
  }

  function getNoteClearedAt(obj) {
    if (!obj || typeof obj !== 'object') return -1;
    if (
      Object.prototype.hasOwnProperty.call(obj, 'noteClearedAt') &&
      obj.noteClearedAt !== null &&
      obj.noteClearedAt !== undefined &&
      Number.isFinite(Number(obj.noteClearedAt))
    ) {
      return Number(obj.noteClearedAt);
    }
    return -1;
  }

  function extractNoteDelSegTs(obj) {
    const out = {};
    if (!obj || typeof obj !== 'object' || !obj.noteDelSegTs || typeof obj.noteDelSegTs !== 'object') return out;
    for (const [rawSeg, rawTs] of Object.entries(obj.noteDelSegTs)) {
      const seg = String(rawSeg || '').trim();
      if (seg && Number.isFinite(Number(rawTs))) {
        out[seg] = Math.max(out[seg] ?? -Infinity, Number(rawTs));
      }
    }
    return out;
  }

  function extractNoteSegTs(obj) {
    const out = {};
    if (!obj || typeof obj !== 'object') return out;
    const rawMap = (obj.noteSegTs && typeof obj.noteSegTs === 'object') ? obj.noteSegTs : null;
    if (rawMap) {
      for (const [rawSeg, rawTs] of Object.entries(rawMap)) {
        const seg = String(rawSeg || '').trim();
        if (seg && Number.isFinite(Number(rawTs))) {
          out[seg] = Math.max(out[seg] ?? -Infinity, Number(rawTs));
        }
      }
    }
    const segs = splitNoteSegments(obj.note);
    if (segs.length === 0) return out;
    const fallbackTs = Math.max(0, getNoteTs(obj), Number(obj.updatedAt || 0));
    for (const seg of segs) {
      const explicitTs = rawMap && Object.prototype.hasOwnProperty.call(rawMap, seg) && Number.isFinite(Number(rawMap[seg]))
        ? Number(rawMap[seg])
        : fallbackTs;
      out[seg] = Math.max(out[seg] ?? -Infinity, explicitTs);
    }
    return out;
  }

  function buildCanonicalNoteFromSegTs(segTsMap, delSegTsMap = {}, noteClearedAt = -1) {
    const cleanAllAdd = {};
    for (const [rawSeg, ts] of Object.entries(segTsMap || {})) {
      const seg = String(rawSeg || '').trim();
      if (seg && Number.isFinite(Number(ts))) {
        cleanAllAdd[seg] = Math.max(cleanAllAdd[seg] ?? -Infinity, Number(ts));
      }
    }
    const aliveEntries = Object.entries(cleanAllAdd).filter(([seg, addTs]) => {
      const killTs = Math.max(
        Number.isFinite(Number(delSegTsMap?.[seg])) ? Number(delSegTsMap[seg]) : -1,
        Number.isFinite(Number(noteClearedAt)) ? Number(noteClearedAt) : -1
      );
      return Number(addTs) > killTs;
    });
    aliveEntries.sort((a, b) => {
      const diff = Number(b[1]) - Number(a[1]);
      if (diff !== 0) return diff;
      return a[0] < b[0] ? -1 : (a[0] > b[0] ? 1 : 0);
    });
    const maxAddTs = Object.values(cleanAllAdd).length > 0
      ? Math.max(...Object.values(cleanAllAdd))
      : -1;
    const maxDelTs = Object.values(delSegTsMap || {}).length > 0
      ? Math.max(...Object.values(delSegTsMap).map(Number).filter(Number.isFinite))
      : -1;
    return {
      note: aliveEntries.map(([seg]) => seg).join(' ｜ '),
      noteSegTs: cleanAllAdd,
      maxNoteTs: Math.max(-1, maxAddTs, maxDelTs, Number(noteClearedAt ?? -1))
    };
  }

  function normalizeSingleItemCRDT(rawObj, isPaperBucket = false) {
    if (!rawObj || typeof rawObj !== 'object') return rawObj;
    const ts = Number(rawObj.updatedAt || 0);
    const vTs = getVoteTs(rawObj);
    const neutralTs = (
      rawObj.voteNeutralizedTs !== undefined &&
      rawObj.voteNeutralizedTs !== null &&
      Number.isFinite(Number(rawObj.voteNeutralizedTs))
    ) ? Number(rawObj.voteNeutralizedTs) : -1;
    const effVVal = (vTs >= 0 && neutralTs === vTs) ? 0 : (vTs >= 0 ? getNormVote(rawObj) : 0);
    const effPool = getEffectivePoolEntry(rawObj);
    const hasSeparateTreeOwn = !isPaperBucket &&
      Object.prototype.hasOwnProperty.call(rawObj, 'treeOwnInPool') &&
      rawObj.treeOwnInPool !== null &&
      rawObj.treeOwnInPool !== undefined;
    const segTsMap = extractNoteSegTs(rawObj);
    const delSegTsMap = extractNoteDelSegTs(rawObj);
    const clearedAt = getNoteClearedAt(rawObj);
    const canonSingleNote = buildCanonicalNoteFromSegTs(segTsMap, delSegTsMap, clearedAt);
    const nTs = Math.max(getNoteTs(rawObj), canonSingleNote.maxNoteTs);
    const rawTrimNote = String(rawObj.note || '').trim();
    const effectiveNoteStr = (clearedAt >= 0 || Object.keys(delSegTsMap).length > 0)
      ? canonSingleNote.note
      : rawTrimNote;
    const out = {
      ...rawObj,
      read: Boolean(rawObj.read),
      taboo: Boolean(rawObj.taboo),
      inPool: hasSeparateTreeOwn ? Boolean(rawObj.inPool) : effPool.val,
      vote: effVVal,
      note: effectiveNoteStr,
      noteSegTs: canonSingleNote.noteSegTs,
      noteDelSegTs: delSegTsMap,
      noteClearedAt: clearedAt,
      updatedAt: ts,
      voteUpdatedAt: vTs,
      poolUpdatedAt: effPool.ts,
      noteUpdatedAt: nTs
    };
    if (!isPaperBucket && effPool.ts >= 0) {
      out.treeOwnInPool = effPool.val;
    } else {
      delete out.treeOwnInPool;
    }
    if (vTs >= 0) delete out.voteImplicit;
    else out.voteImplicit = true;
    if (effPool.ts >= 0) delete out.poolImplicit;
    else out.poolImplicit = true;
    if (vTs >= 0 && neutralTs === vTs) out.voteNeutralizedTs = vTs;
    else delete out.voteNeutralizedTs;
    return out;
  }

  function pushConflictSnapsIntoMap(conflictMap, targetKey, snapshots) {
    if (!conflictMap || typeof conflictMap !== 'object' || !Array.isArray(snapshots)) return;
    const prev = Array.isArray(conflictMap[targetKey]) ? conflictMap[targetKey].slice() : [];
    const bySig = new Map(
      prev.map((h) => [`${h.paperId || ''}|${getNormVote(h)}|${h.inPool ? 1 : 0}|${String(h.note || '').trim()}`, h])
    );
    for (const s of snapshots) {
      if (!s || typeof s !== 'object') continue;
      const pid = s.paperId ? String(s.paperId) : '';
      const v = getNormVote(s);
      const ip = Boolean(s.inPool);
      const nt = String(s.note || '').trim();
      const sVTs = getVoteTs(s);
      const sPTs = getPoolTs(s);
      const sNTs = getNoteTs(s);
      const sSegMap = extractNoteSegTs(s);
      const hk = `${pid}|${v}|${ip ? 1 : 0}|${nt}`;
      const existing = bySig.get(hk);
      if (existing) {
        existing.updatedAt = Math.max(Number(existing.updatedAt || 0), Number(s.updatedAt || 0));
        if (sVTs >= 0) {
          const exVTs = Object.prototype.hasOwnProperty.call(existing, 'voteUpdatedAt') ? Number(existing.voteUpdatedAt) : -1;
          existing.voteUpdatedAt = Math.max(exVTs, sVTs);
        }
        if (sPTs >= 0) {
          const exPTs = Object.prototype.hasOwnProperty.call(existing, 'poolUpdatedAt') ? Number(existing.poolUpdatedAt) : -1;
          existing.poolUpdatedAt = Math.max(exPTs, sPTs);
        }
        if (sNTs >= 0) {
          const exNTs = Object.prototype.hasOwnProperty.call(existing, 'noteUpdatedAt') ? Number(existing.noteUpdatedAt) : -1;
          existing.noteUpdatedAt = Math.max(exNTs, sNTs);
        }
        if (Object.keys(sSegMap).length > 0) {
          const exMap = (existing.noteSegTs && typeof existing.noteSegTs === 'object') ? { ...existing.noteSegTs } : extractNoteSegTs(existing);
          for (const [seg, ts] of Object.entries(sSegMap)) {
            exMap[seg] = Math.max(exMap[seg] ?? -Infinity, Number(ts));
          }
          existing.noteSegTs = exMap;
        }
        continue;
      }
      const entry = { vote: v, inPool: ip, note: nt, updatedAt: Number(s.updatedAt || 0) };
      if (sVTs >= 0) entry.voteUpdatedAt = sVTs;
      if (sPTs >= 0) entry.poolUpdatedAt = sPTs;
      if (sNTs >= 0) entry.noteUpdatedAt = sNTs;
      if (Object.keys(sSegMap).length > 0) entry.noteSegTs = sSegMap;
      if (pid) entry.paperId = pid;
      bySig.set(hk, entry);
      prev.push(entry);
    }
    prev.sort((a, b) => {
      const ka = `${a.paperId || ''}|${a.vote || 0}|${a.inPool ? 1 : 0}|${String(a.note || '').trim()}`;
      const kb = `${b.paperId || ''}|${b.vote || 0}|${b.inPool ? 1 : 0}|${String(b.note || '').trim()}`;
      return ka < kb ? -1 : (ka > kb ? 1 : 0);
    });
    conflictMap[targetKey] = prev;
  }

  function mergeItemIntoBucketCRDT(bucket, normCid, item, isPaperBucket = false, conflictMap = null, recordConflicts = true) {
    if (!item || typeof item !== 'object') return;
    const incN = normalizeSingleItemCRDT(item, isPaperBucket);
    const rawCur = bucket[normCid];
    if (!rawCur) {
      bucket[normCid] = incN;
      return;
    }
    const curN = normalizeSingleItemCRDT(rawCur, isPaperBucket);

    const curVote = curN.vote;
    const incVote = incN.vote;
    const curVTs = curN.voteUpdatedAt;
    const incVTs = incN.voteUpdatedAt;
    const curPTs = curN.poolUpdatedAt;
    const incPTs = incN.poolUpdatedAt;
    const curOwnPool = curPTs >= 0 ? getOwnPoolVal(curN) : Boolean(curN.inPool);
    const incOwnPool = incPTs >= 0 ? getOwnPoolVal(incN) : Boolean(incN.inPool);

    const voteDiff = curVTs >= 0 && incVTs >= 0 && curVote !== incVote;
    const poolDiff = curPTs >= 0 && incPTs >= 0 && curOwnPool !== incOwnPool;
    const curNote = curN.note;
    const incNote = incN.note;
    const sameNoteSet = hasAllNoteSegments(curNote, incNote) && hasAllNoteSegments(incNote, curNote);
    const noteDiff = Boolean(curNote && incNote && !sameNoteSet);

    if (recordConflicts && conflictMap && (voteDiff || poolDiff || noteDiff)) {
      const snapsToPush = [];
      if (curN.voteNeutralizedTs === undefined) {
        snapsToPush.push(isPaperBucket ? { ...curN, inPool: curOwnPool, paperId: normCid } : { ...curN, inPool: curOwnPool });
      }
      if (incN.voteNeutralizedTs === undefined) {
        snapsToPush.push(isPaperBucket ? { ...incN, inPool: incOwnPool, paperId: normCid } : { ...incN, inPool: incOwnPool });
      }
      if (snapsToPush.length > 0) {
        pushConflictSnapsIntoMap(conflictMap, normCid, snapsToPush);
      }
    }

    const curNeutralTs = curN.voteNeutralizedTs !== undefined ? Number(curN.voteNeutralizedTs) : -1;
    const incNeutralTs = incN.voteNeutralizedTs !== undefined ? Number(incN.voteNeutralizedTs) : -1;
    const histArr = (conflictMap && Array.isArray(conflictMap[normCid])) ? conflictMap[normCid] : [];
    const matchScope = (h) => isPaperBucket ? (!h?.paperId || h.paperId === normCid) : !h?.paperId;
    const snapVTs = (h) => (
      Object.prototype.hasOwnProperty.call(h || {}, 'voteUpdatedAt') && Number.isFinite(Number(h.voteUpdatedAt))
        ? Number(h.voteUpdatedAt)
        : Number(h?.updatedAt || 0)
    );
    const hasHistBothAt = (tsVal) => tsVal >= 0 &&
      histArr.some((h) => matchScope(h) && snapVTs(h) === tsVal && Number(h?.vote) === 1) &&
      histArr.some((h) => matchScope(h) && snapVTs(h) === tsVal && Number(h?.vote) === -1);

    let resolvedVote = 0;
    let nextVTs = -1;
    let nextNeutralTs = -1;
    if (curVTs < 0 && incVTs < 0) {
      resolvedVote = 0;
      nextVTs = -1;
      nextNeutralTs = -1;
    } else if (curVTs === incVTs) {
      const voteConflict = curVote !== 0 && incVote !== 0 && curVote !== incVote;
      const neutralized = Boolean(voteConflict || curNeutralTs === curVTs || incNeutralTs === curVTs || hasHistBothAt(curVTs));
      resolvedVote = neutralized ? 0 : (incVote !== 0 ? incVote : curVote);
      nextVTs = curVTs;
      nextNeutralTs = neutralized ? curVTs : -1;
    } else if (incVTs > curVTs) {
      const neutralized = Boolean(incNeutralTs === incVTs || hasHistBothAt(incVTs));
      resolvedVote = neutralized ? 0 : incVote;
      nextVTs = incVTs;
      nextNeutralTs = neutralized ? incVTs : -1;
    } else {
      const neutralized = Boolean(curNeutralTs === curVTs || hasHistBothAt(curVTs));
      resolvedVote = neutralized ? 0 : curVote;
      nextVTs = curVTs;
      nextNeutralTs = neutralized ? curVTs : -1;
    }

    let resolvedOwnPool = false;
    let nextPTs = -1;
    if (curPTs < 0 && incPTs < 0) {
      resolvedOwnPool = Boolean(curOwnPool || incOwnPool);
      nextPTs = -1;
    } else if (curPTs === incPTs) {
      resolvedOwnPool = Boolean(curOwnPool || incOwnPool);
      nextPTs = curPTs;
    } else if (incPTs > curPTs) {
      resolvedOwnPool = Boolean(incOwnPool);
      nextPTs = incPTs;
    } else {
      resolvedOwnPool = Boolean(curOwnPool);
      nextPTs = curPTs;
    }

    const joinedSegTs = {};
    for (const [seg, ts] of Object.entries(curN.noteSegTs || {})) {
      joinedSegTs[seg] = Math.max(joinedSegTs[seg] ?? -Infinity, Number(ts));
    }
    for (const [seg, ts] of Object.entries(incN.noteSegTs || {})) {
      joinedSegTs[seg] = Math.max(joinedSegTs[seg] ?? -Infinity, Number(ts));
    }
    const joinedDelSegTs = {};
    for (const [seg, ts] of Object.entries(curN.noteDelSegTs || {})) {
      joinedDelSegTs[seg] = Math.max(joinedDelSegTs[seg] ?? -Infinity, Number(ts));
    }
    for (const [seg, ts] of Object.entries(incN.noteDelSegTs || {})) {
      joinedDelSegTs[seg] = Math.max(joinedDelSegTs[seg] ?? -Infinity, Number(ts));
    }
    const joinedClearedAt = Math.max(getNoteClearedAt(curN), getNoteClearedAt(incN));
    const canonNote = buildCanonicalNoteFromSegTs(joinedSegTs, joinedDelSegTs, joinedClearedAt);
    const nextNTs = Math.max(curN.noteUpdatedAt, incN.noteUpdatedAt, canonNote.maxNoteTs);

    const curUpdated = Number(curN.updatedAt || 0);
    const incUpdated = Number(incN.updatedAt || 0);
    const incNewerOverall = incUpdated !== curUpdated
      ? incUpdated > curUpdated
      : canonicalJson(incN) >= canonicalJson(curN);
    const mergedFolded = Array.from(new Set([
      ...(Array.isArray(curN.foldedBranchIds) ? curN.foldedBranchIds : []),
      ...(Array.isArray(incN.foldedBranchIds) ? incN.foldedBranchIds : [])
    ])).sort();
    const mergedProjPools = Array.from(new Set([
      ...(Array.isArray(curN.projectedPaperPoolIds) ? curN.projectedPaperPoolIds : []),
      ...(Array.isArray(incN.projectedPaperPoolIds) ? incN.projectedPaperPoolIds : [])
    ])).sort();
    const mergedProjNotes = Array.from(new Set([
      ...(Array.isArray(curN.projectedPaperNoteKeys) ? curN.projectedPaperNoteKeys : []),
      ...(Array.isArray(incN.projectedPaperNoteKeys) ? incN.projectedPaperNoteKeys : [])
    ])).sort();

    const mergedObj = {
      ...(incNewerOverall ? curN : incN),
      ...(incNewerOverall ? incN : curN),
      read: Boolean(curN.read || incN.read),
      taboo: Boolean(curN.taboo || incN.taboo),
      inPool: resolvedOwnPool,
      vote: resolvedVote,
      note: canonNote.note,
      noteSegTs: canonNote.noteSegTs,
      noteDelSegTs: joinedDelSegTs,
      noteClearedAt: joinedClearedAt,
      updatedAt: Math.max(curUpdated, incUpdated),
      voteUpdatedAt: nextVTs,
      poolUpdatedAt: nextPTs,
      noteUpdatedAt: nextNTs
    };
    if (!isPaperBucket && nextPTs >= 0) {
      mergedObj.treeOwnInPool = resolvedOwnPool;
    } else {
      delete mergedObj.treeOwnInPool;
    }
    if (mergedFolded.length > 0 || Array.isArray(curN.foldedBranchIds) || Array.isArray(incN.foldedBranchIds)) {
      mergedObj.foldedBranchIds = mergedFolded;
    }
    if (mergedProjPools.length > 0 || Array.isArray(curN.projectedPaperPoolIds) || Array.isArray(incN.projectedPaperPoolIds)) {
      mergedObj.projectedPaperPoolIds = mergedProjPools;
    }
    if (mergedProjNotes.length > 0 || Array.isArray(curN.projectedPaperNoteKeys) || Array.isArray(incN.projectedPaperNoteKeys)) {
      mergedObj.projectedPaperNoteKeys = mergedProjNotes;
    }
    if (nextVTs >= 0) delete mergedObj.voteImplicit;
    else mergedObj.voteImplicit = true;
    if (nextPTs >= 0) delete mergedObj.poolImplicit;
    else mergedObj.poolImplicit = true;
    if (nextNeutralTs >= 0) mergedObj.voteNeutralizedTs = nextNeutralTs;
    else delete mergedObj.voteNeutralizedTs;
    bucket[normCid] = mergedObj;
  }

  function mergeConflictItemIntoBucket(bucket, normCid, item, isPaperBucket = false, recordConflicts = true) {
    if (recordConflicts && state && state.userState && !state.userState.conflictHistory) {
      state.userState.conflictHistory = {};
    }
    const cMap = (state && state.userState) ? state.userState.conflictHistory : null;
    mergeItemIntoBucketCRDT(bucket, normCid, item, isPaperBucket, cMap, recordConflicts);
  }

  function extractNormalizedStateBuckets(src, recordConflicts = false) {
    const pBucket = {};
    const tBucket = {};
    if (!src || typeof src !== 'object') return { paperItems: pBucket, treeItems: tBucket };
    if (src.paperItems && typeof src.paperItems === 'object') {
      for (const [rawK, v] of Object.entries(src.paperItems)) {
        if (v && typeof v === 'object') {
          mergeConflictItemIntoBucket(pBucket, toApoId(rawK), v, true, recordConflicts);
        }
      }
    }
    if (src.treeItems && typeof src.treeItems === 'object') {
      for (const [k, v] of Object.entries(src.treeItems)) {
        if (v && typeof v === 'object') {
          mergeConflictItemIntoBucket(tBucket, k, v, false, recordConflicts);
        }
      }
    }
    if (src.items && typeof src.items === 'object') {
      for (const [rawK, v] of Object.entries(src.items)) {
        if (!v || typeof v !== 'object') continue;
        const k = toApoId(rawK);
        if (k.startsWith('APO_')) {
          mergeConflictItemIntoBucket(pBucket, k, v, true, recordConflicts);
        } else if (k.startsWith('TREE_')) {
          mergeConflictItemIntoBucket(tBucket, k, v, false, recordConflicts);
        }
      }
    }
    return { paperItems: pBucket, treeItems: tBucket };
  }

  function canonicalJson(val) {
    if (val === null || val === undefined || typeof val !== 'object') {
      return JSON.stringify(val ?? null);
    }
    if (Array.isArray(val)) {
      return `[${val.map((item) => canonicalJson(item)).join(',')}]`;
    }
    const keys = Object.keys(val).sort();
    return `{${keys.map((k) => `${JSON.stringify(k)}:${canonicalJson(val[k])}`).join(',')}}`;
  }

  function reconcileExternalDiskState(options = {}) {
    if (!state || !state.userState) return false;
    let curPrimary = null;
    let curLegacy = null;
    try {
      curPrimary = localStorage.getItem(USER_STATE_KEY);
      curLegacy = localStorage.getItem(LEGACY_STATE_KEY);
    } catch {
      return false;
    }
    const primaryChanged = curPrimary !== lastSyncedPrimaryRaw;
    const legacyChanged = curLegacy !== lastSyncedLegacyRaw;
    if (!primaryChanged && !legacyChanged) return false;

    let baseObj = null;
    if (lastSyncedPrimaryRaw) {
      try { baseObj = JSON.parse(lastSyncedPrimaryRaw); } catch { baseObj = null; }
    }
    let theirsPrimary = null;
    if (primaryChanged && curPrimary) {
      try { theirsPrimary = JSON.parse(curPrimary); } catch { theirsPrimary = null; }
    }
    let theirsLegacy = null;
    if (legacyChanged && curLegacy) {
      try { theirsLegacy = JSON.parse(curLegacy); } catch { theirsLegacy = null; }
    }

    if (!state.userState.paperItems) state.userState.paperItems = {};
    if (!state.userState.treeItems) state.userState.treeItems = {};
    if (!state.userState.conflictHistory) state.userState.conflictHistory = {};

    if (theirsPrimary && typeof theirsPrimary === 'object') {
      if (theirsPrimary.conflictHistory && typeof theirsPrimary.conflictHistory === 'object') {
        for (const [ck, cv] of Object.entries(theirsPrimary.conflictHistory)) {
          if (Array.isArray(cv)) appendConflictSnapshots(toApoId(ck), cv);
        }
      }
      const baseB = extractNormalizedStateBuckets(baseObj, false);
      const theirB = extractNormalizedStateBuckets(theirsPrimary, true);
      const mergeBucket3Way = (oursMap, baseMap, theirMap, isPaper) => {
        const allKeys = new Set([
          ...Object.keys(oursMap || {}),
          ...Object.keys(baseMap || {}),
          ...Object.keys(theirMap || {})
        ]);
        for (const k of allKeys) {
          const oVal = oursMap[k];
          const bVal = baseMap[k];
          const tVal = theirMap[k];
          if (!tVal || typeof tVal !== 'object') {
            // Never delete existing entries when an older/partial snapshot omits keys
            continue;
          }
          if (!oVal || typeof oVal !== 'object') {
            oursMap[k] = normalizeSingleItemCRDT(tVal, isPaper);
            continue;
          }
          const oJson = canonicalJson(oVal);
          const bJson = canonicalJson(bVal ?? null);
          const tJson = canonicalJson(tVal);
          if (oJson === bJson) {
            if (tJson === bJson) continue;
            mergeConflictItemIntoBucket(oursMap, k, tVal, isPaper, true);
          } else if (tJson === bJson) {
            // Ours modified since base while theirs did not -> keep ours verbatim
          } else {
            mergeConflictItemIntoBucket(oursMap, k, tVal, isPaper, true);
          }
        }
      };
      mergeBucket3Way(state.userState.paperItems, baseB.paperItems, theirB.paperItems, true);
      mergeBucket3Way(state.userState.treeItems, baseB.treeItems, theirB.treeItems, false);
      for (const [tk, tv] of Object.entries(theirB.treeItems)) {
        const wasPooled = Boolean(baseB.treeItems[tk]?.inPool);
        const nowPooled = Boolean(state.userState.treeItems[tk]?.inPool);
        if (!wasPooled && Boolean(tv?.inPool) && nowPooled) {
          state.checkedPoolIds.add(tk);
        } else if (wasPooled && !Boolean(tv?.inPool) && !nowPooled) {
          state.checkedPoolIds.delete(tk);
        }
      }

      const mergedUcb = mergeUcbStates(state.userState, null, theirsPrimary, null);
      state.userState.ucbStats = mergedUcb.ucbStats;
      state.userState.ucbRawSources = mergedUcb.ucbRawSources;
      state.userState.ucbDeltas = mergedUcb.ucbDeltas;
      state.userState.ucbDeltaTs = mergedUcb.ucbDeltaTs;
      state.userState.ucbSnapshotAt = mergedUcb.ucbSnapshotAt;

      if (Array.isArray(theirsPrimary.customCards)) {
        const cMap = new Map((state.userState.customCards || []).map((c) => [toApoId(c.id), { ...c, id: toApoId(c.id) }]));
        for (const c of theirsPrimary.customCards) {
          if (c && c.id) {
            const nid = toApoId(c.id);
            const normC = { ...c, id: nid };
            const prevC = cMap.get(nid);
            if (!prevC) {
              cMap.set(nid, normC);
            } else {
              const pTs = Number(prevC.updatedAt || prevC.createdAt || 0);
              const nTs = Number(normC.updatedAt || normC.createdAt || 0);
              if (nTs > pTs || (nTs === pTs && canonicalJson(normC) > canonicalJson(prevC))) {
                cMap.set(nid, normC);
              }
            }
          }
        }
        state.userState.customCards = Array.from(cMap.values());
      }
      if (Array.isArray(theirsPrimary.profileTags)) {
        const pMap = new Map((state.userState.profileTags || []).map((t) => [t.text || t, t]));
        for (const t of theirsPrimary.profileTags) {
          const tk = t && typeof t === 'object' ? t.text : t;
          if (!tk) continue;
          const prevT = pMap.get(tk);
          if (!prevT) {
            pMap.set(tk, t);
          } else if (typeof prevT === 'object' && typeof t === 'object') {
            pMap.set(tk, { ...prevT, ...t, text: tk, active: Boolean(prevT.active || t.active) });
          }
        }
        state.userState.profileTags = Array.from(pMap.values());
      }
      if (theirsPrimary.boostedCardIds && typeof theirsPrimary.boostedCardIds === 'object') {
        const nextBoosts = { ...(state.userState.boostedCardIds || {}) };
        for (const [bk, bv] of Object.entries(theirsPrimary.boostedCardIds)) {
          const nbk = toApoId(bk);
          nextBoosts[nbk] = Math.max(Number(nextBoosts[nbk] || 0), Number(bv || 0));
        }
        state.userState.boostedCardIds = nextBoosts;
      }
      const theirGaps = normalizeGapQuestions(theirsPrimary.gapQuestions || []);
      if (theirGaps.length > 0) {
        const gMap = new Map(normalizeGapQuestions(state.userState.gapQuestions).map((g) => [g.id, g]));
        for (const g of theirGaps) {
          if (!gMap.has(g.id)) gMap.set(g.id, g);
        }
        state.userState.gapQuestions = Array.from(gMap.values());
      }
      state.userState.lastBackupAt = Math.max(
        Number(state.userState.lastBackupAt || 0),
        Number(theirsPrimary.lastBackupAt || 0)
      );
      if (theirsPrimary.legacyMigratedSig && !state.userState.legacyMigratedSig) {
        state.userState.legacyMigratedSig = theirsPrimary.legacyMigratedSig;
      }
    }

    if (theirsLegacy && typeof theirsLegacy === 'object') {
      const legSig = computeLegacySig(curLegacy);
      if (state.userState.legacyMigratedSig !== legSig) {
        if (theirsLegacy.conflictHistory && typeof theirsLegacy.conflictHistory === 'object') {
          for (const [ck, cv] of Object.entries(theirsLegacy.conflictHistory)) {
            if (Array.isArray(cv)) appendConflictSnapshots(toApoId(ck), cv);
          }
        }
        const legB = extractNormalizedStateBuckets(theirsLegacy, true);
        for (const [k, v] of Object.entries(legB.paperItems)) {
          mergeConflictItemIntoBucket(state.userState.paperItems, k, v, true);
        }
        for (const [k, v] of Object.entries(legB.treeItems)) {
          mergeConflictItemIntoBucket(state.userState.treeItems, k, v, false);
        }
        const mergedLegUcb = mergeUcbStates(state.userState, null, theirsLegacy, null);
        state.userState.ucbStats = mergedLegUcb.ucbStats;
        state.userState.ucbRawSources = mergedLegUcb.ucbRawSources;
        state.userState.ucbDeltas = mergedLegUcb.ucbDeltas;
        state.userState.ucbDeltaTs = mergedLegUcb.ucbDeltaTs;
        state.userState.ucbSnapshotAt = mergedLegUcb.ucbSnapshotAt;
        state.userState.legacyMigratedSig = legSig;
      }
    }

    state.userState.items = {
      ...(state.userState.paperItems || {}),
      ...(state.userState.treeItems || {})
    };
    lastSyncedPrimaryRaw = curPrimary;
    lastSyncedLegacyRaw = curLegacy;
    if (options.projectTrees !== false && state.rawTreesBundle) {
      hydrateTreesBundle(state.rawTreesBundle, { skipSave: true });
      state.userState.items = {
        ...(state.userState.paperItems || {}),
        ...(state.userState.treeItems || {})
      };
    }
    if (!options.skipHealPersist && (curPrimary !== null || curLegacy !== null)) {
      const diskObj = primaryChanged ? theirsPrimary : baseObj;
      if (!curPrimary || canonicalJson(state.userState) !== canonicalJson(diskObj)) {
        saveUserState({ skipDiskReconcile: true, silentToast: true });
      }
    }
    return true;
  }

  function saveUserState(options = {}) {
    if (!options.skipDiskReconcile) {
      reconcileExternalDiskState({
        projectTrees: Boolean(state.rawTreesBundle && !options.insideHydrate),
        skipHealPersist: true
      });
    }
    state.userState.items = {
      ...(state.userState.paperItems || {}),
      ...(state.userState.treeItems || {})
    };
    let saved = false;
    try {
      const serialized = JSON.stringify(state.userState);
      localStorage.setItem(USER_STATE_KEY, serialized);
      lastSyncedPrimaryRaw = serialized;
      try { lastSyncedLegacyRaw = localStorage.getItem(LEGACY_STATE_KEY); } catch { /* ignore */ }
      saved = true;
    } catch {
      if (!options.silentToast) {
        showToast('本地存储空间不足，更改未能写入本地存储');
      }
    }
    updateBackupIndicator();
    return saved;
  }

  function getItemState(cardId) {
    const isTree = String(cardId || '').startsWith('TREE_');
    const bucket = isTree ? (state.userState.treeItems || {}) : (state.userState.paperItems || {});
    const existing = bucket[cardId] || state.userState.items[cardId];
    if (existing) {
      const vote = existing.vote === 1 ? 1 : (existing.vote === -1 ? -1 : 0);
      return {
        read: false,
        inPool: false,
        vote: 0,
        taboo: false,
        note: '',
        foldedBranchIds: [],
        projectedPaperPoolIds: [],
        projectedPaperNoteKeys: [],
        updatedAt: 0,
        ...existing,
        vote
      };
    }
    return {
      read: false,
      inPool: false,
      vote: 0,
      taboo: false,
      note: '',
      foldedBranchIds: [],
      projectedPaperPoolIds: [],
      projectedPaperNoteKeys: [],
      updatedAt: 0
    };
  }

  function patchItemState(cardId, patch, countForBackup = false, options = {}) {
    const prevSyncPrimary = lastSyncedPrimaryRaw;
    const prevSyncLegacy = lastSyncedLegacyRaw;
    const prevFullSnapshot = !options.skipSave ? JSON.stringify(state.userState) : null;
    const extMerged = !options.skipSave ? reconcileExternalDiskState({ projectTrees: true, skipHealPersist: true }) : false;

    const isTree = String(cardId || '').startsWith('TREE_');
    if (isTree && !state.userState.treeItems) state.userState.treeItems = {};
    if (!isTree && !state.userState.paperItems) state.userState.paperItems = {};
    const bucket = isTree ? state.userState.treeItems : state.userState.paperItems;
    const hadPrev = Object.prototype.hasOwnProperty.call(bucket, cardId);
    const prevRaw = hadPrev ? { ...bucket[cardId] } : undefined;
    const hadPrevItem = Object.prototype.hasOwnProperty.call(state.userState.items, cardId);
    const prevItemRaw = hadPrevItem ? { ...state.userState.items[cardId] } : undefined;
    const prevNotesCnt = state.userState.notesSinceBackup || 0;

    const prev = getItemState(cardId);
    if (extMerged && hadPrev) {
      const prevVote = prev.vote === 1 ? 1 : (prev.vote === -1 ? -1 : 0);
      const nextVote = patch.vote !== undefined ? (patch.vote === 1 ? 1 : (patch.vote === -1 ? -1 : 0)) : prevVote;
      const prevNote = String(prev.note || '').trim();
      const nextNote = patch.note !== undefined ? String(patch.note || '').trim() : prevNote;
      if ((prevVote !== 0 && nextVote !== prevVote) || (prevNote && nextNote !== prevNote)) {
        appendConflictSnapshots(cardId, [isTree ? { ...prev } : { ...prev, paperId: cardId }]);
      }
    }
    const prevVoteTs = hadPrev && prevRaw ? getVoteTs(prevRaw) : -1;
    const prevPoolEntry = hadPrev && prevRaw ? getEffectivePoolEntry(prevRaw) : { ts: -1, val: false };
    const prevNoteTs = hadPrev && prevRaw ? getNoteTs(prevRaw) : -1;
    const prevSegMap = hadPrev && prevRaw ? extractNoteSegTs(prevRaw) : {};
    const prevDelSegMap = hadPrev && prevRaw ? extractNoteDelSegTs(prevRaw) : {};
    const prevClearedAt = hadPrev && prevRaw ? getNoteClearedAt(prevRaw) : -1;
    const nextTs = Math.max(Date.now(), Number(prev.updatedAt || 0) + 1);
    let nextPoolTs = prevPoolEntry.ts;
    let nextOwnPoolVal = prevPoolEntry.val;
    if (patch.inPool !== undefined) {
      nextPoolTs = nextTs;
      nextOwnPoolVal = Boolean(patch.inPool);
    } else if (patch.vote === -1) {
      nextPoolTs = nextTs;
      nextOwnPoolVal = false;
    }
    let nextNoteSegTs = { ...prevSegMap };
    let nextNoteDelSegTs = { ...prevDelSegMap };
    let nextNoteClearedAt = prevClearedAt;
    if (patch.note !== undefined) {
      const newSegs = splitNoteSegments(patch.note);
      const newSegSet = new Set(newSegs);
      for (const oldSeg of new Set([...Object.keys(prevSegMap), ...splitNoteSegments(prev.note)])) {
        if (oldSeg && !newSegSet.has(oldSeg)) {
          nextNoteDelSegTs[oldSeg] = nextTs;
        }
      }
      if (newSegs.length === 0) {
        nextNoteClearedAt = nextTs;
      }
      nextNoteSegTs = { ...prevSegMap };
      for (const seg of newSegs) {
        const minAliveTs = Math.max(nextNoteDelSegTs[seg] ?? -1, nextNoteClearedAt) + 1;
        const prevAddTs = Object.prototype.hasOwnProperty.call(prevSegMap, seg) ? Number(prevSegMap[seg]) : -1;
        nextNoteSegTs[seg] = prevAddTs >= minAliveTs ? prevAddTs : Math.max(nextTs, minAliveTs);
      }
    }
    const nextObj = {
      ...prev,
      ...patch,
      noteSegTs: nextNoteSegTs,
      noteDelSegTs: nextNoteDelSegTs,
      noteClearedAt: nextNoteClearedAt,
      updatedAt: nextTs,
      voteUpdatedAt: patch.vote !== undefined ? nextTs : prevVoteTs,
      poolUpdatedAt: nextPoolTs,
      noteUpdatedAt: patch.note !== undefined ? nextTs : prevNoteTs
    };
    if (isTree && nextPoolTs >= 0) {
      nextObj.treeOwnInPool = nextOwnPoolVal;
    } else {
      delete nextObj.treeOwnInPool;
    }
    if (nextObj.voteUpdatedAt >= 0) {
      delete nextObj.voteImplicit;
    } else {
      nextObj.voteImplicit = true;
    }
    if (nextObj.poolUpdatedAt >= 0) {
      delete nextObj.poolImplicit;
    } else {
      nextObj.poolImplicit = true;
    }
    if (patch.vote !== undefined) {
      delete nextObj.voteNeutralizedTs;
    }
    bucket[cardId] = nextObj;
    state.userState.items[cardId] = nextObj;
    if (countForBackup) {
      state.userState.notesSinceBackup = prevNotesCnt + 1;
    }
    if (options.skipSave) return true;
    const saved = saveUserState();
    if (!saved) {
      if (prevFullSnapshot) {
        state.userState = JSON.parse(prevFullSnapshot);
      } else {
        if (hadPrev) bucket[cardId] = prevRaw;
        else delete bucket[cardId];
        if (hadPrevItem) state.userState.items[cardId] = prevItemRaw;
        else delete state.userState.items[cardId];
        state.userState.notesSinceBackup = prevNotesCnt;
      }
      lastSyncedPrimaryRaw = prevSyncPrimary;
      lastSyncedLegacyRaw = prevSyncLegacy;
      updateBackupIndicator();
      return false;
    }
    return true;
  }

  function updateBackupIndicator() {
    const dot = $('backup-dot');
    const count = state.userState.notesSinceBackup || 0;
    const anchorTime = Math.max(
      Number(state.userState.lastBackupAt || 0),
      Number(state.userState.firstUsedAt || Date.now())
    );
    const overdue = (Date.now() - anchorTime) > 7 * 24 * 3600 * 1000;
    dot.classList.toggle('hidden', !(count >= 10 && overdue));
  }

  function applyTheme(theme, options = {}) {
    const resolved = theme === 'light' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', resolved);
    $('meta-theme-color').setAttribute('content', resolved === 'light' ? '#F6F8FA' : '#0E1014');
    state.userState.theme = resolved;
    if (!options.skipSave) {
      saveUserState();
    }
  }

  function showToast(msg, opts = null) {
    const toast = $('toast');
    const txtEl = $('toast-text');
    const actBtn = $('toast-action-btn');
    if (txtEl) {
      txtEl.textContent = msg;
    } else {
      toast.textContent = msg;
    }
    if (actBtn) {
      if (opts && opts.actionText && typeof opts.onAction === 'function') {
        actBtn.textContent = opts.actionText;
        actBtn.onclick = (ev) => {
          ev.stopPropagation();
          clearTimeout(showToast._timer);
          toast.classList.add('hidden');
          opts.onAction();
        };
        actBtn.classList.remove('hidden');
      } else {
        actBtn.onclick = null;
        actBtn.classList.add('hidden');
      }
    }
    toast.classList.remove('hidden');
    clearTimeout(showToast._timer);
    const dur = (opts && opts.durationMs) ? opts.durationMs : 2200;
    showToast._timer = setTimeout(() => {
      toast.classList.add('hidden');
    }, dur);
  }

  function showPoolBurst(isAdded) {
    const el = $('pool-burst');
    if (!el) return;
    el.textContent = isAdded ? '★ 已收入便签池' : '☆ 已移出便签池';
    el.classList.remove('hidden');
    clearTimeout(showPoolBurst._timer);
    showPoolBurst._timer = setTimeout(() => {
      el.classList.add('hidden');
    }, 650);
  }

  function resolveCanonicalCardId(rawId) {
    const clean = toApoId(String(rawId || '').trim().replace(/^#/, ''));
    if (clean.startsWith('TREE_')) return clean;
    return state.paperToTreeMap.get(clean) || state.mergedAliasMap.get(clean) || clean;
  }

  function splitNoteSegments(raw) {
    return String(raw || '')
      .split(' ｜ ')
      .map((s) => s.trim())
      .filter(Boolean);
  }

  function hasExactNoteSegment(combinedStr, candidateNote) {
    const cand = String(candidateNote || '').trim();
    if (!cand) return true;
    return splitNoteSegments(combinedStr).some((seg) => seg === cand);
  }

  function hasAllNoteSegments(supersetStr, subsetStr) {
    const subSegs = splitNoteSegments(subsetStr);
    if (subSegs.length === 0) return true;
    const supSet = new Set(splitNoteSegments(supersetStr));
    return subSegs.every((seg) => supSet.has(seg));
  }

  function hasProjectedTreeNote(combinedTreeNote, pid, paperNote) {
    const cand = String(paperNote || '').trim();
    if (!cand) return true;
    const tagged = `[#${String(pid || '').slice(4, 8)}] ${cand}`;
    return splitNoteSegments(combinedTreeNote).some((seg) => seg === cand || seg === tagged);
  }

  function mergeNoteStrings(primaryStr, secondaryStr) {
    const out = splitNoteSegments(primaryStr);
    for (const seg of splitNoteSegments(secondaryStr)) {
      if (!hasExactNoteSegment(out.join(' ｜ '), seg)) {
        out.push(seg);
      }
    }
    return out.join(' ｜ ');
  }

  function appendConflictSnapshots(targetKey, snapshots) {
    if (!state.userState.conflictHistory) state.userState.conflictHistory = {};
    pushConflictSnapsIntoMap(state.userState.conflictHistory, targetKey, snapshots);
  }

  function hydrateTreesBundle(bundle, options = {}) {
    const trees = Array.isArray(bundle?.trees) ? bundle.trees : [];
    const papersObj = (bundle && bundle.papers && typeof bundle.papers === 'object') ? bundle.papers : {};
    const p2tObj = (bundle && bundle.paperToTreeMap && typeof bundle.paperToTreeMap === 'object') ? bundle.paperToTreeMap : {};

    const pMap = new Map();
    for (const [pid, pobj] of Object.entries(papersObj)) {
      pMap.set(pid, pobj);
    }
    const p2t = new Map();
    for (const [pid, tid] of Object.entries(p2tObj)) {
      p2t.set(pid, tid);
    }
    trees.forEach((t) => {
      (t.allPaperIds || []).forEach((pid) => {
        if (!p2t.has(pid)) p2t.set(pid, t.id);
      });
    });

    state.papersMap = pMap;
    state.paperToTreeMap = p2t;
    state.mergedAliasMap = p2t;
    state.cards = trees;

    // Lossless idempotent v21 state projection:
    // 1. NEVER delete paperItems[APO_xxx] or userState.items[APO_xxx]!
    // 2. New tree vote starts at 0 (never overwrites or swallows conflicting +1/-1 paper votes);
    // 3. Project legacy inPool & notes onto treeItems[treeId] if treeItems[treeId] was not yet touched,
    //    and record any conflicting paper votes/notes in conflictHistory[treeId].
    if (!state.userState.paperItems) state.userState.paperItems = {};
    if (!state.userState.treeItems) state.userState.treeItems = {};
    if (!state.userState.conflictHistory) state.userState.conflictHistory = {};

    for (const [k, v] of Object.entries(state.userState.items || {})) {
      const normK = toApoId(k);
      if (normK.startsWith('APO_') && !state.userState.paperItems[normK]) {
        state.userState.paperItems[normK] = normalizeSingleItemCRDT(v, true);
      }
    }

    let changed = pendingLegacyPersist;
    for (const t of trees) {
      const memberStates = (t.allPaperIds || [])
        .map((pid) => ({ pid, st: state.userState.paperItems[pid] }))
        .filter((x) => Boolean(x.st));
      const perPaperConflicts = [];
      (t.allPaperIds || []).forEach((pid) => {
        const ch = state.userState.conflictHistory[pid];
        if (Array.isArray(ch)) {
          ch.forEach((snap) => perPaperConflicts.push({ paperId: pid, ...snap }));
        }
      });
      const existingTreeSt = state.userState.treeItems[t.id];
      if (memberStates.length === 0 && perPaperConflicts.length === 0 && !existingTreeSt) continue;

      // Pure join-semilattice projection:
      // - treeOwnInPool + poolUpdatedAt store ONLY explicit tree-level pool actions (never mutated by paper projection!)
      // - effective tree inPool is a pure function of (treeOwnEntry, maxActivePaperPoolTs, treeVoteVal)
      const pooledPaperEntries = memberStates.filter((x) => Boolean(x.st.inPool));
      const pooledPaperIds = Array.from(new Set(pooledPaperEntries.map((x) => x.pid)));
      const anyPool = pooledPaperIds.length > 0;
      const maxActivePaperPoolTs = pooledPaperEntries.length > 0
        ? Math.max(...pooledPaperEntries.map((x) => Math.max(0, getEffectivePoolEntry(x.st).ts)))
        : -1;

      const noteByPair = new Map();
      const pushNoteObj = (pid, srcObj) => {
        const segMap = extractNoteSegTs(srcObj);
        const voteVal = getNormVote(srcObj);
        for (const [cleanN, segTs] of Object.entries(segMap)) {
          if (!cleanN) continue;
          const key = `${pid}::${cleanN}`;
          const prevEntry = noteByPair.get(key);
          if (prevEntry) {
            prevEntry.ts = Math.max(prevEntry.ts, Number(segTs));
          } else {
            noteByPair.set(key, { pid, note: cleanN, vote: voteVal, ts: Number(segTs) });
          }
        }
      };
      memberStates.forEach((x) => pushNoteObj(x.pid, x.st));
      perPaperConflicts.forEach((c) => pushNoteObj(c.paperId, c));
      const notes = Array.from(noteByPair.values());

      const distinctVotes = new Set([
        ...memberStates.map((x) => x.st.vote || 0).filter((v) => v !== 0),
        ...perPaperConflicts.map((c) => c.vote || 0).filter((v) => v !== 0)
      ]);

      if (distinctVotes.size > 1 || notes.length > 1 || perPaperConflicts.length > 0) {
        const historyEntries = [];
        perPaperConflicts.forEach((c) => {
          historyEntries.push({
            ...c,
            paperId: c.paperId,
            vote: getNormVote(c),
            inPool: Boolean(c.inPool),
            note: String(c.note || '').trim(),
            updatedAt: Number(c.updatedAt || 0)
          });
        });
        memberStates.forEach((x) => {
          historyEntries.push({
            ...x.st,
            paperId: x.pid,
            vote: getNormVote(x.st),
            inPool: Boolean(x.st.inPool),
            note: String(x.st.note || '').trim(),
            updatedAt: Number(x.st.updatedAt || 0)
          });
        });
        appendConflictSnapshots(t.id, historyEntries);
        changed = true;
      }

      const maxMemberTs = Math.max(
        0,
        ...memberStates.map((x) => Number(x.st.updatedAt || 0)),
        ...perPaperConflicts.map((c) => Number(c.updatedAt || 0))
      );
      const anyRead = memberStates.some((x) => Boolean(x.st.read));
      const isMultiPaperTree = (t.allPaperIds || []).length > 1;
      const formatProjectedNote = (n) => isMultiPaperTree
        ? `[#${n.pid.slice(4, 8)}] ${n.note}`
        : n.note;
      const noteKeysAll = notes.map((n) => `${n.pid}::${n.note}`).sort();
      if (!existingTreeSt) {
        if (anyRead || anyPool || notes.length > 0) {
          const projSegTs = {};
          for (const n of notes) {
            const formatted = formatProjectedNote(n);
            projSegTs[formatted] = Math.max(projSegTs[formatted] ?? -Infinity, n.ts);
          }
          const canonProj = buildCanonicalNoteFromSegTs(projSegTs);
          state.userState.treeItems[t.id] = {
            read: anyRead,
            inPool: anyPool,
            poolImplicit: true,
            poolUpdatedAt: -1,
            vote: 0,
            voteImplicit: true,
            voteUpdatedAt: -1,
            noteUpdatedAt: canonProj.maxNoteTs,
            taboo: false,
            note: canonProj.note,
            noteSegTs: canonProj.noteSegTs,
            foldedBranchIds: [],
            projectedPaperPoolIds: pooledPaperIds.slice().sort(),
            projectedPaperNoteKeys: noteKeysAll,
            updatedAt: maxMemberTs
          };
          if (anyPool) state.checkedPoolIds.add(t.id);
          changed = true;
        }
      } else {
        let treePatched = false;
        const nextTreeRead = Boolean(existingTreeSt.read || anyRead);
        if (Boolean(existingTreeSt.read) !== nextTreeRead) {
          existingTreeSt.read = nextTreeRead;
          treePatched = true;
        }
        const ownEntry = getEffectivePoolEntry(existingTreeSt);
        const treeVoteVal = getNormVote(existingTreeSt);
        const treeDismissTs = (treeVoteVal === -1 && getVoteTs(existingTreeSt) >= 0)
          ? getVoteTs(existingTreeSt)
          : -1;
        const candPoolTs = Math.max(ownEntry.ts, maxActivePaperPoolTs);
        let candPoolVal = false;
        if (ownEntry.ts < 0 && maxActivePaperPoolTs < 0) {
          candPoolVal = false;
        } else if (maxActivePaperPoolTs > ownEntry.ts) {
          candPoolVal = true;
        } else if (maxActivePaperPoolTs === ownEntry.ts) {
          candPoolVal = Boolean(ownEntry.val || maxActivePaperPoolTs >= 0);
        } else {
          candPoolVal = Boolean(ownEntry.val);
        }
        const resolvedTreeInPool = candPoolVal && (
          treeDismissTs < 0 ||
          candPoolTs > treeDismissTs ||
          (ownEntry.ts === treeDismissTs && Boolean(ownEntry.val))
        );
        const sortedPooledIds = pooledPaperIds.slice().sort();
        const prevProjIds = Array.isArray(existingTreeSt.projectedPaperPoolIds) ? existingTreeSt.projectedPaperPoolIds : [];
        if (Boolean(existingTreeSt.inPool) !== resolvedTreeInPool || prevProjIds.join(',') !== sortedPooledIds.join(',')) {
          existingTreeSt.inPool = resolvedTreeInPool;
          existingTreeSt.projectedPaperPoolIds = sortedPooledIds;
          if (ownEntry.ts >= 0) {
            existingTreeSt.treeOwnInPool = ownEntry.val;
            existingTreeSt.poolUpdatedAt = ownEntry.ts;
            delete existingTreeSt.poolImplicit;
          } else {
            delete existingTreeSt.treeOwnInPool;
            existingTreeSt.poolUpdatedAt = -1;
            existingTreeSt.poolImplicit = true;
          }
          if (resolvedTreeInPool) state.checkedPoolIds.add(t.id);
          else state.checkedPoolIds.delete(t.id);
          treePatched = true;
        }
        if (notes.length > 0) {
          const alreadyProjectedNotes = new Set([
            ...(Array.isArray(existingTreeSt.projectedPaperNoteKeys) ? existingTreeSt.projectedPaperNoteKeys : []),
            ...noteKeysAll
          ]);
          const mergedTreeSegTs = { ...extractNoteSegTs(existingTreeSt) };
          for (const n of notes) {
            const formatted = formatProjectedNote(n);
            mergedTreeSegTs[formatted] = Math.max(mergedTreeSegTs[formatted] ?? -Infinity, n.ts);
          }
          const treeDelMap = extractNoteDelSegTs(existingTreeSt);
          const treeClearedAt = getNoteClearedAt(existingTreeSt);
          const canonTreeNote = buildCanonicalNoteFromSegTs(mergedTreeSegTs, treeDelMap, treeClearedAt);
          const nextProjNoteKeys = Array.from(alreadyProjectedNotes).sort();
          const prevProjNoteKeys = Array.isArray(existingTreeSt.projectedPaperNoteKeys) ? existingTreeSt.projectedPaperNoteKeys : [];
          if (
            canonTreeNote.note !== String(existingTreeSt.note || '').trim() ||
            canonicalJson(canonTreeNote.noteSegTs) !== canonicalJson(existingTreeSt.noteSegTs || {}) ||
            prevProjNoteKeys.join(',') !== nextProjNoteKeys.join(',')
          ) {
            existingTreeSt.projectedPaperNoteKeys = nextProjNoteKeys;
            existingTreeSt.note = canonTreeNote.note;
            existingTreeSt.noteSegTs = canonTreeNote.noteSegTs;
            existingTreeSt.noteDelSegTs = treeDelMap;
            existingTreeSt.noteClearedAt = treeClearedAt;
            existingTreeSt.noteUpdatedAt = Math.max(getNoteTs(existingTreeSt), canonTreeNote.maxNoteTs);
            treePatched = true;
          }
        }
        if (treePatched) {
          existingTreeSt.updatedAt = Math.max(Number(existingTreeSt.updatedAt || 0), maxMemberTs);
          state.userState.treeItems[t.id] = normalizeSingleItemCRDT(existingTreeSt, false);
          changed = true;
        }
      }
    }
    if (changed && !options.skipSave) {
      if (saveUserState({ insideHydrate: true })) {
        pendingLegacyPersist = false;
      }
    }
  }

  // Decayed Split-Tag UCB1 + Multi-Axis Sliding-Window MMR Cooldown (v15)
  function recordBehavior(card, rewardDelta, countImpression = false) {
    if (!card || !Array.isArray(card.tags) || card.tags.length === 0) return;
    if (!state.userState.ucbStats) state.userState.ucbStats = {};
    if (!state.userState.boostedCardIds) state.userState.boostedCardIds = {};

    const nowBehaviorTs = Date.now();
    if (!state.userState.ucbDeltaTs) state.userState.ucbDeltaTs = {};
    if (!state.userState.ucbDeltas) state.userState.ucbDeltas = {};
    const rawSrcMap = state.userState.ucbRawSources || {};
    const share = 1 / card.tags.length;
    card.tags.forEach((tag) => {
      const cur = state.userState.ucbStats[tag] || { impressions: 0, rewards: 0 };
      if (countImpression) {
        cur.impressions = Number((cur.impressions * 0.988 + share).toFixed(4));
        cur.rewards = Number((cur.rewards * 0.988).toFixed(4));
      }
      if (rewardDelta !== 0) {
        cur.rewards = Math.max(0, Number((cur.rewards + rewardDelta * share).toFixed(4)));
      }
      state.userState.ucbStats[tag] = cur;
      let rawImp = 0;
      let rawRew = 0;
      for (const [rt, st] of Object.entries(rawSrcMap)) {
        if (LEGACY_TAG_MAP[rt] === tag && st) {
          rawImp += Number(st.impressions || 0);
          rawRew += Number(st.rewards || 0);
        }
      }
      state.userState.ucbDeltas[tag] = {
        impressions: Number((cur.impressions - rawImp).toFixed(4)),
        rewards: Number((cur.rewards - rawRew).toFixed(4)),
        ts: nowBehaviorTs
      };
      state.userState.ucbDeltaTs[tag] = nowBehaviorTs;
    });
    state.userState.ucbSnapshotAt = nowBehaviorTs;

    // Mild neighbor affinity (capped at 0.18 so it never overrides semantic/outcome cooldowns)
    if (rewardDelta >= 1.0 && Array.isArray(card.similarIds)) {
      card.similarIds.forEach((neighborId, rank) => {
        const prevBoost = Number(state.userState.boostedCardIds[neighborId] || 0);
        const add = Number((0.06 - rank * 0.01).toFixed(3));
        if (add > 0) {
          state.userState.boostedCardIds[neighborId] = Math.min(0.18, Number((prevBoost + add).toFixed(3)));
        }
      });
    } else if (rewardDelta < 0) {
      state.userState.boostedCardIds[card.id] = 0;
    }
    saveUserState();
  }

  function flushDwellBehavior(card) {
    if (!card || !state.cardShownAt) return;
    if (state.seenExposureIds.has(card.id)) return;
    state.seenExposureIds.add(card.id);
    const dwellMs = Date.now() - state.cardShownAt;
    if (dwellMs < 1200) {
      recordBehavior(card, 0, true);
    } else if (dwellMs >= 3500) {
      recordBehavior(card, 0.45, true);
    } else {
      recordBehavior(card, 0.12, true);
    }
  }

  function applyClusterDismissPenalty(card) {
    if (!card) return;
    if (!state.userState.boostedCardIds) state.userState.boostedCardIds = {};
    // Fine-grained claim/neighbor demotion ONLY — never penalizes the 8 broad domain tags!
    state.userState.boostedCardIds[card.id] = -0.22;
    if (Array.isArray(card.similarIds)) {
      card.similarIds.slice(0, 5).forEach((neighborId, rank) => {
        const prev = Number(state.userState.boostedCardIds[neighborId] || 0);
        const step = Number((0.07 - rank * 0.01).toFixed(3));
        state.userState.boostedCardIds[neighborId] = Math.max(-0.16, Number((prev - step).toFixed(3)));
      });
    }
    saveUserState();
  }

  function computeUcbCardScore(card, totalImpressions) {
    const jitter = hashCardSeed(card.id, state.sessionSeed);
    const boosts = state.userState.boostedCardIds || {};
    const knnBoost = Math.max(-0.22, Math.min(0.18, Number(boosts[card.id] || 0)));
    const citedPrior = Math.min(0.16, Math.log10(Number(card.citedCount || 0) + 10) * 0.045);
    if (totalImpressions <= 0) {
      return citedPrior + knnBoost + jitter * 0.42;
    }
    const stats = state.userState.ucbStats || {};
    const tags = card.tags || [];
    let ucbSum = 0;
    if (tags.length > 0) {
      for (const t of tags) {
        const s = stats[t] || { impressions: 0, rewards: 0 };
        const n = Math.max(s.impressions, 0);
        const avgReward = n > 0 ? s.rewards / n : 0.45;
        const exploreTerm = 1.15 * Math.sqrt(Math.log(totalImpressions + 2) / (n + 1));
        ucbSum += avgReward + exploreTerm;
      }
      ucbSum /= tags.length;
    }
    return ucbSum + knnBoost + citedPrior * 0.5 + jitter * 0.09;
  }

  function buildBidirectionalSimMap(cardsList) {
    const simMap = new Map();
    const ensure = (id) => {
      let s = simMap.get(id);
      if (!s) {
        s = new Set();
        simMap.set(id, s);
      }
      return s;
    };
    for (const c of cardsList) {
      if (!c || !c.id) continue;
      const uSet = ensure(c.id);
      if (Array.isArray(c.similarIds)) {
        for (const nb of c.similarIds.slice(0, 5)) {
          if (nb && nb !== c.id) {
            uSet.add(nb);
            ensure(nb).add(c.id);
          }
        }
      }
    }
    return simMap;
  }

  function diversifyOrderedCards(cardsList) {
    if (cardsList.length <= 2) return cardsList.slice();
    const simMap = buildBidirectionalSimMap(state.cards.length ? state.cards : cardsList);
    const getO0 = (c) => (Array.isArray(c.o) && c.o[0]) || '';
    const getA0 = (c) => (Array.isArray(c.a) && c.a[0]) || '';
    const getT0 = (c) => (Array.isArray(c.tags) && c.tags[0]) || '';
    const getH0 = (c) => c.h || '';

    // 1. Deduplicate identical claimKey (k) within the primary unread pass
    const seenClaims = new Set();
    const pool = [];
    const deferredDupClaims = [];
    for (const c of cardsList) {
      const ck = String(c.k || '').trim();
      if (ck && seenClaims.has(ck)) {
        deferredDupClaims.push(c);
      } else {
        if (ck) seenClaims.add(ck);
        pool.push(c);
      }
    }

    const result = [];
    while (pool.length > 0) {
      const scanLim = Math.min(pool.length, 72);
      const win6 = result.slice(-6);
      const win5 = result.slice(-5);
      const win4 = result.slice(-4);
      const win3 = result.slice(-3);
      const win2 = result.slice(-2);
      const prevCard = result.length > 0 ? result[result.length - 1] : null;
      const prevO = prevCard ? getO0(prevCard) : '';
      const prevH = prevCard ? getH0(prevCard) : '';

      const tiers = [[], [], [], []];
      for (let idx = 0; idx < scanLim; idx += 1) {
        const cand = pool[idx];
        const candSim = simMap.get(cand.id);
        const o0 = getO0(cand);
        const a0 = getA0(cand);
        const t0 = getT0(cand);
        const h0 = getH0(cand);

        const inSimWin6 = Boolean(candSim && win6.some((r) => candSim.has(r.id)));
        const inSimWin5 = Boolean(candSim && win5.some((r) => candSim.has(r.id)));
        const samePrevO = Boolean(o0 && o0 === prevO);
        const oCountWin4 = o0 ? win4.filter((r) => getO0(r) === o0).length : 0;
        const inActWin6 = Boolean(a0 && win5.some((r) => getA0(r) === a0));
        const inActWin3 = Boolean(a0 && win2.some((r) => getA0(r) === a0));
        const tagStreak2 = Boolean(t0 && win2.length === 2 && win2.every((r) => getT0(r) === t0));
        const hookStreak2 = Boolean(h0 && win2.length === 2 && win2.every((r) => getH0(r) === h0));

        let bonus = -idx * 0.028;
        if (t0 && !win2.some((r) => getT0(r) === t0)) bonus += 0.12;
        if (o0 && !win3.some((r) => getO0(r) === o0)) bonus += 0.11;
        if (h0 && h0 !== prevH) bonus += 0.07;

        const entry = { idx, bonus };
        if (!inSimWin6 && !samePrevO && oCountWin4 < 2 && !inActWin6 && !tagStreak2 && !hookStreak2) {
          tiers[0].push(entry);
        } else if (!inSimWin6 && !samePrevO && oCountWin4 < 2 && !inActWin3 && !tagStreak2) {
          tiers[1].push(entry);
        } else if (!inSimWin5 && !samePrevO && oCountWin4 < 2) {
          tiers[2].push(entry);
        } else if (!inSimWin5) {
          tiers[3].push(entry);
        }
      }

      let pickIdx = 0;
      const activeBucket = tiers.find((b) => b.length > 0);
      if (activeBucket) {
        activeBucket.sort((x, y) => (y.bonus - x.bonus) || (x.idx - y.idx));
        pickIdx = activeBucket[0].idx;
      }
      result.push(pool.splice(pickIdx, 1)[0]);
    }

    return deferredDupClaims.length > 0 ? result.concat(deferredDupClaims) : result;
  }

  function syncTopLaneButtons() {
    document.querySelectorAll('.tier-pill').forEach((btn) => {
      const isMatch = btn.dataset.tier === state.feedTier;
      btn.classList.toggle('active', isMatch);
      btn.setAttribute('aria-selected', String(isMatch));
    });
    const filterBtn = $('btn-feed-filter');
    const clearPackBtn = $('btn-clear-pack');
    const groupEl = filterBtn ? filterBtn.closest('.filter-pill-group') : null;
    const activePack = state.feedPackId ? QUICK_PACKS.find((p) => p.id === state.feedPackId) : null;
    const hasRoi = state.feedRoiSet.size > 0;
    if (filterBtn) {
      const hasExtra = Boolean(activePack) || hasRoi || state.feedLikedOnly || state.feedTier === '全部' || state.feedPopSet.size > 0 || state.feedTagSet.size > 0;
      filterBtn.classList.toggle('has-filter', hasExtra);
      if (activePack) {
        filterBtn.textContent = activePack.short;
        filterBtn.setAttribute('aria-label', `当前速查包：${activePack.label}（点击打开筛选面板）`);
      } else if (hasRoi) {
        const firstRoi = ROI_FILTER_LABELS[Array.from(state.feedRoiSet)[0]] || '高性价比';
        filterBtn.textContent = state.feedRoiSet.size > 1 ? `${firstRoi}+${state.feedRoiSet.size - 1}` : firstRoi;
        filterBtn.setAttribute('aria-label', '当前已启用高性价比四维筛选（点击打开筛选面板）');
      } else if (state.feedLikedOnly) {
        filterBtn.textContent = '只看赞过';
        filterBtn.setAttribute('aria-label', '当前筛选：只看赞过（点击打开筛选面板）');
      } else {
        filterBtn.textContent = hasExtra ? '筛选 · 已启用' : '筛选';
        filterBtn.setAttribute('aria-label', '打开多维客观筛选面板');
      }
    }
    const hasQuickClear = Boolean(activePack) || hasRoi;
    if (groupEl) {
      groupEl.classList.toggle('has-pack', hasQuickClear);
    }
    if (clearPackBtn) {
      clearPackBtn.classList.toggle('hidden', !hasQuickClear);
    }
  }

  function updateDlcMenuLabel() {
    const btn = $('btn-menu-dlc');
    if (btn) {
      btn.textContent = `📦 扩展卡包 DLC (${state.enabledDlcs.size}/2)`;
    }
  }

  function composeActiveBundle(options = {}) {
    const base = state.baseTreesBundle || { trees: [], papers: {}, paperToTreeMap: {} };
    const mergedTrees = Array.isArray(base.trees) ? base.trees.slice() : [];
    const mergedPapers = { ...(base.papers || {}) };
    const mergedP2t = { ...(base.paperToTreeMap || {}) };

    for (const dlcId of state.enabledDlcs) {
      const dBundle = state.loadedDlcBundles.get(dlcId);
      if (!dBundle) continue;
      if (Array.isArray(dBundle.trees)) {
        for (const t of dBundle.trees) mergedTrees.push(t);
      }
      if (dBundle.papers && typeof dBundle.papers === 'object') {
        Object.assign(mergedPapers, dBundle.papers);
      }
      if (dBundle.paperToTreeMap && typeof dBundle.paperToTreeMap === 'object') {
        Object.assign(mergedP2t, dBundle.paperToTreeMap);
      }
    }

    const combined = {
      ...base,
      trees: mergedTrees,
      papers: mergedPapers,
      paperToTreeMap: mergedP2t
    };
    state.rawTreesBundle = combined;
    hydrateTreesBundle(combined, options);
    updateDlcMenuLabel();
    return combined;
  }

  async function ensureDlcBundleLoaded(dlcId) {
    const spec = DLC_CATALOG[dlcId];
    if (!spec) return null;
    if (state.loadedDlcBundles.has(dlcId)) return state.loadedDlcBundles.get(dlcId);
    const resp = await fetch(spec.url, { cache: 'no-cache' });
    if (!resp.ok) throw new Error(`DLC HTTP ${resp.status}`);
    const data = await resp.json();
    state.loadedDlcBundles.set(dlcId, data);
    return data;
  }

  async function toggleDlcPack(dlcId, forceState = null) {
    const spec = DLC_CATALOG[dlcId];
    if (!spec) return false;
    const willEnable = typeof forceState === 'boolean' ? forceState : !state.enabledDlcs.has(dlcId);
    const keepId = currentCard()?.id || null;
    if (willEnable) {
      try {
        const dBundle = await ensureDlcBundleLoaded(dlcId);
        state.enabledDlcs.add(dlcId);
        saveDlcPrefs(state.enabledDlcs);
        composeActiveBundle();
        rebuildQueue(keepId);
        renderCurrentCard(true);
        renderFeedFilterPanel();
        if ($('pool-sheet')?.classList.contains('open')) renderPoolSheet();
        const cnt = Array.isArray(dBundle?.trees) ? dBundle.trees.length : 0;
        showToast(`已挂载 ${spec.label}（+${cnt} 棵命题树）`);
        return true;
      } catch {
        showToast(`${spec.label} 拉取失败，请检查网络连接`);
        return false;
      }
    } else {
      state.enabledDlcs.delete(dlcId);
      saveDlcPrefs(state.enabledDlcs);
      state.foilTrail = [];
      composeActiveBundle();
      const stillExists = keepId && state.cards.some((c) => c.id === keepId);
      rebuildQueue(stillExists ? keepId : null);
      renderCurrentCard(true);
      renderFeedFilterPanel();
      if ($('pool-sheet')?.classList.contains('open')) renderPoolSheet();
      showToast(`已卸载 ${spec.label}（本地收藏与批注仍无损保留）`);
      return true;
    }
  }

  function renderFeedFilterPanel() {
    const panel = $('feed-filter-panel');
    if (!panel) return;

    document.querySelectorAll('#ff-roi-chips .ff-roi-chip').forEach((btn) => {
      const key = btn.dataset.roi;
      const singleSet = new Set([key]);
      const matchCnt = state.cards.filter((c) => getItemState(c.id).vote !== -1 && treeMatchesRoiSet(c, singleSet).hit).length;
      const baseTitle = ROI_FILTER_LABELS[key] || key;
      const icon = key === 'zeroCost'
        ? '💸 '
        : (key === 'quick5m'
          ? '⏱ '
          : (key === 'oneOff'
            ? '⚡ '
            : (key === 'nullDebunk' ? '🛡 ' : '🏛 ')));
      btn.textContent = `${icon}${baseTitle} (${matchCnt})`;
      const isAct = state.feedRoiSet.has(key);
      btn.classList.toggle('active', isAct);
      btn.setAttribute('aria-pressed', String(isAct));
    });

    document.querySelectorAll('#ff-dlc-chips .ff-dlc-chip').forEach((btn) => {
      const dlcId = btn.dataset.dlc;
      const spec = DLC_CATALOG[dlcId];
      if (!spec) return;
      const isOn = state.enabledDlcs.has(dlcId);
      const loaded = state.loadedDlcBundles.get(dlcId);
      const cntTxt = loaded && Array.isArray(loaded.trees) ? ` (${loaded.trees.length})` : '';
      btn.textContent = `${spec.label}${cntTxt}${isOn ? ' · 已挂载' : ''}`;
      btn.classList.toggle('active', isOn);
      btn.setAttribute('aria-pressed', String(isOn));
    });

    const packWrap = $('ff-pack-chips');
    if (packWrap) {
      packWrap.innerHTML = '';
      QUICK_PACKS.forEach((pk) => {
        const totalCnt = state.cards.filter((c) => pk.match(c)).length;
        const b = document.createElement('button');
        b.type = 'button';
        b.className = `ff-chip${state.feedPackId === pk.id ? ' active' : ''}`;
        b.dataset.packId = pk.id;
        b.textContent = `${pk.label} (${totalCnt})`;
        b.addEventListener('click', () => {
          const nextPack = state.feedPackId === pk.id ? null : pk.id;
          state.feedPackId = nextPack;
          state.foilTrail = [];
          // If selecting a pack yields 0 in current lane, auto-widen lane to 全部 so user never hits an empty dead-end
          if (nextPack) {
            const inLane = state.cards.some((c) => {
              const cLane = normalizeLane(c.lane || c.tier);
              return (state.feedTier === '全部' || cLane === state.feedTier) && pk.match(c);
            });
            if (!inLane) state.feedTier = '全部';
          }
          rebuildQueue(nextPack ? null : (currentCard()?.id || null));
          renderCurrentCard(true);
          renderFeedFilterPanel();
        });
        packWrap.appendChild(b);
      });
    }

    document.querySelectorAll('#ff-lane-chips .ff-chip[data-ff-lane]').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.ffLane === state.feedTier);
    });

    const likedChip = $('btn-ff-liked-only');
    if (likedChip) {
      const likedCount = state.cards.filter((c) => getItemState(c.id).vote === 1).length;
      likedChip.textContent = `👍 只看赞过 (${likedCount})`;
      likedChip.classList.toggle('active', Boolean(state.feedLikedOnly));
      likedChip.setAttribute('aria-pressed', String(Boolean(state.feedLikedOnly)));
    }

    const popWrap = $('ff-pop-chips');
    if (popWrap) {
      popWrap.innerHTML = '';
      POP_CATEGORIES.forEach((pop) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = `ff-chip${state.feedPopSet.has(pop) ? ' active' : ''}`;
        b.textContent = pop;
        b.addEventListener('click', () => {
          if (state.feedPopSet.has(pop)) state.feedPopSet.delete(pop);
          else state.feedPopSet.add(pop);
          state.foilTrail = [];
          rebuildQueue(null);
          renderCurrentCard(true);
          renderFeedFilterPanel();
        });
        popWrap.appendChild(b);
      });
    }

    const tagWrap = $('ff-tag-chips');
    if (tagWrap) {
      tagWrap.innerHTML = '';
      ALLOWED_TAGS.forEach((tag) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = `ff-chip${state.feedTagSet.has(tag) ? ' active' : ''}`;
        b.textContent = tag;
        b.addEventListener('click', () => {
          if (state.feedTagSet.has(tag)) state.feedTagSet.delete(tag);
          else state.feedTagSet.add(tag);
          state.foilTrail = [];
          rebuildQueue(null);
          renderCurrentCard(true);
          renderFeedFilterPanel();
        });
        tagWrap.appendChild(b);
      });
    }

    const cntEl = $('ff-match-count');
    if (cntEl) {
      cntEl.textContent = `当前筛选匹配 ${state.queue.length} / ${state.cards.length} 棵命题树`;
    }
    syncTopLaneButtons();
  }

  function rebuildQueue(preserveCurrentId = null) {
    const filtered = state.cards.filter((c) => {
      const itemSt = getItemState(c.id);
      if (itemSt.vote === -1) return false;
      if (state.feedLikedOnly && itemSt.vote !== 1) return false;
      const cLane = normalizeLane(c.lane || c.tier);
      if (state.feedTier !== '全部' && cLane !== state.feedTier) return false;
      if (state.feedPopSet.size > 0) {
        const pops = Array.isArray(c.popCategories) && c.popCategories.length > 0 ? c.popCategories : [c.popCategory || '常规成人'];
        if (!pops.some((p) => state.feedPopSet.has(p))) return false;
      }
      if (state.feedTagSet.size > 0) {
        const hit = (c.tags || []).some((t) => state.feedTagSet.has(t));
        if (!hit) return false;
      }
      if (state.feedPackId && !matchesQuickPack(c, state.feedPackId)) return false;
      if (state.feedRoiSet.size > 0 && !treeMatchesRoiSet(c, state.feedRoiSet).hit) return false;
      return true;
    });

    const unread = [];
    const read = [];
    for (const c of filtered) {
      const st = getItemState(c.id);
      if (st.read) read.push(c);
      else unread.push(c);
    }

    const stats = state.userState.ucbStats || {};
    const totalImp = Object.values(stats).reduce((acc, s) => acc + Number(s.impressions || 0), 0);
    let orderedUnread = unread;
    if (unread.length > 1) {
      orderedUnread = unread
        .map((c, idx) => ({ card: c, idx, score: computeUcbCardScore(c, totalImp) }))
        .sort((a, b) => (b.score - a.score) || (a.idx - b.idx))
        .map((x) => x.card);
      orderedUnread = diversifyOrderedCards(orderedUnread);
    }

    const orderedRead = read.length > 2 ? diversifyOrderedCards(read) : read;
    state.queue = orderedUnread.concat(orderedRead);
    syncTopLaneButtons();

    if (preserveCurrentId) {
      const canonId = resolveCanonicalCardId(preserveCurrentId);
      const idx = state.queue.findIndex((c) => c.id === canonId);
      state.currentIndex = idx >= 0 ? idx : 0;
    } else {
      state.currentIndex = 0;
    }
  }

  function currentCard() {
    if (state.foilTrail.length > 0) {
      const topId = state.foilTrail[state.foilTrail.length - 1];
      const found = state.cards.find((c) => c.id === topId);
      if (found) return found;
      state.foilTrail.pop();
    }
    return state.queue[state.currentIndex] || null;
  }

  function openFoilCard(rawTargetId) {
    const canonId = resolveCanonicalCardId(rawTargetId);
    const target = state.cards.find((c) => c.id === canonId);
    if (!target) {
      showToast(`未找到关联卡片 #${rawTargetId}`);
      return false;
    }
    flushDwellBehavior(currentCard());
    clearTimeout(state.exposureTimer);
    clearTimeout(state.switchTimer);

    const streamAnchorId = state.queue[state.currentIndex]?.id || '';
    if (state.foilTrail.length >= 2 && state.foilTrail[state.foilTrail.length - 2] === canonId) {
      state.foilTrail.pop();
    } else if (state.foilTrail.length === 1 && streamAnchorId === canonId) {
      state.foilTrail.pop();
    } else if (state.foilTrail[state.foilTrail.length - 1] !== canonId) {
      state.foilTrail.push(canonId);
    }
    closeAbstractDrawer();
    renderCurrentCard(true);
    return true;
  }

  function jumpToCardById(cardId, preferredTreeId = null) {
    let rawInput = String(cardId || '').trim();
    let explicitTree = preferredTreeId ? String(preferredTreeId).trim() : '';
    if (rawInput.includes('card=')) {
      const qIdx = rawInput.indexOf('?');
      const sp = new URLSearchParams(qIdx >= 0 ? rawInput.slice(qIdx + 1) : rawInput);
      rawInput = sp.get('card') || rawInput;
      if (!explicitTree && sp.get('tree')) explicitTree = sp.get('tree');
    }
    const rawClean = toApoId(rawInput.replace(/^#/, ''));
    let target = null;
    if (explicitTree) {
      const prefT = state.cards.find((c) => c.id === explicitTree);
      if (prefT && (prefT.id === rawClean || (prefT.allPaperIds || []).includes(rawClean))) {
        target = prefT;
      }
    }
    if (!target) {
      const canonId = resolveCanonicalCardId(rawClean);
      target = state.cards.find((c) => c.id === canonId) || null;
    }
    if (!target) {
      showToast(`未在当前题库找到卡片 #${cardId}`);
      return false;
    }

    // If caller jumped via a specific constituent paper APO_xxx, preserve exact paper identity AND pre-select branch!
    if (rawClean.startsWith('APO_') && (target.allPaperIds || []).includes(rawClean)) {
      state.selectedPaperByTree.set(target.id, rawClean);
      const bIdx = Array.isArray(target.branches)
        ? target.branches.findIndex((b) => Array.isArray(b.paperIds) && b.paperIds.includes(rawClean))
        : -1;
      state.selectedBranchByTree.set(target.id, bIdx >= 0 ? bIdx : -1);
    } else {
      state.selectedPaperByTree.delete(target.id);
    }

    const targetSt = getItemState(target.id);
    const ffPanel = $('feed-filter-panel');
    if (ffPanel) ffPanel.classList.add('hidden');
    closePoolSheet();
    closeAbstractDrawer();

    if (targetSt.vote === -1) {
      state.foilTrail = [target.id];
      renderCurrentCard(true);
      showToast('正在查看已折叠卡片（点「👎 已折叠」可恢复回主流）');
      return true;
    }

    state.foilTrail = [];
    const targetLane = normalizeLane(target.lane || target.tier);
    if (state.feedTier !== '全部' && state.feedTier !== targetLane) {
      state.feedTier = targetLane;
    }
    if (state.feedLikedOnly && targetSt.vote !== 1) {
      state.feedLikedOnly = false;
    }
    if (state.feedRoiSet.size > 0 && !treeMatchesRoiSet(target, state.feedRoiSet).hit) {
      state.feedRoiSet.clear();
    }
    if (state.feedPopSet.size > 0) {
      const pops = Array.isArray(target.popCategories) && target.popCategories.length > 0 ? target.popCategories : [target.popCategory || '常规成人'];
      if (!pops.some((p) => state.feedPopSet.has(p))) state.feedPopSet.clear();
    }
    if (state.feedTagSet.size > 0 && !(target.tags || []).some((t) => state.feedTagSet.has(t))) {
      state.feedTagSet.clear();
    }
    if (state.feedPackId && !matchesQuickPack(target, state.feedPackId)) {
      state.feedPackId = null;
    }
    rebuildQueue(target.id);
    renderCurrentCard(true);
    showToast(`已跳转至命题树 #${target.id}`);
    return true;
  }

  function updatePoolCountBadge() {
    const poolCount = state.cards.filter((c) => getItemState(c.id).inPool).length;
    $('pool-count').textContent = String(poolCount);
  }

  function getActivePaperForTree(tree) {
    if (!tree) return null;
    const selIdx = state.selectedBranchByTree.has(tree.id) ? state.selectedBranchByTree.get(tree.id) : -1;
    const branches = Array.isArray(tree.branches) ? tree.branches : [];
    const pinnedPid = state.selectedPaperByTree.get(tree.id);
    if (pinnedPid && (tree.allPaperIds || []).includes(pinnedPid) && state.papersMap.has(pinnedPid)) {
      if (selIdx >= 0 && selIdx < branches.length) {
        if ((branches[selIdx].paperIds || []).includes(pinnedPid)) {
          return state.papersMap.get(pinnedPid);
        }
      } else {
        return state.papersMap.get(pinnedPid);
      }
    }
    if (selIdx >= 0 && selIdx < branches.length) {
      const bPid = (branches[selIdx].paperIds || [])[0];
      if (bPid && state.papersMap.has(bPid)) return state.papersMap.get(bPid);
    }
    if (tree.primaryPaperId && state.papersMap.has(tree.primaryPaperId)) {
      return state.papersMap.get(tree.primaryPaperId);
    }
    const firstPid = (tree.allPaperIds || [])[0];
    return (firstPid && state.papersMap.get(firstPid)) || null;
  }

  function renderCurrentCard(animateFlash = false) {
    const card = currentCard();
    const stage = $('card-stage');
    const feedView = $('feed-view');
    clearTimeout(state.exposureTimer);

    const paint = () => {
      updatePoolCountBadge();
      if (!card) {
        if (feedView) feedView.classList.remove('is-explore-card');
        const tierBadgeEl = $('card-tier-badge');
        if (tierBadgeEl) {
          tierBadgeEl.textContent = '空';
          tierBadgeEl.className = 'badge badge-robust';
        }
        const dBadge = $('card-design-badge');
        if (dBadge) dBadge.textContent = '无匹配';
        $('card-sample-badge').textContent = '当前筛选下暂无命题树';
        const sFlag = $('card-status-flag');
        if (sFlag) {
          sFlag.className = 'status-flag';
          sFlag.textContent = '—';
        }
        $('card-headline').textContent = '当前筛选条件无匹配命题，请点击顶栏「筛选」重置条件';
        const expBar = $('explore-warning-bar');
        if (expBar) expBar.classList.add('hidden');
        const sumRowEl = $('slot-row-1');
        if (sumRowEl) sumRowEl.classList.remove('is-branch-preview');
        const backRootEl = $('btn-back-to-root');
        if (backRootEl) backRootEl.classList.add('hidden');
        const hitPillEl = $('card-filter-hit');
        if (hitPillEl) {
          hitPillEl.textContent = '';
          hitPillEl.classList.add('hidden');
        }
        $('slot-label-1').textContent = '主干短摘要';
        $('slot-val-1').textContent = '—';
        const fundEl = $('card-funding-badge');
        if (fundEl) {
          fundEl.className = 'funding-stamp';
          fundEl.textContent = '—';
        }
        $('card-tags').innerHTML = '';
        $('card-citation').textContent = '';
        const treeTitleEmpty = $('tree-zone-title');
        if (treeTitleEmpty) treeTitleEmpty.textContent = '🌿 同族条件分支';
        const bList = $('tree-branch-list');
        if (bList) bList.innerHTML = '';
        const caveatBarEmpty = $('card-caveat-bar');
        if (caveatBarEmpty) caveatBarEmpty.textContent = '';
        const caveatEmpty = $('card-caveat');
        if (caveatEmpty) caveatEmpty.textContent = '';
        const foilBox = $('card-foil-box');
        if (foilBox) foilBox.classList.add('hidden');
        const notePrevEl = $('card-note-preview');
        if (notePrevEl) {
          notePrevEl.textContent = '当前无匹配命题';
          notePrevEl.classList.add('empty');
        }
        const vUp = $('btn-vote-up');
        if (vUp) {
          vUp.classList.remove('active');
          vUp.setAttribute('aria-pressed', 'false');
          vUp.textContent = '👍 赞';
        }
        const vDown = $('btn-vote-down');
        if (vDown) {
          vDown.classList.remove('active');
          vDown.setAttribute('aria-pressed', 'false');
          vDown.textContent = '👎 折叠';
        }
        const pBtn = $('btn-pool-toggle');
        if (pBtn) {
          pBtn.classList.remove('active');
          pBtn.textContent = '☆ 入池';
        }
        $('card-index-flag').textContent = '0/0';
        return;
      }

      const isFoilView = state.foilTrail.length > 0;
      const st = getItemState(card.id);
      if (!isFoilView) {
        state.laneCursors[state.feedTier] = card.id;
      }
      const cLane = normalizeLane(card.lane || card.tier);
      const isExplore = cLane === '前沿探索' || !card.root;
      if (feedView) {
        feedView.classList.toggle('is-explore-card', isExplore);
      }

      // Check ROI filter match & optionally auto-focus matched branch if root didn't match
      const roiMatch = treeMatchesRoiSet(card, state.feedRoiSet);
      if (!state.selectedBranchByTree.has(card.id)) {
        state.selectedBranchByTree.set(card.id, roiMatch.matchedBranchIdx >= 0 ? roiMatch.matchedBranchIdx : -1);
      }
      const branches = Array.isArray(card.branches) ? card.branches : [];
      let selIdx = state.selectedBranchByTree.get(card.id) ?? -1;
      if (selIdx >= branches.length) selIdx = -1;

      const tierBadge = $('card-tier-badge');
      if (card.isDlc) {
        const dlcSpec = DLC_CATALOG[card.dlcPack] || DLC_CATALOG.cn_rules;
        tierBadge.textContent = dlcSpec.badgeText;
        tierBadge.className = `badge ${dlcSpec.badgeClass}`;
      } else {
        tierBadge.textContent = cLane;
        tierBadge.className = `badge ${isExplore ? 'badge-explore' : 'badge-robust'}`;
      }

      const absNavBtn = $('btn-open-abstract');
      if (absNavBtn) {
        absNavBtn.textContent = card.isDlc ? '法条/出处' : '原摘要';
      }

      const designBadge = $('card-design-badge');
      if (designBadge) {
        if (card.isDlc) {
          designBadge.textContent = card.designBadge || `规程聚合·${Number(card.paperCount || 1)}条`;
        } else {
          const pCnt = Number(card.paperCount || 1);
          const sgCnt = Number(card.sampleGroupCount || pCnt);
          designBadge.textContent = pCnt > 1
            ? (sgCnt < pCnt ? `聚合 ${pCnt} 篇·${sgCnt}组样本` : `聚合 ${pCnt} 篇实证`)
            : (card.designBadge || '实证研究');
        }
      }

      $('card-sample-badge').textContent = card.costLabel || card.popCategory || '';
      $('card-index-flag').textContent = isFoilView
        ? '关联对照'
        : `${state.currentIndex + 1}/${state.queue.length}`;

      const prevBtn = $('btn-prev');
      const nextBtn = $('btn-next');
      if (prevBtn) {
        prevBtn.textContent = isFoilView ? '↩ 返回原卡' : '↑ 上一篇';
        prevBtn.classList.toggle('is-foil-back', isFoilView);
      }
      if (nextBtn) {
        nextBtn.textContent = isFoilView ? '↓ 原流下篇' : '↓ 下一篇';
      }

      const statusFlag = $('card-status-flag');
      statusFlag.className = 'status-flag';
      if (st.inPool) {
        statusFlag.textContent = '已入池';
        statusFlag.classList.add('in-pool');
      } else if (st.vote === 1) {
        statusFlag.textContent = '已赞';
        statusFlag.classList.add('is-liked');
      } else if (st.vote === -1) {
        statusFlag.textContent = '已折叠';
        statusFlag.classList.add('is-dismissed');
      } else if (st.read) {
        statusFlag.textContent = '已读';
      } else {
        statusFlag.textContent = '未读';
      }

      // Golden anchor headline (strictly locked at top: 88px)
      $('card-headline').textContent = card.headline || '';

      // Persistent crimson warning banner for Frontier Exploration trees (root === null)
      const expBar = $('explore-warning-bar');
      if (expBar) {
        if (isExplore) {
          expBar.textContent = '⚠️ 尚无大样本共识主干 · 以下为探索性实测分支（非日常行动建议）';
          expBar.classList.remove('hidden');
        } else {
          expBar.classList.add('hidden');
        }
      }

      // Upper Root Short Summary (or in-place selected branch preview — zero vertical height shift!)
      const sumRow = $('slot-row-1');
      const backRootBtn = $('btn-back-to-root');
      const hitPill = $('card-filter-hit');
      const fundStamp = $('card-funding-badge');

      if (hitPill) {
        const displayedMeta = (selIdx >= 0 && branches[selIdx])
          ? branches[selIdx].actionMeta
          : (card.root ? card.root.actionMeta : null);
        const activeNodeMatches = state.feedRoiSet.size > 0 && (
          displayedMeta
            ? nodeMatchesRoiSet(displayedMeta, card, state.feedRoiSet)
            : (selIdx < 0 && !card.root && roiMatch.hit && roiMatch.matchedBranchIdx < 0)
        );
        if (activeNodeMatches && roiMatch.hitLabels.length > 0) {
          hitPill.textContent = `✓ ${roiMatch.hitLabels.join('·')}`;
          hitPill.classList.remove('hidden');
        } else {
          hitPill.classList.add('hidden');
        }
      }

      const activePaper = getActivePaperForTree(card);
      if (selIdx >= 0 && branches[selIdx]) {
        const br = branches[selIdx];
        if (sumRow) sumRow.classList.add('is-branch-preview');
        $('slot-label-1').textContent = `分支实测 · ${br.axisTag}（${br.branchTier}）`;
        $('slot-val-1').textContent = br.detail || br.label || '—';
        if (backRootBtn) backRootBtn.classList.remove('hidden');
      } else {
        if (sumRow) sumRow.classList.remove('is-branch-preview');
        $('slot-label-1').textContent = isExplore ? '探索实测概览（尚无共识根）' : '主干短摘要';
        $('slot-val-1').textContent = card.root ? card.root.statement : (card.exploreSummary || '—');
        if (backRootBtn) backRootBtn.classList.add('hidden');
      }

      if (fundStamp) {
        const fObj = activePaper && activePaper.funding ? activePaper.funding : null;
        fundStamp.className = 'funding-stamp';
        if (selIdx < 0 && card.strictIndepRoot) {
          fundStamp.textContent = '🏛 公共科研经费主干';
          fundStamp.classList.add('is-indep');
        } else if (fObj) {
          fundStamp.textContent = fObj.badge || '公开库未录经费披露';
          if (fObj.independentStrict) fundStamp.classList.add('is-indep');
          else if (String(fObj.status || '').startsWith('commercial')) fundStamp.classList.add('is-comm');
        } else {
          fundStamp.textContent = '公开库未录经费披露';
        }
      }

      const tagsEl = $('card-tags');
      tagsEl.innerHTML = '';
      (card.tags || []).forEach((tag) => {
        const span = document.createElement('span');
        span.className = 'tag-pill';
        span.textContent = tag;
        tagsEl.appendChild(span);
      });

      const pCite = activePaper ? `${activePaper.journal || ''}` : '';
      $('card-citation').textContent = pCite;

      // Counter-evidence / cross-tree foil links (shown on tall viewports >= 760px; always inside abstract drawer)
      const foilBox = $('card-foil-box');
      if (foilBox) {
        const allowStageFoils = window.innerHeight >= 760;
        const foils = allowStageFoils && Array.isArray(card.foils) ? card.foils.slice(0, 1) : [];
        foilBox.innerHTML = '';
        if (foils.length > 0) {
          foils.forEach((f) => {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'foil-item-btn';
            const relSpan = document.createElement('span');
            relSpan.className = 'foil-rel-tag';
            relSpan.textContent = `⇄ ${f.rel || '跨树对照'}`;
            const capSpan = document.createElement('span');
            capSpan.className = 'foil-caption-text';
            capSpan.textContent = f.caption || '查看关联命题对照树';
            const arrSpan = document.createElement('span');
            arrSpan.className = 'foil-arrow';
            arrSpan.textContent = '对照 →';
            btn.appendChild(relSpan);
            btn.appendChild(capSpan);
            btn.appendChild(arrSpan);
            btn.addEventListener('click', (ev) => {
              ev.stopPropagation();
              openFoilCard(f.withId);
            });
            foilBox.appendChild(btn);
          });
          foilBox.classList.remove('hidden');
        } else {
          foilBox.classList.add('hidden');
        }
      }

      // Personal note preview & vote controls (must paint BEFORE measuring lowerZone top!)
      const notePreview = $('card-note-preview');
      if (st.note && st.note.trim()) {
        notePreview.textContent = `批注：${st.note.trim()}`;
        notePreview.classList.remove('empty');
      } else {
        notePreview.textContent = '暂无批注 · 双击入池';
        notePreview.classList.add('empty');
      }

      const voteUpBtn = $('btn-vote-up');
      if (voteUpBtn) {
        const isLiked = st.vote === 1;
        voteUpBtn.classList.toggle('active', isLiked);
        voteUpBtn.setAttribute('aria-pressed', String(isLiked));
        voteUpBtn.textContent = isLiked ? '👍 已赞' : '👍 赞';
      }
      const voteDownBtn = $('btn-vote-down');
      if (voteDownBtn) {
        const isDismissed = st.vote === -1;
        voteDownBtn.classList.toggle('active', isDismissed);
        voteDownBtn.setAttribute('aria-pressed', String(isDismissed));
        voteDownBtn.textContent = isDismissed ? '👎 已折叠' : '👎 折叠';
      }

      const poolToggleBtn = $('btn-pool-toggle');
      poolToggleBtn.classList.toggle('active', Boolean(st.inPool));
      poolToggleBtn.textContent = st.inPool ? '★ 已入池' : '☆ 入池';

      // Render Lower Evidence Tree Zone with dynamic viewport slot budget (375->3, 390->4, 412->5, 0px overflow!)
      const treeZone = $('card-tree-zone');
      const branchListEl = $('tree-branch-list');
      const treeTitleEl = $('tree-zone-title');
      if (treeZone && branchListEl) {
        const stageRect = stage.getBoundingClientRect();
        const factsBottomRel = $('card-facts-zone').getBoundingClientRect().bottom - stageRect.top;
        const lowerTopRel = $('card-lower-zone').getBoundingClientRect().top - stageRect.top;
        const treeTop = Math.round(factsBottomRel + 8);
        treeZone.style.top = `${treeTop}px`;

        const vh = window.innerHeight || 915;
        const tierCap = vh < 740 ? 3 : (vh < 880 ? 4 : 5);
        const availForRows = Math.max(44, lowerTopRel - treeTop - 44);
        const slotBudget = Math.max(1, Math.min(tierCap, Math.floor(availForRows / 44)));

        if (treeTitleEl) {
          treeTitleEl.textContent = `🌿 同族条件分支 (${branches.length} 枝 · 轻点看实测细节)`;
        }

        branchListEl.innerHTML = '';
        const hasOverflow = branches.length > slotBudget && slotBudget >= 2;
        const visibleCount = hasOverflow ? (slotBudget - 1) : Math.min(branches.length, slotBudget);
        const indicesToShow = [];
        for (let i = 0; i < visibleCount; i += 1) indicesToShow.push(i);
        if (hasOverflow && selIdx >= visibleCount && selIdx < branches.length) {
          indicesToShow[visibleCount - 1] = selIdx;
        }

        indicesToShow.forEach((bIdx) => {
          const br = branches[bIdx];
          if (!br) return;
          const btn = document.createElement('button');
          btn.type = 'button';
          const isAct = selIdx === bIdx;
          const isExpBr = br.branchTier === '探索级';
          btn.className = `tree-branch-btn${isAct ? ' active' : ''}${isExpBr ? ' is-explore-branch' : ''}`;
          btn.setAttribute('role', 'option');
          btn.setAttribute('aria-selected', String(isAct));

          const axSpan = document.createElement('span');
          axSpan.className = 'branch-axis-tag';
          axSpan.textContent = br.axisTag || '条件分叉';

          const lblSpan = document.createElement('span');
          lblSpan.className = 'branch-label-text';
          lblSpan.textContent = br.label || '—';

          btn.appendChild(axSpan);
          btn.appendChild(lblSpan);

          if (br.commercialDisclosed) {
            const cPill = document.createElement('span');
            cPill.className = 'branch-flag-pill is-comm';
            cPill.textContent = '企资';
            cPill.title = '原文披露含商业机构资助或厂商署名';
            btn.appendChild(cPill);
          } else if (isExpBr && !isExplore) {
            const ePill = document.createElement('span');
            ePill.className = 'branch-flag-pill';
            ePill.textContent = '探索';
            btn.appendChild(ePill);
          }

          btn.addEventListener('click', (ev) => {
            ev.stopPropagation();
            state.selectedPaperByTree.delete(card.id);
            const curSel = state.selectedBranchByTree.get(card.id) ?? -1;
            state.selectedBranchByTree.set(card.id, curSel === bIdx ? -1 : bIdx);
            renderCurrentCard(false);
          });
          branchListEl.appendChild(btn);
        });

        if (branches.length > visibleCount) {
          const hiddenCnt = branches.length - visibleCount;
          const moreBtn = document.createElement('button');
          moreBtn.type = 'button';
          moreBtn.className = 'tree-branch-btn is-overflow-btn';
          moreBtn.textContent = card.isDlc
            ? `+${hiddenCnt} 条细分情形 · 展开全树与法条出处 →`
            : `+${hiddenCnt} 条细分研究 · 展开全树与原摘要 →`;
          moreBtn.addEventListener('click', (ev) => {
            ev.stopPropagation();
            openAbstractDrawer();
          });
          branchListEl.appendChild(moreBtn);
        }
      }

      const cavBar = $('card-caveat-bar');
      if (cavBar) {
        cavBar.textContent = activePaper?.caveatNote || '公开学术文献客观参数摘录，非医疗处方或行动建议';
      }

      // Exposure >= 600ms marks card as read without moving queue position
      if (!st.read) {
        const activeId = card.id;
        state.exposureTimer = setTimeout(() => {
          const isOverlayOpen =
            $('abstract-drawer').classList.contains('open') ||
            $('pool-sheet').classList.contains('open') ||
            !$('note-modal').classList.contains('hidden') ||
            ($('single-export-modal') && !$('single-export-modal').classList.contains('hidden'));
          const stillCurrent = currentCard();
          if (!isOverlayOpen && stillCurrent && stillCurrent.id === activeId) {
            patchItemState(activeId, { read: true }, false);
            const sf = $('card-status-flag');
            const latest = getItemState(activeId);
            if (!latest.inPool && latest.vote === 0) {
              sf.textContent = '已读';
            }
          }
        }, 600);
      }
    };

    if (animateFlash) {
      clearTimeout(state.switchTimer);
      stage.classList.add('switching');
      state.switchTimer = setTimeout(() => {
        paint();
        state.cardShownAt = Date.now();
        stage.classList.remove('switching');
      }, 45);
    } else {
      paint();
      state.cardShownAt = Date.now();
    }
  }

  function stepCard(delta) {
    if (state.foilTrail.length > 0) {
      flushDwellBehavior(currentCard());
      if (delta < 0) {
        state.foilTrail.pop();
        renderCurrentCard(true);
        return;
      }
      state.foilTrail = [];
    }
    if (state.queue.length === 0) return;
    flushDwellBehavior(currentCard());
    const len = state.queue.length;
    state.currentIndex = (state.currentIndex + delta + len) % len;
    renderCurrentCard(true);
  }

  function ensureCardVisibleInFeed(target) {
    if (!target) return;
    const targetLane = normalizeLane(target.lane || target.tier);
    if (state.feedTier !== '全部' && state.feedTier !== targetLane) {
      state.feedTier = targetLane;
    }
    const targetSt = getItemState(target.id);
    if (state.feedLikedOnly && targetSt.vote !== 1) {
      state.feedLikedOnly = false;
    }
    if (state.feedRoiSet.size > 0 && !treeMatchesRoiSet(target, state.feedRoiSet).hit) {
      state.feedRoiSet.clear();
    }
    if (state.feedPopSet.size > 0) {
      const pops = Array.isArray(target.popCategories) && target.popCategories.length > 0 ? target.popCategories : [target.popCategory || '常规成人'];
      if (!pops.some((p) => state.feedPopSet.has(p))) state.feedPopSet.clear();
    }
    if (state.feedTagSet.size > 0 && !(target.tags || []).some((t) => state.feedTagSet.has(t))) {
      state.feedTagSet.clear();
    }
    if (state.feedPackId && !matchesQuickPack(target, state.feedPackId)) {
      state.feedPackId = null;
    }
  }

  function toggleCurrentPool(fromGesture = false) {
    const card = currentCard();
    if (!card) return;
    const prev = getItemState(card.id);
    const nextInPool = !prev.inPool;
    const poolPatch = (nextInPool && prev.vote === -1)
      ? { inPool: nextInPool, vote: 0 }
      : { inPool: nextInPool };
    if (!patchItemState(card.id, poolPatch, nextInPool)) return;
    if (nextInPool) {
      state.checkedPoolIds.add(card.id);
      recordBehavior(card, 2.0);
      if (prev.vote === -1) {
        state.foilTrail = [];
        ensureCardVisibleInFeed(card);
        rebuildQueue(card.id);
      }
      if (fromGesture) showPoolBurst(true);
      else showToast('已收入便签池');
    } else {
      state.checkedPoolIds.delete(card.id);
      recordBehavior(card, -0.8);
      if (fromGesture) showPoolBurst(false);
      else showToast('已移出便签池');
    }
    renderCurrentCard(false);
  }

  function undoLastDismiss() {
    const snap = state.lastDismissed;
    if (!snap || !snap.id) return;
    if (!patchItemState(snap.id, { vote: snap.prevVote || 0, inPool: Boolean(snap.prevInPool) }, false)) return;
    state.lastDismissed = null;
    if (snap.wasChecked) state.checkedPoolIds.add(snap.id);
    if (state.userState.boostedCardIds) {
      delete state.userState.boostedCardIds[snap.id];
      saveUserState();
    }
    state.foilTrail = [];
    const targetCard = state.cards.find((c) => c.id === snap.id);
    if (targetCard) ensureCardVisibleInFeed(targetCard);
    rebuildQueue(snap.id);
    renderCurrentCard(true);
    if ($('pool-sheet').classList.contains('open')) renderPoolSheet();
    if (!$('feed-filter-panel').classList.contains('hidden')) renderFeedFilterPanel();
    showToast('已撤销折叠并恢复当前卡');
  }

  function toggleCurrentVote(targetVote) {
    const card = currentCard();
    if (!card) return;
    const prev = getItemState(card.id);

    if (targetVote === 1) {
      const nextVote = prev.vote === 1 ? 0 : 1;
      if (!patchItemState(card.id, { vote: nextVote }, nextVote === 1)) return;
      recordBehavior(card, nextVote === 1 ? 1.4 : -0.8);
      if (prev.vote === -1) {
        state.foilTrail = [];
        ensureCardVisibleInFeed(card);
        rebuildQueue(card.id);
      } else if (state.feedLikedOnly && nextVote === 0) {
        const nextNeighbor = state.queue.length > 1 ? state.queue[(state.currentIndex + 1) % state.queue.length] : null;
        const preserveId = (nextNeighbor && nextNeighbor.id !== card.id) ? nextNeighbor.id : null;
        rebuildQueue(preserveId);
      }
      renderCurrentCard(false);
      if ($('pool-sheet').classList.contains('open')) renderPoolSheet();
      if (!$('feed-filter-panel').classList.contains('hidden')) renderFeedFilterPanel();
      showToast(nextVote === 1 ? '👍 已标记有料（可在筛选中只看赞过）' : '已取消点赞');
      return;
    }

    if (targetVote === -1) {
      // Un-dismiss if already folded (e.g., inspecting via ?card= deep-link, search, or folded list)
      if (prev.vote === -1) {
        if (!patchItemState(card.id, { vote: 0 }, false)) return;
        state.foilTrail = [];
        ensureCardVisibleInFeed(card);
        rebuildQueue(card.id);
        renderCurrentCard(false);
        if ($('pool-sheet').classList.contains('open')) renderPoolSheet();
        if (!$('feed-filter-panel').classList.contains('hidden')) renderFeedFilterPanel();
        showToast('已从折叠区恢复回主流');
        return;
      }

      let nextPreserveId = null;
      if (state.foilTrail.length > 0) {
        state.foilTrail.pop();
        nextPreserveId = state.queue[state.currentIndex]?.id || null;
      } else if (state.queue.length > 1) {
        const nextCard = state.queue[(state.currentIndex + 1) % state.queue.length];
        if (nextCard && nextCard.id !== card.id) nextPreserveId = nextCard.id;
      }

      const dismissSnap = {
        id: card.id,
        prevVote: prev.vote || 0,
        prevInPool: Boolean(prev.inPool),
        wasChecked: state.checkedPoolIds.has(card.id)
      };
      if (!patchItemState(card.id, { vote: -1, inPool: false, read: true }, false)) return;
      state.lastDismissed = dismissSnap;
      state.checkedPoolIds.delete(card.id);
      applyClusterDismissPenalty(card);

      rebuildQueue(nextPreserveId);
      renderCurrentCard(true);
      if ($('pool-sheet').classList.contains('open')) renderPoolSheet();
      if (!$('feed-filter-panel').classList.contains('hidden')) renderFeedFilterPanel();
      showToast('已移入便签底部折叠区', {
        actionText: '撤销',
        onAction: undoLastDismiss,
        durationMs: 4200
      });
    }
  }

  // Abstract drawer (supports full untruncated Evidence Tree branch switching + verbatim English abstracts)
  function renderDrawerPaperContent(card, activePid) {
    const allIds = Array.isArray(card.allPaperIds) && card.allPaperIds.length > 0
      ? card.allPaperIds
      : (card.primaryPaperId ? [card.primaryPaperId] : []);
    const p = (activePid && state.papersMap.get(activePid))
      || getActivePaperForTree(card)
      || (allIds[0] && state.papersMap.get(allIds[0]))
      || card;
    if (!p) return;
    state.drawerActivePaperId = p.id;

    // Build branch-and-paper switcher bar so EVERY branch (even branches sharing a review paper or hidden behind +N) is individually selectable
    const branches = Array.isArray(card.branches) ? card.branches : [];
    const curSelBranch = state.selectedBranchByTree.has(card.id) ? state.selectedBranchByTree.get(card.id) : -1;
    const barEl = $('abs-tree-papers-bar');
    if (barEl) {
      barEl.innerHTML = '';
      const rootBasisList = (card.root && Array.isArray(card.root.basisPaperIds)) ? card.root.basisPaperIds : [];
      const drawerEntries = [];
      const coveredPids = new Set();

      rootBasisList.forEach((pid) => {
        const pObj = state.papersMap.get(pid);
        if (!pObj) return;
        coveredPids.add(pid);
        drawerEntries.push({
          pid,
          bIdx: -1,
          tagText: '主干依据',
          titleText: pObj.headline || card.headline || ''
        });
      });

      branches.forEach((br, bIdx) => {
        const bpids = (Array.isArray(br.paperIds) ? br.paperIds : []).filter((x) => state.papersMap.has(x));
        const usePids = bpids.length > 0 ? bpids : (p && p.id ? [p.id] : []);
        usePids.forEach((pid) => {
          coveredPids.add(pid);
          const pObj = state.papersMap.get(pid);
          drawerEntries.push({
            pid,
            bIdx,
            tagText: br.axisTag || `分支${bIdx + 1}`,
            titleText: br.label || (pObj ? pObj.headline : '') || ''
          });
        });
      });

      allIds.forEach((pid, idx) => {
        if (coveredPids.has(pid)) return;
        const pObj = state.papersMap.get(pid);
        if (!pObj) return;
        drawerEntries.push({
          pid,
          bIdx: -1,
          tagText: `文献${idx + 1}`,
          titleText: pObj.headline || ''
        });
      });

      let activeEntryIdx = drawerEntries.findIndex((e) => e.pid === p.id && e.bIdx === curSelBranch);
      if (activeEntryIdx < 0) activeEntryIdx = drawerEntries.findIndex((e) => e.pid === p.id);

      if (drawerEntries.length > 0) {
        barEl.classList.remove('hidden');
        const titleEl = document.createElement('div');
        titleEl.className = 'abs-tree-papers-title';
        const sgCnt = Number(card.sampleGroupCount || allIds.length);
        const sgHint = sgCnt < allIds.length ? ` · 源自 ${sgCnt} 组独立样本` : '';
        titleEl.textContent = `🌿 本命题全部分支与实证文献（${branches.length} 枝 / ${allIds.length} 篇${sgHint} · 点选切换）`;
        barEl.appendChild(titleEl);

        drawerEntries.forEach((entry, eIdx) => {
          const pObj = state.papersMap.get(entry.pid);
          if (!pObj) return;
          const tab = document.createElement('button');
          tab.type = 'button';
          tab.className = `abs-paper-tab${eIdx === activeEntryIdx ? ' active' : ''}`;
          tab.dataset.branchIdx = String(entry.bIdx);
          tab.dataset.paperId = entry.pid;

          const tagSpan = document.createElement('span');
          tagSpan.className = 'branch-axis-tag';
          tagSpan.textContent = entry.tagText;

          const txtSpan = document.createElement('span');
          txtSpan.className = 'abs-paper-tab-txt';
          txtSpan.textContent = `${entry.titleText}（${pObj.designBadge || '实证'}）`;

          tab.appendChild(tagSpan);
          tab.appendChild(txtSpan);
          if (pObj.funding && String(pObj.funding.status || '').startsWith('commercial')) {
            const cPill = document.createElement('span');
            cPill.className = 'branch-flag-pill is-comm';
            cPill.textContent = '企资';
            tab.appendChild(cPill);
          }

          tab.addEventListener('click', () => {
            state.selectedPaperByTree.set(card.id, entry.pid);
            state.selectedBranchByTree.set(card.id, entry.bIdx);
            renderCurrentCard(false);
            renderDrawerPaperContent(card, entry.pid);
          });
          barEl.appendChild(tab);
        });
      } else {
        barEl.classList.add('hidden');
      }
    }

    const stampEl = document.querySelector('#abstract-drawer .drawer-stamp');
    if (stampEl) {
      stampEl.textContent = card.isDlc ? '指南/法规依据 · CC BY 4.0 溯源' : '原始实验摘要 · 防伪钢印';
    }

    const oaBadge = $('abs-oa-badge');
    if (card.isDlc) {
      oaBadge.textContent = card.dlcPack === 'first_aid' ? '急救与避险规程' : '中国大陆现行规定';
      oaBadge.className = 'abs-badge';
    } else {
      oaBadge.textContent = p.isOpenAccess ? 'Open Access' : 'Indexed Abstract';
      oaBadge.className = p.isOpenAccess ? 'abs-badge' : 'abs-badge subtle';
    }

    const fundPill = $('abs-funding-pill');
    if (fundPill) {
      const fObj = p.funding || null;
      fundPill.textContent = fObj && fObj.badge ? fObj.badge : (card.isDlc ? '同步基准：2026-10 · CC BY 4.0' : '公开库未录经费披露');
      fundPill.className = (fObj && fObj.independentStrict) ? 'abs-badge' : 'abs-badge subtle';
    }

    $('abs-id-badge').textContent = `${p.id}${p.pmid ? ' · PMID ' + p.pmid : ''}`;
    $('abs-en-title').textContent = p.enTitle || '';
    $('abs-en-authors').textContent = p.enAuthors || '';
    const absCited = Number(p.citedCount || 0);
    $('abs-journal-cite').textContent = `${p.journal || ''}${p.designBadge ? ' · ' + p.designBadge : ''}${absCited > 0 ? ' · Cited ' + absCited : ''}`;
    $('abs-en-text').textContent = p.enAbstract || '';

    // Show structured Chinese recap of active paper + any untruncated branch details inside #abs-supporting-wrap
    const suppWrap = $('abs-supporting-wrap');
    if (suppWrap) {
      suppWrap.innerHTML = '';
      suppWrap.classList.remove('hidden');
      const titleEl = document.createElement('div');
      titleEl.className = 'abs-supporting-title';
      titleEl.textContent = card.isDlc ? `当前选中条目纪实提炼（#${p.id}）` : `当前选中文献实验提炼（#${p.id}）`;
      suppWrap.appendChild(titleEl);

      const item = document.createElement('div');
      item.className = 'abs-supporting-item';
      const hl = document.createElement('div');
      hl.className = 'abs-supporting-hl';
      hl.textContent = p.headline || '';
      item.appendChild(hl);
      if (curSelBranch >= 0 && branches[curSelBranch]) {
        const bEl = document.createElement('div');
        bEl.className = 'abs-supporting-proto';
        bEl.textContent = `当前分支（${branches[curSelBranch].axisTag}）：${branches[curSelBranch].detail || branches[curSelBranch].label || '—'}`;
        item.appendChild(bEl);
      }
      const mEl = document.createElement('div');
      mEl.className = 'abs-supporting-proto';
      mEl.textContent = `${card.isDlc ? '规程与法条边界' : '怎么测的'}：${p.methodText || '—'}`;
      const rEl = document.createElement('div');
      rEl.className = 'abs-supporting-proto';
      rEl.textContent = `${card.isDlc ? '后果与过程成本' : '实测结果'}：${p.resultText || '—'}`;
      item.appendChild(mEl);
      item.appendChild(rEl);
      suppWrap.appendChild(item);
    }

    const doiLink = $('abs-doi-link');
    doiLink.textContent = card.isDlc ? '查看官方/原书依据 ↗' : '打开 DOI 原文 ↗';
    doiLink.href = p.doiUrl || (p.doi ? `https://doi.org/${p.doi}` : (card.isDlc ? 'https://github.com/eternity4719/HowToLiveBetter' : '#'));

    const pmidLink = $('abs-pmid-link');
    if (card.isDlc) {
      pmidLink.href = 'https://creativecommons.org/licenses/by/4.0/';
      pmidLink.textContent = 'CC BY 4.0 许可 ↗';
      pmidLink.classList.remove('hidden');
    } else if (p.pmid) {
      pmidLink.href = `https://pubmed.ncbi.nlm.nih.gov/${p.pmid}/`;
      pmidLink.textContent = 'PubMed ↗';
      pmidLink.classList.remove('hidden');
    } else {
      pmidLink.textContent = 'PubMed ↗';
      pmidLink.classList.add('hidden');
    }
  }

  function openAbstractDrawer(preferredPaperId = null) {
    const card = currentCard();
    if (!card) return;
    clearTimeout(state.exposureTimer);
    recordBehavior(card, 1.0);

    const pid = (typeof preferredPaperId === 'string' && state.papersMap.has(preferredPaperId))
      ? preferredPaperId
      : (getActivePaperForTree(card)?.id || null);
    renderDrawerPaperContent(card, pid);

    const foilsWrap = $('abs-foils-wrap');
    if (foilsWrap) {
      const foils = Array.isArray(card.foils) ? card.foils : [];
      foilsWrap.innerHTML = '';
      if (foils.length > 0) {
        foilsWrap.classList.remove('hidden');
        const ft = document.createElement('div');
        ft.className = 'abs-supporting-title';
        ft.textContent = `⇄ 跨命题树关联对照（${foils.length} 棵）`;
        foilsWrap.appendChild(ft);
        foils.forEach((f) => {
          const fc = state.cards.find((x) => x.id === resolveCanonicalCardId(f.withId));
          if (!fc) return;
          const row = document.createElement('div');
          row.className = 'abs-supporting-item';
          const hd = document.createElement('div');
          hd.className = 'abs-supporting-head';
          const sp = document.createElement('span');
          sp.textContent = `[${f.rel}] #${fc.id} · ${normalizeLane(fc.lane || fc.tier)}`;
          const jBtn = document.createElement('button');
          jBtn.type = 'button';
          jBtn.className = 'pool-mini-btn';
          jBtn.textContent = '切换对照 →';
          jBtn.addEventListener('click', () => openFoilCard(fc.id));
          hd.appendChild(sp);
          hd.appendChild(jBtn);
          const hlEl = document.createElement('div');
          hlEl.className = 'abs-supporting-hl';
          hlEl.textContent = fc.headline;
          const capEl = document.createElement('div');
          capEl.className = 'abs-supporting-proto';
          capEl.textContent = `对照要点：${f.caption}`;
          row.appendChild(hd);
          row.appendChild(hlEl);
          row.appendChild(capEl);
          foilsWrap.appendChild(row);
        });
      } else {
        foilsWrap.classList.add('hidden');
      }
    }

    const drawer = $('abstract-drawer');
    drawer.classList.add('open');
    drawer.setAttribute('aria-hidden', 'false');
    drawer.querySelector('.drawer-body').scrollTop = 0;
  }

  function closeAbstractDrawer() {
    const drawer = $('abstract-drawer');
    drawer.classList.remove('open');
    drawer.setAttribute('aria-hidden', 'true');
  }

  // Note Modal
  function openNoteModal(cardId) {
    reconcileExternalDiskState({ projectTrees: true });
    const card = state.cards.find((c) => c.id === cardId);
    if (!card) return;
    state.editingNoteCardId = cardId;
    const st = getItemState(cardId);
    state.editingNoteBaseText = String(st.note || '').trim();
    $('note-modal-headline').textContent = card.headline;
    $('note-textarea').value = st.note || '';
    $('note-modal').classList.remove('hidden');
    setTimeout(() => $('note-textarea').focus(), 40);
  }

  function closeNoteModal() {
    $('note-modal').classList.add('hidden');
    state.editingNoteCardId = null;
    state.editingNoteBaseText = '';
  }

  function saveNoteFromModal() {
    const cid = state.editingNoteCardId;
    if (!cid) return;
    const openedBaseNote = String(state.editingNoteBaseText || '').trim();
    reconcileExternalDiskState({ projectTrees: true, skipHealPersist: true });
    const draftText = $('note-textarea').value.trim();
    const prev = getItemState(cid);
    const liveNote = String(prev.note || '').trim();
    let text = draftText;
    if (liveNote !== openedBaseNote) {
      const isTree = String(cid).startsWith('TREE_');
      const snaps = [isTree ? { ...prev } : { ...prev, paperId: cid }];
      if (draftText) {
        snaps.push(isTree ? { ...prev, note: draftText, inPool: true } : { ...prev, paperId: cid, note: draftText, inPool: true });
      }
      appendConflictSnapshots(cid, snaps);
      const unseenExternalSegs = splitNoteSegments(liveNote).filter((seg) => !hasAllNoteSegments(openedBaseNote, seg));
      if (unseenExternalSegs.length > 0) {
        text = mergeNoteStrings(draftText, unseenExternalSegs.join(' ｜ '));
      }
    }
    const shouldCount = Boolean(text && text !== liveNote);
    const notePatch = { note: text };
    if (text) notePatch.inPool = true;
    if (text && prev.vote === -1) notePatch.vote = 0;
    // Writing a note optionally keeps/auto-pools if text is non-empty
    if (!patchItemState(cid, notePatch, shouldCount)) return;
    if (text) {
      state.checkedPoolIds.add(cid);
      const cardObj = state.cards.find((c) => c.id === cid);
      if (shouldCount) recordBehavior(cardObj, 2.5);
      if (prev.vote === -1) rebuildQueue(cid);
    }
    closeNoteModal();
    renderCurrentCard(false);
    if ($('pool-sheet').classList.contains('open')) renderPoolSheet();
    showToast(text ? '批注已保存并同步入池' : '批注已清空');
  }

  // Notes Pool & Compiler
  function getPoolCards() {
    return state.cards.filter((c) => getItemState(c.id).inPool);
  }

  function getFilteredPoolCards() {
    const pool = getPoolCards();
    return pool.filter((c) => {
      const cLane = normalizeLane(c.lane || c.tier);
      if (state.poolTier !== '全部' && cLane !== state.poolTier) return false;
      if (state.selectedPoolTags.size > 0) {
        const cardTags = c.tags || [];
        const hit = cardTags.some((t) => state.selectedPoolTags.has(t));
        if (!hit) return false;
      }
      return true;
    });
  }

  function loadFiveClassicConflictCards() {
    const picked = [];
    const usedIds = new Set();
    for (const matcher of CLASSIC_CONFLICT_PATTERNS) {
      const match = state.cards.find((c) => !usedIds.has(c.id) && matcher(c));
      if (match) {
        picked.push(match);
        usedIds.add(match.id);
      }
    }
    // Fill up to 5 from diverse tags if any pattern didn't match current pack
    for (const c of state.cards) {
      if (picked.length >= 5) break;
      if (!usedIds.has(c.id)) {
        picked.push(c);
        usedIds.add(c.id);
      }
    }
    const prevStateJson = JSON.stringify(state.userState);
    const prevChecked = new Set(state.checkedPoolIds);
    picked.forEach((c) => {
      const curSt = getItemState(c.id);
      patchItemState(c.id, curSt.vote === -1 ? { inPool: true, vote: 0 } : { inPool: true }, true, { skipSave: true });
      state.checkedPoolIds.add(c.id);
    });
    if ((!state.userState.gapQuestions || state.userState.gapQuestions.length === 0) && state.gapResolutions.length > 0) {
      state.userState.gapQuestions = state.gapResolutions.map((res) => ({
        id: res.id,
        anchorCardIds: Array.isArray(res.anchorCardIds) ? res.anchorCardIds.slice() : [],
        question: res.question,
        createdAt: Date.now()
      }));
    }
    if (!saveUserState()) {
      state.userState = JSON.parse(prevStateJson);
      state.checkedPoolIds = prevChecked;
      return;
    }
    renderPoolSheet();
    renderCurrentCard(false);
    showToast(`已载入 ${picked.length} 张经典冲突测试卡`);
  }

  function estimateTokens(text) {
    if (!text) return 0;
    const cjk = (text.match(/[\u4e00-\u9fff]/g) || []).length;
    const rest = text.length - cjk;
    return Math.ceil(cjk * 1.45 + rest * 0.32);
  }

  function detectPotentialConflicts(selected) {
    // Offline Conflict Graph lookup (zero frontend regex)
    const selectedIds = new Set(selected.map((c) => c.id));
    const groupedByAxis = new Map();
    const seenPairs = new Set();

    selected.forEach((card) => {
      const edges = Array.isArray(card.conflicts) ? card.conflicts : [];
      edges.forEach((edge) => {
        if (!edge || !selectedIds.has(edge.withId)) return;
        const pairKey = [card.id, edge.withId].sort().join('__') + '::' + (edge.axis || 'conflict');
        if (seenPairs.has(pairKey)) return;
        seenPairs.add(pairKey);

        const axis = edge.axis || 'conflict';
        if (!groupedByAxis.has(axis)) groupedByAxis.set(axis, []);
        groupedByAxis.get(axis).push(`[#${card.id} × #${edge.withId}]`);
      });
    });

    const warnings = [];
    groupedByAxis.forEach((pairs, axis) => {
      const meta = CONFLICT_AXIS_LABELS[axis] || { title: axis, reason: '存在潜在作用通路拮抗或吸收干扰，请核查原摘要并错峰执行' };
      const shownPairs = pairs.slice(0, 3).join('、') + (pairs.length > 3 ? ` 等 ${pairs.length} 组` : '');
      warnings.push(`⚠️ **${meta.title}**（命中 ${shownPairs}）：${meta.reason}`);
    });
    return warnings;
  }

  // Hook B: Local Cross-Card Gap Questions & Conflict Suggestions
  function getCheckedPoolCards() {
    const visible = getFilteredPoolCards();
    return visible.filter((c) => state.checkedPoolIds.has(c.id));
  }

  function normalizeQuestionText(text) {
    return String(text || '').replace(/[\s？?。.,，！!]/g, '').toLowerCase();
  }

  function matchGapResolution(gapItem) {
    if (!gapItem || !Array.isArray(state.gapResolutions) || state.gapResolutions.length === 0) return null;
    const byId = state.gapResolutions.find((r) => r.id && r.id === gapItem.id);
    if (byId) return byId;

    const qNorm = normalizeQuestionText(gapItem.question);
    const byQuestion = state.gapResolutions.find((r) => {
      const rNorm = normalizeQuestionText(r.question);
      return rNorm && qNorm && (rNorm === qNorm || rNorm.includes(qNorm) || qNorm.includes(rNorm));
    });
    if (byQuestion) return byQuestion;

    const rawItemSet = new Set((gapItem.anchorCardIds || []).map(toApoId));
    const canonItemSet = new Set((gapItem.anchorCardIds || []).map(resolveCanonicalCardId));
    let best = null;
    let bestOverlap = 0;
    state.gapResolutions.forEach((r) => {
      const rAnchors = (r.anchorCardIds || []).map(toApoId);
      const rawOverlap = rAnchors.filter((id) => rawItemSet.has(id)).length;
      const canonAnchors = Array.from(new Set(rAnchors.map(resolveCanonicalCardId)));
      const canonOverlap = canonAnchors.filter((id) => canonItemSet.has(id)).length;
      const score = Math.max(rawOverlap, canonOverlap);
      const minNeeded = canonAnchors.length === 1 ? 1 : 2;
      if (score >= minNeeded && score > bestOverlap) {
        bestOverlap = score;
        best = r;
      }
    });
    return best;
  }

  function collectConflictGapSuggestions(checked) {
    const checkedMap = new Map(checked.map((c) => [c.id, c]));
    const suggestions = [];
    const seenAxes = new Set();

    checked.forEach((card) => {
      const edges = Array.isArray(card.conflicts) ? card.conflicts : [];
      edges.forEach((edge) => {
        if (!edge || !checkedMap.has(edge.withId) || card.id === edge.withId) return;
        const axis = edge.axis || 'conflict';
        if (seenAxes.has(axis)) return;
        const question = CONFLICT_GAP_TEMPLATES[axis];
        if (!question) return;
        seenAxes.add(axis);
        const pair = [card.id, edge.withId];
        const axisTitle = (CONFLICT_AXIS_LABELS[axis] && CONFLICT_AXIS_LABELS[axis].title) || axis;
        suggestions.push({
          axis,
          label: `${axisTitle}（#${pair[0].slice(5, 9)}×#${pair[1].slice(5, 9)}）`,
          question,
          anchors: pair
        });
      });
    });

    if (suggestions.length < 3 && Array.isArray(state.gapResolutions)) {
      const checkedIds = new Set(checked.map((c) => c.id));
      state.gapResolutions.forEach((r) => {
        if (suggestions.length >= 3) return;
        if (suggestions.some((s) => normalizeQuestionText(s.question) === normalizeQuestionText(r.question))) return;
        const canonAnchors = Array.from(new Set((r.anchorCardIds || []).map(resolveCanonicalCardId)));
        const overlaps = canonAnchors.filter((id) => checkedIds.has(id));
        if (overlaps.length >= 1) {
          suggestions.push({
            axis: r.id,
            label: r.status === 'resolved' ? '经典疑问·已回填实证' : '经典疑问·科学空白',
            question: r.question,
            anchors: canonAnchors.slice(0, 4)
          });
        }
      });
    }
    return suggestions.slice(0, 3);
  }

  function renderGapSuggestions() {
    const wrap = $('gap-suggestions');
    if (!wrap) return;
    wrap.innerHTML = '';
    const checked = getCheckedPoolCards();
    const suggestions = collectConflictGapSuggestions(checked);
    suggestions.forEach((sg) => {
      const chip = document.createElement('button');
      chip.type = 'button';
      chip.className = 'gap-suggest-chip';
      chip.textContent = `+ ${sg.label}`;
      chip.title = sg.question;
      chip.addEventListener('click', () => {
        $('input-gap-question').value = sg.question;
        state.pendingGapAnchorOverride = sg.anchors;
        $('gap-anchor-hint').textContent = `已锁定冲突对：${sg.anchors.map((id) => '#' + id).join(' × ')}`;
        $('input-gap-question').focus();
      });
      wrap.appendChild(chip);
    });
  }

  function refreshGapTriggerState() {
    const triggerBtn = $('btn-toggle-gap-input');
    const checked = getCheckedPoolCards();
    if (triggerBtn) {
      triggerBtn.classList.toggle('hidden', checked.length < 1);
    }
    const bar = $('gap-input-bar');
    if (bar && !bar.classList.contains('hidden')) {
      const hint = $('gap-anchor-hint');
      if (checked.length === 0) {
        bar.classList.add('hidden');
        state.pendingGapAnchorOverride = null;
      } else {
        if (hint && !state.pendingGapAnchorOverride) {
          hint.textContent = `锚定卡片：${checked.slice(0, 4).map((c) => '#' + c.id).join(' × ')}`;
        }
        renderGapSuggestions();
      }
    }
  }

  function toggleGapInputBar() {
    const checked = getCheckedPoolCards();
    if (checked.length === 0) {
      showToast('请先勾选至少 1 张卡片再记录跨卡疑问');
      return;
    }
    const bar = $('gap-input-bar');
    const willOpen = bar.classList.contains('hidden');
    bar.classList.toggle('hidden', !willOpen);
    state.pendingGapAnchorOverride = null;
    if (willOpen) {
      $('gap-anchor-hint').textContent = `锚定卡片：${checked.slice(0, 4).map((c) => '#' + c.id).join(' × ')}`;
      renderGapSuggestions();
      $('input-gap-question').focus();
    }
  }

  function saveGapQuestion() {
    const inp = $('input-gap-question');
    const question = (inp.value || '').trim();
    const checked = getCheckedPoolCards();
    if (checked.length === 0 && (!state.pendingGapAnchorOverride || state.pendingGapAnchorOverride.length === 0)) {
      showToast('请先勾选需要关联的卡片');
      return;
    }
    if (!question) {
      showToast('请输入你想追问的跨卡中间值或边界疑问');
      return;
    }
    if (!Array.isArray(state.userState.gapQuestions)) state.userState.gapQuestions = [];
    const anchorIds =
      Array.isArray(state.pendingGapAnchorOverride) && state.pendingGapAnchorOverride.length > 0
        ? state.pendingGapAnchorOverride
        : checked.map((c) => c.id);
    const nextNum = state.userState.gapQuestions.length + 1;
    state.userState.gapQuestions.unshift({
      id: 'GAP_' + String(nextNum).padStart(2, '0') + '_' + Date.now().toString(36).toUpperCase().slice(-4),
      anchorCardIds: anchorIds,
      question,
      createdAt: Date.now()
    });
    inp.value = '';
    state.pendingGapAnchorOverride = null;
    $('gap-input-bar').classList.add('hidden');
    saveUserState();
    renderGapQuestionsFold();
    updatePoolStats();
    showToast('已记录跨卡疑问（已同步核验匹配状态）');
  }

  function renderGapQuestionsFold() {
    const fold = $('gap-questions-fold');
    const summary = $('gap-questions-summary');
    const listEl = $('gap-questions-list');
    if (!fold || !summary || !listEl) return;

    const list = normalizeGapQuestions(state.userState.gapQuestions);
    state.userState.gapQuestions = list;
    summary.textContent = `已记录的跨卡疑问 (${list.length})`;
    fold.classList.toggle('hidden', list.length === 0);
    listEl.innerHTML = '';

    list.forEach((item) => {
      const matchedRes = matchGapResolution(item);
      const row = document.createElement('div');
      row.className = 'gap-q-item';

      const body = document.createElement('div');
      body.className = 'gap-q-body';

      const metaRow = document.createElement('div');
      metaRow.className = 'gap-q-meta-row';

      const statusBadge = document.createElement('span');
      if (matchedRes && matchedRes.status === 'resolved') {
        statusBadge.className = 'gap-status-badge is-resolved';
        statusBadge.textContent = '🟢 已回填实证卡';
      } else if (matchedRes && matchedRes.status === 'confirmed_gap') {
        statusBadge.className = 'gap-status-badge is-confirmed';
        statusBadge.textContent = '🟠 确认科研空白 · 含 PICO 草案';
      } else {
        statusBadge.className = 'gap-status-badge is-pending';
        statusBadge.textContent = '⚪ 待离线核验';
      }
      metaRow.appendChild(statusBadge);

      const anchorsWrap = document.createElement('div');
      anchorsWrap.className = 'gap-q-anchors';
      item.anchorCardIds.forEach((aid) => {
        const aBtn = document.createElement('button');
        aBtn.type = 'button';
        aBtn.className = 'gap-anchor-btn';
        aBtn.textContent = `#${aid}`;
        aBtn.title = '点击跳转到该锚定实证卡';
        aBtn.addEventListener('click', () => jumpToCardById(aid));
        anchorsWrap.appendChild(aBtn);
      });
      metaRow.appendChild(anchorsWrap);
      body.appendChild(metaRow);

      const txt = document.createElement('div');
      txt.className = 'gap-q-text';
      txt.textContent = item.question;
      body.appendChild(txt);

      if (matchedRes) {
        if (matchedRes.resolutionNote) {
          const noteEl = document.createElement('div');
          noteEl.className = 'gap-resolution-note';
          noteEl.textContent = matchedRes.resolutionNote;
          body.appendChild(noteEl);
        }

        if (matchedRes.status === 'resolved' && Array.isArray(matchedRes.resolvedCardIds) && matchedRes.resolvedCardIds.length > 0) {
          const jumpRow = document.createElement('div');
          jumpRow.className = 'gap-jump-row';
          matchedRes.resolvedCardIds.forEach((rid) => {
            const jBtn = document.createElement('button');
            jBtn.type = 'button';
            jBtn.className = 'gap-jump-btn';
            jBtn.textContent = `查看 #${rid} →`;
            jBtn.addEventListener('click', () => jumpToCardById(rid));
            jumpRow.appendChild(jBtn);
          });
          body.appendChild(jumpRow);
        }

        if (matchedRes.status === 'confirmed_gap' && matchedRes.pico) {
          const picoBox = document.createElement('div');
          picoBox.className = 'gap-pico-box';
          const picoTitle = document.createElement('div');
          picoTitle.className = 'gap-pico-title';
          picoTitle.textContent = `PICO 草案：${matchedRes.pico.title || ''}`;
          const picoGrid = document.createElement('div');
          picoGrid.className = 'gap-pico-grid';
          [
            ['P(人群)', matchedRes.pico.population],
            ['I(干预)', matchedRes.pico.intervention],
            ['C(对照)', matchedRes.pico.comparison],
            ['O(结局)', matchedRes.pico.outcome]
          ].forEach(([lbl, val]) => {
            if (!val) return;
            const line = document.createElement('div');
            line.textContent = `${lbl}：${val}`;
            picoGrid.appendChild(line);
          });
          picoBox.appendChild(picoTitle);
          picoBox.appendChild(picoGrid);
          body.appendChild(picoBox);
        }
      }

      if (REPO_ISSUES_URL && (!matchedRes || matchedRes.status !== 'resolved')) {
        const issueRow = document.createElement('div');
        issueRow.className = 'gap-jump-row';
        const issueLink = document.createElement('a');
        issueLink.className = 'pool-mini-btn';
        issueLink.target = '_blank';
        issueLink.rel = 'noopener noreferrer';
        const qTitle = `[C2L 证据空白] ${item.question.slice(0, 64)}`;
        const qBody = [
          `### 锚定实证卡`,
          ...item.anchorCardIds.map((id) => `- #${id}`),
          '',
          `### 跨卡参数/时间窗追问`,
          item.question
        ].join('\n');
        issueLink.href = `${REPO_ISSUES_URL}?title=${encodeURIComponent(qTitle)}&body=${encodeURIComponent(qBody)}`;
        issueLink.textContent = '提交公共空白榜 ↗';
        issueRow.appendChild(issueLink);
        body.appendChild(issueRow);
      }

      const del = document.createElement('button');
      del.type = 'button';
      del.className = 'gap-q-del';
      del.textContent = '×';
      del.setAttribute('aria-label', '删除该跨卡疑问');
      del.addEventListener('click', () => {
        state.userState.gapQuestions = state.userState.gapQuestions.filter((g) => g.id !== item.id);
        saveUserState();
        renderGapQuestionsFold();
        updatePoolStats();
      });

      row.appendChild(body);
      row.appendChild(del);
      listEl.appendChild(row);
    });
  }

  function compileGapResearchBrief() {
    reconcileExternalDiskState({ projectTrees: true });
    const list = normalizeGapQuestions(state.userState.gapQuestions);
    if (list.length === 0) {
      return { markdown: '', count: 0 };
    }
    const cardMap = new Map(state.cards.map((c) => [c.id, c]));
    const lines = [];
    lines.push('# C2L 跨卡证据空白与科研开题简报');
    lines.push('');
    lines.push(`共整理 ${list.length} 项跨卡实证追问（含锚定现有文献 DOI 与离线 PICO 试验设计草案）：`);
    lines.push('');

    list.forEach((g, idx) => {
      const matched = matchGapResolution(g);
      const statusLabel = matched
        ? matched.status === 'resolved'
          ? '🟢 已回填实证卡'
          : '🟠 确认科研空白（可立项 PICO）'
        : '⚪ 待离线核验';
      lines.push(`## ${idx + 1}. ${g.question}`);
      lines.push(`- **核验状态**：${statusLabel}`);
      if (matched && matched.resolutionNote) {
        lines.push(`- **鉴真结论**：${matched.resolutionNote}`);
      }
      lines.push('- **锚定已有实证文献**：');
      g.anchorCardIds.forEach((aid) => {
        const cleanAid = toApoId(aid);
        const p = state.papersMap.get(cleanAid);
        const c = cardMap.get(resolveCanonicalCardId(cleanAid));
        if (p) {
          lines.push(`  - [#${p.id}] ${p.headline}（${p.journal || ''} | ${p.doiUrl || ''}）`);
        } else if (c) {
          const cp = getActivePaperForTree(c);
          lines.push(`  - [#${c.id}] ${c.headline}（代表文献 #${cp ? cp.id : ''} ${cp ? cp.journal || '' : ''} | ${cp ? cp.doiUrl || '' : ''}）`);
        } else {
          lines.push(`  - [#${aid}]`);
        }
      });

      if (matched && matched.status === 'resolved' && Array.isArray(matched.resolvedCardIds) && matched.resolvedCardIds.length > 0) {
        lines.push('- **已回填直接实证文献**：');
        matched.resolvedCardIds.forEach((rid) => {
          const cleanRid = toApoId(rid);
          const rp = state.papersMap.get(cleanRid);
          const rc = cardMap.get(resolveCanonicalCardId(cleanRid));
          if (rp) {
            lines.push(`  - [#${rp.id}] ${rp.headline} | 怎么测的：${rp.methodText || ''}（${rp.journal || ''} | ${rp.doiUrl || ''}）`);
          } else if (rc) {
            lines.push(`  - [#${rc.id}] ${rc.headline}`);
          } else {
            lines.push(`  - [#${rid}]`);
          }
        });
      }

      if (matched && matched.pico) {
        lines.push('- **PICO 微型试验开题草案**：');
        lines.push(`  - 题目：${matched.pico.title || ''}`);
        lines.push(`  - Population (人群)：${matched.pico.population || ''}`);
        lines.push(`  - Intervention (干预)：${matched.pico.intervention || ''}`);
        lines.push(`  - Comparison (对照)：${matched.pico.comparison || ''}`);
        lines.push(`  - Outcome (结局)：${matched.pico.outcome || ''}`);
      }
      if (matched && Array.isArray(matched.searchedQueries) && matched.searchedQueries.length > 0) {
        lines.push(`- **已核查检索式**：${matched.searchedQueries.map((q) => '`' + q + '`').join(' ; ')}`);
      }
      lines.push('');
    });

    return { markdown: lines.join('\n'), count: list.length };
  }

  function getActiveProfileTags() {
    return (state.userState.profileTags || []).filter((t) => t && t.active && t.text);
  }

  function renderProfileTags() {
    const listEl = $('profile-tag-list');
    if (!listEl) return;
    listEl.innerHTML = '';
    const tags = state.userState.profileTags || [];
    if (tags.length === 0) {
      const hint = document.createElement('span');
      hint.className = 'filter-label';
      hint.textContent = '暂无个人标签（可自由贴入近视度数、体质、环境等任意属性）';
      listEl.appendChild(hint);
      return;
    }
    tags.forEach((tag) => {
      const chip = document.createElement('span');
      chip.className = `profile-chip${tag.active ? ' active' : ''}`;

      const txt = document.createElement('span');
      txt.className = 'profile-chip-text';
      txt.textContent = tag.text;
      txt.title = tag.active ? '点击停用此状态' : '点击启用此状态';
      txt.addEventListener('click', () => {
        tag.active = !tag.active;
        saveUserState();
        renderProfileTags();
        updatePoolStats();
      });

      const del = document.createElement('button');
      del.type = 'button';
      del.className = 'profile-chip-del';
      del.textContent = '×';
      del.setAttribute('aria-label', `删除 ${tag.text}`);
      del.addEventListener('click', () => {
        state.userState.profileTags = (state.userState.profileTags || []).filter((x) => x.id !== tag.id);
        saveUserState();
        renderProfileTags();
        updatePoolStats();
      });

      chip.appendChild(txt);
      chip.appendChild(del);
      listEl.appendChild(chip);
    });
  }

  function addProfileTag(rawText) {
    const text = (rawText || '').trim();
    if (!text) return;
    if (!Array.isArray(state.userState.profileTags)) state.userState.profileTags = [];
    const existing = state.userState.profileTags.find((t) => t.text === text);
    if (existing) {
      existing.active = true;
    } else {
      state.userState.profileTags.push({
        id: 'PT_' + Date.now().toString(36) + '_' + Math.random().toString(36).slice(2, 6),
        text,
        active: true
      });
    }
    saveUserState();
    renderProfileTags();
    updatePoolStats();
  }

  function compileMarkdownPacket() {
    reconcileExternalDiskState({ projectTrees: true });
    const visible = getFilteredPoolCards();
    const selected = visible.filter((c) => state.checkedPoolIds.has(c.id));
    const selectedIdSet = new Set(selected.map((c) => c.id));
    const includeAbs = $('chk-include-abstracts').checked;
    const activeProfileTags = getActiveProfileTags();
    const conflictWarnings = detectPotentialConflicts(selected);
    const linkedGaps = normalizeGapQuestions(state.userState.gapQuestions).filter((g) =>
      g.anchorCardIds.some((id) => selectedIdSet.has(resolveCanonicalCardId(id)))
    );

    const lines = [];
    lines.push('# 命题证据树与同行评审文献参数汇总包（供个人笔记或外部 AI 交叉核查）');
    lines.push('');
    lines.push('## 1. 文献参数说明与交叉核查要求');
    lines.push('本数据包按「一卡一命题证据树 (`#TREE_xxx`)」聚合公开同行评审论文（`#APO_xxx`），完整保留主干共识、各条件分叉（剂量/时机/人群/基线/长短期）以及可核验的 `PMID` / `DOI` 与经费披露状态（仅作客观文献参数整理，非医疗处方或平台推荐）。');
    lines.push('若将本参数包交由外部 AI 进行日常高性价比排期或文献对比，请遵循以下准则：');
    lines.push('- **严格区分证据等级与经费背景**：将 `[主干实证]`（大样本 RCT 或干预荟萃共识根）与 `[前沿探索]`（尚无共识主干或探索级分支）严格区分，同时留意商业机构资助披露标签，每处引用须标注 `[#APO_xxx｜期刊·年份]`。');
    lines.push('- **交叉核对生理拮抗与半衰期冲突**：逐条核对原始实验剂量与时间窗，主动识别条目间的生理拮抗、吸收干扰或半衰期叠加冲突（如练后冷水浸泡钝化肌肥大信号、咖啡因半衰期影响夜间深睡等）。');
    lines.push('- **高性价比取舍**：优先识别零额外花费、每次耗时短、证据扎实的主干动作，并明确标出大规模试验显示无净获益的反面避坑项。');
    lines.push('- **证据空白探测**：若两项研究之间存在现有实验尚未覆盖的中间参数或时间窗断层，请在末尾单独列出 **`【证据空白提示】`**。');
    lines.push('- **排表回执代码块（可选，用于一键同步回本地卡片批注）**：若生成时间窗笔记，可在末尾附 ```json 代码块：`{"notes":[{"id":"TREE_xxx","note":"<=36字个人备忘"}],"gaps":[{"anchorCardIds":["TREE_xxx","TREE_yyy"],"question":"跨文献参数疑问"}]}`。');
    if (activeProfileTags.length > 0) {
      lines.push(`- **个体化动态适配要求**：请结合用户当前启用的个人状态标签（${activeProfileTags.map((t) => '`' + t.text + '`').join('、')}），针对性折算剂量、调整作息窗口或规避敏感风险。`);
    }
    if (conflictWarnings.length > 0) {
      lines.push('');
      lines.push('### ⚡ 编译器本地预检到的潜在冲突点（请 AI 重点核查错峰）');
      conflictWarnings.forEach((w) => lines.push(`- ${w}`));
    }
    lines.push('');

    if (linkedGaps.length > 0) {
      const cardMap = new Map(state.cards.map((c) => [c.id, c]));
      lines.push('## 【我重点追问的跨卡中间值 / 边界疑问】');
      lines.push('请结合底层英文原摘要实验参数与生理学机制，重点推演以下跨卡疑问的合理安全区间或试错边界：');
      linkedGaps.forEach((g, idx) => {
        lines.push(`${idx + 1}. **[${g.anchorCardIds.map((id) => '#' + resolveCanonicalCardId(id)).join(' × ')}]**：${g.question}`);
        const matched = matchGapResolution(g);
        if (matched) {
          if (matched.status === 'resolved' && Array.isArray(matched.resolvedCardIds) && matched.resolvedCardIds.length > 0) {
            const refNotes = matched.resolvedCardIds.map((rid) => {
              const rp = state.papersMap.get(toApoId(rid));
              if (rp) return `#${rp.id}(${rp.headline}｜DOI:${rp.doi})`;
              const rc = cardMap.get(resolveCanonicalCardId(rid));
              return rc ? `#${rc.id}(${rc.headline})` : `#${rid}`;
            }).join('、');
            lines.push(`   - [离线核验：已回填实证 ${refNotes} — ${matched.resolutionNote || ''}]`);
          } else {
            const picoHint = matched.pico && matched.pico.title ? `｜参考PICO草案：${matched.pico.title}` : '';
            lines.push(`   - [离线核验：确认文献空白 — ${matched.resolutionNote || ''}${picoHint}]`);
          }
        }
      });
      lines.push('');
    }

    const includedPapers = [];
    const seenPaperIds = new Set();

    lines.push(`## 2. 已选命题证据树清单（共 ${selected.length} 棵命题树）`);
    if (selected.length === 0) {
      lines.push('_（当前未勾选任何命题树，请在便签池勾选后重新导出）_');
    } else {
      selected.forEach((c, idx) => {
        const st = getItemState(c.id);
        const tagStr = (c.tags || []).join(' ');
        const cLane = normalizeLane(c.lane || c.tier);
        const pCnt = Number(c.paperCount || (c.allPaperIds || []).length || 1);
        const sgCnt = Number(c.sampleGroupCount || pCnt);
        const sgNote = sgCnt < pCnt ? `，源自 ${sgCnt} 组独立样本` : '';
        lines.push(`${idx + 1}. **[#${c.id}] [${cLane}｜聚合 ${pCnt} 篇实证${sgNote}] ${c.headline}**`);
        lines.push(`   - **场景与投入**：${tagStr} ｜ 成本：${c.costLabel || '—'} ｜ 涵盖人群：${(c.popCategories || [c.popCategory || '常规成人']).join('、')}`);
        if (c.root) {
          const basisStr = Array.isArray(c.root.basisPaperIds) && c.root.basisPaperIds.length > 0
            ? `（主干依据：${c.root.basisPaperIds.map((x) => '#' + x).join(', ')}）`
            : '';
          lines.push(`   - **主干短摘要**：${c.root.statement}${basisStr}`);
        } else {
          lines.push(`   - **探索实测概览（尚无共识主干）**：${c.exploreSummary || '—'}`);
        }
        const branches = Array.isArray(c.branches) ? c.branches : [];
        if (branches.length > 0) {
          lines.push(`   - **同族条件分支（全量 ${branches.length} 枝）**：`);
          branches.forEach((br) => {
            const commFlag = br.commercialDisclosed ? '｜含商业资助披露' : '';
            const pids = (br.paperIds || []).map((x) => '#' + x).join(', ');
            const bLbl = String(br.label || '').trim();
            const bDet = String(br.detail || '').trim();
            const bFull = (bLbl && bDet && !bDet.includes(bLbl)) ? `${bLbl} —— ${bDet}` : (bDet || bLbl);
            lines.push(`     - [${br.axisTag || '分支'}｜${br.branchTier || '实证'}${commFlag}] ${bFull} （${br.designBadge || ''}${pids ? ' · ' + pids : ''}）`);
          });
        }
        if (st.note && st.note.trim()) {
          lines.push(`   - **个人批注 / 既有偏好**：${st.note.trim()}`);
        }

        (c.allPaperIds || []).forEach((pid) => {
          if (!seenPaperIds.has(pid) && state.papersMap.has(pid)) {
            seenPaperIds.add(pid);
            includedPapers.push({ treeId: c.id, paper: state.papersMap.get(pid) });
          }
        });
      });
    }
    lines.push('');

    if (includeAbs && includedPapers.length > 0) {
      lines.push(`## 3. 底层原始英文实验摘要库（共 ${includedPapers.length} 篇独立文献 · 供核对精确剂量、样本与统计学边界）`);
      includedPapers.forEach(({ treeId, paper: p }) => {
        const pmidPart = p.pmid ? ` | PMID: ${p.pmid}` : '';
        const oaPart = p.isOpenAccess ? 'Open Access' : 'Indexed Abstract';
        const fundPart = p.funding && p.funding.badge ? ` | Funding: ${p.funding.badge}` : '';
        lines.push(`### [#${p.id} · 所属 #${treeId}] ${p.enTitle}`);
        lines.push(`- **Provenance**: ${p.enAuthors || 'Authors'} | ${p.journal || ''} | Study: ${p.designBadge || p.sampleBadge || ''}${fundPart} | ${oaPart}${pmidPart} | ${p.doiUrl || ''}`);
        lines.push(`- **Abstract**: ${p.enAbstract || ''}`);
        lines.push('');
      });
    }

    lines.push('---');
    lines.push('## 4. 用户个体状态基线与排表前提：');
    if (activeProfileTags.length > 0) {
      lines.push(`- **已启用个人状态与目标标签**：${activeProfileTags.map((t) => t.text).join(' | ')}`);
    } else {
      lines.push('- **默认个体基线**：当前未额外指定特殊限制标签，请按「无重大慢性病与药物冲突的常规成年人日常作息」整理，并在开头用 1-2 句话提醒需自行核对排除的基础生理禁忌（如血压、胃肠耐受、孕哺或用药交互）。');
    }
    lines.push('');

    return {
      markdown: lines.join('\n'),
      selectedCount: selected.length
    };
  }

  function updatePoolStats() {
    const poolAll = getPoolCards();
    const visible = getFilteredPoolCards();
    const fStats = $('folder-stats');
    if (fStats) {
      fStats.textContent = visible.length === poolAll.length
        ? `共收藏 ${poolAll.length} 张实证卡`
        : `当前筛选 ${visible.length} / ${poolAll.length} 张`;
    }
    if (state.poolMode === 'lab') {
      const { markdown, selectedCount } = compileMarkdownPacket();
      const charLen = markdown.length;
      const tokens = estimateTokens(markdown);
      $('pool-stats').textContent = `已选 ${selectedCount} 条 · ${charLen.toLocaleString()} 字 · 约 ${tokens.toLocaleString()} tokens`;
      const copyBtn = $('btn-copy-md');
      const copyPrevBtn = $('btn-copy-from-preview');
      if (selectedCount > 0 && charLen > SINGLE_MD_BUNDLE_LIMIT) {
        if (copyBtn) copyBtn.textContent = '🗜 超12万字 · 自动分卷 .zip';
        if (copyPrevBtn) copyPrevBtn.textContent = '🗜 超12万字 · 自动分卷 .zip';
      } else if (selectedCount > 0 && charLen > IME_PASTE_SAFE_LIMIT) {
        if (copyBtn) copyBtn.textContent = '📦 超4500字 · 自动打包 .md';
        if (copyPrevBtn) copyPrevBtn.textContent = '📦 超4500字 · 自动打包 .md';
      } else {
        if (copyBtn) copyBtn.textContent = '复制文献参数包';
        if (copyPrevBtn) copyPrevBtn.textContent = '复制全部文本';
      }
      refreshGapTriggerState();
    } else {
      const selectedCount = visible.filter((c) => state.checkedPoolIds.has(c.id)).length;
      $('pool-stats').textContent = `已选 ${selectedCount} 条`;
      refreshGapTriggerState();
    }
  }

  // Proposal A: Parse AI Schedule Receipt (supports pasting full AI Markdown response or raw JSON)
  function extractReceiptPayload(rawText) {
    const text = String(rawText || '').trim();
    if (!text) return null;

    const candidates = [];
    const fenceRe = /```(?:json)?\s*([\s\S]*?)```/gi;
    let match;
    while ((match = fenceRe.exec(text)) !== null) {
      if (match[1] && (match[1].includes('TREE_') || match[1].includes('APO_') || match[1].includes('PUB_'))) {
        candidates.push(match[1].trim());
      }
    }
    // Try fenced blocks from last to first (receipt is placed at the end of AI response)
    candidates.reverse();
    candidates.push(text);

    // Fallback: extract outermost JSON object or array mentioning APO_
    const firstBrace = text.indexOf('{');
    const lastBrace = text.lastIndexOf('}');
    if (firstBrace !== -1 && lastBrace > firstBrace) {
      candidates.push(text.slice(firstBrace, lastBrace + 1));
    }
    const firstBracket = text.indexOf('[');
    const lastBracket = text.lastIndexOf(']');
    if (firstBracket !== -1 && lastBracket > firstBracket) {
      candidates.push(text.slice(firstBracket, lastBracket + 1));
    }

    for (const snippet of candidates) {
      try {
        const parsed = JSON.parse(snippet);
        if (Array.isArray(parsed)) {
          return { notes: parsed, gaps: [] };
        }
        if (parsed && typeof parsed === 'object' && (Array.isArray(parsed.notes) || Array.isArray(parsed.gaps))) {
          return {
            notes: Array.isArray(parsed.notes) ? parsed.notes : [],
            gaps: Array.isArray(parsed.gaps) ? parsed.gaps : []
          };
        }
      } catch {
        // continue trying next candidate
      }
    }
    return null;
  }

  function parseAndApplyAiReceipt(rawText) {
    const payload = extractReceiptPayload(rawText);
    if (!payload) {
      return { ok: false, updatedNotes: 0, addedGaps: 0 };
    }
    const prevStateJson = JSON.stringify(state.userState);
    const prevSyncPrimary = lastSyncedPrimaryRaw;
    const prevSyncLegacy = lastSyncedLegacyRaw;
    const prevChecked = new Set(state.checkedPoolIds);
    reconcileExternalDiskState({ projectTrees: true });
    const cardMap = new Map(state.cards.map((c) => [c.id, c]));
    let updatedNotes = 0;
    let addedGaps = 0;

    payload.notes.forEach((entry) => {
      if (!entry || typeof entry !== 'object') return;
      const rawId = toApoId(String(entry.id || entry.cardId || '').trim().replace(/^#/, ''));
      const cid = resolveCanonicalCardId(rawId);
      const note = String(entry.note || '').trim().slice(0, 120);
      if (!cardMap.has(cid) || !note) return;
      if (rawId.startsWith('APO_') && state.papersMap.has(rawId)) {
        const prevP = getItemState(rawId);
        const mergedPNote = mergeNoteStrings(note, prevP.note || '');
        const pPatch = prevP.vote === -1 ? { note: mergedPNote, inPool: true, vote: 0 } : { note: mergedPNote, inPool: true };
        patchItemState(rawId, pPatch, false, { skipSave: true });
      }
      const prevT = getItemState(cid);
      const mergedTNote = mergeNoteStrings(note, prevT.note || '');
      const tPatch = prevT.vote === -1 ? { note: mergedTNote, inPool: true, vote: 0 } : { note: mergedTNote, inPool: true };
      patchItemState(cid, tPatch, true, { skipSave: true });
      state.checkedPoolIds.add(cid);
      updatedNotes += 1;
    });

    if (!Array.isArray(state.userState.gapQuestions)) state.userState.gapQuestions = [];
    const existingGapKeys = new Set(
      state.userState.gapQuestions.map((g) => normalizeQuestionText(g.question))
    );

    payload.gaps.forEach((g) => {
      if (!g || typeof g !== 'object') return;
      const question = String(g.question || g.gapQuestion || '').trim().slice(0, 120);
      const anchors = Array.isArray(g.anchorCardIds)
        ? Array.from(
            new Set(
              g.anchorCardIds
                .map((x) => resolveCanonicalCardId(x))
                .filter((id) => cardMap.has(id))
            )
          )
        : [];
      const qKey = normalizeQuestionText(question);
      if (!question || anchors.length === 0 || existingGapKeys.has(qKey)) return;
      existingGapKeys.add(qKey);
      const nextNum = state.userState.gapQuestions.length + 1;
      state.userState.gapQuestions.unshift({
        id: 'GAP_' + String(nextNum).padStart(2, '0') + '_' + Date.now().toString(36).toUpperCase().slice(-4),
        anchorCardIds: anchors,
        question,
        createdAt: Date.now()
      });
      addedGaps += 1;
    });

    if (updatedNotes === 0 && addedGaps === 0) {
      return { ok: false, updatedNotes: 0, addedGaps: 0 };
    }
    if (!saveUserState()) {
      state.userState = JSON.parse(prevStateJson);
      lastSyncedPrimaryRaw = prevSyncPrimary;
      lastSyncedLegacyRaw = prevSyncLegacy;
      state.checkedPoolIds = prevChecked;
      return { ok: false, error: 'quota', updatedNotes: 0, addedGaps: 0 };
    }
    if ($('pool-sheet').classList.contains('open')) {
      renderPoolSheet();
    }
    renderCurrentCard(false);
    return { ok: true, updatedNotes, addedGaps };
  }

  // Proposal C: Full-Pack Instant Search across all Evidence Trees AND constituent APO_ papers
  function searchAllCards(rawQuery, limit = 25) {
    const q = String(rawQuery || '').trim().toLowerCase();
    if (!q) return { total: 0, hits: [] };
    const terms = q.split(/\s+/).filter(Boolean);
    const scored = [];

    for (const c of state.cards) {
      const idStr = (c.id || '').toLowerCase();
      const hlStr = (c.headline || '').toLowerCase();
      const tagStr = (c.tags || []).join(' ').toLowerCase();
      const tBlob = `${c.costLabel || ''} ${(c.popCategories || []).join(' ')} ${treeBlob(c)}`.toLowerCase();
      const papersList = (c.allPaperIds || []).map((pid) => state.papersMap.get(pid)).filter(Boolean);
      const papersIdBlob = papersList.map((p) => `${p.id || ''} ${p.pmid || ''} ${p.doi || ''}`).join(' ').toLowerCase();
      const papersTextBlob = papersList
        .map((p) => `${p.headline || ''} ${p.methodText || ''} ${p.resultText || ''} ${p.enTitle || ''} ${p.journal || ''}`)
        .join(' ')
        .toLowerCase();
      const fullBlob = `${idStr} ${normalizeLane(c.lane || c.tier).toLowerCase()} ${hlStr} ${tagStr} ${tBlob} ${papersIdBlob} ${papersTextBlob}`;

      if (!terms.every((t) => fullBlob.includes(t))) continue;

      let score = Math.min(5, Number(c.citedCount || 0) / 200);
      for (const t of terms) {
        if (idStr.includes(t) || papersIdBlob.includes(t)) score += 100;
        if (hlStr.includes(t)) score += 20;
        if (tagStr.includes(t)) score += 10;
        if (tBlob.includes(t) || papersTextBlob.includes(t)) score += 5;
      }
      scored.push({ card: c, score });
    }

    scored.sort((a, b) => b.score - a.score);
    return {
      total: scored.length,
      hits: scored.slice(0, limit).map((x) => x.card)
    };
  }

  function renderGlobalSearch() {
    const inp = $('input-global-search');
    const metaEl = $('global-search-meta');
    const resEl = $('global-search-results');
    if (!inp || !metaEl || !resEl) return;

    const q = inp.value.trim();
    resEl.innerHTML = '';
    if (!q) {
      metaEl.textContent = `输入中英文关键词/PMID/DOI，毫秒级检索全部 ${state.cards.length} 棵命题树（涵盖 ${state.papersMap.size} 篇实证文献）`;
      return;
    }

    const { total, hits } = searchAllCards(q, 25);
    metaEl.textContent = total === 0
      ? `未找到匹配「${q}」的命题树`
      : `共找到 ${total} 棵匹配命题树${total > hits.length ? `（展示前 ${hits.length} 棵）` : ''}`;

    hits.forEach((card) => {
      const st = getItemState(card.id);
      const cLane = normalizeLane(card.lane || card.tier);
      const item = document.createElement('div');
      item.className = 'search-hit-item';

      const top = document.createElement('div');
      top.className = 'pool-item-top';
      const tier = document.createElement('span');
      tier.className = `badge ${cLane === '前沿探索' ? 'badge-explore' : 'badge-robust'}`;
      tier.textContent = cLane;
      const dSpan = document.createElement('span');
      dSpan.className = 'badge badge-design';
      const pCnt = Number(card.paperCount || 1);
      dSpan.textContent = pCnt > 1 ? `聚合 ${pCnt} 篇` : (card.designBadge || '实证');
      const cidBtn = document.createElement('button');
      cidBtn.type = 'button';
      cidBtn.className = 'pool-item-id';
      cidBtn.textContent = `#${card.id}`;
      cidBtn.addEventListener('click', () => jumpToCardById(card.id));
      top.appendChild(tier);
      top.appendChild(dSpan);
      top.appendChild(cidBtn);
      if (st.vote === -1) {
        const dimBadge = document.createElement('span');
        dimBadge.className = 'tag-pill';
        dimBadge.textContent = '已折叠';
        top.appendChild(dimBadge);
      }
      (card.tags || []).forEach((t) => {
        const tp = document.createElement('span');
        tp.className = 'tag-pill';
        tp.textContent = t;
        top.appendChild(tp);
      });

      const hl = document.createElement('div');
      hl.className = 'pool-item-headline';
      hl.textContent = card.headline;

      const proto = document.createElement('div');
      proto.className = 'search-hit-proto';
      proto.textContent = card.root
        ? `主干：${card.root.statement}`
        : `探索概览：${card.exploreSummary || ''}`;

      const actions = document.createElement('div');
      actions.className = 'pool-item-actions';

      const viewBtn = document.createElement('button');
      viewBtn.type = 'button';
      viewBtn.className = 'pool-mini-btn';
      viewBtn.textContent = '查看命题树';
      viewBtn.addEventListener('click', () => jumpToCardById(card.id));

      const expBtn = document.createElement('button');
      expBtn.type = 'button';
      expBtn.className = 'pool-mini-btn share-mini-btn';
      expBtn.textContent = '📤 导卡片';
      expBtn.addEventListener('click', () => openSingleExportModal(card.id));

      const poolBtn = document.createElement('button');
      poolBtn.type = 'button';
      poolBtn.className = 'pool-mini-btn';
      poolBtn.textContent = st.inPool ? '★ 已入池' : '☆ 入池';
      poolBtn.addEventListener('click', () => {
        const cur = getItemState(card.id);
        const nextPool = !cur.inPool;
        const sPatch = (nextPool && cur.vote === -1)
          ? { inPool: nextPool, vote: 0 }
          : { inPool: nextPool };
        patchItemState(card.id, sPatch, nextPool);
        if (nextPool) {
          state.checkedPoolIds.add(card.id);
          recordBehavior(card, 2.0);
          if (cur.vote === -1) rebuildQueue(currentCard()?.id || null);
        } else {
          state.checkedPoolIds.delete(card.id);
        }
        renderGlobalSearch();
        renderPoolSheet();
        renderCurrentCard(false);
      });

      actions.appendChild(viewBtn);
      actions.appendChild(expBtn);
      actions.appendChild(poolBtn);

      item.appendChild(top);
      item.appendChild(hl);
      item.appendChild(proto);
      item.appendChild(actions);
      resEl.appendChild(item);
    });
  }

  function renderTagChips() {
    const container = $('pool-tag-chips');
    container.innerHTML = '';
    ALLOWED_TAGS.forEach((tag) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = `tag-chip${state.selectedPoolTags.has(tag) ? ' active' : ''}`;
      btn.textContent = tag;
      btn.addEventListener('click', () => {
        if (state.selectedPoolTags.has(tag)) {
          state.selectedPoolTags.delete(tag);
        } else {
          state.selectedPoolTags.add(tag);
        }
        // Check all newly matched items by default (命中项默认勾选)
        const visible = getFilteredPoolCards();
        visible.forEach((c) => state.checkedPoolIds.add(c.id));
        renderPoolSheet();
      });
      container.appendChild(btn);
    });
  }

  function setPoolMode(mode) {
    const nextMode = mode === 'lab' ? 'lab' : 'folder';
    state.poolMode = nextMode;
    const sheet = $('pool-sheet');
    if (sheet) sheet.setAttribute('data-pool-mode', nextMode);
    const titleEl = $('pool-sheet-title');
    if (titleEl) {
      titleEl.textContent = nextMode === 'lab' ? 'AI 排表与边界冲突核查' : '我的实证收藏夹';
    }
    const fBtn = $('btn-pool-mode-folder');
    const lBtn = $('btn-pool-mode-lab');
    if (fBtn) {
      fBtn.classList.toggle('active', nextMode === 'folder');
      fBtn.setAttribute('aria-selected', String(nextMode === 'folder'));
    }
    if (lBtn) {
      lBtn.classList.toggle('active', nextMode === 'lab');
      lBtn.setAttribute('aria-selected', String(nextMode === 'lab'));
    }
    if (nextMode === 'lab' && state.checkedPoolIds.size === 0) {
      getPoolCards().forEach((c) => state.checkedPoolIds.add(c.id));
    }
    renderPoolSheet();
  }

  function renderDismissedFold() {
    const fold = $('dismissed-fold');
    const summary = $('dismissed-summary');
    const listEl = $('dismissed-list');
    if (!fold || !summary || !listEl) return;

    const dismissed = state.cards
      .filter((c) => getItemState(c.id).vote === -1)
      .sort((a, b) => Number(getItemState(b.id).updatedAt || 0) - Number(getItemState(a.id).updatedAt || 0));

    if (dismissed.length === 0) {
      fold.classList.add('hidden');
      fold.removeAttribute('open');
      listEl.innerHTML = '';
      return;
    }

    fold.classList.remove('hidden');
    summary.textContent = `已折叠 / 略过 (${dismissed.length})`;
    listEl.innerHTML = '';

    dismissed.forEach((card) => {
      const row = document.createElement('div');
      row.className = 'dismissed-item';

      const title = document.createElement('div');
      title.className = 'dismissed-item-title';
      const shortCode = String(card.id || '').replace(/^(TREE_|APO_)/, '').slice(0, 4);
      title.textContent = `#${shortCode} · ${card.headline}`;
      title.title = card.headline;

      const actions = document.createElement('div');
      actions.className = 'dismissed-item-actions';

      const viewBtn = document.createElement('button');
      viewBtn.type = 'button';
      viewBtn.className = 'pool-mini-btn';
      viewBtn.textContent = '查看';
      viewBtn.addEventListener('click', () => jumpToCardById(card.id));

      const restoreBtn = document.createElement('button');
      restoreBtn.type = 'button';
      restoreBtn.className = 'pool-mini-btn';
      restoreBtn.textContent = '恢复';
      restoreBtn.addEventListener('click', () => {
        patchItemState(card.id, { vote: 0 }, false);
        if (state.userState.boostedCardIds) {
          delete state.userState.boostedCardIds[card.id];
          saveUserState();
        }
        rebuildQueue(currentCard()?.id || null);
        renderPoolSheet();
        renderCurrentCard(false);
        showToast('已恢复回主流');
      });

      actions.appendChild(viewBtn);
      actions.appendChild(restoreBtn);
      row.appendChild(title);
      row.appendChild(actions);
      listEl.appendChild(row);
    });
  }

  function renderPoolSheet() {
    renderTagChips();
    renderDismissedFold();
    if (state.poolMode === 'lab') {
      renderProfileTags();
      renderGapQuestionsFold();
    }
    const poolAll = getPoolCards();
    const emptyEl = $('pool-empty-state');
    const listEl = $('pool-list');
    listEl.innerHTML = '';

    const ctaBtn = $('btn-go-ai-lab');
    if (ctaBtn) {
      ctaBtn.textContent = poolAll.length > 0
        ? `🧪 把这 ${poolAll.length} 张卡片交给外部 AI 排表 / 核查冲突 →`
        : '🧪 进入 AI 排表与经典冲突实验室 →';
    }

    if (poolAll.length === 0) {
      emptyEl.classList.remove('hidden');
      updatePoolStats();
      return;
    }
    emptyEl.classList.add('hidden');

    const visible = getFilteredPoolCards();
    if (visible.length === 0) {
      const emptyFilter = document.createElement('p');
      emptyFilter.className = 'empty-desc';
      emptyFilter.textContent = '当前档位或标签并集下没有匹配的便签卡片，请调整上方筛选条件。';
      listEl.appendChild(emptyFilter);
      updatePoolStats();
      return;
    }

    visible.forEach((card) => {
      const st = getItemState(card.id);
      const row = document.createElement('div');
      row.className = 'pool-item';

      const chk = document.createElement('input');
      chk.type = 'checkbox';
      chk.className = 'pool-item-chk';
      chk.setAttribute('data-lab-only', 'true');
      chk.checked = state.checkedPoolIds.has(card.id);
      chk.addEventListener('change', () => {
        state.pendingGapAnchorOverride = null;
        if (chk.checked) state.checkedPoolIds.add(card.id);
        else state.checkedPoolIds.delete(card.id);
        updatePoolStats();
      });

      const body = document.createElement('div');
      body.className = 'pool-item-body';

      const top = document.createElement('div');
      top.className = 'pool-item-top';
      const cLane = normalizeLane(card.lane || card.tier);
      const tier = document.createElement('span');
      tier.className = `badge ${cLane === '前沿探索' ? 'badge-explore' : 'badge-robust'}`;
      tier.textContent = cLane;
      const dSpan = document.createElement('span');
      dSpan.className = 'badge badge-design';
      const pCnt = Number(card.paperCount || 1);
      dSpan.textContent = pCnt > 1 ? `聚合 ${pCnt} 篇` : (card.designBadge || '实证');
      const cidSpan = document.createElement('button');
      cidSpan.type = 'button';
      cidSpan.className = 'pool-item-id';
      cidSpan.textContent = `#${card.id}`;
      cidSpan.title = '点击返回主视图查看此命题树';
      cidSpan.addEventListener('click', () => jumpToCardById(card.id));
      top.appendChild(tier);
      top.appendChild(dSpan);
      top.appendChild(cidSpan);
      (card.tags || []).forEach((t) => {
        const tp = document.createElement('span');
        tp.className = 'tag-pill';
        tp.textContent = t;
        top.appendChild(tp);
      });

      const hl = document.createElement('div');
      hl.className = 'pool-item-headline';
      hl.textContent = card.headline;

      body.appendChild(top);
      body.appendChild(hl);

      const digestTxt = card.root ? card.root.statement : (card.exploreSummary || card.resultText || '');
      if (state.poolMode === 'folder' && digestTxt) {
        const dig = document.createElement('div');
        dig.className = 'pool-item-digest';
        const brLen = Array.isArray(card.branches) ? card.branches.length : 0;
        dig.textContent = `${card.root ? '主干：' : '探索：'}${digestTxt}${brLen > 0 ? `（含 ${brLen} 条条件分支）` : ''}`;
        body.appendChild(dig);
      }

      if (st.note && st.note.trim()) {
        const noteEl = document.createElement('div');
        noteEl.className = 'pool-item-note';
        noteEl.textContent = `批注：${st.note.trim()}`;
        body.appendChild(noteEl);
      }

      const actions = document.createElement('div');
      actions.className = 'pool-item-actions';

      const viewBtn = document.createElement('button');
      viewBtn.type = 'button';
      viewBtn.className = 'pool-mini-btn';
      viewBtn.textContent = '查看原卡';
      viewBtn.addEventListener('click', () => jumpToCardById(card.id));

      const shareBtn = document.createElement('button');
      shareBtn.type = 'button';
      shareBtn.className = 'pool-mini-btn share-mini-btn';
      shareBtn.textContent = '📤 导卡片';
      shareBtn.addEventListener('click', () => openSingleExportModal(card.id));

      const editBtn = document.createElement('button');
      editBtn.type = 'button';
      editBtn.className = 'pool-mini-btn';
      editBtn.textContent = st.note ? '改批注' : '+批注';
      editBtn.addEventListener('click', () => openNoteModal(card.id));

      const rmBtn = document.createElement('button');
      rmBtn.type = 'button';
      rmBtn.className = 'pool-mini-btn';
      rmBtn.textContent = '移出';
      rmBtn.addEventListener('click', () => {
        patchItemState(card.id, { inPool: false }, false);
        state.checkedPoolIds.delete(card.id);
        renderPoolSheet();
        renderCurrentCard(false);
      });

      actions.appendChild(viewBtn);
      actions.appendChild(shareBtn);
      actions.appendChild(editBtn);
      actions.appendChild(rmBtn);
      body.appendChild(actions);

      row.appendChild(chk);
      row.appendChild(body);
      listEl.appendChild(row);
    });

    updatePoolStats();
  }

  function openPoolSheet(initialMode = 'folder') {
    clearTimeout(state.exposureTimer);
    const pool = getPoolCards();
    if (state.checkedPoolIds.size === 0 && pool.length > 0) {
      pool.forEach((c) => state.checkedPoolIds.add(c.id));
    }
    const sheet = $('pool-sheet');
    sheet.classList.add('open');
    sheet.setAttribute('aria-hidden', 'false');
    setPoolMode(initialMode === 'lab' ? 'lab' : 'folder');
  }

  function closePoolSheet() {
    const sheet = $('pool-sheet');
    sheet.classList.remove('open');
    sheet.setAttribute('aria-hidden', 'true');
  }

  // Single-Card Structured Source Packet Generator (optimized for DeepSeek / AI comprehension & web retrieval)
  function getCardDeepLinkUrl(cardId, treeContextId = null) {
    const base = window.location.origin && window.location.origin !== 'null'
      ? `${window.location.origin}${window.location.pathname}`
      : 'https://chendechuan117-create.github.io/paper-cards-pwa/';
    const extraTree = (treeContextId && String(cardId || '').startsWith('APO_'))
      ? `&tree=${encodeURIComponent(treeContextId)}`
      : '';
    return `${base}?card=${encodeURIComponent(cardId)}${extraTree}`;
  }

  function compileSingleCardPacket(rawCardOrId, includePrompt = true, scopeOverride = null) {
    reconcileExternalDiskState({ projectTrees: true });
    let rawClean = '';
    let card = null;
    if (typeof rawCardOrId === 'string') {
      rawClean = toApoId(rawCardOrId.trim().replace(/^#/, ''));
      const canonId = resolveCanonicalCardId(rawClean);
      card = state.cards.find((c) => c.id === canonId) || null;
    } else if (rawCardOrId && typeof rawCardOrId === 'object') {
      if (String(rawCardOrId.id || '').startsWith('TREE_')) {
        card = rawCardOrId;
      } else if (rawCardOrId.id) {
        rawClean = toApoId(rawCardOrId.id);
        card = state.cards.find((c) => c.id === resolveCanonicalCardId(rawClean)) || null;
      }
    }
    if (!card) return { markdown: '', tokens: 0, card: null, paperCount: 0 };

    const scope = scopeOverride || state.singleExportScope || 'tree';
    const st = getItemState(card.id);
    const cLane = normalizeLane(card.lane || card.tier);
    const cardMap = new Map(state.cards.map((c) => [c.id, c]));
    const activeProfileTags = getActiveProfileTags();

    const allPapers = (card.allPaperIds || [])
      .map((pid) => state.papersMap.get(pid))
      .filter(Boolean);

    // Determine active single paper when scope === 'paper'
    let targetPaper = null;
    if (rawClean.startsWith('APO_') && state.papersMap.has(rawClean)) {
      targetPaper = state.papersMap.get(rawClean);
    } else if (state.singleExportPaperId && (card.allPaperIds || []).includes(state.singleExportPaperId)) {
      targetPaper = state.papersMap.get(state.singleExportPaperId);
    } else {
      targetPaper = getActivePaperForTree(card) || allPapers[0] || null;
    }

    const lines = [];

    if (scope === 'paper' && targetPaper) {
      const p = targetPaper;
      const pSt = getItemState(p.id);
      const isPreprint = String(p.doi || '').toLowerCase().startsWith('10.1101/') || String(p.designBadge || '').includes('预印本');
      const doiUrl = p.doiUrl || (p.doi ? `https://doi.org/${p.doi}` : '');
      const pmidUrl = p.pmid ? `https://pubmed.ncbi.nlm.nih.gov/${p.pmid}/` : '';
      const citedNum = Number(p.citedCount || 0);
      const oaLabel = p.isOpenAccess ? 'Open Access 开放获取' : '期刊索引摘要';
      const searchKey = `"${p.enTitle || p.headline}"${p.doi ? ' ' + p.doi : (p.pmid ? ' PMID ' + p.pmid : '')}`;

      lines.push(`# 单篇实证文献资料卡 [#${p.id}]（所属命题树 #${card.id}）`);
      lines.push(`> **核心发现摘录**：${p.headline}`);
      lines.push('');
      lines.push('## 1. 原文溯源与联网检索地址（供检索全文核验）');
      lines.push(`- **英文原题 (Exact Title)**：${p.enTitle || '—'}`);
      lines.push(`- **作者与发表来源**：${p.enAuthors || 'Authors'} ｜ *${p.journal || 'Academic Journal'}*${isPreprint ? ' [预印本]' : ''}`);
      lines.push(`- **研究设计与经费披露**：${normalizeLane(p.lane || p.tier)} · ${p.designBadge || '实证研究'} · 经费：${p.funding?.badge || '公开库未录经费披露'} · 入库被引 ${citedNum} 次 · ${oaLabel}`);
      lines.push(`- **受试人群与样本**：${p.popCategory || '常规成人'}（${p.popBadge || '—'}） ｜ 场景：${(card.tags || []).join('、')}`);
      if (doiUrl) lines.push(`- **DOI 原文地址**：${doiUrl}${p.doi ? ` （DOI: \`${p.doi}\`）` : ''}`);
      if (pmidUrl) lines.push(`- **PubMed 官方档案**：${pmidUrl} （PMID: \`${p.pmid}\`）`);
      lines.push(`- **精确联网检索串**：\`${searchKey}\``);
      lines.push(`- **卡片回溯链接**：${getCardDeepLinkUrl(p.id, card.id)}`);
      lines.push('');
      lines.push('## 2. 卡片结构化实验提炼');
      lines.push(`- **怎么测的**：${p.methodText || '—'}`);
      lines.push(`- **实测结果**：${p.resultText || '—'}`);
      lines.push(`- **原文披露边界**：${p.caveatNote || '学术文献客观参数摘录，非医疗或行动建议'}`);
      const ownTag = `[#${p.id.slice(4, 8)}]`;
      const siblingNotes = new Set();
      (card.allPaperIds || []).forEach((sibId) => {
        if (sibId === p.id) return;
        for (const sSeg of splitNoteSegments(getItemState(sibId).note)) {
          if (sSeg) siblingNotes.add(sSeg);
        }
      });
      const singleNoteSegs = [];
      for (const seg of splitNoteSegments(pSt.note)) {
        if (seg && !singleNoteSegs.includes(seg)) singleNoteSegs.push(seg);
      }
      for (const tSeg of splitNoteSegments(st.note)) {
        if (!tSeg) continue;
        if (tSeg.startsWith(ownTag)) {
          const stripped = tSeg.slice(ownTag.length).trim();
          if (stripped && !singleNoteSegs.includes(stripped)) singleNoteSegs.push(stripped);
        } else if (!/^\[#[0-9A-Za-z]{4}\]/.test(tSeg) && !siblingNotes.has(tSeg)) {
          if (!singleNoteSegs.includes(tSeg)) singleNoteSegs.push(tSeg);
        }
      }
      const combinedNote = singleNoteSegs.join(' ｜ ');
      if (combinedNote) {
        lines.push(`- **我的个人批注**：${combinedNote}`);
      }
      lines.push('');
      lines.push('## 3. 英文原始实验摘要全文 (Original Abstract)');
      lines.push(p.enAbstract || '（当前条目无英文摘要正文，请通过上方 DOI / PubMed 地址联网调阅原文）');
      lines.push('');
    } else {
      // Full untruncated Evidence Tree export (default)
      const pCnt = Number(card.paperCount || allPapers.length || 1);
      const sgCnt = Number(card.sampleGroupCount || pCnt);
      const sgNote = sgCnt < pCnt ? `（源自 ${sgCnt} 组独立受试样本，同队列拆篇不重复累加权重）` : '';

      lines.push(`# 命题实证证据树资料包 [#${card.id}]`);
      lines.push(`> **命题核心结论**：${card.headline}`);
      lines.push(`- **证据分栏与规模**：${cLane} ｜ 纳入独立论文 ${pCnt} 篇${sgNote}`);
      lines.push(`- **日常投入与场景**：${card.costLabel || '—'} ｜ 场景：${(card.tags || []).join('、')} ｜ 涵盖人群：${(card.popCategories || [card.popCategory || '常规成人']).join('、')}`);
      lines.push(`- **命题树回溯链接**：${getCardDeepLinkUrl(card.id)}`);
      lines.push('');

      lines.push(`## 1. 主干短摘要与全量条件分支树（共 ${(card.branches || []).length} 条分支 · 未截断）`);
      if (card.root) {
        const indepStr = card.strictIndepRoot ? '｜🏛 公共科研经费主干' : '';
        const basisStr = Array.isArray(card.root.basisPaperIds) && card.root.basisPaperIds.length > 0
          ? `（依据文献：${card.root.basisPaperIds.map((x) => '#' + x).join(', ')}）`
          : '';
        lines.push(`- **主干共识（${card.root.scope || '常规成人'}${indepStr}）**：${card.root.statement}${basisStr}`);
      } else {
        lines.push(`- **⚠️ 探索实测概览（尚无大样本共识主干）**：${card.exploreSummary || '—'}`);
      }
      (card.branches || []).forEach((br, idx) => {
        const commStr = br.commercialDisclosed ? ' · 原文披露商业资助/厂商署名' : '';
        const pids = (br.paperIds || []).map((x) => '#' + x).join(', ');
        const bLbl = String(br.label || '').trim();
        const bDet = String(br.detail || '').trim();
        const bFull = (bLbl && bDet && !bDet.includes(bLbl)) ? `${bLbl} —— ${bDet}` : (bDet || bLbl);
        lines.push(`- **分支 ${idx + 1} [${br.axisTag || '条件分叉'} · ${br.branchTier || '实证'}${commStr}]**（${br.designBadge || ''}${pids ? '｜' + pids : ''}）：${bFull}`);
      });
      if (st.note && st.note.trim()) {
        lines.push(`- **我的个人批注**：${st.note.trim()}`);
      }
      lines.push('');

      const foils = Array.isArray(card.foils) ? card.foils : [];
      if (foils.length > 0) {
        lines.push('## 2. 库内跨命题树边界对照');
        foils.forEach((f) => {
          const fc = cardMap.get(resolveCanonicalCardId(f.withId));
          if (fc) {
            lines.push(`- **[${f.rel || '跨树对照'}] [#${fc.id}]**：${fc.headline} — ${f.caption || ''}`);
          }
        });
        lines.push('');
      }

      lines.push(`## 3. 纳入文献溯源地址与原始英文摘要全文（共 ${allPapers.length} 篇）`);
      allPapers.forEach((p, idx) => {
        const doiUrl = p.doiUrl || (p.doi ? `https://doi.org/${p.doi}` : '');
        const pmidUrl = p.pmid ? `https://pubmed.ncbi.nlm.nih.gov/${p.pmid}/` : '';
        const searchKey = `"${p.enTitle || p.headline}"${p.doi ? ' ' + p.doi : (p.pmid ? ' PMID ' + p.pmid : '')}`;
        lines.push(`### [${idx + 1}/${allPapers.length}] [#${p.id}] ${p.enTitle || p.headline}`);
        lines.push(`- **发表来源与设计**：${p.enAuthors || 'Authors'} ｜ *${p.journal || ''}* ｜ ${p.designBadge || p.sampleBadge || ''} ｜ 经费披露：${p.funding?.badge || '公开库未录经费披露'}`);
        lines.push(`- **中文实验提炼**：怎么测的：${p.methodText || '—'} ｜ 实测结果：${p.resultText || '—'}`);
        if (doiUrl) lines.push(`- **DOI 原文地址**：${doiUrl}`);
        if (pmidUrl) lines.push(`- **PubMed 官方档案**：${pmidUrl}`);
        lines.push(`- **精确联网检索串**：\`${searchKey}\``);
        lines.push(`- **Original Abstract**：\n${p.enAbstract || '—'}`);
        lines.push('');
      });
    }

    if (includePrompt) {
      lines.push('---');
      lines.push('## 4. 请帮我深度解读与高性价比核验（发给 DeepSeek 的指令）');
      lines.push('请结合上方提供的**英文原始摘要**，并优先利用联网搜索检索上述 **DOI / PubMed / 英文原题** 核对原论文细节，用直白不端架子的中文帮我拆解以下 3 点：');
      lines.push('1. **实验硬核度与经费利益核查**：对照设计、样本规模和效应幅度到底有多扎实？若有商业资助披露或小样本限制，多大程度影响结论可信度？');
      lines.push('2. **现实性价比（值不值得花时间/花钱）**：换算成普通人日常投入（金钱花费、耗时、执行摩擦）对比实际收益幅度，这是“稳赚不赔的低成本习惯”、“省钱避坑的反面证据”，还是“感知微弱不值得折腾的边角效应”？');
      if (activeProfileTags.length > 0) {
        lines.push(`3. **条件分叉与个人边界适配**：结合我的个人状态（${activeProfileTags.map((t) => '`' + t.text + '`').join('、')}），上述哪个分支最贴近我的情况？有哪些明确反例或生理禁忌需避开？`);
      } else {
        lines.push('3. **适用前提与反例边界**：在日常作息中，不同人群/剂量/时机分支的边界在哪里？有哪些潜在反例或禁忌需自行留意？');
      }
    }

    const markdown = lines.join('\n');
    return {
      markdown,
      tokens: estimateTokens(markdown),
      card,
      targetPaper,
      scope,
      paperCount: scope === 'paper' ? 1 : allPapers.length
    };
  }

  function syncSingleExportScopeTabs() {
    const tBtn = $('btn-exp-scope-tree');
    const pBtn = $('btn-exp-scope-paper');
    const isTree = state.singleExportScope !== 'paper';
    if (tBtn) tBtn.classList.toggle('active', isTree);
    if (pBtn) pBtn.classList.toggle('active', !isTree);
  }

  function refreshSingleExportPreview() {
    if (!state.singleExportCardId) return null;
    syncSingleExportScopeTabs();
    const chk = $('chk-single-ai-prompt');
    const includePrompt = chk ? Boolean(chk.checked) : state.singleIncludePrompt;
    state.singleIncludePrompt = includePrompt;
    const res = compileSingleCardPacket(state.singleExportCardId, includePrompt, state.singleExportScope);
    const pre = $('single-export-preview');
    if (pre) pre.textContent = res.markdown;
    const charLen = res.markdown ? res.markdown.length : 0;
    const meta = $('single-export-meta');
    if (meta && res.card) {
      const packHint = charLen > IME_PASTE_SAFE_LIMIT ? '（超4500字自动打包）' : '';
      meta.textContent = res.scope === 'paper'
        ? `单篇 #${res.targetPaper ? res.targetPaper.id : ''} · 含原摘要 · ${charLen} 字${packHint} · 约 ${res.tokens} tokens`
        : `整树 ${res.paperCount} 篇原摘要 · 全分支 · ${charLen} 字${packHint} · 约 ${res.tokens} tokens`;
    }
    const singleCopyBtn = $('btn-single-copy');
    if (singleCopyBtn) {
      if (charLen > SINGLE_MD_BUNDLE_LIMIT) {
        singleCopyBtn.textContent = '🗜 超12万字 · 打包 .zip 发 AI';
      } else if (charLen > IME_PASTE_SAFE_LIMIT) {
        singleCopyBtn.textContent = '📦 超4500字 · 打包 .md 发 AI';
      } else {
        singleCopyBtn.textContent = '📋 复制全文发 AI';
      }
    }
    return res;
  }

  function closeSingleExportModal() {
    const modal = $('single-export-modal');
    if (modal) modal.classList.add('hidden');
  }

  function openSingleExportModal(rawCardId, preferredScope = null, preferredTreeId = null) {
    const cleanRaw = toApoId(String(rawCardId || currentCard()?.id || '').trim().replace(/^#/, ''));
    const curTree = currentCard();
    let card = null;
    if (preferredTreeId) {
      card = state.cards.find((c) => c.id === preferredTreeId) || null;
    }
    if (!card && cleanRaw.startsWith('APO_') && curTree && Array.isArray(curTree.allPaperIds) && curTree.allPaperIds.includes(cleanRaw)) {
      card = curTree;
    }
    if (!card) {
      const targetId = resolveCanonicalCardId(cleanRaw);
      card = state.cards.find((c) => c.id === targetId) || curTree;
    }
    if (!card) return;
    recordBehavior(card, 1.0);
    state.singleExportCardId = card.id;
    state.singleExportPaperId = cleanRaw.startsWith('APO_')
      ? cleanRaw
      : (getActivePaperForTree(card)?.id || null);
    if (preferredScope === 'tree' || preferredScope === 'paper') {
      state.singleExportScope = preferredScope;
    }
    const chk = $('chk-single-ai-prompt');
    if (chk) chk.checked = Boolean(state.singleIncludePrompt);
    refreshSingleExportPreview();

    const shareBtn = $('btn-single-native-share');
    if (shareBtn) {
      const canNativeTextShare = Boolean(window.isSecureContext && typeof navigator.share === 'function');
      shareBtn.classList.toggle('hidden', !canNativeTextShare);
    }
    const modal = $('single-export-modal');
    if (modal) {
      modal.classList.remove('hidden');
      const pre = $('single-export-preview');
      if (pre) pre.scrollTop = 0;
    }
  }

  // Mainstream mobile IME single-item clipboard cap (Sogou/iFlytek = 5,000 chars) minus 500-char cross-device safety buffer
  const IME_CLIPBOARD_CAP = 5000;
  const IME_SAFETY_MARGIN = 500;
  const IME_PASTE_SAFE_LIMIT = IME_CLIPBOARD_CAP - IME_SAFETY_MARGIN; // 4500 chars
  const SINGLE_MD_BUNDLE_LIMIT = 120000; // >120k chars auto-splits into multi-volume .zip
  const ZIP_VOLUME_CHAR_CAP = 75000;

  const CRC32_TABLE = (() => {
    const tbl = new Uint32Array(256);
    for (let i = 0; i < 256; i += 1) {
      let c = i;
      for (let k = 0; k < 8; k += 1) {
        c = (c & 1) ? (0xEDB88320 ^ (c >>> 1)) : (c >>> 1);
      }
      tbl[i] = c >>> 0;
    }
    return tbl;
  })();

  function crc32Bytes(u8) {
    let crc = 0xFFFFFFFF;
    for (let i = 0; i < u8.length; i += 1) {
      crc = (crc >>> 8) ^ CRC32_TABLE[(crc ^ u8[i]) & 0xFF];
    }
    return (crc ^ 0xFFFFFFFF) >>> 0;
  }

  function buildStoreZipBytes(entries) {
    const enc = new TextEncoder();
    const now = new Date();
    const dosTime = ((now.getHours() & 0x1F) << 11) | ((now.getMinutes() & 0x3F) << 5) | ((now.getSeconds() >> 1) & 0x1F);
    const dosDate = (((Math.max(1980, now.getFullYear()) - 1980) & 0x7F) << 9) | (((now.getMonth() + 1) & 0x0F) << 5) | (now.getDate() & 0x1F);

    const prepared = (entries || []).map((e, idx) => {
      const safeName = String(e.name || `volume-${idx + 1}.md`).replace(/[\\:*?"<>|]/g, '-');
      const nameBytes = enc.encode(safeName);
      const dataBytes = e.bytes instanceof Uint8Array ? e.bytes : enc.encode(String(e.content || ''));
      const crc = crc32Bytes(dataBytes);
      return { nameBytes, dataBytes, crc };
    });

    let localTotal = 0;
    let cdTotal = 0;
    for (const p of prepared) {
      localTotal += 30 + p.nameBytes.length + p.dataBytes.length;
      cdTotal += 46 + p.nameBytes.length;
    }
    const out = new Uint8Array(localTotal + cdTotal + 22);
    const dv = new DataView(out.buffer);
    let offset = 0;
    const localOffsets = [];

    for (const p of prepared) {
      localOffsets.push(offset);
      dv.setUint32(offset, 0x04034b50, true);
      dv.setUint16(offset + 4, 20, true);
      dv.setUint16(offset + 6, 0x0800, true); // UTF-8 filename flag
      dv.setUint16(offset + 8, 0, true); // STORE (uncompressed)
      dv.setUint16(offset + 10, dosTime, true);
      dv.setUint16(offset + 12, dosDate, true);
      dv.setUint32(offset + 14, p.crc, true);
      dv.setUint32(offset + 18, p.dataBytes.length, true);
      dv.setUint32(offset + 22, p.dataBytes.length, true);
      dv.setUint16(offset + 26, p.nameBytes.length, true);
      dv.setUint16(offset + 28, 0, true);
      out.set(p.nameBytes, offset + 30);
      out.set(p.dataBytes, offset + 30 + p.nameBytes.length);
      offset += 30 + p.nameBytes.length + p.dataBytes.length;
    }

    const cdStart = offset;
    for (let i = 0; i < prepared.length; i += 1) {
      const p = prepared[i];
      dv.setUint32(offset, 0x02014b50, true);
      dv.setUint16(offset + 4, 20, true);
      dv.setUint16(offset + 6, 20, true);
      dv.setUint16(offset + 8, 0x0800, true);
      dv.setUint16(offset + 10, 0, true);
      dv.setUint16(offset + 12, dosTime, true);
      dv.setUint16(offset + 14, dosDate, true);
      dv.setUint32(offset + 16, p.crc, true);
      dv.setUint32(offset + 20, p.dataBytes.length, true);
      dv.setUint32(offset + 24, p.dataBytes.length, true);
      dv.setUint16(offset + 28, p.nameBytes.length, true);
      dv.setUint16(offset + 30, 0, true);
      dv.setUint16(offset + 32, 0, true);
      dv.setUint16(offset + 34, 0, true);
      dv.setUint16(offset + 36, 0, true);
      dv.setUint32(offset + 38, 0, true);
      dv.setUint32(offset + 42, localOffsets[i], true);
      out.set(p.nameBytes, offset + 46);
      offset += 46 + p.nameBytes.length;
    }

    dv.setUint32(offset, 0x06054b50, true);
    dv.setUint16(offset + 4, 0, true);
    dv.setUint16(offset + 6, 0, true);
    dv.setUint16(offset + 8, prepared.length, true);
    dv.setUint16(offset + 10, prepared.length, true);
    dv.setUint32(offset + 12, cdTotal, true);
    dv.setUint32(offset + 16, cdStart, true);
    dv.setUint16(offset + 20, 0, true);
    return out;
  }

  function buildStoreZipBlob(entries) {
    return new Blob([buildStoreZipBytes(entries)], { type: 'application/zip' });
  }

  function triggerBlobDownload(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }

  function compileSingleExportZipEntries(res) {
    if (!res || !res.card || !res.markdown) return [];
    const exportId = res.scope === 'paper' && res.targetPaper ? res.targetPaper.id : res.card.id;
    if (res.scope === 'paper') {
      return [{ name: `01-单篇实证资料卡-${exportId}.md`, content: res.markdown }];
    }
    const splitMarker = '\n## 3. 纳入文献溯源地址与原始英文摘要全文';
    const idx = res.markdown.indexOf(splitMarker);
    if (idx === -1) {
      return [{ name: `01-命题证据树资料包-${exportId}.md`, content: res.markdown }];
    }
    const overviewPart = res.markdown.slice(0, idx).trimEnd() + '\n';
    const rest = res.markdown.slice(idx + 1);
    const promptMarker = '\n---\n## 4. 请帮我深度解读与高性价比核验';
    const pIdx = rest.indexOf(promptMarker);
    if (pIdx === -1) {
      return [
        { name: `00-命题证据树主干与分支总览-${exportId}.md`, content: overviewPart },
        { name: `01-原始英文实验摘要全集-${res.paperCount}篇-${exportId}.md`, content: rest }
      ];
    }
    const absPart = rest.slice(0, pIdx).trimEnd() + '\n';
    const promptPart = rest.slice(pIdx + 1);
    return [
      { name: `00-命题证据树主干与分支及提问词-${exportId}.md`, content: `${overviewPart}\n${promptPart}` },
      { name: `01-原始英文实验摘要全集-${res.paperCount}篇-${exportId}.md`, content: absPart }
    ];
  }

  function compilePoolZipVolumes() {
    reconcileExternalDiskState({ projectTrees: true });
    const visible = getFilteredPoolCards();
    const selected = visible.filter((c) => state.checkedPoolIds.has(c.id));
    if (selected.length === 0) return [];
    const includeAbs = $('chk-include-abstracts') ? Boolean($('chk-include-abstracts').checked) : true;
    const activeProfileTags = getActiveProfileTags();
    const conflictWarnings = detectPotentialConflicts(selected);
    const selectedIdSet = new Set(selected.map((c) => c.id));
    const linkedGaps = normalizeGapQuestions(state.userState.gapQuestions).filter((g) =>
      g.anchorCardIds.some((id) => selectedIdSet.has(resolveCanonicalCardId(id)))
    );

    // Group selected trees by primary tag in canonical 4-ledger order
    const byTag = new Map();
    selected.forEach((c) => {
      const pTag = (Array.isArray(c.tags) && c.tags[0]) ? c.tags[0] : '#其他场景';
      if (!byTag.has(pTag)) byTag.set(pTag, []);
      byTag.get(pTag).push(c);
    });
    const orderedTags = [
      ...ALLOWED_TAGS.filter((t) => byTag.has(t)),
      ...Array.from(byTag.keys()).filter((t) => !ALLOWED_TAGS.includes(t))
    ];

    const volumeEntries = [];
    const tocLines = [];
    let volSeq = 1;

    const renderSingleTreeChunk = (c) => {
      const st = getItemState(c.id);
      const cLane = normalizeLane(c.lane || c.tier);
      const pCnt = Number(c.paperCount || (c.allPaperIds || []).length || 1);
      const chunk = [];
      chunk.push(`## [#${c.id}] [${cLane}｜聚合 ${pCnt} 篇] ${c.headline}`);
      chunk.push(`- **场景与投入**：${(c.tags || []).join('、')} ｜ 成本：${c.costLabel || '—'} ｜ 涵盖人群：${(c.popCategories || [c.popCategory || '常规成人']).join('、')}`);
      if (c.root) {
        chunk.push(`- **主干短摘要**：${c.root.statement}`);
      } else {
        chunk.push(`- **探索实测概览**：${c.exploreSummary || '—'}`);
      }
      (c.branches || []).forEach((br) => {
        const commFlag = br.commercialDisclosed ? '｜含商业资助披露' : '';
        const pids = (br.paperIds || []).map((x) => '#' + x).join(', ');
        const bLbl = String(br.label || '').trim();
        const bDet = String(br.detail || '').trim();
        const bFull = (bLbl && bDet && !bDet.includes(bLbl)) ? `${bLbl} —— ${bDet}` : (bDet || bLbl);
        chunk.push(`  - [${br.axisTag || '分支'}｜${br.branchTier || '实证'}${commFlag}] ${bFull} （${br.designBadge || ''}${pids ? ' · ' + pids : ''}）`);
      });
      if (st.note && st.note.trim()) {
        chunk.push(`- **个人批注**：${st.note.trim()}`);
      }
      if (includeAbs) {
        (c.allPaperIds || []).forEach((pid) => {
          const p = state.papersMap.get(pid);
          if (!p) return;
          const pmidPart = p.pmid ? ` | PMID: ${p.pmid}` : '';
          const fundPart = p.funding && p.funding.badge ? ` | Funding: ${p.funding.badge}` : '';
          chunk.push(`  - **Original Paper [#${p.id}]**: ${p.enTitle} (${p.journal || ''}${fundPart}${pmidPart} | ${p.doiUrl || ''})`);
          chunk.push(`    > Abstract: ${p.enAbstract || ''}`);
        });
      }
      chunk.push('');
      return chunk.join('\n');
    };

    for (const tag of orderedTags) {
      const cards = byTag.get(tag) || [];
      const cleanTag = tag.replace(/^#/, '');
      let bucketChunks = [];
      let bucketLen = 0;
      let bucketTrees = [];
      let subPart = 1;
      const flushBucket = (hasMoreParts) => {
        if (bucketChunks.length === 0) return;
        const partSuffix = (subPart > 1 || hasMoreParts) ? `-part${subPart}` : '';
        const fname = `${String(volSeq).padStart(2, '0')}-${cleanTag}${partSuffix}-${bucketTrees.length}trees.md`;
        const header = `# 分卷 ${String(volSeq).padStart(2, '0')} · ${tag}（共 ${bucketTrees.length} 棵命题树）\n\n`;
        volumeEntries.push({ name: fname, content: header + bucketChunks.join('\n') });
        bucketTrees.forEach((tc) => {
          tocLines.push(`- \`${fname}\` → **[#${tc.id}]** ${tc.headline}`);
        });
        volSeq += 1;
        subPart += 1;
        bucketChunks = [];
        bucketLen = 0;
        bucketTrees = [];
      };
      for (let i = 0; i < cards.length; i += 1) {
        const c = cards[i];
        const cText = renderSingleTreeChunk(c);
        if (bucketChunks.length > 0 && bucketLen + cText.length > ZIP_VOLUME_CHAR_CAP) {
          flushBucket(true);
        }
        bucketChunks.push(cText);
        bucketLen += cText.length;
        bucketTrees.push(c);
      }
      flushBucket(false);
    }

    const masterLines = [];
    masterLines.push('# 00 · 命题证据树总览目录与外部 AI 排表主指令');
    masterLines.push(`- **导出规模**：共 ${selected.length} 棵命题证据树，已按场景与容量自动拆分为 ${volumeEntries.length} 份 Markdown 分卷。`);
    if (activeProfileTags.length > 0) {
      masterLines.push(`- **已启用个人状态与目标标签**：${activeProfileTags.map((t) => '`' + t.text + '`').join(' | ')}`);
    } else {
      masterLines.push('- **默认个体基线**：常规成年人日常作息（请提醒需自行核对排除的基础生理禁忌）。');
    }
    masterLines.push('');
    masterLines.push('## 1. AI 核查与高性价比排表要求');
    masterLines.push('- 严格区分 `[主干实证]` 与 `[前沿探索]` 及商业资助披露标签，每处引用须标注 `[#APO_xxx]` 或 `[#TREE_xxx]`。');
    masterLines.push('- 逐条核对原始实验剂量与时间窗，主动识别条目间的生理拮抗、吸收干扰或半衰期冲突，并标出大规模试验无净获益的反面避坑项。');
    masterLines.push('- 末尾可附回执 JSON 代码块以便一键导回本地卡片批注：`{"notes":[{"id":"TREE_xxx","note":"<=36字个人备忘"}],"gaps":[{"anchorCardIds":["TREE_xxx","TREE_yyy"],"question":"跨文献疑问"}]}`。');
    if (conflictWarnings.length > 0) {
      masterLines.push('');
      masterLines.push('## 2. 本地预检到的潜在冲突点');
      conflictWarnings.forEach((w) => masterLines.push(`- ${w}`));
    }
    if (linkedGaps.length > 0) {
      masterLines.push('');
      masterLines.push('## 3. 重点追问的跨卡边界疑问');
      linkedGaps.forEach((g, idx) => {
        masterLines.push(`${idx + 1}. [${g.anchorCardIds.map((id) => '#' + resolveCanonicalCardId(id)).join(' × ')}]：${g.question}`);
      });
    }
    masterLines.push('');
    masterLines.push('## 4. 分卷文件与命题树索引目录');
    tocLines.forEach((l) => masterLines.push(l));
    masterLines.push('');

    return [
      { name: '00-总览目录与AI排表主指令.md', content: masterLines.join('\n') },
      ...volumeEntries
    ];
  }

  async function exportTextWithImeGuard({
    markdown,
    mdFilename,
    zipFilename,
    zipEntriesFn = null,
    forceZip = false
  }) {
    const text = String(markdown || '');
    const charLen = text.length;
    if (!text) return { mode: 'empty', charLen: 0, ok: false };

    if (!forceZip && charLen <= IME_PASTE_SAFE_LIMIT) {
      const ok = await copyTextToClipboard(text);
      return { mode: 'clipboard', charLen, ok };
    }

    if (!forceZip && charLen <= SINGLE_MD_BUNDLE_LIMIT) {
      const blob = new Blob([text], { type: 'text/markdown;charset=utf-8' });
      triggerBlobDownload(blob, mdFilename);
      const companion = `请读取我刚上传的实证资料附件（${mdFilename}，共 ${charLen} 字，含英文原摘要与 DOI），并按文末指令帮我核查与分析。`;
      const clipOk = await copyTextToClipboard(companion);
      return { mode: 'md', charLen, filename: mdFilename, companion, clipOk };
    }

    const entries = typeof zipEntriesFn === 'function'
      ? zipEntriesFn()
      : [{ name: mdFilename, content: text }];
    const safeEntries = (Array.isArray(entries) && entries.length > 0)
      ? entries
      : [{ name: mdFilename, content: text }];
    const zipBlob = buildStoreZipBlob(safeEntries);
    triggerBlobDownload(zipBlob, zipFilename);
    const companion = `请读取我刚打包导出的实证资料包（${zipFilename}，内含 ${safeEntries.length} 份 .md 分卷 / 共 ${charLen} 字），请先看 00 总览文件再结合分卷分析。`;
    const clipOk = await copyTextToClipboard(companion);
    return {
      mode: 'zip',
      charLen,
      filename: zipFilename,
      entryCount: safeEntries.length,
      companion,
      clipOk
    };
  }

  function downloadSingleCardMarkdown() {
    const res = refreshSingleExportPreview();
    if (!res || !res.card || !res.markdown) return;
    const exportFileId = res.scope === 'paper' && res.targetPaper ? res.targetPaper.id : res.card.id;
    const blob = new Blob([res.markdown], { type: 'text/markdown;charset=utf-8' });
    triggerBlobDownload(blob, `apotheosis-${exportFileId}.md`);
    showToast(`已导出资料 apotheosis-${exportFileId}.md`);
  }

  function downloadSingleCardZip() {
    const res = refreshSingleExportPreview();
    if (!res || !res.card || !res.markdown) return;
    const exportFileId = res.scope === 'paper' && res.targetPaper ? res.targetPaper.id : res.card.id;
    const entries = compileSingleExportZipEntries(res);
    const zipBlob = buildStoreZipBlob(entries);
    triggerBlobDownload(zipBlob, `apotheosis-${exportFileId}.zip`);
    showToast(`已打包下载 apotheosis-${exportFileId}.zip（含 ${entries.length} 份 .md）`);
  }

  async function copyTextToClipboard(text) {
    if (navigator.clipboard && window.isSecureContext) {
      try {
        await navigator.clipboard.writeText(text);
        return true;
      } catch {
        // fallback below
      }
    }
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.left = '-9999px';
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try {
      ok = document.execCommand('copy');
    } catch {
      ok = false;
    }
    document.body.removeChild(ta);
    return ok;
  }

  // Backup export/import (lossless two-layer paperItems + treeItems + conflictHistory)
  function exportBackup() {
    reconcileExternalDiskState({ projectTrees: true, skipHealPersist: true });
    const exportedAt = Date.now();
    state.userState.lastBackupAt = exportedAt;
    state.userState.notesSinceBackup = 0;
    saveUserState();

    const payload = {
      schemaVersion: 2,
      exportedAt,
      userState: {
        schemaVersion: 2,
        firstUsedAt: state.userState.firstUsedAt || exportedAt,
        lastBackupAt: exportedAt,
        theme: state.userState.theme || 'dark',
        profileTags: JSON.parse(JSON.stringify(state.userState.profileTags || [])),
        ucbStats: JSON.parse(JSON.stringify(state.userState.ucbStats || {})),
        ucbRawSources: JSON.parse(JSON.stringify(state.userState.ucbRawSources || {})),
        ucbDeltas: JSON.parse(JSON.stringify(state.userState.ucbDeltas || {})),
        ucbDeltaTs: JSON.parse(JSON.stringify(state.userState.ucbDeltaTs || {})),
        ucbSnapshotAt: Number(state.userState.ucbSnapshotAt || 0),
        boostedCardIds: JSON.parse(JSON.stringify(state.userState.boostedCardIds || {})),
        gapQuestions: normalizeGapQuestions(state.userState.gapQuestions),
        paperItems: JSON.parse(JSON.stringify(state.userState.paperItems || {})),
        treeItems: JSON.parse(JSON.stringify(state.userState.treeItems || {})),
        conflictHistory: JSON.parse(JSON.stringify(state.userState.conflictHistory || {})),
        items: JSON.parse(JSON.stringify(state.userState.items || {}))
      },
      customCards: JSON.parse(JSON.stringify(state.userState.customCards || []))
    };

    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    const d = new Date().toISOString().slice(0, 10).replace(/-/g, '');
    a.href = url;
    a.download = `evidence-cards-backup-${d}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    showToast('已导出全量无损 JSON 备份快照');
  }

  function importBackupObject(parsed) {
    const prevStateJson = JSON.stringify(state.userState);
    const prevSyncPrimary = lastSyncedPrimaryRaw;
    const prevSyncLegacy = lastSyncedLegacyRaw;
    const prevCheckedPoolIds = new Set(state.checkedPoolIds);
    const prevTheme = document.documentElement.getAttribute('data-theme') || 'dark';
    reconcileExternalDiskState({ projectTrees: false, skipHealPersist: true });
    const u = parsed.userState || parsed || {};
    const importedItems = u.items || {};
    const importedPapers = u.paperItems || {};
    const importedTrees = u.treeItems || {};
    const importedCustom = Array.isArray(parsed.customCards) ? parsed.customCards : [];

    if (!state.userState.paperItems) state.userState.paperItems = {};
    if (!state.userState.treeItems) state.userState.treeItems = {};
    if (!state.userState.conflictHistory) state.userState.conflictHistory = {};

    const mergeEntry = mergeConflictItemIntoBucket;

    if (u.conflictHistory && typeof u.conflictHistory === 'object') {
      for (const [ck, cv] of Object.entries(u.conflictHistory)) {
        if (Array.isArray(cv)) {
          appendConflictSnapshots(toApoId(ck), cv);
        }
      }
    }
    for (const [cid, item] of Object.entries(importedItems)) {
      const normCid = toApoId(cid);
      if (normCid.startsWith('TREE_')) mergeEntry(state.userState.treeItems, normCid, item, false);
      else if (normCid.startsWith('APO_')) mergeEntry(state.userState.paperItems, normCid, item, true);
    }
    for (const [cid, item] of Object.entries(importedPapers)) {
      const normPid = toApoId(cid);
      mergeEntry(state.userState.paperItems, normPid, item, true);
    }
    for (const [cid, item] of Object.entries(importedTrees)) {
      mergeEntry(state.userState.treeItems, cid, item, false);
    }

    const customMap = new Map((state.userState.customCards || []).map((c) => [toApoId(c.id), { ...c, id: toApoId(c.id) }]));
    for (const c of importedCustom) {
      if (c && c.id) {
        const nid = toApoId(c.id);
        const norm = { ...c, id: nid };
        const prevC = customMap.get(nid);
        if (!prevC) {
          customMap.set(nid, norm);
        } else {
          const pTs = Number(prevC.updatedAt || prevC.createdAt || 0);
          const nTs = Number(norm.updatedAt || norm.createdAt || 0);
          if (nTs > pTs || (nTs === pTs && canonicalJson(norm) > canonicalJson(prevC))) {
            customMap.set(nid, norm);
          }
        }
      }
    }
    state.userState.customCards = Array.from(customMap.values());

    const importedProfileTags = u.profileTags || [];
    if (Array.isArray(importedProfileTags)) {
      const pMap = new Map((state.userState.profileTags || []).map((t) => [t.text || t, t]));
      for (const t of importedProfileTags) {
        const tk = t && typeof t === 'object' ? t.text : t;
        if (!tk) continue;
        const prevT = pMap.get(tk);
        if (!prevT) {
          pMap.set(tk, t);
        } else if (typeof prevT === 'object' && typeof t === 'object') {
          pMap.set(tk, { ...prevT, ...t, text: tk, active: Boolean(prevT.active || t.active) });
        }
      }
      state.userState.profileTags = Array.from(pMap.values());
    }

    const importedUcb = u.ucbStats || {};
    const importedRawUcb = u.ucbRawSources || {};
    const importedDeltas = u.ucbDeltas || {};
    if (
      (importedUcb && typeof importedUcb === 'object') ||
      (importedRawUcb && typeof importedRawUcb === 'object') ||
      (importedDeltas && typeof importedDeltas === 'object')
    ) {
      const mergedUcbRes = mergeUcbStates(state.userState, null, u, parsed);
      state.userState.ucbRawSources = mergedUcbRes.ucbRawSources;
      state.userState.ucbDeltas = mergedUcbRes.ucbDeltas;
      state.userState.ucbDeltaTs = mergedUcbRes.ucbDeltaTs;
      state.userState.ucbStats = mergedUcbRes.ucbStats;
      state.userState.ucbSnapshotAt = mergedUcbRes.ucbSnapshotAt;
    }
    const importedBoosts = u.boostedCardIds || {};
    if (importedBoosts && typeof importedBoosts === 'object') {
      const nextBoosts = { ...(state.userState.boostedCardIds || {}) };
      for (const [k, v] of Object.entries(importedBoosts)) {
        const nbk = toApoId(k);
        nextBoosts[nbk] = Math.max(Number(nextBoosts[nbk] || 0), Number(v || 0));
      }
      state.userState.boostedCardIds = nextBoosts;
    }
    const importedGaps = normalizeGapQuestions(u.gapQuestions || []);
    if (importedGaps.length > 0) {
      const gMap = new Map(normalizeGapQuestions(state.userState.gapQuestions).map((g) => [g.id, g]));
      for (const g of importedGaps) {
        if (!gMap.has(g.id)) gMap.set(g.id, g);
      }
      state.userState.gapQuestions = Array.from(gMap.values());
    }
    if (u.theme === 'light' || u.theme === 'dark') {
      applyTheme(u.theme, { skipSave: true });
    }
    state.userState.lastBackupAt = Date.now();
    state.userState.notesSinceBackup = 0;

    if (state.rawTreesBundle) {
      hydrateTreesBundle(state.rawTreesBundle, { skipSave: true });
    }
    const persisted = saveUserState();
    if (!persisted) {
      state.userState = JSON.parse(prevStateJson);
      lastSyncedPrimaryRaw = prevSyncPrimary;
      lastSyncedLegacyRaw = prevSyncLegacy;
      state.checkedPoolIds = prevCheckedPoolIds;
      applyTheme(prevTheme, { skipSave: true });
      if (state.rawTreesBundle) {
        hydrateTreesBundle(state.rawTreesBundle, { skipSave: true });
      }
      rebuildQueue(currentCard()?.id || null);
      renderCurrentCard(false);
      if ($('pool-sheet').classList.contains('open')) renderPoolSheet();
      return false;
    }
    rebuildQueue(currentCard()?.id || null);
    renderCurrentCard(false);
    if ($('pool-sheet').classList.contains('open')) renderPoolSheet();
    return true;
  }

  function importBackup(file) {
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const parsed = JSON.parse(String(reader.result || '{}'));
        const ok = importBackupObject(parsed);
        if (ok !== false) {
          showToast('备份已无损合并恢复（单篇与树状态均已保留）');
        }
      } catch {
        showToast('备份文件格式无效');
      }
    };
    reader.readAsText(file);
  }

  function resetReadProgress() {
    const prevStateJson = JSON.stringify(state.userState);
    for (const cid of Object.keys(state.userState.treeItems || {})) {
      state.userState.treeItems[cid].read = false;
    }
    for (const cid of Object.keys(state.userState.paperItems || {})) {
      state.userState.paperItems[cid].read = false;
    }
    for (const cid of Object.keys(state.userState.items || {})) {
      state.userState.items[cid].read = false;
    }
    if (!saveUserState()) {
      state.userState = JSON.parse(prevStateJson);
      return;
    }
    state.seenExposureIds.clear();
    state.foilTrail = [];
    state.laneCursors = { '主干实证': null, '前沿探索': null, '全部': null };
    rebuildQueue(null);
    renderCurrentCard(true);
    showToast('已重置全部命题树阅读进度');
  }

  function switchFeedLane(nextLane) {
    if (!nextLane) return;
    const cur = state.foilTrail.length > 0 ? state.queue[state.currentIndex] : currentCard();
    if (cur) {
      state.laneCursors[state.feedTier] = cur.id;
      flushDwellBehavior(currentCard());
    }
    state.foilTrail = [];
    state.feedTier = nextLane;
    rebuildQueue(state.laneCursors[nextLane] || null);
    renderCurrentCard(true);
  }

  function bindEvents() {
    // Dual-lane pills (主干实证 / 前沿探索) with independent per-lane cursor preservation
    document.querySelectorAll('.tier-pill').forEach((btn) => {
      btn.addEventListener('click', () => {
        const ffPanel = $('feed-filter-panel');
        if (ffPanel) ffPanel.classList.add('hidden');
        switchFeedLane(btn.dataset.tier);
      });
    });

    const ffBtn = $('btn-feed-filter');
    const ffPanel = $('feed-filter-panel');
    if (ffBtn && ffPanel) {
      ffBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        const willOpen = ffPanel.classList.contains('hidden');
        ffPanel.classList.toggle('hidden', !willOpen);
        ffBtn.setAttribute('aria-expanded', String(willOpen));
        if (willOpen) renderFeedFilterPanel();
      });
      document.querySelectorAll('#ff-roi-chips .ff-roi-chip[data-roi]').forEach((chip) => {
        chip.addEventListener('click', () => {
          const key = chip.dataset.roi;
          if (!key) return;
          if (state.feedRoiSet.has(key)) state.feedRoiSet.delete(key);
          else state.feedRoiSet.add(key);
          state.foilTrail = [];
          state.selectedBranchByTree.clear();
          if (state.feedRoiSet.size > 0) {
            const hasInLane = state.cards.some((c) => {
              if (getItemState(c.id).vote === -1) return false;
              const cLane = normalizeLane(c.lane || c.tier);
              return (state.feedTier === '全部' || cLane === state.feedTier) && treeMatchesRoiSet(c, state.feedRoiSet).hit;
            });
            if (!hasInLane) {
              const hasInAll = state.cards.some((c) => getItemState(c.id).vote !== -1 && treeMatchesRoiSet(c, state.feedRoiSet).hit);
              if (hasInAll) state.feedTier = '全部';
            }
          }
          rebuildQueue(null);
          renderCurrentCard(true);
          renderFeedFilterPanel();
        });
      });
      document.querySelectorAll('#ff-dlc-chips .ff-dlc-chip[data-dlc]').forEach((chip) => {
        chip.addEventListener('click', () => {
          const dlcId = chip.dataset.dlc;
          if (dlcId) toggleDlcPack(dlcId);
        });
      });
      const menuDlcBtn = $('btn-menu-dlc');
      if (menuDlcBtn) {
        menuDlcBtn.addEventListener('click', (e) => {
          e.stopPropagation();
          const moreMenu = $('more-menu');
          if (moreMenu) moreMenu.classList.add('hidden');
          $('btn-more-menu')?.setAttribute('aria-expanded', 'false');
          ffPanel.classList.remove('hidden');
          ffBtn.setAttribute('aria-expanded', 'true');
          renderFeedFilterPanel();
          $('ff-dlc-row')?.scrollIntoView({ block: 'nearest' });
        });
      }
      document.querySelectorAll('#ff-lane-chips .ff-chip[data-ff-lane]').forEach((chip) => {
        chip.addEventListener('click', () => {
          switchFeedLane(chip.dataset.ffLane);
          renderFeedFilterPanel();
        });
      });
      const likedFilterBtn = $('btn-ff-liked-only');
      if (likedFilterBtn) {
        likedFilterBtn.addEventListener('click', () => {
          const likedTotal = state.cards.filter((c) => getItemState(c.id).vote === 1).length;
          if (!state.feedLikedOnly && likedTotal === 0) {
            showToast('还没有赞过卡片，刷卡时点「👍 赞」即可标记好卡');
            return;
          }
          state.feedLikedOnly = !state.feedLikedOnly;
          state.foilTrail = [];
          if (state.feedLikedOnly) {
            const hasInCurrentLane = state.cards.some((c) => {
              const st = getItemState(c.id);
              if (st.vote !== 1) return false;
              const cLane = normalizeLane(c.lane || c.tier);
              return state.feedTier === '全部' || cLane === state.feedTier;
            });
            if (!hasInCurrentLane) state.feedTier = '全部';
          }
          rebuildQueue(null);
          renderCurrentCard(true);
          renderFeedFilterPanel();
        });
      }
      const clearPackBtn = $('btn-clear-pack');
      if (clearPackBtn) {
        clearPackBtn.addEventListener('click', (e) => {
          e.stopPropagation();
          const keepId = currentCard()?.id || null;
          state.feedPackId = null;
          state.feedRoiSet.clear();
          state.foilTrail = [];
          rebuildQueue(keepId);
          renderCurrentCard(false);
          if (!ffPanel.classList.contains('hidden')) renderFeedFilterPanel();
        });
      }
      $('btn-ff-reset').addEventListener('click', () => {
        state.feedTier = '主干实证';
        state.feedPopSet.clear();
        state.feedTagSet.clear();
        state.feedRoiSet.clear();
        state.feedPackId = null;
        state.feedLikedOnly = false;
        state.foilTrail = [];
        state.selectedBranchByTree.clear();
        state.laneCursors = { '主干实证': null, '前沿探索': null, '全部': null };
        rebuildQueue(null);
        renderCurrentCard(true);
        renderFeedFilterPanel();
      });
      $('btn-ff-close').addEventListener('click', () => {
        ffPanel.classList.add('hidden');
        ffBtn.setAttribute('aria-expanded', 'false');
      });
      document.addEventListener('click', (e) => {
        if (!ffPanel.classList.contains('hidden') && !e.target.closest('#feed-filter-panel') && !e.target.closest('.filter-pill-group')) {
          ffPanel.classList.add('hidden');
          ffBtn.setAttribute('aria-expanded', 'false');
        }
      });
    }

    // Bottom 4 buttons & Back-to-Root button
    $('btn-prev').addEventListener('click', () => stepCard(-1));
    $('btn-next').addEventListener('click', () => stepCard(1));
    $('btn-pool-toggle').addEventListener('click', () => toggleCurrentPool(false));
    $('btn-open-abstract').addEventListener('click', () => openAbstractDrawer());

    const backRootBtn = $('btn-back-to-root');
    if (backRootBtn) {
      backRootBtn.addEventListener('click', (ev) => {
        ev.stopPropagation();
        const c = currentCard();
        if (!c) return;
        state.selectedPaperByTree.delete(c.id);
        state.selectedBranchByTree.set(c.id, -1);
        renderCurrentCard(false);
      });
    }

    // Vote (👍 赞 / 👎 折叠), Single-Card/Tree AI Export & Note buttons
    const voteUpBtn = $('btn-vote-up');
    if (voteUpBtn) {
      voteUpBtn.addEventListener('click', () => toggleCurrentVote(1));
    }
    const voteDownBtn = $('btn-vote-down');
    if (voteDownBtn) {
      voteDownBtn.addEventListener('click', () => toggleCurrentVote(-1));
    }

    const expScopeTreeBtn = $('btn-exp-scope-tree');
    if (expScopeTreeBtn) {
      expScopeTreeBtn.addEventListener('click', () => {
        state.singleExportScope = 'tree';
        refreshSingleExportPreview();
      });
    }
    const expScopePaperBtn = $('btn-exp-scope-paper');
    if (expScopePaperBtn) {
      expScopePaperBtn.addEventListener('click', () => {
        state.singleExportScope = 'paper';
        refreshSingleExportPreview();
      });
    }

    const exportSingleBtn = $('btn-export-single');
    if (exportSingleBtn) {
      exportSingleBtn.addEventListener('click', () => {
        const c = currentCard();
        if (c) openSingleExportModal(c.id, 'tree');
      });
    }
    const absExportBtn = $('btn-abs-export-single');
    if (absExportBtn) {
      absExportBtn.addEventListener('click', () => {
        const c = currentCard();
        const pid = state.drawerActivePaperId || (c ? c.id : '');
        if (pid) openSingleExportModal(pid, 'paper', c ? c.id : null);
      });
    }
    const closeSingleBtn = $('btn-close-single-modal');
    if (closeSingleBtn) {
      closeSingleBtn.addEventListener('click', closeSingleExportModal);
    }
    const chkSinglePrompt = $('chk-single-ai-prompt');
    if (chkSinglePrompt) {
      chkSinglePrompt.addEventListener('change', refreshSingleExportPreview);
    }
    const dlSingleMdBtn = $('btn-single-download-md');
    if (dlSingleMdBtn) {
      dlSingleMdBtn.addEventListener('click', downloadSingleCardMarkdown);
    }
    const dlSingleZipBtn = $('btn-single-download-zip');
    if (dlSingleZipBtn) {
      dlSingleZipBtn.addEventListener('click', downloadSingleCardZip);
    }
    const copySingleBtn = $('btn-single-copy');
    if (copySingleBtn) {
      copySingleBtn.addEventListener('click', async () => {
        const res = refreshSingleExportPreview();
        if (!res || !res.markdown) return;
        const exportFileId = res.scope === 'paper' && res.targetPaper ? res.targetPaper.id : (res.card ? res.card.id : 'card');
        const out = await exportTextWithImeGuard({
          markdown: res.markdown,
          mdFilename: `apotheosis-${exportFileId}.md`,
          zipFilename: `apotheosis-${exportFileId}.zip`,
          zipEntriesFn: () => compileSingleExportZipEntries(res)
        });
        if (out.mode === 'clipboard') {
          showToast(out.ok ? `已复制全文（${out.charLen} 字，在输入法 4500 字安全线内）` : '复制受限，请在上方文本框长按全选复制');
        } else if (out.mode === 'md') {
          showToast(`超输入法 4500 字上限（${out.charLen} 字）：已自动打包下载 ${out.filename}，并复制短引导词`);
        } else if (out.mode === 'zip') {
          showToast(`共 ${out.charLen} 字：已自动打成 ${out.entryCount} 卷 .zip 下载，并复制短引导词`);
        }
      });
    }
    const nativeShareSingleBtn = $('btn-single-native-share');
    if (nativeShareSingleBtn) {
      nativeShareSingleBtn.addEventListener('click', async () => {
        const res = refreshSingleExportPreview();
        if (!res || !res.markdown || !navigator.share) return;
        try {
          await navigator.share({
            title: res.card ? res.card.headline : '实证微卡单篇文献资料',
            text: res.markdown
          });
        } catch {
          // user cancelled share sheet
        }
      });
    }

    const notePreviewEl = $('card-note-preview');
    if (notePreviewEl) {
      notePreviewEl.addEventListener('click', () => {
        const c = currentCard();
        if (c) openNoteModal(c.id);
      });
    }
    $('btn-edit-note').addEventListener('click', () => {
      const c = currentCard();
      if (c) openNoteModal(c.id);
    });

    // Note modal
    $('btn-close-note-modal').addEventListener('click', closeNoteModal);
    $('btn-clear-note').addEventListener('click', () => {
      $('note-textarea').value = '';
    });
    $('btn-save-note').addEventListener('click', saveNoteFromModal);

    // Abstract drawer
    $('btn-close-abstract').addEventListener('click', closeAbstractDrawer);

    // Pool sheet (default Folder mode + 1-tap switch to AI Lab mode)
    $('btn-open-pool').addEventListener('click', () => openPoolSheet('folder'));
    $('btn-close-pool').addEventListener('click', closePoolSheet);
    if ($('btn-pool-mode-folder')) {
      $('btn-pool-mode-folder').addEventListener('click', () => setPoolMode('folder'));
    }
    if ($('btn-pool-mode-lab')) {
      $('btn-pool-mode-lab').addEventListener('click', () => setPoolMode('lab'));
    }
    if ($('btn-go-ai-lab')) {
      $('btn-go-ai-lab').addEventListener('click', () => setPoolMode('lab'));
    }
    $('btn-load-conflict-seed').addEventListener('click', loadFiveClassicConflictCards);
    $('chk-include-abstracts').addEventListener('change', updatePoolStats);

    // Hook B: Gap question inline input & C2L brief export
    $('btn-toggle-gap-input').addEventListener('click', toggleGapInputBar);
    $('btn-save-gap-question').addEventListener('click', saveGapQuestion);
    $('input-gap-question').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        saveGapQuestion();
      }
    });
    const copyGapBriefBtn = $('btn-copy-gap-brief');
    if (copyGapBriefBtn) {
      copyGapBriefBtn.addEventListener('click', async () => {
        const { markdown, count } = compileGapResearchBrief();
        if (count === 0) {
          showToast('当前暂无跨卡疑问，请先记录或载入冲突种子');
          return;
        }
        const dStr = new Date().toISOString().slice(0, 10).replace(/-/g, '');
        const out = await exportTextWithImeGuard({
          markdown,
          mdFilename: `apotheosis-gap-brief-${dStr}.md`,
          zipFilename: `apotheosis-gap-brief-${dStr}.zip`
        });
        if (out.mode === 'clipboard') {
          if (out.ok) {
            showToast(`已复制 ${count} 项 C2L 空白开题简报（${out.charLen} 字）`);
          } else {
            $('preview-md-content').textContent = markdown;
            $('preview-modal').classList.remove('hidden');
            showToast('剪贴板受限，已在预览窗打开开题简报');
          }
        } else if (out.mode === 'md') {
          showToast(`简报共 ${out.charLen} 字（超 4500 字安全线）：已自动打包下载 ${out.filename}`);
        } else if (out.mode === 'zip') {
          showToast(`简报共 ${out.charLen} 字：已自动打包下载 ${out.filename}`);
        }
      });
    }

    // Free-form personal profile tags
    $('btn-add-profile-tag').addEventListener('click', () => {
      const inp = $('input-profile-tag');
      addProfileTag(inp.value);
      inp.value = '';
    });
    $('input-profile-tag').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        const inp = $('input-profile-tag');
        addProfileTag(inp.value);
        inp.value = '';
      }
    });

    document.querySelectorAll('.sheet-tier-pill').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.sheet-tier-pill').forEach((b) => b.classList.remove('active'));
        btn.classList.add('active');
        state.poolTier = btn.dataset.poolTier;
        const visible = getFilteredPoolCards();
        visible.forEach((c) => state.checkedPoolIds.add(c.id));
        renderPoolSheet();
      });
    });

    $('btn-select-all-visible').addEventListener('click', () => {
      const visible = getFilteredPoolCards();
      const allChecked = visible.every((c) => state.checkedPoolIds.has(c.id));
      visible.forEach((c) => {
        if (allChecked) state.checkedPoolIds.delete(c.id);
        else state.checkedPoolIds.add(c.id);
      });
      renderPoolSheet();
    });

    $('btn-preview-md').addEventListener('click', () => {
      const { markdown, selectedCount } = compileMarkdownPacket();
      if (selectedCount === 0) {
        showToast('请至少勾选 1 条便签卡片');
        return;
      }
      $('preview-md-content').textContent = markdown;
      $('preview-modal').classList.remove('hidden');
    });

    $('btn-close-preview-modal').addEventListener('click', () => {
      $('preview-modal').classList.add('hidden');
    });

    const handlePoolExport = async (forceZip = false) => {
      const { markdown, selectedCount } = compileMarkdownPacket();
      if (selectedCount === 0) {
        showToast('请至少勾选 1 条便签卡片');
        return;
      }
      const dStr = new Date().toISOString().slice(0, 10).replace(/-/g, '');
      const out = await exportTextWithImeGuard({
        markdown,
        mdFilename: `apotheosis-pool-${dStr}-${selectedCount}trees.md`,
        zipFilename: `apotheosis-pool-${dStr}-${selectedCount}trees.zip`,
        zipEntriesFn: compilePoolZipVolumes,
        forceZip
      });
      if (out.mode === 'clipboard') {
        showToast(out.ok ? `已复制 ${selectedCount} 条 AI 数据包（${out.charLen} 字，≤4500字安全线）` : '复制受限，请点击「预览文本」手动全选复制');
      } else if (out.mode === 'md') {
        showToast(`超输入法 4500 字上限（${out.charLen} 字）：已自动打包下载 ${out.filename}，并复制短引导词`);
      } else if (out.mode === 'zip') {
        showToast(`已打包下载 ${out.filename}（含 ${out.entryCount} 份分卷 / 共 ${out.charLen} 字），并复制短引导词`);
      }
    };

    $('btn-copy-md').addEventListener('click', () => handlePoolExport(false));
    $('btn-copy-from-preview').addEventListener('click', () => handlePoolExport(false));
    const zipPrevBtn = $('btn-zip-from-preview');
    if (zipPrevBtn) {
      zipPrevBtn.addEventListener('click', () => handlePoolExport(true));
    }

    // Proposal C: Global Search inside Pool Sheet
    const toggleSearchBtn = $('btn-toggle-search');
    const searchPanel = $('global-search-panel');
    if (toggleSearchBtn && searchPanel) {
      toggleSearchBtn.addEventListener('click', () => {
        const willOpen = searchPanel.classList.contains('hidden');
        searchPanel.classList.toggle('hidden', !willOpen);
        toggleSearchBtn.classList.toggle('active', willOpen);
        toggleSearchBtn.setAttribute('aria-expanded', String(willOpen));
        if (willOpen) {
          renderGlobalSearch();
          $('input-global-search').focus();
        }
      });
      $('input-global-search').addEventListener('input', renderGlobalSearch);
      $('btn-clear-search').addEventListener('click', () => {
        $('input-global-search').value = '';
        renderGlobalSearch();
        $('input-global-search').focus();
      });
    }

    // Proposal A: AI Receipt Modal
    const receiptModal = $('receipt-modal');
    if (receiptModal) {
      $('btn-open-receipt').addEventListener('click', () => {
        receiptModal.classList.remove('hidden');
        setTimeout(() => $('receipt-textarea').focus(), 40);
      });
      $('btn-close-receipt-modal').addEventListener('click', () => {
        receiptModal.classList.add('hidden');
      });
      $('btn-read-clipboard-receipt').addEventListener('click', async () => {
        if (navigator.clipboard && navigator.clipboard.readText && window.isSecureContext) {
          try {
            const clip = await navigator.clipboard.readText();
            if (clip) {
              $('receipt-textarea').value = clip;
              showToast('已读取剪贴板内容，请点「解析并写回批注」');
              return;
            }
          } catch {
            // fallback hint below
          }
        }
        showToast('浏览器限制直接读剪贴板，请在输入框长按粘贴');
        $('receipt-textarea').focus();
      });
      $('btn-apply-receipt').addEventListener('click', () => {
        const raw = $('receipt-textarea').value;
        const res = parseAndApplyAiReceipt(raw);
        if (!res.ok) {
          showToast('未识别到有效的 APO_ 回执 JSON，请检查粘贴内容');
          return;
        }
        $('receipt-textarea').value = '';
        receiptModal.classList.add('hidden');
        const gapPart = res.addedGaps > 0 ? `、新增 ${res.addedGaps} 条跨卡疑问` : '';
        showToast(`已从 AI 回执同步 ${res.updatedNotes} 条卡片批注${gapPart}`);
      });
    }

    // Overflow menu
    $('btn-more-menu').addEventListener('click', (e) => {
      e.stopPropagation();
      const menu = $('more-menu');
      const isHidden = menu.classList.toggle('hidden');
      $('btn-more-menu').setAttribute('aria-expanded', String(!isHidden));
    });

    document.addEventListener('click', (e) => {
      const menu = $('more-menu');
      if (!menu.classList.contains('hidden') && !e.target.closest('.menu-wrap')) {
        menu.classList.add('hidden');
        $('btn-more-menu').setAttribute('aria-expanded', 'false');
      }
    });

    $('btn-toggle-theme').addEventListener('click', () => {
      applyTheme(state.userState.theme === 'dark' ? 'light' : 'dark');
      $('more-menu').classList.add('hidden');
    });

    $('btn-export-backup').addEventListener('click', () => {
      exportBackup();
      $('more-menu').classList.add('hidden');
    });

    $('input-import-backup').addEventListener('change', (e) => {
      const file = e.target.files && e.target.files[0];
      if (file) importBackup(file);
      e.target.value = '';
      $('more-menu').classList.add('hidden');
    });

    $('btn-reset-read').addEventListener('click', () => {
      resetReadProgress();
      $('more-menu').classList.add('hidden');
    });

    // Touch gestures on main card stage: vertical swipe, left swipe, reliable double-tap without ghost dblclick
    const stage = $('card-stage');
    let touchStartX = 0;
    let touchStartY = 0;
    let lastTapAt = 0;
    let lastTapX = 0;
    let lastTapY = 0;
    let lastTouchEndAt = 0;
    let lastGestureToggleAt = 0;

    stage.addEventListener('touchstart', (e) => {
      if (e.touches.length !== 1) return;
      touchStartX = e.touches[0].clientX;
      touchStartY = e.touches[0].clientY;
    }, { passive: true });

    stage.addEventListener('touchend', (e) => {
      if (e.changedTouches.length !== 1) return;
      const now = Date.now();
      lastTouchEndAt = now;
      const endX = e.changedTouches[0].clientX;
      const endY = e.changedTouches[0].clientY;
      const dx = endX - touchStartX;
      const dy = endY - touchStartY;
      const absX = Math.abs(dx);
      const absY = Math.abs(dy);

      if (absY > 40 && absY > absX * 1.15) {
        lastTapAt = 0;
        stepCard(dy < 0 ? 1 : -1);
        return;
      }
      if (dx < -45 && absX > absY * 1.2 && touchStartX > 22 && touchStartX < window.innerWidth - 18) {
        lastTapAt = 0;
        openAbstractDrawer();
        return;
      }
      if (absX < 22 && absY < 22 && !e.target.closest('button, a, input, textarea, #card-note-preview')) {
        const dt = now - lastTapAt;
        const dist = Math.hypot(endX - lastTapX, endY - lastTapY);
        if (dt > 40 && dt < 380 && dist < 56 && (now - lastGestureToggleAt > 260)) {
          lastGestureToggleAt = now;
          lastTapAt = 0;
          toggleCurrentPool(true);
        } else {
          lastTapAt = now;
          lastTapX = endX;
          lastTapY = endY;
        }
      }
    }, { passive: true });

    // Double click for desktop mouse only (strictly suppressed after touch to prevent instant unpool)
    stage.addEventListener('dblclick', (e) => {
      if (Date.now() - lastTouchEndAt < 750) return;
      if (!e.target.closest('button, a, input, textarea, #card-note-preview')) {
        toggleCurrentPool(true);
      }
    });

    // Swipe right on abstract drawer to close
    const drawer = $('abstract-drawer');
    let dStartX = 0;
    let dStartY = 0;
    drawer.addEventListener('touchstart', (e) => {
      if (e.touches.length !== 1) return;
      dStartX = e.touches[0].clientX;
      dStartY = e.touches[0].clientY;
    }, { passive: true });

    drawer.addEventListener('touchend', (e) => {
      if (e.changedTouches.length !== 1) return;
      const dx = e.changedTouches[0].clientX - dStartX;
      const dy = e.changedTouches[0].clientY - dStartY;
      if (dx > 50 && Math.abs(dx) > Math.abs(dy) * 1.2 && dStartX > 22) {
        closeAbstractDrawer();
      }
    }, { passive: true });

    // Desktop wheel & keyboard arrows
    $('feed-view').addEventListener('wheel', (e) => {
      if (
        $('abstract-drawer').classList.contains('open') ||
        $('pool-sheet').classList.contains('open') ||
        !$('feed-filter-panel').classList.contains('hidden') ||
        ($('single-export-modal') && !$('single-export-modal').classList.contains('hidden'))
      ) return;
      const now = Date.now();
      if (now - state.lastWheelAt < 260) return;
      if (Math.abs(e.deltaY) >= 20) {
        state.lastWheelAt = now;
        stepCard(e.deltaY > 0 ? 1 : -1);
      }
    }, { passive: true });

    document.addEventListener('keydown', (e) => {
      if ($('single-export-modal') && !$('single-export-modal').classList.contains('hidden')) {
        if (e.key === 'Escape') closeSingleExportModal();
        return;
      }
      if (!$('note-modal').classList.contains('hidden')) {
        if (e.key === 'Escape') closeNoteModal();
        return;
      }
      if (!$('preview-modal').classList.contains('hidden')) {
        if (e.key === 'Escape') $('preview-modal').classList.add('hidden');
        return;
      }
      if ($('receipt-modal') && !$('receipt-modal').classList.contains('hidden')) {
        if (e.key === 'Escape') $('receipt-modal').classList.add('hidden');
        return;
      }
      if ($('pool-sheet').classList.contains('open')) {
        if (e.key === 'Escape') closePoolSheet();
        return;
      }
      if ($('abstract-drawer').classList.contains('open')) {
        if (e.key === 'Escape' || e.key === 'ArrowRight') closeAbstractDrawer();
        return;
      }
      if (e.key === 'ArrowDown' || e.key === 'j') stepCard(1);
      else if (e.key === 'ArrowUp' || e.key === 'k') stepCard(-1);
      else if (e.key === 'ArrowLeft') openAbstractDrawer();
      else if (e.key === ' ') {
        e.preventDefault();
        toggleCurrentPool();
      }
    });

    window.addEventListener('storage', (e) => {
      if (!e || !e.key || e.key === USER_STATE_KEY || e.key === LEGACY_STATE_KEY) {
        if (reconcileExternalDiskState({ projectTrees: true })) {
          applyTheme(state.userState.theme, { skipSave: true });
          rebuildQueue(currentCard()?.id || null);
          renderCurrentCard(false);
          if ($('pool-sheet')?.classList.contains('open')) renderPoolSheet();
          updateBackupIndicator();
        }
      }
    });
  }

  async function registerServiceWorker() {
    if ('serviceWorker' in navigator) {
      const hadController = Boolean(navigator.serviceWorker.controller);
      let refreshing = false;
      navigator.serviceWorker.addEventListener('controllerchange', () => {
        if (hadController && !refreshing) {
          refreshing = true;
          window.location.reload();
        }
      });
      try {
        const reg = await navigator.serviceWorker.register('./sw.js', { updateViaCache: 'none' });
        reg.update().catch(() => {});
      } catch {
        // non-blocking
      }
    }
  }

  async function init() {
    applyTheme(state.userState.theme, { skipSave: true });
    updateBackupIndicator();
    bindEvents();
    registerServiceWorker();

    const spInit = new URLSearchParams(window.location.search);
    const urlCardParam = spInit.get('card');
    const urlTreeParam = spInit.get('tree');
    const deepClean = String(urlCardParam || urlTreeParam || '').trim().toUpperCase();
    if (deepClean.startsWith('TREE_FA') || deepClean.startsWith('APO_FA')) {
      state.enabledDlcs.add('first_aid');
    } else if (deepClean.startsWith('TREE_CD') || deepClean.startsWith('APO_CD')) {
      state.enabledDlcs.add('cn_rules');
    }

    try {
      const dlcInitPromises = Array.from(state.enabledDlcs).map((dId) => ensureDlcBundleLoaded(dId).catch(() => null));
      const [packResp, gapResp] = await Promise.all([
        fetch('./trees_pack.json', { cache: 'no-cache' }),
        fetch('./gap_resolutions.json', { cache: 'no-cache' }).catch(() => null),
        ...dlcInitPromises
      ]);
      if (!packResp.ok) throw new Error(`HTTP ${packResp.status}`);
      const bundle = await packResp.json();
      state.baseTreesBundle = bundle;
      composeActiveBundle();

      if (gapResp && gapResp.ok) {
        try {
          const gaps = await gapResp.json();
          state.gapResolutions = Array.isArray(gaps) ? gaps : [];
        } catch {
          state.gapResolutions = [];
        }
      }
    } catch {
      state.baseTreesBundle = { trees: [], papers: {}, paperToTreeMap: {} };
      composeActiveBundle();
      showToast('命题证据树拉取失败，请检查网络连接');
    }

    rebuildQueue(null);
    if (urlCardParam) {
      jumpToCardById(urlCardParam, urlTreeParam);
    } else {
      renderCurrentCard(false);
    }
  }

  // Expose compile helper for verification / debugging without touching private keys
    window.__EP_APP__ = {
    IME_PASTE_SAFE_LIMIT,
    SINGLE_MD_BUNDLE_LIMIT,
    DLC_CATALOG,
    toggleDlcPack,
    composeActiveBundle,
    compileMarkdownPacket,
    compileSingleCardPacket,
    compileGapResearchBrief,
    compilePoolZipVolumes,
    compileSingleExportZipEntries,
    buildStoreZipBytes,
    exportTextWithImeGuard,
    parseAndApplyAiReceipt,
    searchAllCards,
    jumpToCardById,
    openFoilCard,
    setPoolMode,
    openSingleExportModal,
    toggleCurrentVote,
    undoLastDismiss,
    rebuildQueue,
    hydrateTreesBundle,
    importBackupObject,
    exportBackup,
    loadUserState,
    treeMatchesRoiSet,
    getState: () => state
  };

  init();
})();
