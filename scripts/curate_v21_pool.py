#!/usr/bin/env python3
"""Curate newly mined v21 papers:
1. Prune OpenAlex/EPMC off-scope false hits (LLM dataset, currency macroeconomics, agriculture, gene knockout, study protocols without results);
2. Deduplicate any case-variant DOI duplicates (e.g. NordICC uppercase/lowercase title);
3. Fetch exact landmark DOIs for General Health Checks (Cochrane), Drip Pricing (Blake et al. Marketing Science),
   Notification Attentional Cost (Stothart et al.), Notification Batching (Kushlev et al.), and Smoke Alarm Trials;
4. Refresh public-grant `independentStrict` classification accurately for Europe PMC records where `grantsList`
   is strictly public research councils and zero corporate affiliation/grant exists.
"""

from __future__ import annotations

import json
import re
import sys
import urllib.parse
from pathlib import Path


def re_sub_jargon(text: str) -> str:
    s = text.replace("效应量", "幅度").replace("置信区间", "波动范围").replace("显著性", "明显程度")
    s = s.replace("?", "，").replace("？", "，")
    return re.sub(r"\s+", " ", s).strip()

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "scripts"))
import build_cards as bc  # noqa: E402
import enrich_and_mine_v21 as em  # noqa: E402

RAW_CACHE_DIR = ROOT_DIR / "data" / "raw_cache"
PAPERS_MASTER_PATH = RAW_CACHE_DIR / "v21_papers_master.json"
FUNDING_CACHE_PATH = RAW_CACHE_DIR / "v21_funding_cache.json"
MINED_CACHE_PATH = RAW_CACHE_DIR / "v21_mined_cards_cache.json"

PRUNE_OFFSCOPE_IDS = {
    "APO_8FC4DFA88E",  # Nitric oxide and peroxynitrite biochemistry review
    "APO_F44997F294",  # Mouse hindlimb NIR-II imaging
    "APO_0BC6D939D6",  # Rat/human fear pharmacology review
    "APO_8498BCF3FC",  # Maternal postpartum depression clinical review
    "APO_4821089E3B",  # mHealth economic evaluation meta-review
    "APO_CF7EFA729D",  # Baby boomers technology readiness survey
    "APO_1F91335065",  # Mobile phone ownership in hypertension survey
    "APO_53E052F950",  # papR gene knockout in insect larvae
    "APO_C682926F1B",  # The Pile 800GB LLM dataset
    "APO_CC340AD893",  # PLCO trial design-only paper (no outcome numbers)
    "APO_C446E4538A",  # TANGO2 design-and-rationale protocol paper (no results)
    "APO_4FB2CF0C4C",  # Exchange arrangements anchor currency macroeconomics
    "APO_D4ABB6B24B",  # Residential solar electricity tariffs welfare economics
    "APO_55E25D6092",  # Sharing economy business model taxonomy
    "APO_0420708968",  # Agricultural intercropping crop yield
    "APO_EFC396D1CC",  # Clinician osteoporosis guideline without trial comparison
    "APO_69A212B9EC",  # Hyperbaric oxygen hospital therapy narrative review
    "APO_0EE0056F2A",  # Duplicate NordICC entry (keep canonical PMID-linked APO_52E9192823)
    "APO_07FDD755EF",  # Narrative review without quantitative trial comparison
    "APO_6EDDB43AC3",  # Narrative review without quantitative trial comparison
    "APO_58712B4CC8",  # Integrative workplace review without intervention numbers
    "APO_B71B57C1E5",  # Descriptive emergency department surveillance count
    "APO_ADA21BD2E7",  # 2000 medical cost accounting report
    "APO_E47013C16C",  # Dairy barn rubber mat cow hoof traction agriculture paper
}

EXACT_LANDMARK_DOIS = [
    ("10.1002/14651858.cd009009.pub3", "#省钱避坑"),  # Cochrane: General health checks in adult populations (17 RCTs, N=251,891)
    ("10.1287/mksc.2020.1261", "#省钱避坑"),          # Blake, Moshary, Sweeney & Tadelis: Price Salience and Product Choice (StubHub drip pricing field RCT)
    ("10.1037/xhp0000100", "#专注记忆"),              # Stothart et al.: The attentional cost of receiving a cell phone notification
    ("10.1016/j.chb.2019.03.021", "#专注记忆"),       # Kushlev et al.: Batching smartphone notifications RCT
    ("10.1136/ip.2007.017608", "#居家安全"),          # Rowland/Istre/smoke alarm lithium battery vs standard battery trial
    ("10.1542/peds.108.5.1156", "#居家安全"),         # Smoke alarm installation & fire injury protection
]


def fetch_by_exact_doi(doi: str, default_tag: str) -> dict[str, object] | None:
    url = f"https://api.openalex.org/works/https://doi.org/{urllib.parse.quote(doi, safe='/')}"
    try:
        item = bc.http_get_json(url, timeout=15, retries=1, try_proxy_fallback=True)
        title = bc.clean_text(item.get("title") or item.get("display_name") or "")
        abstract = bc.reconstruct_openalex_abstract(item.get("abstract_inverted_index"))
        ids = item.get("ids") or {}
        raw_pmid = str(ids.get("pmid") or "").strip()
        pmid = raw_pmid.rstrip("/").split("/")[-1] if raw_pmid else ""
        if (not abstract or len(abstract) < 140) and pmid:
            epmc = em.batch_fetch_pubmed_xml_details([pmid]).get(pmid)
            if epmc and len(epmc.get("enAbstract") or "") >= 140:
                abstract = epmc["enAbstract"]
                title = title or epmc["enTitle"]
        if not title or len(abstract) < 140:
            return None
        src_obj = (item.get("primary_location") or {}).get("source") or {}
        j_title = src_obj.get("display_name") or "Journal"
        pub_year = str(item.get("publication_year") or "").strip()
        return {
            "id": bc.make_card_id({"pmid": pmid, "doi": doi, "enTitle": title}),
            "pmid": pmid,
            "doi": doi,
            "doiUrl": f"https://doi.org/{doi}",
            "journal": f"{bc.clean_text(j_title)} · {pub_year}" if pub_year else bc.clean_text(j_title),
            "citedCount": int(item.get("cited_by_count") or 0),
            "isOpenAccess": bool((item.get("open_access") or {}).get("is_oa")),
            "enTitle": title,
            "enAuthors": bc.format_authors_openalex(item),
            "enAbstract": abstract,
            "defaultTag": default_tag,
        }
    except Exception as err:
        print(f"[warn] Exact DOI fetch failed for {doi}: {err}", flush=True)
        return None


