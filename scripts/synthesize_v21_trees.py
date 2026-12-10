#!/usr/bin/env python3
"""v21 Stage 3 Offline Pipeline: Two-Level Evidence Tree Synthesizer & High-ROI Filter Indexer.

Implements the Root x gpt-6.2-astra TreeCard v1 specification:
1. Preserves 100% of individual paper records in `papers` (zero deletion, full provenance & sampleGroupId).
2. Groups papers by Canonical Decision-Question Anchors + Non-Transitive Medoid Clustering (preventing
   both the 636-node single giant component from undirected similarIds and the 636-singleton collapse).
3. Synthesizes each multi-paper cluster via DeepSeek into a clean Question/Evidence Tree (1-2 coherent trees
   per cluster, splitting if distinct decisions exist) with 8 orthogonal branch axes:
   `dose | window | population | comparator | vehicle | horizon | design | setting`.
4. Enforces strict lane & mixed-evidence rules:
   - `主干实证` (`consensus`): requires >= 1 verified `主干实证` basis paper; `前沿探索` or commercial papers
     may appear ONLY as labeled branches and never inflate root support count.
   - `前沿探索` (`frontier`): `root` is strictly `null` ("尚无大样本干预共识主干").
5. Computes per-node action-consistent filter vectors (`zeroCost`, `quick5m`, `nullDebunk`, `strictIndepRoot`)
   and outputs `public/trees_pack.json` (<4MB raw, ~600KB gzipped).
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import json
import math
import re
import sys
import threading
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "scripts"))
import build_cards as bc  # noqa: E402
from enrich_and_mine_v21 import NEW_ALLOWED_TAGS, NEW_TAG_SET  # noqa: E402

RAW_CACHE_DIR = ROOT_DIR / "data" / "raw_cache"
PAPERS_MASTER_PATH = RAW_CACHE_DIR / "v21_papers_master.json"
TREE_SYNTH_CACHE_PATH = RAW_CACHE_DIR / "v21_tree_synth_cache.json"
ROOT_ISOLATED_CACHE_PATH = RAW_CACHE_DIR / "v21_root_isolated_cache.json"
TREES_PACK_PATH = ROOT_DIR / "public" / "trees_pack.json"

ALLOWED_AXES = ("dose", "window", "population", "comparator", "vehicle", "horizon", "design", "setting")
AXIS_CN_DEFAULT = {
    "dose": "剂量分叉",
    "window": "时机窗口",
    "population": "人群差异",
    "comparator": "对照底牌",
    "vehicle": "载体形式",
    "horizon": "长短期",
    "design": "研究设计",
    "setting": "场景条件",
}

# Explicit High-Priority Decision-Question Seeds (ensures HowToLiveBetter flagship topics form crystal-clear trees)
CANONICAL_TOPIC_RULES: list[tuple[str, str, re.Pattern[str]]] = [
    ("crc_screening", "#防病筛查", re.compile(r"colorectal.*screen|colonoscopy.*screen|sigmoidoscopy.*screen|fecal occult|结直肠.*筛查|肠镜.*筛查", re.I)),
    ("cpr_aed_ohca", "#居家安全", re.compile(r"out-of-hospital cardiac arrest|public-access defibrillation|compression-only cpr|心搏骤停|除颤|心肺复苏", re.I)),
    ("smoke_co_alarms", "#居家安全", re.compile(r"smoke alarm|smoke detector|carbon monoxide.*(?:alarm|detector)|烟雾报警|一氧化碳报警", re.I)),
    ("home_fall_mod", "#居家安全", re.compile(r"home hazard.*fall|environmental intervention.*fall|home modification.*fall|防跌倒|居家.*跌倒", re.I)),
    ("indoor_pm25_hepa", "#居家安全", re.compile(r"portable air cleaner|hepa.*pm2\.5|air purifier.*pm2\.5|净化器.*pm2\.5|室内.*颗粒物", re.I)),
    ("indoor_co2_ventilation", "#专注记忆", re.compile(r"1000\s*ppm|二氧化碳.*决策|carbon dioxide.*decision|green building.*cognitive|通风.*认知", re.I)),
    ("leftover_rice_cooling", "#居家安全", re.compile(r"bacillus cereus|cooked rice.*cool|leftovers.*cool|蜡样芽孢杆菌|熟米饭|剩饭|剩菜", re.I)),
    ("drowsy_driving_crash", "#居家安全", re.compile(r"motor vehicle crash.*sleep|car crash.*sleep|drowsy driving|撞车|交通事故.*睡|疲劳驾驶", re.I)),
    ("helmet_seatbelt_safety", "#居家安全", re.compile(r"bicycle helmet|seat\s*belt.*(?:mortality|fatal|rear)|戴头盔|安全带", re.I)),
    ("ashwagandha_adaptogen", "#睡眠精力", re.compile(r"ashwagandha|withania somnifera|南非醉茄", re.I)),
    ("multivitamin_primary_prev", "#省钱避坑", re.compile(r"multivitamin.*(?:cardiovascular|mortality|cancer)|复合维生素|多维片", re.I)),
    ("fish_oil_cvd_mortality", "#防病筛查", re.compile(r"(?:marine n-3|fish oil|omega-3|icosapent).*(?:cardiovascular|coronary|triglyceride|mortality|cancer)|鱼油.*(?:心血管|甘油三酯|心梗)", re.I)),
    ("omega3_dry_eye", "#感官护眼", re.compile(r"(?:omega-3|fish oil|n-3).*(?:dry eye|tear|ocular)|(?:鱼油|omega-3|欧米伽3).*干眼", re.I)),
    ("omega3_muscle_recovery", "#运动体能", re.compile(r"(?:omega-3|fish oil|epa.*dha).*(?:muscle|sarcopenia|eccentric|soreness|recovery)|(?:鱼油|欧米伽3).*(?:肌肉|酸痛|离心|恢复)", re.I)),
    ("weekend_warrior_mortality", "#防病筛查", re.compile(r"weekend warrior|周末集中|集中周末练", re.I)),
    ("vitamin_d_primary_prev", "#省钱避坑", re.compile(r"vitamin d.*(?:fracture|cardiovascular|cancer).*prevention|supplemental vitamin d|维生素d.*骨折", re.I)),
    ("calcium_diet_vs_supp", "#省钱避坑", re.compile(r"calcium.*(?:fracture|kidney stone|nephrolithiasis)|补钙.*(?:骨折|结石)|膳食钙", re.I)),
    ("general_health_checks", "#省钱避坑", re.compile(r"general health checks|multiphasic screening|全身体检|通用体检|常规健康体检", re.I)),
    ("bluelight_glasses_eye", "#省钱避坑", re.compile(r"blue-light filtering|blue light.*spectacle|防蓝光|蓝光镜片", re.I)),
    ("subscription_renewal_inertia", "#省钱避坑", re.compile(r"auto-?renewal|automatic renewal|subscription.*default|roach motel|paying not to go to the gym|自动续费|取消订阅|续订|包月健身", re.I)),
    ("drip_pricing_salience", "#省钱避坑", re.compile(r"price salience|drip pricing|partitioned pricing|分步报价|隐藏费|提前披露费用", re.I)),
    ("carb_mouth_rinse", "#运动体能", re.compile(r"carbohydrate mouth rins|糖水漱口", re.I)),
    ("nad_nr_antiaging_null", "#省钱避坑", re.compile(r"nicotinamide riboside|nicotinamide adenine dinucleotide|\bnad\+|nad前体|烟酰胺核糖", re.I)),
    ("salt_substitution_bp", "#防病筛查", re.compile(r"salt substitution|potassium-enriched salt|low-sodium salt|低钠盐|代用盐", re.I)),
    ("phone_notification_drain", "#专注记忆", re.compile(r"mere presence.*smartphone|smartphone notification|batching.*notification|cell phone notification|手机.*视线|通知.*打断", re.I)),
    ("sleep_regularity_outcomes", "#睡眠精力", re.compile(r"sleep regularity|irregular sleep/wake|睡眠规律性|睡眠越不规律", re.I)),
    ("sleep_extension_intake", "#饮食代谢", re.compile(r"sleep extension.*(?:calori|sugar|energy|intake)|卧床时间延到|延长睡眠.*游离糖", re.I)),
    ("caffeine_sleep_cutoff", "#睡眠精力", re.compile(r"caffeine.*(?:subsequent sleep|night-time sleep|sleep quality|rem sleep|recovery sleep)|睡前.*咖啡因|咖啡因.*睡眠", re.I)),
    ("caffeine_nap_alertness", "#睡眠精力", re.compile(r"caffeine.*nap|coffee nap|小睡.*咖啡因|午睡加咖啡因", re.I)),
    ("nap_cardiometabolic_risk", "#防病筛查", re.compile(r"napping?.*(?:coronary|diabetes|hypertension|adiposity)|nap duration.*diabetes|午睡.*(?:糖尿病|冠心病|高血压|腰臀比)", re.I)),
    ("nap_acute_cognition_sport", "#睡眠精力", re.compile(r"(?:daytime|afternoon|brief)?\s*napping?.*(?:cognit|vigilance|memory|alertness|passing|sport|ramadan)|午睡.*(?:记忆|警觉|传球|认知|注意力|小睡)", re.I)),
    ("caffeine_exercise_ergogenic", "#运动体能", re.compile(r"caffeine.*(?:endurance|time-trial|strength|sprint|wingate|habituation|gum|basketball)|caffeinated.*gum|咖啡因口香糖|补咖啡因.*(?:耐力|冲刺|骑行|跑步|力量)", re.I)),
    ("cold_shower_illness_mood", "#防病筛查", re.compile(r"cold shower.*sickness|热水澡末尾冲.*冷水|冷水泡.*压力自评", re.I)),
    ("whole_body_cryotherapy", "#省钱避坑", re.compile(r"whole-body cryotherapy|全身冷疗|全身冷冻疗法|零下1[0-9]{2}度", re.I)),
    ("cold_immersion_recovery_hypertrophy", "#运动体能", re.compile(r"cold-water immersion|cold water immersion|冷水浸泡|泡冷水.*力量", re.I)),
    ("sauna_heat_adaptation", "#运动体能", re.compile(r"sauna|hot-water immersion|heat acclimation|桑拿|泡40°c热水|泡热水澡|热适应", re.I)),
    ("apple_cider_vinegar_glycemic", "#饮食代谢", re.compile(r"apple cider vinegar|acetic acid|vinegar-soaked|苹果醋|醋酸补剂|醋泡", re.I)),
    ("meal_order_postprandial_glu", "#饮食代谢", re.compile(r"(?<!fast\s)food order(?!ing)|carbohydrate-last|meal sequence|preload.*glyc|先吃菜|最后吃主食|进食顺序|餐前吃.*血糖", re.I)),
    ("tre_fasting_vs_calorie", "#饮食代谢", re.compile(r"time-restricted eating|early time-restricted|intermittent fasting|限时进食|进食窗|轻断食", re.I)),
    ("sweetener_water_weight", "#饮食代谢", re.compile(r"low-calorie sweetener|non-nutritive sweetener|premeal water|water.*weight loss|低热量甜味剂|无糖甜味剂|无糖饮料|代糖|餐前喝500毫升水", re.I)),
    ("ultra_processed_chewing_portion", "#饮食代谢", re.compile(r"ultra-processed|chewing(?!\s+gum)|oral processing|portion size|distracted eating|超加工|多嚼|咀嚼|分心吃", re.I)),
    ("psyllium_viscous_fiber", "#饮食代谢", re.compile(r"psyllium|resistant starch|viscous fiber|车前子|抗性淀粉", re.I)),
    ("sitting_breaks_walk_vs_stand", "#运动体能", re.compile(r"interrupting prolonged sitting|sedentary.*break|standing desk.*glucose|久坐.*(?:短走|站立|爬.*楼梯)", re.I)),
    ("daily_steps_mortality", "#防病筛查", re.compile(r"daily steps.*mortality|step count.*mortality|每日步数.*死亡", re.I)),
    ("isometric_vs_aerobic_bp", "#防病筛查", re.compile(r"isometric.*blood pressure|wall squat|handgrip.*blood pressure|等长握力|静蹲降压|居家等长", re.I)),
    ("load_failure_hypertrophy_vbt", "#运动体能", re.compile(r"low-load.*high-load|velocity loss|training to failure|轻负荷与重负荷|掉速20%|力竭.*围度", re.I)),
    ("bfr_blood_flow_restriction", "#运动体能", re.compile(r"blood flow restriction|\bbfr\b|加压训练|加压抗阻|血流限制", re.I)),
    ("unilateral_cross_education", "#运动体能", re.compile(r"cross-education|unilateral.*contralateral|contralateral adaptation|单侧练力量.*没练的那条腿", re.I)),
    ("stretch_ vs_foam_roll", "#运动体能", re.compile(r"foam rolling|static stretching.*range of motion|pnf.*stretch|泡沫轴|静态拉伸", re.I)),
    ("retrieval_interleaved_learning", "#专注记忆", re.compile(r"retrieval practice|testing effect|interleaved practice|spaced practice|提取练习|考试组保持率|交错组|交错练", re.I)),
    ("breathing_hrv_stress", "#睡眠精力", re.compile(r"cyclic sighing|slow breathing|hrv biofeedback|慢呼吸|循环叹气|盒式呼吸", re.I)),
    ("myopia_outdoor_time", "#感官护眼", re.compile(r"outdoor time.*myopia|time outdoors.*myopia|多待在户外|户外活动.*近视", re.I)),
    ("myopia_optical_atropine", "#感官护眼", re.compile(r"orthokeratology|repeated low-level red-light|atropine.*(?:myopia|choroid)|角膜塑形镜|滴阿托品", re.I)),
    ("oral_interdental_floss", "#感官护眼", re.compile(r"interdental brush|water flosser|oral irrigator|冲牙器|水牙线|牙缝刷", re.I)),
    ("creatine_strength_cognition", "#省钱避坑", re.compile(r"\bcreatine\s+(?:supplement|monohydrate|ingest)|补肌酸|加肌酸|吃肌酸|肌酸补剂|肌酸配|单次大剂量肌酸", re.I)),
    ("protein_supp_resistance_training", "#运动体能", re.compile(r"(?:dietary\s+)?protein supplementation.*resistance|dileucine.*resistance|抗阻训练(?:后)?(?:加|补)蛋白|练后补蛋白|补二亮氨酸", re.I)),
    ("attentional_focus_resistance", "#运动体能", re.compile(r"attentional focus.*(?:strength|muscular|resistance|bench press|hip)|抗阻耐力测试中想外部目标|发力时想外部目标|卧推时想杠铃|侧卧抬腿.*想外部目标", re.I)),
    ("dietary_nitrate_beetroot", "#运动体能", re.compile(r"beetroot|dietary nitrate|甜菜根汁|补硝酸盐", re.I)),
    ("binaural_beats_audio", "#专注记忆", re.compile(r"binaural\s+(?:auditory\s+)?beats|双耳节拍", re.I)),
    ("oat_beta_glucan_glycemic", "#饮食代谢", re.compile(r"oat\s+.*glucan|β-glucan from oat|燕麦β-葡聚糖", re.I)),
    ("breakfast_skipping_glycemia", "#饮食代谢", re.compile(r"influences of breakfast on clock gene|glucagon.*post-lunch glucose|breakfast skipping on diurnal variation of energy metabolism", re.I)),
    ("localized_body_cooling_exercise", "#运动体能", re.compile(r"localized cooling.*cycling|phase-change material cooling blanket|torso cooling during soccer", re.I)),
    # v22 High-ROI 4-Ledger Thin-Pillar Canonical Topics
    ("electric_vs_manual_toothbrush", "#感官护眼", re.compile(r"(?:powered|electric|oscillating-rotating).*toothbrush|电动牙刷.*(?:手动|菌斑|牙龈)", re.I)),
    ("fluoride_toothpaste_caries", "#感官护眼", re.compile(r"fluoride toothpastes?.*caries|含氟牙膏.*龋", re.I)),
    ("mouthwash_tongue_halitosis", "#感官护眼", re.compile(r"tongue scrap.*halitosis|mouthwash.*(?:plaque|gingivitis|halitosis)|刮舌.*口臭|漱口水.*(?:菌斑|口臭)", re.I)),
    ("saline_nasal_irrigation_ent", "#感官护眼", re.compile(r"saline nasal irrigation|nasal saline.*(?:rhinitis|respiratory|cold)|生理盐水洗鼻|盐水鼻腔冲洗", re.I)),
    ("sunscreen_skin_photoaging", "#感官护眼", re.compile(r"sunscreen.*(?:photoaging|skin aging)|防晒霜.*(?:光老化|皮肤老化)", re.I)),
    ("moisturizer_skin_barrier_tewl", "#感官护眼", re.compile(r"moisturizer.*transepidermal water loss|skin barrier.*moisturiz|保湿.*经皮水分流失", re.I)),
    ("warm_compress_dry_eye_meibomian", "#感官护眼", re.compile(r"warm compress.*(?:meibomian|dry eye)|artificial tears.*dry eye|热敷.*(?:睑板腺|干眼)|人工泪液.*干眼", re.I)),
    ("earplugs_festival_hearing_loss", "#感官护眼", re.compile(r"earplugs?.*(?:hearing loss|music|concert|festival)|耳塞.*(?:听力|音乐节)", re.I)),
    ("lumbar_imaging_low_back_overuse", "#防病筛查", re.compile(r"lumbar imaging.*low-?back pain|routine imaging.*low back pain|腰痛.*影像学检查|腰痛.*拍片", re.I)),
    ("home_bp_self_monitoring", "#防病筛查", re.compile(r"self-measured blood pressure|home blood pressure.*self-monitoring|家庭自测血压|居家血压监测", re.I)),
    ("hand_hygiene_infection_prev", "#防病筛查", re.compile(r"handwashing.*(?:respiratory|gastrointestinal|diarrhoea)|hand sanitizer.*infection|洗手.*(?:呼吸道|胃肠|腹泻)", re.I)),
    ("psa_thyroid_overdiagnosis_screen", "#防病筛查", re.compile(r"psa-based prostate.*screening|thyroid cancer.*overdiagnosis|前列腺.*筛查.*过度诊断|甲状腺.*过度诊断", re.I)),
    ("dust_mite_bedcovers_asthma_null", "#居家安全", re.compile(r"mite allergen-impermeable|house dust mite control.*asthma|防螨床罩|尘螨控制.*哮喘", re.I)),
    ("handsfree_phone_driving_crash", "#居家安全", re.compile(r"hands-free.*(?:motor vehicle|driving|crash)|mobile phones.*motor vehicle crashes|免提通话.*(?:车祸|驾驶)", re.I)),
    ("burn_cool_running_water_aid", "#居家安全", re.compile(r"cool running water.*burn|burn first aid.*running water|流动冷水.*烧烫伤|冷水冲洗.*烫伤", re.I)),
    ("ergonomic_arm_chair_neck_pain", "#居家安全", re.compile(r"ergonomic.*(?:neck|upper-limb|arm support|chair).*office|工效学.*(?:颈肩|扶手|办公椅)", re.I)),
    ("glucosamine_chondroitin_oa_null", "#省钱避坑", re.compile(r"glucosamine.*chondroitin.*(?:osteoarthritis|knee)|氨糖.*软骨素.*骨关节炎", re.I)),
    ("ginkgo_biloba_dementia_null", "#省钱避坑", re.compile(r"ginkgo biloba.*(?:dementia|cognitive decline)|银杏叶.*(?:痴呆|认知衰退)", re.I)),
    ("kinesio_taping_sham_null", "#省钱避坑", re.compile(r"kinesio taping.*(?:sham|musculoskeletal|placebo)|肌内效贴.*假贴", re.I)),
    ("oral_collagen_skin_aging", "#省钱避坑", re.compile(r"oral collagen.*skin|collagen supplementation.*skin elasticity|口服胶原蛋白.*皮肤", re.I)),
    ("cashless_credit_card_spending", "#省钱避坑", re.compile(r"pain of paying|credit card.*willingness-to-pay|cashless.*spending|刷卡.*支付痛感|无现金支付.*消费", re.I)),
    ("antioxidant_vit_e_mortality", "#省钱避坑", re.compile(r"antioxidant supplements.*mortality|beta-carotene.*vitamin e.*mortality|抗氧化补剂.*死亡率|β-?胡萝卜素.*肺癌", re.I)),
    # v23 HowToLiveBetter Full-Book Empirical Veins
    ("otc_acetaminophen_liver_overdose", "#居家安全", re.compile(r"acetaminophen.*(?:hepatotoxicity|liver|overdose)|paracetamol.*(?:overdose|liver)|对乙酰氨基酚.*(?:肝|过量)", re.I)),
    ("nsaid_ibuprofen_gi_renal_risk", "#居家安全", re.compile(r"(?:nsaid|ibuprofen|nonsteroidal).*gastrointestinal.*bleed|coxib and traditional nsaid|布洛芬.*(?:胃出血|消化道|心血管)", re.I)),
    ("medication_overuse_headache", "#居家安全", re.compile(r"medication-?overuse headache|analgesic overuse.*headache|药物过度使用性头痛|止痛药.*头痛", re.I)),
    ("antibiotic_common_cold_null", "#省钱避坑", re.compile(r"antibiotics for the common cold|antibiotics.*acute purulent rhinitis|普通感冒.*抗生素", re.I)),
    ("ors_acute_diarrhea_rehydration", "#居家安全", re.compile(r"oral rehydration.*diarrh|polymer-based oral rehydration|reduced osmolarity.*oral rehydration|口服补液盐.*腹泻", re.I)),
    ("bystander_cpr_aed_survival", "#居家安全", re.compile(r"chest-compression-only.*cpr|public-access defibrillation|bystander cpr.*out-of-hospital cardiac arrest|胸外按压.*除颤|院外心脏骤停.*按压", re.I)),
    ("h_pylori_eradication_gastric_cancer", "#防病筛查", re.compile(r"helicobacter pylori.*eradication.*gastric cancer|幽门螺杆菌.*根除.*胃癌", re.I)),
    ("adult_vaccines_hpv_zoster_pneumo", "#防病筛查", re.compile(r"human papillomavirus vaccin.*cervical cancer|herpes zoster.*vaccin|pneumococcal.*vaccin.*older|hpv.*疫苗.*宫颈癌|带状疱疹.*疫苗|肺炎球菌.*疫苗", re.I)),
    ("smoking_cessation_pharmacotherapy", "#防病筛查", re.compile(r"nicotine receptor partial agonists.*smoking cessation|nicotine replacement therapy.*smoking cessation|abrupt versus gradual smoking cessation|戒烟.*(?:伐尼克兰|尼古丁替代|突然戒断)", re.I)),
    ("wearable_tracker_weight_loss_null", "#省钱避坑", re.compile(r"wearable technology.*weight loss|activity tracker.*weight loss|穿戴设备.*减重|运动手环.*减重", re.I)),
    ("organic_food_health_null", "#省钱避坑", re.compile(r"organic foods? safer or healthier|organic food.*health outcomes|有机食品.*(?:营养|健康)", re.I)),
    ("blood_donation_iron_deficiency", "#省钱避坑", re.compile(r"blood don(?:or|ation).*iron deficiency|inter-donation intervals.*blood donors|献血.*缺铁", re.I)),
    ("learning_styles_myth_null", "#专注记忆", re.compile(r"learning styles.*concepts and evidence|meshing hypothesis.*learning style|学习风格.*(?:视觉型|听觉型|证据)", re.I)),
    ("implementation_intentions_commitment", "#专注记忆", re.compile(r"implementation intentions.*goal attainment|planning fallacy|commitment devices?.*savings|执行意图.*目标达成|计划谬误|承诺契约", re.I)),
    ("retail_trading_index_fund_return", "#省钱避坑", re.compile(r"trading is hazardous to your wealth|common stock investments of individual investors|persistence in mutual fund performance|散户.*频繁交易|主动.*指数基金", re.I)),
    ("bereavement_debriefing_crisis", "#睡眠精力", re.compile(r"psychological debriefing for preventing post traumatic|bereavement.*(?:mortality|myocardial|cardiovascular)|takotsubo|心理简报.*创伤|丧亲.*(?:死亡|心梗|心血管)", re.I)),
    ("cosmetic_filler_extreme_diet_harm", "#省钱避坑", re.compile(r"blindness.*facial filler|hyaluronic acid.*vascular occlusion|anabolic-androgenic steroid.*adverse|面部填充.*(?:失明|血管栓塞)|合成代谢类固醇", re.I)),
    ("osteoporosis_dxa_screening", "#防病筛查", re.compile(r"screening for osteoporosis.*prevent fractures|bone mineral density.*fracture screening|骨密度.*筛查.*骨折", re.I)),
]

DISTINCT_PROPOSITION_SOLO_IDS: set[str] = {
    "APO_F773C1E510",  # VITAL 2000 IU Vitamin D 5.3y fracture null RCT (distinct from IV zoledronic acid post-hip-fracture drug therapy)
    "APO_711ADECC94",  # musicianship cocktail-party listening vs non-musicians
    "APO_E1C2176F11",  # background music exposure during spatial working memory test
    "APO_EEB6714442",  # laptop vs phone vs e-reader display ocular surface comparison
    "APO_A60FAB1D0C",  # blinking exercise intervention for computer vision syndrome
    "APO_FDB84FC305",  # white noise effect on working memory in chronic tinnitus
    "APO_F23A6DB03B",  # carbohydrate vs caffeine vs menthol mouth rinse without swallowing
    "APO_A67561F856",  # superset vs traditional inter-set rest time-saving RT
    "APO_A4028FC019",  # aspirin/clopidogrel impairing thermoregulation during heat stress
    "APO_8E65EA2C95",  # cholinergic nerve blockade cutaneous vasodilation mechanism
    "APO_F774E9E1B0",  # observational light-at-night exposure and depression prevalence
    "APO_CA24201BBD",  # observational short sleep predicting prediabetes-to-T2DM progression
    "APO_1877117F90",  # sport supplementation comparison in competitive swimmers
    "APO_C7AFCAAEF0",  # pre-cooling vs per-cooling specifically in spinal cord injury athletes
    "APO_4637661ECF",  # morning bright-light goggles + evening amber lenses in athletes
    "APO_8D23EFB8C1",  # resistance training volume on physical function in older adults
    "APO_D1C29E4F4B",  # bench press slow eccentric training and detraining chest/strength retention
    "APO_F40F117266",  # postprandial walking sitting-breaks on gut hormones GLP-1 and PYY
    "APO_D2CC377F69",  # animal growing-pig resistant starch satiety hormones experiment
    "APO_834AF631FF",  # orthokeratology + repeated low-level red-light myopia control
    "APO_075E012153",  # dietary calcium and calcium supplementation fracture risk review
    "APO_C9AA740584",  # flat-fee monthly gym membership attendance and overpaying
    "APO_3447A8E85F",  # online news subscription cancellation friction (roach motel)
    "APO_DE56CF1538",  # daytime bright vs evening dim light crossover on dinner glucose
    "APO_9C36F96F78",  # overnight blue-light exposure cohort in type 1 diabetes
    "APO_AA6D01C31D",  # high-heat-capacity mattress topper in elite badminton players
    "APO_DC55F2DCB6",  # high-heat-conductivity mattress topper on sleep during hot nights
    "APO_D05C282AC0",  # observational indoor PM/VOC and childhood asthma/lung symptoms
    "APO_72DEB29680",  # vinegar or peanut accompaniment to high-GI meal glycemia and intake
    "APO_E74AE88041",  # interleaved motor practice and resting brain connectivity
    "APO_64B4C40B8E",  # brown rice vs chickpea chewing duration and bolus digestion
    "APO_B0F97498FC",  # high-protein lower-carb ultra-processed overfeeding energy balance
    "APO_E10A96F39B",  # ultra-processed vs unprocessed diet ad-libitum energy intake
    "APO_F40CAEF1A2",  # distracted eating taste-cortex fMRI connectivity and subsequent intake
    "APO_1AF3B2EAA1",  # ashwagandha root extract combined with 8-week resistance training
    "APO_B05A0088DC",  # low-caffeine vs standard green tea salivary amylase stress
    "APO_4E58E62D5B",  # caffeinated energy drink on Wingate sprint, grip, and reaction time
    "APO_43EE639FB4",  # acute unilateral leg vibration contralateral explosive transfer
    "APO_E8855C660B",  # unilateral training to attenuate limb-immobilization strength loss
    "APO_43700948A0",  # anodal tDCS priming before unilateral strength training cross-education
    "APO_DCEA6302F7",  # dual-temperature zone mattress + cervical pillow sleep system
    "APO_46ACC791CE",  # network comparison of 6 culinary herbs on T2DM glycemic status
    "APO_E3F89F2782",  # kiwifruit partial replacement and preload timing before cereal
    "APO_B3FAB3F148",  # soft vs hard broccoli texture preload on postprandial glucose/insulin
    "APO_D1B47AE3B9",  # online vs workplace corrective exercise for upper crossed syndrome
    "APO_2F4750BAD4",  # cervical stability training added to physiotherapy for forward head posture
    "APO_361C4621D5",  # protein supplementation with >=6wk resistance training hypertrophy/1RM
    "APO_1EAE86BD2B",  # dileucine vs leucine supplementation during 10-week resistance training
    "APO_089F085F24",  # minimum single-set training dose to increase 1RM in powerlifters
    "APO_C706F6B70B",  # strength vs plyometric vs combined training in youth male soccer
    "APO_8CA6D6F7D7",  # low-volume HIIT combined with inspiratory muscle training in MetS
    "APO_D50CB6D3DA",  # group progressive strength training on low-back pain recurrence
    "APO_2A5BA09213",  # trunk isometric vs motor-control exercise meta-analysis for chronic LBP
    "APO_6C97890092",  # pretzel unit piece size on snack intake via eating rate
    "APO_CEB2DD854A",  # combined aerobic and resistance training in coronary artery disease
    "APO_0C4B8B887C",  # bright daytime light attenuating circadian phase delay of evening light
    "APO_6B36DA02D4",  # 3-day multi-nutrient pre-sleep blend on sleep latency and duration
    "APO_69C2301CF7",  # pre-exercise vitamin-C gelatin on acute collagen synthesis markers
    "APO_B57C233A66",  # daily tree nut consumption and cardiovascular event reduction
    "APO_AFA3F61366",  # 6-month sitting-time reduction in chronic low-back pain workers
    "APO_0006C276BC",  # 8-week dynamic hip-flexor stretching and detraining in soccer players
    "APO_780BC78F36",  # dietary salt promoting passive overconsumption of high-fat pasta meals
    "APO_EEE2D2B567",  # evening blue-enriched light on next-morning cognition in older adults
    "APO_570EE13C9A",  # 49-hour daylight LED vs conventional LED on comfort and slow-wave EEG
    "APO_9676A8856E",  # dim vs bright short-wavelength shiftwork lighting on alertness
    "APO_416BE8D771",  # comparative review of protein vs creatine vs omega-3 in athletes
    "APO_F1D3F8BFE2",  # 4-week beta-alanine plus 1-week creatine in military personnel
    "APO_1EBDD348A1",  # 7-day creatine loading on subjective sleep and shuttle run distance
    "APO_2E03090AAC",  # pre-exercise hydrogen-rich cold water on heat shuttle-run endurance
    "APO_3B8570928E",  # post-exercise regular sauna bathing on blood pressure and VO2max
    "APO_FF5B4F1C50",  # post-exercise infrared sauna on neuromuscular jump recovery
    "APO_AF8DA365B7",  # multi-month sleep extension in chronically sleep-deprived obese adults
    "APO_F7FB8F3EB8",  # habitual stair climbing and all-cause mortality cohort meta-analysis
    "APO_3DD6AE4C91",  # Bacillus cereus systemic and ocular virulence review
    "APO_FF37875378",  # evening cool vs warm white light melatonin suppression in preschoolers
    "APO_62D8FAF5C6",  # individualized sleep-schedule feedback in professional cricketers
    "APO_1DC74D0AD5",  # Ramadan fasting observance on sleep and daytime napping in athletes
    "APO_CA26AAF1DE",  # palm cooling thermoregulation during steady-state and interval cycling
    "APO_7DF7F94AE0",  # in-play torso cooling vest during soccer exercise in the heat
    "APO_7A21900BF4",  # hydrogel vs silicone-hydrogel contact lens tear evaporation and lipid layer
    "APO_56A55C248B",  # blink rate effects on tear-film optical quality with soft contact lenses
    "APO_D6C049CEA7",  # early first-meal timing and nocturnal glucose in gestational diabetes
    "APO_AF4FF78958",  # breakfast skipping vs dinner skipping on fat oxidation and post-lunch glucose
    "APO_81A93E3B47",  # cooled and reheated pasta glycemic response in type 1 diabetes
    "APO_363E19089F",  # post-exhaustion box breathing vs cyclic sighing on HRV recovery
    "APO_E0646BA6E3",  # daily 5-minute structured respiration vs mindfulness meditation on mood
    "APO_B40539EFE6",  # time-restricted eating vs Ramadan fasting on VO2max and exercise performance
    "APO_71321DFF0D",  # 4-day early time-restricted feeding on 24h glucose and autophagy markers
    "APO_3AFE3D8A4D",  # alternate-day vs time-restricted vs continuous calorie restriction network review
    "APO_AD4389F439",  # time-restricted eating vs low-carb diet on psychosocial quality of life in MetS
    "APO_5DB7B62A7C",  # 41C hot-water vs 11C cold-water immersion on post-damage rate of force development
    "APO_650ADDF99A",  # twice-daily office neck and shoulder stretching 4-week RCT
    "APO_8590214717",  # mindfulness movement vs motor control vs resistance for chronic neck pain
    "APO_79070ACC15",  # blood flow restriction rehab after anterior cruciate ligament reconstruction
    "APO_D6078075E6",  # caffeinated gum timing during cycling on post-exhaustion psychomotor vigilance
    "APO_DBA5902687",  # aerobic and isometric vs dynamic resistance on arterial stiffness PWV
    "APO_B5E43C308B",  # acute caffeine on countermovement jump height vs force-time components
    "APO_8707D776F5",  # simulated alternating sit-stand workstation on back pain vs leg discomfort
    "APO_9CB3FA7D91",  # resting cold exposure on heart rate variability autonomic balance
    "APO_6723966348",  # carbohydrate mouth rinse on intermittent upper-body grip repetitions in BJJ
    "APO_DA5D453B03",  # post-exercise vs isolated hot-water immersion on vascular shear and IL-6
    "APO_24050D87CC",  # 40-minute daytime nap on passing accuracy and visual scanning in elite soccer
    "APO_7E79DEC39D",  # inspiratory muscle training on BP and sleep quality in obstructive sleep apnea
    "APO_444646E69D",  # acute 30-min stretching vs cycling vs isometric handgrip post-exercise BP
    "APO_D4FAAAA41A",  # whole-body passive heating vs dynamic pedaling on femoral shear rate
    "APO_6B519896E7",  # 3 isocaloric breakfast compositions vs breakfast skipping energy compensation
    "APO_83B5D1E9DF",  # 4-week sprint interval cycling vs non-exercise control on ambulatory BP
    "APO_255BDAC70F",  # 3mg melatonin 1h before bed on early-morning awakening in middle-aged insomnia
    "APO_E328EB286D",  # 4-hour metered vs 30-minute bolus electrolyte beverage fluid retention
    "APO_4B53055BAE",  # inter-repetition rest intervals across squat loads on velocity loss and lactate
    "APO_496C43E7DB",  # 3-min -110C whole-body cryotherapy vs walking between high-intensity running bouts
    "APO_2EF69F47C3",  # virtual calorie vs physical-activity food label portion selection
    "APO_E9C693CFB7",  # HIIT inter-interval blood flow restriction on visceral fat in obesity
    "APO_24E4EE17EC",  # acute 60C sauna vascular function and 6MWD in chronic kidney disease
    "APO_757A295313",  # dynamic stretching vs PAPE vs static stretching warm-up in soccer
    "APO_A2B4B7FAF4",  # observational running biomechanics correlation with running economy
    "APO_B59D7F6804",  # underwater bubble/jet massage added to hot-water immersion
    "APO_91AF556A92",  # single infrared sauna acute postprandial OGTT in older T2DM
    "APO_4410BA3F63",  # ice slurry ingestion on softball pitching velocity and accuracy
    "APO_6E9D8AD2C7",  # head-to-head sleep extension vs nap vs afternoon coffee on vigilance dip
    "APO_A17AF7FEF7",  # 7-day creatine before 90-minute acute hypoxia attention and corticomotor excitability
    "APO_1C90A96AD9",  # 6-week creatine on backward digit span and Raven reasoning in young vegetarians
    "APO_0FFFC111FC",  # acute short-chain fatty acids on postprandial glycemic response
    "APO_A4BE10237C",  # hamstring static vs PNF stretching local and non-local shoulder ROM
    "APO_BCB9C44E43",  # shoulder static stretching vs dynamic warm-up internal rotation and proprioception
    "APO_B9CB443861",  # 1-min half-squat breaks during 3h post-OGTT sitting on arterial stiffness
    "APO_BC5C3AE4F3",  # 12-week 3g fish oil on resting metabolic rate in healthy older women
    "APO_4EC5CE35CD",  # minimalist vs traditional shoes on trail running economy before and after 18km fatigue
    "APO_F7A683DE76",  # calf-heating vs feet-heating opposing effects on glucose tolerance
    "APO_348B8C1CB8",  # home isometric wall squat prescribed by RPE vs heart rate
    "APO_621259B840",  # aquatic vs elastic-band variable resistance training with creatine in older adults
    "APO_E6AA06B031",  # creatine + resistance training sex differences in adults under 50
    "APO_8CF4D4259A",  # creatine supplementation protocols with or without training on body composition
    "APO_26474285D4",  # primary school children vocabulary recall vs recognition retrieval practice
    "APO_CA64AF908E",  # umbrella review of observational vs RCT non-sugar sweetener health outcomes
    "APO_CA0BCB530A",  # pre-cooling vs per-cooling in fixed-load vs self-paced exercise protocols
    "APO_69C3486CED",  # 30-session passive hot-water immersion on resting BP and FMD in older adults
    "APO_1082AC1DAE",  # creatine supplementation on memory in healthy individuals meta-analysis
    "APO_2F7DF6A54A",  # creatine on prefrontal oxygenation, sleep, and menopause symptoms in perimenopause
    "APO_0E5A2C48C9",  # mid-morning NNS vs sucrose snack beverage on lunch compensation and glycemia
    "APO_0A6BCF8095",  # low-calorie sweeteners on body weight and composition meta-analysis
    "APO_7B288480C6",  # observational and RCT review of low-calorie sweetener use and energy balance
    "APO_31DD6083F4",  # inpatient ultra-processed vs unprocessed diet ad-libitum energy intake
    "APO_C82D148CB6",  # matched meal with vs without ultra-processed foods intake rate and satiety
    "APO_2F707741E9",  # distributed practice naming rehabilitation in chronic aphasia
    "APO_58E18029E3",  # multi-supplement caffeine/bicarbonate/nitrate/beta-alanine speed meta-analysis
    "APO_14F05CF334",  # pre-exercise caffeine timing and cycling time-trial performance
    "APO_88F65DA948",  # acute caffeine doses on bench press/row bar velocity and grip strength
    "APO_B4AA5F003B",  # glycerol + sodium with isomaltulose vs sucrose hyperhydration retention
    "APO_A5FBD65053",  # D2O relative fluid delivery into blood and short-term fluid retention
    "APO_146A0D366D",  # slow vs fast digesting carbohydrate beverage glycemic and fluid response
    "APO_B8C0A29128",  # vinegar-soaked dried apple preload/co-ingestion with white rice meal
    "APO_90C2F05385",  # 8-week calf foam rolling on core endurance, balance, and sit-and-reach
    "APO_5BA7B76727",  # network meta-analysis of 5 flexibility modalities on ankle dorsiflexion
    "APO_C9911B618B",  # static vs dynamic stretching vs foam rolling on hip flexion ROM
    "APO_9803A341CC",  # static stretching vs foam rolling vs combined on ankle dorsiflexion ROM
    "APO_2C07841466",  # PNF stretching vs foam rolling on hamstring flexibility
    "APO_1F1571985E",  # combined static stretching and vibration foam rolling sequence order
    "APO_6C7D45CC5F",  # jogging plus foam rolling warm-up on ankle ROM and vertical jump
    "APO_9509F4A887",  # smooth vs textured foam roller on post-squat soreness and blood lactate
    "APO_6B1116CB5D",  # foam rolling vs tissue flossing on Achilles tendon stiffness
    "APO_54F2F0DBBE",  # foam rolling after Nordic hamstring exercise on flexibility and stiffness
    "APO_C5ABF77707",  # 10-day regular daily caffeine intake on REM latency and waking state
    "APO_7CE3B50469",  # cold-water immersion vs ice-slush ingestion cooling in firefighters
    "APO_EB5BFAC1F1",  # water temperature during CWI on post-damage jump and soreness recovery
    "APO_146FE3F75A",  # passive heat therapy meta-analysis on blood pressure and endothelial FMD
    "APO_B20B79A804",  # home lower-leg heat therapy in T2DM on FMD and 24h ambulatory BP
    "APO_F7459AC0A9",  # single-leg passive heating vs exercise training microvascular remodeling
    "APO_6D39CA45D8",  # short-wave diathermy muscle heating during limb immobilization disuse
    "APO_879D3C0B84",  # 1h vs 24h pre-OGTT passive heating in type 2 diabetes
    "APO_9E558A64D6",  # acute passive hyperthermia on plasma leptin and subsequent OGTT
    "APO_0B26FAA0D3",  # sprint training vs Nordic eccentric training on hamstring architecture
    "APO_BD57B390FE",  # 1g/d marine omega-3 primary prevention of CVD and cancer in general adults
    "APO_35037E8AFB",  # 4g/d prescription icosapent ethyl in statin-treated hypertriglyceridemia
    "APO_76188B78C7",  # acute caffeine dose-response on attention speed vs accuracy in adults
    "APO_E1153CC096",  # acute caffeine on cognitive performance in youth aged 20 years and younger
    "APO_D8018EA87F",  # pre-exercise and inter-bout palm cooling on intermittent sprint performance
    "APO_288B6C5C5A",  # cold-water immersion recovery between rugby sevens bouts in the heat
    "APO_410DD1C0B4",  # precooling and post-exercise CWI cooling rates in American football gear
    "APO_54DFC9E3A4",  # alternating mild-cold and hot contrast water immersion on leg blood flow
    "APO_627AA65C15",  # creatine supplementation on lean body mass with/without RT meta-analysis
    "APO_4E8D84AD0F",  # creatine and weight training on muscle creatine and lean mass in vegetarians
    "APO_D58A45BF6F",  # 4-week creatine plus complex training on half-squat 1RM and creatine kinase
    "APO_DFFE135096",  # pre-meal vinegar on forearm muscle glucose uptake in type 2 diabetes
    "APO_D95E205B6D",  # waist-shaped vs cylindrical interdental brush head around orthodontic brackets
    "APO_5CBB75B111",  # isometric strength training vs plyometric training on strength and jump
    "APO_0B0221C180",  # retrieval practice impairing transitive inference across linked concepts
    "APO_760722ED9D",  # HIIT dose vs usual care on VO2peak in coronary artery disease meta-analysis
    "APO_639481FD1E",  # 4C cold beverage precooling without menthol on endurance in the heat
    "APO_E9CFF1A857",  # all-age adult meta-analysis of creatine on regional muscle mass
    "APO_64100861A8",  # general resistance-trained adult meta-analysis of creatine on hypertrophy
    "APO_DF2466CED7",  # solid grapefruit vs grapefruit juice vs water preload before meals
    "APO_2B73AED72C",  # interleaved practice for fashion pattern-making rules in vocational students
    "APO_588E6B88A8",  # sit-stand workstation sitting reduction stratified by baseline low-back pain
    "APO_C76D976722",  # sit-stand workstation combined with 4-week progressive resistance training
    "APO_553DF3BABE",  # neck exercise specifically for cervicogenic headache frequency
    "APO_E326A092A1",  # theanine vs diaphragmatic breathing combined with caffeine
    "APO_3F996B55F2",  # head-to-head comparison of 4 individual low-calorie sweeteners vs sucrose
    "APO_63F8CAA06B",  # systematic review of beverage vs water preload on single-meal energy intake
    "APO_9C17EBD46F",  # 12-week 500ml pre-meal water preload during hypocaloric weight-loss diet
    "APO_BEFA10ADF3",  # 28-min online MCII self-regulation for hazardous alcohol drinking
    "APO_9A02F77348",  # 1-week online MCII added to weight-loss counseling for snacking and BMI
    "APO_623E4EB824",  # systematic review of general isometric resistance training on BP
    "APO_239C9F0FA5",  # 5-min slow breathing before/after VR active-shooter drill salivary amylase
    "APO_F2A832E4D8",  # 10-min body scan vs slow breathing time-course on sleepiness in athletes
    "APO_F290519756",  # small vs large bowl size on popcorn intake while watching television
    "APO_F91A65085E",  # buffet plate size on vegetable selection and meal composition
    "APO_4549FD724A",  # 1 vs 3 vs 5 resistance-training sets on postexercise hypotension
    "APO_029CA8566D",  # resistance-training load intensity on postexercise hypotension
    "APO_62F060C22D",  # fluid restriction mild dehydration on cognitive fatigue and mood in men
    "APO_8503077A29",  # mild dehydration on intermittent sprint performance
    "APO_1A36D34539",  # whole-body passive heat stress on brachial ischemia-reperfusion injury
    "APO_8E6FF02FA3",  # acute lower-leg hot-water immersion on macrovascular ischemia-reperfusion
    "APO_064B7EAE91",  # pre-meal psyllium supplementation on body weight and waist in obesity
    "APO_93F1809898",  # psyllium hydrophilic mucilloid on LDL cholesterol in hypercholesterolemia
    "APO_68D87FEE0C",  # nature vs urban walk on working memory and affect in major depression
    "APO_ABBA984820",  # forest/park vs city walk on HRV and mood in young adult males
    "APO_0DC2B03720",  # cold-water immersion meta-analysis on acute inflammation and 12h stress
    "APO_E618744D61",  # 30-90s cold shower at end of hot shower on sickness absence in 3018 adults
    "APO_E7D8309A69",  # yoga intervention meta-analysis on perceived stress stratified by baseline
    "APO_1FE89BE764",  # mindful movement (yoga/tai chi/qigong) on anxiety/depression in students
    "APO_8C6768D52B",  # inspiratory muscle training systematic review on balance and aging systems
    "APO_09EA81249C",  # working memory capacity moderating testing effect in students
    "APO_10C739F96F",  # WITHDRAWN archival review on interdental brushing vs flossing
    "APO_E3B370A456",  # overnight low-concentration CO2 inhalation in insomnia adults (sleepiness unchanged)
    "APO_2A0E624308",  # daytime nap CO2 exposure in healthy young men (subjective sleepiness increased 2.7->4.7)
    "APO_F9BD17A1F0",  # fasted sodium bicarbonate capsule vs gelatin 4km cycling time trial
    "APO_EBFBF57347",  # sodium bicarbonate hydrogel mini-tablets 40km cycling time trial
}

EXPLICIT_SUBPROPOSITION_CLUSTERS: list[tuple[str, str, list[str]]] = [
    ("carb_mouth_rinse_p2", "#运动体能", ["APO_F653EA370C", "APO_E473038C00", "APO_FB5D9D652F"]),
    ("cold_immersion_recovery_hypertrophy_p3", "#运动体能", ["APO_72212D79D5", "APO_2EC866F031", "APO_DC49A212ED"]),
    ("precooling_endurance_in_heat", "#运动体能", ["APO_061D159ADF", "APO_91A992F80A", "APO_A74DCD49F6", "APO_4DD80EAE83", "APO_291AF38D71", "APO_FADDDCC84E"]),
    ("classroom_standing_desk_children", "#运动体能", ["APO_2B69F7B93B", "APO_76FDB1551F"]),
    ("meal_portion_size_intake_curve", "#饮食代谢", ["APO_1555911AD2", "APO_0B44BF9B18"]),
    ("night_shift_nap_cognition_inertia", "#睡眠精力", ["APO_5234240D30", "APO_8AD293BE10"]),
    ("vbt_velocity_loss_squat", "#运动体能", ["APO_409A96EA37", "APO_8C332FA1C8", "APO_9F03B0AD50", "APO_C4A1335169"]),
    ("slope_uphill_downhill_running", "#运动体能", ["APO_BD1D473374", "APO_E77B73B63D"]),
    ("caffeine_nap_alertness_sprint", "#睡眠精力", ["APO_12432F525C", "APO_751592B7C2"]),
    ("caffeine_theanine_synergy", "#专注记忆", ["APO_454B6499BF", "APO_1D789C673E", "APO_9363C1FF68"]),
    ("tre_athletes_strength_endurance", "#饮食代谢", ["APO_0DC73985E8", "APO_5288D07F61", "APO_80029CD87A", "APO_03E592B27A"]),
    ("beetroot_bp_endothelial_resting", "#防病筛查", ["APO_EE11F88737", "APO_261CB4E4E6"]),
    ("evening_cryotherapy_sleep_quality", "#睡眠精力", ["APO_BB52F348D2", "APO_0FEC25365E"]),
    ("brain_endurance_cognitive_training", "#运动体能", ["APO_0C527B9E45", "APO_EBA170002C"]),
    ("insomnia_aerobic_exercise_timing", "#睡眠精力", ["APO_9B2D42FEBB", "APO_FC52735D7F"]),
    ("sauna_heat_adaptation", "#运动体能", ["APO_CA096E5890", "APO_D40840EC84", "APO_4FBCD9C91A", "APO_A0C2BBC8BF", "APO_EB86DDA18E", "APO_215CFF9A43", "APO_01C486C325"]),
    ("sauna_heat_adaptation_p2", "#防病筛查", ["APO_D285CD7EF2", "APO_E0C92F4F34"]),
    ("caffeinated_gum_sport_performance", "#运动体能", ["APO_821920B6CF", "APO_7D21A429FA", "APO_A25C6AD78B", "APO_4158D6BBFE", "APO_910F9A252F"]),
    ("cold_immersion_recovery_hypertrophy_p2", "#运动体能", ["APO_2EE4BB2B15", "APO_6E65A6D96F"]),
    ("apple_cider_vinegar_glycemic", "#饮食代谢", ["APO_36F5528077", "APO_1FBFB99D46", "APO_AAE5CD1CCC", "APO_25CE041590"]),
    ("mealtime_vinegar_postprandial_glucose", "#饮食代谢", ["APO_18A3840087", "APO_5D05C98ABF", "APO_955C4C681B"]),
    ("sweetener_water_weight", "#饮食代谢", ["APO_7CF2EA8728", "APO_0AE8116DB7", "APO_73EC660552", "APO_903CAEBA5C", "APO_4FF25E0F9F", "APO_58A46E3D4A", "APO_0D6D99D474"]),
    ("ultra_processed_chewing_portion", "#饮食代谢", ["APO_56F02B0CF0", "APO_A43D0FCF0F", "APO_B6A054AEBF", "APO_C9D5885096", "APO_E59CB1D763", "APO_1EB6C2D4B8", "APO_50BA375105"]),
    ("stretch_ vs_foam_roll", "#运动体能", ["APO_308F136062", "APO_A83FCFB023", "APO_DB3B0E580F", "APO_CD8C2B5C37", "APO_2B62F0C04B", "APO_A15C248D5E", "APO_0670E0D5B5"]),
    ("stretch_ vs_foam_roll_p2", "#运动体能", ["APO_CA44E171A5", "APO_FB2CF774C7", "APO_4A7769104D", "APO_FE6E2DD86D", "APO_5A509E30BE"]),
    ("caffeine_sleep_cutoff", "#睡眠精力", ["APO_97727885A3", "APO_9D4E43206A", "APO_3DE89FC853"]),
    ("retrieval_practice_learning", "#专注记忆", ["APO_E318482639", "APO_8225BB2361"]),
    ("interleaved_practice_learning", "#专注记忆", ["APO_049F4587E4", "APO_920FB31279"]),
    ("creatine_strength_cognition_p2", "#运动体能", ["APO_0BDBDE1D4B", "APO_8497CB191F", "APO_1BEEF723C7"]),
    ("medoid_5c0af8d006", "#运动体能", ["APO_5C0AF8D006", "APO_1BF2FD0F79"]),
    ("medoid_42b30460c4", "#饮食代谢", ["APO_42B30460C4", "APO_FAB39EB8DC"]),
    ("medoid_4eed6aec42", "#饮食代谢", ["APO_4EED6AEC42", "APO_BBBEA773C5", "APO_D6610BCC7C"]),
    ("medoid_42649bdb98", "#运动体能", ["APO_42649BDB98", "APO_C83E410BEE", "APO_2479FE53CA"]),
    ("interdental_floss_brush_jet", "#防病筛查", ["APO_050EFDA6D8", "APO_A499B52304", "APO_1DC4328D1F", "APO_6BC4D44026"]),
    ("plyometric_jump_sprint_training", "#运动体能", ["APO_DDC2D11E10", "APO_64D5689603", "APO_1BB1EEC8AD", "APO_D4F4B23EDD", "APO_1D9D4889DA"]),
    ("sprint_interval_vs_moderate_cardio", "#运动体能", ["APO_1FDFB429DF", "APO_5896D4C8C2", "APO_3AFA598E1D"]),
    ("neck_pain_strengthening_exercise", "#运动体能", ["APO_DE99EF74DA", "APO_8266FB32A2", "APO_4160A9F85B", "APO_5AAD101843", "APO_DED9C7B9DA"]),
    ("exercise_snacks_inactive_fitness", "#运动体能", ["APO_77C0E00B22", "APO_5AB2A0D2B5"]),
    ("hiit_diabetes_glycemic_fitness", "#运动体能", ["APO_592301ADFB", "APO_A9866CF07C", "APO_84E78B7862"]),
    ("isometric_handgrip_bp_trials", "#防病筛查", ["APO_40C0AE2BCD", "APO_1A6E4884BB", "APO_6A388D28C6"]),
    ("inspiratory_muscle_bp_cardio", "#防病筛查", ["APO_39220ABC21", "APO_35C447C338", "APO_38F95327F9", "APO_6A687A7FFD"]),
]


def get_paper_embeddings_matrix(papers_list: list[dict[str, Any]]) -> dict[str, list[float]]:
    raw_cache = bc.load_embeddings_cache()
    out: dict[str, list[float]] = {}
    missing: list[dict[str, Any]] = []
    for p in papers_list:
        ent = raw_cache.get(p["id"])
        vec = bc._extract_cached_vec(ent) or (ent.get("vec") if isinstance(ent, dict) and isinstance(ent.get("vec"), list) else None)
        if vec:
            out[p["id"]] = vec
        else:
            missing.append(p)

    if missing:
        print(f"[embed] Checking local Ollama nomic-embed-text for {len(missing)} new/unpacked papers...", flush=True)
        wrote_any = False
        for idx, p in enumerate(missing):
            txt, digest = bc._card_embed_text_and_hash(p)
            vec = bc.fetch_ollama_embedding(txt)
            if not vec:
                if idx == 0:
                    print("[embed] Local nomic-embed-text unavailable or sandboxed; skipping uncached embedding calls.", flush=True)
                    break
                continue
            arr = np.asarray(vec, dtype=np.float32)
            norm = float(np.linalg.norm(arr))
            if norm > 0:
                vec = (arr / norm).tolist()
            raw_cache[p["id"]] = {"h": digest, "v": vec, "vec": vec}
            out[p["id"]] = vec
            wrote_any = True
        if wrote_any:
            bc.atomic_write_json(bc.EMBEDDINGS_CACHE_PATH, raw_cache)
    return out


def cluster_papers_non_transitive(papers: dict[str, dict[str, Any]], emb_map: dict[str, list[float]]) -> list[dict[str, Any]]:
    """Two-stage non-transitive clustering:
    1) Assign papers matching explicit high-ROI canonical decision rules (capped at 9 papers per chunk by medoid rank);
    2) Cluster remaining papers via greedy medoid balls (cos_sim >= 0.755 & shared tag/action-outcome compatibility,
       strictly NO transitive chaining, max cluster size 7).
    """
    assigned: set[str] = set()
    clusters: list[dict[str, Any]] = []

    def rank_key(p: dict[str, Any]) -> tuple[int, int, int]:
        is_main = 1 if p.get("tier") == "主干实证" else 0
        is_meta = 1 if ("荟萃" in (p.get("designBadge") or "") or "系统评价" in (p.get("designBadge") or "")) else 0
        return (is_main, is_meta, int(p.get("citedCount") or 0))

    # Stage 0: Distinct standalone propositions & tight multi-paper sub-propositions
    for pid, p in sorted(papers.items()):
        if p.get("popCategory") == "动物/细胞" and pid not in DISTINCT_PROPOSITION_SOLO_IDS:
            assigned.add(pid)
            clusters.append(
                {
                    "clusterKey": f"medoid_{pid[4:].lower()}",
                    "hintTag": (p.get("tags") or ["#饮食代谢"])[0],
                    "papers": [p],
                }
            )
    for pid in sorted(DISTINCT_PROPOSITION_SOLO_IDS):
        if pid in papers and pid not in assigned:
            p = papers[pid]
            assigned.add(pid)
            clusters.append(
                {
                    "clusterKey": f"medoid_{pid[4:].lower()}",
                    "hintTag": (p.get("tags") or ["#运动体能"])[0],
                    "papers": [p],
                }
            )
    for sub_key, sub_tag, sub_pids in EXPLICIT_SUBPROPOSITION_CLUSTERS:
        sub_ps = [papers[pid] for pid in sub_pids if pid in papers and pid not in assigned]
        if sub_ps:
            sub_ps.sort(key=rank_key, reverse=True)
            for sp in sub_ps:
                assigned.add(sp["id"])
            clusters.append({"clusterKey": sub_key, "hintTag": sub_tag, "papers": sub_ps})

    # Stage A: Canonical high-ROI decision topics
    for rule_key, rule_tag, rx in CANONICAL_TOPIC_RULES:
        matched = []
        for pid, p in papers.items():
            if pid in assigned:
                continue
            blob = (
                f"{p.get('enTitle','')} {p.get('headline','')}"
                if rule_key in (
                    "helmet_seatbelt_safety",
                    "nap_cardiometabolic_risk",
                    "nap_acute_cognition_sport",
                    "ultra_processed_chewing_portion",
                    "stretch_ vs_foam_roll",
                )
                else f"{p.get('enTitle','')} {p.get('headline','')} {p.get('methodText','')} {p.get('resultText','')}"
            )
            if rx.search(blob):
                matched.append(p)
        if not matched:
            continue
        matched.sort(key=rank_key, reverse=True)
        # Split oversized canonical buckets (>8 papers) into coherent sub-balls by medoid similarity
        rem = matched[:]
        sub_idx = 0
        while rem:
            seed = rem.pop(0)
            group = [seed]
            if len(rem) > 0 and seed["id"] in emb_map:
                svec = np.asarray(emb_map[seed["id"]], dtype=np.float32)
                seed_o = set(seed.get("o") or [])
                perf_o = {"END", "STR"}
                non_perf_o = {"BP", "CV", "MEM", "ATT", "SLP"}
                scored = []
                for cand in rem:
                    cand_o = set(cand.get("o") or [])
                    if seed_o and cand_o and not (seed_o & cand_o):
                        if (bool(seed_o & perf_o) and cand_o <= non_perf_o) or (bool(cand_o & perf_o) and seed_o <= non_perf_o):
                            continue
                    cvec = emb_map.get(cand["id"])
                    sim = float(np.dot(svec, np.asarray(cvec, dtype=np.float32))) if cvec else 0.5
                    scored.append((sim, cand))
                scored.sort(key=lambda x: x[0], reverse=True)
                take = [c for _, c in scored[:7]]
                take_ids = {c["id"] for c in take}
                group.extend(take)
                rem = [c for c in rem if c["id"] not in take_ids]
            else:
                take = rem[:7]
                group.extend(take)
                rem = rem[7:]

            for g in group:
                assigned.add(g["id"])
            sub_idx += 1
            used_ckeys = {c["clusterKey"] for c in clusters}
            ckey = rule_key if sub_idx == 1 else f"{rule_key}_p{sub_idx}"
            while ckey in used_ckeys:
                sub_idx += 1
                ckey = f"{rule_key}_p{sub_idx}"
            clusters.append({"clusterKey": ckey, "hintTag": rule_tag, "papers": group})

    # Stage B: Non-transitive medoid clustering for all remaining papers (respecting legacyParentId first!)
    # First attach any unassigned legacy supportingRef to its legacyParentId if parent is still unassigned or in a small cluster
    cluster_by_paper: dict[str, dict[str, Any]] = {
        p["id"]: cl for cl in clusters for p in cl["papers"]
    }
    for pid, p in sorted(papers.items()):
        if pid in assigned:
            continue
        lparent = p.get("legacyParentId")
        if lparent and lparent in cluster_by_paper and len(cluster_by_paper[lparent]["papers"]) < 8:
            cluster_by_paper[lparent]["papers"].append(p)
            assigned.add(pid)

    unassigned = [p for pid, p in papers.items() if pid not in assigned]
    unassigned.sort(key=rank_key, reverse=True)

    # Group legacyParent + unassigned legacy children together first
    children_by_parent: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for p in unassigned:
        if p.get("legacyParentId"):
            children_by_parent[p["legacyParentId"]].append(p)

    pool = [p for p in unassigned if not p.get("legacyParentId")]
    used_in_stage_b: set[str] = set()

    for seed in pool:
        sid = seed["id"]
        if sid in used_in_stage_b:
            continue
        used_in_stage_b.add(sid)
        group = [seed]
        for ch in children_by_parent.get(sid, [])[:5]:
            if ch["id"] not in used_in_stage_b:
                used_in_stage_b.add(ch["id"])
                group.append(ch)

        svec = np.asarray(emb_map[sid], dtype=np.float32) if sid in emb_map else None
        seed_tags = set(seed.get("tags") or [])
        seed_a = set(seed.get("a") or [])
        seed_o = set(seed.get("o") or [])

        if svec is not None and len(group) < 6:
            cands_scored: list[tuple[float, dict[str, Any]]] = []
            for cand in pool:
                cid = cand["id"]
                if cid in used_in_stage_b or cid not in emb_map:
                    continue
                ctags = set(cand.get("tags") or [])
                ca = set(cand.get("a") or [])
                co = set(cand.get("o") or [])
                seed_a0 = (seed.get("a") or [""])[0]
                cand_a0 = (cand.get("a") or [""])[0]
                if not seed_a0 or seed_a0 != cand_a0 or not (seed_o & co):
                    continue
                if ("m_prot" in seed_a) != ("m_prot" in ca) or ("m_crea" in seed_a) != ("m_crea" in ca):
                    continue
                sim = float(np.dot(svec, np.asarray(emb_map[cid], dtype=np.float32)))
                bonus = 0.02 if (seed_tags & ctags) else 0.0
                if sim >= 0.765:
                    cands_scored.append((sim + bonus, cand))
            cands_scored.sort(key=lambda x: x[0], reverse=True)
            for _, picked in cands_scored[: max(0, 6 - len(group))]:
                used_in_stage_b.add(picked["id"])
                group.append(picked)
                for ch in children_by_parent.get(picked["id"], [])[:2]:
                    if ch["id"] not in used_in_stage_b and len(group) < 7:
                        used_in_stage_b.add(ch["id"])
                        group.append(ch)

        for g in group:
            assigned.add(g["id"])
        clusters.append(
            {
                "clusterKey": f"medoid_{sid[4:].lower()}",
                "hintTag": (seed.get("tags") or ["#运动体能"])[0],
                "papers": group,
            }
        )

    # Cluster any leftover children among themselves by medoid similarity >= 0.70 so siblings never scatter as solos
    leftovers = [p for pid, p in papers.items() if pid not in assigned]
    leftovers.sort(key=rank_key, reverse=True)
    while leftovers:
        lp = leftovers.pop(0)
        lgroup = [lp]
        lvec = np.asarray(emb_map[lp["id"]], dtype=np.float32) if lp["id"] in emb_map else None
        if lvec is not None and leftovers:
            la = set(lp.get("a") or [])
            lo = set(lp.get("o") or [])
            lscored = []
            for cand in leftovers:
                if cand["id"] not in emb_map:
                    continue
                if not (la & set(cand.get("a") or [])) or not (lo & set(cand.get("o") or [])):
                    continue
                ca_left = set(cand.get("a") or [])
                if ("m_prot" in la) != ("m_prot" in ca_left) or ("m_crea" in la) != ("m_crea" in ca_left):
                    continue
                sim = float(np.dot(lvec, np.asarray(emb_map[cand["id"]], dtype=np.float32)))
                if sim >= 0.78:
                    lscored.append((sim, cand))
            lscored.sort(key=lambda x: x[0], reverse=True)
            picked = [c for _, c in lscored[:5]]
            picked_ids = {c["id"] for c in picked}
            lgroup.extend(picked)
            leftovers = [c for c in leftovers if c["id"] not in picked_ids]
        for g in lgroup:
            assigned.add(g["id"])
        clusters.append(
            {
                "clusterKey": f"sub_{lp['id'][4:].lower()}",
                "hintTag": (lp.get("tags") or ["#运动体能"])[0],
                "papers": lgroup,
            }
        )

    return clusters


def is_clean_consensus_paper(p: dict[str, Any]) -> bool:
    if p.get("tier") != "主干实证":
        return False
    if re.search(r"^\s*(?:WITHDRAWN|RETRACTED)\b", str(p.get("enTitle") or ""), re.I):
        return False
    f_status = str((p.get("funding") or {}).get("status") or "")
    return not f_status.startswith("commercial")


def build_tree_synth_prompt(cluster: dict[str, Any]) -> str:
    items_desc = []
    for p in cluster["papers"]:
        items_desc.append(
            {
                "paperId": p["id"],
                "tier": p["tier"],
                "eligibleForRoot": is_clean_consensus_paper(p),
                "designBadge": p.get("designBadge", ""),
                "popCategory": p.get("popCategory", "常规成人"),
                "fundingBadge": (p.get("funding") or {}).get("badge", ""),
                "headline": p.get("headline", ""),
                "methodText": p.get("methodText", ""),
                "resultText": p.get("resultText", ""),
                "enTitle": p.get("enTitle", ""),
            }
        )
    return f"""你是 APo「命题证据树（Evidence Tree）」离线合成器。请将下方同一主题簇内的 {len(items_desc)} 篇同行评审研究合成为 1 棵（若簇内明显包含两个完全独立的不同日常问题，最多拆为 2 棵）高获得感的「上方主干短摘要 + 下方条件分支树」。

