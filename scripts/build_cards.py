#!/usr/bin/env python3
"""Offline paper fetcher, DeepSeek card distiller, validator, and ledger manager.

Usage:
  python3 scripts/build_cards.py --check-env
  python3 scripts/build_cards.py --fetch-cache
  python3 scripts/build_cards.py --validate
  python3 scripts/build_cards.py --pilot
  python3 scripts/build_cards.py --full --target 320
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import html
import json
import os
import re
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT_DIR / ".env"
DATA_DIR = ROOT_DIR / "data"
RAW_CACHE_DIR = DATA_DIR / "raw_cache"
CANDIDATES_CACHE_PATH = RAW_CACHE_DIR / "candidates.json"
EMBEDDINGS_CACHE_PATH = RAW_CACHE_DIR / "embeddings_cache.json"
FOIL_CACHE_PATH = RAW_CACHE_DIR / "foil_pairs_cache.json"
LEDGER_PATH = DATA_DIR / "processed_ledger.json"
PUBLIC_DIR = ROOT_DIR / "public"
CARDS_PACK_PATH = PUBLIC_DIR / "cards_pack.json"
TREES_PACK_PATH = PUBLIC_DIR / "trees_pack.json"
GAP_RESOLUTIONS_PATH = PUBLIC_DIR / "gap_resolutions.json"
OLLAMA_EMBED_URL = "http://127.0.0.1:11434/api/embeddings"
OLLAMA_EMBED_MODEL = "nomic-embed-text:latest"

ALLOWED_TAGS = [
    "#睡眠恢复",
    "#力量抗阻",
    "#心肺耐力",
    "#饮食策略",
    "#补剂摄入",
    "#冷热暴露",
    "#认知专注",
    "#用眼体态",
]
ALLOWED_TAG_SET = set(ALLOWED_TAGS)
ALLOWED_TIERS = {"主干实证", "前沿探索"}
STUDY_DESIGNS = ("荟萃分析", "系统评价", "随机对照", "交叉试验", "观察队列", "动物/机制")
POP_CATEGORIES = ("常规成人", "运动训练者", "超重/亚健康", "中老年", "特种/极限环境", "动物/细胞")
HOOK_STYLES = ("D", "P", "T", "B")
FOIL_RELATIONS = (
    "同终点分歧",
    "长短期分化",
    "剂量时窗",
    "人群条件差异",
    "测量分化",
    "任务边界",
    "对照组差异",
    "同动作异结局",
)
FOIL_REL_SET = set(FOIL_RELATIONS)

# 30 Fixed Controlled Outcome Family Codes (zero string drift)
OUTCOME_CODES: dict[str, str] = {
    "BP": "血压",
    "CV": "心率、HRV与血管功能",
    "GLU": "血糖与胰岛素反应",
    "LIP": "血脂",
    "BOD": "体重、围度与体成分",
    "STR": "肌力与爆发力",
    "END": "耐力与心肺体能",
    "MOB": "平衡、步态与关节活动度",
    "PAI": "疼痛与酸痛",
    "RSP": "呼吸功能",
    "THM": "体温调节",
    "APP": "饥饿、饱足与食欲",
    "INT": "实际吃喝摄入量",
    "GUT": "胃肠功能与症状",
    "ORA": "口腔健康",
    "SLP": "睡眠时长、入睡与连续性",
    "CLK": "昼夜节律时相",
    "VIG": "清醒、困倦与疲劳感",
    "EMO": "情绪、焦虑与压力感",
    "ATT": "注意与执行控制",
    "MEM": "学习、回忆与保持",
    "MET": "主观掌握感与自我估计",
    "CRE": "发散联想与创意生成",
    "SEN": "视觉、听觉等感官功能",
    "TSK": "有外部标准的任务表现",
    "BEH": "实际选择、行为与依从",
    "PAR": "出勤与生活参与",
    "SOC": "人际互动与关系",
    "ILL": "疾病发生、伤害与病日",
    "DTH": "死亡与重疾风险",
}
OUTCOME_CODE_SET = set(OUTCOME_CODES.keys())

# 40 Fixed Controlled Observable Action Leaf Codes
ACTION_CODES: dict[str, str] = {
    "m_step": "日常计步与步行总量",
    "m_sitbreak": "久坐微间歇短走/起立",
    "m_hiit": "高强度间歇与冲刺间歇",
    "m_aero": "中等匀速有氧跑骑游",
    "m_lift": "传统抗阻力量组数负荷",
    "m_ecc": "纯离心与慢速下放训练",
    "m_vbt": "速度损失止损抗阻",
    "m_bfr": "血流限制加压训练",
    "m_plyo": "跳跃增强式与战绳爆发",
    "m_iso": "等长静蹲与等长握力",
    "m_stretch": "静态与动态拉伸",
    "m_foam": "泡沫轴、筋膜枪与按摩",
    "m_mindbody": "太极、八段锦与瑜伽",
    "m_breath": "慢呼吸、叹气与HRV生物反馈",
    "m_cold": "冷水淋浴、冰水浴与冷疗",
    "m_heat": "桑拿、热水浴与局部热敷",
    "m_sleepext": "夜间睡眠延长与限睡",
    "m_nap": "日间午睡与小睡时长",
    "m_light": "晨光、户外光与屏幕黑视素光谱",
    "m_tre": "限时进食窗与间歇禁食",
    "m_mealord": "进食顺序、软硬质地与咀嚼速度",
    "m_portion": "餐具份量呈现与进食记忆",
    "m_diet": "地中海/植物膳食结构",
    "m_fiber": "膳食纤维、食醋与餐前负荷",
    "m_prot": "蛋白质与氨基酸补充",
    "m_crea": "肌酸补充",
    "m_caff": "咖啡因、茶饮与可可多酚",
    "m_micro": "镁、维D、鱼油Omega-3微营养",
    "m_herb": "南非醉茄、酸樱桃、甜菜根等植提",
    "m_gut": "益生元、益生菌与发酵食品",
    "m_hydr": "饮水时机与补液电解质",
    "m_retr": "闭卷自由回忆与自测练习",
    "m_intlv": "交错练习与间隔复习",
    "m_actlrn": "主动做题与认知重评自语",
    "m_air": "室内通风、CO2与环境温湿度",
    "m_sound": "背景说话声、人声掩蔽与音乐节拍",
    "m_notify": "手机通知、放置位置与数字打断",
    "m_eye": "近距离用眼微休息与护眼干预",
    "m_oral": "刷牙工具与口腔清洁行为",
    "m_goal": "进度自记录与行为反馈",
}
ACTION_CODE_SET = set(ACTION_CODES.keys())

# Zero-endorsement / zero-preaching deterministic filter
FORBIDDEN_OPINION_RX = re.compile(
    r"白练|更实用|改做|(?<!分)别做|(?<!分)别用|不如改|强烈推荐|值得尝试|建议你|你应该|赶紧|轻松瘦|毁睡眠|"
    r"谁易中招|替代解法|能解决啥|避坑红线|避免用.*替代|首选方案|必练|神效|赶紧练|等于白费"
)

# Zero-academic-legalese / zero-stat-gibberish deterministic filter on card face
FORBIDDEN_ACADEMIC_JARGON_RX = re.compile(
    r"PubMed|EMBASE|Cochrane|Web of Science|MEDLINE|CINAHL|Scopus|"
    r"Mantel-Haenszel|随机效应模型|固定效应模型|定性系统评价|森林图|漏斗图|异质性I|效应量|标准差单位|"
    r"±|\b95%\s*(?:CI|PI)\b|\b(?:SMD|WMD|OR|RR|HR)\s*[=:<>]|"
    r"\b[pP]\s*[<=>]\s*0\.\d+|\b[dg]\s*=\s*-?\d+\.\d+|R²|HOMA-IR",
    flags=re.I,
)

EXCLUDED_TITLE_TERMS = (
    "statistics",
    "guideline",
    "guidelines",
    "guidance",
    "consensus statement",
    "position paper",
    "cohort profile",
    "standards of care",
    "protocol for a",
    "study protocol",
    "erratum",
    "correspondence",
    "retracted",
    "retraction",
    "editorial",
    "commentary on",
    "letter to the editor",
)

CLINICAL_EXCLUDE_TERMS = (
    "cancer",
    "tumor",
    "tumour",
    "carcinoma",
    "chemotherapy",
    "radiotherapy",
    "leukemia",
    "lymphoma",
    "alzheimer",
    "parkinson",
    "schizophrenia",
    "bipolar",
    "stroke",
    "dialysis",
    "hemodialysis",
    "cirrhosis",
    "heart failure",
    "myocardial infarction",
    "pregnancy",
    "pregnant",
    "pediatric",
    "paediatric",
    "children",
    "adolescent",
    "neonatal",
    "infant",
    "surgery",
    "surgical",
    "postoperative",
    "intensive care",
    "icu",
    "inpatient",
    "hospitalized",
    "sepsis",
    "covid-19",
    "epilepsy",
    "dementia",
    "hiv",
    "cochlear",
    "reimplantation",
    "modafinil",
    "hearing aid",
    "macaque",
    "fibromyalgia",
    "metformin",
    "statin",
    "semaglutide",
    "liraglutide",
    "methylphenidate",
    "fluoxetine",
    "sertraline",
    "arthroplasty",
    "bariatric",
    "multiple sclerosis",
    "rheumatoid",
    "osteoarthritis",
    "glaucoma",
    "cataract",
    "retinopathy",
    "copd",
    "asthma",
    "hemodialysis",
    "intubation",
    "ventilator",
    "pacemaker",
    "test-retest reliability",
    "construct validity",
    "psychometric properties",
)

POST_OFFSCOPE_CN_RX = re.compile(
    r"手术|术后|重植|人工耳蜗|助听器|处方药|莫达非尼|二甲双胍|他汀|司美格鲁肽|"
    r"住院医|重症监护|护士主导|病人指标|猕猴|恒河猴|脑区损毁|基因敲除|信度与效度|不能互换"
)

DOMAINS: list[dict[str, Any]] = [
    {
        "id": "d1_resistance",
        "name": "抗阻训练与极简有效容量",
        "default_tags": ["#力量抗阻"],
        "epmc_query": (
            '("resistance training" OR "strength training" OR "minimal dose" '
            'OR "training volume" OR "drop set" OR "eccentric training") '
            'AND (hypertrophy OR "1RM" OR strength OR muscle)'
        ),
        "oa_searches": [
            '(resistance training) AND (hypertrophy OR 1RM OR strength) AND (volume OR sets OR frequency OR load) AND (randomized OR meta-analysis)',
            '("eccentric training" OR "drop set" OR "rest interval" OR "minimal dose" OR "training to failure") AND (muscle OR strength) AND (trial OR randomized OR meta-analysis)',
        ],
    },
    {
        "id": "d2_cardio_bp",
        "name": "有氧心肺、HIIT与静息血压(含等长收缩)",
        "default_tags": ["#心肺耐力"],
        "epmc_query": (
            '("high-intensity interval" OR "HIIT" OR "isometric exercise" '
            'OR "wall squat" OR "handgrip" OR "VO2max" OR "zone 2") '
            'AND ("blood pressure" OR cardiorespiratory OR endurance OR aerobic)'
        ),
        "oa_searches": [
            '("isometric exercise" OR "wall squat" OR "handgrip") AND ("blood pressure" OR hypertension) AND (randomized OR meta-analysis)',
            '("high-intensity interval" OR "sprint interval" OR "endurance training") AND (VO2max OR cardiorespiratory OR aerobic) AND (adults OR healthy) AND (randomized OR meta-analysis)',
        ],
    },
    {
        "id": "d3_sleep_circadian",
        "name": "睡眠质量、温水浴/光照与昼夜节律",
        "default_tags": ["#睡眠恢复"],
        "epmc_query": (
            '("sleep quality" OR "sleep latency" OR "circadian" OR "melatonin") '
            'AND ("warm bath" OR "hot shower" OR "bright light" OR "blue light" '
            'OR "morning light" OR "sleep restriction" OR "sleep extension")'
        ),
        "oa_searches": [
            '("sleep quality" OR "sleep latency" OR "sleep duration") AND ("bright light" OR "blue light" OR "warm bath" OR "sleep extension" OR "bedtime") AND (healthy OR adults) AND (randomized OR crossover OR meta-analysis)',
            '(circadian OR melatonin OR "sleep efficiency") AND ("light exposure" OR exercise OR timing OR temperature) AND (randomized OR crossover)',
        ],
    },
    {
        "id": "d4_supplements",
        "name": "常见运动与神经补剂",
        "default_tags": ["#补剂摄入"],
        "epmc_query": (
            '("creatine" OR "caffeine" OR "magnesium" OR "omega-3" '
            'OR "collagen peptide" OR "beta-alanine" OR "ashwagandha" OR "theanine") '
            'AND ("supplementation" OR "ergogenic" OR "performance" OR "sleep" OR "recovery")'
        ),
        "oa_searches": [
            '(creatine OR caffeine OR "beta-alanine" OR citrulline OR nitrate OR beetroot) AND (supplementation) AND (exercise OR strength OR endurance) AND (randomized OR meta-analysis)',
            '(magnesium OR "omega-3" OR "collagen" OR "l-theanine" OR ashwagandha OR melatonin) AND (supplementation) AND (sleep OR recovery OR blood pressure OR cognitive) AND (randomized OR meta-analysis)',
        ],
    },
    {
        "id": "d5_diet_glycemic",
        "name": "进食时间窗(eTRE)、餐后微运动与膳食纤维控糖",
        "default_tags": ["#饮食策略"],
        "epmc_query": (
            '("time-restricted eating" OR "early time-restricted" OR "postprandial walking" '
            'OR "psyllium" OR "apple cider vinegar" OR "glycemic response") '
            'AND ("glucose" OR "insulin" OR "lipid" OR "postprandial")'
        ),
        "oa_searches": [
            '("time-restricted eating" OR "time-restricted feeding" OR "meal timing") AND (glucose OR insulin OR "body composition") AND (randomized OR crossover OR meta-analysis)',
            '("postprandial walking" OR "interrupting sitting" OR psyllium OR vinegar OR "dietary fiber") AND ("postprandial glucose" OR glycemic OR lipid) AND (randomized OR crossover OR meta-analysis)',
        ],
    },
    {
        "id": "d6_thermal_exposure",
        "name": "冷水浴、桑拿热暴露与自主神经恢复",
        "default_tags": ["#冷热暴露"],
        "epmc_query": (
            '("cold water immersion" OR "cold shower" OR "sauna" '
            'OR "heat acclimation" OR "contrast water therapy") '
            'AND ("recovery" OR "hypertrophy" OR "autonomic" OR "heart rate variability" OR "illness")'
        ),
        "oa_searches": [
            '("cold water immersion" OR "cold shower" OR "contrast water" OR cryotherapy) AND (recovery OR soreness OR hypertrophy OR strength OR inflammation) AND (randomized OR meta-analysis OR trial)',
            '(sauna OR "heat acclimation" OR "passive heating" OR "hot water immersion") AND (cardiovascular OR "blood pressure" OR recovery OR endurance OR autonomic) AND (trial OR randomized OR cohort)',
        ],
    },
    {
        "id": "d7_cognitive_fatigue",
        "name": "睡眠剥夺补救、急性运动促智与工作记忆抗疲劳",
        "default_tags": ["#认知专注"],
        "epmc_query": (
            '("sleep deprivation" OR "working memory" OR "cognitive fatigue" OR "executive function") '
            'AND ("acute exercise" OR "creatine" OR "nap" OR "caffeine" OR "walking")'
        ),
        "oa_searches": [
            '("sleep deprivation" OR "mental fatigue" OR "daytime napping") AND ("working memory" OR "cognitive performance" OR alertness OR caffeine OR creatine) AND (randomized OR crossover OR meta-analysis)',
            '("acute exercise" OR "acute aerobic" OR "walking break") AND ("executive function" OR "working memory" OR attention OR cognition) AND (healthy OR adults) AND (randomized OR meta-analysis)',
        ],
    },
    {
        "id": "d8_longevity_biohack",
        "name": "前沿抗衰、细胞自噬、呼吸法与生物黑客探索",
        "default_tags": ["#睡眠恢复", "#认知专注"],
        "epmc_query": (
            '("cyclic sighing" OR "breathwork" OR "autophagy" OR "intermittent fasting" '
            'OR "spermidine" OR "NMN" OR "nicotinamide riboside" OR "red light") '
            'AND ("human" OR "healthy" OR "mood" OR "stress" OR "longevity" OR "mice")'
        ),
        "oa_searches": [
            '(breathwork OR "slow breathing" OR "cyclic sighing" OR "box breathing" OR "HRV biofeedback") AND (stress OR mood OR anxiety OR "heart rate variability" OR "blood pressure") AND (randomized OR trial OR meta-analysis)',
            '("intermittent fasting" OR "nicotinamide riboside" OR NMN OR spermidine OR "photobiomodulation" OR "calorie restriction") AND (autophagy OR "NAD+" OR aging OR healthspan OR mitochondrial) AND (randomized OR trial OR mice)',
        ],
    },
    {
        "id": "d9_vision_ergonomics",
        "name": "视觉疲劳、户外光照防近视与干眼微休息",
        "default_tags": ["#用眼体态"],
        "epmc_query": (
            '("myopia" OR "dry eye" OR "digital eye strain" OR "visual fatigue" OR "asthenopia" OR "outdoor time") '
            'AND ("light" OR "screen" OR "lutein" OR "zeaxanthin" OR "blinking" OR "break" OR "omega-3")'
        ),
        "oa_searches": [
            '("outdoor time" OR "outdoor light" OR "red light" OR "atropine" OR "defocus") AND (myopia OR "axial length") AND (randomized OR meta-analysis)',
            '("digital eye strain" OR "dry eye" OR "visual fatigue" OR lutein OR zeaxanthin) AND (randomized OR crossover OR meta-analysis)',
        ],
        "pm_queries": [
            '(myopia[Title/Abstract] OR "axial length"[Title/Abstract]) AND ("outdoor"[Title/Abstract] OR "light"[Title/Abstract] OR "defocus"[Title/Abstract]) AND (randomized controlled trial[pt] OR meta-analysis[pt])',
            '("dry eye"[Title/Abstract] OR "visual fatigue"[Title/Abstract] OR "digital eye strain"[Title/Abstract] OR "macular pigment"[Title/Abstract]) AND (lutein[Title/Abstract] OR omega-3[Title/Abstract] OR break[Title/Abstract] OR warm compress[Title/Abstract]) AND (randomized controlled trial[pt] OR meta-analysis[pt])',
        ],
    },
    {
        "id": "d10_posture_sedentary",
        "name": "打断久坐、颈肩腰背痛运动干预与办公人体工学",
        "default_tags": ["#用眼体态", "#心肺耐力"],
        "epmc_query": (
            '("prolonged sitting" OR "sedentary behavior" OR "low back pain" OR "neck pain" OR "sit-stand") '
            'AND ("exercise" OR "walking breaks" OR "stair climbing" OR "core stability" OR "pilates" OR "stretching")'
        ),
        "oa_searches": [
            '("interrupting prolonged sitting" OR "activity breaks" OR "sit-stand desk" OR "exercise snacks") AND (glucose OR insulin OR vascular OR fatigue OR blood pressure) AND (randomized OR crossover OR meta-analysis)',
            '("neck pain" OR "low back pain" OR "forward head posture") AND ("resistance training" OR pilates OR "core exercise" OR stretching) AND (randomized OR meta-analysis)',
        ],
        "pm_queries": [
            '("prolonged sitting"[Title/Abstract] OR "exercise snacks"[Title/Abstract] OR "sit-stand"[Title/Abstract]) AND (glucose[Title/Abstract] OR insulin[Title/Abstract] OR blood pressure[Title/Abstract] OR cognitive[Title/Abstract]) AND (randomized controlled trial[pt] OR meta-analysis[pt])',
            '("neck pain"[Title/Abstract] OR "chronic low back pain"[Title/Abstract]) AND ("strength training"[Title/Abstract] OR "motor control"[Title/Abstract] OR pilates[Title/Abstract] OR stretching[Title/Abstract]) AND (meta-analysis[pt] OR randomized controlled trial[pt])',
        ],
    },
    {
        "id": "d11_myofascial_recovery",
        "name": "泡沫轴、筋膜枪、拉伸时长与神经肌肉恢复",
        "default_tags": ["#力量抗阻", "#用眼体态"],
        "epmc_query": (
            '("foam rolling" OR "percussive therapy" OR "massage gun" OR "static stretching" OR "dynamic stretching") '
            'AND ("range of motion" OR "DOMS" OR "muscle soreness" OR "jump" OR "strength")'
        ),
        "oa_searches": [
            '("foam rolling" OR "self-myofascial release" OR "percussive massage" OR "vibration therapy") AND ("range of motion" OR soreness OR DOMS OR recovery OR strength) AND (randomized OR crossover OR meta-analysis)',
            '("static stretching" OR "chronic stretching" OR "eccentric stretching") AND ("range of motion" OR hypertrophy OR strength OR stiffness) AND (randomized OR meta-analysis)',
        ],
        "pm_queries": [
            '("foam rolling"[Title/Abstract] OR "percussive"[Title/Abstract] OR "self-myofascial"[Title/Abstract]) AND ("range of motion"[Title/Abstract] OR soreness[Title/Abstract] OR performance[Title/Abstract]) AND (meta-analysis[pt] OR randomized controlled trial[pt])',
            '("static stretching"[Title/Abstract] OR "stretching training"[Title/Abstract]) AND ("range of motion"[Title/Abstract] OR strength[Title/Abstract] OR hypertrophy[Title/Abstract]) AND (meta-analysis[pt] OR randomized controlled trial[pt])',
        ],
    },
    {
        "id": "d12_gut_meal_order",
        "name": "进食顺序、发酵膳食、多酚茶饮与肠道糖脂代谢",
        "default_tags": ["#饮食策略"],
        "epmc_query": (
            '("food order" OR "meal sequence" OR "fermented food" OR "vinegar" OR "green tea" OR "berberine" OR "inulin") '
            'AND ("postprandial glucose" OR "microbiota" OR "insulin" OR "triglycerides" OR "body fat")'
        ),
        "oa_searches": [
            '("food order" OR "carbohydrate last" OR "meal timing" OR "late dinner" OR vinegar) AND ("postprandial glucose" OR glycemic OR insulin) AND (randomized OR crossover OR meta-analysis)',
            '("fermented food" OR inulin OR prebiotic OR catechin OR "green tea extract" OR "olive oil") AND (microbiota OR lipid OR weight OR inflammation OR glucose) AND (randomized OR meta-analysis)',
        ],
        "pm_queries": [
            '("food order"[Title/Abstract] OR "meal sequence"[Title/Abstract] OR "carbohydrate-last"[Title/Abstract] OR "late eating"[Title/Abstract] OR vinegar[Title/Abstract]) AND (postprandial[Title/Abstract] OR glucose[Title/Abstract] OR insulin[Title/Abstract]) AND (randomized controlled trial[pt] OR meta-analysis[pt])',
            '(prebiotic[Title/Abstract] OR inulin[Title/Abstract] OR "fermented"[Title/Abstract] OR "green tea"[Title/Abstract] OR "dark chocolate"[Title/Abstract]) AND (glucose[Title/Abstract] OR blood pressure[Title/Abstract] OR body fat[Title/Abstract] OR microbiota[Title/Abstract]) AND (meta-analysis[pt] OR randomized controlled trial[pt])',
        ],
    },
]

# Classic conflict papers explicitly requested for pilot/test coverage (Section 6.3)
CLASSIC_CONFLICT_SPECS = [
    {
        "domain_id": "d6_thermal_exposure",
        "epmc_query": 'DOI:"10.1371/journal.pone.0161749"',
        "oa_doi": "10.1371/journal.pone.0161749",
        "oa_query": "The Effect of Cold Showering on Health and Work",
        "role": "cold_shower_immunity",
    },
    {
        "domain_id": "d6_thermal_exposure",
        "epmc_query": 'DOI:"10.1113/JP270570"',
        "oa_doi": "10.1113/JP270570",
        "oa_query": "Post-exercise cold water immersion attenuates acute anabolic signalling",
        "role": "cwi_blunts_hypertrophy",
    },
    {
        "domain_id": "d3_sleep_circadian",
        "epmc_query": 'DOI:"10.1093/sleep/zsae230"',
        "oa_doi": "10.1093/sleep/zsae230",
        "oa_query": "Dose and timing effects of caffeine on subsequent sleep",
        "role": "caffeine_8_8h_sleep",
    },
    {
        "domain_id": "d4_supplements",
        "epmc_query": 'DOI:"10.1136/bjsports-2018-100278"',
        "oa_doi": "10.1136/bjsports-2018-100278",
        "oa_query": "Wake up and smell the coffee caffeine supplementation exercise performance",
        "role": "caffeine_exercise_ergogenic",
    },
    {
        "domain_id": "d5_diet_glycemic",
        "epmc_query": 'TITLE:"psyllium" AND (glucose OR glycemic OR cholesterol) AND randomized',
        "oa_doi": "10.1093/ajcn/nqy309",
        "oa_query": "psyllium fiber glycemic control randomized controlled trial",
        "role": "psyllium_gel_fiber",
    },
]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_env(env_path: Path = ENV_PATH) -> dict[str, str]:
    values: dict[str, str] = {}
    if env_path.is_file():
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            values[k.strip()] = v.strip().strip("'\"")
    return values


def sanitize_api_key(raw: str) -> str:
    key = (raw or "").strip().strip("'\"")
    if not key:
        return ""
    if key.startswith("Sk-"):
        key = "sk-" + key[3:]
    elif re.fullmatch(r"[0-9a-fA-F]{32}", key):
        key = "sk-" + key
    return key


def get_deepseek_key() -> str:
    env_file = load_env()
    raw = env_file.get("DEEPSEEK_API_KEY") or os.environ.get("DEEPSEEK_API_KEY", "")
    return sanitize_api_key(raw)


def http_get_json(
    url: str,
    headers: dict[str, str] | None = None,
    timeout: int = 18,
    retries: int = 1,
    try_proxy_fallback: bool = False,
) -> Any:
    """Prefer direct connection (bypasses slow local proxy); optionally fallback to env proxy."""
    req_headers = {"User-Agent": "PaperCardsPWA/1.0 (mailto:research@example.org)"}
    if headers:
        req_headers.update(headers)

    openers = [urllib.request.build_opener(urllib.request.ProxyHandler({}))]
    if try_proxy_fallback:
        openers.append(urllib.request.build_opener())

    last_err: Exception | None = None
    for opener in openers:
        for attempt in range(retries + 1):
            try:
                req = urllib.request.Request(url, headers=req_headers)
                with opener.open(req, timeout=timeout) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except Exception as err:
                last_err = err
                if attempt < retries:
                    time.sleep(0.4 * (attempt + 1))
    raise RuntimeError(f"GET failed for {url}: {last_err}")


def http_post_json(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str] | None = None,
    timeout: int = 45,
) -> Any:
    req_headers = {
        "Content-Type": "application/json",
        "User-Agent": "PaperCardsPWA/1.0",
    }
    if headers:
        req_headers.update(headers)
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    openers = [
        urllib.request.build_opener(urllib.request.ProxyHandler({})),
        urllib.request.build_opener(),
    ]
    last_err: Exception | None = None
    for opener in openers:
        try:
            req = urllib.request.Request(url, data=body, headers=req_headers, method="POST")
            with opener.open(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            err_body = err.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"HTTP {err.code}: {err_body}") from err
        except Exception as err:
            last_err = err
    raise RuntimeError(f"POST failed for {url}: {last_err}")


def clean_text(raw: str) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    # Strip actual HTML/XML tags only (avoid eating math comparisons like "p < 0.05 ... > 8h")
    text = re.sub(r"</?[a-zA-Z][a-zA-Z0-9:-]*(?:\s+[^<>]*)?>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def reconstruct_openalex_abstract(inverted_index: dict[str, list[int]] | None) -> str:
    if not inverted_index or not isinstance(inverted_index, dict):
        return ""
    positions: dict[int, str] = {}
    max_pos = -1
    for word, idx_list in inverted_index.items():
        if not isinstance(idx_list, list):
            continue
        for pos in idx_list:
            positions[pos] = word
            if pos > max_pos:
                max_pos = pos
    if max_pos < 0:
        return ""
    words = [positions[i] for i in range(max_pos + 1) if i in positions]
    return clean_text(" ".join(words))


def format_authors_epmc(item: dict[str, Any]) -> str:
    author_str = (item.get("authorString") or "").strip()
    if author_str:
        first = author_str.split(",")[0].strip().rstrip(".")
        return f"{first} et al." if "," in author_str else first
    authors = item.get("authorList", {}).get("author", [])
    if authors:
        first_a = authors[0].get("fullName") or authors[0].get("lastName") or "Unknown"
        return f"{first_a} et al." if len(authors) > 1 else first_a
    return "Unknown"


def format_authors_openalex(item: dict[str, Any]) -> str:
    authorships = item.get("authorships") or []
    if not authorships:
        return "Unknown"
    first = authorships[0].get("author", {}).get("display_name") or "Unknown"
    return f"{first} et al." if len(authorships) > 1 else first


def paper_fingerprint(paper: dict[str, Any]) -> str:
    doi = (paper.get("doi") or "").strip().lower()
    pmid = (paper.get("pmid") or "").strip()
    if pmid:
        return f"PMID:{pmid}"
    if doi:
        return f"DOI:{doi}"
    title = (paper.get("enTitle") or "").strip().lower()
    digest = hashlib.sha256(title.encode("utf-8")).hexdigest()[:12].upper()
    return f"TITLE:{digest}"


def make_card_id(paper: dict[str, Any]) -> str:
    seed = (paper.get("pmid") or paper.get("doi") or paper.get("enTitle") or "").strip().lower()
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:10].upper()
    return f"APO_{digest}"


def is_clinical_or_excluded_title(title_lower: str, abstract_lower: str = "") -> bool:
    if any(term in title_lower for term in EXCLUDED_TITLE_TERMS):
        return True
    if any(term in title_lower for term in CLINICAL_EXCLUDE_TERMS):
        return True
    head_abs = abstract_lower[:220]
    if any(term in head_abs for term in ("chemotherapy", "carcinoma", "intensive care", "hemodialysis", "myocardial infarction")):
        return True
    return False


def normalize_epmc_record(item: dict[str, Any], domain_id: str) -> dict[str, Any] | None:
    title = clean_text(item.get("title") or "")
    abstract = clean_text(item.get("abstractText") or "")
    if not title or len(abstract) < 140:
        return None
    if is_clinical_or_excluded_title(title.lower(), abstract.lower()):
        return None

    pmid = str(item.get("pmid") or "").strip()
    doi = str(item.get("doi") or "").strip()
    if doi.lower().startswith("https://doi.org/"):
        doi = doi[16:]
    if not doi and not pmid:
        return None

    doi_url = f"https://doi.org/{doi}" if doi else f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
    journal_title = (
        (item.get("journalInfo") or {}).get("journal", {}).get("medlineAbbreviation")
        or (item.get("journalInfo") or {}).get("journal", {}).get("title")
        or item.get("journalTitle")
        or "Journal"
    )
    pub_year = str(item.get("pubYear") or "").strip()
    journal_str = f"{clean_text(journal_title)} · {pub_year}" if pub_year else clean_text(journal_title)

    return {
        "source": "europe_pmc",
        "domain_id": domain_id,
        "pmid": pmid,
        "doi": doi,
        "doiUrl": doi_url,
        "journal": journal_str,
        "citedCount": int(item.get("citedByCount") or 0),
        "isOpenAccess": str(item.get("isOpenAccess") or "").upper() == "Y",
        "enTitle": title,
        "enAuthors": format_authors_epmc(item),
        "enAbstract": abstract,
    }


def normalize_openalex_record(item: dict[str, Any], domain_id: str) -> dict[str, Any] | None:
    title = clean_text(item.get("title") or item.get("display_name") or "")
    abstract = reconstruct_openalex_abstract(item.get("abstract_inverted_index"))
    if not title or len(abstract) < 140:
        return None
    if is_clinical_or_excluded_title(title.lower(), abstract.lower()):
        return None

    ids = item.get("ids") or {}
    raw_doi = (ids.get("doi") or item.get("doi") or "").strip()
    doi = raw_doi.replace("https://doi.org/", "").replace("http://doi.org/", "").strip()
    raw_pmid = str(ids.get("pmid") or "").strip()
    pmid = raw_pmid.rstrip("/").split("/")[-1] if raw_pmid else ""
    if not doi and not pmid:
        return None

    doi_url = f"https://doi.org/{doi}" if doi else f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
    source_obj = (item.get("primary_location") or {}).get("source") or {}
    journal_title = source_obj.get("display_name") or "Journal"
    pub_year = str(item.get("publication_year") or "").strip()
    journal_str = f"{clean_text(journal_title)} · {pub_year}" if pub_year else clean_text(journal_title)
    is_oa = bool((item.get("open_access") or {}).get("is_oa"))

    return {
        "source": "openalex",
        "domain_id": domain_id,
        "pmid": pmid,
        "doi": doi,
        "doiUrl": doi_url,
        "journal": journal_str,
        "citedCount": int(item.get("cited_by_count") or 0),
        "isOpenAccess": is_oa,
        "enTitle": title,
        "enAuthors": format_authors_openalex(item),
        "enAbstract": abstract,
    }


def fetch_europe_pmc(query: str, page_size: int = 40, wrap_filter: bool = True) -> list[dict[str, Any]]:
    if wrap_filter:
        full_q = (
            f"({query}) AND HAS_ABSTRACT:y AND PUB_YEAR:[2014 TO 2026] "
            'AND (randomized OR trial OR "meta-analysis" OR crossover OR intervention)'
        )
    else:
        full_q = f"({query}) AND HAS_ABSTRACT:y"
    params = urllib.parse.urlencode(
        {
            "query": full_q,
            "resultType": "core",
            "pageSize": str(page_size),
            "sort": "CITED desc",
            "format": "json",
        }
    )
    url = f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?{params}"
    data = http_get_json(url, timeout=8, retries=0, try_proxy_fallback=False)
    return data.get("resultList", {}).get("result", []) or []


def fetch_openalex(
    search_term: str,
    per_page: int = 50,
    use_title_abs: bool = True,
    page: int = 1,
    from_date: str = "2014-01-01",
) -> list[dict[str, Any]]:
    flt = f"has_abstract:true,from_publication_date:{from_date}"
    query_params: dict[str, str] = {
        "sort": "cited_by_count:desc",
        "per-page": str(per_page),
        "page": str(page),
        "select": "id,doi,ids,title,publication_year,cited_by_count,open_access,primary_location,authorships,abstract_inverted_index",
    }
    if use_title_abs:
        query_params["filter"] = f"{flt},title_and_abstract.search:{search_term}"
    else:
        query_params["filter"] = flt
        query_params["search"] = search_term
    params = urllib.parse.urlencode(query_params)
    url = f"https://api.openalex.org/works?{params}"
    data = http_get_json(url, timeout=22, retries=1, try_proxy_fallback=False)
    return data.get("results", []) or []


def fetch_openalex_by_doi(doi: str) -> dict[str, Any] | None:
    if not doi:
        return None
    url = f"https://api.openalex.org/works/https://doi.org/{urllib.parse.quote(doi)}"
    try:
        return http_get_json(url, timeout=15, retries=1, try_proxy_fallback=False)
    except Exception:
        return None


def fetch_all_candidates(target_per_domain: int = 60) -> list[dict[str, Any]]:
    import concurrent.futures

    seen_fps: set[str] = set()
    candidates: list[dict[str, Any]] = []
    epmc_timeouts = 0
    epmc_enabled = True

    def add_record(rec: dict[str, Any] | None, role: str = "") -> bool:
        if not rec:
            return False
        fp = paper_fingerprint(rec)
        if fp in seen_fps:
            return False
        seen_fps.add(fp)
        if role:
            rec["classic_role"] = role
        candidates.append(rec)
        return True

    # 1. Fetch classic conflict papers first (with OpenAlex fast fallback)
    for spec in CLASSIC_CONFLICT_SPECS:
        fetched = False
        if epmc_enabled:
            try:
                items = fetch_europe_pmc(spec["epmc_query"], page_size=5, wrap_filter=False)
                for item in items:
                    rec = normalize_epmc_record(item, spec["domain_id"])
                    if add_record(rec, role=spec["role"]):
                        fetched = True
                        break
            except Exception as exc:
                epmc_timeouts += 1
                print(f"[warn] classic EPMC {spec['role']} fallback to OpenAlex: {exc}", file=sys.stderr, flush=True)
                if epmc_timeouts >= 2:
                    epmc_enabled = False
                    print("[warn] Europe PMC timed out repeatedly; switching primary fetch to OpenAlex fallback", file=sys.stderr, flush=True)

        if not fetched and spec.get("oa_doi"):
            oa_item = fetch_openalex_by_doi(spec["oa_doi"])
            if oa_item:
                rec = normalize_openalex_record(oa_item, spec["domain_id"])
                fetched = add_record(rec, role=spec["role"])

        if not fetched and spec.get("oa_query"):
            try:
                oa_items = fetch_openalex(spec["oa_query"], per_page=10, use_title_abs=False)
                for oa_item in oa_items:
                    rec = normalize_openalex_record(oa_item, spec["domain_id"])
                    if add_record(rec, role=spec["role"]):
                        break
            except Exception as exc:
                print(f"[warn] OpenAlex {spec['role']} fallback failed: {exc}", file=sys.stderr, flush=True)

    # 2. Fetch balanced 8 domains from Europe PMC (if healthy) + OpenAlex fallback in parallel
    def fetch_domain(dom: dict[str, Any]) -> list[dict[str, Any]]:
        dom_recs: list[dict[str, Any]] = []
        if epmc_enabled:
            try:
                epmc_items = fetch_europe_pmc(dom["epmc_query"], page_size=50, wrap_filter=True)
                for item in epmc_items:
                    rec = normalize_epmc_record(item, dom["id"])
                    if rec:
                        dom_recs.append(rec)
            except Exception as exc:
                print(f"[warn] EPMC {dom['id']} failed: {exc}", file=sys.stderr, flush=True)

        if len(dom_recs) < target_per_domain:
            for oa_q in dom.get("oa_searches", []):
                if len(dom_recs) >= target_per_domain:
                    break
                try:
                    oa_items = fetch_openalex(oa_q, per_page=35, use_title_abs=True, page=1)
                    for item in oa_items:
                        rec = normalize_openalex_record(item, dom["id"])
                        if rec:
                            dom_recs.append(rec)
                except Exception as exc:
                    print(f"[warn] OpenAlex {dom['id']} ({oa_q[:25]}) failed: {exc}", file=sys.stderr, flush=True)
        return dom_recs

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        future_map = {executor.submit(fetch_domain, dom): dom for dom in DOMAINS}
        for fut in concurrent.futures.as_completed(future_map):
            dom = future_map[fut]
            recs = fut.result()
            added = 0
            for rec in recs:
                if add_record(rec):
                    added += 1
                    if added >= target_per_domain:
                        break
            print(f"[fetch] {dom['id']} ({dom['name']}): +{added} unique candidates", flush=True)

    RAW_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    atomic_write_json(CANDIDATES_CACHE_PATH, candidates)
    print(f"[fetch] Saved {len(candidates)} unique candidates -> {CANDIDATES_CACHE_PATH}", flush=True)
    return candidates


def count_hanzi(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", text or ""))


def visual_cjk_len(text: str) -> float:
    s = text or ""
    hz = count_hanzi(s)
    return round(hz + max(0, len(s) - hz) * 0.52, 1)


def has_quantitative_results(abstract: str) -> bool:
    """Deterministic pre-entry filter: reject qualitative-only abstracts that lack concrete statistical/numerical results."""
    if not abstract or len(abstract) < 140:
        return False
    # 1. Explicit statistical dispersion, confidence/prediction intervals, effect sizes, F/t stats, or p-values (incl. APA .05)
    if re.search(
        r"±|\b95%\s*(?:CI|PI)\b|\[\s*-?\d+(?:\.\d+)?\s*(?:,|to|;)\s*-?\d+(?:\.\d+)?\s*\]|"
        r"\b(?:SMD|WMD|MD|ES|OR|RR|HR|Hedges|Cohen)\b|\b[dg]\s*=\s*-?\s*0?\.\d+|\b[pP]\s*[<=>]\s*0?\.\d+|"
        r"\b[Ft]\s*\(\s*\d+",
        abstract,
    ):
        return True
    # 2. At least two concrete physical/behavioral outcome measurements in the Results/Conclusion portion of the abstract
    tail = abstract[int(len(abstract) * 0.20) :]
    outcome_hits = re.findall(
        r"-?(?:\d+\.\d+|\.\d+|\d+)\s*(?:%|mm\s*Hg|mmHg|bpm|mg/dL|mmol/L|kg|g\b|oz\b|cm|ml/kg|°C|kcal|lux|ppm|dB|"
        r"min\b|minutes\b|ms\b|sec\b|seconds\b|hours\b|days\b|words\b|points\b|fold\b|times\b)",
        tail,
        flags=re.I,
    )
    return len(outcome_hits) >= 2


def assign_objective_lane(
    paper: dict[str, Any],
    study_design: str,
    sample_n: int,
    study_k: int,
    pop_cat: str,
    adverse_reported: bool,
    underlying_observational: bool = False,
) -> tuple[str, str, str, str]:
    """100% deterministic mechanical lane assignment — pure cohort Metas go to 前沿探索 as 队列荟萃·仅相关."""
    en_blob = f"{paper.get('enTitle', '')} {paper.get('enAbstract', '')[:900]}".lower()
    title_low = (paper.get("enTitle") or "").lower()
    doi_low = (paper.get("doi") or "").lower()
    j_low = (paper.get("journal") or "").lower()
    is_preprint = (
        doi_low.startswith("10.1101/")
        or "medrxiv" in j_low
        or "biorxiv" in j_low
        or "zenodo" in doi_low
        or "ssrn" in doi_low
        or "preprint" in j_low
    )

    has_rct_signal = bool(
        re.search(
            r"\b(?:randomized|randomised|rct|rcts|crossover trial|clinical trial|controlled trial|interventional)\b",
            en_blob,
        )
    )
    has_cohort_meta_signal = bool(
        re.search(
            r"\b(?:prospective cohort|cohort studies|observational studies|epidemiological studies|"
            r"daily steps.*mortality|step count.*mortality|sleep duration.*mortality)\b",
            en_blob,
        )
    )
    is_cohort_only_meta = underlying_observational or (has_cohort_meta_signal and not has_rct_signal)

    # Normalize study design from raw English title/abstract if unambiguous
    if re.search(r"\b(?:meta-analysis|umbrella review|network meta)\b", en_blob):
        study_design = "荟萃分析"
    elif re.search(r"\bsystematic review\b", title_low) and study_design not in ("荟萃分析", "系统评价"):
        study_design = "系统评价"
    elif re.search(r"\b(?:mice|mouse|murine|rats|rodent|drosophila|in vitro|pigs|piglets|porcine|swine)\b", en_blob):
        study_design = "动物/机制"
        pop_cat = "动物/细胞"
    elif (
        re.search(r"\b(?:cohort study|prospective cohort|cross-sectional|observational study)\b", en_blob)
        and not has_rct_signal
        and not re.search(r"\b(?:meta-analysis|assigned to|counterbalanced|within-subject)\b", en_blob)
    ):
        study_design = "观察队列"

    if study_design not in STUDY_DESIGNS:
        study_design = "随机对照"
    if pop_cat not in POP_CATEGORIES:
        pop_cat = "常规成人"

    # Build objective designBadge (<= 18 chars)
    if is_preprint:
        design_badge = f"预印本·N={sample_n}" if sample_n > 0 else "预印本记录"
    elif study_design in ("荟萃分析", "系统评价") and is_cohort_only_meta:
        design_badge = f"队列荟萃·{study_k}篇" if study_k > 0 else "队列荟萃·仅相关"
    elif study_design in ("荟萃分析", "系统评价"):
        if study_k > 0:
            design_badge = f"{study_design}·{study_k}篇"
        elif sample_n > 0:
            design_badge = f"{study_design}·N={sample_n}"
        else:
            design_badge = study_design
    elif sample_n > 0:
        design_badge = f"{study_design}·N={sample_n}"
    else:
        design_badge = study_design

    # Deterministic mechanical lane split
    is_extreme_or_special = (
        pop_cat == "特种/极限环境"
        or bool(
            re.search(
                r"\b(?:firefighter|firefighters|military|soldier|soldiers|combat|heat chamber|"
                r"hypoxia|high altitude|sleep deprivation|sleep-deprived|total sleep restriction|"
                r"overnight wakefulness|ramadan)\b",
                en_blob,
            )
        )
    )

    explore_reason = ""
    if study_design == "动物/机制" or pop_cat == "动物/细胞":
        lane = "前沿探索"
        explore_reason = "动物或细胞机制试验记录 · 不可直接等同人体结论"
    elif is_preprint:
        lane = "前沿探索"
        explore_reason = "预印本或非同行评审存缴记录 · 待正式期刊审稿复核"
    elif study_design in ("荟萃分析", "系统评价") and is_cohort_only_meta:
        lane = "前沿探索"
        explore_reason = "多队列观察综合（仅相关性） · 无法单独判定改变行为的因果效应"
    elif study_design == "观察队列":
        lane = "前沿探索"
        explore_reason = "观察性队列统计记录 · 仅反映相关性，未证因果"
    elif is_extreme_or_special:
        lane = "前沿探索"
        pop_cat = "特种/极限环境"
        explore_reason = "特种人群或极限条件测试记录 · 非日常普适环境"
    elif study_design in ("荟萃分析", "系统评价"):
        lane = "主干实证"
    elif sample_n >= 50:
        lane = "主干实证"
    else:
        lane = "前沿探索"
        n_tag = f"N={sample_n}" if sample_n > 0 else "单篇小样本"
        explore_reason = f"单篇小样本试验记录({n_tag}) · 待更大样本独立复现"

    adv_note = "原摘要含不良反应观测记录" if adverse_reported else "原摘要未单列不良事件数据"
    if lane == "前沿探索":
        caveat_note = f"{explore_reason}｜{adv_note} · 文献客观摘录，非行动建议"
    else:
        caveat_note = f"样本分类：{pop_cat}｜{adv_note} · 文献客观参数摘录，非医疗或行动建议"

    return lane, design_badge[:18], pop_cat, caveat_note


def check_ungrounded_numbers(card: dict[str, Any]) -> str | None:
    """Verify decimal numbers in Chinese resultText/headline trace back to numbers in the English abstract."""
    src_blob = str(card.get("enAbstract") or "") + " " + str(card.get("enTitle") or "")
    for r in card.get("supportingRefs") or []:
        if isinstance(r, dict):
            src_blob += f" {r.get('headline', '')} {r.get('protocol', '')}"

    src_floats: list[float] = []
    for m in re.finditer(r"(?:\d+\.\d+|\.\d+|\d+)", src_blob):
        try:
            src_floats.append(float(m.group(0)))
        except ValueError:
            pass
    if not src_floats:
        return None

    cn_check = f"{card.get('headline', '')} {card.get('resultText', '')}"
    for m in re.finditer(r"\d+\.\d+", cn_check):
        val = float(m.group(0))
        # Match exact, rounded, percentage-scaled, relative-risk reduction ((1-RR)*100), or pairwise sum/diff in abstract
        matched = any(
            abs(val - s) <= 0.2
            or abs(val - s * 100.0) <= 0.5
            or abs(val * 100.0 - s) <= 0.5
            or (0.0 < s < 1.0 and abs(val - (1.0 - s) * 100.0) <= 0.6)
            or (1.0 < s < 5.0 and abs(val - (s - 1.0) * 100.0) <= 0.6)
            for s in src_floats
        )
        if not matched and len(src_floats) <= 80:
            for i in range(len(src_floats)):
                for j in range(i + 1, len(src_floats)):
                    if (
                        abs(val - abs(src_floats[i] - src_floats[j])) <= 0.2
                        or abs(val - (src_floats[i] + src_floats[j])) <= 0.2
                    ):
                        matched = True
                        break
                if matched:
                    break
        if not matched:
            return f"ungrounded_decimal({m.group(0)})"
    return None


def validate_card(card: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    required_keys = [
        "id", "pmid", "doi", "tier", "lane", "designBadge", "popCategory", "popBadge",
        "a", "o", "k", "h",
        "methodText", "resultText", "caveatNote", "sampleBadge", "headline", "subject",
        "protocol", "boundary", "tags", "journal", "citedCount", "isOpenAccess",
        "doiUrl", "enTitle", "enAuthors", "enAbstract", "comments",
    ]
    for k in required_keys:
        if k not in card:
            errors.append(f"missing field: {k}")
    if errors:
        return errors

    if not str(card.get("id") or "").startswith("APO_"):
        errors.append(f"id must start with APO_: {card.get('id')}")

    if card["tier"] not in ALLOWED_TIERS or card["lane"] != card["tier"]:
        errors.append(f"invalid tier/lane: {card.get('tier')} / {card.get('lane')}")

    act_list = card.get("a")
    if not isinstance(act_list, list) or not (1 <= len(act_list) <= 2) or any(x not in ACTION_CODE_SET for x in act_list):
        errors.append(f"invalid action codes a: {act_list}")

    out_list = card.get("o")
    if not isinstance(out_list, list) or not (1 <= len(out_list) <= 2) or any(x not in OUTCOME_CODE_SET for x in out_list):
        errors.append(f"invalid outcome codes o: {out_list}")

    claim_k = str(card.get("k") or "").strip()
    if not claim_k or len(claim_k) > 48:
        errors.append(f"invalid claim key k: {claim_k}")

    hook_h = str(card.get("h") or "").strip()
    if hook_h not in HOOK_STYLES:
        errors.append(f"invalid hookStyle h: {hook_h} (must be D/P/T/B)")

    if card["popCategory"] not in POP_CATEGORIES:
        errors.append(f"invalid popCategory: {card.get('popCategory')}")

    design_badge = str(card.get("designBadge") or "").strip()
    if not design_badge or len(design_badge) > 18:
        errors.append(f"designBadge invalid/too long: {design_badge}")

    pop_badge = str(card.get("popBadge") or "").strip()
    if not pop_badge or len(pop_badge) > 14:
        errors.append(f"popBadge invalid/too long: {pop_badge}")

    headline = str(card["headline"]).strip()
    if not headline:
        errors.append("headline empty")
    if headline.endswith(("。", ".")):
        errors.append("headline must not end with period")
    if visual_cjk_len(headline) > 38.5:
        errors.append(f"headline too long (visual_cjk={visual_cjk_len(headline)} > 38.5): {headline}")

    method_txt = str(card.get("methodText") or "").strip()
    if not method_txt:
        errors.append("methodText empty")
    elif visual_cjk_len(method_txt) > 76.0:
        errors.append(f"methodText too long (visual_cjk={visual_cjk_len(method_txt)} > 76): {method_txt}")

    result_txt = str(card.get("resultText") or "").strip()
    if not result_txt:
        errors.append("resultText empty")
    elif visual_cjk_len(result_txt) > 102.0:
        errors.append(f"resultText too long (visual_cjk={visual_cjk_len(result_txt)} > 102): {result_txt}")

    # Enforce strict zero-opinion & zero-academic-jargon rules on front-stage copy
    cn_all = f"{headline} {method_txt} {result_txt}"
    op_hit = FORBIDDEN_OPINION_RX.search(cn_all)
    if op_hit:
        errors.append(f"contains subjective/promotional wording ({op_hit.group(0)})")

    jargon_hit = FORBIDDEN_ACADEMIC_JARGON_RX.search(cn_all)
    if jargon_hit:
        errors.append(f"contains dry academic/statistical jargon ({jargon_hit.group(0)}) — translate into plain human terms")

    if re.match(r"^\d+项研究系统评价[：:]|^\d+名.*随机对照试验[：:]", headline):
        errors.append(f"headline reads like dry paper title instead of human contrast hook: {headline}")
    if headline.endswith(("?", "？")) or "为何" in headline or "结果意外" in headline:
        errors.append(f"headline hides payoff with clickbait question/teaser: {headline}")

    ungrounded = check_ungrounded_numbers(card)
    if ungrounded:
        errors.append(f"number not grounded in abstract: {ungrounded}")

    tags = card.get("tags")
    if not isinstance(tags, list) or not (1 <= len(tags) <= 2):
        errors.append(f"tags must have 1-2 items: {tags}")
    elif any(t not in ALLOWED_TAG_SET for t in tags):
        errors.append(f"tags outside enum: {tags}")

    abstract = str(card.get("enAbstract") or "")
    if len(abstract) < 140:
        errors.append(f"enAbstract too short ({len(abstract)} < 140)")
    if re.search(r"<[a-zA-Z/][^>]*>", abstract):
        errors.append("enAbstract contains raw HTML/XML tags")

    doi_url = str(card.get("doiUrl") or "")
    if not re.match(r"^https?://\S+$", doi_url) or "](" in doi_url:
        errors.append(f"invalid doiUrl: {doi_url}")

    return errors


def check_trivial_card_heuristics(card: dict[str, Any]) -> str | None:
    """Deterministic Python math/regex gate catching low-MCID statistical noise that slipped past LLM prompt."""
    hl = str(card.get("headline") or "")
    cn_blob = f"{hl} | {card.get('protocol') or ''} | {card.get('boundary') or ''}"

    # 1. Percentage comparison X% vs/对/对比 Y% with trivial absolute gap (< 3.5 percentage points on non-rare rates)
    for m in re.finditer(r"(\d{1,2}(?:\.\d+)?)\s*%\s*(?:vs\.?|对|对比)\s*(\d{1,2}(?:\.\d+)?)\s*%", cn_blob, flags=re.I):
        a, b = float(m.group(1)), float(m.group(2))
        if max(a, b) >= 15.0 and abs(a - b) < 3.5:
            return f"trivial_pct_gap({m.group(0)}: diff={abs(a - b):.2f}% < 3.5%)"

    # 2. Explicit small standardized effect size (d/g/SMD/ES < 0.25) in headline
    m_es = re.search(r"(?:[dg]|SMD|ES|效应[量值])\s*[=:≈达为仅增]?\s*-?0\.(?:0\d|1\d|2[0-4])(?:\D|$)", hl, flags=re.I)
    if m_es:
        return f"trivial_effect_size_in_headline({m_es.group(0).strip()})"

    # 3. Weak/null self-confession in headline
    m_weak = re.search(r"小幅提升|小幅缩短|微弱改善|急性提耐力效应消失|不损耐力表现", hl)
    if m_weak:
        return f"weak_headline_phrase({m_weak.group(0)})"

    return None


def passes_citation_floor(cand: dict[str, Any]) -> bool:
    """Drop uncited older fringe papers (>2 years old with <5 citations) before spending LLM tokens."""
    if cand.get("classic_role"):
        return True
    journal_str = str(cand.get("journal") or "")
    m_yr = re.search(r"(20\d{2})", journal_str)
    cited = int(cand.get("citedCount") or 0)
    if m_yr:
        pub_year = int(m_yr.group(1))
        cur_year = datetime.now(timezone.utc).year
        if pub_year <= cur_year - 2 and cited < 5:
            return False
    return True


def atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.chmod(tmp_name, 0o644)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def load_ledger() -> dict[str, Any]:
    if LEDGER_PATH.is_file():
        try:
            data = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "entries" in data:
                return data
        except Exception:
            pass
    return {"schemaVersion": 1, "updatedAt": now_iso(), "entries": {}}


def save_ledger(ledger: dict[str, Any]) -> None:
    ledger["updatedAt"] = now_iso()
    atomic_write_json(LEDGER_PATH, ledger)


def load_cards_pack() -> list[dict[str, Any]]:
    if CARDS_PACK_PATH.is_file():
        try:
            data = json.loads(CARDS_PACK_PATH.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
        except Exception:
            pass
    return []


def build_deepseek_prompt(paper: dict[str, Any], recent_headlines: list[str]) -> str:
    # Fix Bug 1: take [:20] (Top-20 highest similarity), NOT [-20:]!
    recent_block = "\n".join(f"- {h}" for h in recent_headlines[:20]) or "(暂无)"
    return f"""你是把硬核科学实验讲成「3秒吸睛、直接亮底牌的大白话微卡片」译者。