def main() -> int:
    api_key = bc.get_deepseek_key()
    papers: dict[str, dict] = json.loads(PAPERS_MASTER_PATH.read_text(encoding="utf-8"))
    funding_cache: dict = json.loads(FUNDING_CACHE_PATH.read_text(encoding="utf-8")) if FUNDING_CACHE_PATH.is_file() else {}
    mined_cache: dict = json.loads(MINED_CACHE_PATH.read_text(encoding="utf-8")) if MINED_CACHE_PATH.is_file() else {}

    before_n = len(papers)
    for bad_id in PRUNE_OFFSCOPE_IDS:
        papers.pop(bad_id, None)

    # Deduplicate any case-variant identical DOIs (preferring record with PMID)
    by_doi: dict[str, str] = {}
    to_drop: list[str] = []
    for pid, p in sorted(papers.items(), key=lambda kv: (1 if kv[1].get("pmid") else 0, int(kv[1].get("citedCount") or 0)), reverse=True):
        d = (p.get("doi") or "").strip().lower()
        if not d:
            continue
        if d in by_doi and not p.get("legacyParentId") and pid not in {c["id"] for c in bc.load_cards_pack()}:
            to_drop.append(pid)
        else:
            by_doi[d] = pid
    for pid in to_drop:
        papers.pop(pid, None)
    print(f"[curate] Pruned {before_n - len(papers)} off-scope/dup expansion items -> {len(papers)} papers.", flush=True)

    # Fetch exact landmark DOIs
    existing_dois = {(p.get("doi") or "").strip().lower() for p in papers.values() if p.get("doi")}
    for doi, vtag in EXACT_LANDMARK_DOIS:
        if doi.lower() in existing_dois:
            continue
        rec = fetch_by_exact_doi(doi, vtag)
        if not rec or rec["id"] in papers:
            continue
        card = mined_cache.get(rec["id"])
        if not card or card.get("_rejected"):
            card = em.distill_paper_via_deepseek(api_key, rec, vtag)
            if card:
                mined_cache[rec["id"]] = card
        if card and not card.get("_rejected"):
            if rec.get("pmid"):
                f_epmc = em.batch_fetch_pubmed_xml_details([rec["pmid"]]).get(rec["pmid"])
                if f_epmc:
                    funding_cache[f"PMID:{rec['pmid']}"] = f_epmc
            papers[card["id"]] = card
            print(f"  [+landmark {card['tier']} | {card['tags'][0]}] {card['headline']}", flush=True)

    bc.atomic_write_json(MINED_CACHE_PATH, mined_cache)
    bc.atomic_write_json(FUNDING_CACHE_PATH, funding_cache)

    # Refresh accurate funding provenance: public grant + zero corporate affiliation/grant/COI -> public_independent_grant
    for pid, p in papers.items():
        pm = (p.get("pmid") or "").strip()
        doi = (p.get("doi") or "").strip()
        finfo = (
            funding_cache.get(f"PMID:{pm}")
            or (funding_cache.get(f"DOI:{doi.lower()}") if doi else None)
            or {"grants": [], "coi": "", "affiliations": []}
        )
        prov = em.classify_funding_provenance(
            finfo.get("grants") or [],
            finfo.get("coi") or "",
            finfo.get("affiliations") or [],
            p.get("enAbstract") or "",
        )
        if prov["status"] == "public_grant_coi_unreported":
            # Verified public research council grant(s) AND zero corporate grants/affiliations/abstract sponsor
            prov["independentStrict"] = True
            prov["badge"] = "公共科研基金资助 · 未检出企业署名"
        p["funding"] = prov
        p["tags"] = em.remap_card_to_new_tags(p)
        em.infer_existing_cost_and_debunk(p)

        # Clean any residual academic jargon (e.g. '效应量') in paper-level Chinese summary fields shown in drawer
        JARGON_RESULT_FIXES: dict[str, str] = {
            "APO_09AC3CB77E": "高频打断比低频多降血糖（标准化降幅0.30），但胰岛素、甘油三酯、血压和血管舒张功能两组没拉开差距",
            "APO_73A1CBA5BA": "冷水组腿力恢复幅度1.02、纵跳0.38、肌酸激酶降0.77、酸痛降1.04，冲刺-0.59没拉开差距，纵跳只在赛后48小时见效",
            "APO_0FEC25365E": "跟不冷疗比，只有冷满180秒那晚夜间动作次数明显减少，改善幅度很大；冷90秒和拆成两段90秒都没拉开差距",
            "APO_7B1F917536": "低负荷加压训练增力幅度0.523，低负荷不加压更差，大负荷训练0.674仍高出一截",
            "APO_5A509E30BE": "单次拉伸后刚度降幅0.772，长期训练后只降0.608且未达显著，总拉伸时长只与单次效果相关",
            "APO_E160492254": "全程坐7小时后TNF-α涨67%、IL-1β涨49%、PAI-1涨49%、纤维蛋白原涨62%；插走3分钟组TNF-α降22%、PAI-1降42%、纤维蛋白原降44%，IL-1β降9%无显著变化",
            "APO_8497CB191F": "两组最大摄氧量都涨，但肌酸组涨幅显著小于安慰剂组（标准化差值负0.32），补充后最大摄氧量也小幅低于安慰剂组（标准化差值负0.20）",
            "APO_341AA794DD": "只有每30分钟走5分钟组血糖增量面积显著低于不打断组（净降11.8）；收缩压四种打断方式都比不打断降，每60分钟走1分钟降5.2mmHg，每30分钟走5分钟降4.3mmHg",
            "APO_43DBD0ED21": "训练总量配平后，每周练两次比练一次增肌标准化幅度更高（0.49对0.30），同一肌群练两次比练一次长更多肌肉",
            "APO_CA0BCB530A": "预冷在固定负荷运动中改善表现的标准化幅度为0.74，高于自选节奏的0.29；运动中降温在两种模式下改善幅度相当（0.45对0.35）",
            "APO_8EE17EEB79": "总久坐者颈痛关联比值比1.50，手机高使用关联比值比2.11，电脑使用关联比值比1.30，而纯坐着时长关联不显著；大学生群体信号最明显",
            "APO_51F89378CA": "鱼油组肌肉量平均多增0.33公斤，起立行走用时缩短0.30秒；每天超2克鱼油者肌肉量多增0.67公斤，补超6个月者步行速度提升1.78米每秒",
            "APO_F57A1AF1DF": "长睡与糖尿病视网膜病变关联比值比1.84（全天含午睡总长睡比值比1.74），短睡与白内障关联比值比1.20；每晚超10小时者近视关联比值比1.02",
            "APO_A32A3B7BBD": "步数最低档血压高波动比值比1.44，夜醒最多档比值比1.37；两项叠加比值比2.01，相加交互超额相对风险0.20",
            "APO_C0B118A0CE": "白天午睡者高血压风险比不午睡者高19%（汇总风险比1.19），单项研究显示夜班夜间小睡者高血压关联比值比0.79",
            "APO_DFB2E12D45": "每天午睡60分钟以上者糖尿病关联比值比1.46，白天过度困倦比值比2.00，而不足60分钟的短午睡与糖尿病风险无关联",
            "APO_F774E9E1B0": "抑郁患病与夜间光照关联，床头实测比值比1.45、手腕1.30、卫星室外1.10；老年人比值比1.56、青少年未达显著；抑郁发病未达显著",
            "APO_CA64AF908E": "观察队列里摄入多者超重估计比值比1.84、代谢综合征1.31、糖尿病1.14、高血压1.13；随机试验里超重肥胖者体重中等幅度下降",
            "APO_83F23C6DCA": "戴头盔者对比不戴者头部受伤汇总比值比0.40、脑伤0.42、面部伤0.53、致命伤0.27；三项颈部伤研究汇总比值比1.36，但可能不适用于更轻的现代头盔",
            "APO_FFC9191ED6": "单独实施意向组戒烟率14.3%（对照组3.6%）；作为多组件一部分时8.2%对5.8%，整体戒烟比值比1.70（平均戒烟率10.7%对4.9%）",
            "APO_B456E72509": "脂肪肝患病比值比集中组0.36、分散组0.47；全因死亡风险比集中组0.35、分散组0.48，高心血管风险比值比也接近（0.27与0.39）",
            "APO_46BC5DC42B": "益生菌改善症状（比值比0.53），粪菌移植也改善症状（比值比0.46），益生元与合生元未见显著改善，无严重不良事件",
            "APO_D6C049CEA7": "事后按首餐时间中位数09:56分组对比，晚吃组夜间连续血糖比早吃组显著高出0.26 mmol/L，白天平均血糖两组无显著差异",
            "APO_C5559E2C04": "社区医用或外科口罩对比不戴口罩，流感样或新冠样疾病风险比0.95（9项试验共276917人），实验室确诊流感或新冠风险比1.01（6项试验共13919人），均无实质差异；医用口罩对比N95实验室确诊流感风险比1.10（5项8407人）；手卫生急性呼吸道感染相对降14%（9项52105人），流感样与实验室确诊未见显著下降",
            "APO_32667A54F4": "团体锻炼跌倒率降29%（16项3622人）、跌倒风险降15%（22项5333人）；居家锻炼分别降32%（7项951人）与22%（6项714人）；维生素D整体跌倒率持平（7项9324人）且跌倒风险无显著差异（13项26747人），仅基线维D偏低者可能获益；居家安全改造跌倒率降19%（6项4208人）、风险降12%（7项4051人）",
            "APO_F1C43C76FB": "总死亡风险比0.99（9项试验155899人），心血管死亡风险比1.03（8项152435人），癌症死亡风险比1.01（8项139290人），均无实质差异；1项试验显示6年新诊断总数增加20%，住院、残疾、担忧或误工未见改善",
            "APO_9A02F77348": "加心理对照训练组零食频次、总份量和超加工食品份量均显著低于假训练组与常规组，体重指数降幅也更大；假训练组与常规组在零食频次和总份量上无差异，但超加工食品份量存在差异",
            "APO_BD1D473374": "除最陡上坡正20%与平地、最陡下坡负20%与平地不相关外，各坡度能耗彼此相关；平地与除负20%外的下坡能耗越低者膝伸肌力越大，上坡各档均无此关联；最省氧下坡坡度随速度在负14%到负20%间移动",
            "APO_0158DE24DB": "干眼和视疲劳问卷评分下降，调节灵敏度上升，但泪膜破裂时间、睑板腺等客观体征及其余双眼视觉参数无变化，停用一周后症状改善消失",
        }
        if pid in JARGON_RESULT_FIXES:
            p["resultText"] = JARGON_RESULT_FIXES[pid]
        EXACT_HEADLINE_FIXES: dict[str, str] = {
            "APO_E160492254": "久坐7小时四项炎症涨五成，每半小时走3分钟三项降两至四成",
            "APO_8497CB191F": "吃肌酸组最大摄氧量涨幅反而显著小于安慰剂组",
            "APO_63F8CAA06B": "餐前喝甜饮料比白水当餐多吃7.8%，换牛奶果汁多吃14.9%",
            "APO_341AA794DD": "久坐每30分钟起身走5分钟显著压低血糖曲线，血压四种剂量都降",
            "APO_65BB73D284": "发力时想外部目标急性力量小幅提升，长期仅下肢多涨",
            "APO_E8855C660B": "一条胳膊固定时练对侧，固定侧力量流失中等幅度减缓，肌肉量仅近端略保",
            "APO_CA0BCB530A": "高温下预冷对固定负荷运动提升更明显，自选节奏提升较小",
            "APO_8EE17EEB79": "高手机使用人群颈痛比值比达2.11，单算坐着时长关联不显著",
            "APO_51F89378CA": "老年人补鱼油，肌肉量小增0.33公斤且起立行走快0.30秒",
            "APO_8570391EB2": "连续值班超24小时报告车祸比值比2.3 险情比值比5.9",
            "APO_F57A1AF1DF": "长睡人群糖网比值比1.84 短睡人群白内障比值比1.20",
            "APO_A32A3B7BBD": "步数垫底叠加夜醒最多 血压高波动比值比达2.01",
            "APO_C0B118A0CE": "白天午睡者高血压风险高19%，夜班夜间小睡比值比0.79",
            "APO_F774E9E1B0": "夜间光照与抑郁患病关联，床头实测比值比1.45而卫星室外光1.10",
            "APO_CA64AF908E": "无糖甜味剂观察队列超重比值比1.84，随机试验里超重者体重反降",
            "APO_83F23C6DCA": "戴头盔骑行头伤比值比0.40脑伤0.42 颈伤比值比1.36",
            "APO_0D6D99D474": "无糖饮料替含糖饮料半年，总热量降幅同白水且甜点降更多，但蔬果增幅不及白水",
            "APO_5F3CEFE66D": "慢性腰痛练深层核心控制，长期疼痛比不治疗多降13分，但与其他运动无临床差距",
            "APO_D6C049CEA7": "妊娠糖尿病首餐早于09:56者，观察到夜间血糖比晚吃组低0.26mmol/L",
            "APO_1D789C673E": "咖啡因单补或茶氨酸单补没拉开差距，两者合补三种投壶和认知错误率才一起变好",
            "APO_288B6C5C5A": "两场模拟七人制之间泡冷水，第二场冲刺纵跳变差，慢跑段反而更猛",
            "APO_0158DE24DB": "20-20-20提醒让眼干疲劳降且调节灵敏度升，泪膜与其余视觉没变",
            "APO_F773C1E510": "每日补两千单位维生素D约五年三个月，骨折风险与安慰剂持平",
        }
        if pid in EXACT_HEADLINE_FIXES:
            p["headline"] = EXACT_HEADLINE_FIXES[pid]
        if pid == "APO_D6C049CEA7":
            p["tier"] = "前沿探索"
            p["lane"] = "前沿探索"
            p["designBadge"] = "观察分析·N=71"
            p["methodText"] = "对71名妊娠糖尿病孕妇（原随机试验分配血糖监测方式）按首餐时间中位数09:56事后分为早吃与晚吃两组，校正混杂后对比24小时连续血糖"
        elif pid == "APO_1790C45FCD":
            p["tier"] = "前沿探索"
            p["lane"] = "前沿探索"
            p["designBadge"] = "事后相关分析·N=120"
            p["methodText"] = "利用既有双盲试验中120名电脑视疲劳成人的数据做事后相关分析，检验2小时电脑任务前后主观视疲劳评分与临界闪烁融合频率的相关性"
        elif pid == "APO_EDD2381366":
            p["tier"] = "前沿探索"
            p["lane"] = "前沿探索"
            p["designBadge"] = "探索分析·N=72"
        elif pid == "APO_1265D00569":
            p["tier"] = "前沿探索"
            p["lane"] = "前沿探索"
            p["designBadge"] = "交叉试验·3组共60人"
            p["costMoney"] = "none"
            p["activeMinutes"] = None
            p["headline"] = "交通噪音50分贝时注意与心算优于70分贝，背景语音干扰心算与回忆"
            p["methodText"] = "三项独立实验分别测试50、60、70分贝交通噪音与60分贝背景语音对认知的影响：实验1 Stroop注意任务24人、实验2多步心算18人、实验3序列词表回忆18人"
            p["resultText"] = "注意与多步心算任务（实验1至2）在50分贝交通噪音下表现均优于70分贝；60分贝背景语音对涉及存储功能的心算与序列词表回忆（实验2至3）造成干扰；70分贝交通噪音在Stroop最烦人，背景语音在心算与序列回忆最烦人"
        elif pid == "APO_A7BD51E5BD":
            p["methodText"] = "30名45岁以上超重或肥胖成人按2比1随机分组，每日两次每次服2片500毫克（每次1000毫克、日总2000毫克）NAD前体或安慰剂，连吃28天，前后测体成分、血压、血脂和体能"
        elif pid == "APO_1555911AD2":
            p["tier"] = "前沿探索"
            p["lane"] = "前沿探索"
            p["designBadge"] = "交叉试验·42与49人"
            p["methodText"] = "两项四周交叉实验（实验1共42名女性三盘同上，实验2共49名女性分三道依次上）每周吃一次午餐，交叉轮换单一或多菜色与每份450克或600克"
        elif pid == "APO_26E22A5408":
            p["methodText"] = "把950名屏幕终端用户随机双盲分两组（鱼油组470人、橄榄油安慰剂组480人），每日两次每次4粒（日总8粒，每粒含180毫克EPA与120毫克DHA），吃满6个月"
        elif pid == "APO_C8541742E7":
            p["methodText"] = "四项实验分别对比室内跑步机步行与静坐、户外步行与室内静坐等条件下的发散思维与聚合思维得分"
        elif pid == "APO_C5559E2C04":
            p["methodText"] = "系统综述共纳78项物理防护随机试验；其中医用或外科口罩对比不戴口罩12项（社区10项），N95对比医用口罩5项，手卫生对比对照19项"
        elif pid == "APO_3CF66B29C7" and p.get("methodText"):
            p["methodText"] = str(p["methodText"]).replace("不报 leisure 锻炼", "不报业余锻炼")
        if pid == "APO_076452E81F":
            p["methodText"] = "汇总7项急性交叉试验（受试者多数为超重或肥胖成人），对比久坐中插入频繁短站或轻强度短走与连续久坐，测量餐后血糖、胰岛素和收缩压"
        db_str = str(p.get("designBadge") or "")
        if ("荟萃" in db_str or "系统评价" in db_str) and "·1篇" not in db_str:
            for mk in ("headline", "methodText", "resultText"):
                if p.get(mk) and ("同一批" in p[mk] or "同批" in p[mk]):
                    s_m = str(p[mk])
                    s_m = re.sub(r"同一批(\d+\s*(?:项|篇|份))", r"纳入的\1", s_m)
                    s_m = re.sub(r"同一批(\d+\s*名)", r"汇总的\1", s_m)
                    s_m = re.sub(r"同一批(?:对照)?(?:研究|试验|实验|队列)(?:里|中)?", "纳入的各研究中", s_m)
                    s_m = re.sub(r"把同一批([^，,。；;]{1,10}?)分成", r"把各试验\1分成", s_m)
                    s_m = re.sub(r"把同(?:一)?批([^，,。；;]{1,10}?)的", r"把各试验中\1的", s_m)
                    s_m = re.sub(r"把同一批人", "把各研究受试者", s_m)
                    s_m = re.sub(r"让同一批人在", "各交叉试验受试者在", s_m)
                    s_m = re.sub(r"同(?:一)?批足球员", "足球运动员", s_m)
                    s_m = re.sub(r"同一批运动任务", "不同运动任务汇总", s_m)
                    s_m = re.sub(r"同一批动作任务(?:里|中)?", "各动作学习实验中", s_m)
                    s_m = re.sub(r"同一批抗阻耐力测试里", "多项抗阻耐力测试汇总中", s_m)
                    s_m = re.sub(r"同一批进食实验里", "多项进食实验中", s_m)
                    s_m = re.sub(r"同一批菜单和食物", "相同菜单与食物对照实验中", s_m)
                    s_m = re.sub(r"同一批菜单", "相同菜单对照实验中", s_m)
                    s_m = re.sub(r"同(?:一)?批", "各纳入试验的", s_m)
                    p[mk] = s_m
        for cn_k in ("headline", "methodText", "resultText", "caveatNote"):
            if p.get(cn_k):
                p[cn_k] = re_sub_jargon(str(p[cn_k]))

        # Exact audited primary null / zero-net-benefit / debunk papers (prevents secondary '两组没拉开差距' false positives)
        TRUE_NULL_DEBUNK_IDS = {
            "APO_C212869E50",  # PHS II daily multivitamin N=14,641 CVD/mortality null
            "APO_4AEF8BA962",  # USPSTF beta-carotene harm > benefit, vitamin E zero net benefit
            "APO_A15A287C66",  # 390k cohort multivitamin mortality HR 1.04 null
            "APO_BD57B390FE",  # VITAL 1g fish oil N=25,871 primary CVD/cancer null
            "APO_9387D2B36F",  # VITAL 2000 IU vitamin D N=25,871 primary cancer/CVD null
            "APO_F773C1E510",  # VITAL 2000 IU vitamin D N=25,871 fracture null
            "APO_075E012153",  # BMJ calcium intake/supplements fracture review null in low-bias trials
            "APO_5285804C96",  # Cochrane 17 RCTs blue-light lenses eye strain/vision null
            "APO_F1C43C76FB",  # Cochrane N>180k general health checks mortality null
            "APO_87BEC813F2",  # Cochrane whole-body cryotherapy soreness null/uncertain
            "APO_78105AEA51",  # 19 RCTs gait retraining running economy & performance null
            "APO_C5559E2C04",  # Cochrane 78 RCTs community masks ILI/confirmed flu null (hand-hygiene arm filtered at node level)
            "APO_32667A54F4",  # Cochrane 159 RCTs falls review: vitamin D arm null (exercise/home-mod arms filtered at node level)
            "APO_1F6E8FA161",  # 14 RCTs zinc lozenges: multi-ligand flavored arm 0 days (single-ligand arm filtered at node level)
            "APO_E0F4FC7E4A",  # 7 RCTs zinc lozenges: citric/sorbitol arm blunted (active arm filtered at node level)
            "APO_E618744D61",  # N=3018 cold shower: actual illness days null (self-reported sick-leave arm filtered at node level)
        }
        p["isNullDebunk"] = pid in TRUE_NULL_DEBUNK_IDS

        # Cost overrides for supplement/equipment/desk/cooling-vest studies that also had exercise/sleep action codes
        EXACT_COST_OVERRIDES: dict[str, str] = {
            "APO_9DDF6DB29C": "low",        # Minimalist/motion-control shoes, treadmill & biofeedback equipment
            "APO_BDE3D18CD2": "unknown",    # Public-access AED equipment + volunteer training program
            "APO_A4D586B11D": "unknown",    # Public-access AED deployment
            "APO_6AE7D87733": "recurring",  # Daily 2g oral L-carnitine supplementation for 6 weeks
            "APO_3F327084AA": "recurring",  # Caffeine supplementation + napping
            "APO_12432F525C": "recurring",  # 200mg caffeine before night-shift nap
            "APO_E326A092A1": "recurring",  # Caffeine + L-theanine supplementation
            "APO_42649BDB98": "low",        # L-menthol mouth rinse / ice slurry
            "APO_2479FE53CA": "low",        # Menthol mouth rinsing
            "APO_6E9D8AD2C7": "low",        # Coffee vs nap vs sleep extension comparison
            "APO_DF2466CED7": "low",        # Grapefruit / grapefruit juice preloads
            "APO_2A6140AE90": "low",        # Whole walnuts vs walnut butter
            "APO_1BA5AE7EDA": "low",        # Blood flow restriction (BFR) cuffs
            "APO_E9C693CFB7": "low",        # Blood flow restriction (BFR) cuffs
            "APO_056EAA1433": "unknown",    # 808nm low-level laser therapy device
            "APO_2C15F55E68": "unknown",    # Photobiomodulation therapy device
            "APO_43700948A0": "unknown",    # Transcranial direct current stimulation (tDCS)
            "APO_861776BDD4": "unknown",    # Myoelectric wearable orthosis glove
            "APO_B3162A1F4F": "unknown",    # Lower-body positive pressure anti-gravity treadmill
            "APO_65742E91A6": "unknown",    # Cycle and treadmill workstations
            "APO_87F95197FB": "unknown",    # Wearable contact-tracing hardware
            "APO_AD441C8986": "low",        # Fitbit activity tracker
            "APO_DF4EC220CB": "low",        # Cooling ice vest
            "APO_91A992F80A": "low",        # External precooling ice vest / packs
            "APO_7DF7F94AE0": "low",        # Torso cooling vest
            "APO_4DD80EAE83": "low",        # Ice slurry + iced towels precooling
            "APO_291AF38D71": "low",        # Thigh ice packs / cooling vest
            "APO_FADDDCC84E": "low",        # Cooling vest + ice slurry
            "APO_1E17518F02": "unknown",    # Sit-stand desk workstation hardware
            "APO_4F039B3651": "unknown",    # Sit-stand workstation hardware
            "APO_7E825AD46E": "unknown",    # Sit-stand desk workstation hardware
            "APO_8707D776F5": "unknown",    # Sit-stand desk workstation hardware
            "APO_3AE94C89C8": "unknown",    # Sit-stand desk workstation hardware
            "APO_844FC2F945": "unknown",    # Sit-stand desk workstation hardware
            "APO_2B69F7B93B": "unknown",    # Standing desks
            "APO_76FDB1551F": "unknown",    # Standing desks
            "APO_C76D976722": "unknown",    # Sit-stand workstations
            "APO_9530E93E50": "unknown",    # Under-pillow Bluetooth pressure sensor mat
            "APO_8022E4532E": "unknown",    # Genium microprocessor prosthetic knee
            "APO_6314DE32F6": "unknown",    # Under-desk leg-extension pedal workstation
            "APO_F211DC4034": "unknown",    # Active pedal/treadmill workstation
            "APO_E4163619CE": "low",        # Weighted blanket
            "APO_7241120EFA": "low",        # Wearable sleep tracker + smartphone app
            "APO_E9F1BD3ADA": "low",        # Activity tracker intervention
            "APO_5F17FAE27B": "low",        # Portable palm-cooling device
            "APO_588E6B88A8": "unknown",    # Multi-component workplace sit-stand overhaul
            "APO_0870D928A6": "unknown",    # Custom posture-guidance pad/device
            "APO_1713139006": "recurring",  # Creatine supplementation
            "APO_39220ABC21": "low",        # Inspiratory muscle training resistance device
            "APO_35C447C338": "low",        # Inspiratory muscle training resistance device
            "APO_8C6768D52B": "low",        # Inspiratory muscle training resistance device
            "APO_38F95327F9": "low",        # Inspiratory muscle training resistance device
            "APO_7E79DEC39D": "low",        # Inspiratory muscle training resistance device
            "APO_6A687A7FFD": "low",        # Inspiratory muscle training resistance device
            "APO_E2F1B0BAEB": "low",        # Inspiratory muscle resistance trainer
            "APO_7B172A1F01": "recurring",  # Carbon-plate advanced footwear technology shoes
            "APO_A2B4B7FAF4": "recurring",  # Advanced footwear technology running shoes
            "APO_5CAD17ED53": "recurring",  # Carbon-plate running shoes
            "APO_BD1D473374": "low",        # Motorized instrumented grade treadmill running economy study
            "APO_0118D949DD": "recurring",  # Thick-midsole TPE running shoes
            "APO_854405A1E4": "recurring",  # 40mm vs 50mm stack running shoes
            "APO_13EBB9FFBC": "low",        # Minimalist running shoes transition
            "APO_E4BE92610A": "low",        # Minimalist shoes
            "APO_9EB2E0E594": "low",        # Minimalist footwear daily wear
            "APO_0851FC87B0": "low",        # Minimalist footwear
            "APO_4EC5CE35CD": "low",        # Minimalist vs cushioned running shoes
            "APO_C9AA740584": "recurring",  # Monthly gym membership subscription
            "APO_0E5A2C48C9": "low",        # Aspartame/monk-fruit/stevia/sucrose beverages
            "APO_B8C0A29128": "low",        # Vinegar-soaked dried apples
            "APO_2E03090AAC": "low",        # Hydrogen-rich cold water
            "APO_EF753E8EED": "low",        # Diabetes-specific nutritional formula
            "APO_2EAD6DA624": "low",        # Daily 1100 kJ hazelnuts/chocolate/potato chips
            "APO_E5F924418C": "low",        # Trekking poles equipment
            "APO_752A7C30FD": "low",        # Wearing 3 GPS/accelerometer tracking devices
            "APO_6D90F30CB5": "low",        # GPS receiver hardware
            "APO_E3B370A456": "unknown",    # Pre-sleep low-concentration CO2 inhalation device
            "APO_2A0E624308": "unknown",    # Pre-sleep CO2 inhalation device
            "APO_87BEC813F2": "recurring",  # Whole-body cryotherapy chamber (-100°C)
            "APO_0FEC25365E": "recurring",  # Whole-body cryotherapy chamber (-180°C)
            "APO_BB52F348D2": "recurring",  # Whole-body cryotherapy chamber
            "APO_496C43E7DB": "recurring",  # Whole-body cryotherapy (-110°C)
            "APO_834AF631FF": "recurring",  # Orthokeratology lenses + repeated low-level red-light device
            "APO_7FB2957159": "low",        # Swimming pool training facility
            "APO_2F4750BAD4": "unknown",    # Clinical physical therapy sessions
            "APO_E4026D690F": "unknown",    # Financial cash-incentive step program
            "APO_03014717DD": "low",        # Compares cold-water immersion vs whole-body cryotherapy chamber
            "APO_F3EFAA52FF": "low",        # Stretching board equipment
            "APO_8CA6D6F7D7": "low",        # Inspiratory muscle training resistance device + HIIT
            "APO_64626CB79F": "low",        # Inspiratory muscle training resistance device
            "APO_58CF0BBCA8": "low",        # Phase-change material cooling blanket
            # Invasive / facility / HVAC / VR / cooling-device / specialized-preload / gym-equipment overrides
            "APO_8E65EA2C95": "unknown",    # Botulinum toxin intradermal nerve block + 39°C water-perfused suit
            "APO_3B8570928E": "recurring",  # Post-exercise sauna bathing facility
            "APO_9CB3FA7D91": "unknown",    # Cold water immersion + whole-/partial-body cryostimulation
            "APO_18174718E6": "unknown",    # Massage vs cold water immersion vs compression garments
            "APO_08A214895D": "unknown",    # Virtual reality meal headset experiment
            "APO_07B1412A4B": "unknown",    # Green-certified office building & commercial HVAC ventilation
            "APO_07A440C5AC": "unknown",    # Commercial open-plan office 30 L/s/person mechanical ventilation
            "APO_3B5EAF50EB": "unknown",    # Climate chamber pure CO2 injection vs bioeffluents exposure
            "APO_53F346CF45": "unknown",    # Climate chamber 26-37°C 70% RH passive thermal exposure
            "APO_E1E2C2A8A7": "unknown",    # Climate chamber 75 dB noise + heat exposure
            "APO_D8018EA87F": "low",        # Palm-cooling device between sprint bouts
            "APO_CA26AAF1DE": "low",        # Palm-cooling device during cycling
            "APO_C7AFCAAEF0": "low",        # Precooling/percooling ice vests, packs, and slurry in SCI athletes
            "APO_C83E410BEE": "low",        # Menthol solution ingestion / mouth rinse
            "APO_4410BA3F63": "low",        # Ice slurry ingestion
            "APO_7CE3B50469": "low",        # Firefighter cold-water tub / ice slurry cooling
            "APO_1333DC715D": "low",        # 50g Parmesan cheese + boiled egg preload
            "APO_11AB56DF37": "low",        # MSG-supplemented soup preload
            "APO_DA4F95676B": "low",        # Specially formulated high-amylose bread
            "APO_D87B029E24": "low",        # Child safety restraint / booster seat equipment survey
            "APO_5F566EAF43": "low",        # Gym barbell/machine resistance load comparison
            "APO_3800984D12": "low",        # Gym heavy vs light 1RM resistance load comparison
            "APO_84A7EB5ACD": "low",        # Gym 1RM resistance load comparison
            "APO_4B53055BAE": "low",        # Barbell squat 60-80% 1RM cluster rest
            "APO_A02DCB62F4": "low",        # Gym weekly resistance set volume meta-analysis
            "APO_3A44C83D12": "low",        # Gym leg-press 16-32 weekly sets
            "APO_41A613544C": "low",        # Gym 20% vs 80% 1RM resistance training
            "APO_604CF8BF07": "low",        # Gym 70% vs 90% 1RM bench press
            "APO_3AE2C457A5": "low",        # Machine unilateral power resistance training
            "APO_A13217AAF3": "low",        # Gym bench press, squat & seated row split
            "APO_43DBD0ED21": "low",        # Gym resistance training frequency meta-analysis
            "APO_7E78DA887B": "low",        # Bench press & bench-press throw conditioning
            "APO_089F085F24": "low",        # Barbell squat & bench press 1RM training
            "APO_2E4584A01C": "low",        # Barbell bench press EMG focus study
            "APO_4AAD9796A2": "low",        # Barbell full-squat velocity training
            "APO_430956375D": "low",        # Gym leg-press & bench-press 80% 1RM rest-pause
            "APO_69EEF4E2C4": "low",        # Gym squat & bench-press 1RM rest-interval study
            "APO_4549FD724A": "low",        # Gym 70% 1RM multi-set resistance training
            "APO_029CA8566D": "low",        # Gym 60-80% 1RM resistance training
            "APO_DC081D508B": "low",        # Free-weight >=75% 1RM resistance training + diet
            "APO_79762E4D51": "low",        # Heavy barbell contrast training
            "APO_757366B770": "low",        # Olympic weightlifting barbell training
            "APO_8C332FA1C8": "low",        # Velocity-based training sensor + barbell load
            "APO_EFE5DF42B7": "low",        # Motorized +/-6 deg treadmill + in-shoe pressure insoles
            "APO_C0AF4DD5AF": "low",        # Motorized grade treadmill walking/running
            "APO_83B5D1E9DF": "low",        # Cycle ergometer sprint interval training
            "APO_30D1FD4DF3": "low",        # Supervised cycle ergometer HIIT
            "APO_0DBBD5AC29": "low",        # Supervised high-intensity barbell resistance training (LIFTMOR)
            "APO_1FDFB429DF": "low",        # Instructor-led indoor cycling classes
            "APO_5896D4C8C2": "low",        # Supervised cardiac rehab exercise program
            # Non-actionable passive risk / genetic / pollution / lockdown / platform-audit / surveillance studies
            "APO_CDBD4E54DF": "none",       # Mendelian randomization genetic predisposition to insomnia
            "APO_5064C00E97": "none",       # Ambient city SO2 & black-smoke pollution mortality
            "APO_FF76BFCAC8": "none",       # COVID-19 lockdown natural experiment survey
            "APO_3ADA5B58B6": "none",       # Lockdown enterprise collaboration tools survey
            "APO_9CF3D2B701": "none",       # Static code & traffic privacy audit of 20,991 Android apps
            "APO_6C0284AF40": "none",       # Platform-side StubHub checkout fee salience experiment
            "APO_3447A8E85F": "none",       # News website cancellation flow dark-pattern audit
            "APO_8570391EB2": "none",       # Resident >24h extended work-shift crash odds
            "APO_2D49DB4EE5": "none",       # Resident heavy-call 24h shift reaction impairment
            "APO_F57A1AF1DF": "none",       # Long/short sleep ocular disease observational ORs
            "APO_76289EF893": "none",       # Self-reported long/short sleep mortality cohort
            "APO_CA24201BBD": "none",       # Prediabetes short-sleep progression to T2D cohort
            "APO_1694C4A7D0": "none",       # Pediatric sleep insufficiency & daytime impairment review
            "APO_8EE17EEB79": "none",       # Sedentary / smartphone neck-pain observational ORs
            "APO_A32A3B7BBD": "none",       # Low steps + nocturnal awakenings BP variability ORs
            "APO_C0B118A0CE": "none",       # Daytime napping hypertension cohort risk
            "APO_DFB2E12D45": "none",       # >60m napping diabetes & sleepiness observational ORs
            "APO_A6CC4F76FA": "none",       # CDC foodborne outbreak surveillance
            "APO_BBC99D11F4": "none",       # Fatal B. cereus foodborne case report
            "APO_F40CAEF1A2": "none",       # Cross-sectional fMRI distraction neural connectivity
            "APO_8CD09EFE74": "none",       # Post-meal snack wanting vs liking correlation
            "APO_E6B6EC6024": "none",       # Cross-sectional activity vs convergent thinking null correlation
            "APO_E77B73B63D": "none",       # Uphill vs downhill +/-8% treadmill physiological comparison
            "APO_8C4041BF54": "none",       # Biomechanical patellofemoral force comparison across activities
            "APO_780BC78F36": "none",       # Ad-libitum salted/high-fat pasta passive overconsumption lab study
            "APO_0C4019C538": "unknown",    # Climate chamber pure CO2 injection exposure (600-2500 ppm)
            "APO_FC598CB270": "unknown",    # Lab overnight sleep-deprivation + 50-nap intensive sleep retraining
            # Ergometer / cycling / motorized-treadmill / calibrated-dynamometer / tub-immersion / starch-powder overrides
            "APO_B1E4334AC0": "low",        # Inertial-load cycle ergometer 4-second sprint bouts
            "APO_3555021BC0": "low",        # Stationary cycle ergometer 15-min break
            "APO_31C95324EF": "low",        # Motorized uphill/downhill treadmill walking
            "APO_01C486C325": "low",        # Cycling time-trial heat acclimation
            "APO_A0C2BBC8BF": "low",        # 60-min isothermal cycling heat acclimation
            "APO_215CFF9A43": "low",        # 90-min isothermal cycling heat acclimation
            "APO_4FBCD9C91A": "low",        # Heat-chamber / precooling running protocol
            "APO_EB86DDA18E": "low",        # Treadmill running + 40-min 40°C hot-water tub immersion
            "APO_444646E69D": "low",        # Cycling / calibrated handgrip / stretching lab comparison
            "APO_E0C92F4F34": "low",        # Stationary cycling vs 40°C hot-water tub immersion
            "APO_D4FAAAA41A": "low",        # Semi-recumbent cycling ergometer vs 42°C hot-water tub
            "APO_92240D879C": "low",        # Fasted stationary cycling ergometer protocol
            "APO_DA5D453B03": "low",        # Stationary cycling + 40°C hot-water tub immersion
            "APO_54B3D44AE0": "low",        # Precooling tub immersion + 4.8 m/s fan + cycling ergometer
            "APO_A74DCD49F6": "low",        # 20-min cold-water tub immersion + cycle ergometer time trial
            "APO_639481FD1E": "low",        # 4°C cold beverage + incremental cycle ergometer test
            "APO_6A388D28C6": "low",        # Calibrated isometric handgrip dynamometer training
            "APO_8FD28863EA": "low",        # Calibrated isometric handgrip dynamometer training meta-analysis
            "APO_D943B4D16B": "low",        # Calibrated 60% MVC handgrip dynamometer training
            "APO_3B62A090AF": "low",        # Isometric handgrip dynamometer training meta-analysis
            "APO_40C0AE2BCD": "low",        # Calibrated 30% MVC handgrip dynamometer training
            "APO_8432834F90": "low",        # Isometric handgrip dynamometer training meta-analysis
            "APO_1A6E4884BB": "low",        # Calibrated 30% MVC handgrip dynamometer bout
            "APO_DED9C7B9DA": "low",        # TheraBand elastic resistance band neck training
            "APO_0860775757": "low",        # Wearable HRV biofeedback sensor training
            "APO_671FD69340": "low",        # Small-sided volleyball court & ball training
            "APO_D1A0076C7E": "low",        # Post-exercise cold-water tub immersion meta-analysis
            "APO_C0EE285AAE": "low",        # 14°C cold-water tub immersion
            "APO_5DB7B62A7C": "low",        # 11°C cold-water / 41°C hot-water tub immersion
            "APO_0DC2B03720": "low",        # 7-15°C cold-water tub immersion meta-analysis
            "APO_2EE4BB2B15": "low",        # Cold-water tub immersion for hyperthermia
            "APO_6E65A6D96F": "low",        # Cold-water tub immersion meta-analysis
            "APO_206ED14A96": "low",        # Thermal heat/cold packs & immersion
            "APO_061D159ADF": "low",        # Cold-water tub immersion vs ice slurry ingestion
            "APO_DC49A212ED": "low",        # Post-combat cold-water tub immersion
            "APO_72212D79D5": "low",        # Post-lifting 10°C cold-water tub immersion
            "APO_288B6C5C5A": "low",        # 15-min ice-bath immersion between matches
            "APO_410DD1C0B4": "low",        # 10°C cold-water tub immersion + thermal chamber
            "APO_54DFC9E3A4": "low",        # 25°C/42°C contrast leg-bath tubs
            "APO_CA0BCB530A": "low",        # Precooling/percooling vests, cold packs & ice slurry meta-analysis
            "APO_E18E7AA0E8": "low",        # Formulated resistant starch type 1/2 supplementation
            "APO_94E8CE409F": "low",        # Formulated resistant starch meal substitution
            "APO_A0AF732FE5": "low",        # Specially bred high-resistant-starch rice
            "APO_B1A19C9703": "low",        # High-amylose maize starch supplementation in buns
            "APO_760722ED9D": "low",        # Supervised cardiac rehabilitation sprint interval ergometer
            "APO_3AFA598E1D": "low",        # Supervised ergometer sprint interval vs aerobic training
            "APO_C22EF17A40": "low",        # Gym %1RM resistance training meta-analysis
            "APO_1E4998B562": "low",        # Gym heavy multi-set resistance training meta-analysis
            "APO_84B2584A14": "low",        # Gym resistance training frequency meta-analysis
            "APO_8D23EFB8C1": "low",        # Gym resistance training set-volume meta-analysis
            "APO_C10E356A84": "low",        # Gym resistance training attentional focus RCT
            "APO_62D8FAF5C6": "low",        # Wearable actigraph sleep monitoring + feedback
            "APO_D53C4B9B70": "low",        # Center-based 2x/wk supervised exercise program (LIFE trial)
            "APO_1DC74D0AD5": "none",       # Observational Ramadan pre-vs-during athlete comparison
            "APO_468EBEC6DD": "none",       # Lab sleep-restriction (4h/6h) harm exposure study
            "APO_07C4C60613": "none",       # Lab chronic sleep-restriction harm exposure study
            "APO_62E4C471C8": "none",       # Lab 6h sleep-restriction harm exposure study
            "APO_A2BC448D3C": "none",       # Uninterrupted prolonged sitting blood-pressure harm meta-analysis
            "APO_7C914118D7": "none",       # Passive receipt of distracting phone notifications harm experiment
            "APO_973C707063": "none",       # Menu-labeling policy experiment meta-analysis
            "APO_BDF3A05BE8": "none",       # Virtual fast-food menu-label display policy experiment
            "APO_A5D458C744": "none",       # Virtual fast-food menu-label display policy experiment
            "APO_2EF69F47C3": "none",       # Virtual menu calorie/activity label display policy experiment
            "APO_D6C049CEA7": "none",       # Post-hoc median first-meal split secondary observational analysis
            # Clinical therapist / ultrasound-biofeedback / manual-therapy / tibial-accelerometer rehab overrides
            "APO_3D35426939": "low",        # Physiotherapist-supervised motor control with ultrasound vs sham ultrasound
            "APO_0D79CBD483": "low",        # Physiotherapist motor control with ultrasound feedback vs manipulative therapy
            "APO_7BFB71C98F": "low",        # Physiotherapist-led clinical rehabilitation
            "APO_D50CB6D3DA": "low",        # Supervised clinical progressive resistance rehab
            "APO_5F3CEFE66D": "low",        # Therapist-guided motor control rehab review
            "APO_9CC8EA6744": "low",        # Ultrasound-guided/assessed motor control rehab review
            "APO_DE99EF74DA": "low",        # Biofeedback / clinical neck strength rehab review
            "APO_8266FB32A2": "low",        # Biofeedback / clinical neck-scapular strength rehab review
            "APO_CAA7F3655B": "low",        # Clinical pain neurophysiology education + exercise sessions
            "APO_F7C06BE402": "low",        # Therapist thoracic/cervical myofascial release + exercise
            "APO_9F11D31108": "low",        # Therapist ischemic compression + muscle energy technique
            "APO_0263735EF5": "low",        # Clinical pain education + supervised motor control
            "APO_A936AEEFBC": "low",        # Hospital-supervised claudication walking therapy
            "APO_BEE3420908": "low",        # Clinic gait retraining with tibial accelerometer biofeedback
            "APO_D1B47AE3B9": "low",        # Supervised upper-crossed syndrome corrective therapy
            "APO_0006C276BC": "low",        # Supervised pro-soccer low-back-pain rehab
            # Mouth-rinse / pre-exercise caffeine / massage-gun / weight-loss-sheet / non-action thermal-rating overrides
            "APO_8BCE5DFAA2": "low",        # 25-trial carbohydrate mouth-rinse meta-analysis
            "APO_9343EEBDF8": "low",        # 5s 7%/14% carbohydrate mouth rinse
            "APO_90A0359A27": "low",        # 6%/16% carbohydrate mouth rinse
            "APO_63699A519F": "low",        # 5s/10s carbohydrate mouth rinse
            "APO_D9DEFF074B": "low",        # 10s carbohydrate mouth rinse
            "APO_6723966348": "low",        # Carbohydrate mouth rinse in BJJ
            "APO_BB97FCD838": "low",        # Carbohydrate mouth rinse 40km TT
            "APO_7B0898E59E": "low",        # Carbohydrate vs protein mouth rinse
            "APO_F653EA370C": "low",        # 5s maltodextrin mouth rinse
            "APO_E473038C00": "low",        # Carbohydrate mouth rinse every 5m
            "APO_FB5D9D652F": "low",        # Carbohydrate mouth rinse in Ramadan
            "APO_F23A6DB03B": "low",        # Carbohydrate/caffeine/menthol mouth-rinse NMA
            "APO_82E2DCEE53": "recurring",  # Microencapsulated caffeine 6 mg/kg pre-triathlon
            "APO_7098BD2642": "low",        # Pre-exercise caffeine 3-6 mg/kg in handball
            "APO_8830AA81CC": "low",        # Pre-exercise caffeine in volleyball
            "APO_EB1B209F22": "low",        # Caffeine supplementation umbrella review
            "APO_C2796C22CD": "low",        # Pre-exercise 3 mg/kg caffeine drink
            "APO_C6F5FD216D": "low",        # Caffeine supplementation 60-trial meta-analysis
            "APO_C29AE5C896": "low",        # Caffeine drink pre-30m TT
            "APO_3728E0D4F0": "low",        # Coffee 3 mg/kg caffeine pre-5km TT
            "APO_A5EA92C160": "low",        # Percussive massage gun hardware
            "APO_FF0D9814BF": "low",        # Volitional help sheet inside a weight-loss program
            "APO_808DF8A1BF": "none",       # Non-interventional pre-exercise thermal-sensation subgroup comparison
            # Verified zero-cost behavioral / attentional-cue / brightness / planning / home-practice interventions
            "APO_756768030C": "zero",       # Manually lowering screen brightness / free color-temp setting
            "APO_FFC9191ED6": "zero",       # Writing an if-then smoking cessation plan
            "APO_8F576A438E": "zero",       # Forming an exercise action plan
            "APO_BEFA10ADF3": "zero",       # Self-guided online mental contrasting + implementation intentions
            "APO_8A2A217723": "zero",       # Daily reading aloud + simple arithmetic at home
            "APO_97B83FB03A": "zero",       # Preparing to teach + interactive teaching
            "APO_BA6B37F8C6": "zero",       # Typing a subset of words while memorizing
            "APO_0BAD60C1C0": "zero",       # Studying in silence vs lyrical/instrumental music
            "APO_E5857E8BBD": "zero",       # Turning off background TV during cognitive/exam tasks
            "APO_B522ABA309": "zero",       # Resting 40m in urban green space with natural sound
            "APO_90F30E55D3": "zero",       # Weekly self-weighing + reading holiday diet leaflet
            "APO_595C2FC209": "zero",       # Increasing children's daily outdoor time
            "APO_E9888D8A2B": "zero",       # Increasing children's daily outdoor time
            "APO_C3E942B6A7": "zero",       # External vs internal attentional focus during motor learning
            "APO_F1986D548C": "zero",       # External vs internal focus cue in standing long jump
            "APO_54B1A9788E": "zero",       # External vs internal focus cue in pro athletes
            "APO_49B33B281E": "zero",       # External vs internal focus cue in vertical jump
            "APO_0921A5C660": "zero",       # Attentional focus cue in CMJ and drop jump
            "APO_C4EA87AF92": "zero",       # External vs internal focus cue during jump landing training
            "APO_D66604D365": "zero",       # External feedback cue during tennis serve practice
            "APO_B62B838416": "zero",       # Instructional vs motivational self-talk in sport tasks
            "APO_3EE8198B60": "zero",       # Instructional vs motivational self-talk in basketball class
            "APO_33AEE19D92": "zero",       # Self-talk cues during soccer skill practice
            "APO_E623862A34": "zero",       # Imagery + self-talk before tennis serve
            "APO_1C7EE6875F": "zero",       # Softer-landing gait retraining cue during running
            "APO_B8623B151D": "zero",       # Motor imagery arm during knee immobilization (NMES arm filtered at node level)
        }
        if pid in EXACT_COST_OVERRIDES:
            p["costMoney"] = EXACT_COST_OVERRIDES[pid]

        # Exact designBadge corrections where mined badge misquoted sample/randomization unit
        EXACT_DESIGN_BADGE_OVERRIDES: dict[str, str] = {
            "APO_BDE3D18CD2": "整群随机·993社区(>1.9万人)",
            "APO_78E97B1ECE": "随机对照·N=152850",
        }
        if pid in EXACT_DESIGN_BADGE_OVERRIDES:
            p["designBadge"] = EXACT_DESIGN_BADGE_OVERRIDES[pid]

        # Strict activeMinutes<=5 verification against actual protocol duration (multi-bout intervals, 15m chewing, RT sessions, animal/clinical)
        EXACT_DURATION_OVERRIDES: dict[str, int | None] = {
            "APO_E0F4FC7E4A": None,  # Dissolving zinc lozenges every 2 hours while awake
            "APO_1CB1E85356": None,  # Emergency bystander CPR until EMS arrival (no <=5m bound)
            "APO_847FA978FB": None,  # Telephone-guided CPR until EMS arrival (no <=5m bound)
            "APO_78E97B1ECE": None,  # Biennial FOBT + diagnostic colonoscopy follow-up
            "APO_225569512A": None,  # Biennial FOBT screening program
            "APO_3447A8E85F": None,  # News website cancellation flow audit
            "APO_6C0284AF40": None,  # Platform fee display salience experiment
            "APO_7C7A4FB164": None,  # Observational notification logging
            "APO_7C914118D7": None,  # Receiving notifications during sustained attention task
            "APO_D87B029E24": None,  # Telephone survey of child restraint knowledge
            "APO_FDAA58F581": None,  # 48h continuous indoor air purifier operation
            "APO_C5559E2C04": None,  # Community mask wearing across respiratory virus seasons
            "APO_5285804C96": None,  # Wearing blue-light filtering lenses daily
            "APO_83F23C6DCA": None,  # Wearing bicycle helmet throughout cycling trips
            "APO_B7A8B129F7": None,  # Rear-seat passenger travel throughout car trips
            "APO_AA5FD2988D": None,  # 16:8 daily eating window schedule
            "APO_71321DFF0D": None,  # Early 6h daily eating window schedule
            "APO_AF23DBC5F1": None,  # 6h daily eating window schedule
            "APO_42D01F9864": None,  # 6h daily eating window schedule
            "APO_14CDA6C0D3": None,  # 8h daily eating window schedule
            "APO_F47D7A5749": None,  # 8-10h daily eating window schedule
            "APO_2C07841466": None,  # PNF stretching vs foam rolling protocol without <=5m bound in abstract
            "APO_1BEEF723C7": 10,    # 6 x 10s repeated sprint protocol + creatine
            "APO_377985509C": None,  # Cycling at 70% VO2peak to exhaustion + Stroop
            "APO_4E58E62D5B": 15,    # 5m warm-up + reaction/grip + 30s Wingate
            "APO_A8320FD71F": 10,    # 7 x 6s sprint + 30s rest intervals
            "APO_C2796C22CD": 20,    # Bench press + vertical jump + 30s Wingate session
            "APO_68C9E40CC8": 2,     # 90-second micro-exercise bouts (3 x 90s = 4.5m/day)
            "APO_676FB40460": 3,     # 3 x 1-minute stair climbing bouts
            "APO_B1E4334AC0": 1,     # 5 x 4-second sprints per hour
            "APO_090697359F": 5,     # 2-5 min light walk/resistance breaks every 30m
            "APO_5C6A37DA0F": 3,     # 3-min squat or walk breaks every 45m
            "APO_5903059A98": 2,     # 2-min walk breaks every 20m
            "APO_F3CEAEC2CF": 5,     # 5-min light activity breaks every 30m
            "APO_B50F4CCE71": 2,     # 2-min walk breaks every 20m
            "APO_F40F117266": 2,     # 2-min brisk walk breaks every 20m
            "APO_368C9DE88D": 2,     # 2-min walk breaks every 30m
            "APO_B9CB443861": 1,     # 1-min half-squat breaks every 20m
            "APO_6523B06BCE": 3,     # 3-min light resistance breaks every 20m
            "APO_E160492254": 3,     # 3-min walk breaks every 30m
            "APO_239C9F0FA5": 5,     # 5-min slow breathing practice
            "APO_F3EFAA52FF": 5,     # 5-min ankle dorsiflexion stretch
            "APO_69AB253599": 4,     # ~4 min/day vigorous intermittent lifestyle physical activity (1-3m bouts)
            "APO_BB52F348D2": 3,     # 3-min whole-body cryotherapy
            "APO_0FEC25365E": 3,     # 180s whole-body cryotherapy
            "APO_E59CB1D763": 15,    # Chewing gum continuously for 15 minutes
            "APO_7FB2957159": 18,    # Aquatic sprint 12 x 30s + 60s rest (~18 min)
            "APO_1FDFB429DF": 18,    # Sprint interval 55 min/week across 3 sessions (~18 min/session)
            "APO_0DC2B03720": None,  # Cold water immersion spanning 30s to 2h across studies
            "APO_341AA794DD": 5,     # Breaking prolonged sitting with 1 or 5 min light walking bouts
            "APO_69C2301CF7": 6,     # 6-min rope skipping x 3/day
            "APO_41C44EB5C7": 16,    # 8-station 30-60s work + 60-90s rest circuit (12-20 min)
            "APO_D943B4D16B": 11,    # Handgrip 8 x 30s + rest intervals (~11 min)
            "APO_1F1571985E": 8,     # 3 x 60s stretch + 3 x 60s foam roll (>6 min)
            "APO_A5EA92C160": 8,     # Percussion gun 60s across 4 muscle groups x 2 legs (8 min)
            "APO_B08E668D93": 45,    # Creatine + 3x/wk resistance training
            "APO_2F7DF6A54A": 45,    # Creatine + 2x/wk heavy resistance training
            "APO_B691F28D80": 15,    # Fish oil + 5x6 maximal eccentric curls
            "APO_4E9B949443": 45,    # Testosterone + resistance training
            "APO_8497CB191F": 30,    # Creatine + exercise training sessions
            "APO_E362E6FD42": None,  # Autologous serum eye drops
            "APO_80CD55FB28": None,  # Intratympanic dexamethasone + curcumin
            "APO_86DB239E74": None,  # Rodent model
            "APO_C93E586136": None,  # Rodent model
            "APO_B0F97498FC": None,  # 54h metabolic chamber ad-libitum meals
            "APO_E975E3C412": None,  # 3-day military rations
            "APO_91288F0D49": None,  # 350 kcal breakfast composition
            "APO_ABEF838996": None,  # Observational cohort of dietary calcium, supplements, sucrose, sodium & fluid
            "APO_4B1F39DD71": None,  # 6-wk folic acid + water-perfused suit raising esophageal temp by 1°C
            "APO_A17AF7FEF7": None,  # 7-day creatine + 90-min 10% hypoxia gas inhalation
            "APO_2F6A7C1355": None,  # 600mg CBD cold-pressor stress lab test
            "APO_397EA98A19": 5,     # 5-min slow breathing crossover
            "APO_7E79DEC39D": 5,     # 5-min daily inspiratory muscle strength training
            "APO_A25C6AD78B": 5,     # 5-min caffeinated gum chewing
            "APO_D36E6EF3F0": 3,     # 3-min repeated low-level red-light session (twice daily)
            "APO_834AF631FF": 3,     # 3-min repeated low-level red-light session (twice daily)
            # Mouth-rinse (5-10s), 3-4m whole-body cryotherapy, 20-20-20 breaks, interdental aids, if-then plans & caffeine intake
            "APO_8BCE5DFAA2": 1,     # 5-10s carbohydrate mouth rinse meta-analysis
            "APO_9343EEBDF8": 1,     # 5s carbohydrate mouth rinse
            "APO_90A0359A27": 1,     # 5-10s carbohydrate mouth rinse
            "APO_63699A519F": 1,     # 5s vs 10s carbohydrate mouth rinse
            "APO_D9DEFF074B": 1,     # 10s carbohydrate mouth rinse
            "APO_6723966348": 1,     # Brief carbohydrate mouth rinse between grip bouts
            "APO_BB97FCD838": 1,     # Brief carbohydrate mouth rinse every 5km
            "APO_7B0898E59E": 1,     # Brief carbohydrate vs protein mouth rinse
            "APO_F653EA370C": 1,     # 5s maltodextrin mouth rinse
            "APO_E473038C00": 1,     # Brief carbohydrate mouth rinse every 5m
            "APO_FB5D9D652F": 1,     # Brief carbohydrate mouth rinse
            "APO_F23A6DB03B": 1,     # Brief carbohydrate/caffeine/menthol mouth rinse NMA
            "APO_42649BDB98": 1,     # Brief menthol mouth rinse / ice slurry intake
            "APO_C83E410BEE": 1,     # Brief menthol mouth rinse / solution intake every 5m
            "APO_2479FE53CA": 1,     # Brief menthol mouth rinse pre-ride
            "APO_496C43E7DB": 3,     # 3-min -110°C whole-body cryotherapy vs 3-min walk
            "APO_87BEC813F2": 4,     # 2-4 min whole-body cryotherapy exposure per session (Cochrane)
            "APO_0158DE24DB": 1,     # 20-second eye break every 20 minutes (20-20-20 rule)
            "APO_756768030C": 1,     # Lowering screen brightness setting
            "APO_050EFDA6D8": 3,     # Daily interdental brush / floss / oral hygiene aid (2-5 min)
            "APO_10C739F96F": 3,     # Daily interdental brushing vs flossing (2-5 min)
            "APO_A499B52304": 3,     # Daily interdental brush / rubber pick / floss (2-5 min)
            "APO_1DC4328D1F": 3,     # Daily oral irrigator vs interdental brush (2-5 min)
            "APO_6BC4D44026": 3,     # Superfloss vs water flosser interdental cleaning (2-5 min)
            "APO_D95E205B6D": 3,     # Interdental brush cleaning around orthodontic brackets (2-5 min)
            "APO_FFC9191ED6": None,  # Meta-analysis of smoking cessation implementation intentions (session duration unstated)
            "APO_FF0D9814BF": None,  # Weight-loss program volitional help sheet (session duration unstated)
            "APO_8F576A438E": None,  # Action/coping planning meta-analysis including face-to-face sessions
            "APO_BEFA10ADF3": 28,    # Self-guided online MCII (abstract explicitly states Mdn = 28 minutes)
            "APO_90F30E55D3": None,  # Twice-weekly self-weighing + holiday diet/PACE advice over 4-8 weeks
            "APO_DC0DF3E6BD": 2,     # Stair-climbing exercise snacks (isolated 53-60 stair ascents <1 min/bout)
            "APO_A67856C607": None,  # Caffeinated chewing gum meta-analysis (chew duration unstated, <=15m pre-exercise)
            "APO_14F05CF334": None,  # Caffeinated gum given 120/60/5m pre-ride (exact chew duration unstated)
            "APO_D6078075E6": None,  # Chewing 2 pieces of caffeine gum at -35/-5/+15m (exact chew duration unstated)
            "APO_8992DF2F30": None,  # Chewing 300mg caffeine gum pre-run (exact chew duration unstated)
            "APO_728A9CBCE3": None,  # Creatine supplementation trials often paired with resistance training in aging
            "APO_C32A14A0A3": 10,    # Explicitly chewed caffeine gum for 10 minutes
            "APO_7098BD2642": 2,     # Pre-exercise 3-6 mg/kg caffeine oral intake
            "APO_8830AA81CC": 2,     # Pre-exercise caffeine oral intake
            "APO_C6F5FD216D": 2,     # Pre-exercise caffeine oral intake
            "APO_C29AE5C896": 2,     # Pre-exercise caffeine drink intake
            "APO_3728E0D4F0": 2,     # Pre-exercise coffee 3 mg/kg caffeine intake
            "APO_B5E43C308B": 2,     # Swallowing 3 mg/kg caffeine capsule
            "APO_82E2DCEE53": 2,     # Swallowing 6 mg/kg microencapsulated caffeine
            "APO_808DF8A1BF": None,  # Observational thermal sensation subgroup comparison
        }
        if pid in EXACT_DURATION_OVERRIDES:
            p["activeMinutes"] = EXACT_DURATION_OVERRIDES[pid]

        # Enforce 100% English-abstract grounding for quick5m (activeMinutes <= 5):
        # Only papers whose enTitle/enAbstract explicitly reports a <=5 min / <=300 s single bout, break, rinse, or exposure retain activeMinutes <= 5.
        STRICT_ABSTRACT_VERIFIED_QUICK5M_MINUTES: dict[str, int] = {
            "APO_0158DE24DB": 1,  # 20-20-20 rule (20-s eye break every 20m)
            "APO_090697359F": 5,  # 2-5 min activity breaks every <=30 min
            "APO_0FEC25365E": 3,  # 180-s / 90-s partial-body cryostimulation
            "APO_239C9F0FA5": 5,  # five minutes (5 min) slow breathing
            "APO_341AA794DD": 5,  # 1 min or 5 min light walking breaks
            "APO_368C9DE88D": 2,  # 2 min single- or dual-task walking breaks
            "APO_397EA98A19": 5,  # 5-min slow-paced breathing
            "APO_496C43E7DB": 3,  # 3 min -110C whole-body cryotherapy
            "APO_5903059A98": 2,  # 2-min light/moderate walking breaks
            "APO_5AB2A0D2B5": 2,  # 3 x 30 s stair-climbing exercise snacks
            "APO_5C6A37DA0F": 3,  # 3-min walking or squatting breaks
            "APO_63699A519F": 1,  # 5-s and 10-s carbohydrate mouth rinse
            "APO_6523B06BCE": 3,  # 3 min simple resistance breaks
            "APO_676FB40460": 3,  # 3 x 1 min stair-climbing bouts
            "APO_68C9E40CC8": 2,  # 3 x 90-s (4.5 min/day) micro-exercise bouts
            "APO_77C0E00B22": 5,  # <=5 min exercise snacks
            "APO_7E79DEC39D": 5,  # 5 min daily inspiratory muscle strength training
            "APO_834AF631FF": 3,  # 3 minutes repeated low-level red-light therapy
            "APO_87BEC813F2": 4,  # two to four minutes whole-body cryotherapy
            "APO_9343EEBDF8": 1,  # 5 s carbohydrate mouth rinse
            "APO_97958EB089": 1,  # 15-30 s stair-climbing exercise snacks
            "APO_A25C6AD78B": 5,  # gum was chewed for 5 min
            "APO_B1E4334AC0": 1,  # 5 x 4-s sprints per hour
            "APO_B50F4CCE71": 2,  # 2 min walking breaks
            "APO_B9CB443861": 1,  # 1-min half-squat breaks
            "APO_BB52F348D2": 3,  # 3-min whole-body cryotherapy
            "APO_D36E6EF3F0": 3,  # 3 min repeated low-level red light
            "APO_D9DEFF074B": 1,  # 10 s carbohydrate mouth rinse
            "APO_E0646BA6E3": 5,  # 5-min daily structured respiration / cyclic sighing
            "APO_E160492254": 3,  # 3-min light-intensity walking breaks
            "APO_E618744D61": 2,  # 30, 60, or 90 seconds cold shower
            "APO_F3CEAEC2CF": 5,  # 5 min light activity breaks
            "APO_F3EFAA52FF": 5,  # Five-minute ankle static stretching
            "APO_F40F117266": 2,  # 2 min brisk walking breaks
            "APO_F653EA370C": 1,  # 5-s carbohydrate mouth rinse
            "APO_FB5D9D652F": 1,  # 5 s carbohydrate mouth rinse
        }
        if pid in STRICT_ABSTRACT_VERIFIED_QUICK5M_MINUTES:
            p["activeMinutes"] = STRICT_ABSTRACT_VERIFIED_QUICK5M_MINUTES[pid]
        elif isinstance(p.get("activeMinutes"), (int, float)) and p["activeMinutes"] <= 5:
            p["activeMinutes"] = None

        # Explicitly mark WITHDRAWN / RETRACTED review records as exploration-only and surface archival status
        if pid == "APO_10C739F96F":
            p["tier"] = "前沿探索"
            p["lane"] = "前沿探索"
            p["headline"] = "刷牙外加牙缝刷比加牙线一个月牙龈出血与菌斑更少（原综述已撤下归档）"
            p["resultText"] = "一个月随访加牙缝刷比单刷牙及加牙线牙龈炎和菌斑更低，三个月数据不足未见差异；该早期综述版本后因待更新已撤下归档"

        if p.get("popCategory") == "动物/细胞":
            p["activeMinutes"] = None
            p["costMoney"] = "unknown"
        # Purely observational / cohort / cross-sectional / correlational studies never test an executable action
        if any(k in str(p.get("designBadge") or "") for k in ("观察", "队列", "横断面", "病例对照", "仅相关", "事后相关")):
            p["costMoney"] = "none"
            p["activeMinutes"] = None

    em.assign_sample_groups(papers)
    bc.atomic_write_json(PAPERS_MASTER_PATH, papers)
    indep_cnt = sum(1 for p in papers.values() if p["funding"]["independentStrict"])
    comm_cnt = sum(1 for p in papers.values() if p["funding"]["status"].startswith("commercial"))
    print(f"[curate] Final curated papers={len(papers)} | public_indep={indep_cnt} | commercial_disclosed={comm_cnt}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