输入论文清单 JSON：
{json.dumps(items_desc, ensure_ascii=False, indent=2)}

【严格遵守的四条铁律】：
1. **零主观说教、零统计黑话**：严禁出现“建议你、你应该、别买、别做、强烈推荐、值得尝试、更实用、白练、智商税、首选方案”，严禁出现“PubMed、Cochrane、EMBASE、±、95%CI、HR=、OR=、RR=、SMD=、p<0.05、g=、效应量、标准差单位”及冒号`:`/`：`、问号`?`/`？`。
2. **主干（root）与证据等级/商业利益严格隔离**：
   - 只有当本树至少包含 1 篇 `eligibleForRoot == true`（即 `tier == "主干实证"` 且无商业资助/厂商署名/商业利益关联）的论文时，`hasConsensusRoot` 才能设为 `true`，`basisPaperIds` 只能填写 `eligibleForRoot == true` 的论文 ID，`rootSummary` 也只能总结这些非商业主干论文；
   - 任何 `eligibleForRoot == false`（含商业关联披露或 `前沿探索`）的论文绝不可放入 `basisPaperIds`，只能放入 `branches` 分支；若整簇所有论文均为 `eligibleForRoot == false`，必须将 `hasConsensusRoot` 设为 `false`！
3. **上方短摘要极简高信息差**：
   - `title`（18-34个汉字，无冒号无问号）：直接亮明这个日常决策问题的核心实测底牌（让人一眼看懂投入换回了什么，或者哪项花费其实与对照无差异）；
   - `rootSummary`（42-86个汉字）：用极简大白话把主干样本规模、对照基准与核心数字一次讲透，不废话。
   - `costLabel`（6-14个汉字，纯客观投入描述，如 `"零花钱 · 每次2-5分钟"`、`"日常食盐平替 · 零额外耗时"`、`"持续购置补剂 · 每日服"`、`"居家常规运动 · 每周数次"`）。