【遮结果盲测 · 一票否决（pass: false）】
1. **防常识废话门**：先遮住论文结果只看动作（填 `trivial_guess`）。如果普通人凭常识猜一句“大概更好/更多/更差”就已经说尽了这篇论文的结论（例如“睡前看发光屏晚睡”、“大份装多吃”、“电动牙刷少菌斑”），一律判 `pass: false`！
   只有具备以下至少一种**非平凡信息结构**才放行：① 胜负随时间或任务换边；② 主观感觉与实测表现背离；③ 两个常被混为一谈的结局分离（一个变、一个不变）；④ 出现可定位的趋缓平台或代价边界；⑤ 把常捆绑的混杂因素单独拆开对照；⑥ 常见做法在公平对照中翻车。
2. 住院重症/手术/植入物/处方药/慢病门诊管理/心理量表信效度验证论文，或纯生僻化验指标无日常可感知结局，或组间差值微弱（如 `84.98% vs 82.11%`、`d<0.25`），或与下方「最相近已有标题」同问题同向重复 → `pass: false`。

【去八股、去说教、破冒号疲劳铁律】
1. **禁用学术八股与统计符号**：严禁出现 `PubMed/EMBASE/Cochrane`、`随机效应模型`、`效应量`、`标准差单位`、`±`、`95%CI`、`p=0.01`、`g=`、`SMD`、`RR=`、`HR=`、`HOMA-IR`！（若原Meta摘要只给标准化效应量如 `g=0.65`，禁止直译成“0.65个效应量”，直接译为“中等幅度提升/大幅改善”，保留真实篇数、人数、时间或百分比）。
2. **禁用说教与卖关子标题党**：严禁出现 `白练/更实用/改做/别做/别用/建议你/你应该/首选`；**标题严禁用问号 `?`/`？`、严禁用冒号 `：`/`:`、严禁用“为何不同/结果意外”卖关子**——用逗号或自然连贯短句直接亮出谁和谁比、结果差在哪！
3. **四种亮底牌标题句式 `h`（不用冒号，自然嵌合主谓宾对比）**：
   - `"D"` 双结局分离：如 `"冷水澡组自报病假少29%，实际生病天数没看出差别"`
   - `"P"` 同尺直列：如 `"同吃100克面包，配水时血糖41分钟见顶，配柠檬汁延到78分钟"`
   - `"T"` 前后分段：如 `"首周补肌酸去脂体重多涨半公斤，随后练12周两组都涨约2公斤"`
   - `"B"` 区间边界：如 `"步数与较低死亡风险的关联在60岁以上约6千至8千步趋缓，年轻人群约8千至1万步"`
4. **`怎么测的`（`methodText`）禁止千篇一律“汇总XX项/XX名受试者”开头**：第一句直接写实验动作**“什么保持一样，什么被改变”**（如 `"同一批人轮流把面包配水、红茶或柠檬汁，连续3小时测指尖血糖"` 或 `"照常洗澡的一组作对照，另外三组在热水澡末尾加冲30至90秒冷水连做30天"`）。

【受控四短码约束（零漂移）】
- `a`：1-2个动作码，只能从 {json.dumps(ACTION_CODES, ensure_ascii=False)} 的键名中选；
- `o`：1-2个结局码（主结局放第1个），只能从 {json.dumps(OUTCOME_CODES, ensure_ascii=False)} 的键名中选；
- `k`：简短英文下划线具体问题键（格式 `动作_结局_细分问题`，如 `sitbreak_glu_postprandial`）；
- `h`：`"D"` / `"P"` / `"T"` / `"B"` 四选一；
- `underlyingObservational`：若该文（含Meta）底层全为观察性队列而非随机干预试验，填 `true`，否则 `false`。

【最相近20条已收录标题】
{recent_block}

【英文论文原文】
Title: {paper['enTitle']}
Journal: {paper['journal']} | Cited: {paper['citedCount']}
Abstract: {paper['enAbstract']}

