#!/usr/bin/env python3
"""v21 Stage 1 & 2 Offline Pipeline:
1. Unpack all 926 existing papers (636 masters + 290 supportingRefs), backfill 54 missing abstracts,
   fix APO_64B4C40B8E human crossover classification, and assign sampleGroupId to deduplicate same-cohort reports.
2. Batch-fetch objective Funding / COI / Corporate-Affiliation metadata from PubMed XML & Crossref.
3. Salvage high-value zero-effect consumer/wellness studies from processed_ledger.json and mine
   14+ high-ROI HowToLiveBetter veins (B01..B14 + landmark Cochrane/NEJM/JAMA/field experiments).
4. Distill all newly added & backfilled papers via DeepSeek with strict zero-opinion & zero-jargon gates,
   and remap all records to the new 8 "人生四本账" scene tags.
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import html
import json
import os
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "scripts"))
import build_cards as bc  # noqa: E402

RAW_CACHE_DIR = ROOT_DIR / "data" / "raw_cache"
FUNDING_CACHE_PATH = RAW_CACHE_DIR / "v21_funding_cache.json"
MINED_CACHE_PATH = RAW_CACHE_DIR / "v21_mined_cards_cache.json"
PAPERS_MASTER_PATH = RAW_CACHE_DIR / "v21_papers_master.json"

NEW_ALLOWED_TAGS = [
    "#防病筛查",
    "#睡眠精力",
    "#专注记忆",
    "#运动体能",
    "#饮食代谢",
    "#省钱避坑",
    "#居家安全",
    "#感官护眼",
]
NEW_TAG_SET = set(NEW_ALLOWED_TAGS)

LEGACY_TAG_MAP = {
    "#睡眠恢复": "#睡眠精力",
    "#认知专注": "#专注记忆",
    "#力量抗阻": "#运动体能",
    "#心肺耐力": "#运动体能",
    "#冷热暴露": "#运动体能",
    "#饮食策略": "#饮食代谢",
    "#补剂摄入": "#省钱避坑",
    "#用眼体态": "#感官护眼",
}

CORP_KEYWORDS_RX = re.compile(
    r"(?<![A-Za-z])(?:inc\.?|ltd\.?|llc|corp\.?|corporation|gmbh|co\.,?\s*ltd|company\s+limited|plc|s\.a\.|b\.v\.|ag\b|"
    r"laboratoires\s+\w+(?:\s+sa\b)?|maurten\s+ab\b|mandometer\s+ab\b|"
    r"pharma\b|pharmaceuticals?|nutraceuticals?|biotech\b|biosciences\b|new\s+product\s+development|"
    r"amarin|zespri|nestl[eé]|pepsico|coca-cola|danone|unilever|mars\s+inc|abbott|glanbia|lonza|"
    r"dsm\s+nutritional|ajinomoto|herbalife|amway|usana|gatorade|red\s+bull|monster\s+energy|"
    r"maurten|therabody|lululemon|inuteq|bonusan|true\s+protein|alzchem|superfast\s+energy|chrono@work|"
    r"buoy®?|versalux|delos|dyson|wilmerhale|gilead|ethicon|johnson\s*(?:&|and)\s*johnson|novo\s+nordisk|"
    r"gr[uü]nenthal|united\s+technologies|pulmuone|norwood\s+football\s+club|"
    r"philips|procter\s*&\s*gamble|oral-b|waterpik|colgate|haleon|glaxosmithkline|pfizer|"
    r"novartis|sanofi|bayer|merck|alcon|santen|essilor|zeiss|hoya|nike|adidas|asics|puma|li\s+ning|"
    r"garmin|apple\s+inc|fitbit|oura|whoop|california\s+walnut|cherry\s+marketing|"
    r"dairy\s+council|egg\s+board|beef\s+checkoff|pork\s+board|almond\s+board|hass\s+avocado|"
    r"alliance\s+for\s+potato)\b",
    flags=re.I,
)

PUBLIC_FUNDER_RX = re.compile(
    r"\b(?:national\s+institutes?\s+of\s+health|\bnih\b|\bnhlbi\b|\bnia\b|\bniddk\b|\bnei\b|\bnci\b|"
    r"national\s+science\s+foundation|\bnsf\b|national\s+natural\s+science|\bnsfc\b|"
    r"medical\s+research\s+council|\bmrc\b|\bnihr\b|wellcome\s+trust|european\s+research\s+council|"
    r"horizon\s+2020|australian\s+research\s+council|\bnhmrc\b|\bcihr\b|ministry\s+of\s+education|"
    r"ministry\s+of\s+health|ministry\s+of\s+science|deutsche\s+forschungsgemeinschaft|\bdfg\b|"
    r"japan\s+society\s+for\s+the\s+promotion|\bjsps\b|swiss\s+national\s+science|"
    r"public\s+health\s+agency|centers\s+for\s+disease\s+control|\bcdc\b|"
    r"world\s+health\s+organization|no\s+external\s+funding|received\s+no\s+specific\s+grant|"
    r"received\s+no\s+funding)\b",
    flags=re.I,
)

COI_NEG_RX = re.compile(
    r"(?:there\s+are\s+no\s+patents,\s*products\s+in\s+development\s+or\s+marketed\s+products\s+to\s+declare|"
    r"no\s+patents?,\s*royalties|"
    r"received\s+(?:research\s+)?grants?\s+from\s+(?:the\s+)?(?:National\s+Institute|California\s+Department\s+of\s+Public\s+Health|Norges\s+Forskningsr|Medical\s+Research\s+Council|British\s+Heart\s+Foundation|US\s+Centers\s+for\s+Disease\s+Control|NIH\b)|"
    r"consulting\s+fees\s+from\s+the\s+University\s+of\s+Alabama\s+at\s+Birmingham,\s*Morehouse\s+School\s+of\s+Medicine,\s*and\s+Salk\s+Institute)",
    flags=re.I,
)

COI_DECLARED_COMMERCIAL_RX = re.compile(
    r"\b(?:employ(?:ed|ee|er\s+of)|consultant|consulting\s+fees|consulting\s+firm|honoraria|stock|equity|shareholder|own(?:s)?\s+shares|"
    r"patent|royalties|paid\s+speaker|advisory\s+board|scientific\s+advisor|product\s+developer|"
    r"founded\s+a\s+company|co-?founder\s+of|co-?owner\s+of|industry-?sponsored|supplement\s+sponsorship|"
    r"donations?\s+for\s+scientific|received\s+grants?\s+from\s+[A-Z]|"
    r"supplied\s+by|supplied\s+[^.;]{1,60}?\s+on\s+loan|provided\s+(?:[^.;]{1,60}?\s+)?free\s+of\s+charge|sponsored\s+by|"
    r"coaches\s+and\s+writers\s+in\s+the\s+fitness\s+industry)\b",
    flags=re.I,
)

PARTIAL_OTHER_CLEAN_RX = re.compile(
    r"(?:all\s+)?(?:other|remaining)\s+authors?\s+(?:declare|report|disclose|have|state)[^.]*",
    flags=re.I,
)

COI_CLEAN_RX = re.compile(
    r"(?:no\s+conflict(?:s)?\s+of\s+interest|no\s+competing\s+(?:financial\s+)?interest|"
    r"declare\s+that\s+they\s+have\s+no\s+competing|nothing\s+to\s+disclose|"
    r"declare\s+no\s+conflict|report\s+no\s+conflict|"
    r"(?:conflict(?:s)?\s+of\s+interest|competing\s+interests?)\s*:\s*none(?:\s+declared)?)",
    flags=re.I,
)


def fetch_url_bytes(url: str, timeout: int = 22) -> bytes:
    headers = {"User-Agent": "PaperCardsPWA/2.1 (mailto:research@example.org)"}
    openers = [
        urllib.request.build_opener(urllib.request.ProxyHandler({})),
        urllib.request.build_opener(),
    ]
    last_err = None
    for opener in openers:
        for attempt in range(2):
            try:
                req = urllib.request.Request(url, headers=headers)
                with opener.open(req, timeout=timeout) as resp:
                    return resp.read()
            except Exception as err:
                last_err = err
                time.sleep(0.5 * (attempt + 1))
    raise RuntimeError(f"Failed GET {url}: {last_err}")


def _parse_epmc_core_item(item: dict[str, Any]) -> dict[str, Any]:
    pmid = str(item.get("pmid") or "").strip()
    doi = str(item.get("doi") or "").strip()
    if doi.lower().startswith("https://doi.org/"):
        doi = doi[16:]
    title = bc.clean_text(item.get("title") or "")
    abstract = bc.clean_text(item.get("abstractText") or "")
    grants = []
    for g in ((item.get("grantsList") or {}).get("grant") or []):
        ag = bc.clean_text(g.get("agency") or "")
        if ag and ag not in grants:
            grants.append(ag)
    affs = []
    if item.get("affiliation"):
        affs.append(bc.clean_text(item["affiliation"]))
    for a in ((item.get("authorList") or {}).get("author") or []):
        for af_obj in ((a.get("authorAffiliationDetailsList") or {}).get("authorAffiliation") or []):
            af_txt = bc.clean_text(af_obj.get("affiliation") or "")
            if af_txt and af_txt not in affs:
                affs.append(af_txt)
    j_title = (
        ((item.get("journalInfo") or {}).get("journal") or {}).get("medlineAbbreviation")
        or ((item.get("journalInfo") or {}).get("journal") or {}).get("title")
        or item.get("journalTitle")
        or "Journal"
    )
    pub_year = str(item.get("pubYear") or "").strip()
    return {
        "pmid": pmid,
        "doi": doi,
        "enTitle": title,
        "enAbstract": abstract,
        "journal": f"{bc.clean_text(j_title)} · {pub_year}" if pub_year else bc.clean_text(j_title),
        "enAuthors": bc.format_authors_epmc(item),
        "citedCount": int(item.get("citedByCount") or 0),
        "isOpenAccess": str(item.get("isOpenAccess") or "").upper() == "Y",
        "grants": grants[:6],
        "coi": "",
        "affiliations": affs[:6],
        "registryIds": [],
    }


def batch_fetch_pubmed_xml_details(pmids: list[str]) -> dict[str, dict[str, Any]]:
    """Fast concurrent batch fetch via Europe PMC core API (40 PMIDs/batch, 6 workers -> <15s for 900 PMIDs)."""
    out: dict[str, dict[str, Any]] = {}
    clean_pmids = sorted({str(p).strip() for p in pmids if str(p).strip().isdigit()})
    chunks = [clean_pmids[i : i + 40] for i in range(0, len(clean_pmids), 40)]
    lock = threading.Lock()

    def fetch_chunk(chunk: list[str]) -> None:
        q = "(" + " OR ".join(f"EXT_ID:{p}" for p in chunk) + ") AND SRC:MED"
        url = (
            "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
            f"?resultType=core&pageSize=60&format=json&query={urllib.parse.quote(q)}"
        )
        try:
            data = bc.http_get_json(url, timeout=20, retries=1, try_proxy_fallback=True)
            items = ((data.get("resultList") or {}).get("result")) or []
            parsed_batch = {}
            for it in items:
                info = _parse_epmc_core_item(it)
                if info["pmid"]:
                    parsed_batch[info["pmid"]] = info
            with lock:
                out.update(parsed_batch)
        except Exception as err:
            print(f"[warn] EPMC batch chunk failed ({len(chunk)} pmids): {err}", flush=True)

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for fut in [ex.submit(fetch_chunk, ch) for ch in chunks]:
            fut.result()
    return out


def fetch_crossref_funders(doi: str) -> list[str]:
    clean = (doi or "").strip()
    if not clean:
        return []
    url = f"https://api.crossref.org/works/{urllib.parse.quote(clean, safe='')}"
    try:
        data = bc.http_get_json(url, timeout=12, retries=0, try_proxy_fallback=True)
        msg = data.get("message") or {}
        funders = []
        for f in msg.get("funder") or []:
            nm = bc.clean_text(f.get("name") or "")
            if nm and nm not in funders:
                funders.append(nm)
        return funders[:6]
    except Exception:
        return []


def classify_funding_provenance(
    grants: list[str],
    coi: str,
    affs: list[str],
    en_abstract: str,
) -> dict[str, Any]:
    """Strictly objective provenance classification (never infers independence from missing fields)."""
    grants_str = " ; ".join(grants)
    affs_str = " ; ".join(affs)
    abs_tail = (en_abstract or "")[-650:]

    corp_grant_match = CORP_KEYWORDS_RX.search(grants_str)
    corp_aff_match = CORP_KEYWORDS_RX.search(affs_str)
    abs_funding_clauses = " ; ".join(
        m.group(0)
        for m in re.finditer(
            r"\b(?:funded\s+by|supported\s+by|sponsored\s+by|(?:research\s+)?grants?\s+from|"
            r"financial\s+support\s+from|donated\s+by|supplied\s+by)\b"
            r"(?!\s+(?:evidence|data|findings|results|literature|meta-analys|previous|studies|trials|"
            r"randomi[sz]ed|moderate|high|low|very\s+low)\b).{0,180}",
            abs_tail,
            flags=re.I,
        )
    )
    corp_abs_match = CORP_KEYWORDS_RX.search(abs_funding_clauses) if abs_funding_clauses else None

    coi_for_comm = COI_NEG_RX.sub(" ", coi)
    coi_for_clean = PARTIAL_OTHER_CLEAN_RX.sub(" ", coi)
    abs_for_clean = PARTIAL_OTHER_CLEAN_RX.sub(" ", abs_tail)

    coi_has_clean = bool(COI_CLEAN_RX.search(coi_for_clean)) or bool(COI_CLEAN_RX.search(abs_for_clean))
    coi_has_comm = (
        bool(CORP_KEYWORDS_RX.search(coi_for_comm))
        or bool(COI_DECLARED_COMMERCIAL_RX.search(coi_for_comm))
    )

    if corp_grant_match or coi_has_comm or corp_aff_match or corp_abs_match:
        hit_label = (
            (corp_grant_match.group(0) if corp_grant_match else "")
            or (corp_aff_match.group(0) if corp_aff_match else "")
            or (corp_abs_match.group(0) if corp_abs_match else "")
        ).strip()
        if corp_grant_match or corp_abs_match:
            role = "commercial_funded"
            badge = f"原文披露：含企业/商业机构资助" + (f"({hit_label[:18]})" if hit_label else "")
        elif corp_aff_match:
            role = "commercial_affiliation"
            badge = "原文披露：含企业/厂商机构署名"
        else:
            role = "commercial_coi"
            badge = "原文披露：作者声明存在商业利益关联"
        return {
            "status": role,
            "independentStrict": False,
            "badge": badge,
            "grants": grants[:4],
            "coiSnippet": coi[:220],
        }

    has_public_grant = bool(PUBLIC_FUNDER_RX.search(grants_str)) or bool(PUBLIC_FUNDER_RX.search(abs_tail)) or bool(PUBLIC_FUNDER_RX.search(coi))
    if has_public_grant and coi_has_clean:
        return {
            "status": "public_independent",
            "independentStrict": True,
            "badge": "独立公共经费 · 声明无利益冲突",
            "grants": grants[:4],
            "coiSnippet": coi[:220],
        }
    if has_public_grant:
        return {
            "status": "public_grant_coi_unreported",
            "independentStrict": False,
            "badge": "公共科研经费 · 库内未附利益声明",
            "grants": grants[:4],
            "coiSnippet": coi[:220],
        }
    if coi_has_clean and not grants:
        return {
            "status": "no_coi_funding_unlisted",
            "independentStrict": False,
            "badge": "声明无利益冲突 · 未单列资助号",
            "grants": [],
            "coiSnippet": coi[:220],
        }
    return {
        "status": "unreported",
        "independentStrict": False,
        "badge": "公开库未录经费披露",
        "grants": grants[:4],
        "coiSnippet": coi[:220],
    }


def remap_card_to_new_tags(card: dict[str, Any]) -> list[str]:
    """Deterministically map existing + newly mined cards onto the 8 '人生四本账' tags."""
    txt = f"{card.get('headline','')} {card.get('methodText','')} {card.get('resultText','')} {card.get('enTitle','')}".lower()
    old_tags = card.get("tags") or []
    a_codes = set(card.get("a") or [])
    o_codes = set(card.get("o") or [])
    new_tags: list[str] = []

    def add(t: str) -> None:
        if t in NEW_TAG_SET and t not in new_tags:
            new_tags.append(t)

    # 1. Explicit domain overrides by content
    if re.search(r"筛查|肠镜|结直肠|乳腺|肺癌|死亡风险|全因死亡|心血管死亡|疫苗|病假|感染|感冒|血压降|高血压|动脉硬化|中风|卒中|心梗|salt substitution|低钠盐", txt):
        add("#防病筛查")
    if re.search(r"急救|心搏骤停|心肺复苏|cpr|除颤|aed|烟雾报警|一氧化碳|跌倒|防滑|pm2\.5|净化器|hepa|剩菜|剩饭|米饭|芽孢杆菌|冷藏|车祸|撞车|驾驶|安全带|头盔", txt):
        add("#居家安全")
    if re.search(r"自动续费|续订|drip pricing|分步报价|隐藏费|附加费|多维片|复合维生素|商业体检|通用体检|general health check|防蓝光|blue-light|鱼油.*心|无显著差异.*补剂|nr|烟酰胺|冷疗舱", txt):
        add("#省钱避坑")
    if re.search(r"近视|眼轴|干眼|泪膜|眨眼|视力|蓝光|眼镜|镜片|牙刷|牙缝刷|冲牙器|水牙线|牙线|菌斑|牙龈|听力|耳塞", txt) or ("SEN" in o_codes or "ORA" in o_codes or "m_eye" in a_codes or "m_oral" in a_codes):
        add("#感官护眼")
    if re.search(r"睡眠|入睡|深睡|夜醒|午睡|小睡|昼夜节律|褪黑素|起床|困倦|清醒|时差", txt) or ("SLP" in o_codes or "CLK" in o_codes or a_codes & {"m_sleepext", "m_nap"}):
        add("#睡眠精力")
    if re.search(r"注意力|记忆|复习|自测|交错|通知|打断|手机|二氧化碳|1000ppm|决策|反应时|认知|n-back", txt) or ("MEM" in o_codes or "ATT" in o_codes or a_codes & {"m_retr", "m_intlv", "m_notify", "m_actlrn", "m_air"}):
        add("#专注记忆")
    if re.search(r"进食|餐后血糖|早餐|晚餐|热量|减重|超加工|膳食纤维|车前子|饱腹|咀嚼|喝水|补水|电解质|代糖|甜味剂", txt) or ("GLU" in o_codes or "APP" in o_codes or a_codes & {"m_tre", "m_mealord", "m_diet", "m_portion", "m_hydr", "m_fiber"}):
        add("#饮食代谢")
    if a_codes & {"m_lift", "m_aero", "m_hiit", "m_iso", "m_stretch", "m_foam", "m_plyo", "m_ecc", "m_vbt", "m_bfr", "m_step", "m_sitbreak", "m_mindbody"}:
        add("#运动体能")
    if a_codes & {"m_crea", "m_prot", "m_micro", "m_herb"} and "#省钱避坑" not in new_tags:
        add("#省钱避坑")

    for ot in old_tags:
        if ot in NEW_TAG_SET:
            add(ot)
        elif ot in LEGACY_TAG_MAP:
            add(LEGACY_TAG_MAP[ot])

    if not new_tags:
        add("#运动体能")
    return new_tags[:2]


# 20 High-ROI Expansion Veins (B01..B14 + 6 HowToLiveBetter Core Gems)
HIGH_ROI_EXPANSION_VEINS: list[dict[str, Any]] = [
    {
        "id": "v21_b01_crc_screen",
        "tag": "#防病筛查",
        "pubmed_queries": [
            '("Colorectal Neoplasms"[Mesh] AND "Mass Screening"[Mesh]) AND ("fecal occult blood" OR "sigmoidoscopy" OR "colonoscopy") AND ("mortality"[Title/Abstract]) AND (randomized controlled trial[Publication Type] OR meta-analysis[Publication Type])',
            '"Effect of Colonoscopy Screening on Risks of Colorectal Cancer and Related Death"[Title]',
            '"Thirty-Year Follow-up of Fecal Occult-Blood Screening for Colorectal Cancer"[Title]',
        ],
    },
    {
        "id": "v21_b02_cpr_aed",
        "tag": "#居家安全",
        "pubmed_queries": [
            '"Public-access defibrillation and survival after out-of-hospital cardiac arrest"[Title]',
            '"Early cardiopulmonary resuscitation in out-of-hospital cardiac arrest"[Title]',
            '"Compression-only CPR or standard CPR in out-of-hospital cardiac arrest"[Title]',
        ],
    },
    {
        "id": "v21_b03_smoke_co_alarm",
        "tag": "#居家安全",
        "pubmed_queries": [
            '("smoke alarm" OR "smoke detector") AND ("fire" OR "injury" OR "functioning") AND (randomized[Title/Abstract] OR trial[Title/Abstract] OR systematic review[Title/Abstract])',
            '("carbon monoxide" AND ("alarm" OR "detector")) AND ("poisoning" OR "residential" OR "home")',
        ],
    },
    {
        "id": "v21_b04_home_falls",
        "tag": "#居家安全",
        "pubmed_queries": [
            '"Environmental interventions for preventing falls in community-dwelling older people"[Title]',
            '("home modification" OR "home safety" OR "home hazard") AND "falls"[Title] AND (randomized OR meta-analysis)',
        ],
    },
    {
        "id": "v21_b05_indoor_pm25_hepa",
        "tag": "#居家安全",
        "pubmed_queries": [
            '("portable air cleaner" OR "HEPA filtration" OR "air purifier") AND "PM2.5"[Title/Abstract] AND ("crossover" OR "randomized")',
        ],
    },
    {
        "id": "v21_b06_leftover_rice_cooling",
        "tag": "#居家安全",
        "pubmed_queries": [
            '"Bacillus cereus"[Title] AND ("cooked rice"[Title/Abstract] OR "cooling"[Title/Abstract]) AND ("temperature"[Title/Abstract])',
        ],
    },
    {
        "id": "v21_b07_drowsy_driving",
        "tag": "#居家安全",
        "pubmed_queries": [
            '("sleep duration" OR "sleep deprivation" OR "hours of sleep") AND ("motor vehicle crash"[Title/Abstract] OR "car crash"[Title/Abstract]) AND ("odds" OR "risk")',
        ],
    },
    {
        "id": "v21_b09_phone_brain_drain_batching",
        "tag": "#专注记忆",
        "oa_queries": [
            "Brain Drain The Mere Presence of One Own Smartphone Reduces Available Cognitive Capacity",
            "The attentional cost of receiving a cell phone notification Stothart",
            "Batching smartphone notifications improves well-being Kushlev",
        ],
        "pubmed_queries": [
            '("smartphone notification" OR "smartphone presence" OR "batching notifications") AND ("attention" OR "cognitive" OR "inattention")',
        ],
    },
    {
        "id": "v21_b10_multivitamin_null",
        "tag": "#省钱避坑",
        "pubmed_queries": [
            '"Multivitamins in the prevention of cardiovascular disease in men"[Title]',
            '"Vitamin, Mineral, and Multivitamin Supplementation to Prevent Cardiovascular Disease and Cancer"[Title]',
            '"Multivitamin Use and Mortality Risk in 3 Prospective US Cohorts"[Title]',
        ],
    },
    {
        "id": "v21_b11_fish_oil_primary_prev",
        "tag": "#省钱避坑",
        "pubmed_queries": [
            '"Marine n-3 Fatty Acids and Prevention of Cardiovascular Disease and Cancer"[Title]',
            '"Effects of n-3 Fatty Acid Supplements in Diabetes Mellitus"[Title] AND "ASCEND"',
            '"Cardiovascular Risk Reduction with Icosapent Ethyl for Hypertriglyceridemia"[Title]',
        ],
    },
    {
        "id": "v21_b12_auto_renewal_defaults",
        "tag": "#省钱避坑",
        "oa_queries": [
            "automatic renewal subscription default reminder field experiment",
            "Consumer Inertia and Firm Pricing in the Medicare Part D",
            "Free Trial Auto-Renewal subscription cancellation field experiment",
        ],
    },
    {
        "id": "v21_b13_drip_pricing_salience",
        "tag": "#省钱避坑",
        "oa_queries": [
            "Price Salience and Product Choice Blake Moshary Sweeney Tadelis",
            "Partitioned Pricing Drip Pricing consumer spending experiment",
        ],
    },
    {
        "id": "v21_b14_general_health_checks",
        "tag": "#省钱避坑",
        "pubmed_queries": [
            '"General health checks in adult populations for reducing morbidity and mortality from disease"[Title]',
            '"General Health Checks in Adults for Reducing Disease-Related Morbidity and Mortality"[Title]',
        ],
    },
    {
        "id": "v21_extra_bluelight_cochrane",
        "tag": "#省钱避坑",
        "pubmed_queries": [
            '"Blue-light filtering spectacle lenses for visual performance, sleep, and macular health in adults"[Title]',
        ],
    },
    {
        "id": "v21_extra_salt_substitute_ssass",
        "tag": "#防病筛查",
        "pubmed_queries": [
            '"Effect of Salt Substitution on Cardiovascular Events and Death"[Title]',
        ],
    },
    {
        "id": "v21_extra_vitd_vital_null",
        "tag": "#省钱避坑",
        "pubmed_queries": [
            '"Supplemental Vitamin D and Incident Fractures in Midlife and Older Adults"[Title]',
            '"Vitamin D Supplements and Prevention of Cancer and Cardiovascular Disease"[Title]',
        ],
    },
    {
        "id": "v21_extra_sleep_regularity_mortality",
        "tag": "#睡眠精力",
        "pubmed_queries": [
            '"Sleep regularity is a stronger predictor of mortality risk than sleep duration"[Title]',
            '"Irregular sleep/wake patterns are associated with poorer academic performance"[Title]',
        ],
    },
    {
        "id": "v21_extra_helmet_seatbelt",
        "tag": "#居家安全",
        "pubmed_queries": [
            '"Bicycle helmet efficacy: a meta-analysis"[Title]',
            '("seat belt" OR "seatbelt") AND ("rear seat" OR "back seat") AND ("mortality" OR "fatal")',
        ],
    },
    {
        "id": "v21_extra_calcium_diet_vs_pills",
        "tag": "#省钱避坑",
        "pubmed_queries": [
            '"Calcium intake and risk of fracture: systematic review"[Title]',
            '("dietary calcium" AND "supplemental calcium") AND ("kidney stones" OR "nephrolithiasis")',
        ],
    },
]


def search_epmc_core_candidates(query: str, retmax: int = 5) -> list[dict[str, Any]]:
    """Fast Europe PMC search returning full core records (abstract + grants + affiliations) in 1 call."""
    # Convert any PubMed [Title] / [Title/Abstract] / [Mesh] syntax cleanly for Europe PMC
    epmc_q = re.sub(r'"([^"]+)"\[Title\]', r'TITLE:"\1"', query)
    epmc_q = re.sub(r'\[(?:Title/Abstract|Title|Mesh|Publication Type)\]', '', epmc_q)
    url = (
        "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
        f"?resultType=core&sort=CITED%20desc&pageSize={retmax}&format=json&query={urllib.parse.quote(epmc_q)}"
    )
    try:
        data = bc.http_get_json(url, timeout=16, retries=1, try_proxy_fallback=True)
        return [_parse_epmc_core_item(it) for it in ((data.get("resultList") or {}).get("result") or [])]
    except Exception as err:
        print(f"[warn] EPMC search failed for {epmc_q[:50]}: {err}", flush=True)
        return []


def search_openalex_candidates(query: str, default_tag: str, per_page: int = 6) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode(
        {
            "search": query,
            "filter": "has_abstract:true,has_doi:true",
            "sort": "cited_by_count:desc",
            "per-page": str(per_page),
        }
    )
    url = f"https://api.openalex.org/works?{params}"
    out = []
    try:
        data = bc.http_get_json(url, timeout=18, retries=1, try_proxy_fallback=True)
        for item in data.get("results") or []:
            title = bc.clean_text(item.get("title") or item.get("display_name") or "")
            abstract = bc.reconstruct_openalex_abstract(item.get("abstract_inverted_index"))
            if not title or len(abstract) < 160:
                continue
            t_low = title.lower()
            if any(x in t_low for x in bc.EXCLUDED_TITLE_TERMS):
                continue
            ids = item.get("ids") or {}
            raw_doi = (ids.get("doi") or item.get("doi") or "").strip()
            doi = raw_doi.replace("https://doi.org/", "").replace("http://doi.org/", "").strip()
            raw_pmid = str(ids.get("pmid") or "").strip()
            pmid = raw_pmid.rstrip("/").split("/")[-1] if raw_pmid else ""
            if not doi and not pmid:
                continue
            src_obj = (item.get("primary_location") or {}).get("source") or {}
            j_title = src_obj.get("display_name") or "Journal"
            pub_year = str(item.get("publication_year") or "").strip()
            out.append(
                {
                    "id": bc.make_card_id({"pmid": pmid, "doi": doi, "enTitle": title}),
                    "pmid": pmid,
                    "doi": doi,
                    "doiUrl": f"https://doi.org/{doi}" if doi else f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                    "journal": f"{bc.clean_text(j_title)} · {pub_year}" if pub_year else bc.clean_text(j_title),
                    "citedCount": int(item.get("cited_by_count") or 0),
                    "isOpenAccess": bool((item.get("open_access") or {}).get("is_oa")),
                    "enTitle": title,
                    "enAuthors": bc.format_authors_openalex(item),
                    "enAbstract": abstract,
                    "defaultTag": default_tag,
                }
            )
    except Exception as err:
        print(f"[warn] OpenAlex search failed for {query[:50]}: {err}", flush=True)
    return out


def build_v21_distill_prompt(paper: dict[str, Any], default_tag: str) -> str:
    return f"""你是客观科学文献数据提炼器（零主观建议、零说教、零统计黑话）。请阅读以下同行评审英文论文摘要，将其忠实提炼为结构化 JSON（包括重要的“大样本无显著差异/零效底牌”研究，严禁因零效而拒收！只有完全无实测比较数据、纯住院手术危重药械或纯观点散文才设 pass=false）。