4. **下方分支树（`branches`，2-6 根树枝）**：
   - 若簇内有多篇论文：把不同剂量、时间窗、人群、对照基准、载体或局部小样本研究串成条件树枝，**确保输入清单里的每一篇 `paperId` 至少出现在某一根 `branch.paperIds` 或 `basisPaperIds` 中（一篇都不丢！）**；
   - 若输入只有 1 篇大综述/试验：将该论文内部测量的不同子终点/不同剂量档位/亚组边界拆成 2-3 根清晰的分支（均指向该 `paperId`），严禁编造原文没有的数字！
   - 每根树枝包含：
     - `axis`: 只能取 `["dose","window","population","comparator","vehicle","horizon","design","setting"]` 之一；
     - `axisTag`: 4-6字短签（如 `"剂量分叉"`、`"时间红线"`、`"人群边界"`、`"对照底牌"`、`"长短期"`、`"局部探索"`）；
     - `label`: **16-28个汉字单行精华结论**（写清「什么条件下 → 结果怎样」，手机单行不换行即可秒懂！）；
     - `detail`: 36-78个汉字，点击该树枝时就地展示的具体实验人数、对照做法与数值细节；
     - `paperIds`: 支撑该树枝的精确 `APO_...` 数组。
5. `tags`: 从 {json.dumps(NEW_ALLOWED_TAGS, ensure_ascii=False)} 中选 1-2 个最贴合的标签。