严格输出 JSON 对象：
{{
  "trivial_guess": "遮住结果普通人凭常识会猜什么",
  "nontrivial_delta": "原文真正区分出的反常识增量",
  "meets_mcid": true/false,
  "pass": true/false,
  "reject_reason": "若pass=false简述原因，否则留空",
  "studyDesign": "荟萃分析/系统评价/随机对照/交叉试验/观察队列/动物/机制",
  "underlyingObservational": false,
  "sampleSize": 0,
  "studyCount": 0,
  "popCategory": "常规成人/运动训练者/超重/亚健康/中老年/特种/极限环境/动物/细胞",
  "popBadge": "<=12字人群标",
  "adverseReported": false,
  "a": ["m_..."],
  "o": ["BP"],
  "k": "action_outcome_focus",
  "h": "D/P/T/B",
  "headline": "<=35汉字无句号无问号亮底牌标题",
  "methodText": "<=62汉字动作切入的怎么测的",
  "resultText": "<=78汉字直观结果反差",
  "tags": ["#..."]
}}"""


def parse_json_content(raw_content: str) -> dict[str, Any]:
    cleaned = re.sub(r"<[|｜][^|｜>]+[|｜]>", "", raw_content or "")
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned.strip(), flags=re.I)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            return json.loads(cleaned[start : end + 1])
        raise


def call_deepseek(api_key: str, messages: list[dict[str, str]]) -> dict[str, Any]:
    last_err: Exception | None = None
    for attempt in range(4):
        try:
            resp = http_post_json(
                "https://api.deepseek.com/chat/completions",
                {
                    "model": "deepseek-chat",
                    "messages": messages,
                    "response_format": {"type": "json_object"},
                    "temperature": 0.2,
                },
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=45,
            )
            content = resp["choices"][0]["message"]["content"]
            return parse_json_content(content)
        except Exception as exc:
            last_err = exc
            msg = str(exc)
            if "401" in msg or "Authentication Fails" in msg or "402" in msg or "Insufficient Balance" in msg:
                raise
            if attempt < 3:
                time.sleep(2 ** (attempt + 1))
    raise RuntimeError(f"DeepSeek call failed after retries: {last_err}")


def _extract_cached_vec(entry: Any) -> list[float] | None:
    if isinstance(entry, list) and entry:
        return entry
    if isinstance(entry, dict) and isinstance(entry.get("v"), list):
        return entry["v"]
    return None


def _card_embed_text_and_hash(c: dict[str, Any]) -> tuple[str, str]:
    txt = (
        f"{c.get('enTitle', '')}\n{c.get('headline', '')}\n"
        f"{c.get('methodText') or c.get('protocol', '')}\n"
        f"{c.get('resultText', '')}\n{c.get('enAbstract', '')[:380]}"
    )
    digest = hashlib.sha256(txt.encode("utf-8")).hexdigest()[:12]
    return txt, digest


def select_similar_cards(
    paper: dict[str, Any],
    all_cards: list[dict[str, Any]],
    dom_tags: list[str],
    limit: int = 20,
) -> list[str]:
    """Recall most similar existing cards via local nomic-embed-text cosine similarity (keyword fallback)."""
    if not all_cards:
        return []
    try:
        import numpy as np

        query_text = f"{paper.get('enTitle', '')}\n{paper.get('enAbstract', '')[:380]}"
        q_vec = fetch_ollama_embedding(query_text)
        raw_cache = load_embeddings_cache()
        if q_vec is not None and len(raw_cache) >= min(len(all_cards), 5):
            q_arr = np.asarray(q_vec, dtype=np.float32)
            scored_vec: list[tuple[float, str]] = []
            for c in all_cards:
                c_vec = _extract_cached_vec(raw_cache.get(c["id"]))
                if not c_vec:
                    continue
                sim = float(np.dot(q_arr, np.asarray(c_vec, dtype=np.float32)))
                summary = f"[{c.get('tier')}|k={c.get('k','')}] {c.get('headline')}"
                scored_vec.append((sim, summary))
            if scored_vec:
                scored_vec.sort(key=lambda x: x[0], reverse=True)
                return [item[1] for item in scored_vec[:limit]]
    except Exception:
        pass

    stop = {
        "the", "and", "for", "with", "from", "into", "that", "this", "study",
        "trial", "randomized", "controlled", "effect", "effects", "systematic",
        "review", "meta", "analysis", "adults", "healthy", "human", "humans",
    }
    query_words = {
        w for w in re.findall(r"[a-z0-9]{3,}", (paper.get("enTitle", "") + " " + paper.get("enAbstract", "")[:240]).lower())
        if w not in stop
    }
    dom_tag_set = set(dom_tags)
    scored: list[tuple[float, int, str]] = []
    for idx, c in enumerate(all_cards):
        c_tags = set(c.get("tags") or [])
        tag_bonus = 2.0 if (c_tags & dom_tag_set) else 0.0
        title_words = {w for w in re.findall(r"[a-z0-9]{3,}", (c.get("enTitle", "")).lower()) if w not in stop}
        overlap = len(query_words & title_words)
        if tag_bonus == 0.0 and overlap == 0:
            continue
        score = tag_bonus + overlap * 1.5 + (idx / max(len(all_cards), 1)) * 0.5
        summary = f"[{c.get('tier')}] {c.get('headline')} (方案:{c.get('protocol')})"
        scored.append((score, idx, summary))

    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [item[2] for item in scored[:limit]]


def load_embeddings_cache() -> dict[str, list[float]]:
    if EMBEDDINGS_CACHE_PATH.is_file():
        try:
            data = json.loads(EMBEDDINGS_CACHE_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def fetch_ollama_embedding(text: str) -> list[float] | None:
    import numpy as np

    payload = {"model": OLLAMA_EMBED_MODEL, "prompt": text[:1500]}
    for attempt in range(2):
        try:
            resp = http_post_json(OLLAMA_EMBED_URL, payload, timeout=15)
            vec = resp.get("embedding")
            if isinstance(vec, list) and len(vec) > 0:
                arr = np.asarray(vec, dtype=np.float32)
                norm = float(np.linalg.norm(arr))
                if norm > 0:
                    arr = arr / norm
                return [round(float(x), 6) for x in arr.tolist()]
        except Exception:
            if attempt == 0:
                time.sleep(0.3)
    return None


def get_card_embeddings(cards: list[dict[str, Any]]) -> dict[str, list[float]]:
    raw_cache = load_embeddings_cache()
    missing: list[tuple[dict[str, Any], str, str]] = []
    out_vecs: dict[str, list[float]] = {}

    for c in cards:
        cid = c.get("id")
        if not cid:
            continue
        txt, h = _card_embed_text_and_hash(c)
        entry = raw_cache.get(cid)
        if isinstance(entry, dict) and entry.get("h") == h and isinstance(entry.get("v"), list):
            out_vecs[cid] = entry["v"]
        else:
            missing.append((c, txt, h))

    if missing:
        print(f"[embed] Computing hash-verified nomic-embed-text embeddings for {len(missing)} card(s)...", flush=True)

        def worker(item: tuple[dict[str, Any], str, str]) -> tuple[str, str, list[float] | None]:
            c, txt, h = item
            return c["id"], h, fetch_ollama_embedding(txt)

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
            for cid, h, vec in executor.map(worker, missing):
                if vec is not None:
                    raw_cache[cid] = {"h": h, "v": vec}
                    out_vecs[cid] = vec
        RAW_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        atomic_write_json(EMBEDDINGS_CACHE_PATH, raw_cache)
    return out_vecs


def _has_all_terms(txt: str, *groups: str) -> bool:
    for g in groups:
        alts = [x.strip().lower() for x in g.split("|") if x.strip()]
        if alts and not any(a in txt for a in alts):
            return False
    return True


CONFLICT_AXIS_PAIRS = [
    # 5 Physiological Antagonism / Interference Axes (tightened with controlled action/outcome codes)
    (
        "cold_vs_hypertrophy",
        "antagonism",
        lambda c, txt, tags: ("m_cold" in (c.get("a") or [])) and ("#冷热暴露" in tags) and ("冷水" in txt or "冷疗" in txt or "cold water" in txt or "cryotherapy" in txt),
        lambda c, txt, tags: ("#力量抗阻" in tags) and (("m_lift" in (c.get("a") or [])) or ("m_ecc" in (c.get("a") or []))) and ("增肌" in txt or "肌肥大" in txt or "hypertrophy" in txt or "瘦体重" in txt),
    ),
    (
        "caffeine_vs_sleep",
        "antagonism",
        lambda c, txt, tags: ("m_caff" in (c.get("a") or [])) and ("漱口" not in txt and "mouth rinse" not in txt) and ("SLP" not in (c.get("o") or [])),
        lambda c, txt, tags: ("SLP" in (c.get("o") or [])) and ("入睡" in txt or "深睡" in txt or "总睡眠" in txt or "慢波" in txt),
    ),
    (
        "fiber_gel_vs_supplements",
        "antagonism",
        lambda c, txt, tags: ("psyllium" in txt or "洋车前子" in txt or "viscous" in txt or "凝胶纤维" in txt),
        lambda c, txt, tags: ("#补剂摄入" in tags) and any(x in (c.get("a") or []) for x in ("m_crea", "m_micro")) and ("漱口" not in txt),
    ),
    (
        "high_dose_gi_tolerance",
        "antagonism",
        lambda c, txt, tags: ("0.35 g/kg" in txt or "0.35g/kg" in txt or "20 g/d" in txt or "20g/d" in txt or "冲击期" in txt),
        lambda c, txt, tags: ("magnesium" in txt or "镁" in txt or "psyllium" in txt or "洋车前子" in txt),
    ),
    (
        "fasting_vs_heavy_rt",
        "antagonism",
        lambda c, txt, tags: ("m_tre" in (c.get("a") or [])) and ("限时进食" in txt or "断食" in txt or "禁食" in txt or "time-restricted" in txt),
        lambda c, txt, tags: ("#力量抗阻" in tags) and ("m_lift" in (c.get("a") or [])) and ("增肌" in txt or "1rm" in txt or "组数" in txt or "瘦体重" in txt),
    ),
    # 7 High-Precision Cross-Domain Boundary Axes (covering all 8 domains: #认知专注, #用眼体态, #饮食策略, #睡眠恢复, #冷热暴露, #补剂摄入, #心肺耐力, #力量抗阻)
    (
        "light_schedule",
        "boundary",
        lambda c, txt, tags: ("m_light" in (c.get("a") or [])) and any(o in (c.get("o") or []) for o in ("VIG", "TSK", "ATT")) and _has_all_terms(txt, "傍晚|晚间|夜班", "照光|蓝光|强光"),
        lambda c, txt, tags: ("m_light" in (c.get("a") or [])) and ("SLP" in (c.get("o") or []) or "CLK" in (c.get("o") or [])) and _has_all_terms(txt, "去蓝光|琥珀|褪黑素|入睡"),
    ),
    (
        "retr_transfer",
        "boundary",
        lambda c, txt, tags: ("m_retr" in (c.get("a") or [])) and ("MEM" in (c.get("o") or [])) and _has_all_terms(txt, "重读|多读", "天|周"),
        lambda c, txt, tags: ("m_retr" in (c.get("a") or [])) and _has_all_terms(txt, "传递推理|推理", "前提"),
    ),
    (
        "screen_breaks",
        "boundary",
        lambda c, txt, tags: ("m_eye" in (c.get("a") or [])) and any(o in (c.get("o") or []) for o in ("VIG", "SEN", "ORA")) and _has_all_terms(txt, "电脑|屏幕|笔记本", "泪膜|闪烁|眨眼"),
        lambda c, txt, tags: ("m_eye" in (c.get("a") or [])) and any(o in (c.get("o") or []) for o in ("VIG", "SEN")) and _has_all_terms(txt, "20-20-20|休息提醒", "泪膜"),
    ),
    (
        "oat_comparator",
        "boundary",
        lambda c, txt, tags: ("m_fiber" in (c.get("a") or [])) and ("GLU" in (c.get("o") or [])) and _has_all_terms(txt, "燕麦", "饮料"),
        lambda c, txt, tags: ("m_fiber" in (c.get("a") or [])) and ("GLU" in (c.get("o") or [])) and _has_all_terms(txt, "燕麦", "黏度|燕麦粥"),
    ),
    (
        "cooling_phase",
        "boundary",
        lambda c, txt, tags: ("m_cold" in (c.get("a") or [])) and any(o in (c.get("o") or []) for o in ("THM", "END")) and _has_all_terms(txt, "运动前|预冷", "降温|热环境"),
        lambda c, txt, tags: ("m_cold" in (c.get("a") or [])) and ("THM" in (c.get("o") or [])) and _has_all_terms(txt, "运动后", "被动恢复|降温速率"),
    ),
    (
        "creatine_baseline",
        "boundary",
        lambda c, txt, tags: ("m_crea" in (c.get("a") or [])) and ("BOD" in (c.get("o") or [])) and _has_all_terms(txt, "瘦体重|去脂体重", "7天|首周"),
        lambda c, txt, tags: ("m_crea" in (c.get("a") or [])) and ("BOD" in (c.get("o") or [])) and _has_all_terms(txt, "瘦体重|去脂体重", "8周|12周|素食"),
    ),
    (
        "ihg_ambulatory",
        "boundary",
        lambda c, txt, tags: ("m_iso" in (c.get("a") or [])) and ("BP" in (c.get("o") or [])) and _has_all_terms(txt, "握力", "静坐"),
        lambda c, txt, tags: ("m_iso" in (c.get("a") or [])) and ("BP" in (c.get("o") or [])) and _has_all_terms(txt, "静蹲|等长", "收缩压"),
    ),
]


CURATED_FOIL_SEEDS: list[tuple[str, str]] = [
    ("APO_DC615B581A", "APO_72212D79D5"),
    ("APO_076452E81F", "APO_341AA794DD"),
    ("APO_F67F3A4861", "APO_1A6E4884BB"),
    ("APO_8225BB2361", "APO_0B0221C180"),
    ("APO_5D5482791A", "APO_0DC73985E8"),
    ("APO_0158DE24DB", "APO_A60FAB1D0C"),
    ("APO_5C3660B81A", "APO_4637661ECF"),
    ("APO_97727885A3", "APO_9D4E43206A"),
    ("APO_C07998D015", "APO_E4068A52A2"),
    ("APO_E618744D61", "APO_72212D79D5"),
    ("APO_8DC571DDF6", "APO_1E915E9918"),
]


def _load_foil_cache() -> dict[str, Any]:
    if FOIL_CACHE_PATH.is_file():
        try:
            data = json.loads(FOIL_CACHE_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def _attach_cached_foils(cards: list[dict[str, Any]], foil_cache: dict[str, Any]) -> int:
    card_map = {c["id"]: c for c in cards}
    hashes = {c["id"]: _card_embed_text_and_hash(c)[1] for c in cards}
    accepted: list[tuple[float, str, str, str, str, str]] = []

    for key, rec in foil_cache.items():
        if not isinstance(rec, dict) or not rec.get("accept"):
            continue
        ida, idb = rec.get("idA", ""), rec.get("idB", "")
        if ida not in card_map or idb not in card_map or ida == idb:
            continue
        if rec.get("hashA") != hashes[ida] or rec.get("hashB") != hashes[idb]:
            continue
        rel = str(rec.get("rel") or "").strip()
        cap_ab = str(rec.get("captionAtoB") or "").strip()[:30]
        cap_ba = str(rec.get("captionBtoA") or "").strip()[:30]
        if rel not in FOIL_REL_SET or not cap_ab or not cap_ba:
            continue
        if FORBIDDEN_OPINION_RX.search(cap_ab + " " + cap_ba) or FORBIDDEN_ACADEMIC_JARGON_RX.search(cap_ab + " " + cap_ba):
            continue
        score = float(rec.get("score") or 0.8)
        accepted.append((score, ida, idb, rel, cap_ab, cap_ba))

    accepted.sort(key=lambda x: (-x[0], x[1], x[2]))
    foils_by_id: dict[str, list[dict[str, str]]] = {c["id"]: [] for c in cards}
    for _, ida, idb, rel, cap_ab, cap_ba in accepted:
        fa = foils_by_id[ida]
        fb = foils_by_id[idb]
        if len(fa) >= 2 or len(fb) >= 2:
            continue
        if any(x["withId"] == idb for x in fa):
            continue
        # Prefer diverse relation types if a card already has 1 foil
        if len(fa) == 1 and fa[0]["rel"] == rel and score < 0.92:
            continue
        if len(fb) == 1 and fb[0]["rel"] == rel and score < 0.92:
            continue
        fa.append({"withId": idb, "rel": rel, "caption": cap_ab})
        fb.append({"withId": ida, "rel": rel, "caption": cap_ba})

    pair_cnt = 0
    for c in cards:
        c["foils"] = foils_by_id[c["id"]]
        pair_cnt += len(c["foils"])
    return pair_cnt // 2


def build_foil_judge_prompt(ca: dict[str, Any], cb: dict[str, Any]) -> str:
    return f"""你是严苛的循证文献对比核查员。请基于两篇论文的英文原始摘要，判断卡 A 与卡 B 是否构成**真正有信息增量的「正反/边界对台戏」对照对**（而非同向重复或牵强硬凑）。

【何时判 `accept: true`（必须满足其一，且双方摘要有直接结果原文支撑）】
- `"同终点分歧"`：同一动作对同一结局，一篇显著有效而另一篇未见显著差异或方向相反（注：未达显著对比显著有效只能标“同终点分歧”，禁夸大为反转）；
- `"长短期分化"`：短期即时收益明确，但长期周期呈现削弱、衰减或反向代价（如单次冷水浴减酸痛 vs 12周冷水浴抑增肌；午睡10分钟即刻清醒 vs 30分钟刚醒睡眠惯性）；
- `"剂量时窗"`：笼统效应与具体剂量/截止时间窗分化（如咖啡因总体减睡45分钟 vs 100mg无影响而400mg提前12小时仍延迟入睡）；
- `"人群条件差异"`：不同人群基线或伴随条件下结果分化（如素食者补肌酸提记忆 vs 杂食者无差；单纯限窗掉重 vs 配合抗阻保瘦体重）；
- `"测量分化"`：主观自评改善与客观仪器指标未变，或诊室/动态不同测量方式结果分化；
- `"任务边界"`：对记忆/发散等某类任务提升，但对推理/收敛等相邻任务无益或下降；
- `"对照组差异"`：因参照物不同导致结论表面反差（如燕麦饮料对比无燕麦降糖 vs 不同黏度燕麦粥之间无额外降糖）；
- `"同动作异结局"`：读者极易把动作 A 的甲结局外推成乙结局，而另一篇恰恰测出乙结局不同（如冷水澡病假少但生病天数未变 vs 抗阻增肌受抑）。

【何时一票否决 `accept: false`】
- 两篇只是同方向互相印证、换个数字说同一件事 → `false`！
- 两篇虽然动作相同但测的是毫无误读关联的两个独立指标，拼在一起没有认知反差 → `false`！

【卡 A（{ca['id']}｜{ca['tier']}｜{ca.get('designBadge','')}）】
中文标题：{ca['headline']}
怎么测：{ca['methodText']}
结果：{ca['resultText']}
Abstract A: {ca['enAbstract']}

【卡 B（{cb['id']}｜{cb['tier']}｜{cb.get('designBadge','')}）】
中文标题：{cb['headline']}
怎么测：{cb['methodText']}
结果：{cb['resultText']}
Abstract B: {cb['enAbstract']}