英文标题: {paper.get('enTitle','')}
发表期刊: {paper.get('journal','')}
英文摘要: {paper.get('enAbstract','')}

【硬性格式与合规铁律】：
1. 严禁任何主观建议或祈使句（禁用：建议你、你应该、别买、别做、强烈推荐、值得尝试、更实用、白练、智商税、等于白费、首选方案）。只客观陈述实验分组与实测结果！
2. 严禁任何学术黑话或统计符号（禁用：PubMed、Cochrane、EMBASE、随机效应模型、±、95%CI、HR=、OR=、RR=、SMD=、p<0.05、g=、效应量、标准差单位）。请把统计比值翻译成直观日常中文（如“发生率与安慰剂组持平”“中风风险相对低14%”“两组死亡人数无实质差异”）。
3. 标题 `headline`（18-36个汉字，禁止使用冒号`:`/`：`、禁止使用问号`?`/`？`、禁止写“为何”）：直接亮明对照条件与量化/零效结果底牌！
4. `methodText`（36-78个汉字，禁止以“汇总XX项”或“让XX名”机械开头）：用大白话讲清对比了哪两种做法/剂量/场景、样本规模与跟踪时长。
5. `resultText`（40-92个汉字）：忠实写出核心指标的具体变化数字，以及哪些次要指标或亚组没有拉开差距（若是零效研究，如实写清两组具体比例或未见显著差异）。
6. 客观读者投入账（仅针对普通人照做该干预本身的新增投入，实验免费发药不等于读者零花钱！）：
   - `costMoney`: `"zero"`（零花钱，如改睡姿/调顺序/关通知/按压急救）、`"low"`（百元内或日常食盐平替等小开销）、`"recurring"`（需持续购买补剂/套餐/高价硬件）或 `"unknown"`；
   - `activeMinutes`: 单次主动耗时的估计上限分钟数（整数，如改设置/吞服胶囊填 `2`，走5分钟填 `5`，长期训练填 `45`，无法按单次计填 `null`）；
   - `isNullDebunk`: 布尔值，若该研究为大样本/系统评价且核心结论表明某常见付费项目/流行做法对核心终点**无显著获益/与对照持平**，填 `true`，否则 `false`。