仅输出合法 JSON：
{{
  "trees": [
    {{
      "questionKey": "english_snake_case_topic_key",
      "title": "...",
      "costLabel": "...",
      "hasConsensusRoot": true,
      "basisPaperIds": ["APO_..."],
      "rootSummary": "...",
      "tags": ["{cluster['hintTag']}"],
      "branches": [
        {{
          "axis": "dose",
          "axisTag": "剂量分叉",
          "label": "...",
          "detail": "...",
          "paperIds": ["APO_..."]
        }}
      ]
    }}
  ]
}}"""


def build_deterministic_fallback_tree(cluster: dict[str, Any]) -> list[dict[str, Any]]:
    """Guaranteed lossless fallback if LLM output ever fails validation on a cluster."""
    ps = cluster["papers"]
    main_ps = [p for p in ps if is_clean_consensus_paper(p)]
    lead = main_ps[0] if main_ps else ps[0]
    has_root = len(main_ps) > 0
    branches = []
    for idx, p in enumerate(ps[:6]):
        ax = "design" if p.get("tier") == "前沿探索" else ("dose" if idx == 1 else "comparator")
        atag = "局部探索" if p.get("tier") == "前沿探索" else ("对照实测" if idx == 0 else "细分条件")
        lbl = sanitize_cn_line(p.get("headline") or "", 30)
        det = sanitize_cn_line(
            f"{sanitize_cn_line(p.get('methodText',''), 64)}；{sanitize_cn_line(p.get('resultText',''), 92)}",
            162,
        )
        branches.append(
            {
                "axis": ax,
                "axisTag": atag,
                "label": lbl,
                "detail": det,
                "paperIds": [p["id"]],
            }
        )
    if len(ps) > 6:
        for extra in ps[6:]:
            branches.append(
                {
                    "axis": "population",
                    "axisTag": "补充样本",
                    "label": sanitize_cn_line(extra.get("headline") or "", 30),
                    "detail": sanitize_cn_line(
                        f"{sanitize_cn_line(extra.get('methodText',''), 64)}；{sanitize_cn_line(extra.get('resultText',''), 92)}",
                        162,
                    ),
                    "paperIds": [extra["id"]],
                }
            )
    cm = lead.get("costMoney")
    cost_lbl = "零额外花费 · 日常调整" if cm == "zero" else ("低开销日用品替换" if cm == "low" else ("需购置相关补剂或器材" if cm == "recurring" else "常规实验干预条件"))
    return [
        {
            "questionKey": cluster["clusterKey"],
            "title": sanitize_cn_line(lead.get("headline") or "", 34),
            "costLabel": cost_lbl,
            "hasConsensusRoot": has_root,
            "basisPaperIds": [p["id"] for p in main_ps[:2]] if has_root else [],
            "rootSummary": sanitize_cn_line(
                f"{sanitize_cn_line(lead.get('methodText',''), 68)}；{sanitize_cn_line(lead.get('resultText',''), 92)}",
                162,
            ),
            "tags": list(lead.get("tags") or [cluster["hintTag"]])[:2],
            "branches": branches,
        }
    ]


def sanitize_cn_line(s: str, max_len: int) -> str:
    clean = str(s or "").strip().rstrip("。.").replace("：", "，").replace(":", "，").replace("？", "").replace("?", "")
    clean = clean.replace("效应量", "幅度评分").replace("标准差单位", "评分单位").replace("±", "约")
    clean = re.sub(r"\s+", " ", clean)
    if len(clean) <= max_len:
        return clean
    # Trim cleanly at last clause punctuation before max_len if possible
    cut = clean[:max_len]
    for sep in ("。", "；", "，", "、", " "):
        idx = cut.rfind(sep)
        if idx >= int(max_len * 0.58):
            return cut[:idx]
    return cut[: max_len - 1] + "…"


def synthesize_isolated_consensus_root(api_key: str, basis_papers: list[dict[str, Any]]) -> tuple[str, str]:
    """Information-theoretically isolated root synthesizer: receives ONLY clean non-commercial 主干实证 papers,
    making it physically impossible to quote any explore or commercial branch figure in Arabic or Chinese numerals.
    """
    lead = basis_papers[0]
    if len(basis_papers) == 1:
        return (
            sanitize_cn_line(lead.get("headline", ""), 44),
            sanitize_cn_line(f"{lead.get('methodText','')}；{lead.get('resultText','')}", 165),
        )
    desc = [
        {
            "paperId": p["id"],
            "designBadge": p.get("designBadge", ""),
            "popCategory": p.get("popCategory", "常规成人"),
            "headline": p.get("headline", ""),
            "methodText": p.get("methodText", ""),
            "resultText": p.get("resultText", ""),
        }
        for p in basis_papers
    ]
    prompt = f"""请仅根据下方 {len(desc)} 篇非商业主干实证研究，提炼该命题的纯客观主干标题与主干短摘要（严禁引入清单外的任何数据，严禁使用建议你/你应该/别做/更实用/智商税等说教词，严禁使用±/95%CI/HR=/OR=/p</效应量等学术符号，禁用冒号与问号）：
{json.dumps(desc, ensure_ascii=False, indent=2)}