严格输出 JSON：
{{
  "accept": true/false,
  "rel": "从 {json.dumps(list(FOIL_RELATIONS), ensure_ascii=False)} 精确选1或留空",
  "aQuote": "Abstract A 中支撑对比的英文原句片段(8-25词)",
  "bQuote": "Abstract B 中支撑对比的英文原句片段(8-25词)",
  "captionAtoB": "展示在卡A底部的一句话客观对照提示(<=26字，无冒号无句号无建议词，直述卡B测出了什么不同边界)",
  "captionBtoA": "展示在卡B底部的一句话客观对照提示(<=26字，无冒号无句号无建议词，直述卡A测出了什么不同边界)",
  "confidence": 0.0
}}"""


def build_foil_pairs(max_candidates: int = 210) -> int:
    """Mine high-precision bidirectional counter-evidence / boundary foil pairs across all cards."""
    import numpy as np

    api_key = get_deepseek_key()
    if not api_key:
        print("ERROR: DEEPSEEK_API_KEY missing")
        return 1

    cards = load_cards_pack()
    if not cards:
        return 1

    emb_cache = get_card_embeddings(cards)
    card_map = {c["id"]: c for c in cards}
    idx_by_id = {c["id"]: i for i, c in enumerate(cards)}
    hashes = {c["id"]: _card_embed_text_and_hash(c)[1] for c in cards}
    mat = np.asarray([emb_cache[c["id"]] for c in cards], dtype=np.float32)
    sim_mat = mat @ mat.T

    cand_scores: dict[tuple[str, str], float] = {}

    def add_cand(id1: str, id2: str, score: float) -> None:
        if id1 == id2 or id1 not in card_map or id2 not in card_map:
            return
        c1, c2 = card_map[id1], card_map[id2]
        if (c1.get("doi") and c1.get("doi") == c2.get("doi")) or (c1.get("pmid") and c1.get("pmid") == c2.get("pmid")):
            return
        pair = (id1, id2) if id1 < id2 else (id2, id1)
        if score > cand_scores.get(pair, -1.0):
            cand_scores[pair] = score

    # 1. Seed curated verified pairs with top priority
    for ida, idb in CURATED_FOIL_SEEDS:
        add_cand(ida, idb, 1.5)

    # 2. Systematic recall across all 636 cards: same-action/same-outcome & same-action/divergent-outcome
    subj_outcomes = {"PAI", "VIG", "APP", "MET", "EMO", "PAR"}
    obj_outcomes = {"STR", "BOD", "SLP", "INT", "MEM", "SEN", "BP", "GLU", "END", "ILL"}

    for i, ca in enumerate(cards):
        ai = set(ca.get("a") or [])
        oi = set(ca.get("o") or [])
        same_ao_hits: list[tuple[float, str]] = []
        split_o_hits: list[tuple[float, str]] = []
        for j, cb in enumerate(cards):
            if i == j:
                continue
            cs = float(sim_mat[i, j])
            if cs < 0.56 or cs > 0.905:
                continue
            aj = set(cb.get("a") or [])
            oj = set(cb.get("o") or [])
            if not (ai & aj):
                continue
            if oi & oj:
                same_ao_hits.append((cs, cb["id"]))
            elif ((oi & subj_outcomes and oj & obj_outcomes) or (oj & subj_outcomes and oi & obj_outcomes)) and cs >= 0.63:
                split_o_hits.append((cs + 0.03, cb["id"]))

        same_ao_hits.sort(reverse=True)
        split_o_hits.sort(reverse=True)
        for sc, bid in same_ao_hits[:3]:
            add_cand(ca["id"], bid, sc + 0.08)
        for sc, bid in split_o_hits[:2]:
            add_cand(ca["id"], bid, sc + 0.05)

    sorted_pairs = sorted(cand_scores.items(), key=lambda x: x[1], reverse=True)[:max_candidates]
    foil_cache = _load_foil_cache()
    todo: list[tuple[str, str, float]] = []
    for (ida, idb), sc in sorted_pairs:
        ckey = f"{ida}__{idb}"
        cached = foil_cache.get(ckey)
        if isinstance(cached, dict) and cached.get("hashA") == hashes[ida] and cached.get("hashB") == hashes[idb]:
            continue
        todo.append((ida, idb, sc))

    print(f"[build-foils] Evaluating {len(todo)} uncached candidate pairs (total_recalled={len(sorted_pairs)})...", flush=True)
    lock = threading.Lock()

    def judge_one(item: tuple[str, str, float]) -> None:
        ida, idb, sc = item
        ca, cb = card_map[ida], card_map[idb]
        res = call_deepseek(api_key, [{"role": "user", "content": build_foil_judge_prompt(ca, cb)}])
        accept = bool(res.get("accept"))
        rel = str(res.get("rel") or "").strip()
        aq = str(res.get("aQuote") or "").strip().lower()
        bq = str(res.get("bQuote") or "").strip().lower()
        cap_ab = str(res.get("captionAtoB") or "").strip().rstrip("。.").replace("：", "，").replace(":", "，")
        cap_ba = str(res.get("captionBtoA") or "").strip().rstrip("。.").replace("：", "，").replace(":", "，")
        conf = float(res.get("confidence") or 0.8)

        # Verify quotes anchor to respective English abstracts (prevent hallucinated links)
        abs_a_low = (ca.get("enAbstract") or "").lower()
        abs_b_low = (cb.get("enAbstract") or "").lower()
        aq_words = re.findall(r"[a-z0-9]+", aq)
        bq_words = re.findall(r"[a-z0-9]+", bq)
        aq_ok = len(aq_words) >= 3 and " ".join(aq_words[:4]) in re.sub(r"[^a-z0-9]+", " ", abs_a_low)
        bq_ok = len(bq_words) >= 3 and " ".join(bq_words[:4]) in re.sub(r"[^a-z0-9]+", " ", abs_b_low)

        if not (accept and rel in FOIL_REL_SET and cap_ab and cap_ba and aq_ok and bq_ok):
            accept = False

        entry = {
            "idA": ida,
            "idB": idb,
            "hashA": hashes[ida],
            "hashB": hashes[idb],
            "accept": accept,
            "rel": rel if accept else "",
            "captionAtoB": cap_ab[:30] if accept else "",
            "captionBtoA": cap_ba[:30] if accept else "",
            "score": round((1.2 if (ida, idb) in CURATED_FOIL_SEEDS or (idb, ida) in CURATED_FOIL_SEEDS else sc) * 0.5 + conf * 0.5, 4),
        }
        with lock:
            foil_cache[f"{ida}__{idb}"] = entry
            if accept:
                print(f"  [+foil {rel}] {ida} <-> {idb} | {cap_ab}", flush=True)

    if todo:
        with concurrent.futures.ThreadPoolExecutor(max_workers=14) as ex:
            for fut in [ex.submit(judge_one, it) for it in todo]:
                fut.result()
        RAW_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        atomic_write_json(FOIL_CACHE_PATH, foil_cache)

    return enrich_pack_graph()


def enrich_pack_graph() -> int:
    """Compute Top-5 Item-KNN similarIds, 12-axis conflict/boundary graph, and cached symmetric foil pairs."""
    import numpy as np

    cards = load_cards_pack()
    if not cards:
        print(f"[enrich-graph] No cards found at {CARDS_PACK_PATH}")
        return 1

    emb_cache = get_card_embeddings(cards)
    valid_indices = [i for i, c in enumerate(cards) if c.get("id") in emb_cache]
    if len(valid_indices) >= 2:
        mat = np.asarray([emb_cache[cards[i]["id"]] for i in valid_indices], dtype=np.float32)
        sim_mat = mat @ mat.T
        for row_idx, card_idx in enumerate(valid_indices):
            sims = sim_mat[row_idx].copy()
            sims[row_idx] = -2.0
            top_k = np.argsort(sims)[::-1][:5]
            cards[card_idx]["similarIds"] = [cards[valid_indices[j]]["id"] for j in top_k]
    else:
        for c in cards:
            c.setdefault("similarIds", [])

    # Build offline pairwise 12-axis conflict & boundary graph keyed by (withId, axis)
    card_texts = [
        (
            c,
            f"{c.get('headline', '')} {c.get('methodText', c.get('protocol', ''))} {c.get('resultText', '')} {c.get('enTitle', '')}".lower(),
            set(c.get("tags") or []),
        )
        for c in cards
    ]

    conflicts_by_id: dict[str, dict[tuple[str, str], dict[str, str]]] = {c["id"]: {} for c in cards}
    for axis, kind, pred_a, pred_b in CONFLICT_AXIS_PAIRS:
        group_a = [c for c, txt, tags in card_texts if pred_a(c, txt, tags)]
        group_b = [c for c, txt, tags in card_texts if pred_b(c, txt, tags)]
        for ca in group_a:
            for cb in group_b:
                if ca["id"] == cb["id"]:
                    continue
                conflicts_by_id[ca["id"]][(cb["id"], axis)] = {"withId": cb["id"], "axis": axis, "kind": kind}
                conflicts_by_id[cb["id"]][(ca["id"], axis)] = {"withId": ca["id"], "axis": axis, "kind": kind}

    total_edges = 0
    for c in cards:
        edge_list = list(conflicts_by_id[c["id"]].values())
        c["conflicts"] = edge_list
        total_edges += len(edge_list)

    foil_pairs_cnt = _attach_cached_foils(cards, _load_foil_cache())

    atomic_write_json(CARDS_PACK_PATH, cards)
    print(
        f"[enrich-graph] Enriched {len(cards)} cards with Top-5 similarIds, "
        f"{total_edges // 2} conflict/boundary edges, and {foil_pairs_cnt} symmetric foil pairs -> {CARDS_PACK_PATH}",
        flush=True,
    )
    return 0


def assemble_porter_card(paper: dict[str, Any], obj: dict[str, Any], dom_tags: list[str]) -> dict[str, Any]:
    s_design = str(obj.get("studyDesign") or "随机对照").strip()
    try:
        sample_n = max(0, int(obj.get("sampleSize") or 0))
    except (ValueError, TypeError):
        sample_n = 0
    try:
        study_k = max(0, int(obj.get("studyCount") or 0))
    except (ValueError, TypeError):
        study_k = 0

    pop_cat = str(obj.get("popCategory") or "常规成人").strip()
    pop_badge = str(obj.get("popBadge") or pop_cat).strip()[:14] or pop_cat[:12]
    adv_rep = bool(obj.get("adverseReported"))
    under_obs = bool(obj.get("underlyingObservational"))

    lane, design_badge, norm_pop_cat, caveat_note = assign_objective_lane(
        paper, s_design, sample_n, study_k, pop_cat, adv_rep, underlying_observational=under_obs
    )
    hl = str(obj.get("headline") or "").strip().rstrip("。.")
    m_txt = str(obj.get("methodText") or "").strip().rstrip("。")
    r_txt = str(obj.get("resultText") or "").strip().rstrip("。")

    raw_a = [str(x).strip() for x in (obj.get("a") or []) if str(x).strip() in ACTION_CODE_SET][:2]
    if not raw_a:
        raw_a = ["m_lift"]
    raw_o = [str(x).strip() for x in (obj.get("o") or []) if str(x).strip() in OUTCOME_CODE_SET][:2]
    if not raw_o:
        raw_o = ["TSK"]
    hook_h = str(obj.get("h") or "P").strip().upper()
    if hook_h not in HOOK_STYLES:
        hook_h = "P"
    raw_k = re.sub(r"[^a-z0-9_]+", "_", str(obj.get("k") or f"{raw_a[0]}_{raw_o[0].lower()}").strip().lower()).strip("_")[:46]
    if not raw_k:
        raw_k = f"{raw_a[0]}_{raw_o[0].lower()}"

    sample_badge = f"{pop_badge[:8]}·{design_badge}"[:20]
    subj_str = f"{pop_badge}" + (f"(N={sample_n})" if sample_n > 0 else "")
    tags = [t for t in (obj.get("tags") or []) if t in ALLOWED_TAG_SET][:2] or dom_tags[:1]

    base = {
        "id": paper.get("id") or make_card_id(paper),
        "pmid": paper.get("pmid", ""),
        "doi": paper.get("doi", ""),
        "tier": lane,
        "lane": lane,
        "designBadge": design_badge,
        "popCategory": norm_pop_cat,
        "popBadge": pop_badge,
        "adverseReported": adv_rep,
        "a": raw_a,
        "o": raw_o,
        "k": raw_k,
        "h": hook_h,
        "methodText": m_txt,
        "resultText": r_txt,
        "caveatNote": caveat_note,
        "sampleBadge": sample_badge,
        "headline": hl,
        "subject": subj_str[:28],
        "protocol": m_txt[:38],
        "boundary": caveat_note[:38],
        "tags": tags,
        "journal": paper.get("journal", "Journal"),
        "citedCount": int(paper.get("citedCount") or 0),
        "isOpenAccess": bool(paper.get("isOpenAccess")),
        "doiUrl": paper.get("doiUrl", ""),
        "enTitle": paper.get("enTitle", ""),
        "enAuthors": paper.get("enAuthors", "Unknown"),
        "enAbstract": paper.get("enAbstract", ""),
        "comments": [],
    }
    if paper.get("supportingRefs"):
        base["supportingRefs"] = paper["supportingRefs"]
    if paper.get("mergedFromIds"):
        base["mergedFromIds"] = paper["mergedFromIds"]
    return base


def distill_with_deepseek(
    api_key: str,
    paper: dict[str, Any],
    similar_headlines: list[str],
    dom_tags: list[str],
) -> tuple[bool, dict[str, Any] | str]:
    if not has_quantitative_results(paper.get("enAbstract") or ""):
        return False, "qualitative_abstract_no_numbers"

    messages = [{"role": "user", "content": build_deepseek_prompt(paper, similar_headlines)}]
    result = call_deepseek(api_key, messages)
    if not result.get("pass") or result.get("meets_mcid") is False:
        return False, str(result.get("reject_reason") or f"below_mcid ({result.get('effect_summary', '')})")

    card = assemble_porter_card(paper, result, dom_tags)
    trivial_hit = check_trivial_card_heuristics(card)
    if trivial_hit:
        return False, f"deterministic_mcid_gate: {trivial_hit}"
    errs = validate_card(card)
    for _ in range(2):
        if not errs:
            return True, card
        messages.append({"role": "assistant", "content": json.dumps(result, ensure_ascii=False)})
        messages.append(
            {
                "role": "user",
                "content": (
                    "以下客观校验未通过，请严格删除主观建议词、核对原文数字并压缩字数后重新输出完整 JSON：\n"
                    + "\n".join(f"- {e}" for e in errs)
                ),
            }
        )
        result = call_deepseek(api_key, messages)
        if not result.get("pass", True) or result.get("meets_mcid") is False:
            return False, str(result.get("reject_reason") or "rejected_after_retry")
        card = assemble_porter_card(paper, result, dom_tags)
        trivial_hit = check_trivial_card_heuristics(card)
        if trivial_hit:
            return False, f"deterministic_mcid_gate: {trivial_hit}"
        errs = validate_card(card)

    if errs:
        return False, f"validation_failed: {'; '.join(errs)}"
    return True, card


def infer_card_domain(card: dict[str, Any]) -> str:
    tags = set(card.get("tags") or [])
    if "#力量抗阻" in tags:
        return "d1_resistance"
    if "#心肺耐力" in tags:
        return "d2_cardio_bp"
    if "#冷热暴露" in tags:
        return "d6_thermal_exposure"
    if "#饮食策略" in tags:
        return "d5_diet_glycemic"
    if "#认知专注" in tags:
        return "d7_cognitive_fatigue"
    if "#补剂摄入" in tags:
        return "d4_supplements"
    if "#睡眠恢复" in tags:
        return "d3_sleep_circadian"
    return "d8_longevity_biohack"


def run_build(target_total: int) -> None:
    api_key = get_deepseek_key()
    if not api_key:
        raise SystemExit("ERROR: DEEPSEEK_API_KEY missing in .env or environment")

    if not CANDIDATES_CACHE_PATH.is_file():
        candidates = fetch_all_candidates(target_per_domain=60)
    else:
        candidates = json.loads(CANDIDATES_CACHE_PATH.read_text(encoding="utf-8"))

    cards = load_cards_pack()
    ledger = load_ledger()
    existing_ids = {c["id"] for c in cards}

    # Build initial per-domain counts from existing cards
    domain_counts: dict[str, int] = {d["id"]: 0 for d in DOMAINS}
    doi_to_domain = {}
    for cand in candidates:
        if cand.get("doi"):
            doi_to_domain[cand["doi"].lower()] = cand.get("domain_id", "")
    for c in cards:
        dom = doi_to_domain.get((c.get("doi") or "").lower()) or infer_card_domain(c)
        domain_counts[dom] = domain_counts.get(dom, 0) + 1

    # Group initial cached candidates by domain
    cands_by_domain: dict[str, list[dict[str, Any]]] = {d["id"]: [] for d in DOMAINS}
    for cand in candidates:
        did = cand.get("domain_id")
        if did in cands_by_domain:
            cands_by_domain[did].append(cand)

    per_domain_target = max(4, (target_total + len(DOMAINS) - 1) // len(DOMAINS))
    lock = threading.Lock()
    state_meta = {"new_since_flush": 0, "fatal_error": None}

    def process_domain(dom: dict[str, Any], allow_over_quota: bool = False) -> None:
        dom_id = dom["id"]
        dom_tags = dom["default_tags"]
        local_queue = list(cands_by_domain.get(dom_id, []))
        local_seen_fps = {paper_fingerprint(x) for x in local_queue}
        oa_search_idx = 0
        oa_page = 1
        max_pages = 8

        while True:
            with lock:
                if state_meta["fatal_error"] is not None:
                    return
                if len(cards) >= target_total:
                    return
                if not allow_over_quota and domain_counts.get(dom_id, 0) >= per_domain_target:
                    return

            # Pick next unprocessed candidate from local queue
            cand = None
            while local_queue:
                item = local_queue.pop(0)
                if is_clinical_or_excluded_title((item.get("enTitle") or "").lower(), (item.get("enAbstract") or "").lower()):
                    continue
                if not passes_citation_floor(item):
                    continue
                fp = paper_fingerprint(item)
                cid = make_card_id(item)
                with lock:
                    if fp in ledger["entries"] or cid in existing_ids:
                        continue
                cand = item
                break

            # Auto-paginate OpenAlex when local queue exhausted
            if cand is None:
                oa_queries = dom.get("oa_searches", [])
                if oa_search_idx >= len(oa_queries):
                    return
                q = oa_queries[oa_search_idx]
                try:
                    raw_items = fetch_openalex(q, per_page=50, use_title_abs=True, page=oa_page)
                    added_new = 0
                    for raw in raw_items:
                        rec = normalize_openalex_record(raw, dom_id)
                        if not rec:
                            continue
                        fp = paper_fingerprint(rec)
                        if fp in local_seen_fps:
                            continue
                        local_seen_fps.add(fp)
                        local_queue.append(rec)
                        added_new += 1
                    print(f"[paginate] {dom_id} query#{oa_search_idx+1} page={oa_page} -> +{added_new} clean", flush=True)
                except Exception as exc:
                    print(f"[warn] paginate {dom_id} page={oa_page} err: {exc}", file=sys.stderr, flush=True)
                    raw_items = []

                oa_page += 1
                if oa_page > max_pages or not raw_items:
                    oa_search_idx += 1
                    oa_page = 1
                continue

            fp = paper_fingerprint(cand)
            with lock:
                similar_headlines = select_similar_cards(cand, cards, dom_tags, limit=25)

            try:
                ok, payload = distill_with_deepseek(api_key, cand, similar_headlines, dom_tags)
            except Exception as exc:
                msg = str(exc)
                print(f"[error] {dom_id} {fp}: {msg}", file=sys.stderr, flush=True)
                if "401" in msg or "Authentication Fails" in msg or "402" in msg or "Insufficient Balance" in msg:
                    with lock:
                        state_meta["fatal_error"] = msg
                    return
                continue

            with lock:
                if state_meta["fatal_error"] is not None or len(cards) >= target_total:
                    return
                if fp in ledger["entries"]:
                    continue
                if ok and isinstance(payload, dict):
                    if payload["id"] in existing_ids:
                        ledger["entries"][fp] = {"status": "reject", "reason": "duplicate_id", "at": now_iso()}
                    else:
                        cards.append(payload)
                        existing_ids.add(payload["id"])
                        domain_counts[dom_id] = domain_counts.get(dom_id, 0) + 1
                        ledger["entries"][fp] = {"status": "pass", "cardId": payload["id"], "at": now_iso()}
                        state_meta["new_since_flush"] += 1
                        print(
                            f"[pass {len(cards)}/{target_total} | {dom_id}:{domain_counts[dom_id]}] "
                            f"{payload['id']} | {payload['tier']} | {payload['headline']}",
                            flush=True,
                        )
                else:
                    ledger["entries"][fp] = {"status": "reject", "reason": str(payload), "at": now_iso()}
                    print(f"[reject {dom_id}] {fp}: {payload}", flush=True)

                if state_meta["new_since_flush"] >= 5:
                    atomic_write_json(CARDS_PACK_PATH, cards)
                    save_ledger(ledger)
                    state_meta["new_since_flush"] = 0
                    print(f"[flush] Atomic write {len(cards)} cards -> {CARDS_PACK_PATH}", flush=True)

    # Pass 1: Parallel 8 domains up to per_domain_target (40 each)
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(process_domain, dom, False) for dom in DOMAINS]
        for fut in concurrent.futures.as_completed(futures):
            fut.result()

    # Pass 2: If total < target_total and no fatal error, top up from remaining domains
    if state_meta["fatal_error"] is None and len(cards) < target_total:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            futures = [executor.submit(process_domain, dom, True) for dom in DOMAINS]
            for fut in concurrent.futures.as_completed(futures):
                fut.result()

    with lock:
        atomic_write_json(CARDS_PACK_PATH, cards)
        save_ledger(ledger)

    if state_meta["fatal_error"]:
        raise SystemExit(f"STOPPED cleanly after flush ({len(cards)} cards saved): {state_meta['fatal_error']}")
    print(f"[done] Raw distilled cards in {CARDS_PACK_PATH}: {len(cards)} -> running post-build MCID audit & cluster consolidation...", flush=True)
    prune_trivial_cards()
    consolidate_pack()


def check_env() -> int:
    key = get_deepseek_key()
    masked = f"{key[:6]}...{key[-4:]}" if len(key) > 10 else "(empty)"
    print(f"DEEPSEEK_API_KEY sanitized: {masked} (len={len(key)})")

    exit_code = 0
    try:
        epmc = fetch_europe_pmc('("cold shower" OR "resistance training")', page_size=1)
        print(f"Europe PMC OK: fetched {len(epmc)} sample record(s)")
    except Exception as exc:
        print(f"Europe PMC FAIL: {exc}")
        exit_code = 1

    try:
        oa = fetch_openalex("resistance training randomized trial", per_page=1, use_title_abs=False)
        print(f"OpenAlex OK: fetched {len(oa)} sample record(s)")
    except Exception as exc:
        print(f"OpenAlex FAIL: {exc}")
        exit_code = 1

    if key:
        try:
            res = call_deepseek(key, [{"role": "user", "content": 'Return JSON {"ok": true}'}])
            print(f"DeepSeek API OK: {res}")
        except Exception as exc:
            print(f"DeepSeek API FAIL: {exc}")
            exit_code = 2
    else:
        print("DeepSeek API FAIL: key is empty")
        exit_code = 2

    return exit_code


def validate_pack() -> int:
    cards = load_cards_pack()
    if not cards:
        print(f"FAIL: {CARDS_PACK_PATH} is empty or missing")
        return 1
    bad = 0
    tag_counts: dict[str, int] = {t: 0 for t in ALLOWED_TAGS}
    tier_counts: dict[str, int] = {"主干实证": 0, "前沿探索": 0}
    pop_counts: dict[str, int] = {p: 0 for p in POP_CATEGORIES}
    seen_ids: set[str] = set()
    for i, card in enumerate(cards):
        errs = validate_card(card)
        cid = card.get("id", f"idx_{i}")
        if cid in seen_ids:
            errs.append(f"duplicate id: {cid}")
        seen_ids.add(cid)
        if errs:
            bad += 1
            print(f"[INVALID] {cid}: {errs}")
        else:
            tier_counts[card["tier"]] = tier_counts.get(card["tier"], 0) + 1
            pop_counts[card["popCategory"]] = pop_counts.get(card["popCategory"], 0) + 1
            for t in card["tags"]:
                tag_counts[t] = tag_counts.get(t, 0) + 1

    # Validate symmetric foil graph integrity
    card_map = {c["id"]: c for c in cards if "id" in c}
    foil_cards = 0
    for c in cards:
        cid = c.get("id", "")
        foils = c.get("foils") or []
        if foils:
            foil_cards += 1
        if len(foils) > 2:
            bad += 1
            print(f"[INVALID FOILS] {cid}: >2 foils ({len(foils)})")
        for f in foils:
            wid = f.get("withId")
            rel = f.get("rel")
            cap = f.get("caption") or ""
            if wid == cid or wid not in card_map or rel not in FOIL_REL_SET or not cap:
                bad += 1
                print(f"[INVALID FOIL EDGE] {cid} -> {f}")
                continue
            rev = [rf for rf in (card_map[wid].get("foils") or []) if rf.get("withId") == cid and rf.get("rel") == rel]
            if not rev:
                bad += 1
                print(f"[ASYMMETRIC FOIL] {cid} -> {wid} ({rel}) missing reverse")

    total_supporting = sum(len(c.get("supportingRefs") or []) for c in cards)
    print(
        f"Validated {len(cards)} master cards (aggregating {len(cards) + total_supporting} papers, {foil_cards} cards with foils) "
        f"| Invalid: {bad} | Lanes: {tier_counts}"
    )
    print(f"PopCategories: {pop_counts}")
    print(f"Tags distribution: {tag_counts}")
    if bad != 0:
        return 1

    if GAP_RESOLUTIONS_PATH.is_file():
        gap_err = validate_gap_resolutions(seen_ids)
        if gap_err != 0:
            return gap_err
    if TREES_PACK_PATH.is_file():
        tree_err = validate_trees_pack()
        if tree_err != 0:
            return tree_err
    return 0


def validate_trees_pack() -> int:
    v21_tags = {
        "#防病筛查",
        "#睡眠精力",
        "#专注记忆",
        "#运动体能",
        "#饮食代谢",
        "#省钱避坑",
        "#居家安全",
        "#感官护眼",
    }
    try:
        bundle = json.loads(TREES_PACK_PATH.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"FAIL: could not parse {TREES_PACK_PATH}: {exc}")
        return 1
    trees = bundle.get("trees") or []
    papers = bundle.get("papers") or {}
    p2t = bundle.get("paperToTreeMap") or {}
    if not trees or not papers:
        print(f"FAIL: {TREES_PACK_PATH} missing trees or papers")
        return 1

    bad = 0
    tree_ids: set[str] = set()
    covered_papers: set[str] = set()
    lane_counts = {"主干实证": 0, "前沿探索": 0}
    tag_counts = {t: 0 for t in v21_tags}

    for i, t in enumerate(trees):
        tid = str(t.get("id") or f"tree_{i}")
        errs: list[str] = []
        if not tid.startswith("TREE_") or tid in tree_ids:
            errs.append(f"invalid or duplicate tree id: {tid}")
        tree_ids.add(tid)

        lane = t.get("lane")
        if lane not in ALLOWED_TIERS:
            errs.append(f"invalid lane: {lane}")
        elif lane == "前沿探索" and t.get("root") is not None:
            errs.append("前沿探索 tree must have root=None")
        elif lane == "主干实证" and not isinstance(t.get("root"), dict):
            errs.append("主干实证 tree must have root dict")
        else:
            lane_counts[lane] += 1

        tags = t.get("tags") or []
        if not tags or any(tg not in v21_tags for tg in tags):
            errs.append(f"invalid v21 tags: {tags}")
        else:
            for tg in tags:
                tag_counts[tg] += 1

        face_texts = [str(t.get("headline") or ""), str(t.get("costLabel") or ""), str(t.get("exploreSummary") or "")]
        if isinstance(t.get("root"), dict):
            face_texts.append(str(t["root"].get("statement") or ""))
            basis_list = t["root"].get("basisPaperIds") or []
            if not basis_list:
                errs.append("主干实证 root must have >=1 basisPaperIds")
            for bpid in basis_list:
                if bpid not in papers:
                    errs.append(f"dangling root basisPaperId: {bpid}")
                else:
                    bp = papers[bpid]
                    if bp.get("tier") != "主干实证":
                        errs.append(f"non-main paper in root.basisPaperIds: {bpid}")
                    if str((bp.get("funding") or {}).get("status") or "").startswith("commercial"):
                        errs.append(f"commercial paper in root.basisPaperIds: {bpid}")
        branches = t.get("branches") or []
        if not isinstance(branches, list) or len(branches) == 0:
            errs.append("branches must be non-empty list")
        else:
            br_labels = [str(br.get("label") or "") for br in branches]
            if len(br_labels) != len(set(br_labels)):
                errs.append(f"duplicate branch labels in tree {tid}: {br_labels}")
            for br in branches:
                face_texts.append(str(br.get("label") or ""))
                face_texts.append(str(br.get("detail") or ""))
                b_am = br.get("actionMeta") or {}
                if b_am.get("zeroCost") or b_am.get("quick5m"):
                    b_check_txt = f"{br.get('label','')} {br.get('detail','')}"
                    if re.search(r"不能直接外推|不能外推|探索结果仅限|仅限该人群|是否同样适用尚不明确|肉毒|水毯|热水服", b_check_txt):
                        errs.append(f"non-actionable/caveat branch marked zeroCost/quick5m in {tid}: {br.get('label')}")
                    for xpid in br.get("paperIds") or []:
                        if xpid in papers and any(k in str(papers[xpid].get("designBadge") or "") for k in ("观察", "队列", "横断面", "病例对照", "仅相关", "事后相关")):
                            errs.append(f"observational/cohort paper {xpid} marked zeroCost/quick5m in {tid}")
                for pid in br.get("paperIds") or []:
                    if pid not in papers:
                        errs.append(f"dangling branch paperId: {pid}")
                bp_list = br.get("paperIds") or []
                if len(bp_list) == 1 and bp_list[0] in papers:
                    p_single = papers[bp_list[0]]
                    mt_s = str(p_single.get("methodText") or "").strip().rstrip("。.")
                    rt_s = str(p_single.get("resultText") or "").strip()
                    det_s = str(br.get("detail") or "").strip().rstrip("。.…")
                    if rt_s and mt_s and (det_s == mt_s or (len(det_s) >= 20 and det_s in mt_s and rt_s[:8] not in det_s)):
                        errs.append(f"method-only branch detail missing resultText on {bp_list[0]}")
                if any(
                    ("荟萃" in str(papers[x].get("designBadge") or "") or "系统评价" in str(papers[x].get("designBadge") or ""))
                    and "·1篇" not in str(papers[x].get("designBadge") or "")
                    for x in bp_list
                    if x in papers
                ):
                    b_blob = f"{br.get('label','')} {br.get('detail','')}"
                    if "同一批" in b_blob or "同批" in b_blob:
                        errs.append(f"multi-study review branch claims '同一批/同批' on {bp_list}")

        for txt in face_texts:
            if not txt:
                continue
            m1 = FORBIDDEN_OPINION_RX.search(txt)
            if m1:
                errs.append(f"forbidden opinion '{m1.group(0)}' in '{txt[:32]}'")
            m2 = FORBIDDEN_ACADEMIC_JARGON_RX.search(txt)
            if m2:
                errs.append(f"forbidden jargon '{m2.group(0)}' in '{txt[:32]}'")
            if "?" in txt or "？" in txt:
                errs.append(f"question mark in '{txt[:32]}'")
            if re.search(r"本簇|该簇|不设共识主干|核心数字见下方分支", txt):
                errs.append(f"pipeline meta-talk in face text '{txt[:32]}'")

        all_pids_list = t.get("allPaperIds") or []
        t_nodes = ([t["root"]] if isinstance(t.get("root"), dict) else []) + list(t.get("branches") or [])
        cl_str = str(t.get("costLabel") or "")
        has_zc_node = any(bool((nd.get("actionMeta") or {}).get("zeroCost")) for nd in t_nodes)
        has_q5_node = any(bool((nd.get("actionMeta") or {}).get("quick5m")) for nd in t_nodes)
        if re.search(r"零花费|零花钱|零成本|零额外花费|免费", cl_str) and not has_zc_node:
            errs.append(f"costLabel '{cl_str}' claims zero-cost but zeroCost=False on all nodes")
        if (
            re.search(
                r"漱口|含漱|休20秒|休息20秒|30至90秒|每天3次90秒|每小时5次4秒|嚼[1-5]分钟|填表约[1-5]分钟|每次(?:拉伸|书写|培训)?[1-5](?:[-~至到][1-5])?分钟(?![0-9])",
                cl_str,
            )
            and not has_q5_node
        ):
            errs.append(f"costLabel '{cl_str}' claims <=5m action but quick5m=False on all nodes")
        node_covered_pids = set((t.get("root") or {}).get("basisPaperIds") or []) | {
            pid for br in (t.get("branches") or []) for pid in (br.get("paperIds") or [])
        }
        if set(all_pids_list) != node_covered_pids:
            errs.append(f"allPaperIds mismatch vs root+branches in {tid}: {set(all_pids_list) ^ node_covered_pids}")
        for pid in all_pids_list:
            if pid not in papers:
                errs.append(f"dangling allPaperId: {pid}")
            else:
                covered_papers.add(pid)

        if errs:
            bad += 1
            print(f"[INVALID TREE] {tid}: {errs}")

    tree_map = {t["id"]: t for t in trees if "id" in t}
    for t in trees:
        tid = t.get("id", "")
        for f in t.get("foils") or []:
            wid = f.get("withId")
            if wid == tid or wid not in tree_map:
                bad += 1
                print(f"[INVALID TREE FOIL] {tid} -> {f}")

    if covered_papers != set(papers.keys()):
        bad += 1
        print(f"[INVALID COVERAGE] covered={len(covered_papers)} vs papers={len(papers)}")
    total_tree_refs = sum(len(t.get("allPaperIds") or []) for t in trees)
    if total_tree_refs != len(papers):
        bad += 1
        print(f"[DUPLICATE PAPER ACROSS TREES] total_refs={total_tree_refs} vs unique_papers={len(papers)}")

    for pid, p in papers.items():
        if not str(p.get("enAbstract") or "").strip():
            bad += 1
            print(f"[MISSING ABSTRACT] {pid}")
        if p2t.get(pid) not in tree_ids:
            bad += 1
            print(f"[MISSING P2T] {pid} -> {p2t.get(pid)}")
        p_errs: list[str] = []
        for pk in ("headline", "methodText", "resultText", "caveatNote"):
            ptxt = str(p.get(pk) or "")
            if not ptxt:
                continue
            pm1 = FORBIDDEN_OPINION_RX.search(ptxt)
            if pm1:
                p_errs.append(f"{pk} forbidden opinion '{pm1.group(0)}'")
            pm2 = FORBIDDEN_ACADEMIC_JARGON_RX.search(ptxt)
            if pm2:
                p_errs.append(f"{pk} forbidden jargon '{pm2.group(0)}'")
            if "?" in ptxt or "？" in ptxt:
                p_errs.append(f"{pk} question mark")
        p_db = str(p.get("designBadge") or "")
        if ("荟萃" in p_db or "系统评价" in p_db) and "·1篇" not in p_db:
            for mk in ("headline", "methodText", "resultText"):
                mtxt = str(p.get(mk) or "")
                if "同一批" in mtxt or "同批" in mtxt:
                    p_errs.append(f"{mk} multi-study review claims '同一批/同批'")
        f_obj = p.get("funding") or {}
        f_st = str(f_obj.get("status") or "")
        f_coi = str(f_obj.get("coiSnippet") or "")
        if not f_st.startswith("commercial") and re.search(
            r"\b(?:advisory\s+board|scientific\s+advisor|product\s+developer|founded\s+a\s+company|co-?owner\s+of|holds?\s+equity|own(?:s)?\s+shares|supplement\s+sponsorship)\b",
            f_coi,
            re.I,
        ):
            p_errs.append(f"partial-author commercial COI not marked commercial: {f_coi[:80]}")
        if p_errs:
            bad += 1
            print(f"[INVALID PAPER IN TREES_PACK] {pid}: {p_errs}")

    print(
        f"Validated {len(trees)} v21 Evidence Trees (100% lossless over {len(papers)} papers) "
        f"| Invalid: {bad} | Lanes: {lane_counts} | v21 Tags: {tag_counts}"
    )
    return 1 if bad else 0


def validate_gap_resolutions(card_id_set: set[str]) -> int:
    try:
        items = json.loads(GAP_RESOLUTIONS_PATH.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"FAIL: could not parse {GAP_RESOLUTIONS_PATH}: {exc}")
        return 1
    if not isinstance(items, list) or len(items) == 0:
        print(f"FAIL: {GAP_RESOLUTIONS_PATH} must be a non-empty list")
        return 1

    bad = 0
    resolved_cnt = 0
    confirmed_cnt = 0
    for idx, entry in enumerate(items):
        errs: list[str] = []
        if not isinstance(entry, dict):
            print(f"[INVALID GAP #{idx}] not a dict")
            bad += 1
            continue
        gid = str(entry.get("id") or f"idx_{idx}")
        if not str(entry.get("id") or "").strip():
            errs.append("missing id")
        if not str(entry.get("question") or "").strip():
            errs.append("missing question")
        status = entry.get("status")
        if status not in {"resolved", "confirmed_gap"}:
            errs.append(f"invalid status: {status}")
        if not str(entry.get("resolutionNote") or "").strip():
            errs.append("missing resolutionNote")

        anchors = entry.get("anchorCardIds")
        if not isinstance(anchors, list) or len(anchors) == 0:
            errs.append("anchorCardIds must be non-empty list")
        else:
            for aid in anchors:
                if not str(aid).startswith("APO_") or aid not in card_id_set:
                    errs.append(f"unknown anchorCardId: {aid}")

        resolved_ids = entry.get("resolvedCardIds") or []
        if not isinstance(resolved_ids, list):
            errs.append("resolvedCardIds must be list")
        else:
            for rid in resolved_ids:
                if not str(rid).startswith("APO_") or rid not in card_id_set:
                    errs.append(f"unknown resolvedCardId: {rid}")
        if status == "resolved" and len(resolved_ids) == 0:
            errs.append("status=resolved requires non-empty resolvedCardIds")

        pico = entry.get("pico")
        if not isinstance(pico, dict):
            errs.append("missing pico dict")
        else:
            for k in ("title", "population", "intervention", "comparison", "outcome"):
                if not str(pico.get(k) or "").strip():
                    errs.append(f"missing pico.{k}")

        if errs:
            bad += 1
            print(f"[INVALID GAP] {gid}: {errs}")
        elif status == "resolved":
            resolved_cnt += 1
        else:
            confirmed_cnt += 1

    print(
        f"Validated {len(items)} gap resolutions | Invalid: {bad} "
        f"(resolved: {resolved_cnt}, confirmed_gap: {confirmed_cnt})"
    )
    return 0 if bad == 0 else 1


def _match_card_id(cards: list[dict[str, Any]], doi_substr: str = "", pattern: str = "") -> str | None:
    doi_lower = doi_substr.lower()
    for c in cards:
        if doi_lower and doi_lower in (c.get("doi") or "").lower():
            return c["id"]
    if pattern:
        rx = re.compile(pattern)
        for c in cards:
            blob = f"{c.get('headline', '')} {c.get('protocol', '')} {c.get('boundary', '')} {c.get('enTitle', '')}"
            if rx.search(blob):
                return c["id"]
    return None


def default_seed_gap_questions(cards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cold_shower_id = _match_card_id(cards, "10.1371/journal.pone.0161749", r"冷水.*缺勤|冷淋浴")
    cwi_hyp_id = _match_card_id(cards, "10.1113/jp270570", r"冷水浸泡.*肌肥大|抑制.*肌肥大|卫星细胞")
    caf_sleep_id = _match_card_id(cards, "10.1093/sleep/zsae230", r"睡前.*咖啡因|咖啡因.*睡眠")
    caf_sport_id = _match_card_id(cards, "10.1136/bjsports-2018-100278", r"运动前.*咖啡因|咖啡因.*耐力")
    psyllium_id = _match_card_id(cards, "10.1097/jxx.0000000000000882", r"洋车前子|psyllium")
    supp_id = (
        _match_card_id(cards, "10.3390/nu13061912", r"肌酸")
        or _match_card_id(cards, "10.1161/hypertensionaha.116.07664", r"口服.*镁")
    )

    seeds: list[dict[str, Any]] = []
    anchors_1 = [x for x in (cold_shower_id, cwi_hyp_id) if x]
    if len(anchors_1) >= 2:
        seeds.append(
            {
                "id": "GAP_SEED_01",
                "anchorCardIds": anchors_1,
                "question": "力量训练后隔多久冲冷水，既能保留免疫收益又不抑制增肌？",
                "createdAt": int(time.time() * 1000),
            }
        )

    anchors_2 = [x for x in (caf_sleep_id, caf_sport_id) if x]
    if len(anchors_2) >= 2:
        seeds.append(
            {
                "id": "GAP_SEED_02",
                "anchorCardIds": anchors_2,
                "question": "日常喝咖啡（约100mg）与服用运动前咖啡因补剂（约200mg），分别至少要在睡前多少小时停用才不缩短总睡眠与深睡？",
                "createdAt": int(time.time() * 1000),
            }
        )

    anchors_3 = [x for x in (psyllium_id, supp_id) if x]
    if len(anchors_3) >= 2:
        seeds.append(
            {
                "id": "GAP_SEED_03",
                "anchorCardIds": anchors_3,
                "question": "随餐服用10g洋车前子壳粉凝胶纤维时，与口服一水肌酸或镁补剂至少错峰多久才能避免肠道吸收率下降？",
                "createdAt": int(time.time() * 1000),
            }
        )
    return seeds


def _load_gap_inputs(input_path: str | None, cards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not input_path or input_path == "SEED":
        return default_seed_gap_questions(cards)
    p = Path(input_path).expanduser().resolve()
    raw = json.loads(p.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        items = raw
    elif isinstance(raw, dict):
        items = (raw.get("userState") or {}).get("gapQuestions") or raw.get("gapQuestions") or []
    else:
        items = []

    card_ids = {c["id"] for c in cards}
    cleaned: list[dict[str, Any]] = []
    for idx, g in enumerate(items):
        if not isinstance(g, dict):
            continue
        q = str(g.get("question") or "").strip()
        anchors = []
        for aid in g.get("anchorCardIds") or []:
            norm_aid = "APO_" + aid[4:] if isinstance(aid, str) and aid.startswith("PUB_") else str(aid)
            if norm_aid in card_ids and norm_aid not in anchors:
                anchors.append(norm_aid)
        if q and anchors:
            cleaned.append(
                {
                    "id": str(g.get("id") or f"GAP_{idx+1:02d}"),
                    "anchorCardIds": anchors,
                    "question": q,
                    "createdAt": int(g.get("createdAt") or time.time() * 1000),
                }
            )
    return cleaned or default_seed_gap_questions(cards)


def fetch_crossref_cited_count(doi: str) -> int:
    if not doi:
        return 0
    url = f"https://api.crossref.org/works/{urllib.parse.quote(doi)}"
    try:
        data = http_get_json(url, timeout=8, retries=0, try_proxy_fallback=False)
        msg = data.get("message") or {}
        return int(msg.get("is-referenced-by-count") or 0)
    except Exception:
        return 0


def _parse_pubmed_efetch_xml(
    xml_bytes: bytes,
    domain_id: str,
    skip_clinical_filter: bool = False,
) -> list[dict[str, Any]]:
    root = ET.fromstring(xml_bytes)
    out: list[dict[str, Any]] = []
    for art in root.findall(".//PubmedArticle"):
        pmid = str(art.findtext("./MedlineCitation/PMID") or "").strip()
        title_el = art.find("./MedlineCitation/Article/ArticleTitle")
        title = clean_text("".join(title_el.itertext())) if title_el is not None else ""
        abs_parts = [clean_text("".join(a.itertext())) for a in art.findall("./MedlineCitation/Article/Abstract/AbstractText")]
        abstract = clean_text(" ".join(p for p in abs_parts if p))
        if not title or len(abstract) < 140:
            continue
        if not skip_clinical_filter and is_clinical_or_excluded_title(title.lower(), abstract.lower()):
            continue

        doi = ""
        for aid in art.findall("./PubmedData/ArticleIdList/ArticleId"):
            if aid.attrib.get("IdType") == "doi" and aid.text:
                doi = aid.text.strip()
                break
        if not doi and not pmid:
            continue

        authors = []
        for au in art.findall("./MedlineCitation/Article/AuthorList/Author"):
            last = (au.findtext("LastName") or "").strip()
            fore = (au.findtext("ForeName") or "").strip()
            name = f"{fore} {last}".strip() or (au.findtext("CollectiveName") or "").strip()
            if name:
                authors.append(name)
        author_str = f"{authors[0]} et al." if len(authors) > 1 else (authors[0] if authors else "Unknown")

        j_title = (
            art.findtext("./MedlineCitation/Article/Journal/ISOAbbreviation")
            or art.findtext("./MedlineCitation/Article/Journal/Title")
            or "Journal"
        )
        pub_year = (
            art.findtext("./MedlineCitation/Article/Journal/JournalIssue/PubDate/Year")
            or art.findtext("./MedlineCitation/Article/Journal/JournalIssue/PubDate/MedlineDate")
            or ""
        ).strip()[:4]
        journal_str = f"{clean_text(j_title)} · {pub_year}" if pub_year else clean_text(j_title)
        doi_url = f"https://doi.org/{doi}" if doi else f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"

        out.append(
            {
                "source": "pubmed",
                "domain_id": domain_id,
                "pmid": pmid,
                "doi": doi,
                "doiUrl": doi_url,
                "journal": journal_str,
                "citedCount": 0,
                "isOpenAccess": False,
                "enTitle": title,
                "enAuthors": author_str,
                "enAbstract": abstract,
            }
        )
    return out


def fetch_pubmed_by_pmids(
    pmids: list[str],
    domain_id: str = "astra_vein",
    skip_clinical_filter: bool = False,
) -> list[dict[str, Any]]:
    clean_ids = [str(p).strip() for p in pmids if str(p).strip()]
    if not clean_ids:
        return []
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    fetch_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?" + urllib.parse.urlencode(
        {"db": "pubmed", "id": ",".join(clean_ids), "retmode": "xml"}
    )
    freq = urllib.request.Request(fetch_url, headers={"User-Agent": "PaperCardsPWA/1.0"})
    with opener.open(freq, timeout=15) as fresp:
        recs = _parse_pubmed_efetch_xml(fresp.read(), domain_id=domain_id, skip_clinical_filter=skip_clinical_filter)
    for r in recs:
        r["classic_role"] = "astra_seed"
        if r.get("doi"):
            cited = fetch_crossref_cited_count(r["doi"])
            if cited > 0:
                r["citedCount"] = cited
    return recs


def fetch_pubmed_candidates(query: str, retmax: int = 8, domain_id: str = "gap_resolution") -> list[dict[str, Any]]:
    """Fetch real PubMed articles via NCBI E-utilities (esearch + efetch XML)."""
    if not query or not query.strip():
        return []
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    search_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?" + urllib.parse.urlencode(
        {
            "db": "pubmed",
            "term": query.strip(),
            "retmax": str(retmax),
            "sort": "relevance",
            "retmode": "json",
        }
    )
    req = urllib.request.Request(search_url, headers={"User-Agent": "PaperCardsPWA/1.0"})
    with opener.open(req, timeout=12) as resp:
        sdata = json.loads(resp.read().decode("utf-8"))
    pmids = (sdata.get("esearchresult") or {}).get("idlist") or []
    if not pmids:
        return []

    fetch_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?" + urllib.parse.urlencode(
        {"db": "pubmed", "id": ",".join(pmids), "retmode": "xml"}
    )
    freq = urllib.request.Request(fetch_url, headers={"User-Agent": "PaperCardsPWA/1.0"})
    with opener.open(freq, timeout=15) as fresp:
        return _parse_pubmed_efetch_xml(fresp.read(), domain_id=domain_id)


def build_gap_analysis_prompt(gap_item: dict[str, Any], anchor_cards: list[dict[str, Any]]) -> str:
    anchor_text = "\n".join(
        f"- [#{c['id']}] ({c.get('doi','')}) {c.get('headline','')} | 方案:{c.get('protocol','')} | 边界:{c.get('boundary','')}"
        for c in anchor_cards
    )
    return f"""你是运动生理与循证医学文献检索专家。用户针对以下相互关联或存在冲突的实证卡片，提出了一个具体的“中间参数/时间窗空白疑问”。
请为其生成：
1. 2-3条精准的英文学术检索式：其中包含 PubMed 检索式（至少1条仅由当前主题最核心的2-3个英文概念词组成的高召回检索式，避免过多限定词漏检高引Meta分析，以及1条精准限定检索式）、OpenAlex 关键词与 Europe PMC 布尔式（严禁照搬与当前问题无关的示例词）；
2. 一个可直接交给科研课题组立项评估的 PICO 微型试验草案。

【用户跨卡疑问】
{gap_item['question']}

【锚定卡片上下文】
{anchor_text}

严格输出 JSON 格式：
{{
  "pubmed_queries": ["concise core terms PubMed query 1", "precise PubMed boolean query 2"],
  "oa_queries": ["short English keyword query 1", "short English keyword query 2"],
  "epmc_query": "Europe PMC boolean query",
  "pico": {{
    "title": "简明中文科研立项题目(18-36字)",
    "population": "P: 受试人群、年龄与训练/健康基线",
    "intervention": "I: 具体干预梯度/时间窗对比组设计",
    "comparison": "C: 对照组或基准条件",
    "outcome": "O: 核心量化结局指标与测量周期"
  }}
}}"""


def build_gap_verdict_prompt(
    gap_item: dict[str, Any],
    anchor_cards: list[dict[str, Any]],
    existing_matches: list[dict[str, Any]],
    ext_candidates: list[dict[str, Any]],
) -> str:
    anchor_text = "\n".join(
        f"- [#{c['id']}] {c.get('headline','')} | 方案:{c.get('protocol','')} | 边界:{c.get('boundary','')}\n  Abstract: {c.get('enAbstract','')[:420]}"
        for c in anchor_cards
    )
    existing_text = "\n".join(
        f"- [#{c['id']}] ({c.get('doi','')}) {c.get('headline','')} | 方案:{c.get('protocol','')} | 边界:{c.get('boundary','')}\n  Abstract: {c.get('enAbstract','')[:1400]}"
        for c in existing_matches
    ) or "(无其他高相关库存卡)"
    ext_text = "\n".join(
        f"[{i}] DOI:{cand.get('doi','')} | PMID:{cand.get('pmid','')} | Cited:{cand.get('citedCount',0)} | {cand.get('enTitle','')}\n    Abstract: {cand.get('enAbstract','')[:1400]}"
        for i, cand in enumerate(ext_candidates)
    ) or "(外部检索未返回新候选)"

    return f"""你是循证医学与运动科学证据空白鉴真专家。请严谨判断下方的外部新检索文献或已有非锚定库存卡，是否**直接或实质性给出**了用户跨卡疑问所需的“中间参数/时间窗/剂量阈值实证数据”。

