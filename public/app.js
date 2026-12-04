(() => {
  'use strict';

  const USER_STATE_KEY = 'apotheosis_user_state_v1';
  const LEGACY_STATE_KEY = 'ep_user_state_v1';
  // 可选：填入公开仓库 Issues 地址（如 'https://github.com/owner/repo/issues/new'）后自动在空白疑问旁开启一键提交公共榜
  const REPO_ISSUES_URL = '';
  const ALLOWED_TAGS = [
    '#睡眠恢复',
    '#力量抗阻',
    '#心肺耐力',
    '#饮食策略',
    '#补剂摄入',
    '#冷热暴露',
    '#认知专注',
    '#用眼体态'
  ];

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

  // 9 Deterministic Problem Quick-Packs built purely on controlled (a, o, tags) codes
  const QUICK_PACKS = [
    {
      id: 'qp_eye_neck',
      short: '用眼与颈背',
      label: '用眼疲劳与颈背不适',
      match: (c) => (hasAct(c, 'eye') && hasOut(c, 'VIG')) || (hasTag(c, '#用眼体态') && hasAct(c, 'goal', 'lift', 'stretch', 'sitbreak', 'foam', 'mindbody') && hasOut(c, 'PAI'))
    },
    {
      id: 'qp_vig_alert',
      short: '解困与警觉',
      label: '困倦、警觉与反应速度',
      match: (c) => hasAct(c, 'nap', 'caff', 'light', 'sleepext') && hasOut(c, 'VIG', 'ATT') && hasTag(c, '#认知专注', '#睡眠恢复') && !hasOut(c, 'BOD')
    },
    {
      id: 'qp_meal_glu',
      short: '餐后血糖',
      label: '进食顺序、搭配与血糖',
      match: (c) => hasOut(c, 'GLU') && (hasAct(c, 'mealord') || (hasAct(c, 'fiber') && hasTag(c, '#饮食策略') && !hasTag(c, '#补剂摄入')))
    },
    {
      id: 'qp_sleep_night',
      short: '入睡与夜醒',
      label: '入睡与夜间睡眠',
      match: (c) => hasOut(c, 'SLP') && hasAct(c, 'light', 'sleepext', 'notify', 'sound', 'air', 'caff', 'heat')
    },
    {
      id: 'qp_mem_retain',
      short: '复习与记忆',
      label: '复习与记忆保持',
      match: (c) => hasTag(c, '#认知专注') && hasAct(c, 'retr', 'intlv', 'actlrn') && hasOut(c, 'MEM')
    },
    {
      id: 'qp_bp_cardio',
      short: '运动与血压',
      label: '运动、呼吸与血压',
      match: (c) => hasOut(c, 'BP') && hasAct(c, 'aero', 'iso', 'hiit', 'breath', 'sitbreak')
    },
    {
      id: 'qp_body_comp',
      short: '饮食与体成分',
      label: '饮食、训练与体成分',
      match: (c) => hasTag(c, '#饮食策略') && hasAct(c, 'tre', 'prot', 'lift') && hasOut(c, 'BOD')
    },
    {
      id: 'qp_thermal_rec',
      short: '冷热与酸痛',
      label: '冷热暴露后的体温、体能与酸痛',
      match: (c) => hasTag(c, '#冷热暴露') && hasAct(c, 'cold', 'heat') && hasOut(c, 'THM', 'STR', 'PAI', 'END')
    },
    {
      id: 'qp_appetite_int',
      short: '饱腹与食量',
      label: '一餐吃多少、多久又饿',
      match: (c) => hasAct(c, 'mealord', 'portion') && hasOut(c, 'INT', 'APP')
    }
  ];

  function matchesQuickPack(card, packId) {
    if (!packId) return true;
    const spec = QUICK_PACKS.find((p) => p.id === packId);
    return spec ? Boolean(spec.match(card)) : true;
  }

  // Classic 5 conflict card matchers (cold shower vs CWI hypertrophy, caffeine sleep vs endurance, psyllium fiber)
  const CLASSIC_CONFLICT_PATTERNS = [
    (c) => (c.doi || '').toLowerCase().includes('10.1371/journal.pone.0161749') || /冷水.*缺勤|冷淋浴/.test(c.headline),
    (c) => (c.doi || '').toLowerCase().includes('10.1113/jp270570') || /冷水浸泡.*肌肥大|冰水.*增肌|抑制.*肌肥大/.test(c.headline + c.boundary),
    (c) => (c.doi || '').toLowerCase().includes('10.1093/sleep/zsae230') || (c.doi || '').toLowerCase().includes('10.5664/jcsm.3170') || /睡前.*咖啡因|咖啡因.*半衰期|咖啡因.*睡眠/.test(c.headline + c.enTitle),
    (c) => (c.doi || '').toLowerCase().includes('10.1136/bjsports-2018-100278') || (/caffeine/i.test(c.enTitle) && /endurance|exercise|time trial|performance/i.test(c.enTitle + c.enAbstract)),
    (c) => (c.doi || '').toLowerCase().includes('10.1097/jxx.0000000000000882') || /psyllium/i.test(c.enTitle + c.enAbstract) || /洋车前子/.test(c.headline + c.protocol)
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
    feedPackId: null,
    feedLikedOnly: false,
    foilTrail: [],
    poolMode: 'folder',
    singleExportCardId: null,
    singleIncludePrompt: true,
    lastDismissed: null,
    poolTier: '全部',
    selectedPoolTags: new Set(),
    checkedPoolIds: new Set(),
    includeAbstracts: true,
    userState: loadUserState(),
    mergedAliasMap: new Map(),
    gapResolutions: [],
    pendingGapAnchorOverride: null,
    exposureTimer: null,
    switchTimer: null,
    editingNoteCardId: null,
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
        anchorCardIds: g.anchorCardIds.map(toApoId).filter((x) => x.startsWith('APO_')),
        question: g.question.trim(),
        createdAt: Number(g.createdAt || Date.now())
      }))
      .filter((g) => g.anchorCardIds.length > 0);
  }

  function loadUserState() {
    const nowTs = Date.now();
    const fallback = {
      schemaVersion: 1,
      firstUsedAt: nowTs,
      lastBackupAt: 0,
      notesSinceBackup: 0,
      theme: 'dark',
      customCards: [],
      profileTags: [],
      ucbStats: {},
      boostedCardIds: {},
      gapQuestions: [],
      items: {}
    };
    try {
      const raw = localStorage.getItem(USER_STATE_KEY) || localStorage.getItem(LEGACY_STATE_KEY);
      if (!raw) return fallback;
      const parsed = JSON.parse(raw);

      const migratedItems = {};
      if (parsed.items && typeof parsed.items === 'object') {
        for (const [k, v] of Object.entries(parsed.items)) {
          migratedItems[toApoId(k)] = v;
        }
      }

      const migratedBoosts = {};
      if (parsed.boostedCardIds && typeof parsed.boostedCardIds === 'object') {
        for (const [k, v] of Object.entries(parsed.boostedCardIds)) {
          migratedBoosts[toApoId(k)] = v;
        }
      }

      const migratedCustom = Array.isArray(parsed.customCards)
        ? parsed.customCards.map((c) => (c && c.id ? { ...c, id: toApoId(c.id) } : c))
        : [];

      return {
        schemaVersion: 1,
        firstUsedAt: Number(parsed.firstUsedAt || nowTs),
        lastBackupAt: Number(parsed.lastBackupAt || 0),
        notesSinceBackup: Number(parsed.notesSinceBackup || 0),
        theme: parsed.theme === 'light' ? 'light' : 'dark',
        customCards: migratedCustom,
        profileTags: Array.isArray(parsed.profileTags) ? parsed.profileTags : [],
        ucbStats: parsed.ucbStats && typeof parsed.ucbStats === 'object' ? parsed.ucbStats : {},
        boostedCardIds: migratedBoosts,
        gapQuestions: normalizeGapQuestions(parsed.gapQuestions),
        items: migratedItems
      };
    } catch {
      return fallback;
    }
  }

  function saveUserState() {
    try {
      localStorage.setItem(USER_STATE_KEY, JSON.stringify(state.userState));
    } catch {
      showToast('本地存储空间不足，建议立即导出备份');
    }
    updateBackupIndicator();
  }

  function getItemState(cardId) {
    const existing = state.userState.items[cardId];
    if (existing) {
      const vote = existing.vote === 1 ? 1 : (existing.vote === -1 ? -1 : 0);
      return {
        read: false,
        inPool: false,
        vote: 0,
        taboo: false,
        note: '',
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
      updatedAt: 0
    };
  }

  function patchItemState(cardId, patch, countForBackup = false) {
    const prev = getItemState(cardId);
    state.userState.items[cardId] = {
      ...prev,
      ...patch,
      updatedAt: Date.now()
    };
    if (countForBackup) {
      state.userState.notesSinceBackup = (state.userState.notesSinceBackup || 0) + 1;
    }
    saveUserState();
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

  function applyTheme(theme) {
    const resolved = theme === 'light' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', resolved);
    $('meta-theme-color').setAttribute('content', resolved === 'light' ? '#F6F8FA' : '#0E1014');
    state.userState.theme = resolved;
    saveUserState();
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
    return state.mergedAliasMap.get(clean) || clean;
  }

  function mergeCards(packCards) {
    const map = new Map();
    const aliasMap = new Map();
    for (const c of packCards) {
      if (c && c.id) {
        map.set(c.id, c);
        if (Array.isArray(c.mergedFromIds)) {
          c.mergedFromIds.forEach((oldId) => {
            if (oldId) aliasMap.set(toApoId(oldId), c.id);
          });
        }
      }
    }
    for (const c of state.userState.customCards || []) {
      if (c && c.id && !map.has(c.id) && !aliasMap.has(c.id)) {
        map.set(c.id, c);
      }
    }
    state.mergedAliasMap = aliasMap;
    state.cards = Array.from(map.values());

    // Migrate any user pool/note state from absorbed sibling IDs onto the surviving Master Card
    let migrated = false;
    aliasMap.forEach((primaryId, oldId) => {
      const oldSt = state.userState.items[oldId];
      if (!oldSt) return;
      const curSt = getItemState(primaryId);
      const mergedNote = [curSt.note, oldSt.note].map((s) => (s || '').trim()).filter(Boolean);
      const dedupNote = Array.from(new Set(mergedNote)).join('；');
      const nextInPool = Boolean(curSt.inPool || oldSt.inPool);
      const nextVote = (curSt.vote === 1 || oldSt.vote === 1)
        ? 1
        : ((!nextInPool && (curSt.vote === -1 || oldSt.vote === -1)) ? -1 : 0);
      state.userState.items[primaryId] = {
        ...curSt,
        read: Boolean(curSt.read || oldSt.read),
        inPool: nextInPool,
        vote: nextVote,
        note: dedupNote,
        updatedAt: Math.max(Number(curSt.updatedAt || 0), Number(oldSt.updatedAt || 0), Date.now())
      };
      delete state.userState.items[oldId];
      migrated = true;
    });
    if (migrated) saveUserState();
  }

  // Decayed Split-Tag UCB1 + Multi-Axis Sliding-Window MMR Cooldown (v15)
  function recordBehavior(card, rewardDelta, countImpression = false) {
    if (!card || !Array.isArray(card.tags) || card.tags.length === 0) return;
    if (!state.userState.ucbStats) state.userState.ucbStats = {};
    if (!state.userState.boostedCardIds) state.userState.boostedCardIds = {};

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
    });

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
    if (filterBtn) {
      const hasExtra = Boolean(activePack) || state.feedLikedOnly || state.feedTier === '全部' || state.feedPopSet.size > 0 || state.feedTagSet.size > 0;
      filterBtn.classList.toggle('has-filter', hasExtra);
      if (activePack) {
        filterBtn.textContent = activePack.short;
        filterBtn.setAttribute('aria-label', `当前速查包：${activePack.label}（点击打开筛选面板）`);
      } else if (state.feedLikedOnly) {
        filterBtn.textContent = '只看赞过';
        filterBtn.setAttribute('aria-label', '当前筛选：只看赞过（点击打开筛选面板）');
      } else {
        filterBtn.textContent = hasExtra ? '筛选 · 已启用' : '筛选';
        filterBtn.setAttribute('aria-label', '打开多维客观筛选面板');
      }
    }
    if (groupEl) {
      groupEl.classList.toggle('has-pack', Boolean(activePack));
    }
    if (clearPackBtn) {
      clearPackBtn.classList.toggle('hidden', !activePack);
    }
  }

  function renderFeedFilterPanel() {
    const panel = $('feed-filter-panel');
    if (!panel) return;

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
      cntEl.textContent = `当前筛选匹配 ${state.queue.length} / ${state.cards.length} 张主卡`;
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
      if (state.feedPopSet.size > 0 && !state.feedPopSet.has(c.popCategory || '常规成人')) return false;
      if (state.feedTagSet.size > 0) {
        const hit = (c.tags || []).some((t) => state.feedTagSet.has(t));
        if (!hit) return false;
      }
      if (state.feedPackId && !matchesQuickPack(c, state.feedPackId)) return false;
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

  function jumpToCardById(cardId) {
    const canonId = resolveCanonicalCardId(cardId);
    const target = state.cards.find((c) => c.id === canonId);
    if (!target) {
      showToast(`未在当前题库找到卡片 #${cardId}`);
      return false;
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
    if (state.feedPopSet.size > 0 && !state.feedPopSet.has(target.popCategory || '常规成人')) {
      state.feedPopSet.clear();
    }
    if (state.feedTagSet.size > 0 && !(target.tags || []).some((t) => state.feedTagSet.has(t))) {
      state.feedTagSet.clear();
    }
    if (state.feedPackId && !matchesQuickPack(target, state.feedPackId)) {
      state.feedPackId = null;
    }
    rebuildQueue(target.id);
    renderCurrentCard(true);
    showToast(`已跳转至文献卡 #${target.id}`);
    return true;
  }

  function updatePoolCountBadge() {
    const poolCount = state.cards.filter((c) => getItemState(c.id).inPool).length;
    $('pool-count').textContent = String(poolCount);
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
        $('card-tier-badge').textContent = '空';
        const dBadge = $('card-design-badge');
        if (dBadge) dBadge.textContent = '无匹配';
        $('card-sample-badge').textContent = '当前筛选下暂无卡片';
        $('card-headline').textContent = '当前筛选条件无匹配文献，请点击顶栏「筛选」重置条件';
        const expBar = $('explore-warning-bar');
        if (expBar) expBar.classList.add('hidden');
        $('slot-label-1').textContent = '怎么测的';
        $('slot-label-2').textContent = '结果反差';
        $('slot-val-1').textContent = '—';
        $('slot-val-2').textContent = '—';
        $('card-tags').innerHTML = '';
        $('card-citation').textContent = '';
        const cav = $('card-caveat-bar');
        if (cav) cav.textContent = '学术文献客观参数摘录，非医疗或行动建议';
        const foilBox = $('card-foil-box');
        if (foilBox) foilBox.classList.add('hidden');
        $('card-index-flag').textContent = '0/0';
        return;
      }

      const isFoilView = state.foilTrail.length > 0;
      const st = getItemState(card.id);
      if (!isFoilView) {
        state.laneCursors[state.feedTier] = card.id;
      }
      const cLane = normalizeLane(card.lane || cLaneFallback(card));
      function cLaneFallback(c) { return c.tier; }
      const isExplore = cLane === '前沿探索';
      if (feedView) {
        feedView.classList.toggle('is-explore-card', isExplore);
      }

      const tierBadge = $('card-tier-badge');
      tierBadge.textContent = cLane;
      tierBadge.className = `badge ${isExplore ? 'badge-explore' : 'badge-robust'}`;

      const designBadge = $('card-design-badge');
      if (designBadge) {
        designBadge.textContent = card.designBadge || '实证研究';
      }

      $('card-sample-badge').textContent = card.popBadge || card.sampleBadge || '';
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

      // Persistent crimson warning banner for Frontier Exploration cards
      const expBar = $('explore-warning-bar');
      if (expBar) {
        if (isExplore) {
          const reasonHead = String(card.caveatNote || '').split('｜')[0] || '小样本或特殊条件试验记录 · 尚未形成广泛共识';
          expBar.textContent = `⚠️ ${reasonHead}（非日常行动建议）`;
          expBar.classList.remove('hidden');
        } else {
          expBar.classList.add('hidden');
        }
      }

      // Human-language two-box experiment story (怎么测的 + 结果反差)
      $('slot-label-1').textContent = '怎么测的';
      $('slot-label-2').textContent = '结果反差';
      $('slot-val-1').textContent = card.methodText || card.protocol || '—';
      $('slot-val-2').textContent = card.resultText || card.boundary || '—';

      const cavBar = $('card-caveat-bar');
      if (cavBar) {
        const rawCav = String(card.caveatNote || '学术文献客观参数摘录，非医疗或行动建议');
        cavBar.textContent = isExplore && rawCav.includes('｜')
          ? rawCav.split('｜').slice(1).join('｜')
          : rawCav;
      }

      const tagsEl = $('card-tags');
      tagsEl.innerHTML = '';
      (card.tags || []).forEach((tag) => {
        const span = document.createElement('span');
        span.className = 'tag-pill';
        span.textContent = tag;
        tagsEl.appendChild(span);
      });

      const suppCount = Array.isArray(card.supportingRefs) ? card.supportingRefs.length : 0;
      const suppLabel = suppCount > 0 ? ` · 聚合 ${suppCount + 1} 篇实证` : '';
      const citedNum = Number(card.citedCount || 0);
      const citedLabel = citedNum > 0 ? ` · 被引 ${citedNum} 次` : '';
      $('card-citation').textContent = `${card.journal || ''}${citedLabel}${suppLabel}`;

      // Counter-evidence / boundary foil links (max 2 symmetric objective foil pills)
      const foilBox = $('card-foil-box');
      if (foilBox) {
        const foils = Array.isArray(card.foils) ? card.foils.slice(0, 2) : [];
        foilBox.innerHTML = '';
        if (foils.length > 0) {
          foils.forEach((f) => {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'foil-item-btn';
            const relSpan = document.createElement('span');
            relSpan.className = 'foil-rel-tag';
            relSpan.textContent = `⇄ ${f.rel || '边界对照'}`;
            const capSpan = document.createElement('span');
            capSpan.className = 'foil-caption-text';
            capSpan.textContent = f.caption || '查看库内关联边界研究';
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

      // Personal note preview & vote controls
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

  function toggleCurrentPool(fromGesture = false) {
    const card = currentCard();
    if (!card) return;
    const prev = getItemState(card.id);
    const nextInPool = !prev.inPool;
    const nextVote = (nextInPool && prev.vote === -1) ? 0 : prev.vote;
    patchItemState(card.id, { inPool: nextInPool, vote: nextVote }, nextInPool);
    if (nextInPool) {
      state.checkedPoolIds.add(card.id);
      recordBehavior(card, 2.0);
      if (prev.vote === -1) rebuildQueue(card.id);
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
    state.lastDismissed = null;
    patchItemState(snap.id, { vote: snap.prevVote || 0, inPool: Boolean(snap.prevInPool) }, false);
    if (snap.wasChecked) state.checkedPoolIds.add(snap.id);
    if (state.userState.boostedCardIds) {
      delete state.userState.boostedCardIds[snap.id];
      saveUserState();
    }
    state.foilTrail = [];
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
      patchItemState(card.id, { vote: nextVote }, nextVote === 1);
      recordBehavior(card, nextVote === 1 ? 1.4 : -0.8);
      if (prev.vote === -1) {
        state.foilTrail = [];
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
      // Un-dismiss if already folded (e.g., inspecting via search or folded list)
      if (prev.vote === -1) {
        patchItemState(card.id, { vote: 0 }, false);
        state.foilTrail = [];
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

      state.lastDismissed = {
        id: card.id,
        prevVote: prev.vote || 0,
        prevInPool: Boolean(prev.inPool),
        wasChecked: state.checkedPoolIds.has(card.id)
      };
      patchItemState(card.id, { vote: -1, inPool: false, read: true }, false);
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

  // Abstract drawer
  function openAbstractDrawer() {
    const card = currentCard();
    if (!card) return;
    clearTimeout(state.exposureTimer);
    recordBehavior(card, 1.0);

    const oaBadge = $('abs-oa-badge');
    oaBadge.textContent = card.isOpenAccess ? 'Open Access' : 'Abstract Only';
    oaBadge.className = card.isOpenAccess ? 'abs-badge' : 'abs-badge subtle';
    $('abs-id-badge').textContent = `${card.id}${card.pmid ? ' · PMID ' + card.pmid : ''}`;
    $('abs-en-title').textContent = card.enTitle || '';
    $('abs-en-authors').textContent = card.enAuthors || '';
    const absCited = Number(card.citedCount || 0);
    $('abs-journal-cite').textContent = `${card.journal || ''}${absCited > 0 ? ' · Cited ' + absCited : ''}`;
    $('abs-en-text').textContent = card.enAbstract || '';

    const foilsWrap = $('abs-foils-wrap');
    if (foilsWrap) {
      const foils = Array.isArray(card.foils) ? card.foils : [];
      foilsWrap.innerHTML = '';
      if (foils.length > 0) {
        foilsWrap.classList.remove('hidden');
        const ft = document.createElement('div');
        ft.className = 'abs-supporting-title';
        ft.textContent = `⇄ 库内关联边界 / 反向实测对照（${foils.length} 篇）`;
        foilsWrap.appendChild(ft);
        foils.forEach((f) => {
          const fc = state.cards.find((x) => x.id === f.withId);
          if (!fc) return;
          const row = document.createElement('div');
          row.className = 'abs-supporting-item';
          const hd = document.createElement('div');
          hd.className = 'abs-supporting-head';
          const sp = document.createElement('span');
          sp.textContent = `[${f.rel}] #${fc.id} · ${fc.tier} · ${fc.designBadge || ''}`;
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

    const suppWrap = $('abs-supporting-wrap');
    if (suppWrap) {
      const refs = Array.isArray(card.supportingRefs) ? card.supportingRefs : [];
      suppWrap.innerHTML = '';
      if (refs.length > 0) {
        suppWrap.classList.remove('hidden');
        const titleEl = document.createElement('div');
        titleEl.className = 'abs-supporting-title';
        titleEl.textContent = `同方向已合并佐证研究（共 ${refs.length} 篇相近试验，已去重聚合）`;
        suppWrap.appendChild(titleEl);
        refs.forEach((r) => {
          const item = document.createElement('div');
          item.className = 'abs-supporting-item';

          const head = document.createElement('div');
          head.className = 'abs-supporting-head';
          const metaSpan = document.createElement('span');
          metaSpan.textContent = `[${r.tier || '实证'}] ${r.designBadge || r.sampleBadge || ''} · ${r.journal || ''} · Cited ${Number(r.citedCount || 0)}`;
          head.appendChild(metaSpan);
          if (r.doiUrl) {
            const link = document.createElement('a');
            link.className = 'abs-supporting-link';
            link.href = r.doiUrl;
            link.target = '_blank';
            link.rel = 'noopener noreferrer';
            link.textContent = 'DOI ↗';
            head.appendChild(link);
          }

          const hl = document.createElement('div');
          hl.className = 'abs-supporting-hl';
          hl.textContent = r.headline || r.enTitle || '';

          const proto = document.createElement('div');
          proto.className = 'abs-supporting-proto';
          proto.textContent = `实验细节：${r.methodText || r.protocol || '—'}`;

          item.appendChild(head);
          item.appendChild(hl);
          item.appendChild(proto);
          suppWrap.appendChild(item);
        });
      } else {
        suppWrap.classList.add('hidden');
      }
    }

    const doiLink = $('abs-doi-link');
    doiLink.href = card.doiUrl || (card.doi ? `https://doi.org/${card.doi}` : '#');

    const pmidLink = $('abs-pmid-link');
    if (card.pmid) {
      pmidLink.href = `https://pubmed.ncbi.nlm.nih.gov/${card.pmid}/`;
      pmidLink.classList.remove('hidden');
    } else {
      pmidLink.classList.add('hidden');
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
    const card = state.cards.find((c) => c.id === cardId);
    if (!card) return;
    state.editingNoteCardId = cardId;
    const st = getItemState(cardId);
    $('note-modal-headline').textContent = card.headline;
    $('note-textarea').value = st.note || '';
    $('note-modal').classList.remove('hidden');
    setTimeout(() => $('note-textarea').focus(), 40);
  }

  function closeNoteModal() {
    $('note-modal').classList.add('hidden');
    state.editingNoteCardId = null;
  }

  function saveNoteFromModal() {
    const cid = state.editingNoteCardId;
    if (!cid) return;
    const text = $('note-textarea').value.trim();
    const prev = getItemState(cid);
    const shouldCount = Boolean(text && text !== (prev.note || '').trim());
    const nextVote = (text && prev.vote === -1) ? 0 : prev.vote;
    // Writing a note optionally keeps/auto-pools if text is non-empty
    patchItemState(cid, { note: text, inPool: text ? true : prev.inPool, vote: nextVote }, shouldCount);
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
    picked.forEach((c) => {
      patchItemState(c.id, { inPool: true }, true);
      state.checkedPoolIds.add(c.id);
    });
    if ((!state.userState.gapQuestions || state.userState.gapQuestions.length === 0) && state.gapResolutions.length > 0) {
      state.userState.gapQuestions = state.gapResolutions.map((res) => ({
        id: res.id,
        anchorCardIds: Array.isArray(res.anchorCardIds) ? res.anchorCardIds.slice() : [],
        question: res.question,
        createdAt: Date.now()
      }));
      saveUserState();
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

    const itemSet = new Set(gapItem.anchorCardIds || []);
    let best = null;
    let bestOverlap = 0;
    state.gapResolutions.forEach((r) => {
      const overlap = (r.anchorCardIds || []).filter((id) => itemSet.has(id)).length;
      if (overlap >= 2 && overlap > bestOverlap) {
        bestOverlap = overlap;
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
          label: `${axisTitle}（#${pair[0].slice(4, 8)}×#${pair[1].slice(4, 8)}）`,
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
        const overlaps = (r.anchorCardIds || []).filter((id) => checkedIds.has(id));
        if (overlaps.length >= 1) {
          suggestions.push({
            axis: r.id,
            label: r.status === 'resolved' ? '经典疑问·已回填实证' : '经典疑问·科学空白',
            question: r.question,
            anchors: r.anchorCardIds.slice(0, 4)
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
        const c = cardMap.get(aid);
        if (c) {
          lines.push(`  - [#${aid}] ${c.headline}（${c.journal || ''} | ${c.doiUrl || ''}）`);
        } else {
          lines.push(`  - [#${aid}]`);
        }
      });

      if (matched && matched.status === 'resolved' && Array.isArray(matched.resolvedCardIds) && matched.resolvedCardIds.length > 0) {
        lines.push('- **已回填直接实证文献**：');
        matched.resolvedCardIds.forEach((rid) => {
          const rc = cardMap.get(rid);
          if (rc) {
            lines.push(`  - [#${rid}] ${rc.headline} | 方案：${rc.protocol}（${rc.journal || ''} | ${rc.doiUrl || ''}）`);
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
    // 1. 中立合规文献参数包说明头（纯客观研究参数摘录与外部工具交叉核查说明）
    lines.push('# 同行评审文献客观参数汇总包（供个人笔记或外部工具交叉核查）');
    lines.push('');
    lines.push('## 1. 文献参数说明与交叉核查要求');
    lines.push('本数据包内全部条目均忠实摘录自**公开同行评审学术期刊论文**，附有确切作者、期刊年份、研究设计（Meta分析 / RCT 等）、样本规模及可核验的 `PMID` / `DOI` 永久学术标识符（仅作公开科研文献客观参数整理，非医疗处方或平台推荐）。');
    lines.push('若将本参数包交由外部分析工具进行日程错峰或文献对比，请遵循以下客观核查准则：');
    lines.push('- **严格区分证据等级**：将 `[主干实证]`（多项干预研究荟萃分析或大样本常规成人 RCT）与 `[前沿探索]`（单篇小样本初探 / 特种环境 / 队列荟萃·仅相关 / 观察队列 / 动物机制）严格区分，不得将相关性观察队列或小样本记录夸大为普适因果结论，每处引用须标注 `[#APO_xxx｜期刊·年份]`。');
    lines.push('- **交叉核对生理拮抗与半衰期冲突**：逐条核对原始实验剂量与时间窗，主动识别条目间的生理拮抗、吸收干扰或半衰期叠加冲突（如练后冷水浸泡钝化肌肥大信号、咖啡因半衰期影响夜间睡眠、粘性膳食纤维延缓同期营养素吸收等）。');
    lines.push('- **受试样本边界核查**：逐条检查各文献的「受试样本与分类」，若原研究局限于特定性别、年龄段、运动水平或特种环境，请明确提示样本外推局限。');
    lines.push('- **证据空白探测**：若两项研究之间存在现有实验尚未覆盖的中间参数或时间窗断层，请在末尾单独列出 **`【证据空白提示】`**。');
    lines.push('- **排表回执代码块（可选，用于一键同步回本地卡片批注）**：若生成时间窗笔记，可在末尾附 ```json 代码块：`{"notes":[{"id":"APO_xxx","note":"<=36字个人备忘"}],"gaps":[{"anchorCardIds":["APO_xxx","APO_yyy"],"question":"跨文献参数疑问"}]}`。');
    if (activeProfileTags.length > 0) {
      lines.push(`- **个体化动态适配要求**：请结合用户当前启用的个人状态标签（${activeProfileTags.map((t) => '`' + t.text + '`').join('、')}），针对性折算剂量、调整作息窗口或规避敏感风险。`);
    }
    if (conflictWarnings.length > 0) {
      lines.push('');
      lines.push('### ⚡ 编译器本地预检到的潜在冲突点（请 AI 重点核查错峰）');
      conflictWarnings.forEach((w) => lines.push(`- ${w}`));
    }
    lines.push('');

    // Hook C: 跨卡中间值 / 边界疑问动态段落（联动离线鉴真与回填实证卡）
    if (linkedGaps.length > 0) {
      const cardMap = new Map(state.cards.map((c) => [c.id, c]));
      lines.push('## 【我重点追问的跨卡中间值 / 边界疑问】');
      lines.push('请结合底层英文原摘要实验参数与生理学机制，重点推演以下跨卡疑问的合理安全区间或试错建议：');
      linkedGaps.forEach((g, idx) => {
        lines.push(`${idx + 1}. **[${g.anchorCardIds.map((id) => '#' + resolveCanonicalCardId(id)).join(' × ')}]**：${g.question}`);
        const matched = matchGapResolution(g);
        if (matched) {
          if (matched.status === 'resolved' && Array.isArray(matched.resolvedCardIds) && matched.resolvedCardIds.length > 0) {
            const refNotes = matched.resolvedCardIds.map((rid) => {
              const rc = cardMap.get(resolveCanonicalCardId(rid));
              return rc ? `#${rc.id}(${rc.headline}｜${rc.protocol}｜DOI:${rc.doi})` : `#${rid}`;
            }).join('、');
            lines.push(`   - [离线核验：已回填实证卡 ${refNotes} — ${matched.resolutionNote || ''}]`);
          } else {
            const picoHint = matched.pico && matched.pico.title ? `｜参考PICO草案：${matched.pico.title}` : '';
            lines.push(`   - [离线核验：确认文献空白 — ${matched.resolutionNote || ''}${picoHint}]`);
          }
        }
      });
      lines.push('');
    }

    // 2. 已选文献客观参数汇总
    lines.push(`## 2. 已选文献客观参数清单（共 ${selected.length} 篇主文献）`);
    if (selected.length === 0) {
      lines.push('_（当前未勾选任何文献，请在便签池勾选后重新导出）_');
    } else {
      selected.forEach((c, idx) => {
        const st = getItemState(c.id);
        const tagStr = (c.tags || []).join(' ');
        const cLane = normalizeLane(c.lane || c.tier);
        const pmidPart = c.pmid ? ` | PMID: ${c.pmid}` : '';
        const doiPart = c.doiUrl ? ` | DOI: ${c.doiUrl}` : '';
        lines.push(`${idx + 1}. **[#${c.id}] [${cLane}｜${c.designBadge || c.sampleBadge}] ${c.headline}**`);
        lines.push(`   - **文献依据**：${c.enAuthors || 'Authors'} (*${c.journal || 'Journal'}*，被引 ${Number(c.citedCount || 0)} 次)${pmidPart}${doiPart}`);
        lines.push(`   - **受试样本与分类**：${tagStr} ｜ 人群分类：${c.popCategory || '常规成人'}（${c.popBadge || c.subject}）`);
        lines.push(`   - **怎么测的**：${c.methodText || c.protocol}`);
        lines.push(`   - **结果反差**：${c.resultText || c.boundary}`);
        lines.push(`   - **原文披露边界**：${c.caveatNote || '学术文献客观参数摘录，非医疗或行动建议'}`);
        if (Array.isArray(c.supportingRefs) && c.supportingRefs.length > 0) {
          const suppBrief = c.supportingRefs
            .slice(0, 4)
            .map((r) => `${r.journal || ''}《${r.headline}》(${r.protocol}${r.doi ? ' | DOI:' + r.doi : ''})`)
            .join('；');
          lines.push(`   - **聚合同向佐证（另含 ${c.supportingRefs.length} 篇相近独立研究）**：${suppBrief}`);
        }
        if (st.note && st.note.trim()) {
          lines.push(`   - **个人批注 / 既有偏好**：${st.note.trim()}`);
        }
      });
    }
    lines.push('');

    // 3. 底层原始英文实验摘要库
    if (includeAbs && selected.length > 0) {
      lines.push('## 3. 底层原始英文实验摘要库（供核对精确实验参数、样本特征与统计学边界）');
      selected.forEach((c) => {
        const pmidPart = c.pmid ? ` | PMID: ${c.pmid}` : '';
        const oaPart = c.isOpenAccess ? 'Open Access' : 'Indexed Abstract';
        lines.push(`### [#${c.id}] ${c.enTitle}`);
        lines.push(`- **Provenance**: ${c.enAuthors || 'Unknown'} | ${c.journal} | Study: ${c.sampleBadge} | Cited: ${c.citedCount} | ${oaPart}${pmidPart} | ${c.doiUrl}`);
        lines.push(`- **Abstract**: ${c.enAbstract}`);
        if (Array.isArray(c.supportingRefs) && c.supportingRefs.length > 0) {
          lines.push(`- **Consolidated Sibling Studies (${c.supportingRefs.length})**: ` + c.supportingRefs.map((r) => `[${r.journal}] ${r.enTitle} (${r.doiUrl || r.doi || ''})`).join(' ; '));
        }
        lines.push('');
      });
    }

    lines.push('---');
    lines.push('## 4. 用户个体状态基线与排表前提：');
    if (activeProfileTags.length > 0) {
      lines.push(`- **已启用个人状态与目标标签**：${activeProfileTags.map((t) => t.text).join(' | ')}`);
    } else {
      lines.push('- **默认个体基线**：当前未额外指定特殊限制标签，请按「无重大慢性病与药物冲突的常规成年人作息」编排，并在方案开头用 1-2 句话提醒用户需自行核对排除的基础生理禁忌（如血压、胃肠耐受、孕哺或用药交互）。');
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
      const tokens = estimateTokens(markdown);
      $('pool-stats').textContent = `已选 ${selectedCount} 条 · 约 ${tokens.toLocaleString()} tokens`;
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
      if (match[1] && match[1].includes('APO_')) {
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
    const cardMap = new Map(state.cards.map((c) => [c.id, c]));
    let updatedNotes = 0;
    let addedGaps = 0;

    payload.notes.forEach((entry) => {
      if (!entry || typeof entry !== 'object') return;
      const cid = resolveCanonicalCardId(entry.id || entry.cardId || '');
      const note = String(entry.note || '').trim().slice(0, 120);
      if (!cardMap.has(cid) || !note) return;
      patchItemState(cid, { note, inPool: true }, true);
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
    saveUserState();
    if ($('pool-sheet').classList.contains('open')) {
      renderPoolSheet();
    }
    renderCurrentCard(false);
    return { ok: true, updatedNotes, addedGaps };
  }

  // Proposal C: Full-Pack Instant Search inside Pool Sheet
  function searchAllCards(rawQuery, limit = 25) {
    const q = String(rawQuery || '').trim().toLowerCase();
    if (!q) return { total: 0, hits: [] };
    const terms = q.split(/\s+/).filter(Boolean);
    const scored = [];

    for (const c of state.cards) {
      const idStr = (c.id || '').toLowerCase();
      const doiStr = (c.doi || '').toLowerCase();
      const pmidStr = String(c.pmid || '').toLowerCase();
      const hlStr = (c.headline || '').toLowerCase();
      const tagStr = (c.tags || []).join(' ').toLowerCase();
      const bodyStr = `${c.designBadge || ''} ${c.popCategory || ''} ${c.popBadge || ''} ${c.methodText || ''} ${c.resultText || ''} ${c.subject || ''} ${c.protocol || ''} ${c.enTitle || ''} ${c.journal || ''}`.toLowerCase();
      const suppBlob = Array.isArray(c.supportingRefs)
        ? c.supportingRefs.map((r) => `${r.id || ''} ${r.pmid || ''} ${r.doi || ''} ${r.headline || ''} ${r.protocol || ''} ${r.enTitle || ''}`).join(' ').toLowerCase()
        : '';
      const fullBlob = `${idStr} ${pmidStr} ${doiStr} ${normalizeLane(c.lane || c.tier)} ${hlStr} ${tagStr} ${bodyStr} ${suppBlob}`;

      if (!terms.every((t) => fullBlob.includes(t))) continue;

      let score = Math.min(5, Number(c.citedCount || 0) / 200);
      for (const t of terms) {
        if (idStr.includes(t) || pmidStr === t || doiStr.includes(t)) score += 100;
        if (hlStr.includes(t)) score += 20;
        if (tagStr.includes(t)) score += 10;
        if (bodyStr.includes(t)) score += 5;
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
      metaEl.textContent = `输入中英文关键词毫秒级检索全部 ${state.cards.length} 张实证卡，可一键入池或跳转阅读`;
      return;
    }

    const { total, hits } = searchAllCards(q, 25);
    metaEl.textContent = total === 0
      ? `未找到匹配「${q}」的卡片`
      : `共找到 ${total} 张匹配实证卡${total > hits.length ? `（展示前 ${hits.length} 张）` : ''}`;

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
      dSpan.textContent = card.designBadge || card.popBadge || '实证';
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
      proto.textContent = `实测：${card.resultText || card.protocol}`;

      const actions = document.createElement('div');
      actions.className = 'pool-item-actions';

      const viewBtn = document.createElement('button');
      viewBtn.type = 'button';
      viewBtn.className = 'pool-mini-btn';
      viewBtn.textContent = '查看原卡';
      viewBtn.addEventListener('click', () => jumpToCardById(card.id));

      const expBtn = document.createElement('button');
      expBtn.type = 'button';
      expBtn.className = 'pool-mini-btn share-mini-btn';
      expBtn.textContent = '📤 导单卡';
      expBtn.addEventListener('click', () => openSingleExportModal(card.id));

      const poolBtn = document.createElement('button');
      poolBtn.type = 'button';
      poolBtn.className = 'pool-mini-btn';
      poolBtn.textContent = st.inPool ? '★ 已入池' : '☆ 入池';
      poolBtn.addEventListener('click', () => {
        const cur = getItemState(card.id);
        const nextPool = !cur.inPool;
        const nextVote = (nextPool && cur.vote === -1) ? 0 : cur.vote;
        patchItemState(card.id, { inPool: nextPool, vote: nextVote }, nextPool);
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
      title.textContent = `#${card.id.slice(4, 8)} · ${card.headline}`;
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
      dSpan.textContent = card.designBadge || card.popBadge || '实证';
      const cidSpan = document.createElement('button');
      cidSpan.type = 'button';
      cidSpan.className = 'pool-item-id';
      cidSpan.textContent = `#${card.id}`;
      cidSpan.title = '点击返回主视图查看此卡片';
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

      if (state.poolMode === 'folder' && card.resultText) {
        const dig = document.createElement('div');
        dig.className = 'pool-item-digest';
        dig.textContent = `实测反差：${card.resultText}`;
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
      shareBtn.textContent = '📤 导单卡';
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
  function getCardDeepLinkUrl(cardId) {
    const base = window.location.origin && window.location.origin !== 'null'
      ? `${window.location.origin}${window.location.pathname}`
      : 'https://chendechuan117-create.github.io/paper-cards-pwa/';
    return `${base}?card=${encodeURIComponent(cardId)}`;
  }

  function compileSingleCardPacket(rawCardOrId, includePrompt = true) {
    const card = typeof rawCardOrId === 'string'
      ? state.cards.find((c) => c.id === resolveCanonicalCardId(rawCardOrId))
      : rawCardOrId;
    if (!card) return { markdown: '', tokens: 0, card: null };

    const st = getItemState(card.id);
    const cLane = normalizeLane(card.lane || card.tier);
    const isPreprint = String(card.doi || '').toLowerCase().startsWith('10.1101/') || String(card.designBadge || '').includes('预印本');
    const doiUrl = card.doiUrl || (card.doi ? `https://doi.org/${card.doi}` : '');
    const pmidUrl = card.pmid ? `https://pubmed.ncbi.nlm.nih.gov/${card.pmid}/` : '';
    const citedNum = Number(card.citedCount || 0);
    const oaLabel = card.isOpenAccess ? 'Open Access 开放获取' : '期刊索引摘要';
    const searchKey = `"${card.enTitle || card.headline}"${card.doi ? ' ' + card.doi : (card.pmid ? ' PMID ' + card.pmid : '')}`;
    const cardMap = new Map(state.cards.map((c) => [c.id, c]));
    const activeProfileTags = getActiveProfileTags();

    const lines = [];
    lines.push(`# 单篇实证文献资料卡 [#${card.id}]`);
    lines.push(`> **核心发现摘录**：${card.headline}`);
    lines.push('');
    lines.push('## 1. 原文溯源与联网检索地址（供检索全文核验）');
    lines.push(`- **英文原题 (Exact Title)**：${card.enTitle || '—'}`);
    lines.push(`- **作者与发表来源**：${card.enAuthors || 'Authors'} ｜ *${card.journal || 'Academic Journal'}*${isPreprint ? ' [预印本]' : ''}`);
    lines.push(`- **研究设计与等级**：${cLane} · ${card.designBadge || '实证研究'} · 入库被引 ${citedNum} 次 · ${oaLabel}`);
    lines.push(`- **受试人群与样本**：${card.popCategory || '常规成人'}（${card.popBadge || card.subject || '—'}） ｜ 主题：${(card.tags || []).join('、')}`);
    if (doiUrl) {
      lines.push(`- **DOI 原文地址**：${doiUrl}${card.doi ? ` （DOI: \`${card.doi}\`）` : ''}`);
    }
    if (pmidUrl) {
      lines.push(`- **PubMed 官方档案**：${pmidUrl} （PMID: \`${card.pmid}\`）`);
    }
    lines.push(`- **精确联网检索串**：\`${searchKey}\``);
    lines.push(`- **卡片回溯链接**：${getCardDeepLinkUrl(card.id)}`);
    lines.push('');

    lines.push('## 2. 卡片结构化实验提炼');
    lines.push(`- **怎么测的**：${card.methodText || card.protocol || '—'}`);
    lines.push(`- **结果反差**：${card.resultText || card.boundary || '—'}`);
    lines.push(`- **原文披露边界**：${card.caveatNote || '学术文献客观参数摘录，非医疗或行动建议'}`);
    if (st.note && st.note.trim()) {
      lines.push(`- **我的个人批注**：${st.note.trim()}`);
    }
    lines.push('');

    lines.push('## 3. 英文原始实验摘要全文 (Original Abstract)');
    lines.push(card.enAbstract || '（当前条目无英文摘要正文，请通过上方 DOI / PubMed 地址联网调阅原文）');
    lines.push('');

    const foils = Array.isArray(card.foils) ? card.foils : [];
    const suppRefs = Array.isArray(card.supportingRefs) ? card.supportingRefs : [];
    if (foils.length > 0 || suppRefs.length > 0) {
      lines.push('## 4. 库内关联边界对照与同向独立文献');
      foils.forEach((f) => {
        const fc = cardMap.get(resolveCanonicalCardId(f.withId));
        if (fc) {
          const fDoi = fc.doiUrl || (fc.doi ? `https://doi.org/${fc.doi}` : '');
          lines.push(`- **对台戏/边界对照 [${f.rel || '边界对照'}]** [#${fc.id}]：${fc.headline}（*${fc.journal || ''}*${fDoi ? ' | ' + fDoi : ''}）— ${f.caption || ''}`);
        }
      });
      suppRefs.slice(0, 5).forEach((r) => {
        const rDoi = r.doiUrl || (r.doi ? `https://doi.org/${r.doi}` : '');
        lines.push(`- **同向独立佐证**：${r.enTitle || r.headline}（*${r.journal || ''}*${rDoi ? ' | ' + rDoi : ''}）`);
      });
      lines.push('');
    }

    if (includePrompt) {
      lines.push('---');
      lines.push('## 5. 请帮我深度解读与交叉核验（发给 DeepSeek 的指令）');
      lines.push('请结合上方提供的**英文原始摘要**，并优先利用联网搜索检索上述 **DOI / PubMed / 英文原题** 核对原论文细节，用通俗直白、不端架子的中文帮我拆解以下 3 点：');
      lines.push('1. **实验逻辑与底层机制**：这项研究具体是怎么控制变量的？结果背后的生理或认知机制是什么？');
      lines.push('2. **含金量与“水文”鉴别**：真实样本规模、对照组设计和效应幅度到底有多大？它属于“现实体感明显的硬核实证”，还是“仅统计显著但日常感知微弱、受混杂因素影响大的边缘结论”？');
      if (activeProfileTags.length > 0) {
        lines.push(`3. **日常适用边界与个人适配**：放到普通人日常场景（并结合我的个人状态：${activeProfileTags.map((t) => '`' + t.text + '`').join('、')}），适用前提、剂量/时间窗边界以及潜在反例或禁忌是什么？`);
      } else {
        lines.push('3. **普通人适用边界**：放到日常作息里，它的适用前提、剂量/时间窗边界以及潜在反例或副作用风险在哪里？');
      }
    }

    const markdown = lines.join('\n');
    return {
      markdown,
      tokens: estimateTokens(markdown),
      card
    };
  }

  function refreshSingleExportPreview() {
    if (!state.singleExportCardId) return null;
    const chk = $('chk-single-ai-prompt');
    const includePrompt = chk ? Boolean(chk.checked) : state.singleIncludePrompt;
    state.singleIncludePrompt = includePrompt;
    const res = compileSingleCardPacket(state.singleExportCardId, includePrompt);
    const pre = $('single-export-preview');
    if (pre) pre.textContent = res.markdown;
    const meta = $('single-export-meta');
    if (meta && res.card) {
      const hasPmid = Boolean(res.card.pmid);
      meta.textContent = `含英文原摘要 · DOI${hasPmid ? ' · PubMed' : ''} · 约 ${res.tokens} tokens`;
    }
    return res;
  }

  function closeSingleExportModal() {
    const modal = $('single-export-modal');
    if (modal) modal.classList.add('hidden');
  }

  function openSingleExportModal(rawCardId) {
    const targetId = resolveCanonicalCardId(rawCardId || currentCard()?.id || '');
    const card = state.cards.find((c) => c.id === targetId) || currentCard();
    if (!card) return;
    recordBehavior(card, 1.0);
    state.singleExportCardId = card.id;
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

  function downloadSingleCardMarkdown() {
    const res = refreshSingleExportPreview();
    if (!res || !res.card || !res.markdown) return;
    const blob = new Blob([res.markdown], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `apotheosis-${res.card.id}.md`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    showToast(`已导出单卡资料 apotheosis-${res.card.id}.md`);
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

  // Backup export/import
  function exportBackup() {
    const payload = {
      schemaVersion: 1,
      exportedAt: Date.now(),
      userState: {
        schemaVersion: 1,
        firstUsedAt: state.userState.firstUsedAt || Date.now(),
        lastBackupAt: Date.now(),
        theme: state.userState.theme || 'dark',
        profileTags: state.userState.profileTags || [],
        ucbStats: state.userState.ucbStats || {},
        boostedCardIds: state.userState.boostedCardIds || {},
        gapQuestions: normalizeGapQuestions(state.userState.gapQuestions),
        items: state.userState.items
      },
      customCards: state.userState.customCards || []
    };
    state.userState.lastBackupAt = payload.exportedAt;
    state.userState.notesSinceBackup = 0;
    saveUserState();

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
    showToast('已导出全量 JSON 备份快照');
  }

  function importBackup(file) {
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const parsed = JSON.parse(String(reader.result || '{}'));
        const importedItems = (parsed.userState && parsed.userState.items) || parsed.items || {};
        const importedCustom = Array.isArray(parsed.customCards) ? parsed.customCards : [];

        // Lossless merge keeping newer updatedAt
        for (const [cid, item] of Object.entries(importedItems)) {
          const normCid = toApoId(cid);
          const cur = state.userState.items[normCid];
          if (!cur || Number(item.updatedAt || 0) >= Number(cur.updatedAt || 0)) {
            state.userState.items[normCid] = item;
          }
        }
        const customMap = new Map((state.userState.customCards || []).map((c) => [c.id, c]));
        for (const c of importedCustom) {
          if (c && c.id) {
            const norm = { ...c, id: toApoId(c.id) };
            customMap.set(norm.id, norm);
          }
        }
        state.userState.customCards = Array.from(customMap.values());

        const importedProfileTags = (parsed.userState && parsed.userState.profileTags) || [];
        if (Array.isArray(importedProfileTags)) {
          const pMap = new Map((state.userState.profileTags || []).map((t) => [t.text, t]));
          for (const t of importedProfileTags) {
            if (t && t.text && !pMap.has(t.text)) pMap.set(t.text, t);
          }
          state.userState.profileTags = Array.from(pMap.values());
        }

        const importedUcb = (parsed.userState && parsed.userState.ucbStats) || {};
        if (importedUcb && typeof importedUcb === 'object') {
          state.userState.ucbStats = { ...(state.userState.ucbStats || {}), ...importedUcb };
        }
        const importedBoosts = (parsed.userState && parsed.userState.boostedCardIds) || {};
        if (importedBoosts && typeof importedBoosts === 'object') {
          const normBoosts = {};
          for (const [k, v] of Object.entries(importedBoosts)) normBoosts[toApoId(k)] = v;
          state.userState.boostedCardIds = { ...(state.userState.boostedCardIds || {}), ...normBoosts };
        }
        const importedGaps = normalizeGapQuestions((parsed.userState && parsed.userState.gapQuestions) || []);
        if (importedGaps.length > 0) {
          const gMap = new Map(normalizeGapQuestions(state.userState.gapQuestions).map((g) => [g.id, g]));
          for (const g of importedGaps) {
            if (!gMap.has(g.id)) gMap.set(g.id, g);
          }
          state.userState.gapQuestions = Array.from(gMap.values());
        }
        if (parsed.userState && (parsed.userState.theme === 'light' || parsed.userState.theme === 'dark')) {
          applyTheme(parsed.userState.theme);
        }
        state.userState.lastBackupAt = Date.now();
        state.userState.notesSinceBackup = 0;
        saveUserState();

        mergeCards(state.cards);
        rebuildQueue(currentCard()?.id || null);
        renderCurrentCard(false);
        showToast('备份已无损合并恢复');
      } catch {
        showToast('备份文件格式无效');
      }
    };
    reader.readAsText(file);
  }

  function resetReadProgress() {
    for (const cid of Object.keys(state.userState.items)) {
      state.userState.items[cid].read = false;
    }
    state.seenExposureIds.clear();
    state.foilTrail = [];
    state.laneCursors = { '主干实证': null, '前沿探索': null, '全部': null };
    saveUserState();
    rebuildQueue(null);
    renderCurrentCard(true);
    showToast('已重置全部卡片阅读进度');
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
        state.feedPackId = null;
        state.feedLikedOnly = false;
        state.foilTrail = [];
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

    // Bottom 4 buttons
    $('btn-prev').addEventListener('click', () => stepCard(-1));
    $('btn-next').addEventListener('click', () => stepCard(1));
    $('btn-pool-toggle').addEventListener('click', toggleCurrentPool);
    $('btn-open-abstract').addEventListener('click', openAbstractDrawer);

    // Vote (👍 赞 / 👎 折叠), Single-Card AI Export & Note buttons
    const voteUpBtn = $('btn-vote-up');
    if (voteUpBtn) {
      voteUpBtn.addEventListener('click', () => toggleCurrentVote(1));
    }
    const voteDownBtn = $('btn-vote-down');
    if (voteDownBtn) {
      voteDownBtn.addEventListener('click', () => toggleCurrentVote(-1));
    }

    const exportSingleBtn = $('btn-export-single');
    if (exportSingleBtn) {
      exportSingleBtn.addEventListener('click', () => {
        const c = currentCard();
        if (c) openSingleExportModal(c.id);
      });
    }
    const absExportBtn = $('btn-abs-export-single');
    if (absExportBtn) {
      absExportBtn.addEventListener('click', () => {
        const c = currentCard();
        if (c) openSingleExportModal(c.id);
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
    const copySingleBtn = $('btn-single-copy');
    if (copySingleBtn) {
      copySingleBtn.addEventListener('click', async () => {
        const res = refreshSingleExportPreview();
        if (!res || !res.markdown) return;
        const ok = await copyTextToClipboard(res.markdown);
        showToast(ok ? '已复制单卡原文与检索地址，可直接发给 DeepSeek' : '复制受限，请在上方文本框长按全选复制');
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
        const ok = await copyTextToClipboard(markdown);
        if (ok) {
          showToast(`已复制 ${count} 项 C2L 空白开题简报`);
        } else {
          $('preview-md-content').textContent = markdown;
          $('preview-modal').classList.remove('hidden');
          showToast('剪贴板受限，已在预览窗打开开题简报');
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

    const handleCopy = async () => {
      const { markdown, selectedCount } = compileMarkdownPacket();
      if (selectedCount === 0) {
        showToast('请至少勾选 1 条便签卡片');
        return;
      }
      const ok = await copyTextToClipboard(markdown);
      showToast(ok ? `已复制 ${selectedCount} 条 AI 数据包到剪贴板` : '复制受限，请点击「预览文本」手动全选复制');
    };

    $('btn-copy-md').addEventListener('click', handleCopy);
    $('btn-copy-from-preview').addEventListener('click', handleCopy);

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
    applyTheme(state.userState.theme);
    updateBackupIndicator();
    bindEvents();
    registerServiceWorker();

    try {
      const [packResp, gapResp] = await Promise.all([
        fetch('./cards_pack.json', { cache: 'no-cache' }),
        fetch('./gap_resolutions.json', { cache: 'no-cache' }).catch(() => null)
      ]);
      if (!packResp.ok) throw new Error(`HTTP ${packResp.status}`);
      const pack = await packResp.json();
      mergeCards(Array.isArray(pack) ? pack : []);

      if (gapResp && gapResp.ok) {
        const gaps = await gapResp.json();
        state.gapResolutions = Array.isArray(gaps) ? gaps : [];
      }
    } catch {
      mergeCards([]);
      showToast('题库拉取失败，仅展示本地自定义卡片');
    }

    rebuildQueue(null);
    const urlCardParam = new URLSearchParams(window.location.search).get('card');
    if (urlCardParam) {
      jumpToCardById(urlCardParam);
    } else {
      renderCurrentCard(false);
    }
  }

  // Expose compile helper for verification / debugging without touching private keys
  window.__EP_APP__ = {
    compileMarkdownPacket,
    compileSingleCardPacket,
    compileGapResearchBrief,
    parseAndApplyAiReceipt,
    searchAllCards,
    jumpToCardById,
    openFoilCard,
    setPoolMode,
    openSingleExportModal,
    toggleCurrentVote,
    undoLastDismiss,
    rebuildQueue,
    getState: () => state
  };

  init();
})();