仅输出 JSON：{{"title": "18-34字纪实陈述主标题", "rootSummary": "45-95字极简白话主干短摘要（含样本规模、对照与实测结果）"}}"""
    for _ in range(2):
        try:
            res = bc.call_deepseek(api_key, [{"role": "user", "content": prompt}])
            t_str = sanitize_cn_line(res.get("title") or "", 44)
            s_str = sanitize_cn_line(res.get("rootSummary") or "", 165)
            blob = f"{t_str} {s_str}"
            if t_str and s_str and not bc.FORBIDDEN_OPINION_RX.search(blob) and not bc.FORBIDDEN_ACADEMIC_JARGON_RX.search(blob):
                return (t_str, s_str)
        except Exception:
            time.sleep(0.4)
    return (
        sanitize_cn_line(lead.get("headline", ""), 44),
        sanitize_cn_line(f"{lead.get('methodText','')}；{lead.get('resultText','')}", 165),
    )


NODE_NULL_CONCL_RX = re.compile(
    r"无显著差异|无实质差异|无差异|没有显著差异|持平|无净获益|未降低|未改善|无显著改善|整体无效|均无效|"
    r"平均缩短0天|平均0天|效果减弱|证据极低质量|效果不确定|没拉开差距|无差别|变化几乎为零|无效果|无关联"
)
NODE_POSITIVE_ONLY_ARM_RX = re.compile(
    r"团体锻炼.*降跌倒率|居家安全改造.*降跌倒率|手卫生使呼吸道感染相对减少|"
    r"单配体锌片缩短病程3\.4天|24至48小时内含锌片可缩短病程|仅两项试验看到一年伤病发生率降低"
)


def is_node_genuinely_null_debunk(node_text: str, is_root: bool = False) -> bool:
    txt = str(node_text or "")
    if not txt or not NODE_NULL_CONCL_RX.search(txt):
        return False
    if NODE_POSITIVE_ONLY_ARM_RX.search(txt):
        return False
    # Exclude branches that ONLY state positive sick-leave reduction without mentioning null illness days
    if "自报病假少29%" in txt and "生病天数" not in txt and "免疫指标当场没变化" not in txt:
        return False
    # Exclude mixed roots that lead with effective interventions alongside one null comparator
    if is_root and re.search(r"团体锻炼跌倒率降|单配体锌片平均缩短3\.37天|泡完12小时压力评分明显下降", txt):
        return False
    return True


NODE_PAID_INTERVENTION_RX = re.compile(
    r"补肉碱|肉碱组|补肌酸|补咖啡因|咖啡因口香糖|茶氨酸|褪黑素|鱼油|复合维生素|维生素D|"
    r"升降桌|站立桌|冰背心|纳米激光|光疗组|电刺激|加压抗阻|血流限制|Fitbit|助动手套|"
    r"传感垫|压力传感|假肢|Genium|加重毯|脚踏装置|活动工位|走步工位|呼吸装置|器械吸气|吸气肌训练|"
    r"碳板鞋|极简鞋|厚底TPE|追踪器|便携冷敷|冷敷装置|相变冷毯|冷毯|包月健身|登山杖|肩扛GPS|廉价GPS|佩戴三设备|"
    r"全身冷冻|全身冷疗|冷疗设备|优于冷冻|零下1[0-9]{2}度|角膜塑形镜|雾化|吸低浓度二氧化碳|"
    r"肉毒|神经阻断|微透析|水毯|热水服|桑拿|虚拟餐|虚拟现实|蓝光环境|杠铃|哑铃|卧推|腿举|1RM|自由重量|健身房|功率车|跑步机|帕玛森奶酪|加味精汤|速度损失|换鞋|鞋垫|推拿"
)
COST_LABEL_PAID_RX = re.compile(
    r"购置|购买|购入|单次投入|包月|器材|跑鞋|冷敷装置|健身房|教练带练|监督训练|假肢|传感垫|加重毯|脚踏装置|活动工位|呼吸装置|追踪器|"
    r"登山杖|GPS|佩戴.*设备|雾化|泳池|理疗|冷疗设备|冷毯"
)
NON_ACTION_AXIS_TAGS = {
    "证据层级",
    "证据底牌",
    "汇总底牌",
    "综述汇总",
    "设盲边界",
    "质量分叉",
    "神经阻断",
    "机制底牌",
    "机制分叉",
    "因果推断",
    "反向通路",
    "传输实况",
    "用户感知",
    "样本载体",
    "证据类型",
    "地域边界",
    "季节窗口",
}
# Branches describing ONLY a passive control, uninterrupted sitting, placebo, no-intervention arm,
# invasive lab pathway blockade, COI disclaimer, or pure sample-size/generalizability/methodology caveat
PURE_CONTROL_OR_CAVEAT_LABEL_RX = re.compile(
    r"^(?:全程(?:坐|不打断|不动|静坐|久坐)|连续坐|纯坐着|照常生活对照|安慰剂组|常规护理组|仅健康教育对照|"
    r"不练对照组|不干预对照|空白对照|\d+度温水对照|对照条件为|不加入想象训练|居家低强度运动\d+个月|"
    r"只改工位不拉伸|单纯延长睡眠|右侧睡与平躺|手掌冷敷与不冷敷|年轻人连续坐后|"
    r"荟萃\d+篇|汇总\d+项|\d+项随机对照.*汇总|随机对照\d+人设计|"
    r"堵住.*通路|阻断.*通路|实验室外组织液|"
    r"交叉设计小样本仅提示|同一批住院医自身前后对照|"
    r"(?:该)?交叉试验仅\d+人|仅\d+名.*小样本|仅.*小样本验证|小样本交叉试验|仅在.*中测试.*效果未知)|"
    r"不练对照组|未训练对照组|商业利益关联需谨慎|小样本探索结果|小样本探索尚无共识|"
    r"不能外推其他年龄|超重亚健康人群未验证|健康人群与长期效果未测"
)
PURE_CAVEAT_NODE_TEXT_RX = re.compile(
    r"不能直接外推|不能外推|外推受限|外推到.*需谨慎|是否同样适用尚不明确|尚不明确|尚未验证|未直接验证|未提供.*随访|"
    r"探索结果仅限|仅限该人群|限于该人群边界|观察边界|小样本交叉试验结果|作者声明存在商业利益|"
    r"属前沿探索性小样本|属于前沿探索性小样本|需更大样本验证|单组前后对照无法区分|剔除一个极端小样本|"
    r"证据确定性被评为|未按.*亚组拆分|自身对照排除个体差异|两条线各走各的|未在摘要中给出具体数值|"
    r"另测.*比同龄对照|长期冥想者睡得少|重读组在复习过程中|停练\d+周后.*回退"
)
OUTCOME_PREDICATE_RX = re.compile(
    r"降|升|涨|减|增|快|慢|少|多|改善|提高|缩短|延长|持平|无差|没变|没动|更低|更高|更好|更牢|更准|更稳|更强|更弱|优于|有效|回正|拉回|抵消|翻倍"
)
# Branches describing general daily dietary macro/dairy/sugar habits rather than a <=5m discrete micro-action
NON_QUICK5M_DIET_HABIT_LABEL_RX = re.compile(
    r"饮食钙|牛奶奶制品|蔗糖最高组|液体最高组"
)


def is_multi_study_review_paper(p: dict[str, Any]) -> bool:
    db = str(p.get("designBadge") or "")
    return ("荟萃" in db or "系统评价" in db) and "·1篇" not in db


def clean_meta_tongbi(txt: str) -> str:
    if not txt or ("同一批" not in txt and "同批" not in txt):
        return txt
    s = str(txt)
    s = re.sub(r"同一批(\d+\s*(?:项|篇|份))", r"纳入的\1", s)
    s = re.sub(r"同一批(\d+\s*名)", r"汇总的\1", s)
    s = re.sub(r"同一批(?:对照)?(?:研究|试验|实验|队列)(?:里|中)?", "纳入的各研究中", s)
    s = re.sub(r"把同一批([^，,。；;]{1,10}?)分成", r"把各试验\1分成", s)
    s = re.sub(r"把同(?:一)?批([^，,。；;]{1,10}?)的", r"把各试验中\1的", s)
    s = re.sub(r"把同一批人", "把各研究受试者", s)
    s = re.sub(r"让同一批人在", "各交叉试验受试者在", s)
    s = re.sub(r"同(?:一)?批足球员", "足球运动员", s)
    s = re.sub(r"同一批运动任务", "不同运动任务汇总", s)
    s = re.sub(r"同一批动作任务(?:里|中)?", "各动作学习实验中", s)
    s = re.sub(r"同一批抗阻耐力测试里", "多项抗阻耐力测试汇总中", s)
    s = re.sub(r"同一批进食实验里", "多项进食实验中", s)
    s = re.sub(r"同一批菜单和食物", "相同菜单与食物对照实验中", s)
    s = re.sub(r"同一批菜单", "相同菜单对照实验中", s)
    s = re.sub(r"同(?:一)?批", "各纳入试验的", s)
    return s


PAPER_ONEOFF_POSITIVE_RX = re.compile(
    r"(?:salt substitute|potassium-enriched salt|low-sodium salt|低钠盐|富钾盐|代盐|"
    r"vaccin(?:e|ation)|immunization|疫苗|接种|"
    r"helicobacter pylori.*eradication|幽门螺杆菌.*根除|"
    r"colonoscopy|sigmoidoscopy|fecal immunochemical|fecal occult blood|mammography|low-dose ct|bone mineral density.*screening|"
    r"肠镜|乙状结肠镜|便潜血|粪便隐血|粪便DNA|钼靶筛查|低剂量螺旋CT|骨密度筛查|"
    r"smoke alarm|carbon monoxide alarm|home modification|home safety assessment|window.*guard|"
    r"烟雾报警|一氧化碳报警|居家安全改造|防跌倒改造|"
    r"air cleaner|air purifier|hepa.*filtration|bedroom ventilation|空气净化器|卧室通风|"
    r"sit-stand desk|standing desk|arm support|medium-firm mattress|high-heat-conductivity mattress|cervical pillow|latex.*pillow|under-pillow.*alarm|"
    r"升降桌|坐站桌|前臂支撑|工效学扶手|中等硬度床垫|高导热床垫|乳胶与弹簧枕|压力传感闹钟|"
    r"powered toothbrush|electric toothbrush|defocus incorporated multiple segments|spectacle lenses.*myopia control|earplugs|"
    r"电动牙刷|防控微透镜|近视防控.*框架镜|耳塞.*(?:音乐节|演唱会|听力)|"
    r"notification batch|batching.*notifications|phone.*out of sight|automatic renewal|default.*opt-in|upfront fee disclosure|abrupt.*smoking cessation|implementation intentions|"
    r"批量.*通知|分批.*通知|关闭.*通知|手机放.*视线外|自动续费|默认续订|设定戒烟日一次断烟|执行意图|"
    r"cool running water.*burn|oral rehydration.*diarrh|public-access defibrillation|chest-compression-only.*cpr|"
    r"流动冷水.*烫伤|口服补液盐|自动体外除颤|单纯胸外按压|只按胸不吹气)",
    flags=re.I,
)
PAPER_DAILY_WILLPOWER_RX = re.compile(
    r"(?:每周\d+次|抗阻训练|有氧训练|高强度间歇|慢跑|禁食|限时进食|热量限制|正念冥想|每日拉伸|泡沫轴|"
    r"resistance training|aerobic training|interval training|time-restricted eating|calorie restriction|mindfulness meditation)",
    flags=re.I,
)


def is_paper_one_off(p: dict[str, Any]) -> bool:
    db = str(p.get("designBadge") or "")
    if any(k in db for k in ("观察", "队列", "横断面", "病例对照", "仅相关", "事后相关")):
        return False
    if p.get("popCategory") == "动物/细胞" or bool(p.get("isNullDebunk")):
        return False
    blob = f"{p.get('enTitle','')} {p.get('headline','')} {p.get('methodText','')}"
    if PAPER_DAILY_WILLPOWER_RX.search(blob) and not re.search(r"居家安全改造|坐站桌|升降桌|低钠盐|疫苗|根除|报警器|净化器", blob):
        return False
    if bool(p.get("isOneOff")):
        return True
    return bool(PAPER_ONEOFF_POSITIVE_RX.search(blob))


def compute_node_action_meta(
    pids: list[str],
    papers: dict[str, dict[str, Any]],
    node_text: str = "",
    is_root: bool = False,
    cost_label_hint: str = "",
    branch_label: str = "",
    axis_tag: str = "",
) -> dict[str, Any]:
    backed = [papers[pid] for pid in pids if pid in papers]
    if not backed:
        return {"zeroCost": False, "quick5m": False, "oneOff": False, "nullDebunk": False, "strictIndep": False, "costMoney": "unknown", "activeMinutes": None}
    lead = backed[0]
    cm = lead.get("costMoney", "unknown")
    act_m = lead.get("activeMinutes")
    lbl_paid = bool(cost_label_hint and COST_LABEL_PAID_RX.search(cost_label_hint) and "零" not in cost_label_hint)
    design_only_lbl = bool(
        not is_root
        and branch_label
        and re.search(r"(?:结果|证据|人群|对照|样本|对比)$", branch_label)
        and not OUTCOME_PREDICATE_RX.search(branch_label)
    )
    is_pure_ctrl = bool(
        not is_root
        and (
            axis_tag in NON_ACTION_AXIS_TAGS
            or (branch_label and PURE_CONTROL_OR_CAVEAT_LABEL_RX.search(branch_label))
            or (node_text and PURE_CAVEAT_NODE_TEXT_RX.search(node_text))
            or design_only_lbl
        )
    )
    is_diet_habit = bool(not is_root and branch_label and NON_QUICK5M_DIET_HABIT_LABEL_RX.search(branch_label))
    zero_cost = (
        not is_pure_ctrl
        and all(p.get("costMoney") == "zero" for p in backed)
        and not bool(NODE_PAID_INTERVENTION_RX.search(str(node_text or "")))
        and not lbl_paid
    )
    quick_5m = (
        not is_pure_ctrl
        and not is_diet_habit
        and all(isinstance(p.get("activeMinutes"), int) and p["activeMinutes"] <= 5 for p in backed)
    )
    if not is_root and not is_pure_ctrl and not is_diet_habit and not quick_5m:
        # Only APO_8DC571DDF6 (5/10/20/30-min multi-arm nap RCT) has an abstract-verified 5-min sub-arm inside a >5m paper
        sub_txt = f"{branch_label} {node_text}"
        if pids == ["APO_8DC571DDF6"] and re.search(r"(?:午睡|小睡|下午\d+点睡)\s*5\s*分钟", sub_txt):
            act_m = 5
            quick_5m = True
    if is_pure_ctrl:
        cm = "none"
        act_m = None
    elif is_diet_habit:
        act_m = None
    if is_root:
        paper_null_ok = all(bool(p.get("isNullDebunk")) and p.get("tier") == "主干实证" for p in backed)
    else:
        paper_null_ok = any(bool(p.get("isNullDebunk")) and p.get("tier") == "主干实证" for p in backed)
    null_debunk = bool(paper_null_ok and is_node_genuinely_null_debunk(node_text, is_root=is_root))
    one_off = bool(
        not is_pure_ctrl
        and not null_debunk
        and all(is_paper_one_off(p) for p in backed)
        and not PAPER_DAILY_WILLPOWER_RX.search(f"{branch_label} {node_text}")
    )
    strict_indep = all(bool((p.get("funding") or {}).get("independentStrict")) for p in backed)
    return {
        "zeroCost": zero_cost,
        "quick5m": quick_5m,
        "oneOff": one_off,
        "nullDebunk": null_debunk,
        "strictIndep": strict_indep,
        "costMoney": cm,
        "activeMinutes": act_m,
    }


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Synthesize APo Evidence Trees")
    ap.add_argument("--no-deepseek", action="store_true", help="Never call DeepSeek API; use pre-populated Neon cache + deterministic fallback")
    ap.add_argument("--export-uncached", default="", help="Export uncached cluster prompts & isolated-root jobs to JSON and exit without calling any LLM")
    cli_args = ap.parse_args()

    no_ds = bool(cli_args.no_deepseek or cli_args.export_uncached)
    api_key = "" if no_ds else bc.get_deepseek_key()
    papers: dict[str, dict[str, Any]] = json.loads(PAPERS_MASTER_PATH.read_text(encoding="utf-8"))
    print(f"[stage-3] Loaded {len(papers)} master paper records from {PAPERS_MASTER_PATH}", flush=True)

    papers_list = list(papers.values())
    emb_map = get_paper_embeddings_matrix(papers_list)
    clusters = cluster_papers_non_transitive(papers, emb_map)
    multi_cnt = sum(1 for c in clusters if len(c["papers"]) >= 2)
    solo_cnt = sum(1 for c in clusters if len(c["papers"]) == 1)
    print(f"[stage-3] Built {len(clusters)} topic clusters (multi-paper={multi_cnt}, single-paper={solo_cnt}).", flush=True)

    synth_cache: dict[str, Any] = {}
    if TREE_SYNTH_CACHE_PATH.is_file():
        try:
            synth_cache = json.loads(TREE_SYNTH_CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            synth_cache = {}

    def cluster_sig(cl: dict[str, Any]) -> str:
        ids_str = ",".join(sorted(p["id"] for p in cl["papers"]))
        return hashlib.sha256(ids_str.encode("utf-8")).hexdigest()[:14]

    def tree_has_non_clean_number_leak(rt: dict[str, Any], cl_papers: list[dict[str, Any]]) -> bool:
        if not rt.get("hasConsensusRoot"):
            return False
        raw_basis = rt.get("basisPaperIds") or []
        if not raw_basis or any(pid not in papers or not is_clean_consensus_paper(papers[pid]) for pid in raw_basis):
            return True
        clean_ps = [p for p in cl_papers if is_clean_consensus_paper(p)]
        if not clean_ps:
            return True
        clean_blob = " ".join(f"{p.get('headline','')} {p.get('methodText','')} {p.get('resultText','')} {p.get('enAbstract','')}" for p in clean_ps)
        rsum = f"{rt.get('title','')} {rt.get('rootSummary','')}"
        rnums = re.findall(r"\d+(?:\.\d+)?", rsum)
        for p in cl_papers:
            if is_clean_consensus_paper(p):
                continue
            p_blob = f"{p.get('headline','')} {p.get('methodText','')} {p.get('resultText','')}"
            leaked = [n for n in rnums if len(n) >= 2 and n not in clean_blob and n in p_blob]
            if leaked:
                return True
        return False

    def cached_entry_clean(cl: dict[str, Any]) -> bool:
        ent = synth_cache.get(cl["clusterKey"])
        if not ent or ent.get("sig") != cluster_sig(cl):
            return False
        for rt in ent.get("trees") or []:
            if tree_has_non_clean_number_leak(rt, cl["papers"]):
                return False
        return True

    todo_clusters = [cl for cl in clusters if not cached_entry_clean(cl)]
    if cli_args.export_uncached:
        export_jobs = [
            {
                "clusterKey": cl["clusterKey"],
                "sig": cluster_sig(cl),
                "hintTag": cl["hintTag"],
                "paperCount": len(cl["papers"]),
                "paperIds": [p["id"] for p in cl["papers"]],
                "prompt": build_tree_synth_prompt(cl),
            }
            for cl in todo_clusters
        ]
        Path(cli_args.export_uncached).write_text(json.dumps(export_jobs, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[export-uncached] Exported {len(export_jobs)} uncached cluster jobs -> {cli_args.export_uncached}", flush=True)
        return 0

    print(
        f"[stage-3] Uncached clusters: {len(todo_clusters)}/{len(clusters)} "
        f"(mode={'no-deepseek-deterministic' if no_ds else 'deepseek'})...",
        flush=True,
    )
    lock = threading.Lock()

    def synth_worker(cl: dict[str, Any]) -> None:
        sig = cluster_sig(cl)
        valid_ids = {p["id"] for p in cl["papers"]}
        raw_trees = None
        for attempt in ([] if no_ds else range(2)):
            try:
                res = bc.call_deepseek(api_key, [{"role": "user", "content": build_tree_synth_prompt(cl)}])
                cand_trees = res.get("trees") if isinstance(res, dict) else None
                if isinstance(cand_trees, list) and len(cand_trees) >= 1:
                    ok = True
                    for t in cand_trees:
                        blob = f"{t.get('title','')} {t.get('rootSummary','')} " + " ".join(
                            f"{b.get('label','')} {b.get('detail','')}" for b in (t.get("branches") or [])
                        )
                        if bc.FORBIDDEN_OPINION_RX.search(blob) or bc.FORBIDDEN_ACADEMIC_JARGON_RX.search(blob):
                            ok = False
                            break
                        if not (t.get("branches") and isinstance(t.get("branches"), list)):
                            ok = False
                            break
                        if tree_has_non_clean_number_leak(t, cl["papers"]):
                            ok = False
                            break
                    if ok:
                        raw_trees = cand_trees
                        break
            except Exception as err:
                print(f"[warn] Tree synth error on {cl['clusterKey']}: {err}", flush=True)
                time.sleep(0.5)

        if not raw_trees:
            raw_trees = build_deterministic_fallback_tree(cl)

        # Ensure 100% lossless paper coverage inside the cluster
        covered: set[str] = set()
        for t in raw_trees:
            t["basisPaperIds"] = [
                pid for pid in (t.get("basisPaperIds") or [])
                if pid in valid_ids and is_clean_consensus_paper(papers[pid])
            ]
            cleaned_brs = []
            for b in t.get("branches") or []:
                bpids = [pid for pid in (b.get("paperIds") or []) if pid in valid_ids]
                if not bpids:
                    bpids = [cl["papers"][0]["id"]]
                covered.update(bpids)
                cleaned_brs.append({**b, "paperIds": bpids})
            covered.update(t["basisPaperIds"])
            t["branches"] = cleaned_brs or build_deterministic_fallback_tree(cl)[0]["branches"]

        missing_in_cl = [p for p in cl["papers"] if p["id"] not in covered]
        for mp in missing_in_cl:
            raw_trees.extend(
                build_deterministic_fallback_tree(
                    {
                        "clusterKey": f"solo_{mp['id'][4:].lower()}",
                        "hintTag": (mp.get("tags") or [cl["hintTag"]])[0],
                        "papers": [mp],
                    }
                )
            )

        with lock:
            synth_cache[cl["clusterKey"]] = {"sig": sig, "trees": raw_trees}
            print(f"  [+tree {cl['clusterKey']}] -> {len(raw_trees)} tree(s): {raw_trees[0].get('title','')[:28]}", flush=True)

    if todo_clusters:
        with concurrent.futures.ThreadPoolExecutor(max_workers=14) as ex:
            for fut in [ex.submit(synth_worker, cl) for cl in todo_clusters]:
                fut.result()
        bc.atomic_write_json(TREE_SYNTH_CACHE_PATH, synth_cache)

    # Preload & batch-compute isolated consensus roots for any mixed tree with >=2 clean basis papers
    root_iso_cache: dict[str, dict[str, str]] = {}
    if ROOT_ISOLATED_CACHE_PATH.is_file():
        try:
            root_iso_cache = json.loads(ROOT_ISOLATED_CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            root_iso_cache = {}

    iso_jobs: dict[str, list[dict[str, Any]]] = {}
    for cl in clusters:
        entry = synth_cache.get(cl["clusterKey"]) or {"trees": build_deterministic_fallback_tree(cl)}
        for rt in entry["trees"]:
            all_p: list[str] = []
            for pid in rt.get("basisPaperIds") or []:
                if pid in papers and pid not in all_p:
                    all_p.append(pid)
            for b in rt.get("branches") or []:
                for pid in b.get("paperIds") or []:
                    if pid in papers and pid not in all_p:
                        all_p.append(pid)
            if not all_p:
                all_p = [p["id"] for p in cl["papers"]]
            clean_m_all = [pid for pid in all_p if is_clean_consensus_paper(papers[pid])]
            raw_clean_b = [pid for pid in (rt.get("basisPaperIds") or []) if pid in all_p and is_clean_consensus_paper(papers[pid])]
            clean_m = raw_clean_b if raw_clean_b else clean_m_all[:1]
            has_non_clean = any(not is_clean_consensus_paper(papers[pid]) for pid in all_p)
            if len(clean_m) >= 2 and has_non_clean:
                iso_key = hashlib.sha256(",".join(sorted(clean_m)).encode("utf-8")).hexdigest()[:16]
                cand_t = sanitize_cn_line(rt.get("title") or "", 44)
                cand_s = sanitize_cn_line(rt.get("rootSummary") or "", 165)
                cand_blob = f"{cand_t} {cand_s}"
                if (
                    no_ds
                    and cand_t
                    and cand_s
                    and not tree_has_non_clean_number_leak(rt, cl["papers"])
                    and not bc.FORBIDDEN_OPINION_RX.search(cand_blob)
                    and not bc.FORBIDDEN_ACADEMIC_JARGON_RX.search(cand_blob)
                ):
                    root_iso_cache[iso_key] = {"title": cand_t, "rootSummary": cand_s}
                elif iso_key not in root_iso_cache:
                    iso_jobs[iso_key] = [papers[pid] for pid in clean_m]

    if iso_jobs or no_ds:
        if no_ds:
            for ik, bps in iso_jobs.items():
                lead_bp = bps[0]
                root_iso_cache[ik] = {
                    "title": sanitize_cn_line(lead_bp.get("headline", ""), 44),
                    "rootSummary": sanitize_cn_line(f"{lead_bp.get('methodText','')}；{lead_bp.get('resultText','')}", 165),
                }
            bc.atomic_write_json(ROOT_ISOLATED_CACHE_PATH, root_iso_cache)
        else:
            print(f"[stage-3b] Synthesizing {len(iso_jobs)} information-isolated multi-paper roots...", flush=True)
            iso_lock = threading.Lock()

            def iso_worker(ik: str, bps: list[dict[str, Any]]) -> None:
                t_s, r_s = synthesize_isolated_consensus_root(api_key, bps)
                with iso_lock:
                    root_iso_cache[ik] = {"title": t_s, "rootSummary": r_s}

            with concurrent.futures.ThreadPoolExecutor(max_workers=16) as ex:
                for fut in [ex.submit(iso_worker, ik, bps) for ik, bps in iso_jobs.items()]:
                    fut.result()
            bc.atomic_write_json(ROOT_ISOLATED_CACHE_PATH, root_iso_cache)

    # Assemble final normalized TreeCards & verify all invariants
    final_trees: list[dict[str, Any]] = []
    seen_tree_ids: set[str] = set()
    globally_seen_pids: set[str] = set()
    paper_to_trees: dict[str, list[str]] = defaultdict(list)

    for cl in clusters:
        entry = synth_cache.get(cl["clusterKey"]) or {"trees": build_deterministic_fallback_tree(cl)}
        for idx, rt in enumerate(entry["trees"]):
            all_pids_ordered: list[str] = []
            for pid in rt.get("basisPaperIds") or []:
                if pid in papers and pid not in globally_seen_pids and pid not in all_pids_ordered:
                    all_pids_ordered.append(pid)
            for b in rt.get("branches") or []:
                for pid in b.get("paperIds") or []:
                    if pid in papers and pid not in globally_seen_pids and pid not in all_pids_ordered:
                        all_pids_ordered.append(pid)
            if not all_pids_ordered:
                all_pids_ordered = [p["id"] for p in cl["papers"] if p["id"] not in globally_seen_pids]
            if not all_pids_ordered:
                continue

            PINNED_CLUSTER_QKEYS: dict[str, str] = {
                "medoid_bd24b9db20": "late_dinner_glucose_metabolism",
                "cold_immersion_recovery_hypertrophy_p3": "post_exercise_cold_water_immersion_recovery_vs_adaptation",
                "sweetener_water_weight_p2": "premeal_drink_swap_energy_intake",
                "load_failure_hypertrophy_vbt": "low_vs_high_load_resistance_training",
                "medoid_47b9cf4174": "hiit_cardiometabolic_overweight",
                "medoid_1e17518f02": "sit_stand_desk_office_sitting",
                "carb_mouth_rinse": "carbohydrate_mouth_rinse_endurance_performance",
                "carb_mouth_rinse_p2": "carbohydrate_mouth_rinse_cycling_endurance",
                "medoid_3d35426939": "motor_control_exercise_chronic_low_back_pain",
            }
            qkey_raw = re.sub(r"[^a-z0-9_]+", "_", str(rt.get("questionKey") or cl["clusterKey"]).lower()).strip("_") or cl["clusterKey"]
            if idx == 0 and cl["clusterKey"] in PINNED_CLUSTER_QKEYS:
                qkey_raw = PINNED_CLUSTER_QKEYS[cl["clusterKey"]]
            tid_base = "TREE_" + hashlib.sha256(f"{cl['clusterKey']}::{idx}::{qkey_raw}".encode("utf-8")).hexdigest()[:10].upper()
            if all_pids_ordered == ["APO_496C43E7DB"]:
                tid_base = "TREE_EE86004E5D"
            if tid_base in seen_tree_ids:
                tid_base = tid_base + f"_{idx}"
            seen_tree_ids.add(tid_base)

            clean_main_pids = [pid for pid in all_pids_ordered if is_clean_consensus_paper(papers[pid])]
            raw_clean_basis = [
                pid for pid in (rt.get("basisPaperIds") or [])
                if pid in all_pids_ordered and is_clean_consensus_paper(papers[pid])
            ]
            basis_pids = raw_clean_basis if raw_clean_basis else clean_main_pids[:1]

            has_consensus = len(basis_pids) > 0
            has_non_clean_in_tree = any(not is_clean_consensus_paper(papers[pid]) for pid in all_pids_ordered)
            lane = "主干实证" if has_consensus else "前沿探索"
            lead_pid = basis_pids[0] if has_consensus else all_pids_ordered[0]
            lead_paper = papers[lead_pid]

            if has_consensus and has_non_clean_in_tree:
                if len(basis_pids) == 1:
                    title = sanitize_cn_line(lead_paper.get("headline", ""), 44)
                    root_sum = sanitize_cn_line(f"{lead_paper.get('methodText','')}；{lead_paper.get('resultText','')}", 165)
                else:
                    iso_key = hashlib.sha256(",".join(sorted(basis_pids)).encode("utf-8")).hexdigest()[:16]
                    iso_val = root_iso_cache.get(iso_key) or {}
                    title = sanitize_cn_line(iso_val.get("title") or lead_paper.get("headline", ""), 44)
                    root_sum = sanitize_cn_line(iso_val.get("rootSummary") or f"{lead_paper.get('methodText','')}；{lead_paper.get('resultText','')}", 165)
            else:
                raw_t = str(rt.get("title") or lead_paper.get("headline", ""))
                if raw_t == "洋甘菊闻香与眼罩睡姿器加牙套改善睡眠呼吸":
                    raw_t = "闻洋甘菊油降失眠评分，睡姿器配牙套减呼吸暂停"
                elif all_pids_ordered == ["APO_E160492254"]:
                    raw_t = "久坐七小时四项炎症涨五成 每半小时走三分钟三项降两至四成"
                title = sanitize_cn_line(raw_t, 44)
                raw_rsum = rt.get("rootSummary") or f"{lead_paper.get('methodText','')}；{lead_paper.get('resultText','')}"
                if all_pids_ordered == ["APO_E160492254"]:
                    raw_rsum = "同一批32名1型糖尿病成人分两次坐7小时，一次全程坐，一次餐后每30分钟起身走3分钟。全程坐后TNF-α涨67%、IL-1β涨49%、PAI-1涨49%、纤维蛋白原涨62%；插走组TNF-α降22%、PAI-1降42%、纤维蛋白原降44%，IL-1β降9%无显著变化"
                root_sum = sanitize_cn_line(raw_rsum, 165)
            root_ref_pids = basis_pids if has_consensus else all_pids_ordered
            if "APO_63F8CAA06B" in all_pids_ordered and "少吃7.8%" in title:
                title = "餐前喝甜饮比白水多吃7.8% 换牛奶果汁多吃14.9%"
            elif all_pids_ordered == ["APO_341AA794DD"]:
                title = "久坐每30分钟走5分钟压低血糖曲线 血压各剂量均降"
                root_sum = "11名中老年人交叉完成8小时不打断与四种步行打断方案，仅每30分钟走5分钟组餐后血糖增量面积显著下降（净降11.8）；收缩压四种方案均降低，每60分钟走1分钟降5.2mmHg"
            elif all_pids_ordered == ["APO_CA0BCB530A"]:
                title = "高温预冷对固定负荷运动提升更明显 自选节奏提升较小"
                root_sum = "汇总59项交叉试验，对比高温下预冷或运动中降温在自选节奏与固定负荷运动中的表现。预冷在固定负荷中改善标准化幅度为0.74，高于自选节奏的0.29；运动中降温两种模式改善相当"
            elif all_pids_ordered == ["APO_8EE17EEB79"]:
                title = "高手机使用颈痛比值比达2.11 纯坐着时长关联不显著"
                root_sum = "汇总27份报告评估成人久坐行为与颈痛关联，总久坐颈痛比值比1.50，高手机使用比值比2.11，电脑使用比值比1.30，纯坐着时长关联不显著，大学生群体信号最明显"
            elif all_pids_ordered == ["APO_8570391EB2"]:
                title = "连续值班超24小时报告车祸比值比2.3 险情比值比5.9"
            elif all_pids_ordered == ["APO_F57A1AF1DF"]:
                title = "长睡人群糖网比值比1.84 短睡人群白内障比值比1.20"
                root_sum = "汇总21篇观察性研究，长睡与糖尿病视网膜病变关联比值比1.84（全天含午睡总长睡比值比1.74），短睡与白内障关联比值比1.20；每晚睡眠超10小时者近视关联比值比1.02"
            elif all_pids_ordered == ["APO_A32A3B7BBD"]:
                title = "步数垫底叠加夜醒最多 血压高波动比值比达2.01"
                root_sum = "社区中老年家用设备测一年，步数最低档血压高波动比值比1.44，夜醒最多档比值比1.37，两项叠加比值比2.01（超额相对风险0.20）"
            elif all_pids_ordered == ["APO_83F23C6DCA"]:
                title = "戴头盔骑行头伤比值比0.40脑伤0.42 颈伤比值比1.36"
                root_sum = "汇总1987至1998年多国研究，戴头盔对比不戴头盔骑行者的头部伤汇总比值比0.40、脑伤0.42、面部伤0.53、致命伤0.27；三项颈部伤研究比值比1.36，可能不适用于更轻的现代头盔"
            elif all_pids_ordered == ["APO_FFC9191ED6"]:
                root_sum = root_sum.replace("整体戒烟几率约高七成", "整体戒烟比值比1.70（平均戒烟率10.7%对4.9%）")
            elif all_pids_ordered == ["APO_C5559E2C04"]:
                root_sum = "系统综述共纳78项物理防护随机试验；其中社区医用或外科口罩对比不戴口罩，流感样或新冠样疾病风险比0.95（9项共276917人），实验室确诊流感或新冠风险比1.01（6项共13919人），均无实质差异"
            elif all_pids_ordered == ["APO_32667A54F4"]:
                root_sum = "系统综述纳159项随机试验共79193名社区老人：团体锻炼跌倒率降29%（16项3622人），居家锻炼降32%（7项951人），居家安全改造降19%（6项4208人），维生素D整体跌倒率持平（7项9324人）"
            elif all_pids_ordered == ["APO_F1C43C76FB"]:
                root_sum = "系统综述纳16项成人随机试验（14项含结局共182880人），随访中位9年：总死亡风险比0.99（9项155899人），心血管死亡1.03（8项152435人），癌症死亡1.01（8项139290人），均无实质差异"
            elif all_pids_ordered == ["APO_7F219BFE59"]:
                root_sum = "系统综述纳108项随机试验共23407名60岁以上社区老人（运动对照不运动81项19684人）：跌倒率降23%、每千人年少195次（59项12981人），跌倒人数少72人（63项13518人），需住院跌倒无显著差异（2项1705人）"
            elif all_pids_ordered == ["APO_1790C45FCD"]:
                root_sum = "利用既有双盲试验中120名电脑视疲劳者的数据做事后相关分析，2小时费眼任务后疲劳总分平均涨92分，闪烁融合频率只降0.7赫兹，两者相关系数仅负0.13，各分项也均不相关"
            elif all_pids_ordered == ["APO_1D3BB7E097"]:
                root_sum = "56名常规成人在三日游戏展会随机分组，对比单用护眼措施与每日加滴4次无防腐剂玻尿酸人工泪液：单用护眼组眼干与视疲劳明显上升，加滴泪液组反而下降，但客观泪膜指标两组差别不大"
            elif all_pids_ordered == ["APO_980EA26AA9"]:
                root_sum = "7945名美国成人在线随机分五组，对比只标热量与四种解释型包装标签：四种标签使假设选购的饮料热量少28至39千卡、零食少13至19千卡，绿色标签主观评价最低但减热量幅度与其他标签相当"
            elif all_pids_ordered == ["APO_E4026D690F"]:
                root_sum = "1062名心血管高危者随机分四组戴设备计步并自选目标：12个月内游戏化加金钱奖励组合组日均步数比对照组多868步，单用游戏化多538步，单用金钱奖励多492步；停干预6个月后仅组合组仍多576步"
            elif "APO_A02DCB62F4" in all_pids_ordered and not has_consensus:
                root_sum = "涵盖2项抗阻训练剂量频率荟萃与5项小样本试验：每周组数增加时肌肉与力量均增长但力量收益更早趋平，总量配平下每周练2次比1次增肌幅度更高（0.49对0.30），80%1RM增肌与增力均优于20%1RM"
            elif set(basis_pids) == {"APO_6E65A6D96F", "APO_061D159ADF", "APO_91A992F80A", "APO_9CB3FA7D91"}:
                root_sum = "汇总3篇荟萃分析（22项、15项、24项试验）与1项157人合并分析：间歇冷水浸泡核心温比连续泡多降0.25°C，外部预冷比内部预冷提升耐力更明显，冷刺激后15分钟内心率变异性升高、心率略降"
            elif set(basis_pids) == {"APO_844FC2F945", "APO_7E825AD46E"}:
                root_sum = "1篇纳入8项原始研究的系统评价与1项74名日本办公族随机对照均以照常坐姿办公为对照：升降桌使上班坐时一周少143分钟、三个月少113分钟，全天总坐时少78分钟，颈肩疼痛减轻，自评绩效仅在四周内见好"
            elif set(basis_pids) == {"APO_757A295313", "APO_9509F4A887"}:
                root_sum = "1篇纳入27项研究的系统评价显示足球热身做动态拉伸或激活后增强使跳跃冲刺涨3.46%和4.21%，静态拉伸反降；60名活跃男性随机对照中深蹲后滚泡沫轴30分钟血乳酸低于纯休息，48至72小时酸痛更低"
            elif set(basis_pids) == {"APO_4AEF8BA962", "APO_C212869E50"}:
                root_sum = "14641名中老年男性医生随访约11年随机对照显示，每日复合维生素与安慰剂的心血管事件发生率基本持平；美国预防服务工作组系统评价84项研究显示，β胡萝卜素危害大于获益，维生素E无净获益"
            elif set(basis_pids) == {"APO_34872D6192", "APO_325CD1C7B3"}:
                root_sum = "23项研究共1036名成人荟萃显示走路比坐着明显提升发散创意而收敛思维无变化；另一项系统评价显示运动后发散思维的灵活性与原创性涨幅较大，流畅性与收敛思维基本不变"
            elif set(basis_pids) == {"APO_595C2FC209", "APO_E9888D8A2B"}:
                root_sum = "两篇学龄儿童荟萃分析（均纳入5项临床试验，其一汇总3014名6至12岁儿童随访9至36个月）显示，增加户外活动组新发近视风险降24%至34%，等效球镜退化减慢0.17D，眼轴每年少长0.03毫米"
            elif set(basis_pids) == {"APO_D440C72B2B", "APO_8804D1EB98", "APO_4F9EDDE6B4"}:
                root_sum = "三篇荟萃分析（分别纳入13项、7项随机试验及11项随机与队列研究）对比吃与不吃早餐，实测不吃早餐体重略低0.44至0.66公斤，但低密度脂蛋白胆固醇升高约9至10，体重与血脂方向相反"
            elif set(basis_pids) == {"APO_0D48B02A42", "APO_14CE2E2A8A", "APO_97E4E12B49"}:
                root_sum = "23项随机试验荟萃（13315名儿童青少年）及两项一年期随机对照（240人与144人）显示，近视控制镜片比普通单光镜片眼轴少长0.15至0.17毫米，度数少涨0.21至0.50D"
            elif all_pids_ordered == ["APO_AD441C8986"]:
                root_sum = "汇总37项随机试验（41篇报告），用Fitbit追踪并设定活动目标的干预组比常规对照组每天多走950步、中高强度活动多6分钟、体重多降1.48公斤，久坐时间两组无显著差异"
            elif all_pids_ordered == ["APO_1265D00569"]:
                title = "交通噪音50分贝时注意与心算优于70分贝 语音干扰心算与回忆"
                root_sum = "三项独立实验（实验1 Stroop注意任务24人、实验2多步心算18人、实验3序列回忆18人）测试50、60、70分贝交通噪音与60分贝背景语音：实验1至2在50分贝交通噪音下表现优于70分贝，60分贝背景语音干扰涉及存储功能的实验2至3"
            elif all_pids_ordered == ["APO_0158DE24DB"]:
                title = "20-20-20提醒让眼干疲劳降且调节灵敏度升，泪膜与其余视觉没变"
                root_sum = "29名有症状电脑使用者装摄像头提醒软件按20-20-20规则休息两周，干眼和视疲劳问卷评分下降、调节灵敏度上升，但泪膜破裂时间、睑板腺等客观眼表体征及其余双眼视觉参数无变化，停用一周后症状改善消失"
            elif set(all_pids_ordered) == {"APO_F653EA370C", "APO_E473038C00", "APO_FB5D9D652F"}:
                title = "糖水漱口不咽下 一小时计时快1.8分钟而力竭测试费力感下降"
                root_sum = "三组小样本交叉试验共31人测试糖水漱口不咽下：1小时计时赛快约1.8分钟但心率与费力感无差别；恒定功率力竭骑行延长坚持时间且费力感下降；斋月湿热10公里计时糖水或安慰剂漱口均快约4分钟，仅糖水组终点费力感更低"
            elif set(all_pids_ordered) == {"APO_4AAD9796A2", "APO_430956375D", "APO_69EEF4E2C4"}:
                title = "同样练力量，全力快速推起与长组间歇增力增肌幅度更大"
            elif all_pids_ordered == ["APO_757A295313"]:
                title = "足球热身做动态拉伸或激活后增强，跳跃冲刺涨3.46%和4.21%"
            elif all_pids_ordered == ["APO_1555911AD2"]:
                root_sum = "两项四周交叉实验（实验1三盘同上42名女性，实验2分三道上菜49名女性）轮换每份450克或600克与菜色多少：大份量在两项实验中分别多吃57克与51克，多菜色在同上时多吃15克、分道上菜时多吃30克"
            elif set(all_pids_ordered) == {"APO_C9AA740584", "APO_3447A8E85F"}:
                title = "包月健身多花六百美元且四国新闻订阅退订重重设障"
            elif set(all_pids_ordered) == {"APO_68D87FEE0C", "APO_ABBA984820"}:
                title = "自然与公园散步对比城市街道，记忆跨度心率变异性与情绪均更优"
            elif set(all_pids_ordered) == {"APO_13EBB9FFBC", "APO_E4BE92610A"}:
                title = "穿极简鞋跑走或练足底肌均增厚足内肌但跑者见骨髓水肿"
            elif set(all_pids_ordered) == {"APO_A2BC448D3C", "APO_B50F4CCE71"}:
                title = "连续久坐超1小时收缩压升3.2mmHg，中途起身走动反降血压"

            # Cohesive multi-paper umbrella headlines (applied independently after single-tree overrides)
            if tid_base == "TREE_2450EC3DCD":
                title = "餐前喝甜饮比白水多吃7.8%，低脂餐前喝水12周多减重2公斤"
            elif tid_base == "TREE_8A880CC030":
                title = "运动后冷水浸泡缓解酸痛回稳握力但长期增肌增力低于主动恢复"
            elif tid_base == "TREE_1ABD8E0DFB":
                title = "成人与中老年练HIIT提升心肺适能并降压，长间歇大剂量差距更大"
            elif "APO_B43BE49A3A" in all_pids_ordered and len(all_pids_ordered) >= 2:
                title = "六项荟萃分析显示等长握力与静蹲降压幅度大于有氧抗阻及间歇"
            elif "APO_46C0352989" in all_pids_ordered and len(all_pids_ordered) >= 2:
                title = "抗阻训练负荷组数频率与周期化对力量及肌肉增长的影响"
            elif "APO_061D159ADF" in all_pids_ordered and len(all_pids_ordered) >= 2:
                title = "高温运动前外部、内部及混合预冷方案对耐力表现的对照实测"
            elif "APO_E318482639" in all_pids_ordered and len(all_pids_ordered) >= 2:
                title = "提取练习与自测回忆对学生长期记忆保持的对照实测"
            elif "APO_0BDBDE1D4B" in all_pids_ordered and len(all_pids_ordered) >= 2:
                title = "补肌酸对反复冲刺功率与最大摄氧量耐力指标的对照实测"
            elif "APO_36F5528077" in all_pids_ordered and len(all_pids_ordered) >= 2:
                title = "每日补充苹果醋或醋酸对血糖血脂与体重指标的对照实测"
            elif "APO_641F26BE52" in all_pids_ordered and len(all_pids_ordered) >= 3:
                title = "急性补充咖啡因对高强度耐力、冲刺力量与球类表现的影响"
            elif "APO_821920B6CF" in all_pids_ordered and len(all_pids_ordered) >= 3:
                title = "运动前嚼咖啡因口香糖对球类、摔跤与力量爆发表现的对照实测"
            elif "APO_F1986D548C" in all_pids_ordered and len(all_pids_ordered) >= 2:
                title = "跳跃训练与测试中外部注意焦点对跳远纵跳及落地动作的影响"
            elif "APO_BDE3D18CD2" in all_pids_ordered and len(all_pids_ordered) >= 2:
                title = "旁观者心肺复苏、仅按压与公共除颤对心脏骤停存活率的影响"
            elif "APO_1FDFB429DF" in all_pids_ordered and len(all_pids_ordered) >= 2:
                title = "高强度间歇与中等强度持续有氧对成人及冠心病康复心肺体脂的对比"
            elif "APO_239C9F0FA5" in all_pids_ordered and len(all_pids_ordered) >= 2:
                title = "慢呼吸练习对压力焦虑、困倦及静息血压的随机对照实测"
            elif "APO_1E5A4160AD" in all_pids_ordered and len(all_pids_ordered) >= 2:
                title = "太极瑜伽普拉提与疼痛神经教育缓解慢性腰痛的随机对照证据"
            elif "APO_BD57B390FE" in all_pids_ordered and len(all_pids_ordered) >= 2:
                title = "日常1克鱼油与高纯度EPA制剂对心血管事件风险的对照实测"
            elif "APO_61AFFC0E6B" in all_pids_ordered and len(all_pids_ordered) >= 2:
                title = "补充β-丙氨酸对年轻训练者与中老年人力竭耐力表现的影响"
            elif "APO_4F50B6A80E" in all_pids_ordered and len(all_pids_ordered) >= 2:
                title = "职场与大学生正念训练减轻心理压力并小幅改善睡眠评分"
            elif set(all_pids_ordered) == {"APO_064B7EAE91", "APO_93F1809898"}:
                title = "餐前或随餐补充车前子壳粉降低超重者体重腰围与高血脂者坏胆固醇"
            elif "APO_050EFDA6D8" in all_pids_ordered and len(all_pids_ordered) >= 3:
                title = "牙缝刷、冲牙器与牙线对牙龈出血及菌斑清除的对照实测"
            elif "APO_4EED6AEC42" in all_pids_ordered and len(all_pids_ordered) >= 3:
                title = "口服补液盐、牛奶及电解质片与白水对4小时留水量的对照实测"
            elif "APO_090697359F" in all_pids_ordered and len(all_pids_ordered) >= 3:
                title = "久坐中定期起身走动、深蹲或轻抗阻对餐后血糖胰岛素的影响"
            elif "APO_40C0AE2BCD" in all_pids_ordered and len(all_pids_ordered) >= 2:
                title = "等长握力训练对血压偏高或高血压成人诊室与家庭血压的实测"
            elif "APO_39220ABC21" in all_pids_ordered and len(all_pids_ordered) >= 3:
                title = "吸气肌抗阻训练对成人静息血压与血管阻力的对照实测"
            elif "APO_7CF2EA8728" in all_pids_ordered and len(all_pids_ordered) >= 3:
                title = "无糖甜味剂替换含糖或白水对热量摄入、体重及糖脂指标的对照"
            if not has_consensus:
                # Strip LLM pipeline meta-talk ('本簇/该簇/不设共识主干/无主干实证资格') from user-facing exploreSummary
                es_clean = re.sub(
                    r"^(?:本簇|该簇)[^。；]*?(?:不设共识主干|不能作为[^。；]*?主干|无主干实证[^。；]*)[。；，,\s]*",
                    "",
                    root_sum,
                )
                es_clean = re.sub(
                    r"^(?:[两三四五六七八\d]+(?:篇|项)[^。；]{0,24}?(?:均属前沿探索|均无[^。；]*?主干[^。；]*|均含商业资助)[^。；]*)[。；，,\s]*",
                    "",
                    es_clean,
                )
                es_clean = re.sub(
                    r"[，,；;]\s*(?:但样本(?:量)?(?:小|有限)且)?(?:无主干实证[^。；]*|无符合主干标准[^。；]*|故不设共识主干[^。；]*)$",
                    "",
                    es_clean,
                )
                es_clean = re.sub(r"^其(?=汇总|在|针对)", "", es_clean).strip()
                if (
                    len(es_clean) < 28
                    or re.search(r"本簇|该簇|不设共识主干|核心数字见下方分支|仅按条件分支呈现|暂无法形成统一主干结论", es_clean)
                ):
                    raw_brs = rt.get("branches") or []
                    b_snips = [sanitize_cn_line(b.get("label") or "", 32) for b in raw_brs[:3] if b.get("label")]
                    if b_snips:
                        es_clean = sanitize_cn_line(f"涵盖{len(all_pids_ordered)}篇探索对照研究：{'；'.join(b_snips)}", 165)
                    else:
                        es_clean = sanitize_cn_line(f"{lead_paper.get('methodText','')}；{lead_paper.get('resultText','')}", 165)
                root_sum = sanitize_cn_line(es_clean, 165)
            if all_pids_ordered == ["APO_10C739F96F"]:
                title = "刷牙加牙缝刷一月牙龈出血少于加牙线（原综述已撤下归档）"
                root_sum = "早期综述对比刷牙外加牙缝刷、单刷牙与加牙线：一个月随访加牙缝刷牙龈炎与菌斑低于单刷牙和加牙线，三个月数据不足未见差异；该早期综述版本后因待更新已撤下归档"
            elif all_pids_ordered == ["APO_2A0E624308"]:
                title = "小睡时二氧化碳偏高入睡快3.4分钟 主观困倦升至4.7分"
                root_sum = "11名健康年轻男性交叉测试小睡环境二氧化碳暴露：暴露组入睡潜伏期比对照组缩短3.4分钟，主观困倦评分从对照组2.7显著升至4.7，醒后认知做题无显著差异"
            elif all_pids_ordered == ["APO_F773C1E510"]:
                title = "每日补两千单位维生素D约五年三个月，骨折风险与安慰剂持平"
            elif all_pids_ordered == ["APO_96E306BFA7"]:
                title = "纯拉伸练四周以上动态力量小涨等长力量无变化"
            elif all_pids_ordered == ["APO_327FCC3CD4"]:
                title = "工位两段15至20分钟混合练 半年收缩压降8%体脂掉7.6%"
            if "APO_50BA375105" in all_pids_ordered and "能少吃多少能量" in title:
                title = "硬质少加工餐与放慢进食速度让单餐少吃约300千卡"
            if "APO_47B9CF4174" in root_ref_pids and "汇总6篇荟萃与1项随机对照" in root_sum:
                root_sum = root_sum.replace("汇总6篇荟萃与1项随机对照", "汇总5篇荟萃与1项随机对照")
            if "APO_288B6C5C5A" in all_pids_ordered and "跳投" in title:
                title = title.replace("跳投", "纵跳")
            if "APO_8497CB191F" in root_ref_pids and "小约三成" in root_sum:
                root_sum = root_sum.replace("涨幅反小约三成", "涨幅显著小于安慰剂组").replace("小约三成", "显著小于安慰剂组")
            if "APO_51F89378CA" in root_ref_pids and ("慢0.3秒" in root_sum or "多0.3秒" in root_sum):
                root_sum = root_sum.replace("而起立行走慢0.3秒", "且起立行走用时缩短0.30秒").replace("起立行走慢0.3秒", "起立行走用时缩短0.30秒").replace("耗时反而多0.3秒", "用时缩短0.30秒")
            if any(is_multi_study_review_paper(papers[pid]) for pid in root_ref_pids if pid in papers):
                title = sanitize_cn_line(clean_meta_tongbi(title), 44)
                root_sum = sanitize_cn_line(clean_meta_tongbi(root_sum), 165)
            cost_lbl = sanitize_cn_line(rt.get("costLabel") or "常规日常干预条件", 22)
            if all_pids_ordered == ["APO_1790C45FCD"]:
                cost_lbl = "事后相关性分析 · 非日常干预"
            elif all_pids_ordered == ["APO_CA0BCB530A"]:
                cost_lbl = "降温背心或冰饮 · 运动前与中"
            elif all_pids_ordered == ["APO_1D3BB7E097"]:
                cost_lbl = "需购置无防腐剂人工泪液"
            elif all_pids_ordered == ["APO_1265D00569"]:
                cost_lbl = "环境噪音对照实验 · 非日常干预"
            elif all_pids_ordered == ["APO_0158DE24DB"]:
                cost_lbl = "电脑提醒软件 · 每20分钟休20秒"
            elif set(basis_pids) == {"APO_6E65A6D96F", "APO_061D159ADF", "APO_91A992F80A", "APO_9CB3FA7D91"}:
                cost_lbl = "冷水浸泡或预冷 · 每次10-20分钟"

            norm_branches: list[dict[str, Any]] = []
            raw_br_list = rt.get("branches") or []
            for b in raw_br_list:
                ax = b.get("axis") if b.get("axis") in ALLOWED_AXES else "comparator"
                bpids = [pid for pid in (b.get("paperIds") or []) if pid in papers and pid not in globally_seen_pids]
                if not bpids:
                    if len(raw_br_list) > 1:
                        continue
                    bpids = [lead_pid]
                b_i = len(norm_branches)
                b_lead = papers[bpids[0]]
                b_tier = "主干级" if any(papers[x].get("tier") == "主干实证" for x in bpids) else "探索级"
                b_comm = any((papers[x].get("funding") or {}).get("status", "").startswith("commercial") for x in bpids)
                b_label = sanitize_cn_line(b.get("label") or b_lead.get("headline", ""), 48)
                b_detail = sanitize_cn_line(
                    b.get("detail")
                    or f"{sanitize_cn_line(b_lead.get('methodText',''), 64)}；{sanitize_cn_line(b_lead.get('resultText',''), 92)}",
                    165,
                )
                if bpids == ["APO_E160492254"] and "四项炎症指标全降两成以上" in b_label:
                    b_label = "每半小时走3分钟 三项血管炎症指标降两至四成"
                    b_detail = "32名1型糖尿病成人餐后每30分钟起身自选速度走3分钟，7小时后TNF-α降22%、PAI-1降42%、纤维蛋白原降44%，IL-1β降9%无显著变化"
                elif bpids == ["APO_E160492254"] and ax == "population":
                    b_label = "1型糖尿病成人 餐后插走3分钟改善三项炎症且胰岛素抵抗者更明显"
                    b_detail = "32名1型糖尿病成人交叉完成餐后每30分钟走3分钟测试，饮食胰岛素固定，三项血管炎症指标下降且合并胰岛素抵抗者效应更明显"
                elif bpids == ["APO_5903059A98"] and "半小时" in b_label:
                    b_label = "每20分钟慢走或快走2分钟 餐后血糖与胰岛素均低于连坐5小时"
                    b_detail = "19名超重或肥胖中老年交叉坐满5小时，每20分钟慢走2分钟餐后血糖增量面积从6.9降到5.2，快走2分钟降到4.9，胰岛素从828.6降到633.6和637.6"
                elif bpids == ["APO_4EC8AF65E5"] and "40分钟" in b_label:
                    b_label = "空手道运动员午睡30分钟 警觉认知与缺觉后专项表现提升"
                elif bpids == ["APO_076452E81F"]:
                    b_detail = "汇总7项急性交叉试验（受试者多数为超重或肥胖成人），久坐中插短走大幅降餐后血糖和胰岛素，插短站仅中等降血糖，两者对收缩压均无影响，短走比短站额外多降血糖和胰岛素"
                elif bpids == ["APO_8497CB191F"]:
                    b_label = "常规成人补肌酸最大摄氧量涨幅反小于安慰剂组"
                    b_detail = "19项随机试验共424人平均30岁、82%男性，同样运动干预下两组最大摄氧量都涨，但肌酸组涨幅显著小于安慰剂组（标准化差值负0.32），补充后也小幅低于安慰剂组"
                elif bpids == ["APO_63F8CAA06B"] and "少吃7.8%" in b_label:
                    b_label = "餐前喝甜饮料比白水当餐多吃7.8% 牛奶果汁多吃14.9%"
                elif bpids == ["APO_341AA794DD"] and "11.8%" in b_detail:
                    b_detail = b_detail.replace("缩小11.8%", "显著缩小（净降11.8）").replace("11.8%", "11.8单位")
                elif bpids == ["APO_65BB73D284"] and "大三分" in b_label:
                    b_label = "发力时想外部目标急性力量小幅提升，长期全身无差仅下肢多涨"
                elif bpids == ["APO_E8855C660B"] and "减半" in b_label:
                    b_label = "一条胳膊固定时练对侧 固定侧力量流失中等减缓但肌肉量难保"
                elif bpids == ["APO_43DBD0ED21"] and "六成" in b_label:
                    b_label = "每周练两次比练一次增肌标准化幅度更高（0.49对0.30）"
                    b_detail = "汇总10项试验把每周训练总量配平后直接对比同一肌群每周练一次与练两次以上的增肌效果，高频组增肌标准化幅度0.49高于低频组0.30"
                elif bpids == ["APO_CA0BCB530A"] and "2.5倍" in b_label:
                    b_label = "固定负荷运动预冷改善幅度高于自选节奏（0.74对0.29）"
                    b_detail = "59项交叉试验汇总，高温下做预冷或运动中降温，预冷在固定负荷中标准化改善幅度0.74，高于自选节奏的0.29"
                elif bpids == ["APO_8EE17EEB79"]:
                    b_label = b_label.replace("风险约翻倍", "比值比达2.11").replace("仅高三成", "比值比1.30").replace("才高约五成", "比值比1.50")
                    b_detail = b_detail.replace("颈痛发生率约高一倍", "颈痛关联比值比达2.11").replace("风险只高约三成，明显低于手机使用的约一倍增幅", "关联比值比1.30，低于手机使用的2.11").replace("风险高约五成", "关联比值比1.50")
                elif bpids == ["APO_51F89378CA"]:
                    b_label = b_label.replace("肌肉量略增但起立行走反而稍慢", "肌肉量增0.33公斤且起立行走快0.30秒").replace("反而稍慢", "快0.30秒")
                    b_detail = b_detail.replace("起立行走耗时反而多0.3秒", "起立行走用时缩短0.30秒").replace("而整体起立行走时间反而慢0.3秒，显示补充时长不同结局方向可能分化", "整体起立行走用时也缩短0.30秒，提示较长补充周期对移动表现更有益")
                elif bpids == ["APO_F57A1AF1DF"]:
                    if "白内障" in b_label or b_i == 1:
                        b_label = "短睡者白内障关联比值比1.20"
                        b_detail = "短睡组与正常睡眠者对照，白内障合并比值比1.20，基于21篇观察性研究汇总"
                    elif "近视" in b_label or b_i == 2:
                        b_label = "每晚超10小时者近视关联比值比1.02"
                        b_detail = "每晚睡眠超过10小时者与正常睡眠者对照，近视合并比值比1.02，关联幅度极小"
                    else:
                        b_label = "长睡者糖尿病视网膜病变关联比值比1.84"
                        b_detail = "长睡组与正常睡眠者对照，糖尿病视网膜病变合并比值比1.84（全天含午睡总长睡比值比1.74），基于21篇观察性研究汇总"
                elif bpids == ["APO_A32A3B7BBD"]:
                    b_label = b_label.replace("风险为1.44倍", "比值比1.44").replace("风险为1.37倍", "比值比1.37").replace("叠加风险达2.01倍", "叠加比值比达2.01")
                    b_detail = b_detail.replace("odds为", "比值比为").replace("odds", "比值比")
                elif bpids == ["APO_C0B118A0CE"]:
                    b_label = b_label.replace("反而低21%", "比值比0.79")
                    b_detail = b_detail.replace("风险低21%", "高血压关联比值比0.79（单项观察研究）")
                elif bpids == ["APO_DFB2E12D45"]:
                    b_label = b_label.replace("糖尿病风险1.46倍", "糖尿病比值比1.46")
                    b_detail = b_detail.replace("糖尿病风险是不午睡者的1.46倍，白天过度困倦者达2.00倍", "糖尿病关联比值比1.46，白天过度困倦比值比2.00")
                elif bpids == ["APO_83F23C6DCA"]:
                    if "头部" in b_label:
                        b_label = "戴头盔对比不戴头盔，头伤比值比0.40脑伤0.42"
                        b_detail = "汇总多国已发表个体对照数据，戴头盔者对比不戴者头部受伤汇总比值比0.40，脑伤0.42，面部伤0.53，致命伤0.27"
                    else:
                        b_label = "三项颈部伤研究比值比1.36，未必适用现代轻头盔"
                        b_detail = "三项颈部伤研究汇总比值比为1.36，但该结果基于早期较重头盔，可能不适用于更轻的现代头盔"
                elif bpids == ["APO_FFC9191ED6"]:
                    b_detail = b_detail.replace("整体戒烟几率仍约高七成", "整体戒烟比值比1.70（平均戒烟率10.7%对4.9%）")
                elif bpids == ["APO_B456E72509"]:
                    b_detail = b_detail.replace("脂肪肝 odds ", "脂肪肝比值比")
                elif bpids == ["APO_C5559E2C04"]:
                    if b_i == 0:
                        b_detail = "该综述共纳12项医用或外科口罩对比不戴口罩试验（社区10项）：流感样或新冠样疾病风险比0.95（9项共276917人），实验室确诊流感或新冠风险比1.01（6项共13919人），均无实质差异"
                    elif b_i == 1:
                        b_label = "N95或P2对比医用口罩实验室确诊流感无显著差异"
                        b_detail = "直接对比N95或P2与医用口罩（4项医疗机构、1项家庭）：实验室确诊流感风险比1.10（5项共8407人，无实质差异），流感样疾病风险比0.82（5项8407人，低确定性）"
                    elif b_i == 2:
                        b_detail = "19项手卫生对比对照试验：急性呼吸道感染相对减少14%（9项共52105人），但流感样疾病（11项34503人）和实验室确诊流感（8项8332人）均未见显著差异"
                elif bpids == ["APO_32667A54F4"]:
                    if b_i == 0:
                        b_detail = "团体锻炼使跌倒率降29%（16项3622人）、跌倒风险降15%（22项5333人）；居家锻炼使跌倒率降32%（7项951人）、跌倒风险降22%（6项714人）"
                    elif b_i == 1:
                        b_detail = "维生素D补充对比对照整体跌倒率持平（7项9324人，比率比1.00），跌倒风险无显著差异（13项26747人，风险比0.96），但治疗前维生素D水平较低者可能获益"
                    elif b_i == 2:
                        b_detail = "居家安全评估与改造使跌倒率降19%（6项4208人）、跌倒风险降12%（7项4051人）；多因素评估降跌倒率24%（19项9503人）但跌倒风险未显著下降（34项13617人）"
                elif bpids == ["APO_F1C43C76FB"] and b_i == 0:
                    b_detail = "14项有结局数据共182880人随机对照：总死亡风险比0.99（9项155899人），心血管死亡1.03（8项152435人），癌症死亡1.01（8项139290人），1项试验新诊断增20%，住院残疾担忧无改善"
                elif bpids == ["APO_7F219BFE59"]:
                    if b_i == 0:
                        b_detail = "运动组每千人年跌倒少195次（59项12981人）、跌倒人数少72人（63项13518人），需就医跌倒低39%（5项1019人），需住院跌倒无显著差异（2项1705人）"
                    elif b_i == 2:
                        b_detail = "运动对照不运动共81项19684人：跌倒率降23%（59项12981人），跌倒相关骨折风险相对低27%（10项4047人，低确定性），需就医跌倒风险低39%（5项1019人）"
                elif bpids == ["APO_1D789C673E"]:
                    b_label = b_label.replace("射击三姿势", "三种投壶")
                elif bpids == ["APO_288B6C5C5A"]:
                    b_label = b_label.replace("跳投", "纵跳")
                    b_detail = b_detail.replace("跳投", "纵跳")
                elif bpids == ["APO_1790C45FCD"]:
                    if b_i == 0:
                        b_label = "事后相关分析下闪烁融合频率与疲劳自评不相关"
                        b_detail = "利用既有双盲试验中120名电脑视疲劳者的数据做事后相关分析，2小时费眼任务前后疲劳总分涨92分而闪烁融合频率仅降0.7赫兹，相关系数负0.13"
                elif bpids == ["APO_E6AA06B031"] and "11.35…" in b_label:
                    b_label = "肌酸配力量训练男性上肢多增4.43公斤下肢多增11.35公斤"
                elif bpids == ["APO_6E65A6D96F"] and "越低越好" in b_label:
                    b_label = "间歇式浸泡比连续式多降0.25度且水温每低1度多降0.03度"
                elif bpids == ["APO_56F02B0CF0"] and "15篇系统综述" in b_detail:
                    b_detail = b_detail.replace("15篇系统综述汇总", "纳入15项研究的系统评价汇总")
                elif bpids == ["APO_C5BCAD074A"] and "31篇荟萃分析" in b_detail:
                    b_detail = b_detail.replace("同一项31篇荟萃分析中", "同一项纳入31篇研究的荟萃分析中")
                elif bpids == ["APO_26E22A5408"]:
                    b_detail = "950名屏幕终端用户随机双盲分为鱼油组（470人）与橄榄油安慰剂组（480人），每日两次每次4粒（日总8粒）连吃6个月，鱼油组omega-3指数升高、干眼症状改善、泪膜渗透压下降、Schirmer与泪膜破裂时间及杯状细胞密度均上升，安慰剂组变化均不显著"
                elif bpids == ["APO_1265D00569"]:
                    if b_i == 0:
                        b_label = "Stroop注意与多步心算在50分贝交通噪音下均优于70分贝"
                        b_detail = "实验1（Stroop注意任务24人）与实验2（多步心算18人）对比50、60、70分贝交通噪音，两项涉及注意功能的任务在50分贝中等交通噪音下表现均显著优于70分贝高噪音，70分贝交通噪音在Stroop任务中最令人烦躁"
                    elif b_i == 1:
                        b_label = "60分贝背景语音干扰涉及记忆存储的心算与序列回忆"
                        b_detail = "实验2（多步心算18人）与实验3（序列词表回忆18人）均涉及存储功能，60分贝无关背景语音对这两项任务造成干扰且最令人烦躁，而纯注意类的实验1未受背景语音干扰"
                    else:
                        b_label = "三项独立实验分别纳入24人、18人与18人测试三类认知任务"
                        b_detail = "实验1（Stroop注意任务24人）、实验2（多步心算18人）与实验3（序列词表回忆18人）为三组独立受试样本，各自独立测试对应任务"
                elif bpids == ["APO_A7BD51E5BD"] and "500毫克" in b_detail:
                    b_label = "超重成人每日两次每次1000毫克28天体重多降1.9公斤"
                    b_detail = "30名45岁以上超重或肥胖成人按2比1随机，每日两次每次服2片500毫克（每次1000毫克、日总2000毫克）NAD前体或安慰剂连吃28天，NAD前体组体重多降1.9公斤，舒张压多降7.01毫米汞柱，总胆固醇多降26.89毫克每分升"
                elif bpids == ["APO_1555911AD2"]:
                    b_detail = "两项四周交叉实验（实验1三盘同上42名女性，实验2分三道上菜49名女性）轮换每份450克或600克与菜色多少：大份量在两项实验中分别多吃57克与51克，多菜色在同上时多吃15克、分道上菜时多吃30克"
                elif bpids == ["APO_C8541742E7"]:
                    b_label = b_label.replace("同一批人", "四项实验受试者")
                    b_detail = b_detail.replace("同一批人", "受试者")
                elif bpids == ["APO_BD1D473374"] and "平地与下坡能耗越低膝伸肌力越大" in b_detail:
                    b_detail = b_detail.replace("平地与下坡能耗越低膝伸肌力越大", "平地与除负20%外的下坡能耗越低膝伸肌力越大")
                elif bpids == ["APO_0158DE24DB"] and b_i == 1:
                    b_label = "主观症状降且调节灵敏度升，泪膜与其余视觉参数无变化"
                    b_detail = "29人前后测中，干眼和视疲劳问卷评分下降且双眼视觉中的调节灵敏度上升，但泪膜破裂时间、睑板腺等客观眼表体征及其余双眼视觉参数均无变化"
                if any(is_multi_study_review_paper(papers[x]) for x in bpids if x in papers):
                    b_label = sanitize_cn_line(clean_meta_tongbi(b_label), 48)
                    b_detail = sanitize_cn_line(clean_meta_tongbi(b_detail), 165)
                if len(bpids) == 1:
                    mt_clean = (b_lead.get("methodText") or "").strip().rstrip("。.")
                    rt_clean = (b_lead.get("resultText") or "").strip()
                    det_clean = b_detail.strip().rstrip("。.…")
                    if rt_clean and mt_clean and (det_clean == mt_clean or (len(det_clean) >= 20 and det_clean in mt_clean and rt_clean[:8] not in b_detail)):
                        b_detail = sanitize_cn_line(
                            f"{sanitize_cn_line(mt_clean, 64)}；{sanitize_cn_line(rt_clean, 92)}",
                            165,
                        )
                b_axis_tag = sanitize_cn_line(b.get("axisTag") or AXIS_CN_DEFAULT[ax], 8)
                b_meta = compute_node_action_meta(
                    bpids,
                    papers,
                    node_text=f"{b_label} {b_detail}",
                    is_root=False,
                    cost_label_hint=cost_lbl if len(all_pids_ordered) == 1 else "",
                    branch_label=b_label,
                    axis_tag=b_axis_tag,
                )
                norm_branches.append(
                    {
                        "branchId": f"{tid_base}_B{b_i + 1}",
                        "axis": ax,
                        "axisTag": b_axis_tag,
                        "branchTier": b_tier,
                        "commercialDisclosed": b_comm,
                        "designBadge": b_lead.get("designBadge", "实证研究"),
                        "label": b_label,
                        "detail": b_detail,
                        "paperIds": bpids,
                        "actionMeta": b_meta,
                    }
                )
            if not norm_branches:
                fb_brs = build_deterministic_fallback_tree({"clusterKey": cl["clusterKey"], "hintTag": cl["hintTag"], "papers": [papers[pid] for pid in all_pids_ordered]})[0]["branches"]
                for b_i, b in enumerate(fb_brs):
                    bpids = b["paperIds"]
                    b_lead = papers[bpids[0]]
                    b_label = sanitize_cn_line(b.get("label") or b_lead.get("headline", ""), 48)
                    b_detail = sanitize_cn_line(b.get("detail") or "", 165)
                    b_axis_tag = b["axisTag"]
                    norm_branches.append(
                        {
                            "branchId": f"{tid_base}_B{b_i + 1}",
                            "axis": b["axis"],
                            "axisTag": b_axis_tag,
                            "branchTier": "主干级" if any(papers[x].get("tier") == "主干实证" for x in bpids) else "探索级",
                            "commercialDisclosed": any((papers[x].get("funding") or {}).get("status", "").startswith("commercial") for x in bpids),
                            "designBadge": b_lead.get("designBadge", "实证研究"),
                            "label": b_label,
                            "detail": b_detail,
                            "paperIds": bpids,
                            "actionMeta": compute_node_action_meta(
                                bpids,
                                papers,
                                node_text=f"{b_label} {b_detail}",
                                is_root=False,
                                branch_label=b_label,
                                axis_tag=b_axis_tag,
                            ),
                        }
                    )
            covered_in_nodes = set(basis_pids) | {x for nb in norm_branches for x in nb["paperIds"]}
            for orphan_pid in all_pids_ordered:
                if orphan_pid not in covered_in_nodes and orphan_pid in papers:
                    op = papers[orphan_pid]
                    o_idx = len(norm_branches)
                    o_lbl = sanitize_cn_line(op.get("headline", ""), 48)
                    o_det = sanitize_cn_line(
                        f"{sanitize_cn_line(op.get('methodText', ''), 64)}；{sanitize_cn_line(op.get('resultText', ''), 92)}",
                        165,
                    )
                    o_ax = "人群边界"
                    norm_branches.append(
                        {
                            "branchId": f"{tid_base}_B{o_idx + 1}",
                            "axis": "population",
                            "axisTag": o_ax,
                            "branchTier": "主干级" if op.get("tier") == "主干实证" else "探索级",
                            "commercialDisclosed": (op.get("funding") or {}).get("status", "").startswith("commercial"),
                            "designBadge": op.get("designBadge", "实证研究"),
                            "label": o_lbl,
                            "detail": o_det,
                            "paperIds": [orphan_pid],
                            "actionMeta": compute_node_action_meta(
                                [orphan_pid],
                                papers,
                                node_text=f"{o_lbl} {o_det}",
                                is_root=False,
                                branch_label=o_lbl,
                                axis_tag=o_ax,
                            ),
                        }
                    )
            globally_seen_pids.update(all_pids_ordered)

            root_meta = (
                compute_node_action_meta(
                    basis_pids,
                    papers,
                    node_text=root_sum,
                    is_root=True,
                    cost_label_hint=cost_lbl,
                )
                if has_consensus
                else None
            )
            strict_indep_root = bool(has_consensus and root_meta and root_meta["strictIndep"])

            # Align costLabel strictly with node-level zeroCost / quick5m so card badges never contradict ROI filters
            EXACT_TREE_COST_LABELS: dict[str, str] = {
                "TREE_EE86004E5D": "冷疗设备 · 每次3分钟",
                "TREE_87B4638ED1": "筋膜枪器材 · 双腿共8分钟",
                "TREE_121545FCC4": "公共急救响应 · 社区培训与按压",
                "TREE_D5F4991B3E": "减重班辅助 · 填表约5分钟",
                "TREE_1DC2B58D39": "热环境体能测试 · 赛前自评对比",
                "TREE_89CA4C1E60": "电脑提醒软件 · 每20分钟休20秒",
                "TREE_7BEDAE2275": "零花费 · 每次数分钟拉伸",
                "TREE_FDC2D98855": "日常咖啡因补充 · 赛前吞服或饮用",
                "TREE_2BB61000B7": "骑行台器材 · 每小时5次4秒",
                "TREE_3CD0BC91ED": "室内单车 · 久坐插骑15分钟",
                "TREE_24B123E508": "斜面拉伸板 · 每次拉伸5分钟",
                "TREE_C8DF51B64A": "自备登山杖 · 坡度负重步行",
                "TREE_77100FE757": "便携GPS设备 · 坡度误差测试",
                "TREE_BD5BCC1B85": "跑步着地方式 · 平地与下坡对比",
                "TREE_3A65E9549D": "屏幕载体对比 · 眨眼训练辅助",
                "TREE_FFC320453C": "专用供气装置 · 睡前吸入测试",
                "TREE_EAD185445B": "光照实验环境 · 每次照射20分钟",
                "TREE_2204D4D11C": "定时强光干预 · 睡眠觉醒测试",
                "TREE_B5292A7123": "环境光照暴露 · 日夜代谢对比",
                "TREE_EFD6FCFDB0": "局部热敷与神经阻断 · 每次20分钟",
                "TREE_8329A8BB47": "环境舱通风对照 · 二氧化碳与呼出气",
                "TREE_A750050366": "办公环境舱 · 温声与新风对照",
                "TREE_1621E02E87": "温湿环境舱 · 热舒适阈值测试",
                "TREE_DBD10AA570": "环境舱暴露 · 噪音与高温测试",
                "TREE_F8BEC815A8": "声场眼动实验 · 注视方向对照",
                "TREE_16FA5CA185": "听觉认知实验 · 背景声与训练对比",
                "TREE_E4AB13F387": "认知分组测试 · 焦虑与任务切换",
                "TREE_E0BC6A0617": "模拟器缝合训练 · 教学顺序对比",
                "TREE_4E7E170A75": "智能手机应用 · 每日练习四周",
                "TREE_390755FA7A": "姿势再教育课 · 配手机应用跟练",
                "TREE_005AC3BD61": "视频动作反馈 · 侧切步训练",
                "TREE_1B06924668": "居家镜像练习 · 每次练手数分钟",
                "TREE_3E3EDE4D2D": "测速抗阻训练 · 按速度损失停组",
                "TREE_EC7352CEFC": "健身房力量训练 · 速度与组间歇",
                "TREE_FE3E95F520": "地中海饮食结构 · 橄榄油或坚果",
                "TREE_0582F60F2F": "地中海膳食调整 · 持续6周",
                "TREE_C7CD6ABCB4": "富硒地中海饮食 · 持续24周",
                "TREE_9BEA166316": "膳食宏量结构调整 · 长期随访",
                "TREE_651F10307C": "餐前蛋白负荷 · 血糖胰岛素测试",
                "TREE_A5D2C2FBB6": "等热量高蛋白早餐 · 餐后代谢测试",
                "TREE_A69FFEBBFB": "运动饮品补液 · 按糖钠浓度选择",
                "TREE_495B7FB3B6": "运动补水对照 · 脱水阈值测试",
                "TREE_62E077048F": "模拟选餐实验 · 热量与运动标签",
                "TREE_8FF3EE6ECE": "模拟选购实验 · 包装标签对比",
                "TREE_8ADF0D6524": "模拟点餐实验 · 热量与运动标签",
                "TREE_747D3DB31D": "营养标签问卷 · 理解度与偏好对比",
                "TREE_DCE2D28FEC": "健康应用代码审计 · 非个人干预",
                "TREE_6A9B944CC4": "零花费 · 发力注意力方向调整",
                "TREE_393251221B": "持续购置蛋白或氨基酸补剂 · 配抗阻",
                "TREE_A56FA12BFC": "零花费 · 餐盘份量与上菜顺序",
                "TREE_6122FCA756": "健身房力量训练 · 推起速度与组间歇",
                "TREE_9CA8CD7806": "便携冷敷装置 · 组间与赛前手掌降温",
                "TREE_FDAA1F09C6": "零花费 · 每次约8-14分钟等长训练",
                "TREE_A09A3AABDE": "工位引导装置 · 班中主动短休变换",
                "TREE_4591E17220": "跑台与5公里坡度测试 · 多档对照",
            }
            if tid_base in EXACT_TREE_COST_LABELS:
                cost_lbl = EXACT_TREE_COST_LABELS[tid_base]
            tree_has_zero = bool(
                (root_meta and root_meta.get("zeroCost"))
                or any(nb["actionMeta"].get("zeroCost") for nb in norm_branches)
            )
            if not tree_has_zero:
                if "零花钱" in cost_lbl:
                    cost_lbl = cost_lbl.replace("零花钱", "小额开销")
                if re.search(r"零花费|零成本|零额外花费|免费", cost_lbl):
                    if all(papers[pid].get("costMoney") == "none" for pid in all_pids_ordered if pid in papers):
                        cost_lbl = "人群观察或问卷对照 · 非个人干预"
                    else:
                        cleaned_parts = [
                            seg.strip()
                            for seg in cost_lbl.split("·")
                            if seg.strip() and not re.search(r"零花费|零成本|零额外花费|免费", seg)
                        ]
                        cost_lbl = f"日常条件调整 · {cleaned_parts[0]}" if cleaned_parts else "日常条件对照测试"
            elif "零花钱" in cost_lbl:
                cost_lbl = cost_lbl.replace("零花钱", "零花费")
            tree_has_quick = bool(
                (root_meta and root_meta.get("quick5m"))
                or any(nb["actionMeta"].get("quick5m") for nb in norm_branches)
            )
            quick_cost_rx = re.compile(
                r"(?:(?:每次|单次|每轮|每餐前|每天)?[^·]*?(?:(?:[1-5](?:-[2-5])?|[一二两三四五数几]+)\s*分钟|(?:\d{1,3}|[一二两三四五六七八九十数几]+)\s*秒)|漱口|含漱)"
            )
            if not tree_has_quick and quick_cost_rx.search(cost_lbl):
                q_parts = [
                    seg.strip()
                    for seg in cost_lbl.split("·")
                    if seg.strip() and not quick_cost_rx.search(seg)
                ]
                cost_lbl = f"{q_parts[0]} · 常规剂量对照" if q_parts else "日常条件对照测试"
            cost_lbl = sanitize_cn_line(cost_lbl, 22)

            # Distinct sample groups across all papers in this tree
            sg_set = {papers[pid]["sampleGroupId"] for pid in all_pids_ordered if pid in papers}
            pop_cats = list(dict.fromkeys(papers[pid].get("popCategory", "常规成人") for pid in all_pids_ordered))
            tags = [t for t in (rt.get("tags") or []) if t in NEW_TAG_SET][:2]
            majority_thin_tags = [
                thin_tg
                for thin_tg in ("#感官护眼", "#居家安全")
                if sum(1 for pid in all_pids_ordered if thin_tg in (papers[pid].get("tags") or [])) * 2 >= len(all_pids_ordered)
            ]
            for thin_tg in majority_thin_tags:
                if thin_tg not in tags:
                    tags = [thin_tg] + tags[:1]
            if cl["hintTag"] in ("#感官护眼", "#居家安全", "#防病筛查", "#省钱避坑") and cl["hintTag"] not in tags:
                keep_second = "#感官护眼" if "#感官护眼" in tags else ("#居家安全" if "#居家安全" in tags else (tags[0] if tags else None))
                tags = [cl["hintTag"]] + ([keep_second] if keep_second and keep_second != cl["hintTag"] else [])
            if not tags:
                tags = list(lead_paper.get("tags") or ["#运动体能"])[:2]

            max_cited = max((int(papers[pid].get("citedCount") or 0) for pid in all_pids_ordered), default=0)

            root_obj = (
                {
                    "statement": root_sum,
                    "scope": f"{lead_paper.get('popCategory','常规成人')} · {lead_paper.get('designBadge','实证汇总')}",
                    "basisPaperIds": basis_pids,
                    "actionMeta": root_meta,
                }
                if has_consensus
                else None
            )

            tree_obj = {
                "schemaVersion": 1,
                "id": tid_base,
                "treeId": tid_base,
                "revision": 1,
                "lane": lane,
                "tier": lane,
                "questionKey": qkey_raw,
                "headline": title,
                "costLabel": cost_lbl,
                "exploreSummary": None if has_consensus else root_sum,
                "root": root_obj,
                "branches": norm_branches,
                "primaryPaperId": lead_pid,
                "allPaperIds": all_pids_ordered,
                "paperCount": len(all_pids_ordered),
                "sampleGroupCount": len(sg_set),
                "strictIndepRoot": strict_indep_root,
                "tags": tags,
                "popCategory": lead_paper.get("popCategory", "常规成人"),
                "popCategories": pop_cats,
                "designBadge": lead_paper.get("designBadge", "实证研究"),
                "citedCount": max_cited,
                "a": lead_paper.get("a", ["m_lift"]),
                "o": lead_paper.get("o", ["TSK"]),
                "k": qkey_raw[:46],
                "h": lead_paper.get("h", "P"),
            }
            final_trees.append(tree_obj)
            for pid in all_pids_ordered:
                paper_to_trees[pid].append(tid_base)

    # Compute Top-5 similarIds & cross-tree foils / conflicts across TreeCards
    tree_vecs = []
    for t in final_trees:
        vecs = [np.asarray(emb_map[pid], dtype=np.float32) for pid in t["allPaperIds"] if pid in emb_map]
        if vecs:
            mean_v = np.mean(vecs, axis=0)
            norm = float(np.linalg.norm(mean_v))
            tree_vecs.append(mean_v / norm if norm > 0 else mean_v)
        else:
            tree_vecs.append(np.zeros(768, dtype=np.float32))
    mat = np.asarray(tree_vecs, dtype=np.float32)
    sim_mat = mat @ mat.T
    for i, t in enumerate(final_trees):
        row = sim_mat[i].copy()
        row[i] = -2.0
        top5 = np.argsort(row)[::-1][:5]
        t["similarIds"] = [final_trees[j]["id"] for j in top5]

        # Project paper-level foils & conflicts onto cross-tree links (excluding self-tree!)
        cross_foils = []
        seen_ft = set()
        for pid in t["allPaperIds"]:
            for fl in papers[pid].get("foils") or []:
                target_trees = paper_to_trees.get(fl.get("withId", ""), [])
                for ttid in target_trees:
                    if ttid != t["id"] and ttid not in seen_ft:
                        seen_ft.add(ttid)
                        cross_foils.append({"withId": ttid, "rel": fl.get("rel", "边界对照"), "caption": fl.get("caption", "")})
        t["foils"] = cross_foils[:2]

        cross_conf = []
        seen_cf = set()
        for pid in t["allPaperIds"]:
            for cf in papers[pid].get("conflicts") or []:
                target_trees = paper_to_trees.get(cf.get("withId", ""), [])
                for ttid in target_trees:
                    key = (ttid, cf.get("axis", "conflict"))
                    if ttid != t["id"] and key not in seen_cf:
                        seen_cf.add(key)
                        cross_conf.append({"withId": ttid, "axis": cf.get("axis", "conflict"), "kind": cf.get("kind", "antagonism")})
        t["conflicts"] = cross_conf

    # Sort trees so multi-paper high-ROI consensus/debunk trees lead cleanly
    final_trees.sort(
        key=lambda t: (
            1 if t["lane"] == "主干实证" else 0,
            min(t["paperCount"], 5),
            1 if t["strictIndepRoot"] else 0,
            t["citedCount"],
        ),
        reverse=True,
    )

    # Slim redundant legacy graph arrays on individual papers (tree-level graph carries similarIds/conflicts/foils)
    slim_papers: dict[str, dict[str, Any]] = {}
    drop_paper_keys = {"similarIds", "conflicts", "foils", "comments", "protocol", "boundary", "mergedFromIds", "subject"}
    for pid, p in papers.items():
        slim_papers[pid] = {k: v for k, v in p.items() if k not in drop_paper_keys}

    bundle = {
        "schemaVersion": 21,
        "generatedAt": bc.now_iso(),
        "allowedTags": NEW_ALLOWED_TAGS,
        "trees": final_trees,
        "papers": slim_papers,
        "paperToTreeMap": {pid: tids[0] for pid, tids in paper_to_trees.items() if tids},
    }
    tmp_path = TREES_PACK_PATH.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(bundle, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp_path.replace(TREES_PACK_PATH)

    main_trees = sum(1 for t in final_trees if t["lane"] == "主干实证")
    front_trees = sum(1 for t in final_trees if t["lane"] == "前沿探索")
    covered_papers = len(paper_to_trees)
    zero_cost_trees = sum(
        1
        for t in final_trees
        if (t["root"] and t["root"]["actionMeta"]["zeroCost"])
        or any(b["actionMeta"]["zeroCost"] for b in t["branches"])
    )
    quick_trees = sum(
        1
        for t in final_trees
        if (t["root"] and t["root"]["actionMeta"]["quick5m"])
        or any(b["actionMeta"]["quick5m"] for b in t["branches"])
    )
    oneoff_trees = sum(
        1
        for t in final_trees
        if (t["root"] and t["root"]["actionMeta"].get("oneOff"))
        or any(b["actionMeta"].get("oneOff") for b in t["branches"])
    )
    debunk_trees = sum(
        1
        for t in final_trees
        if (t["root"] and t["root"]["actionMeta"]["nullDebunk"])
        or any(b["actionMeta"]["nullDebunk"] for b in t["branches"])
    )
    indep_trees = sum(1 for t in final_trees if t["strictIndepRoot"])

    print(
        f"[done] Generated {len(final_trees)} Evidence Trees (主干实证={main_trees}, 前沿探索={front_trees}) "
        f"covering {covered_papers}/{len(papers)} papers!\n"
        f"  Filter coverage: 零花钱={zero_cost_trees}, ≤5分钟={quick_trees}, 免毅力一次性={oneoff_trees}, 反面避坑={debunk_trees}, 独立经费主干={indep_trees}\n"
        f"  Output -> {TREES_PACK_PATH} ({TREES_PACK_PATH.stat().st_size / 1024 / 1024:.2f} MB)",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