【判别准则（务必诚实、兼顾科研现实与实用门槛）】
1. **何时判为 `"resolved"`**：某篇真实实验论文（RCT/人体交叉试验/药代吸收/系统评价 Meta 分析）**明确给出了回答该冲突所需的剂量-时间窗截止阈值或中间剂量量化结论**（例如：高水平 Meta 分析明确量化不同剂量与运动前补剂对应距睡前的停用截止小时数及深睡变化，或明确测定了隔开几小时/延迟几小时后的实证结果），且该论文不是用户已勾选的原锚定卡本身（可优先从 `ext_candidates` 选出该高价值文献回填为新实证卡，或关联相近非锚定库存卡）。
2. **何时判为 `"confirmed_gap"`**：若检索到的文献与库内非锚定卡仅各自孤立讨论单一因素，**完全缺乏可落地的中间时间窗、剂量阈值或双结局桥接数据**（例如：没有任何试验同时评估“抗阻后延迟冷暴露对免疫缺勤率与12周肌肥大的影响”，或未实测“洋车前子壳与肌酸/镁错峰几小时后的吸收率AUC变化”），请如实判为 `"confirmed_gap"` 并完善中文结论与 PICO 开题草案！

【跨卡疑问】
{gap_item['question']}

【用户锚定的原卡片（不应简单重复锚定卡本身来敷衍回答）】
{anchor_text}

【库内相近非锚定实证卡】
{existing_text}

【本次外部靶向检索到的候选论文】
{ext_text}

严格输出 JSON 格式：
{{
  "status": "resolved" 或 "confirmed_gap",
  "source_type": "external" 或 "existing" 或 "none",
  "selected_external_index": 0或-1,
  "selected_existing_card_id": "APO_...或空字符串",
  "resolutionNote": "1-2句简明中文鉴真结论（若resolved，写清该文献给出什么具体时间窗/剂量数据；若confirmed_gap，写清现有文献到底缺在哪一环）",
  "pico": {{
    "title": "完善的中文PICO开题题目",
    "population": "P: ...",
    "intervention": "I: ...",
    "comparison": "C: ...",
    "outcome": "O: ..."
  }}
}}"""


def _norm_gap_q(text: str) -> str:
    return re.sub(r"[\s？?。.,，！!]", "", (text or "")).lower()


def load_existing_gap_resolutions() -> list[dict[str, Any]]:
    if GAP_RESOLUTIONS_PATH.is_file():
        try:
            data = json.loads(GAP_RESOLUTIONS_PATH.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return [x for x in data if isinstance(x, dict) and x.get("id") and x.get("question")]
        except Exception:
            pass
    return []


def resolve_gaps(input_path: str | None = None, force_refresh: bool = False) -> int:
    """Target-search PubMed / OpenAlex / EPMC for cross-card gapQuestions, backfill APO_ cards or confirm PICO gaps."""
    api_key = get_deepseek_key()
    if not api_key:
        print("ERROR: DEEPSEEK_API_KEY missing in .env or environment")
        return 1

    cards = load_cards_pack()
    if not cards:
        print(f"ERROR: {CARDS_PACK_PATH} is empty")
        return 1

    ledger = load_ledger()
    card_map: dict[str, dict[str, Any]] = {c["id"]: c for c in cards}
    fp_to_card_id: dict[str, str] = {paper_fingerprint(c): c["id"] for c in cards}
    emb_cache = get_card_embeddings(cards)

    gap_items = _load_gap_inputs(input_path, cards)
    if not gap_items:
        print("[resolve-gaps] No valid gap questions found.")
        return 1

    prior_list = [] if force_refresh else load_existing_gap_resolutions()
    prior_by_id: dict[str, dict[str, Any]] = {str(r["id"]): r for r in prior_list}
    prior_by_q: dict[str, dict[str, Any]] = {_norm_gap_q(str(r["question"])): r for r in prior_list}

    resolutions: list[dict[str, Any]] = []
    processed_keys: set[str] = set()
    added_new_cards = False

    for g_idx, g in enumerate(gap_items, start=1):
        anchor_ids = [aid for aid in g["anchorCardIds"] if aid in card_map]
        anchor_cards = [card_map[aid] for aid in anchor_ids]
        if not anchor_cards:
            continue

        q_key = _norm_gap_q(g["question"])
        cached = prior_by_id.get(g["id"]) or prior_by_q.get(q_key)
        if cached and not force_refresh:
            cached_anchors_ok = all(aid in card_map for aid in (cached.get("anchorCardIds") or []))
            cached_res_ok = all(rid in card_map for rid in (cached.get("resolvedCardIds") or []))
            if cached_anchors_ok and cached_res_ok and cached.get("status") in {"resolved", "confirmed_gap"}:
                merged_cached = {**cached, "id": g["id"], "anchorCardIds": anchor_ids, "question": g["question"]}
                resolutions.append(merged_cached)
                processed_keys.add(q_key)
                processed_keys.add(str(cached.get("id")))
                processed_keys.add(g["id"])
                print(
                    f"[resolve-gaps {g_idx}/{len(gap_items)} cached] {g['id']}: status={merged_cached['status']} | {g['question'][:40]}",
                    flush=True,
                )
                continue

        processed_keys.add(q_key)
        processed_keys.add(g["id"])
        print(f"\n[resolve-gaps {g_idx}/{len(gap_items)}] {g['id']}: {g['question']}", flush=True)

        # 1. Ask DeepSeek for targeted search queries & initial PICO draft
        analysis = call_deepseek(
            api_key,
            [{"role": "user", "content": build_gap_analysis_prompt(g, anchor_cards)}],
        )
        pm_queries = [str(q).strip() for q in (analysis.get("pubmed_queries") or []) if str(q).strip()][:3]
        oa_queries = [str(q).strip() for q in (analysis.get("oa_queries") or []) if str(q).strip()][:2]
        epmc_query = str(analysis.get("epmc_query") or "").strip()
        base_pico = analysis.get("pico") if isinstance(analysis.get("pico"), dict) else {}

        # 2. Fetch external candidate papers: PubMed E-utilities primary + OpenAlex/EPMC fallback
        seen_fps = {paper_fingerprint(c) for c in anchor_cards}
        ext_candidates: list[dict[str, Any]] = []
        ext_fp_seen: set[str] = set()
        executed_queries: list[str] = []

        for pmq in pm_queries:
            executed_queries.append(pmq)
            try:
                pm_recs = fetch_pubmed_candidates(pmq, retmax=6, domain_id="gap_resolution")
                for rec in pm_recs:
                    fp = paper_fingerprint(rec)
                    if fp in seen_fps or fp in ext_fp_seen:
                        continue
                    ext_fp_seen.add(fp)
                    ext_candidates.append(rec)
                time.sleep(0.35)
            except Exception as exc:
                print(f"[warn] gap PubMed query failed ({pmq[:35]}): {exc}", file=sys.stderr, flush=True)

        if len(ext_candidates) < 6:
            for oaq in oa_queries:
                executed_queries.append(oaq)
                try:
                    oa_items = fetch_openalex(oaq, per_page=6, use_title_abs=True, page=1, from_date="2010-01-01")
                    for raw in oa_items:
                        rec = normalize_openalex_record(raw, "gap_resolution")
                        if not rec:
                            continue
                        fp = paper_fingerprint(rec)
                        if fp in seen_fps or fp in ext_fp_seen:
                            continue
                        ext_fp_seen.add(fp)
                        ext_candidates.append(rec)
                    time.sleep(0.4)
                except Exception as exc:
                    print(f"[warn] gap OpenAlex query skipped ({oaq[:35]}): {exc}", file=sys.stderr, flush=True)
                    break

        if epmc_query and len(ext_candidates) < 5:
            executed_queries.append(epmc_query)
            try:
                epmc_items = fetch_europe_pmc(epmc_query, page_size=6, wrap_filter=True)
                for raw in epmc_items:
                    rec = normalize_epmc_record(raw, "gap_resolution")
                    if not rec:
                        continue
                    fp = paper_fingerprint(rec)
                    if fp in seen_fps or fp in ext_fp_seen:
                        continue
                    ext_fp_seen.add(fp)
                    ext_candidates.append(rec)
            except Exception as exc:
                print(f"[warn] gap EPMC fallback skipped: {exc}", file=sys.stderr, flush=True)

        ext_candidates = ext_candidates[:8]

        # 3. Also recall top semantic neighbors from existing non-anchor cards
        existing_matches: list[dict[str, Any]] = []
        anchor_set = set(anchor_ids)
        try:
            import numpy as np

            q_vec = fetch_ollama_embedding(g["question"] + "\n" + " ".join(c.get("enTitle", "") for c in anchor_cards))
            if q_vec is not None and emb_cache:
                q_arr = np.asarray(q_vec, dtype=np.float32)
                scored_ex: list[tuple[float, dict[str, Any]]] = []
                for c in cards:
                    if c["id"] in anchor_set or c["id"] not in emb_cache:
                        continue
                    sim = float(np.dot(q_arr, np.asarray(emb_cache[c["id"]], dtype=np.float32)))
                    scored_ex.append((sim, c))
                scored_ex.sort(key=lambda x: x[0], reverse=True)
                existing_matches = [c for _, c in scored_ex[:4]]
        except Exception:
            pass

        # 4. Ask DeepSeek for strict gap verdict
        verdict = call_deepseek(
            api_key,
            [{"role": "user", "content": build_gap_verdict_prompt(g, anchor_cards, existing_matches, ext_candidates)}],
        )

        status = verdict.get("status")
        source_type = verdict.get("source_type")
        resolved_ids: list[str] = []

        if status == "resolved":
            sel_cid = str(verdict.get("selected_existing_card_id") or "").strip().lstrip("#")
            idx_raw = verdict.get("selected_external_index")

            if (source_type == "existing" or not isinstance(idx_raw, int) or idx_raw < 0) and sel_cid in card_map and sel_cid not in anchor_set:
                resolved_ids.append(sel_cid)
            elif source_type == "external" or (isinstance(idx_raw, int) and 0 <= idx_raw < len(ext_candidates)):
                cand_order: list[int] = []
                if isinstance(idx_raw, int) and 0 <= idx_raw < len(ext_candidates):
                    cand_order.append(idx_raw)
                for j in range(len(ext_candidates)):
                    if j not in cand_order:
                        cand_order.append(j)

                if cand_order:
                    chosen = ext_candidates[cand_order[0]]
                    chosen_fp = paper_fingerprint(chosen)
                    if chosen_fp in fp_to_card_id:
                        existing_id = fp_to_card_id[chosen_fp]
                        if existing_id not in anchor_set:
                            resolved_ids.append(existing_id)
                        elif sel_cid in card_map and sel_cid not in anchor_set:
                            resolved_ids.append(sel_cid)
                    else:
                        if int(chosen.get("citedCount") or 0) == 0 and chosen.get("doi"):
                            chosen["citedCount"] = fetch_crossref_cited_count(chosen["doi"])
                        dom_tags = []
                        for ac in anchor_cards:
                            for t in ac.get("tags") or []:
                                if t in ALLOWED_TAG_SET and t not in dom_tags:
                                    dom_tags.append(t)
                        dom_tags = dom_tags[:2] or ["#认知专注"]
                        sim_headlines = select_similar_cards(chosen, cards, dom_tags, limit=25)
                        ok, payload = distill_with_deepseek(api_key, chosen, sim_headlines, dom_tags)
                        if ok and isinstance(payload, dict):
                            new_cid = payload["id"]
                            if new_cid not in card_map:
                                cards.append(payload)
                                card_map[new_cid] = payload
                                fp_to_card_id[chosen_fp] = new_cid
                                ledger["entries"][chosen_fp] = {
                                    "status": "pass",
                                    "cardId": new_cid,
                                    "at": now_iso(),
                                    "source": "gap_resolution",
                                }
                                added_new_cards = True
                            resolved_ids.append(new_cid)
                        else:
                            print(f"[resolve-gaps] Distill failed/rejected for candidate: {payload}", flush=True)

            if not resolved_ids and sel_cid in card_map and sel_cid not in anchor_set:
                resolved_ids.append(sel_cid)

            if not resolved_ids:
                status = "confirmed_gap"
        else:
            status = "confirmed_gap"

        pico_raw = verdict.get("pico") if isinstance(verdict.get("pico"), dict) else {}
        pico = {
            "title": str(pico_raw.get("title") or base_pico.get("title") or f"{g['question'][:24]} 前瞻性对照研究").strip(),
            "population": str(pico_raw.get("population") or base_pico.get("population") or "健康成年人群").strip(),
            "intervention": str(pico_raw.get("intervention") or base_pico.get("intervention") or "多梯度时间窗/剂量干预组").strip(),
            "comparison": str(pico_raw.get("comparison") or base_pico.get("comparison") or "常规基准对照组").strip(),
            "outcome": str(pico_raw.get("outcome") or base_pico.get("outcome") or "主要功效指标与拮抗安全性监测").strip(),
        }

        res_entry = {
            "id": g["id"],
            "anchorCardIds": anchor_ids,
            "question": g["question"],
            "status": status,
            "resolutionNote": str(verdict.get("resolutionNote") or "").strip() or (
                "已检索并匹配到直接实证研究卡，可点击跳转核对具体参数。"
                if status == "resolved"
                else "经跨库靶向检索，尚未发现直接覆盖该交叉参数/时间窗的人体对照试验，已生成 PICO 开题草案。"
            ),
            "resolvedCardIds": resolved_ids,
            "searchedQueries": executed_queries or (oa_queries + ([epmc_query] if epmc_query else [])),
            "pico": pico,
            "updatedAt": now_iso(),
        }
        resolutions.append(res_entry)
        print(
            f"  -> status={res_entry['status']} | resolvedCardIds={resolved_ids} | {res_entry['resolutionNote'][:60]}",
            flush=True,
        )

    if added_new_cards:
        atomic_write_json(CARDS_PACK_PATH, cards)
        save_ledger(ledger)
        enrich_pack_graph()

    # Non-destructively preserve previously adjudicated entries when resolving incremental user backups
    if input_path and input_path != "SEED" and not force_refresh:
        for old_r in prior_list:
            old_id = str(old_r.get("id") or "")
            old_qk = _norm_gap_q(str(old_r.get("question") or ""))
            if old_id not in processed_keys and old_qk not in processed_keys:
                resolutions.append(old_r)

    atomic_write_json(GAP_RESOLUTIONS_PATH, resolutions)
    print(f"[resolve-gaps] Wrote {len(resolutions)} gap resolution(s) -> {GAP_RESOLUTIONS_PATH}", flush=True)
    return 0


PILOT_SOURCES_PATH = RAW_CACHE_DIR / "pilot_sources.json"

PILOT_CURATED_SPECS: list[dict[str, Any]] = [
    # Classic 5 conflict cards + Domain 6 (Cold/Heat) & Domain 3/4/5
    {
        "doi": "10.1371/journal.pone.0161749",
        "tier": "稳健",
        "sampleBadge": "健康成人(N=3018)·RCT",
        "headline": "热水澡结束前冲30秒冷水，日常因病缺勤率下降29%",
        "subject": "18-65岁无严重慢性病的健康上班族",
        "protocol": "正常淋浴结束前连续冲30-90秒冷水，持续至少30天",
        "boundary": "实际生病天数未显著减少，且增肌训练后忌立刻全身冰水浸泡",
        "tags": ["#冷热暴露", "#睡眠恢复"],
    },
    {
        "doi": "10.1113/jp270570",
        "tier": "激进",
        "sampleBadge": "活跃男性(N=21)·对照试验",
        "headline": "力量练后冷水浸泡10分钟，削弱卫星细胞激活与12周增肌",
        "subject": "进行规律抗阻力量训练的体能活跃男性",
        "protocol": "每周2次抗阻训练后立即进行10分钟冷水浸泡并持续12周",
        "boundary": "主动恢复组II型肌纤维增17%而冷水组受阻，增肌期练后禁用",
        "tags": ["#冷热暴露", "#力量抗阻"],
    },
    {
        "doi": "10.1093/sleep/zsae230",
        "tier": "激进",
        "sampleBadge": "健康青年(N=23)·双盲交叉",
        "headline": "睡前12小时内单次摄入400mg咖啡因，显著延迟入睡并碎裂睡眠",
        "subject": "习惯每日摄取<300mg咖啡因的青年男性",
        "protocol": "睡前4/8/12h分别对比100mg与400mg咖啡因对睡眠影响",
        "boundary": "400mg在睡前4h主观睡眠降34%，100mg距睡前4h内无显著影响",
        "tags": ["#睡眠恢复", "#补剂摄入"],
    },
    {
        "doi": "10.1136/bjsports-2018-100278",
        "tier": "稳健",
        "sampleBadge": "21项Meta分析·伞状综述",
        "headline": "运动前补充咖啡因可提升有氧耐力、肌力与爆发速度",
        "subject": "以青年男性为主的健身与耐力运动人群",
        "protocol": "中高强度有氧或抗阻训练前摄入咖啡因，有氧耐力增幅更显著",
        "boundary": "下午或晚间服用将与睡前12h咖啡因代谢冲突，女性老年研究较少",
        "tags": ["#补剂摄入", "#心肺耐力"],
    },
    {
        "doi": "10.1097/jxx.0000000000000882",
        "tier": "稳健",
        "sampleBadge": "超重成人(N=354)·Meta",
        "headline": "餐前摄10.8g洋车前子壳粉，体重降2.1kg腰围减2.2cm",
        "subject": "超重或肥胖且需控体重与代谢指标的成人",
        "protocol": "紧邻餐前冲服非发酵凝胶纤维洋车前子壳均量10.8g/天达4.8月",
        "boundary": "小肠内增稠食糜会延缓同期营养与补剂吸收，须与药物补剂错峰",
        "tags": ["#饮食策略"],
    },
    # Domain 1: Resistance training & minimal effective volume (4)
    {
        "doi": "10.1080/02640414.2016.1210197",
        "tier": "稳健",
        "sampleBadge": "15项研究34组·Meta分析",
        "headline": "每周抗阻每多做1组，肌肉量效应值增0.023约提速0.37%",
        "subject": "进行规律抗阻训练的成年人",
        "protocol": "单肌群每周总组数分<5、5-9及10+组，高容量比低容量多增3.9%",
        "boundary": "存在剂量递减边界，须匹配恢复能力并防过度训练",
        "tags": ["#力量抗阻"],
    },
    {
        "doi": "10.1519/jsc.0000000000002200",
        "tier": "稳健",
        "sampleBadge": "21项试验≥6周·Meta分析",
        "headline": "轻重负荷练至力竭增肌等效，但大重量提升1RM最大力量更优",
        "subject": "无训练损伤的健康成年人",
        "protocol": "对比≤60% 1RM轻负荷与>60% 1RM大重量均练至力竭≥6周",
        "boundary": "轻负荷必须严格练至力竭才能等效增肌，极限力量仍须大重量",
        "tags": ["#力量抗阻"],
    },
    {
        "doi": "10.1007/s40279-017-0762-7",
        "tier": "稳健",
        "sampleBadge": "9项研究61组·Meta分析",
        "headline": "单动作周中等或高组数比低组数显著多增肌力效应值0.18",
        "subject": "初阶、中阶及有经验的男性力量训练者",
        "protocol": "单动作周低组数(ES 0.82)对比中高组数(ES 1.01)",
        "boundary": "初学者易获收益，中阶需中高周组数推进，单组难最大化最大力量",
        "tags": ["#力量抗阻"],
    },
    {
        "doi": "10.1136/bjsports-2017-097608",
        "tier": "稳健",
        "sampleBadge": "49项RCT(N=1863)·Meta",
        "headline": "抗阻配合蛋白补剂1RM多增2.49kg，日均1.6g/kg封顶",
        "subject": "进行6周以上抗阻训练的健康成年人",
        "protocol": "≥6周抗阻训练叠加膳食蛋白使瘦体重多增0.3kg、1RM多2.49kg",
        "boundary": "总蛋白超1.62g/kg/天不再带来额外增肌，增龄会削弱收益",
        "tags": ["#力量抗阻", "#补剂摄入"],
    },
    # Domain 2: Cardio, HIIT & Resting BP / Isometric (4)
    {
        "doi": "10.1136/bjsports-2022-106503",
        "tier": "稳健",
        "sampleBadge": "270项RCT(N=15827)网状",
        "headline": "等长抗阻收缩降静息血压最优，收缩压平均降8.24mmHg",
        "subject": "血压正常或偏高且坚持≥2周训练的成人",
        "protocol": "等长靠墙静蹲降收缩压排第一(SUCRA 90.4%)，跑步降舒张压最优",
        "boundary": "等长憋气发力会致一过性血压飙升，高血压患者须严守呼吸与负荷",
        "tags": ["#心肺耐力", "#力量抗阻"],
    },
    {
        "doi": "10.1038/hr.2015.111",
        "tier": "稳健",
        "sampleBadge": "11项RCT(N=302)·Meta",
        "headline": "坚持8周以上等长握力训练，静息收缩压降幅达7.26mmHg",
        "subject": "18岁以上成人（≥45岁及男性降幅更大）",
        "protocol": "持续≥2周单侧上肢等长抗阻训练，满8周整体收缩压降5.20-7.26",
        "boundary": "高血压人群降幅显著高于正常血压人群，需坚持满8周才获最大收益",
        "tags": ["#心肺耐力"],
    },
    {
        "doi": "10.1136/bjsports-2015-095841",
        "tier": "稳健",
        "sampleBadge": "65项干预·Meta分析",
        "headline": "坚持12周以上HIIT显著拉升最大摄氧量效应值至1.20",
        "subject": "正常体重及超重/肥胖成年人",
        "protocol": "短程(<12周)与长程(≥12周)HIIT均升VO2max，后者兼降血压",
        "boundary": "正常体重组除VO2max外脂代谢变化不显，对胰岛素和血脂无明显改变",
        "tags": ["#心肺耐力"],
    },
    {
        "doi": "10.1139/apnm-2023-0329",
        "tier": "稳健",
        "sampleBadge": "21项研究(N=849)·Meta",
        "headline": "15分钟内极简低容量HIIT增心肺效能与传统长有氧无异",
        "subject": "缺乏运动或追求省时的成年人",
        "protocol": "单次总时长≤15分(含≤5分高强度冲刺)，耗时仅MICT的14%-47%",
        "boundary": "盲目堆叠冲刺组数反降CRF收益，核心在于达标高强度而非拉长时长",
        "tags": ["#心肺耐力"],
    },
    # Domain 3: Sleep, Bathing, Light & Circadian (3 more, + zsae230 = 4)
    {
        "doi": "10.1186/s40101-023-00337-0",
        "tier": "激进",
        "sampleBadge": "健康成人(N=23)·居家交叉",
        "headline": "睡前1.5-2小时充分泡澡使舌温升0.9°C，显著缩短入睡潜伏期",
        "subject": "20-50岁健康男女上班族",
        "protocol": "睡前1.5-2h长时泡澡使核心体温先升后大幅回落，优于仅淋浴",
        "boundary": "短时浅泡仅升0.3°C效果不佳，且体位低血压或心血管隐患者慎泡",
        "tags": ["#睡眠恢复", "#冷热暴露"],
    },
    {
        "doi": "10.1038/s41598-020-77192-x",
        "tier": "激进",
        "sampleBadge": "健康成人(N=18)·随机对照",
        "headline": "睡前眼周热敷30分钟促远端散热，加速入睡并加深慢波深睡",
        "subject": "18名健康成年受试者",
        "protocol": "睡眠前30分钟佩戴眼周温热眼罩提升手脚远端与核心温差梯度",
        "boundary": "小样本短睡实验室验证，摘除后温差效应消退，需配合暗光环境",
        "tags": ["#睡眠恢复", "#冷热暴露"],
    },
    {
        "doi": "10.1249/mss.0000000000002071",
        "tier": "激进",
        "sampleBadge": "耐力选手(N=9)·随机交叉",
        "headline": "连续3晚将睡眠延至>8小时，耐力计时成绩比常规睡眠快近2分钟",
        "subject": "耐力自行车及铁人三项运动员",
        "protocol": "连3晚卧床增30%(实睡8.2-8.6h)，D4计时56.8vs58.7分",
        "boundary": "睡少30%(仅4.8h)则D3计时慢至60.4分且警觉性恶化，样本仅9人",
        "tags": ["#睡眠恢复", "#心肺耐力"],
    },
    # Domain 4: Supplements (3 more, + bjsports-2018-100278 = 4)
    {
        "doi": "10.3390/nu13061912",
        "tier": "稳健",
        "sampleBadge": "老年抗阻人群·Meta分析",
        "headline": "肌酸冲击期配抗阻显著提升上下肢力量与瘦体重，停冲击期则削弱",
        "subject": "配合规律抗阻训练的中老年健康人群",
        "protocol": "先5-7天≥20g/d冲击后改≤5g或>5g/d，或仅训练日服肌酸",
        "boundary": "剔除冲击期后部分力量增益不再显著，单日>5g需确保充足饮水",
        "tags": ["#补剂摄入", "#力量抗阻"],
    },
    {
        "doi": "10.1161/hypertensionaha.116.07664",
        "tier": "稳健",
        "sampleBadge": "34项RCT(N=2028)·Meta",
        "headline": "每日口服约368mg镁达3个月，收缩压平均降2.0mmHg",
        "subject": "血压正常或轻度偏高的成年人",
        "protocol": "中位剂量368mg/天持续3个月；最低300mg/天×1个月即可起效",
        "boundary": "降压绝对值有限不可替代降压药，高剂量易致渗透性腹泻，肾病者禁用",
        "tags": ["#补剂摄入", "#心肺耐力"],
    },
    {
        "doi": "10.1007/s00726-021-03072-x",
        "tier": "稳健",
        "sampleBadge": "15项RCT·系统评价",
        "headline": "每日15g胶原蛋白肽联合运动可提升胶原合成率并缓解关节痛",
        "subject": "娱乐运动爱好者及关节承压人群",
        "protocol": "运动配合每日15g胶原蛋白肽补充，改善关节功能并促进结缔组织合成",
        "boundary": "促肌肉蛋白合成(MPS)不及等氮乳清蛋白，不宜替代日常优质蛋白",
        "tags": ["#补剂摄入", "#力量抗阻"],
    },
    # Domain 5: Diet timing, postprandial breaks (3 more, + psyllium = 4)
    {
        "doi": "10.1038/s41467-022-28662-5",
        "tier": "稳健",
        "sampleBadge": "健康非肥胖(N=90)·RCT",
        "headline": "5周早时段限时进食(eTRF)改善胰岛素敏感性并降空腹血糖",
        "subject": "无肥胖的健康成年志愿者",
        "protocol": "进食集中在白天早段(eTRF)，效果优于午间窗口(mTRF)及对照组",
        "boundary": "晚间社交聚餐易破戒，低体重或有进食障碍史人群不宜过度压缩进食窗",
        "tags": ["#饮食策略"],
    },
    {
        "doi": "10.3390/nu11061234",
        "tier": "激进",
        "sampleBadge": "超重成人(N=11)·交叉试验",
        "headline": "早8至14点进食4天，24h均糖降4mg/dL且升自噬基因",
        "subject": "超重成年人",
        "protocol": "8-14点进食对比8-20点，血糖波动降12mg/dL并升SIRT1",
        "boundary": "仅11人4天短期交叉且空腹胆固醇微升，14点后断食极难长期坚持",
        "tags": ["#饮食策略", "#睡眠恢复"],
    },
    {
        "doi": "10.1007/s40279-022-01649-4",
        "tier": "稳健",
        "sampleBadge": "7项交叉RCT·Meta分析",
        "headline": "久坐间歇穿插短时慢走，餐后血糖与胰岛素反应均降效应量>0.7",
        "subject": "18岁以上超重或久坐办公成年人",
        "protocol": "用高频短时轻度步行打断久坐，降糖(Δ=-0.72)与胰岛素优于干站",
        "boundary": "仅站立虽微降餐后血糖(Δ=-0.31)但无降胰岛素效果，且均不降收缩压",
        "tags": ["#饮食策略", "#心肺耐力"],
    },
    # Domain 6: Cold/Heat exposure (2 more, + Buijze & Roberts = 4)
    {
        "doi": "10.1007/s40279-015-0431-7",
        "tier": "稳健",
        "sampleBadge": "9项RCT·Meta分析",
        "headline": "练后11-15°C冷水泡11-15分，最有效降延迟性肌酸痛",
        "subject": "需快速缓解肌肉酸痛的竞技或耐力人群",
        "protocol": "非增肌日用11-15°C冷水泡11-15分钟，酸痛MD降0.31",
        "boundary": "长期用于力量增肌训练后可能钝化肌肥大信号，仅建议赛期或减痛用",
        "tags": ["#冷热暴露"],
    },
    {
        "doi": "10.1001/jamainternmed.2014.8187",
        "tier": "激进",
        "sampleBadge": "观察队列·仅相关性(N=2315)",
        "headline": "每周4-7次或单次>19分钟桑拿浴，与心源性猝死风险降低相关",
        "subject": "42-60岁芬兰中年男性前瞻队列(随访20.7年)",
        "protocol": "对比1次/周，4-7次/周组猝死HR 0.37(10.1%降至5.0%)",
        "boundary": "观察队列仅相关性非因果；脱水低血压或不稳定心脑血管者严禁高温桑拿",
        "tags": ["#冷热暴露", "#心肺耐力"],
    },
    # Domain 7: Sleep deprivation rescue, acute exercise cognition & fatigue (4)
    {
        "doi": "10.1038/s41598-024-54249-9",
        "tier": "激进",
        "sampleBadge": "21h睡眠剥夺·单次极限试探",
        "headline": "通宵单服0.35g/kg肌酸，逆转脑能量跌落并提处理速度",
        "subject": "经历21小时急性睡眠剥夺的成年人",
        "protocol": "缺觉夜单次口服0.35g/kg一水肌酸，3-7.5h内测脑磷酸肌酸与认知",
        "boundary": "约25g超大单次剂量易引肠胃腹胀不适，仅为急救补救不可替代睡觉",
        "tags": ["#认知专注", "#补剂摄入"],
    },
    {
        "doi": "10.1523/jneurosci.3113-14.2015",
        "tier": "激进",
        "sampleBadge": "健康青年(N=15)·低氧试验",
        "headline": "连服7天肌酸升脑肌酸9.2%，抵消低氧下注意力滑坡",
        "subject": "处于急性低氧或高脑力耗竭的青年成人",
        "protocol": "连续7天口服一水肌酸后暴露10%氧浓度环境90分钟测注意力与皮层兴奋",
        "boundary": "仅15人模拟10%严重低氧实验，日常高原反应或熬夜不可替代供氧睡眠",
        "tags": ["#认知专注", "#补剂摄入"],
    },
    {
        "doi": "10.1136/bjsports-2022-106355",
        "tier": "稳健",
        "sampleBadge": "22项RCT(N=291)·Meta",
        "headline": "午后小睡30至60分钟，认知表现升0.69体能升0.99并解乏",
        "subject": "18-35岁正常睡或欠睡活跃男性",
        "protocol": "12:30-16:50(14点最佳)小睡30-<60分钟，醒后间隔>1h测试",
        "boundary": "醒后1h内存在睡眠惰性易拖累表现，超60分钟易干扰夜间入睡",
        "tags": ["#认知专注", "#睡眠恢复"],
    },
    {
        "doi": "10.1111/psyp.12736",
        "tier": "稳健",
        "sampleBadge": "40项实验研究·Meta分析",
        "headline": "单次中等强度有氧运动即刻提升执行反应时(g=0.35)与准确率",
        "subject": "各年龄与体能水平人群(老人收益g=0.67)",
        "protocol": "在需要高专注任务前完成单次中等强度有氧运动，准确率提升g=0.22",
        "boundary": "收益属急性短暂窗口，切勿力竭冲刺以免过度疲劳反降后续工作记忆",
        "tags": ["#认知专注", "#心肺耐力"],
    },
    # Domain 8: Breathwork, Autophagy, NAD+ Biohacking (4)
    {
        "doi": "10.1016/j.xcrm.2022.100895",
        "tier": "稳健",
        "sampleBadge": "1个月远程RCT·对照试验",
        "headline": "每天5分钟循环叹气长呼气，改善情绪与降呼吸率胜过正念",
        "subject": "日常有压力管理需求的健康成年人",
        "protocol": "每日练5分钟循环叹气(两吸一长呼)，连续1个月对比方块呼吸与冥想",
        "boundary": "高通气屏息组部分人或觉头晕；需每天坚持，单次不可替代专业心理干预",
        "tags": ["#睡眠恢复", "#认知专注"],
    },
    {
        "doi": "10.1080/10615806.2026.2659809",
        "tier": "激进",
        "sampleBadge": "高校人群(N=47)·即时试探",
        "headline": "突发焦虑时做1分钟方块呼吸降焦虑并少出错，但会放慢反应时",
        "subject": "处于急性压力情境下的高特质焦虑青年",
        "protocol": "压力触发即刻做1分钟4-4-4-4方块呼吸或循环叹气，5分钟后复测",
        "boundary": "呼吸练习虽降焦虑与抑制失误，但5分钟内反应速度变慢，竞速前勿用",
        "tags": ["#认知专注", "#睡眠恢复"],
    },
    {
        "doi": "10.1038/s41467-018-03421-7",
        "tier": "激进",
        "sampleBadge": "健康中老年·2×6周交叉RCT",
        "headline": "连续6周服烟酰胺核糖(NR)安全推升中老年人血NAD+水平",
        "subject": "健康中老年人（拟探索抗衰代谢人群）",
        "protocol": "2×6周随机双盲交叉口服NAD+前体烟酰胺核糖(NR)，观察生理指标",
        "boundary": "人体虽见降血压/动脉僵硬趋势，但抗衰延长寿命尚未在人体最终证实",
        "tags": ["#补剂摄入"],
    },
    {
        "doi": "10.1126/science.aaf2693",
        "tier": "激进",
        "sampleBadge": "小鼠模型·机制外推",
        "headline": "补充NAD+前体NR可逆转衰老小鼠干细胞线粒体衰老并延长寿命",
        "subject": "自然衰老及肌营养不良模型小鼠",
        "protocol": "使用NAD+前体NR激活线粒体未折叠蛋白反应并延缓神经/肌干细胞老化",
        "boundary": "属小鼠动物实验机制外推，人体等效延寿证据尚缺，切勿盲目大剂量服用",
        "tags": ["#补剂摄入"],
    },
]


def seed_pilot_pack() -> int:
    sources: dict[str, Any] = {}
    if PILOT_SOURCES_PATH.is_file():
        sources = json.loads(PILOT_SOURCES_PATH.read_text(encoding="utf-8"))

    ledger = load_ledger()
    cards: list[dict[str, Any]] = []
    for spec in PILOT_CURATED_SPECS:
        doi = spec["doi"]
        src = sources.get(doi)
        if not src:
            oa_item = fetch_openalex_by_doi(doi)
            if not oa_item:
                print(f"[FAIL] Could not load OpenAlex record for {doi}")
                return 1
            src = normalize_openalex_record(oa_item, "pilot")
        if not src:
            print(f"[FAIL] Missing source for {doi}")
            return 1

        cid = make_card_id(src)
        card = {
            "id": cid,
            "pmid": src.get("pmid", ""),
            "doi": src.get("doi", doi),
            "tier": spec["tier"],
            "sampleBadge": spec["sampleBadge"],
            "headline": spec["headline"],
            "subject": spec["subject"],
            "protocol": spec["protocol"],
            "boundary": spec["boundary"],
            "tags": spec["tags"],
            "journal": src["journal"],
            "citedCount": src["citedCount"],
            "isOpenAccess": src["isOpenAccess"],
            "doiUrl": src["doiUrl"],
            "enTitle": src["enTitle"],
            "enAuthors": src["enAuthors"],
            "enAbstract": src["enAbstract"],
            "comments": [],
        }
        errs = validate_card(card)
        if errs:
            print(f"[INVALID PILOT CARD] {doi} ({cid}): {errs}")
            return 1
        cards.append(card)
        fp = paper_fingerprint(card)
        ledger["entries"][fp] = {"status": "pass", "cardId": cid, "at": now_iso(), "source": "pilot_seed"}

    atomic_write_json(CARDS_PACK_PATH, cards)
    save_ledger(ledger)
    print(f"[seed-pilot] Generated {len(cards)} validated pilot cards -> {CARDS_PACK_PATH}")
    return 0


def _char_bigrams(text: str) -> set[str]:
    clean = "".join(ch for ch in (text or "") if ("\u4e00" <= ch <= "\u9fff") or ch.isalnum())
    if len(clean) <= 1:
        return {clean} if clean else set()
    return {clean[i : i + 2] for i in range(len(clean) - 1)}


BAD_HISTORICAL_REFS: dict[str, set[str]] = {
    "APO_0860775757": {"APO_C04718C8BE"},
    "APO_3B8570928E": {"APO_BE755DD279", "APO_03AE9501C4"},
    "APO_B08EBC3044": {"APO_DCB9CD999E"},
}


def clean_bad_historical_refs(cards: list[dict[str, Any]]) -> int:
    removed = 0
    for c in cards:
        bad_set = BAD_HISTORICAL_REFS.get(c.get("id", ""))
        if not bad_set:
            continue
        if c.get("supportingRefs"):
            before = len(c["supportingRefs"])
            c["supportingRefs"] = [
                r for r in c["supportingRefs"]
                if isinstance(r, dict) and r.get("id") not in bad_set
            ]
            removed += before - len(c["supportingRefs"])
            if not c["supportingRefs"]:
                c.pop("supportingRefs", None)
        if c.get("mergedFromIds"):
            c["mergedFromIds"] = [mid for mid in c["mergedFromIds"] if mid not in bad_set]
            if not c["mergedFromIds"]:
                c.pop("mergedFromIds", None)
    return removed


def _is_observational_card(c: dict[str, Any]) -> bool:
    db = str(c.get("designBadge") or "")
    cv = str(c.get("caveatNote") or "")
    return db.startswith(("队列荟萃", "观察队列")) or ("仅相关性" in cv) or ("未证因果" in cv)


def build_consolidation_prompt(cluster_cards: list[dict[str, Any]], protected_ids: set[str]) -> str:
    rows = []
    for c in cluster_cards:
        prot_flag = " [PROTECTED_KEEP_PRIMARY]" if c["id"] in protected_ids else ""
        rows.append(
            f"- {c['id']}{prot_flag} | [{c['tier']}|{c.get('designBadge','')}] 被引:{c.get('citedCount',0)} "
            f"| a={c.get('a',[])} o={c.get('o',[])} k={c.get('k','')} "
            f"| 标题:{c['headline']} | 怎么测:{c.get('methodText', c.get('protocol',''))} | 结果:{c.get('resultText','')}"
        )
    cards_block = "\n".join(rows)
    return f"""你是循证医学题库去重与同结论聚合主编。下方是一组候选相近卡片，用户在手机刷卡时反馈“同一实验结论换几个数字反复刷到（例如多篇每日步数与死亡率队列荟萃、多篇2型糖尿病HIIT控糖荟萃、多篇久坐微间歇走动降餐后血糖、多篇鱼油缓解干眼等）”。