7. `tags`: 从 {json.dumps(NEW_ALLOWED_TAGS, ensure_ascii=False)} 中选 1-2 个（首选包含 `{default_tag}`）。

仅输出合法 JSON：
{{
  "pass": true,
  "rejectReason": "",
  "studyDesign": "荟萃分析|系统评价|随机对照|交叉试验|观察队列|动物/机制",
  "sampleSize": 25871,
  "studyCount": 0,
  "underlyingObservational": false,
  "popCategory": "常规成人|运动训练者|超重/亚健康|中老年|特种/极限环境|动物/细胞",
  "popBadge": "50岁以上无病成人",
  "adverseReported": true,
  "headline": "...",
  "methodText": "...",
  "resultText": "...",
  "h": "D|P|T|B",
  "a": ["m_micro"],
  "o": ["CV"],
  "k": "short_snake_claim_key",
  "costMoney": "zero|low|recurring|unknown",
  "activeMinutes": 2,
  "isNullDebunk": false,
  "tags": ["{default_tag}"]
}}"""


def distill_paper_via_deepseek(api_key: str, paper: dict[str, Any], default_tag: str) -> dict[str, Any] | None:
    for attempt in range(2):
        try:
            prompt = build_v21_distill_prompt(paper, default_tag)
            if attempt == 1:
                prompt += "\n注意：上次输出触发了冒号/问号或禁用统计符号校验，请确保 headline 无冒号无问号，全文不含 HR=/OR=/RR=/CI/±/Cochrane/PubMed 等字样！"
            res = bc.call_deepseek(api_key, [{"role": "user", "content": prompt}])
            if not res or not res.get("pass"):
                return None
            hl = str(res.get("headline") or "").strip().rstrip("。.").replace("：", "，").replace(":", "，").replace("？", "").replace("?", "")
            mt = str(res.get("methodText") or "").strip().rstrip("。")
            rt = str(res.get("resultText") or "").strip().rstrip("。")
            mt = re.sub(r"^汇总(\d+)项", r"合并\1项", mt)
            mt = re.sub(r"^让(\d+)名", r"组织\1名", mt)
            res["headline"] = hl
            res["methodText"] = mt
            res["resultText"] = rt

            joined = f"{hl} {mt} {rt}"
            if bc.FORBIDDEN_OPINION_RX.search(joined) or bc.FORBIDDEN_ACADEMIC_JARGON_RX.search(joined):
                if attempt == 0:
                    continue
                return None
            if len(hl) < 12 or len(mt) < 20 or len(rt) < 22:
                if attempt == 0:
                    continue
                return None

            card = bc.assemble_porter_card(paper, res, [default_tag])
            card["tags"] = [t for t in (res.get("tags") or []) if t in NEW_TAG_SET][:2] or [default_tag]
            card["costMoney"] = res.get("costMoney") if res.get("costMoney") in ("zero", "low", "recurring", "unknown") else "unknown"
            act_m = res.get("activeMinutes")
            card["activeMinutes"] = int(act_m) if isinstance(act_m, (int, float)) and 0 <= act_m <= 600 else None
            card["isNullDebunk"] = bool(res.get("isNullDebunk"))
            return card
        except Exception as err:
            print(f"[warn] DeepSeek distill error ({paper.get('enTitle','')[:40]}): {err}", flush=True)
            time.sleep(0.6)
    return None


def infer_existing_cost_and_debunk(card: dict[str, Any]) -> None:
    """Deterministically infer objective reader Action Cost & zero-effect debunk flag on existing cards."""
    if card.get("costMoney") in ("zero", "low", "recurring"):
        return
    txt = f"{card.get('headline','')} {card.get('methodText','')} {card.get('resultText','')} {card.get('enTitle','')}".lower()
    a_codes = set(card.get("a") or [])

    # Recurring / paid consumables or hardware
    if re.search(
        r"补剂|胶囊|片剂|鱼油|omega-3|肌酸|乳清|蛋白粉|叶黄素|益生菌|益生元|hmb|牛磺酸|瓜氨酸|"
        r"甜菜根|酸樱桃|洋甘菊|大麻二酚|多维片|复合维生素|滴眼液|阿托品|地夸磷索|商业体检|"
        r"防蓝光|镜片|冲牙器|电动.*牙刷|净化器|hepa|报警器|追踪器|手环|冷疗舱|加压训练",
        txt,
    ) or (a_codes & {"m_crea", "m_prot", "m_micro", "m_herb"}):
        cost = "recurring"
    elif re.search(r"低钠盐|苹果醋|车前子|口香糖|牙缝刷|牙线|耳塞|眼罩|泡沫轴|弹力带|握力器", txt):
        cost = "low"
    elif a_codes & {
        "m_sleepext", "m_nap", "m_mealord", "m_tre", "m_sitbreak", "m_step",
        "m_breath", "m_retr", "m_intlv", "m_notify", "m_stretch", "m_iso",
        "m_aero", "m_hiit", "m_lift", "m_cold", "m_air", "m_portion",
    }:
        cost = "zero"
    else:
        cost = "unknown"
    card["costMoney"] = cost

    # Active minutes upper-bound (strictly conservative: only mark <=5 when action itself is brief!)
    act_min: int | None = None
    if re.search(r"30至90秒|30秒|60秒|15至30秒|每30分钟起身走[2-5]分钟|5分钟运动零食|每天5分钟呼吸|先吃菜肉|餐前喝500毫升水|关掉.*通知|视线之外|系安全带|戴头盔", txt):
        act_min = 5
    elif cost in ("recurring", "low") and re.search(r"吃|服|补|滴|换用低钠盐|报警器|自动续费", txt) and not re.search(r"训练|每周[2-6]次|跑步|骑行|深蹲", txt):
        act_min = 3
    elif re.search(r"10分钟|15分钟|20分钟", txt) and not re.search(r"60分钟|45分钟", txt):
        act_min = 20
    elif re.search(r"30分钟|40分钟|45分钟|60分钟", txt):
        act_min = 45
    card["activeMinutes"] = act_min

    # Direct high-sample null / myth-debunk check
    is_robust = card.get("tier") == "主干实证" or "荟萃" in (card.get("designBadge") or "") or "系统评价" in (card.get("designBadge") or "")
    has_null_main = bool(
        re.search(
            r"(?:与安慰剂|与对照|与不吃|与普通镜片|与常规|两组).*(?:无显著差异|没有显著差异|没拉开差距|完全持平|无差别|未见.*影响|无关联)|"
            r"实际生病天数没拉开差距|只站立.*没降|单加电解质留水不比白水强|体重和体脂.*没拉开",
            card.get("headline", "") + " " + card.get("resultText", ""),
        )
    )
    card["isNullDebunk"] = bool(card.get("isNullDebunk") or (is_robust and has_null_main))


def assign_sample_groups(papers: dict[str, dict[str, Any]]) -> None:
    """Group duplicate/companion reports of the exact same underlying cohort so sample counts never inflate."""
    by_abs_fp: dict[str, str] = {}
    by_title_norm: dict[str, str] = {}

    for pid, p in sorted(papers.items()):
        abs_norm = re.sub(r"[^a-z0-9]+", "", (p.get("enAbstract") or "").lower())
        title_norm = re.sub(r"[^a-z0-9]+", "", (p.get("enTitle") or "").lower())
        sg_id = f"SG_{pid[4:]}"
        if len(abs_norm) >= 180 and abs_norm[:260] in by_abs_fp:
            sg_id = by_abs_fp[abs_norm[:260]]
        elif len(title_norm) >= 32 and title_norm in by_title_norm:
            cand_sg = by_title_norm[title_norm]
            # Confirm author surname or N match before merging by title
            a0 = (p.get("enAuthors") or "").split()[0].lower()
            other_pid = "APO_" + cand_sg[3:]
            other_a0 = (papers.get(other_pid, {}).get("enAuthors") or "").split()[0].lower()
            if a0 and a0 == other_a0:
                sg_id = cand_sg
        if len(abs_norm) >= 180:
            by_abs_fp.setdefault(abs_norm[:260], sg_id)
        if len(title_norm) >= 32:
            by_title_norm.setdefault(title_norm, sg_id)
        p["sampleGroupId"] = sg_id


def main() -> int:
    RAW_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    api_key = bc.get_deepseek_key()
    if not api_key:
        raise RuntimeError("Missing DEEPSEEK_API_KEY in .env")

    existing_cards = bc.load_cards_pack()
    print(f"[stage-1] Loaded {len(existing_cards)} existing master cards.", flush=True)

    # 1. Unpack all 636 masters + 290 supportingRefs into flat papers dict
    papers: dict[str, dict[str, Any]] = {}
    parent_links: dict[str, str] = {}
    for c in existing_cards:
        cid = c["id"]
        cp = dict(c)
        refs = cp.pop("supportingRefs", []) or []
        papers[cid] = cp
        for r in refs:
            rid = r["id"]
            parent_links[rid] = cid
            if rid not in papers:
                rp = dict(r)
                rp.setdefault("lane", bc.normalize_lane_str(rp.get("tier", "")) if hasattr(bc, "normalize_lane_str") else ("前沿探索" if rp.get("tier") in ("前沿探索", "激进") else "主干实证"))
                rp["tier"] = rp["lane"]
                rp.setdefault("tags", list(c.get("tags") or []))
                rp.setdefault("popCategory", c.get("popCategory", "常规成人"))
                rp.setdefault("popBadge", (rp.get("sampleBadge") or "成人样本").split("·")[0])
                rp.setdefault("a", list(c.get("a") or ["m_lift"]))
                rp.setdefault("o", list(c.get("o") or ["TSK"]))
                rp.setdefault("k", f"{c.get('k','claim')}_sub_{rid[-4:].lower()}")
                rp.setdefault("h", "P")
                rp.setdefault("caveatNote", c.get("caveatNote", "学术文献客观参数摘录，非医疗或行动建议"))
                papers[rid] = rp

    print(f"[stage-1] Unpacked {len(papers)} unique paper records.", flush=True)

    # Fix APO_64B4C40B8E human chewing crossover misclassification
    if "APO_64B4C40B8E" in papers:
        p64 = papers["APO_64B4C40B8E"]
        p64["popCategory"] = "常规成人"
        p64["popBadge"] = "健康成人"
        p64["designBadge"] = "交叉试验·N=26"
        p64["sampleBadge"] = "健康成人·交叉试验·N=26"
        p64["tier"] = "前沿探索"
        p64["lane"] = "前沿探索"
        p64["caveatNote"] = "单篇小样本人体交叉试验(N=26，附体外淀粉消化测定)｜文献客观参数摘录，非行动建议"

    # 2. Load or fetch PubMed XML metadata (backfills all 54 missing abstracts + funding/COI for all PMIDs!)
    funding_cache: dict[str, Any] = {}
    if FUNDING_CACHE_PATH.is_file():
        try:
            funding_cache = json.loads(FUNDING_CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            funding_cache = {}

    all_pmids = [p.get("pmid", "") for p in papers.values() if p.get("pmid")]
    uncached_pmids = [pm for pm in all_pmids if f"PMID:{pm}" not in funding_cache]
    if uncached_pmids:
        print(f"[stage-1] Batch-fetching PubMed XML (abstracts + funding/COI) for {len(uncached_pmids)} PMIDs...", flush=True)
        fetched_xml = batch_fetch_pubmed_xml_details(uncached_pmids)
        for pm, info in fetched_xml.items():
            funding_cache[f"PMID:{pm}"] = info
        bc.atomic_write_json(FUNDING_CACHE_PATH, funding_cache)

    # Backfill missing enAbstract / methodText / resultText on unpacked supportingRefs
    need_distill_refs: list[dict[str, Any]] = []
    for pid, p in papers.items():
        pm = (p.get("pmid") or "").strip()
        info = funding_cache.get(f"PMID:{pm}") if pm else None
        if info and not p.get("enAbstract") and info.get("enAbstract"):
            p["enAbstract"] = info["enAbstract"]
        if not p.get("methodText") or not p.get("resultText") or not p.get("designBadge"):
            if p.get("enAbstract"):
                need_distill_refs.append(p)

    mined_cache: dict[str, dict[str, Any]] = {}
    if MINED_CACHE_PATH.is_file():
        try:
            mined_cache = json.loads(MINED_CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            mined_cache = {}

    if need_distill_refs:
        todo_refs = [p for p in need_distill_refs if p["id"] not in mined_cache]
        print(f"[stage-1] Backfilling methodText/resultText via DeepSeek for {len(todo_refs)}/{len(need_distill_refs)} legacy refs...", flush=True)

        def backfill_one(rec: dict[str, Any]) -> None:
            dtag = remap_card_to_new_tags(rec)[0]
            distilled = distill_paper_via_deepseek(api_key, rec, dtag)
            if distilled:
                mined_cache[rec["id"]] = distilled

        if todo_refs:
            with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
                for fut in [ex.submit(backfill_one, r) for r in todo_refs]:
                    fut.result()
            bc.atomic_write_json(MINED_CACHE_PATH, mined_cache)

        for p in need_distill_refs:
            cached = mined_cache.get(p["id"])
            if cached:
                p["methodText"] = cached.get("methodText") or p.get("protocol") or p["headline"]
                p["resultText"] = cached.get("resultText") or p["headline"]
                p["designBadge"] = cached.get("designBadge") or "实证研究"
                p["tier"] = cached.get("tier") or p["tier"]
                p["lane"] = p["tier"]
                p["costMoney"] = cached.get("costMoney", "unknown")
                p["activeMinutes"] = cached.get("activeMinutes")
                p["isNullDebunk"] = bool(cached.get("isNullDebunk"))
            else:
                p.setdefault("methodText", p.get("protocol") or p["headline"])
                p.setdefault("resultText", p["headline"])
                p.setdefault("designBadge", "实证研究")

    # 3. Salvage high-value null/debunk papers from processed_ledger.json + Mine 19 High-ROI Expansion Veins!
    salvage_pmids = [
        "29599478",  # Chronic nicotinamide riboside (NR) supplementation: elevates NAD+ but null BP/arterial stiffness
        "26383887",  # Whole-body cryotherapy (-100C) Cochrane review: null soreness/recovery vs rest
        "27402922",  # Magnesium supplementation 368mg/d: tiny 2.0 mmHg systolic BP effect
    ]
    raw_new_candidates: dict[str, tuple[dict[str, Any], str]] = {}

    for spm in salvage_pmids:
        raw_new_candidates[f"PMID:{spm}"] = ({"pmid": spm}, "#省钱避坑")

    print(f"[stage-2] Querying Europe PMC & OpenAlex concurrently across {len(HIGH_ROI_EXPANSION_VEINS)} high-ROI veins...", flush=True)
    existing_dois = {(p.get("doi") or "").strip().lower() for p in papers.values() if p.get("doi")}
    existing_pmids = {(p.get("pmid") or "").strip() for p in papers.values() if p.get("pmid")}

    # Fetch salvage PMIDs first
    salvage_missing = [pm for pm in salvage_pmids if f"PMID:{pm}" not in funding_cache]
    if salvage_missing:
        for pm, info in batch_fetch_pubmed_xml_details(salvage_missing).items():
            funding_cache[f"PMID:{pm}"] = info
    for spm in salvage_pmids:
        sinfo = funding_cache.get(f"PMID:{spm}")
        if sinfo and spm not in existing_pmids and len(sinfo.get("enAbstract") or "") >= 150:
            cid = bc.make_card_id({"pmid": spm, "doi": sinfo["doi"], "enTitle": sinfo["enTitle"]})
            raw_new_candidates[f"PMID:{spm}"] = (
                {
                    "id": cid,
                    "pmid": spm,
                    "doi": sinfo["doi"],
                    "doiUrl": f"https://doi.org/{sinfo['doi']}" if sinfo["doi"] else f"https://pubmed.ncbi.nlm.nih.gov/{spm}/",
                    "journal": sinfo["journal"],
                    "citedCount": sinfo.get("citedCount", 50),
                    "isOpenAccess": sinfo.get("isOpenAccess", False),
                    "enTitle": sinfo["enTitle"],
                    "enAuthors": sinfo["enAuthors"],
                    "enAbstract": sinfo["enAbstract"],
                    "defaultTag": "#省钱避坑",
                },
                "#省钱避坑",
            )

    vein_lock = threading.Lock()

    def fetch_vein(vein: dict[str, Any]) -> None:
        vtag = vein["tag"]
        for pq in vein.get("pubmed_queries", []):
            for info in search_epmc_core_candidates(pq, retmax=4):
                pm = info["pmid"]
                doi = info["doi"]
                if len(info.get("enAbstract") or "") < 150 or not info.get("enTitle"):
                    continue
                if any(x in info["enTitle"].lower() for x in bc.EXCLUDED_TITLE_TERMS):
                    continue
                if (pm and pm in existing_pmids) or (doi and doi.lower() in existing_dois):
                    continue
                cid = bc.make_card_id({"pmid": pm, "doi": doi, "enTitle": info["enTitle"]})
                if cid in papers:
                    continue
                rec = {
                    "id": cid,
                    "pmid": pm,
                    "doi": doi,
                    "doiUrl": f"https://doi.org/{doi}" if doi else f"https://pubmed.ncbi.nlm.nih.gov/{pm}/",
                    "journal": info["journal"],
                    "citedCount": info.get("citedCount", 50),
                    "isOpenAccess": info.get("isOpenAccess", False),
                    "enTitle": info["enTitle"],
                    "enAuthors": info["enAuthors"],
                    "enAbstract": info["enAbstract"],
                    "defaultTag": vtag,
                }
                key = f"PMID:{pm}" if pm else f"DOI:{doi.lower()}"
                with vein_lock:
                    if pm:
                        funding_cache[f"PMID:{pm}"] = info
                    raw_new_candidates.setdefault(key, (rec, vtag))

        for oq in vein.get("oa_queries", []):
            for orec in search_openalex_candidates(oq, vtag, per_page=4):
                pm = orec.get("pmid", "")
                doi = orec.get("doi", "")
                if (pm and pm in existing_pmids) or (doi and doi.lower() in existing_dois) or orec["id"] in papers:
                    continue
                key = f"PMID:{pm}" if pm else f"DOI:{doi.lower()}"
                with vein_lock:
                    raw_new_candidates.setdefault(key, (orec, vtag))

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for fut in [ex.submit(fetch_vein, v) for v in HIGH_ROI_EXPANSION_VEINS]:
            fut.result()
    bc.atomic_write_json(FUNDING_CACHE_PATH, funding_cache)

    # Distill all new candidates via DeepSeek (cached in MINED_CACHE_PATH)
    valid_new_cands = [
        (rec, vtag)
        for (rec, vtag) in raw_new_candidates.values()
        if rec.get("enTitle") and len(rec.get("enAbstract") or "") >= 150 and rec.get("id") not in papers
    ]
    todo_new = [(rec, vtag) for (rec, vtag) in valid_new_cands if rec["id"] not in mined_cache]
    print(f"[stage-2] Distilling {len(todo_new)} uncached new high-ROI papers (total_recalled={len(valid_new_cands)})...", flush=True)

    lock = threading.Lock()

    def distill_new_worker(item: tuple[dict[str, Any], str]) -> None:
        rec, vtag = item
        card = distill_paper_via_deepseek(api_key, rec, vtag)
        with lock:
            if card:
                mined_cache[rec["id"]] = card
                print(f"  [+v21 {card['tier']} | {card['tags'][0]}] {card['headline']}", flush=True)
            else:
                mined_cache[rec["id"]] = {"_rejected": True}

    if todo_new:
        with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
            for fut in [ex.submit(distill_new_worker, it) for it in todo_new]:
                fut.result()
        bc.atomic_write_json(MINED_CACHE_PATH, mined_cache)

    added_new_count = 0
    for rec, vtag in valid_new_cands:
        cached = mined_cache.get(rec["id"])
        if cached and not cached.get("_rejected") and cached.get("headline"):
            papers[rec["id"]] = cached
            added_new_count += 1

    print(f"[stage-2] Added {added_new_count} verified high-ROI expansion papers -> total papers = {len(papers)}", flush=True)

    # 4. Crossref funder lookup for non-PMID DOIs + attach fundingProvenance, new 8 tags, cost & sampleGroupId
    non_pmid_dois = [
        (pid, (p.get("doi") or "").strip())
        for pid, p in papers.items()
        if not (p.get("pmid") or "").strip() and (p.get("doi") or "").strip()
    ]
    uncached_dois = [(pid, d) for pid, d in non_pmid_dois if f"DOI:{d.lower()}" not in funding_cache]
    if uncached_dois:
        print(f"[stage-2] Checking Crossref funders concurrently for {len(uncached_dois)} non-PMID DOIs...", flush=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            futs = {ex.submit(fetch_crossref_funders, d): d for _, d in uncached_dois}
            for fut, d in futs.items():
                funding_cache[f"DOI:{d.lower()}"] = {"grants": fut.result(), "coi": "", "affiliations": []}
        bc.atomic_write_json(FUNDING_CACHE_PATH, funding_cache)

    for pid, p in papers.items():
        pm = (p.get("pmid") or "").strip()
        doi = (p.get("doi") or "").strip()
        finfo = (
            funding_cache.get(f"PMID:{pm}")
            or (funding_cache.get(f"DOI:{doi.lower()}") if doi else None)
            or {"grants": [], "coi": "", "affiliations": []}
        )
        prov = classify_funding_provenance(
            finfo.get("grants") or [],
            finfo.get("coi") or "",
            finfo.get("affiliations") or [],
            p.get("enAbstract") or "",
        )
        p["funding"] = prov
        p["tags"] = remap_card_to_new_tags(p)
        infer_existing_cost_and_debunk(p)
        if pid in parent_links:
            p["legacyParentId"] = parent_links[pid]

    assign_sample_groups(papers)

    bc.atomic_write_json(PAPERS_MASTER_PATH, papers)
    distinct_sg = len({p["sampleGroupId"] for p in papers.values()})
    missing_abs = sum(1 for p in papers.values() if not p.get("enAbstract"))
    indep_cnt = sum(1 for p in papers.values() if p["funding"]["independentStrict"])
    comm_cnt = sum(1 for p in papers.values() if p["funding"]["status"].startswith("commercial"))
    debunk_cnt = sum(1 for p in papers.values() if p.get("isNullDebunk"))
    zero_cost_cnt = sum(1 for p in papers.values() if p.get("costMoney") == "zero")
    print(
        f"[done] Saved {len(papers)} master paper records ({distinct_sg} independent sample groups, "
        f"missing_abstracts={missing_abs}, strict_independent={indep_cnt}, commercial_disclosed={comm_cnt}, "
        f"null_debunk={debunk_cnt}, zero_cost={zero_cost_cnt}) -> {PAPERS_MASTER_PATH}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