请将这组卡片划分为若干子组（`groups`）：
1. **何时合并（同一个 group 含 primary_id + merged_ids）**：
   - 回答的是**同一个具体问题（同一干预动作 + 同一主结局维度 + 结论方向一致）**，只是不同综述年份、相近步数档位或近似训练周期的同向重复验证，普通读者刷到1张代表主卡即可（其余挂载进主卡 `supportingRefs` 供展开溯源）。
   - 选举样本/篇数最扎实、对比信息最清晰、被引高的卡作为 `primary_id`（若组内有 `[PROTECTED_KEEP_PRIMARY]` 卡，必须优先选它做 `primary_id`）。
2. **何时严禁合并（必须各自独立保留，`merged_ids: []`）**：
   - **结论方向相反或揭示边界冲突**（如“日常补维D降低骨折率” vs “大剂量维D未改善肌力反增跌倒”；“冷水浴缓解酸痛” vs “冷水浴削弱长期增肌”）；
   - **剂量-时间窗精细交叉试验 vs 笼统汇总**（如“睡前4/8/12小时分段测咖啡因截断阈值”绝不可被“咖啡因总体影响睡眠Meta”吞并！）；
   - **主结局维度不同**（如“肌酸提升有氧最大摄氧量” vs “肌酸增加抗阻瘦体重”；“靠墙静蹲降压” vs “有氧对比握力降压分化”）；
   - **具体动作机制不同**（如“早段限时进食控糖” vs “限时进食配力量训练保肌”）。
3. **硬约束**：
   - 标有 `[PROTECTED_KEEP_PRIMARY]` 的卡片**严禁放入任何 `merged_ids`**！
   - 输入中的每个卡片 ID 必须且只能出现一次。

【待审阅相近卡片簇】
{cards_block}

严格输出 JSON 格式：
{{
  "groups": [
    {{
      "primary_id": "APO_...",
      "merged_ids": ["APO_..."]
    }}
  ]
}}"""


def consolidate_pack() -> int:
    """Multi-way claim consolidation across embeddings + a/o/k metadata + DeepSeek verification."""
    import numpy as np

    api_key = get_deepseek_key()
    if not api_key:
        print("ERROR: DEEPSEEK_API_KEY missing")
        return 1

    cards = load_cards_pack()
    if not cards:
        print("ERROR: cards_pack.json empty")
        return 1

    cleaned_bad = clean_bad_historical_refs(cards)
    if cleaned_bad:
        print(f"[consolidate] Stripped {cleaned_bad} bad historical supportingRefs.", flush=True)

    protected_ids: set[str] = {
        "APO_9D4E43206A",
        "APO_97727885A3",
        "APO_F67F3A4861",
        "APO_1A6E4884BB",
    }
    if GAP_RESOLUTIONS_PATH.is_file():
        for g in load_existing_gap_resolutions():
            protected_ids.update(g.get("anchorCardIds") or [])
            protected_ids.update(g.get("resolvedCardIds") or [])
    classic_dois = {
        "10.1371/journal.pone.0161749",
        "10.1113/jp270570",
        "10.1093/sleep/zsae230",
        "10.1136/bjsports-2018-100278",
        "10.1097/jxx.0000000000000882",
    }
    for c in cards:
        if (c.get("doi") or "").strip().lower() in classic_dois:
            protected_ids.add(c["id"])

    emb_cache = get_card_embeddings(cards)
    if any(c["id"] not in emb_cache for c in cards):
        print("ERROR: missing embeddings for some cards")
        return 1

    mat = np.asarray([emb_cache[c["id"]] for c in cards], dtype=np.float32)
    sim_mat = mat @ mat.T
    bgs = [_char_bigrams(f"{c.get('headline', '')} {c.get('methodText', c.get('protocol', ''))}") for c in cards]
    obs_flags = [_is_observational_card(c) for c in cards]

    cand_edges: list[tuple[float, int, int]] = []
    for i in range(len(cards)):
        ci = cards[i]
        ti = set(ci.get("tags") or [])
        ai0 = (ci.get("a") or [None])[0]
        oi0 = (ci.get("o") or [None])[0]
        ki = str(ci.get("k") or "").strip()
        for j in range(i + 1, len(cards)):
            if obs_flags[i] != obs_flags[j]:
                continue
            cj = cards[j]
            cs = float(sim_mat[i, j])
            jacc = len(bgs[i] & bgs[j]) / max(1, len(bgs[i] | bgs[j]))
            shared_tag = bool(ti & set(cj.get("tags") or []))
            same_ao = bool(ai0 and ai0 == (cj.get("a") or [None])[0] and oi0 and oi0 == (cj.get("o") or [None])[0])
            same_k = bool(ki and ki == str(cj.get("k") or "").strip())

            if (
                (same_k and cs >= 0.68)
                or cs >= 0.85
                or (shared_tag and cs >= 0.805)
                or (same_ao and cs >= 0.755)
                or (cs >= 0.77 and jacc >= 0.24)
            ):
                priority = cs + (0.15 if same_k else 0.0) + (0.04 if same_ao else 0.0)
                cand_edges.append((priority, i, j))

    cand_edges.sort(key=lambda x: x[0], reverse=True)
    parent = list(range(len(cards)))
    comp_size = [1] * len(cards)

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for _, a, b in cand_edges:
        ra, rb = find(a), find(b)
        if ra != rb and comp_size[ra] + comp_size[rb] <= 12:
            parent[rb] = ra
            comp_size[ra] += comp_size[rb]

    clusters_map: dict[int, list[int]] = {}
    for idx in range(len(cards)):
        clusters_map.setdefault(find(idx), []).append(idx)

    multi_clusters = [idxs for idxs in clusters_map.values() if len(idxs) > 1]
    multi_clusters.sort(key=len, reverse=True)
    print(f"[consolidate] Auditing {len(multi_clusters)} candidate clusters ({sum(len(x) for x in multi_clusters)} cards)...", flush=True)

    card_by_id = {c["id"]: c for c in cards}

    def audit_cluster(c_idx_tuple: tuple[int, list[int]]) -> tuple[int, list[dict[str, Any]]]:
        k, idxs = c_idx_tuple
        cluster_cards = [cards[i] for i in idxs]
        prompt = build_consolidation_prompt(cluster_cards, protected_ids)
        res = call_deepseek(api_key, [{"role": "user", "content": prompt}])
        groups = res.get("groups") if isinstance(res.get("groups"), list) else []
        return k, groups

    absorbed_into: dict[str, str] = {}

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(audit_cluster, (k, idxs)) for k, idxs in enumerate(multi_clusters, 1)]
        for fut in concurrent.futures.as_completed(futures):
            k, groups = fut.result()
            cluster_ids = {cards[i]["id"] for i in multi_clusters[k - 1]}
            used_in_cluster: set[str] = set()
            for grp in groups:
                if not isinstance(grp, dict):
                    continue
                pid = str(grp.get("primary_id") or "").strip().lstrip("#")
                if pid not in cluster_ids or pid in used_in_cluster:
                    continue
                mids_raw = grp.get("merged_ids") if isinstance(grp.get("merged_ids"), list) else []
                valid_mids = []
                for mid in mids_raw:
                    m_str = str(mid or "").strip().lstrip("#")
                    if (
                        m_str in cluster_ids
                        and m_str != pid
                        and m_str not in used_in_cluster
                        and m_str not in protected_ids
                    ):
                        valid_mids.append(m_str)
                        used_in_cluster.add(m_str)
                        absorbed_into[m_str] = pid
                used_in_cluster.add(pid)
                if valid_mids:
                    print(
                        f"  [cluster #{k}] {pid} ({card_by_id[pid]['headline'][:22]}) <- absorbed {len(valid_mids)}: {valid_mids}",
                        flush=True,
                    )

    if not absorbed_into and not cleaned_bad:
        print("[consolidate] No redundant cards needed merging.")
        return 0

    children_by_primary: dict[str, list[str]] = {}
    for mid, pid in absorbed_into.items():
        children_by_primary.setdefault(pid, []).append(mid)

    new_cards: list[dict[str, Any]] = []
    seen_claim_keys: dict[str, int] = {}
    for c in cards:
        cid = c["id"]
        if cid in absorbed_into:
            continue
        updated = dict(c)
        child_ids = children_by_primary.get(cid, [])
        if child_ids:
            existing_refs = list(updated.get("supportingRefs") or [])
            existing_from = list(updated.get("mergedFromIds") or [])
            seen_ref_ids = {r.get("id") for r in existing_refs if isinstance(r, dict)}
            for mid in child_ids:
                mc = card_by_id[mid]
                if mid not in existing_from:
                    existing_from.append(mid)
                for sub_id in mc.get("mergedFromIds") or []:
                    if sub_id not in existing_from:
                        existing_from.append(sub_id)
                if mid not in seen_ref_ids:
                    existing_refs.append(
                        {
                            "id": mc["id"],
                            "pmid": mc.get("pmid", ""),
                            "doi": mc.get("doi", ""),
                            "doiUrl": mc.get("doiUrl", ""),
                            "tier": mc.get("tier", ""),
                            "designBadge": mc.get("designBadge", ""),
                            "sampleBadge": mc.get("sampleBadge", ""),
                            "headline": mc.get("headline", ""),
                            "methodText": mc.get("methodText", ""),
                            "resultText": mc.get("resultText", ""),
                            "protocol": mc.get("protocol", ""),
                            "journal": mc.get("journal", ""),
                            "citedCount": int(mc.get("citedCount") or 0),
                            "enAuthors": mc.get("enAuthors", ""),
                            "enTitle": mc.get("enTitle", ""),
                            "enAbstract": mc.get("enAbstract", ""),
                        }
                    )
                    seen_ref_ids.add(mid)
                for sub_ref in mc.get("supportingRefs") or []:
                    if isinstance(sub_ref, dict) and sub_ref.get("id") not in seen_ref_ids:
                        existing_refs.append(sub_ref)
                        seen_ref_ids.add(sub_ref["id"])
            existing_refs.sort(key=lambda r: int(r.get("citedCount") or 0), reverse=True)
            updated["supportingRefs"] = existing_refs
            updated["mergedFromIds"] = existing_from

        # Ensure surviving cards that were deliberately kept separate don't accidentally share identical k
        ck = str(updated.get("k") or "").strip()
        if ck:
            cnt = seen_claim_keys.get(ck, 0) + 1
            seen_claim_keys[ck] = cnt
            if cnt > 1:
                updated["k"] = f"{ck}_{cid[-4:].lower()}"[:46]
        new_cards.append(updated)

    atomic_write_json(CARDS_PACK_PATH, new_cards)
    print(
        f"[consolidate] Consolidated {len(cards)} -> {len(new_cards)} distinct master cards "
        f"(merged {len(absorbed_into)} redundant sibling cards into supportingRefs).",
        flush=True,
    )
    return enrich_pack_graph()


def build_mcid_audit_prompt(batch: list[dict[str, Any]]) -> str:
    items_txt = "\n".join(
        f"- {c['id']} | [{c['tier']}] {c.get('sampleBadge','')} | 标题:{c['headline']} "
        f"| 方案:{c['protocol']} | 边界:{c['boundary']}\n  Abstract摘录:{c.get('enAbstract','')[-420:]}"
        for c in batch
    )
    return f"""你是严苛的循证实用主义主编。用户反馈题库中混入了“虽然统计学 p<0.05，但实际效果差值微弱、毫无日常参考价值”的水卡（例如：实验组与对照组睡眠效率 84.98% 对比 82.11%，仅差 2.8%）。

请逐条审查下方卡片，**剔除（`drop_ids`）任何符合以下任一缺陷的鸡肋卡片**：
1. **效应幅度微弱（未达日常最小有意义差异 MCID）**：
   - 标准化效应量过小：`d / g / SMD < 0.25`（如 `g=0.13`, `d=0.19`），或卡片自己都写了“小幅提升/体感弱/改善有限且幅度极微”；
   - 组间数值差距鸡肋：百分比指标组间仅差 `1%–3.5%`（如 `84.98% vs 82.11%`、业余骑行/跑步仅快 `1.2%–1.8%`）、连吃数月降压仅 `2.0 mmHg`、HbA1c 仅降 `0.10%`、或主观睡眠无改善且客观仅差几分钟；
2. **人群或结局严重偏离健康成人日常实操**：
   - 结局为妄想/幻觉精神症状评分、高龄行动受限老人防残障、或仅证明某常见干预“无效/消失”却无正向替代指导的纯消极琐碎条目。

注意：对于效应幅度扎实、具有明确日常实操或安全警示价值的卡片（如缺勤率降29%、深蹲多举、总睡眠少45分钟、收缩压降5-15mmHg、减重>1.5kg、冷水浴抑制增肌警示等），请予以保留！

【待审卡片批次】
{items_txt}

严格输出 JSON 格式：
{{
  "drops": [
    {{
      "id": "APO_...",
      "reason": "简明剔除原因（写清具体微弱数值或缺陷）"
    }}
  ]
}}"""


def prune_trivial_cards() -> int:
    """Audit all cards against strict MCID / practical effect-size thresholds and prune trivial statistical-noise cards."""
    api_key = get_deepseek_key()
    if not api_key:
        print("ERROR: DEEPSEEK_API_KEY missing")
        return 1

    cards = load_cards_pack()
    if not cards:
        print("ERROR: cards_pack.json empty")
        return 1

    protected_ids: set[str] = set()
    if GAP_RESOLUTIONS_PATH.is_file():
        for g in load_existing_gap_resolutions():
            protected_ids.update(g.get("anchorCardIds") or [])
            protected_ids.update(g.get("resolvedCardIds") or [])
    classic_dois = {
        "10.1371/journal.pone.0161749",
        "10.1113/jp270570",
        "10.1093/sleep/zsae230",
        "10.1136/bjsports-2018-100278",
        "10.1097/jxx.0000000000000882",
    }
    for c in cards:
        if (c.get("doi") or "").strip().lower() in classic_dois:
            protected_ids.add(c["id"])

    auditable = [c for c in cards if c["id"] not in protected_ids]
    batches = [auditable[i : i + 18] for i in range(0, len(auditable), 18)]
    print(f"[prune-trivial] Auditing {len(auditable)} cards across {len(batches)} batches for practical effect size (MCID)...", flush=True)

    drop_reasons: dict[str, str] = {}

    def run_batch(b: list[dict[str, Any]]) -> list[dict[str, str]]:
        res = call_deepseek(api_key, [{"role": "user", "content": build_mcid_audit_prompt(b)}])
        return res.get("drops") if isinstance(res.get("drops"), list) else []

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
        for drops in executor.map(run_batch, batches):
            for item in drops:
                if not isinstance(item, dict):
                    continue
                did = str(item.get("id") or "").strip().lstrip("#")
                reason = str(item.get("reason") or "trivial_effect").strip()
                if did and did not in protected_ids:
                    drop_reasons[did] = reason

    if not drop_reasons:
        print("[prune-trivial] No trivial cards found.")
        return 0

    ledger = load_ledger()
    kept_cards: list[dict[str, Any]] = []
    for c in cards:
        cid = c["id"]
        if cid in drop_reasons:
            fp = paper_fingerprint(c)
            ledger["entries"][fp] = {
                "status": "reject",
                "reason": f"mcid_pruned: {drop_reasons[cid]}",
                "at": now_iso(),
            }
            print(f"  [DROP] {cid} | {c['headline']} -> {drop_reasons[cid]}", flush=True)
        else:
            kept_cards.append(c)

    atomic_write_json(CARDS_PACK_PATH, kept_cards)
    save_ledger(ledger)
    print(f"[prune-trivial] Pruned {len(drop_reasons)} trivial/low-MCID cards ({len(cards)} -> {len(kept_cards)} high-impact master cards).", flush=True)
    return enrich_pack_graph()


EXTRA_PUBMED_QUERIES: list[tuple[str, list[str], str]] = [
    ("d1_resistance", ["#力量抗阻"], '("resistance training"[Title/Abstract] OR "strength training"[Title/Abstract]) AND (hypertrophy[Title/Abstract] OR "1RM"[Title/Abstract]) AND (volume[Title/Abstract] OR frequency[Title/Abstract] OR failure[Title/Abstract] OR eccentric[Title/Abstract] OR "rest interval"[Title/Abstract]) AND (meta-analysis[pt] OR randomized controlled trial[pt]) AND ("2016"[PDAT] : "2026"[PDAT])'),
    ("d1_resistance", ["#力量抗阻"], '("velocity-based"[Title/Abstract] OR "drop set"[Title/Abstract] OR "cluster set"[Title/Abstract] OR "blood flow restriction"[Title/Abstract] OR plyometric[Title/Abstract]) AND (strength[Title/Abstract] OR hypertrophy[Title/Abstract] OR jump[Title/Abstract]) AND (meta-analysis[pt] OR randomized controlled trial[pt]) AND ("2017"[PDAT] : "2026"[PDAT])'),
    ("d2_cardio_bp", ["#心肺耐力"], '("high-intensity interval"[Title/Abstract] OR "sprint interval"[Title/Abstract] OR "isometric"[Title/Abstract] OR "stair climbing"[Title/Abstract]) AND ("VO2max"[Title/Abstract] OR "blood pressure"[Title/Abstract] OR cardiorespiratory[Title/Abstract]) AND (meta-analysis[pt] OR randomized controlled trial[pt]) AND ("2016"[PDAT] : "2026"[PDAT])'),
    ("d2_cardio_bp", ["#心肺耐力"], '("daily steps"[Title/Abstract] OR "step count"[Title/Abstract] OR "nordic walking"[Title/Abstract] OR "polarized training"[Title/Abstract] OR "zone 2"[Title/Abstract]) AND (mortality[Title/Abstract] OR endurance[Title/Abstract] OR cardiovascular[Title/Abstract] OR VO2max[Title/Abstract]) AND (meta-analysis[pt] OR randomized controlled trial[pt] OR cohort[Title/Abstract]) AND ("2017"[PDAT] : "2026"[PDAT])'),
    ("d3_sleep_circadian", ["#睡眠恢复"], '("sleep quality"[Title/Abstract] OR "sleep latency"[Title/Abstract] OR insomnia[Title/Abstract]) AND ("morning light"[Title/Abstract] OR "warm bath"[Title/Abstract] OR "sleep extension"[Title/Abstract] OR "weighted blanket"[Title/Abstract] OR "kiwi"[Title/Abstract] OR "tart cherry"[Title/Abstract] OR temperature[Title/Abstract]) AND (meta-analysis[pt] OR randomized controlled trial[pt])'),
    ("d3_sleep_circadian", ["#睡眠恢复"], '(napping[Title/Abstract] OR "daytime nap"[Title/Abstract] OR "evening exercise"[Title/Abstract] OR "bedroom temperature"[Title/Abstract] OR "pink noise"[Title/Abstract]) AND (sleep[Title/Abstract] OR alertness[Title/Abstract] OR memory[Title/Abstract]) AND (meta-analysis[pt] OR randomized controlled trial[pt])'),
    ("d4_supplements", ["#补剂摄入"], '(creatine[Title/Abstract] OR caffeine[Title/Abstract] OR "beta-alanine"[Title/Abstract] OR citrulline[Title/Abstract] OR nitrate[Title/Abstract] OR taurine[Title/Abstract]) AND (supplementation[Title]) AND (meta-analysis[pt] OR randomized controlled trial[pt]) AND ("2018"[PDAT] : "2026"[PDAT])'),
    ("d4_supplements", ["#补剂摄入"], '(magnesium[Title/Abstract] OR "omega-3"[Title/Abstract] OR ashwagandha[Title/Abstract] OR theanine[Title/Abstract] OR rhodiola[Title/Abstract] OR glycine[Title/Abstract] OR Vitamin D[Title]) AND (sleep[Title/Abstract] OR stress[Title/Abstract] OR recovery[Title/Abstract] OR muscle[Title/Abstract]) AND (meta-analysis[pt] OR randomized controlled trial[pt]) AND ("2018"[PDAT] : "2026"[PDAT])'),
    ("d5_diet_glycemic", ["#饮食策略"], '("time-restricted eating"[Title/Abstract] OR "early time-restricted"[Title/Abstract] OR "postprandial walking"[Title/Abstract] OR "protein distribution"[Title/Abstract] OR "high-protein breakfast"[Title/Abstract]) AND (glucose[Title/Abstract] OR fat mass[Title/Abstract] OR lean mass[Title/Abstract]) AND (meta-analysis[pt] OR randomized controlled trial[pt]) AND ("2018"[PDAT] : "2026"[PDAT])'),
    ("d6_thermal_exposure", ["#冷热暴露"], '("cold water immersion"[Title/Abstract] OR sauna[Title/Abstract] OR "heat acclimation"[Title/Abstract] OR "hot water immersion"[Title/Abstract] OR cryotherapy[Title/Abstract]) AND (recovery[Title/Abstract] OR blood pressure[Title/Abstract] OR endurance[Title/Abstract] OR hypertrophy[Title/Abstract] OR soreness[Title/Abstract]) AND (meta-analysis[pt] OR randomized controlled trial[pt]) AND ("2016"[PDAT] : "2026"[PDAT])'),
    ("d7_cognitive_fatigue", ["#认知专注"], '("working memory"[Title/Abstract] OR "executive function"[Title/Abstract] OR "mental fatigue"[Title/Abstract] OR "spaced repetition"[Title/Abstract] OR "retrieval practice"[Title/Abstract]) AND ("acute exercise"[Title/Abstract] OR caffeine[Title/Abstract] OR nap[Title/Abstract] OR nature[Title/Abstract] OR hydration[Title/Abstract]) AND (meta-analysis[pt] OR randomized controlled trial[pt]) AND ("2016"[PDAT] : "2026"[PDAT])'),
    ("d8_longevity_biohack", ["#睡眠恢复", "#认知专注"], '("slow breathing"[Title/Abstract] OR "HRV biofeedback"[Title/Abstract] OR breathwork[Title/Abstract] OR "nicotinamide"[Title/Abstract] OR "caloric restriction"[Title/Abstract] OR mindfulness[Title]) AND (cortisol[Title/Abstract] OR anxiety[Title/Abstract] OR blood pressure[Title/Abstract] OR aging[Title/Abstract] OR biological age[Title/Abstract]) AND (meta-analysis[pt] OR randomized controlled trial[pt]) AND ("2018"[PDAT] : "2026"[PDAT])'),
]


def build_porter_convert_prompt(card: dict[str, Any], allow_drop: bool = False) -> str:
    drop_rule = (
        "若该论文通篇只测生僻化验指标或干瘪统计分（如纯HOMA-IR/酶活性/细胞因子），完全换算不出普通人能感知的体重、围度、力量、睡眠分钟、血压、速度、疼痛、近视或风险比例变化，请设 `worth_reading: false` 淘汰！"
        if allow_drop
        else "请设 `worth_reading: true` 并提炼最直观的实测反差。"
    )
    return f"""你是把硬核科学实验讲成「3秒吸睛、直接亮底牌的大白话微卡片」译者。用户在手机连刷时喜欢大白话实验反差故事，但讨厌满屏千篇一律的“XX：YY”冒号标题和“汇总XX项研究/XX名受试者”公文开头！请基于下方英文原文重写并补齐受控短码。

【去留判断】
{drop_rule}

【人话微卡片四大铁律（违者校验器直接拦截）】
1. **彻底封杀科研八股文与统计黑话**：
   - **绝对禁止出现** `PubMed/EMBASE/Cochrane`、`纳入X篇定性系统评价`、`随机效应模型`、`效应量`、`标准差单位`、`±` 正负号、`95%CI`、`p=0.01`、`g=-0.27`、`SMD`、`WMD`、`RR=`、`HR=`、`OR=`、`R²`、`HOMA-IR`！
   - 若原Meta摘要只给了标准化效应量（如 `SMD=-0.60` 或 `g=0.93`），**禁止生硬直译成“0.60个效应量”**！直接译成日常幅度词（如 0.2-0.4写“小幅改善”，0.5-0.7写“中等幅度提升”，0.8以上写“大幅提升”），保留原摘要里真实的篇数、人数、周数或百分比即可！
2. **只讲实验里两组发生了什么反差，绝不当爹下命令、绝不卖关子提问**：
   - **绝对禁止出现** `白练`、`更实用`、`改做`、`别做`、`别用`、`建议你`、`你应该`、`值得尝试`、`首选`！
   - **标题严禁用问号 `?`/`？` 或 `为何/结果意外`**——光看标题就必须直接亮出谁和谁比、结果差在哪！
3. **破除句式模板疲劳（四种亮底牌标题句式 `h` + 动作切入开头）**：
   - **标题不要写冒号 `：` / `:`**，直接用逗号 `，` 或自然连贯短句写清对比，按论文真实结构选定 `h`：
     * `"D"` 双结局分离：`"热水澡末尾冲30至90秒冷水，自报病假少29%，实际生病天数没拉开差距"`
     * `"P"` 同尺直列对比：`"同一批超重者测降压，快走30分钟当天收缩压低5.6mmHg，捏握力器却没反应"`
     * `"T"` 前后分段轨迹：`"卧推只做慢速下放练6周，哪怕彻底停练6周，涨起来的胸围和力量也没退回原点"`
     * `"B"` 区间与代价边界：`"每日步数与较低死亡风险的关联，60岁以上在6千至8千步趋缓，年轻人在8千至1万步"`
   - **`methodText`（`怎么测的`）禁止以“汇总XX项/让XX名/XX名受试者”开头**：第一句直接写**实验怎么对照（什么保持一样、什么被改变）**，人数或篇数自然嵌在句中或后半句（如 `"把每周2次卧推拆成正常推起放下与纯慢速下放两组，34名男生练满6周后再全员停练6周复测"`）。
4. **受控四短码与队列识别（零漂移）**：
   - `a`：1-2个动作码，只能从 {json.dumps(ACTION_CODES, ensure_ascii=False)} 的键名中选；
   - `o`：1-2个结局码（主结局放第1个），只能从 {json.dumps(OUTCOME_CODES, ensure_ascii=False)} 的键名中选；
   - `k`：简短英文下划线具体问题键（格式 `动作_结局_细分焦点`，如 `ecc_str_detraining_bench`）；
   - `h`：`"D"` / `"P"` / `"T"` / `"B"` 四选一；
   - `underlyingObservational`：若该文（含Meta分析）底层研究主要是观察性队列/横断面统计（如计步与死亡率队列荟萃、桑拿与猝死队列），必须填 `true`；若底层为随机对照/交叉干预试验，填 `false`。

【字段长度与数字溯源约束】
- `headline`（<= 35汉字，无句号、无问号、无冒号）；
- `methodText`（`怎么测的`，<= 62汉字，动作对照切入）；
- `resultText`（`结果反差`，<= 78汉字，所有具体小数必须源自英文摘要原文或其简单加减换算，严禁编造或串组）；
- `studyDesign`：{json.dumps(list(STUDY_DESIGNS), ensure_ascii=False)} 选1；`sampleSize`：总人数整数；`studyCount`：荟萃篇数整数；
- `popCategory`：{json.dumps(list(POP_CATEGORIES), ensure_ascii=False)} 选1；`popBadge`（<= 12字客观人群标）；`adverseReported`：true/false；`tags`：{json.dumps(ALLOWED_TAGS, ensure_ascii=False)} 选1-2项。

Title: {card['enTitle']}
Journal: {card['journal']} | Cited: {card['citedCount']} | ExistingTags: {card.get('tags', [])}
Abstract: {card['enAbstract']}

严格输出 JSON 对象：
{{
  "worth_reading": true,
  "studyDesign": "...",
  "underlyingObservational": false,
  "sampleSize": 0,
  "studyCount": 0,
  "popCategory": "...",
  "popBadge": "...",
  "adverseReported": false,
  "a": ["m_..."],
  "o": ["BP"],
  "k": "action_outcome_focus",
  "h": "D/P/T/B",
  "headline": "...",
  "methodText": "...",
  "resultText": "...",
  "tags": ["#..."]
}}"""


def rebuild_porter_pack(force_refresh: bool = False) -> int:
    """Re-annotate and rewrite existing cards into v15 anti-repetition human-story schema (a/o/k/h + non-colon D/P/T/B)."""
    api_key = get_deepseek_key()
    if not api_key:
        print("ERROR: DEEPSEEK_API_KEY missing")
        return 1

    raw_cards = load_cards_pack()
    if not raw_cards:
        print("ERROR: cards_pack.json empty")
        return 1

    cleaned_bad = clean_bad_historical_refs(raw_cards)
    if cleaned_bad:
        print(f"[rebuild-porter] Stripped {cleaned_bad} bad historical supportingRefs.", flush=True)

    protected_ids: set[str] = set()
    if GAP_RESOLUTIONS_PATH.is_file():
        for g in load_existing_gap_resolutions():
            protected_ids.update(g.get("anchorCardIds") or [])
            protected_ids.update(g.get("resolvedCardIds") or [])

    cards: list[dict[str, Any]] = []
    dropped_qual = 0
    for c in raw_cards:
        if c["id"] in protected_ids or has_quantitative_results(c.get("enAbstract") or ""):
            cards.append(c)
        else:
            dropped_qual += 1
            print(f"  [drop-qualitative] {c['id']} | {c.get('headline', '')[:28]}", flush=True)

    print(f"[rebuild-porter] Kept {len(cards)}/{len(raw_cards)} quantitative cards (dropped {dropped_qual} qualitative-only).", flush=True)
    todo_indices = [i for i, c in enumerate(cards) if force_refresh or bool(validate_card(c))]
    print(f"[rebuild-porter] Converting {len(todo_indices)}/{len(cards)} cards via 14 parallel workers...", flush=True)
    if not todo_indices:
        atomic_write_json(CARDS_PACK_PATH, cards)
        return 0

    lock = threading.Lock()
    done_cnt = 0
    failed_ids: list[str] = []

    def convert_one(idx: int) -> None:
        nonlocal done_cnt
        orig = cards[idx]
        messages = [{"role": "user", "content": build_porter_convert_prompt(orig, allow_drop=False)}]
        last_errs: list[str] = []
        for _ in range(3):
            res = call_deepseek(api_key, messages)
            cand = assemble_porter_card(orig, res, orig.get("tags") or ["#认知专注"])
            cand["id"] = orig["id"]
            if orig.get("similarIds"):
                cand["similarIds"] = orig["similarIds"]
            if orig.get("conflicts") is not None:
                cand["conflicts"] = orig["conflicts"]
            errs = validate_card(cand)
            if not errs:
                with lock:
                    cards[idx] = cand
                    done_cnt += 1
                    if done_cnt % 30 == 0 or done_cnt == len(todo_indices):
                        valid_so_far = [x for x in cards if not x.get("_dropped")]
                        atomic_write_json(CARDS_PACK_PATH, valid_so_far)
                        print(
                            f"  [converted {done_cnt}/{len(todo_indices)}] {cand['id']} [{cand['tier']}|{cand['h']}|{cand['a'][0]}->{cand['o'][0]}] {cand['headline'][:26]}",
                            flush=True,
                        )
                return
            last_errs = errs
            messages.append({"role": "assistant", "content": json.dumps(res, ensure_ascii=False)})
            messages.append(
                {
                    "role": "user",
                    "content": "以下校验未通过，请严格选准 a/o/k/h 受控码、把学术统计符号改为大白话、去掉说教词与问号并缩短字数后重新输出 JSON：\n" + "\n".join(f"- {e}" for e in errs),
                }
            )
        with lock:
            failed_ids.append(f"{orig['id']}: {last_errs}")
            print(f"  [WARN] Failed {orig['id']}: {last_errs}", file=sys.stderr, flush=True)

    with concurrent.futures.ThreadPoolExecutor(max_workers=14) as executor:
        futures = [executor.submit(convert_one, idx) for idx in todo_indices]
        for fut in concurrent.futures.as_completed(futures):
            fut.result()

    clean_cards = [c for c in cards if not c.get("_dropped") and not validate_card(c)]
    atomic_write_json(CARDS_PACK_PATH, clean_cards)
    colon_cnt = sum(1 for c in clean_cards if "：" in c["headline"] or ":" in c["headline"])
    print(
        f"[rebuild-porter] Saved {len(clean_cards)} v15 cards (failed={len(failed_ids)}, colon_ratio={colon_cnt}/{len(clean_cards)}={colon_cnt/max(1,len(clean_cards)):.1%}).",
        flush=True,
    )
    return enrich_pack_graph()


ASTRA_12_VEINS: list[dict[str, Any]] = [
    {
        "id": "v1_learning_memory",
        "tags": ["#认知专注"],
        "seed_pmids": ["16507066"],
        "seed_dois": [],
        "pm_queries": [
            '("testing effect"[Title/Abstract] OR "retrieval practice"[Title/Abstract] OR "interleaved practice"[Title/Abstract] OR "pretesting"[Title/Abstract]) AND (retention[Title/Abstract] OR delayed[Title/Abstract] OR restudy[Title/Abstract] OR transfer[Title/Abstract]) AND (experiment[Title/Abstract] OR randomized[Title/Abstract] OR meta-analysis[pt])',
        ],
        "oa_queries": [
            '("retrieval practice" OR "testing effect" OR "interleaved practice") AND ("delayed retention" OR restudy OR metacognitive)',
        ],
    },
    {
        "id": "v2_active_learning_illusion",
        "tags": ["#认知专注"],
        "seed_pmids": ["24758289"],
        "seed_dois": ["10.1073/pnas.1821936116"],
        "pm_queries": [
            '("active learning"[Title/Abstract] OR "note-taking"[Title/Abstract] OR "desirable difficulties"[Title/Abstract] OR "judgment of learning"[Title/Abstract]) AND ("feeling of learning"[Title/Abstract] OR conceptual[Title/Abstract] OR verbatim[Title/Abstract] OR exam[Title/Abstract] OR recall[Title/Abstract])',
        ],
        "oa_queries": [
            '("active learning" OR "laptop note taking" OR "judgments of learning") AND ("actual learning" OR conceptual OR illusion)',
        ],
    },
    {
        "id": "v3_indoor_air_co2",
        "tags": ["#认知专注", "#睡眠恢复"],
        "seed_pmids": ["26502459", "23008272"],
        "seed_dois": ["10.1111/ina.12284"],
        "pm_queries": [
            '("carbon dioxide"[Title/Abstract] OR "ventilation rate"[Title/Abstract] OR "bedroom ventilation"[Title/Abstract] OR bioeffluents[Title/Abstract]) AND ("cognitive function"[Title/Abstract] OR "decision-making"[Title/Abstract] OR "cognitive performance"[Title/Abstract] OR "next-day"[Title/Abstract]) AND (crossover[Title/Abstract] OR randomized[Title/Abstract] OR chamber[Title/Abstract] OR controlled[Title/Abstract])',
        ],
        "oa_queries": [
            '("carbon dioxide" OR bioeffluents OR "bedroom ventilation") AND ("decision-making" OR "cognitive performance") AND (crossover OR chamber)',
        ],
    },
    {
        "id": "v4_melanopic_light_spectrum",
        "tags": ["#睡眠恢复", "#用眼体态"],
        "seed_pmids": ["25535358"],
        "seed_dois": ["10.1038/s42003-023-04598-4"],
        "pm_queries": [
            '(melanopic[Title/Abstract] OR metameric[Title/Abstract] OR "light-emitting eReader"[Title/Abstract] OR "daytime bright light"[Title/Abstract] OR "evening light"[Title/Abstract]) AND (melatonin[Title/Abstract] OR alertness[Title/Abstract] OR sleepiness[Title/Abstract] OR latency[Title/Abstract]) AND (crossover[Title/Abstract] OR randomized[Title/Abstract] OR within-subject[Title/Abstract])',
        ],
        "oa_queries": [
            '(melanopic OR metameric) AND (display OR screen OR evening light) AND (melatonin OR sleep OR alertness)',
        ],
    },
    {
        "id": "v5_speech_acoustic_masking",
        "tags": ["#认知专注"],
        "seed_pmids": ["20855906"],
        "seed_dois": [],
        "pm_queries": [
            '("irrelevant speech"[Title/Abstract] OR "background speech"[Title/Abstract] OR halfalogue[Title/Abstract] OR "sound masking"[Title/Abstract] OR "speech intelligibility"[Title/Abstract]) AND ("working memory"[Title/Abstract] OR "serial recall"[Title/Abstract] OR "reading comprehension"[Title/Abstract] OR distraction[Title/Abstract] OR performance[Title/Abstract])',
        ],
        "oa_queries": [
            '(halfalogue OR "irrelevant speech" OR "speech masking" OR "open-plan office noise") AND ("serial recall" OR "working memory" OR comprehension)',
        ],
    },
    {
        "id": "v6_portion_intake_memory",
        "tags": ["#饮食策略"],
        "seed_pmids": ["21181579", "23446890"],
        "seed_dois": ["10.1371/journal.pone.0050707"],
        "pm_queries": [
            '("episodic memory"[Title/Abstract] OR "meal memory"[Title/Abstract] OR "attentive eating"[Title/Abstract] OR "distracted eating"[Title/Abstract] OR "perceived volume"[Title/Abstract]) AND (satiety[Title/Abstract] OR hunger[Title/Abstract] OR "food intake"[Title/Abstract] OR "later intake"[Title/Abstract] OR snack[Title/Abstract])',
        ],
        "oa_queries": [
            '("episodic memory" OR "attentive eating" OR "refilling soup" OR "perceived volume") AND (satiety OR hunger OR "later food intake")',
        ],
    },
    {
        "id": "v7_food_texture_eating_rate",
        "tags": ["#饮食策略"],
        "seed_pmids": ["31105044", "35636613"],
        "seed_dois": [],
        "pm_queries": [
            '("food texture"[Title/Abstract] OR "eating rate"[Title/Abstract] OR "oral processing"[Title/Abstract] OR "ultra-processed"[Title/Abstract]) AND ("ad libitum"[Title/Abstract] OR "energy intake"[Title/Abstract]) AND (crossover[Title/Abstract] OR randomized[Title/Abstract])',
        ],
        "oa_queries": [
            '("food texture" OR "eating rate") AND ("ultra-processed" OR "ad libitum energy intake") AND (crossover OR randomized)',
        ],
    },
    {
        "id": "v8_walking_creativity_dissociation",
        "tags": ["#认知专注", "#心肺耐力"],
        "seed_pmids": ["24749966"],
        "seed_dois": [],
        "pm_queries": [
            '(walking[Title/Abstract] OR standing[Title/Abstract] OR posture[Title/Abstract]) AND ("divergent thinking"[Title/Abstract] OR "convergent thinking"[Title/Abstract] OR "creative thinking"[Title/Abstract]) AND (experiment[Title/Abstract] OR randomized[Title/Abstract] OR crossover[Title/Abstract])',
        ],
        "oa_queries": [
            '(walking OR "standing desk") AND ("divergent thinking" AND "convergent thinking")',
        ],
    },
    {
        "id": "v9_nap_length_inertia",
        "tags": ["#睡眠恢复", "#认知专注"],
        "seed_pmids": ["16796222", "9406047"],
        "seed_dois": [],
        "pm_queries": [
            '("nap duration"[Title/Abstract] OR "10-min nap"[Title/Abstract] OR "brief nap"[Title/Abstract] OR "sleep inertia"[Title/Abstract] OR "caffeine-nap"[Title/Abstract] OR "coffee nap"[Title/Abstract]) AND (alertness[Title/Abstract] OR vigilance[Title/Abstract] OR cognitive[Title/Abstract]) AND (crossover[Title/Abstract] OR randomized[Title/Abstract] OR counterbalanced[Title/Abstract] OR trial[Title/Abstract])',
        ],
        "oa_queries": [
            '("brief nap" OR "10-minute nap" OR "sleep inertia") AND ("30-minute" OR caffeine) AND (alertness OR cognitive)',
        ],
    },
    {
        "id": "v10_sleep_debt_subjective_blindness",
        "tags": ["#睡眠恢复", "#认知专注"],
        "seed_pmids": ["12683469", "30822512"],
        "seed_dois": [],
        "pm_queries": [
            '("chronic sleep restriction"[Title/Abstract] OR "weekend recovery sleep"[Title/Abstract] OR "sleep debt"[Title/Abstract]) AND ("subjective sleepiness"[Title/Abstract] OR "psychomotor vigilance"[Title/Abstract] OR "insulin sensitivity"[Title/Abstract]) AND (controlled[Title/Abstract] OR randomized[Title/Abstract] OR laboratory[Title/Abstract])',
        ],
        "oa_queries": [
            '("chronic sleep restriction" OR "weekend recovery sleep") AND ("subjective sleepiness" OR "psychomotor vigilance" OR metabolic)',
        ],
    },
    {
        "id": "v11_arousal_reappraisal_selftalk",
        "tags": ["#认知专注"],
        "seed_pmids": ["24364683", "24493822", "21239666"],
        "seed_dois": [],
        "pm_queries": [
            '("anxious arousal"[Title/Abstract] OR "arousal reappraisal"[Title/Abstract] OR "distanced self-talk"[Title/Abstract] OR "third-person self-talk"[Title/Abstract] OR "expressive writing"[Title/Abstract]) AND (anxiety[Title/Abstract] OR stress[Title/Abstract] OR performance[Title/Abstract] OR "public speaking"[Title/Abstract] OR exam[Title/Abstract])',
        ],
        "oa_queries": [
            '("anxious arousal" OR "arousal reappraisal" OR "distanced self-talk" OR "expressive writing") AND ("public speaking" OR "test performance" OR math)',
        ],
    },
    {
        "id": "v12_phone_notification_presence",
        "tags": ["#认知专注", "#用眼体态"],
        "seed_pmids": ["26120906"],
        "seed_dois": ["10.1037/xhp0000109", "10.1086/691462"],
        "pm_queries": [
            '("phone notifications"[Title/Abstract] OR "smartphone presence"[Title/Abstract] OR "smartphone notifications"[Title/Abstract] OR "mere presence"[Title/Abstract] OR "20-20-20"[Title/Abstract]) AND ("sustained attention"[Title/Abstract] OR "working memory"[Title/Abstract] OR "cognitive capacity"[Title/Abstract] OR "dry eye"[Title/Abstract] OR asthenopia[Title/Abstract])',
        ],
        "oa_queries": [
            '("smartphone presence" OR "cell phone notifications" OR "brain drain") AND ("working memory" OR "sustained attention" OR "cognitive capacity")',
        ],
    },
]


def mine_astra_veins(max_new: int = 60) -> int:
    """Mine 12 verified cross-disciplinary high-contrast behavioral/cognitive/environmental veins with Blind-Result Gate."""
    api_key = get_deepseek_key()
    if not api_key:
        print("ERROR: DEEPSEEK_API_KEY missing")
        return 1

    cards = load_cards_pack()
    ledger = load_ledger()
    existing_ids = {c["id"] for c in cards}
    for c in cards:
        for mid in c.get("mergedFromIds") or []:
            existing_ids.add(mid)
    seen_fps = {paper_fingerprint(c) for c in cards}

    # Ensure embeddings are ready so select_similar_cards recalls exact semantic neighbors
    get_card_embeddings(cards)

    by_vein: dict[str, list[tuple[dict[str, Any], list[str]]]] = {v["id"]: [] for v in ASTRA_12_VEINS}

    for vein in ASTRA_12_VEINS:
        vid = vein["id"]
        vtags = vein["tags"]
        v_added = 0

        def try_enqueue(rec: dict[str, Any] | None, is_seed: bool = False) -> None:
            nonlocal v_added
            if not rec:
                return
            if is_seed:
                rec["classic_role"] = "astra_seed"
            fp = paper_fingerprint(rec)
            cid = make_card_id(rec)
            if fp in seen_fps or cid in existing_ids:
                return
            if not is_seed and fp in ledger["entries"]:
                return
            if not has_quantitative_results(rec.get("enAbstract") or ""):
                return
            seen_fps.add(fp)
            by_vein[vid].append((rec, vtags))
            v_added += 1

        # 1. Exact verified landmark seed PMIDs & DOIs first
        if vein.get("seed_pmids"):
            try:
                for srec in fetch_pubmed_by_pmids(vein["seed_pmids"], domain_id=vid, skip_clinical_filter=True):
                    try_enqueue(srec, is_seed=True)
                time.sleep(0.34)
            except Exception as exc:
                print(f"  [warn] seed pmid {vid}: {exc}", file=sys.stderr, flush=True)

        for sdoi in vein.get("seed_dois", []):
            try:
                oa_item = fetch_openalex_by_doi(sdoi)
                if oa_item:
                    title = clean_text(oa_item.get("title") or oa_item.get("display_name") or "")
                    abstract = reconstruct_openalex_abstract(oa_item.get("abstract_inverted_index"))
                    if title and len(abstract) >= 140:
                        rec = normalize_openalex_record(oa_item, vid)
                        if not rec:
                            # Bypass clinical title substring false positive on verified seed DOI
                            src_obj = (oa_item.get("primary_location") or {}).get("source") or {}
                            j_title = src_obj.get("display_name") or "Journal"
                            yr = str(oa_item.get("publication_year") or "").strip()
                            rec = {
                                "source": "openalex",
                                "domain_id": vid,
                                "pmid": "",
                                "doi": sdoi,
                                "doiUrl": f"https://doi.org/{sdoi}",
                                "journal": f"{clean_text(j_title)} · {yr}" if yr else clean_text(j_title),
                                "citedCount": int(oa_item.get("cited_by_count") or 0),
                                "isOpenAccess": bool((oa_item.get("open_access") or {}).get("is_oa")),
                                "enTitle": title,
                                "enAuthors": format_authors_openalex(oa_item),
                                "enAbstract": abstract,
                            }
                        try_enqueue(rec, is_seed=True)
            except Exception as exc:
                print(f"  [warn] seed doi {vid} {sdoi}: {exc}", file=sys.stderr, flush=True)

        # 2. PubMed boolean vein queries
        for pmq in vein.get("pm_queries", []):
            try:
                for rec in fetch_pubmed_candidates(pmq, retmax=22, domain_id=vid):
                    try_enqueue(rec, is_seed=False)
                time.sleep(0.35)
            except Exception as exc:
                print(f"  [warn] pubmed {vid}: {exc}", file=sys.stderr, flush=True)

        # 3. OpenAlex vein queries (allowing 2000+ landmark behavioral/cognitive experiments)
        for oaq in vein.get("oa_queries", []):
            try:
                for raw in fetch_openalex(oaq, per_page=20, use_title_abs=True, page=1, from_date="2000-01-01"):
                    try_enqueue(normalize_openalex_record(raw, vid), is_seed=False)
            except Exception as exc:
                print(f"  [warn] openalex {vid}: {exc}", file=sys.stderr, flush=True)

        print(f"  [vein {vid}] +{v_added} quantitative candidates", flush=True)

    # Interleave round-robin across all 12 veins (seeds are at index 0..k of each vein!)
    interleaved: list[tuple[dict[str, Any], list[str]]] = []
    while any(by_vein.values()):
        for vid in [v["id"] for v in ASTRA_12_VEINS]:
            if by_vein[vid]:
                interleaved.append(by_vein[vid].pop(0))

    print(f"[mine-veins] Distilling up to {max_new} non-trivial cross-disciplinary cards from {len(interleaved)} candidates...", flush=True)
    if not interleaved:
        return 0

    start_count = len(cards)
    target_total = start_count + max_new
    lock = threading.Lock()
    state = {"idx": 0, "stop": False, "added": 0, "rejected": 0}

    def worker() -> None:
        while True:
            with lock:
                if state["stop"] or len(cards) >= target_total or state["idx"] >= len(interleaved):
                    return
                cand, v_tags = interleaved[state["idx"]]
                state["idx"] += 1
                sim_summaries = select_similar_cards(cand, cards, v_tags, limit=20)

            fp = paper_fingerprint(cand)
            try:
                ok, payload = distill_with_deepseek(api_key, cand, sim_summaries, v_tags)
            except Exception as exc:
                msg = str(exc)
                print(f"  [err] {fp}: {msg[:80]}", file=sys.stderr, flush=True)
                if "401" in msg or "402" in msg or "Insufficient Balance" in msg:
                    with lock:
                        state["stop"] = True
                    return
                continue

            with lock:
                if state["stop"] or len(cards) >= target_total:
                    return
                if ok and isinstance(payload, dict) and payload["id"] not in existing_ids:
                    cards.append(payload)
                    existing_ids.add(payload["id"])
                    state["added"] += 1
                    ledger["entries"][fp] = {"status": "pass", "cardId": payload["id"], "at": now_iso(), "source": cand.get("domain_id", "astra_vein")}
                    print(
                        f"  [vein +{state['added']}/{max_new} | {cand.get('domain_id')}] {payload['id']} [{payload['tier']}|{payload['h']}|{payload['a'][0]}->{payload['o'][0]}] {payload['headline']}",
                        flush=True,
                    )
                    if state["added"] % 10 == 0 or len(cards) >= target_total:
                        atomic_write_json(CARDS_PACK_PATH, cards)
                        save_ledger(ledger)
                else:
                    state["rejected"] += 1
                    ledger["entries"][fp] = {"status": "reject", "reason": str(payload)[:140], "at": now_iso()}

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as executor:
        futs = [executor.submit(worker) for _ in range(12)]
        for f in concurrent.futures.as_completed(futs):
            f.result()

    atomic_write_json(CARDS_PACK_PATH, cards)
    save_ledger(ledger)
    print(f"[mine-veins] Added {state['added']} cross-disciplinary contrast cards (rejected_by_gate={state['rejected']}, total={len(cards)}).", flush=True)
    return enrich_pack_graph()


def expand_porter_pack(target_total: int = 420) -> int:
    """Expand card pool to target_total using cached quantitative records + 12-domain PubMed E-utilities & OpenAlex."""
    api_key = get_deepseek_key()
    if not api_key:
        print("ERROR: DEEPSEEK_API_KEY missing")
        return 1

    cards = load_cards_pack()
    ledger = load_ledger()
    existing_ids = {c["id"] for c in cards}
    for c in cards:
        for mid in c.get("mergedFromIds") or []:
            existing_ids.add(mid)
    seen_fps = {paper_fingerprint(c) for c in cards}

    pool: list[tuple[dict[str, Any], list[str]]] = []
    dom_tag_map = {d["id"]: d["default_tags"] for d in DOMAINS}

    # 1. Load unused quantitative candidates from local cache first
    if CANDIDATES_CACHE_PATH.is_file():
        cached_cands = json.loads(CANDIDATES_CACHE_PATH.read_text(encoding="utf-8"))
        for item in cached_cands:
            fp = paper_fingerprint(item)
            cid = make_card_id(item)
            if fp in seen_fps or cid in existing_ids or fp in ledger["entries"]:
                continue
            if is_clinical_or_excluded_title((item.get("enTitle") or "").lower(), (item.get("enAbstract") or "").lower()):
                continue
            if not has_quantitative_results(item.get("enAbstract") or ""):
                continue
            seen_fps.add(fp)
            pool.append((item, dom_tag_map.get(item.get("domain_id", ""), ["#认知专注"])))

    print(f"[expand-porter] Current cards: {len(cards)} | Unused cached quant candidates: {len(pool)}", flush=True)

    # 2. Fetch fresh quantitative PubMed RCTs & Meta-analyses across all 12 domains (polite 0.36s spacing for NCBI)
    all_pm_specs: list[tuple[str, list[str], str]] = list(EXTRA_PUBMED_QUERIES)
    for dom in DOMAINS:
        for pmq in dom.get("pm_queries", []):
            all_pm_specs.append((dom["id"], dom["default_tags"], pmq))

    for dom_id, d_tags, pmq in all_pm_specs:
        if len(cards) + int(len(pool) * 0.72) >= target_total + 90:
            break
        try:
            recs = fetch_pubmed_candidates(pmq, retmax=42, domain_id=dom_id)
            added = 0
            for rec in recs:
                fp = paper_fingerprint(rec)
                cid = make_card_id(rec)
                if fp in seen_fps or cid in existing_ids or fp in ledger["entries"]:
                    continue
                if not has_quantitative_results(rec.get("enAbstract") or ""):
                    continue
                seen_fps.add(fp)
                pool.append((rec, d_tags))
                added += 1
            print(f"  [pubmed {dom_id}] +{added} quantitative candidates (pool={len(pool)})", flush=True)
            time.sleep(0.36)
        except Exception as exc:
            print(f"  [warn] pubmed {dom_id} err: {exc}", file=sys.stderr, flush=True)

    # 3. Interleave candidates by domain so topics stay balanced
    by_dom: dict[str, list[tuple[dict[str, Any], list[str]]]] = {}
    for rec, d_tags in pool:
        by_dom.setdefault(rec.get("domain_id", "misc"), []).append((rec, d_tags))
    interleaved: list[tuple[dict[str, Any], list[str]]] = []
    while any(by_dom.values()):
        for k in list(by_dom.keys()):
            if by_dom[k]:
                interleaved.append(by_dom[k].pop(0))

    needed = max(0, target_total - len(cards))
    print(f"[expand-porter] Distilling from {len(interleaved)} interleaved candidates to add ~{needed} cards (target={target_total})...", flush=True)
    if needed == 0 or not interleaved:
        return enrich_pack_graph()

    lock = threading.Lock()
    state = {"idx": 0, "flushed_at": len(cards), "stop": False}

    def worker() -> None:
        while True:
            with lock:
                if state["stop"] or len(cards) >= target_total or state["idx"] >= len(interleaved):
                    return
                cand, d_tags = interleaved[state["idx"]]
                state["idx"] += 1
                recent_hls = select_similar_cards(cand, cards, d_tags, limit=20)

            fp = paper_fingerprint(cand)
            try:
                ok, payload = distill_with_deepseek(api_key, cand, recent_hls, d_tags)
            except Exception as exc:
                msg = str(exc)
                print(f"  [err] {fp}: {msg[:80]}", file=sys.stderr, flush=True)
                if "401" in msg or "402" in msg or "Insufficient Balance" in msg:
                    with lock:
                        state["stop"] = True
                    return
                continue

            with lock:
                if state["stop"] or len(cards) >= target_total:
                    return
                if ok and isinstance(payload, dict) and payload["id"] not in existing_ids:
                    cards.append(payload)
                    existing_ids.add(payload["id"])
                    ledger["entries"][fp] = {"status": "pass", "cardId": payload["id"], "at": now_iso()}
                    if len(cards) % 15 == 0 or len(cards) >= target_total:
                        atomic_write_json(CARDS_PACK_PATH, cards)
                        save_ledger(ledger)
                        print(
                            f"  [expand {len(cards)}/{target_total}] {payload['id']} [{payload['tier']}|{payload['designBadge']}] {payload['headline'][:24]}",
                            flush=True,
                        )
                else:
                    ledger["entries"][fp] = {"status": "reject", "reason": str(payload)[:120], "at": now_iso()}

    with concurrent.futures.ThreadPoolExecutor(max_workers=14) as executor:
        futs = [executor.submit(worker) for _ in range(14)]
        for f in concurrent.futures.as_completed(futs):
            f.result()

    atomic_write_json(CARDS_PACK_PATH, cards)
    save_ledger(ledger)
    print(f"[expand-porter] Reached {len(cards)} cards -> enriching KNN & conflict graph...", flush=True)
    return enrich_pack_graph()


EXPANSION_30_VEINS: list[dict[str, Any]] = [
    # Group A: #认知专注 (Memory, Metacognitive Illusions, Attention, Sound, Environment, Choice)
    {
        "id": "x01_interleaved_spaced_illusion",
        "tags": ["#认知专注"],
        "pm_queries": [
            '("interleaved practice"[Title/Abstract] OR "interleaving"[Title/Abstract] OR "spaced practice"[Title/Abstract] OR "distributed practice"[Title/Abstract]) AND ("blocked practice"[Title/Abstract] OR "massed"[Title/Abstract] OR retention[Title/Abstract] OR "judgments of learning"[Title/Abstract])',
        ],
        "oa_queries": [
            '("interleaved practice" OR "spaced learning") AND ("blocked practice" OR "massed practice") AND (retention OR illusion OR test)',
        ],
    },
    {
        "id": "x02_pretest_generation_error",
        "tags": ["#认知专注"],
        "pm_queries": [
            '(pretesting[Title/Abstract] OR "prequestion"[Title/Abstract] OR "errorful generation"[Title/Abstract] OR "unsuccessful retrieval"[Title/Abstract] OR "generation effect"[Title/Abstract]) AND (retention[Title/Abstract] OR recall[Title/Abstract] OR feedback[Title/Abstract] OR learning[Title/Abstract])',
        ],
        "oa_queries": [
            '("unsuccessful retrieval" OR pretesting OR "prequestions") AND ("subsequent learning" OR retention OR recall)',
        ],
    },
    {
        "id": "x03_drawing_aloud_note_enactment",
        "tags": ["#认知专注"],
        "pm_queries": [
            '("drawing effect"[Title/Abstract] OR "production effect"[Title/Abstract] OR "reading aloud"[Title/Abstract] OR "longhand"[Title/Abstract] OR "learning by teaching"[Title/Abstract]) AND (memory[Title/Abstract] OR recall[Title/Abstract] OR retention[Title/Abstract] OR comprehension[Title/Abstract])',
        ],
        "oa_queries": [
            '("drawing effect" OR "production effect" OR "teaching expectancy" OR "handwriting versus typing") AND (memory OR recall OR learning)',
        ],
    },
    {
        "id": "x04_digital_offloading_photo_phone",
        "tags": ["#认知专注"],
        "pm_queries": [
            '("photo-taking"[Title/Abstract] OR "cognitive offloading"[Title/Abstract] OR "smartphone"[Title/Abstract] OR "media multitasking"[Title/Abstract]) AND (memory[Title/Abstract] OR recall[Title/Abstract] OR "working memory"[Title/Abstract] OR "reading comprehension"[Title/Abstract]) AND (experiment[Title/Abstract] OR randomized[Title/Abstract] OR crossover[Title/Abstract])',
        ],
        "oa_queries": [
            '("photo-taking impairment" OR "cognitive offloading" OR "batching notifications") AND (memory OR attention OR well-being)',
        ],
    },
    {
        "id": "x05_music_lyrics_ambient_binaural",
        "tags": ["#认知专注"],
        "pm_queries": [
            '("background music"[Title/Abstract] OR lyrics[Title/Abstract] OR "binaural beats"[Title/Abstract] OR "ambient noise"[Title/Abstract] OR "white noise"[Title/Abstract]) AND ("reading comprehension"[Title/Abstract] OR "working memory"[Title/Abstract] OR creativity[Title/Abstract] OR vigilance[Title/Abstract]) AND (experiment[Title/Abstract] OR randomized[Title/Abstract] OR crossover[Title/Abstract] OR meta-analysis[pt])',
        ],
        "oa_queries": [
            '("background music" AND lyrics AND "reading comprehension") OR ("binaural beats" AND "working memory" AND randomized)',
        ],
    },
    {
        "id": "x06_nature_microbreak_restoration",
        "tags": ["#认知专注", "#睡眠恢复"],
        "pm_queries": [
            '("nature walk"[Title/Abstract] OR "green micro-breaks"[Title/Abstract] OR "natural environment"[Title/Abstract] OR "urban environment"[Title/Abstract] OR "indoor plants"[Title/Abstract]) AND ("directed attention"[Title/Abstract] OR rumination[Title/Abstract] OR "working memory"[Title/Abstract] OR "sustained attention"[Title/Abstract]) AND (randomized[Title/Abstract] OR crossover[Title/Abstract] OR experiment[Title/Abstract])',
        ],
        "oa_queries": [
            '("nature walk" AND "urban walk") AND ("working memory" OR rumination OR attention)',
        ],
    },
    {
        "id": "x07_hydration_gum_vigilance",
        "tags": ["#认知专注", "#饮食策略"],
        "pm_queries": [
            '("mild dehydration"[Title/Abstract] OR "water supplementation"[Title/Abstract] OR "drinking water"[Title/Abstract] OR "chewing gum"[Title/Abstract]) AND (vigilance[Title/Abstract] OR mood[Title/Abstract] OR alertness[Title/Abstract] OR "working memory"[Title/Abstract] OR fatigue[Title/Abstract]) AND (randomized[Title/Abstract] OR crossover[Title/Abstract] OR meta-analysis[pt])',
        ],
        "oa_queries": [
            '("mild dehydration" OR "chewing gum") AND (alertness OR vigilance OR "working memory") AND (crossover OR randomized)',
        ],
    },
    {
        "id": "x08_selftalk_ifthen_friction",
        "tags": ["#认知专注"],
        "pm_queries": [
            '("implementation intentions"[Title/Abstract] OR "self-talk"[Title/Abstract] OR "temptation bundling"[Title/Abstract] OR "mental contrasting"[Title/Abstract]) AND (exercise[Title/Abstract] OR performance[Title/Abstract] OR adherence[Title/Abstract] OR endurance[Title/Abstract] OR behavior[Title/Abstract]) AND (randomized[Title/Abstract] OR meta-analysis[pt] OR experiment[Title/Abstract])',
        ],
        "oa_queries": [
            '("implementation intentions" OR "instructional self-talk" OR "motivational self-talk") AND (performance OR adherence) AND (meta-analysis OR randomized)',
        ],
    },
    # Group B: #用眼体态 (Vision, Blink, Sit-Stand Ergonomics, Neck/Back Micro-Exercise, Footwear/Cadence)
    {
        "id": "x09_blue_lens_blink_screen_eye",
        "tags": ["#用眼体态"],
        "pm_queries": [
            '("blue-light filtering"[Title/Abstract] OR "blue-blocking"[Title/Abstract] OR "digital eye strain"[Title/Abstract] OR "computer vision syndrome"[Title/Abstract] OR "blink rate"[Title/Abstract] OR "e-ink"[Title/Abstract]) AND ("eye strain"[Title/Abstract] OR asthenopia[Title/Abstract] OR "visual fatigue"[Title/Abstract] OR "tear film"[Title/Abstract]) AND (randomized[Title/Abstract] OR crossover[Title/Abstract] OR meta-analysis[pt] OR systematic[sb])',
        ],
        "oa_queries": [
            '("blue-light filtering spectacles" OR "computer vision syndrome" OR "paper versus screen reading") AND ("visual fatigue" OR blink OR comprehension)',
        ],
    },
    {
        "id": "x10_sit_stand_desk_ratio",
        "tags": ["#用眼体态", "#心肺耐力"],
        "pm_queries": [
            '("sit-stand"[Title/Abstract] OR "standing desk"[Title/Abstract] OR "active workstation"[Title/Abstract] OR "treadmill desk"[Title/Abstract]) AND (discomfort[Title/Abstract] OR productivity[Title/Abstract] OR "low back"[Title/Abstract] OR typing[Title/Abstract] OR vascular[Title/Abstract]) AND (randomized[Title/Abstract] OR crossover[Title/Abstract] OR meta-analysis[pt])',
        ],
        "oa_queries": [
            '("sit-stand desk" OR "treadmill desk" OR "prolonged standing") AND (discomfort OR typing OR productivity) AND (crossover OR randomized)',
        ],
    },
    {
        "id": "x11_office_neck_posture_microexercise",
        "tags": ["#用眼体态", "#力量抗阻"],
        "pm_queries": [
            '("office workers"[Title/Abstract] OR "computer users"[Title/Abstract] OR "forward head posture"[Title/Abstract] OR "slumped posture"[Title/Abstract]) AND ("neck pain"[Title/Abstract] OR "shoulder pain"[Title/Abstract] OR "elastic band"[Title/Abstract] OR ergonomic[Title/Abstract]) AND (randomized[Title/Abstract] OR meta-analysis[pt] OR crossover[Title/Abstract])',
        ],
        "oa_queries": [
            '("office workers" AND "neck pain" AND "strength training" AND randomized) OR ("upright posture" AND "slumped" AND mood)',
        ],
    },
    {
        "id": "x12_footwear_cadence_joint_load",
        "tags": ["#用眼体态", "#心肺耐力"],
        "pm_queries": [
            '("step rate"[Title/Abstract] OR cadence[Title/Abstract] OR "minimalist shoes"[Title/Abstract] OR "footwear"[Title/Abstract] OR barefoot[Title/Abstract]) AND ("patellofemoral"[Title/Abstract] OR "knee load"[Title/Abstract] OR "foot muscle"[Title/Abstract] OR "running economy"[Title/Abstract] OR injury[Title/Abstract]) AND (randomized[Title/Abstract] OR crossover[Title/Abstract] OR meta-analysis[pt])',
        ],
        "oa_queries": [
            '("minimalist shoes" OR "step rate manipulation" OR "running cadence") AND ("foot muscle" OR "knee joint load" OR "running economy")',
        ],
    },
    # Group C: #饮食策略 (Chewing/Preload, Breakfast Timing, Resistant Starch/Kiwi, Fermented Foods, Water/NNS, Sensory Satiety)
    {
        "id": "x13_chewing_preload_solid_liquid",
        "tags": ["#饮食策略"],
        "pm_queries": [
            '(mastication[Title/Abstract] OR "chewing"[Title/Abstract] OR "solid versus liquid"[Title/Abstract] OR "soup preload"[Title/Abstract] OR "eating slowly"[Title/Abstract]) AND ("energy intake"[Title/Abstract] OR satiety[Title/Abstract] OR ghrelin[Title/Abstract] OR "postprandial"[Title/Abstract]) AND (randomized[Title/Abstract] OR crossover[Title/Abstract] OR meta-analysis[pt])',
        ],
        "oa_queries": [
            '(chewing OR mastication OR "soup preload") AND ("ad libitum energy intake" OR satiety) AND (crossover OR meta-analysis)',
        ],
    },
    {
        "id": "x14_breakfast_skipping_frontloading",
        "tags": ["#饮食策略"],
        "pm_queries": [
            '("breakfast skipping"[Title/Abstract] OR "skipping breakfast"[Title/Abstract] OR "morning loaded"[Title/Abstract] OR "big breakfast"[Title/Abstract] OR "calorie distribution"[Title/Abstract]) AND ("weight loss"[Title/Abstract] OR hunger[Title/Abstract] OR "energy expenditure"[Title/Abstract] OR glycemic[Title/Abstract]) AND (randomized[Title/Abstract] OR crossover[Title/Abstract] OR meta-analysis[pt])',
        ],
        "oa_queries": [
            '("skipping breakfast" OR "morning vs evening energy intake") AND ("weight loss" OR hunger) AND (randomized OR crossover OR meta-analysis)',
        ],
    },
    {
        "id": "x15_cooled_starch_kiwi_fiber",
        "tags": ["#饮食策略"],
        "pm_queries": [
            '("resistant starch"[Title/Abstract] OR "cooling and reheating"[Title/Abstract] OR "cooled rice"[Title/Abstract] OR kiwifruit[Title/Abstract] OR "oat beta-glucan"[Title/Abstract]) AND ("glycemic response"[Title/Abstract] OR "postprandial glucose"[Title/Abstract] OR constipation[Title/Abstract] OR bloating[Title/Abstract]) AND (randomized[Title/Abstract] OR crossover[Title/Abstract] OR meta-analysis[pt])',
        ],
        "oa_queries": [
            '("cooled rice" OR "retrograded starch" OR "green kiwifruit psyllium") AND ("postprandial glucose" OR constipation)',
        ],
    },
    {
        "id": "x16_fermented_microbiome_diet",
        "tags": ["#饮食策略"],
        "pm_queries": [
            '("fermented foods"[Title/Abstract] OR kefir[Title/Abstract] OR kimchi[Title/Abstract] OR "Mediterranean diet"[Title/Abstract] OR "polyphenol"[Title/Abstract]) AND ("microbiota diversity"[Title/Abstract] OR inflammation[Title/Abstract] OR mood[Title/Abstract] OR gastrointestinal[Title/Abstract]) AND (randomized[Title/Abstract] OR crossover[Title/Abstract] OR meta-analysis[pt])',
        ],
        "oa_queries": [
            '("fermented-food diet" OR "fermented foods") AND ("microbiome diversity" OR inflammatory) AND randomized',
        ],
    },
    {
        "id": "x17_water_preload_sweeteners",
        "tags": ["#饮食策略"],
        "pm_queries": [
            '("non-nutritive sweeteners"[Title/Abstract] OR "low-calorie sweeteners"[Title/Abstract] OR "premeal water"[Title/Abstract] OR "water preload"[Title/Abstract] OR "beverage hydration index"[Title/Abstract]) AND ("weight loss"[Title/Abstract] OR "body weight"[Title/Abstract] OR "energy intake"[Title/Abstract] OR "fluid retention"[Title/Abstract]) AND (randomized[Title/Abstract] OR crossover[Title/Abstract] OR meta-analysis[pt])',
        ],
        "oa_queries": [
            '("water preload" OR "non-nutritive sweetened beverages versus water" OR "beverage hydration index") AND ("weight loss" OR hydration)',
        ],
    },
    {
        "id": "x18_plate_variety_menu_labeling",
        "tags": ["#饮食策略"],
        "pm_queries": [
            '("sensory-specific satiety"[Title/Abstract] OR "dietary variety"[Title/Abstract] OR "plate size"[Title/Abstract] OR "calorie labeling"[Title/Abstract] OR "pace labeling"[Title/Abstract]) AND ("food intake"[Title/Abstract] OR "energy intake"[Title/Abstract] OR "calories ordered"[Title/Abstract]) AND (randomized[Title/Abstract] OR experiment[Title/Abstract] OR meta-analysis[pt])',
        ],
        "oa_queries": [
            '("physical activity calorie equivalent" OR "sensory-specific satiety" OR "smaller plates meta-analysis") AND ("energy intake" OR calories)',
        ],
    },
    # Group D: #补剂摄入 & Oral/Micro-Interventions
    {
        "id": "x19_caffeine_habituation_theanine",
        "tags": ["#补剂摄入", "#认知专注"],
        "pm_queries": [
            '("habitual caffeine"[Title/Abstract] OR "caffeine withdrawal"[Title/Abstract] OR "L-theanine"[Title/Abstract] OR "caffeine gum"[Title/Abstract]) AND (ergogenic[Title/Abstract] OR attention[Title/Abstract] OR endurance[Title/Abstract] OR strength[Title/Abstract] OR jitteriness[Title/Abstract]) AND (randomized[Title/Abstract] OR crossover[Title/Abstract] OR meta-analysis[pt])',
        ],
        "oa_queries": [
            '("habitual caffeine intake" AND ergogenic) OR ("L-theanine and caffeine" AND attention AND crossover)',
        ],
    },
    {
        "id": "x20_creatine_cognition_vegetarian",
        "tags": ["#补剂摄入", "#认知专注"],
        "pm_queries": [
            '(creatine[Title/Abstract]) AND (memory[Title/Abstract] OR "cognitive performance"[Title/Abstract] OR "mental fatigue"[Title/Abstract] OR vegetarian[Title/Abstract] OR "sleep deprivation"[Title/Abstract]) AND (randomized[Title/Abstract] OR crossover[Title/Abstract] OR meta-analysis[pt])',
        ],
        "oa_queries": [
            '("creatine supplementation") AND (memory OR "cognitive performance" OR vegetarian) AND (randomized OR meta-analysis)',
        ],
    },
    {
        "id": "x21_collagen_cherry_curcumin_bicarb",
        "tags": ["#补剂摄入", "#力量抗阻"],
        "pm_queries": [
            '("gelatin"[Title/Abstract] OR "collagen synthesis"[Title/Abstract] OR "tart cherry"[Title/Abstract] OR curcumin[Title/Abstract] OR "sodium bicarbonate"[Title/Abstract] OR citrulline[Title/Abstract]) AND (soreness[Title/Abstract] OR recovery[Title/Abstract] OR tendon[Title/Abstract] OR performance[Title/Abstract]) AND (randomized[Title/Abstract] OR crossover[Title/Abstract] OR meta-analysis[pt])',
        ],
        "oa_queries": [
            '("vitamin C-enriched gelatin" OR "tart cherry juice recovery" OR "curcumin muscle soreness") AND (randomized OR meta-analysis)',
        ],
    },
    {
        "id": "x22_melatonin_zinc_oral_hygiene",
        "tags": ["#补剂摄入", "#用眼体态"],
        "pm_queries": [
            '("zinc lozenges"[Title/Abstract] OR "low-dose melatonin"[Title/Abstract] OR "interdental brushes"[Title/Abstract] OR "water flosser"[Title/Abstract] OR "post-brushing rinsing"[Title/Abstract]) AND ("common cold"[Title/Abstract] OR "phase shift"[Title/Abstract] OR gingivitis[Title/Abstract] OR plaque[Title/Abstract] OR caries[Title/Abstract]) AND (randomized[Title/Abstract] OR crossover[Title/Abstract] OR meta-analysis[pt])',
        ],
        "oa_queries": [
            '("zinc lozenges common cold" OR "interdental brush versus dental floss" OR "waterjet versus floss") AND (randomized OR meta-analysis)',
        ],
    },
    # Group E: #冷热暴露 & #睡眠恢复
    {
        "id": "x23_palm_cooling_menthol_ice",
        "tags": ["#冷热暴露", "#心肺耐力"],
        "pm_queries": [
            '("palm cooling"[Title/Abstract] OR "inter-set cooling"[Title/Abstract] OR "menthol mouth rinse"[Title/Abstract] OR "precooling"[Title/Abstract] OR "cold vest"[Title/Abstract]) AND ("bench press"[Title/Abstract] OR "pull-up"[Title/Abstract] OR endurance[Title/Abstract] OR "thermal sensation"[Title/Abstract] OR "time trial"[Title/Abstract]) AND (randomized[Title/Abstract] OR crossover[Title/Abstract] OR meta-analysis[pt])',
        ],
        "oa_queries": [
            '("palm cooling" OR "L-menthol mouth rinse") AND (work volume OR endurance OR thermal) AND (crossover OR randomized)',
        ],
    },
    {
        "id": "x24_passive_heating_hotbath_sauna",
        "tags": ["#冷热暴露", "#心肺耐力"],
        "pm_queries": [
            '("passive heating"[Title/Abstract] OR "hot water immersion"[Title/Abstract] OR "Finnish sauna"[Title/Abstract] OR "waon therapy"[Title/Abstract] OR "whole-body hyperthermia"[Title/Abstract]) AND ("arterial stiffness"[Title/Abstract] OR glucose[Title/Abstract] OR "energy expenditure"[Title/Abstract] OR vascular[Title/Abstract] OR mood[Title/Abstract]) AND (randomized[Title/Abstract] OR crossover[Title/Abstract] OR meta-analysis[pt])',
        ],
        "oa_queries": [
            '("hot water immersion" OR "passive heat therapy") AND ("glycemic" OR "vascular function" OR "energy expenditure") AND (crossover OR randomized)',
        ],
    },
    {
        "id": "x25_bed_socks_posture_pinknoise_blanket",
        "tags": ["#睡眠恢复"],
        "pm_queries": [
            '("bed socks"[Title/Abstract] OR "foot warming"[Title/Abstract] OR "weighted blanket"[Title/Abstract] OR "pink noise"[Title/Abstract] OR "sleeping position"[Title/Abstract] OR "eye mask"[Title/Abstract]) AND ("sleep onset"[Title/Abstract] OR "slow-wave sleep"[Title/Abstract] OR insomnia[Title/Abstract] OR memory[Title/Abstract] OR reflux[Title/Abstract]) AND (randomized[Title/Abstract] OR crossover[Title/Abstract] OR meta-analysis[pt])',
        ],
        "oa_queries": [
            '("wearing eye mask overnight memory" OR "foot warming sleep latency" OR "weighted blanket insomnia" OR "left lateral position reflux")',
        ],
    },
    {
        "id": "x26_snooze_camping_evening_exercise",
        "tags": ["#睡眠恢复"],
        "pm_queries": [
            '(snoozing[Title/Abstract] OR "morning alarm"[Title/Abstract] OR "natural light-dark"[Title/Abstract] OR "evening high-intensity"[Title/Abstract] OR "bedtime procrastination"[Title/Abstract]) AND ("sleep inertia"[Title/Abstract] OR melatonin[Title/Abstract] OR "sleep architecture"[Title/Abstract] OR circadian[Title/Abstract]) AND (randomized[Title/Abstract] OR crossover[Title/Abstract] OR meta-analysis[pt])',
        ],
        "oa_queries": [
            '(snoozing AND "sleep inertia") OR ("entrainment of the human circadian clock to the natural light-dark cycle")',
        ],
    },
    # Group F: Fresh Non-Duplicate Contrast Angles in #心肺耐力 & #力量抗阻
    {
        "id": "x27_exercise_snacks_weekend_warrior",
        "tags": ["#心肺耐力"],
        "pm_queries": [
            '("exercise snacks"[Title/Abstract] OR "stair climbing"[Title/Abstract] OR "vigorous intermittent lifestyle"[Title/Abstract] OR "weekend warrior"[Title/Abstract]) AND (VO2peak[Title/Abstract] OR cardiorespiratory[Title/Abstract] OR insulin[Title/Abstract] OR mortality[Title/Abstract]) AND (randomized[Title/Abstract] OR crossover[Title/Abstract] OR meta-analysis[pt] OR cohort[Title/Abstract])',
        ],
        "oa_queries": [
            '("exercise snacks" OR "stair climbing snacks" OR "weekend warrior") AND (cardiorespiratory OR insulin OR mortality)',
        ],
    },
    {
        "id": "x28_downhill_descending_eccentric",
        "tags": ["#心肺耐力", "#力量抗阻"],
        "pm_queries": [
            '("descending stairs"[Title/Abstract] OR "downhill walking"[Title/Abstract] OR "downhill running"[Title/Abstract] OR "eccentric cycling"[Title/Abstract]) AND ("ascending"[Title/Abstract] OR "uphill"[Title/Abstract] OR "insulin sensitivity"[Title/Abstract] OR "oxygen cost"[Title/Abstract] OR lipids[Title/Abstract]) AND (randomized[Title/Abstract] OR crossover[Title/Abstract])',
        ],
        "oa_queries": [
            '("descending stair walking" OR "downhill versus uphill walking") AND ("insulin sensitivity" OR strength OR oxygen)',
        ],
    },
    {
        "id": "x29_carb_mouth_rinse_imt_nasal",
        "tags": ["#心肺耐力", "#补剂摄入"],
        "pm_queries": [
            '("carbohydrate mouth rinse"[Title/Abstract] OR "mouth rinsing"[Title/Abstract] OR "inspiratory muscle training"[Title/Abstract] OR "nasal breathing"[Title/Abstract]) AND ("time trial"[Title/Abstract] OR endurance[Title/Abstract] OR "blood pressure"[Title/Abstract] OR power[Title/Abstract]) AND (randomized[Title/Abstract] OR crossover[Title/Abstract] OR meta-analysis[pt])',
        ],
        "oa_queries": [
            '("carbohydrate mouth rinse" AND "time trial") OR ("inspiratory muscle training" AND "blood pressure" AND randomized)',
        ],
    },
    {
        "id": "x30_external_focus_imagery_immobilization",
        "tags": ["#力量抗阻", "#认知专注"],
        "pm_queries": [
            '("external focus"[Title/Abstract] OR "attentional focus"[Title/Abstract] OR "motor imagery"[Title/Abstract] OR "cross-education"[Title/Abstract]) AND ("internal focus"[Title/Abstract] OR immobilization[Title/Abstract] OR "jump height"[Title/Abstract] OR "muscular endurance"[Title/Abstract] OR strength[Title/Abstract]) AND (randomized[Title/Abstract] OR crossover[Title/Abstract] OR meta-analysis[pt])',
        ],
        "oa_queries": [
            '("external focus of attention" AND "internal focus" AND strength) OR ("mental imagery" AND immobilization AND strength)',
        ],
    },
]


def mine_expansion_veins(max_new: int = 400) -> int:
    """Expand card pool across 30 balanced cross-disciplinary high-contrast veins with fast RAM embedding pre-dedup."""
    import numpy as np

    api_key = get_deepseek_key()
    if not api_key:
        print("ERROR: DEEPSEEK_API_KEY missing")
        return 1

    cards = load_cards_pack()
    ledger = load_ledger()
    existing_ids = {c["id"] for c in cards}
    for c in cards:
        for mid in c.get("mergedFromIds") or []:
            existing_ids.add(mid)
    seen_fps = {paper_fingerprint(c) for c in cards}

    # Preload existing embeddings into RAM for 0.2ms cosine pre-dedup & Top-20 neighbor prompt injection
    emb_map = get_card_embeddings(cards)
    live_vecs: list[np.ndarray] = []
    live_summaries: list[str] = []
    for c in cards:
        v = emb_map.get(c["id"])
        if v:
            live_vecs.append(np.asarray(v, dtype=np.float32))
            live_summaries.append(f"[{c.get('tier')}|k={c.get('k','')}] {c.get('headline')}")

    by_vein: dict[str, list[tuple[dict[str, Any], list[str]]]] = {v["id"]: [] for v in EXPANSION_30_VEINS}
    vein_lock = threading.Lock()

    def fetch_one_vein(vein: dict[str, Any]) -> tuple[str, int]:
        vid = vein["id"]
        vtags = vein["tags"]
        local_added = 0

        def try_add(rec: dict[str, Any] | None) -> None:
            nonlocal local_added
            if not rec:
                return
            if "wansink" in (rec.get("enAuthors") or "").lower():
                return
            if not has_quantitative_results(rec.get("enAbstract") or ""):
                return
            fp = paper_fingerprint(rec)
            cid = make_card_id(rec)
            with vein_lock:
                if fp in seen_fps or cid in existing_ids or fp in ledger["entries"]:
                    return
                seen_fps.add(fp)
                by_vein[vid].append((rec, vtags))
                local_added += 1

        for oaq in vein.get("oa_queries", []):
            try:
                for raw in fetch_openalex(oaq, per_page=28, use_title_abs=True, page=1, from_date="2002-01-01"):
                    try_add(normalize_openalex_record(raw, vid))
            except Exception as exc:
                print(f"  [warn] oa {vid}: {exc}", file=sys.stderr, flush=True)
        return vid, local_added

    print(f"[mine-expansion] Starting from {len(cards)} cards; fetching OpenAlex + PubMed across 30 balanced contrast veins...", flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        for vid, cnt in ex.map(fetch_one_vein, EXPANSION_30_VEINS):
            pass

    # Polite sequential PubMed E-utilities fetch (0.35s spacing for NCBI rate limit)
    for vein in EXPANSION_30_VEINS:
        vid = vein["id"]
        vtags = vein["tags"]
        for pmq in vein.get("pm_queries", []):
            try:
                recs = fetch_pubmed_candidates(pmq, retmax=32, domain_id=vid)
                for rec in recs:
                    if "wansink" in (rec.get("enAuthors") or "").lower():
                        continue
                    if not has_quantitative_results(rec.get("enAbstract") or ""):
                        continue
                    fp = paper_fingerprint(rec)
                    cid = make_card_id(rec)
                    if fp in seen_fps or cid in existing_ids or fp in ledger["entries"]:
                        continue
                    seen_fps.add(fp)
                    by_vein[vid].append((rec, vtags))
                time.sleep(0.35)
            except Exception as exc:
                print(f"  [warn] pubmed {vid}: {exc}", file=sys.stderr, flush=True)
        print(f"  [vein {vid}] pool={len(by_vein[vid])}", flush=True)

    # Round-robin interleave across all 30 veins so every tag & topic stays balanced
    interleaved: list[tuple[dict[str, Any], list[str]]] = []
    while any(by_vein.values()):
        for v in EXPANSION_30_VEINS:
            vid = v["id"]
            if by_vein[vid]:
                interleaved.append(by_vein[vid].pop(0))

    print(f"[mine-expansion] Distilling up to {max_new} non-trivial cards from {len(interleaved)} interleaved candidates (16 workers)...", flush=True)
    if not interleaved:
        return 0

    start_count = len(cards)
    target_total = start_count + max_new
    lock = threading.Lock()
    state = {"idx": 0, "stop": False, "added": 0, "rejected": 0, "pre_dedup": 0}

    def worker() -> None:
        while True:
            with lock:
                if state["stop"] or len(cards) >= target_total or state["idx"] >= len(interleaved):
                    return
                cand, v_tags = interleaved[state["idx"]]
                state["idx"] += 1
                vecs_snap = list(live_vecs)
                sums_snap = list(live_summaries)

            fp = paper_fingerprint(cand)
            q_vec = fetch_ollama_embedding(f"{cand.get('enTitle', '')}\n{cand.get('enAbstract', '')[:380]}")
            sim_summaries: list[str] = []
            if q_vec is not None and vecs_snap:
                q_arr = np.asarray(q_vec, dtype=np.float32)
                mat = np.vstack(vecs_snap)
                sims = mat @ q_arr
                max_sim = float(np.max(sims))
                if max_sim >= 0.908:
                    with lock:
                        state["pre_dedup"] += 1
                        ledger["entries"][fp] = {"status": "reject", "reason": f"pre_embed_dup({max_sim:.3f})", "at": now_iso()}
                    continue
                top_idx = np.argsort(sims)[::-1][:20]
                sim_summaries = [sums_snap[int(i)] for i in top_idx]

            try:
                ok, payload = distill_with_deepseek(api_key, cand, sim_summaries, v_tags)
            except Exception as exc:
                msg = str(exc)
                print(f"  [err] {fp}: {msg[:80]}", file=sys.stderr, flush=True)
                if "401" in msg or "402" in msg or "Insufficient Balance" in msg:
                    with lock:
                        state["stop"] = True
                    return
                continue

            if ok and isinstance(payload, dict):
                cn_face = f"{payload.get('headline','')} {payload.get('methodText','')} {payload.get('resultText','')}"
                if POST_OFFSCOPE_CN_RX.search(cn_face):
                    ok = False
                    payload = "post_offscope_clinical_or_psychometric_filter"

            new_vec: list[float] | None = None
            if ok and isinstance(payload, dict):
                txt, _ = _card_embed_text_and_hash(payload)
                new_vec = fetch_ollama_embedding(txt)

            with lock:
                if state["stop"] or len(cards) >= target_total:
                    return
                if ok and isinstance(payload, dict) and payload["id"] not in existing_ids:
                    cards.append(payload)
                    existing_ids.add(payload["id"])
                    state["added"] += 1
                    if new_vec is not None:
                        live_vecs.append(np.asarray(new_vec, dtype=np.float32))
                        live_summaries.append(f"[{payload.get('tier')}|k={payload.get('k','')}] {payload.get('headline')}")
                    ledger["entries"][fp] = {"status": "pass", "cardId": payload["id"], "at": now_iso(), "source": cand.get("domain_id", "expansion")}
                    if state["added"] % 15 == 0 or len(cards) >= target_total:
                        atomic_write_json(CARDS_PACK_PATH, cards)
                        save_ledger(ledger)
                        print(
                            f"  [expand +{state['added']}/{max_new} (total={len(cards)}, rej={state['rejected']}, pre_dup={state['pre_dedup']})] "
                            f"{payload['id']} [{payload['tier']}|{payload['h']}|{payload['a'][0]}->{payload['o'][0]}] {payload['headline'][:26]}",
                            flush=True,
                        )
                else:
                    state["rejected"] += 1
                    ledger["entries"][fp] = {"status": "reject", "reason": str(payload)[:140], "at": now_iso()}

    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as executor:
        futs = [executor.submit(worker) for _ in range(16)]
        for f in concurrent.futures.as_completed(futs):
            f.result()

    atomic_write_json(CARDS_PACK_PATH, cards)
    save_ledger(ledger)
    print(
        f"[mine-expansion] Added {state['added']} new contrast cards (rejected_gate={state['rejected']}, pre_dedup={state['pre_dedup']}, raw_total={len(cards)}).",
        flush=True,
    )
    return enrich_pack_graph()
def main() -> int:
    parser = argparse.ArgumentParser(description="Build zero-opinion evidence cards from PubMed / OpenAlex / EPMC")
    parser.add_argument("--check-env", action="store_true", help="Test API connectivity and key sanitization")
    parser.add_argument("--fetch-cache", action="store_true", help="Fetch and pre-screen candidates into data/raw_cache/candidates.json")
    parser.add_argument("--seed-pilot", action="store_true", help="Generate validated pilot pack")
    parser.add_argument("--enrich-graph", action="store_true", help="Compute Item-KNN similarIds and offline conflict graph edges")
    parser.add_argument("--build-foils", action="store_true", help="Mine bidirectional counter-evidence/boundary foil pairs across pack")
    parser.add_argument("--consolidate", action="store_true", help="Merge near-duplicate redundant cards into Master Card + supportingRefs")
    parser.add_argument("--prune-trivial", action="store_true", help="Audit and prune statistically significant but practically trivial (low-MCID) cards")
    parser.add_argument("--rebuild-porter", action="store_true", help="Re-annotate & rewrite pack into v15 anti-repetition schema")
    parser.add_argument("--mine-veins", action="store_true", help="Mine 12 verified cross-disciplinary high-contrast veins")
    parser.add_argument("--mine-expansion", action="store_true", help="Mine 30 balanced expansion veins to ~700+ distinct master cards")
    parser.add_argument("--expand-porter", action="store_true", help="Expand dual-lane card pool via 12-domain PubMed + OpenAlex")
    parser.add_argument("--resolve-gaps", nargs="?", const="SEED", metavar="INPUT_JSON", help="Target-search PubMed/OpenAlex/EPMC for cross-card gapQuestions")
    parser.add_argument("--force-refresh", action="store_true", help="Force refresh")
    parser.add_argument("--pilot", action="store_true", help="Distill ~32 pilot cards")
    parser.add_argument("--full", action="store_true", help="Distill full target cards")
    parser.add_argument("--target", type=int, default=420, help="Target number of cards (default 420)")
    parser.add_argument("--validate", action="store_true", help="Validate public/cards_pack.json against strict v13 schema")
    args = parser.parse_args()

    if args.check_env:
        return check_env()
    if args.fetch_cache:
        fetch_all_candidates(target_per_domain=60)
        return 0
    if args.seed_pilot:
        return seed_pilot_pack()
    if args.enrich_graph:
        return enrich_pack_graph()
    if args.build_foils:
        return build_foil_pairs(max_candidates=args.target if args.target != 420 else 210)
    if args.consolidate:
        return consolidate_pack()
    if args.prune_trivial:
        return prune_trivial_cards()
    if args.rebuild_porter:
        return rebuild_porter_pack(force_refresh=args.force_refresh)
    if args.mine_veins:
        return mine_astra_veins(max_new=65)
    if args.mine_expansion:
        return mine_expansion_veins(max_new=args.target)
    if args.expand_porter:
        return expand_porter_pack(target_total=args.target)
    if args.resolve_gaps is not None:
        return resolve_gaps(args.resolve_gaps, force_refresh=args.force_refresh)
    if args.validate:
        return validate_pack()
    if args.pilot:
        run_build(target_total=32)
        return 0
    if args.full:
        run_build(target_total=args.target)
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
