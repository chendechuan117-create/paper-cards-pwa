#!/usr/bin/env python3
"""v24 Deterministic Merger & Dual-DLC Compiler (100% Gemini 4 Neon outputs, 0 DeepSeek calls):
1. Merges the 28 newly distilled empirical gap papers into `data/raw_cache/v21_papers_master.json`;
2. Compiles and validates the two independent lazy-loaded DLC packs (`CC BY 4.0` attributed to `eternity4719/HowToLiveBetter`):
   - `public/dlc/dlc_first_aid.json` (`TREE_FAxxxxxxxx` / `APO_FAxxxxxxxx`)
   - `public/dlc/dlc_cn_rules.json` (`TREE_CDxxxxxxxx` / `APO_CDxxxxxxxx`)
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "scripts"))
import apply_v22_neon_pool as v22  # noqa: E402
import apply_v23_htlb_pool as v23  # noqa: E402
import build_cards as bc  # noqa: E402
import enrich_and_mine_v21 as em  # noqa: E402
import synthesize_v21_trees as st  # noqa: E402

_CAND_SCRATCH_1 = Path("/home/chendechusn/.gemini/antigravity/brain/55be3353-717a-4e4b-b959-48229bde1c39/scratch")
_CAND_SCRATCH_2 = Path("/home/chendechusn/.gemini/antigravity-cli/brain/55be3353-717a-4e4b-b959-48229bde1c39/scratch")
SCRATCH_DIR = _CAND_SCRATCH_1 if _CAND_SCRATCH_1.is_dir() else _CAND_SCRATCH_2
PAPERS_MASTER_PATH = ROOT_DIR / "data" / "raw_cache" / "v21_papers_master.json"
LEDGER_PATH = ROOT_DIR / "data" / "processed_ledger.json"

GAP_RAW_PATH = SCRATCH_DIR / "v24_gap_raw_candidates.json"
GAP_DIST_PATH = SCRATCH_DIR / "v24_neon_distilled_gap.json"

DLC_RAW_PATH = SCRATCH_DIR / "v24_dlc_raw_entries.json"
DLC_SYNTH_PATH = SCRATCH_DIR / "v24_neon_dlc_trees.json"

DLC_OUT_DIR = ROOT_DIR / "public" / "dlc"

HTLB_REPO_URL = "https://github.com/eternity4719/HowToLiveBetter"
CC_BY_URL = "https://creativecommons.org/licenses/by/4.0/"
SYNC_DATE = "2026-10"


def clean_dlc_line(text: str, max_len: int, strip_colon: bool = False) -> str:
    s = v23.extra_clean_text(text, strip_colon=strip_colon)
    s = (
        s.replace("一定要", "须")
        .replace("千万不", "不可")
        .replace("千万", "")
        .replace("别碰", "规避")
        .replace("别签", "不签署")
        .replace("别信", "不采信")
        .replace("别买", "不购置")
        .replace("别吃", "不服用")
        .replace("别给", "不提供")
        .replace("别在", "不在")
        .replace("别把", "不将")
        .replace("别拿", "不用")
        .replace("别自己", "不自行")
        .replace("别先", "不先行")
        .replace("赶紧", "立即")
        .replace("切记", "")
    )
    # Scrub any forbidden opinion / jargon regex matches deterministically
    for _ in range(3):
        m1 = bc.FORBIDDEN_OPINION_RX.search(s)
        if m1:
            s = s.replace(m1.group(0), "")
        m2 = bc.FORBIDDEN_ACADEMIC_JARGON_RX.search(s)
        if m2:
            s = s.replace(m2.group(0), "")
    s = s.replace("?", "，").replace("？", "，")
    if strip_colon:
        s = s.replace(":", "，").replace("：", "，")
    s = re.sub(r"[，、]{2,}", "，", s)
    s = re.sub(r"\s+", " ", s).strip(" ，、；。")
    return st.sanitize_cn_line(s, max_len)


def merge_v24_gap_papers() -> int:
    papers: dict[str, dict[str, Any]] = json.loads(PAPERS_MASTER_PATH.read_text(encoding="utf-8"))
    ledger: dict[str, Any] = json.loads(LEDGER_PATH.read_text(encoding="utf-8")) if LEDGER_PATH.is_file() else {}
    orig_cnt = len(papers)

    raw_map = {c["id"]: c for c in json.loads(GAP_RAW_PATH.read_text(encoding="utf-8"))}
    dist_map = json.loads(GAP_DIST_PATH.read_text(encoding="utf-8"))

    seen_dois = {str(p.get("doi") or "").strip().lower() for p in papers.values() if p.get("doi")}
    seen_pmids = {str(p.get("pmid") or "").strip() for p in papers.values() if p.get("pmid")}
    added = 0

    for cid, d in dist_map.items():
        raw = raw_map.get(cid)
        if not raw or cid in papers:
            continue
        r_doi = str(raw.get("doi") or "").strip().lower()
        r_pmid = str(raw.get("pmid") or "").strip()
        if (r_doi and r_doi in seen_dois) or (r_pmid and r_pmid in seen_pmids):
            continue
        if not d.get("accept"):
            ledger[cid] = {
                "status": "neon_v24_rejected_scope",
                "title": raw.get("enTitle", ""),
                "reason": d.get("rejectReason", "off-scope"),
                "updatedAt": bc.now_iso(),
            }
            continue

        hl = clean_dlc_line(d.get("headline") or "", 44, strip_colon=True)
        mt = clean_dlc_line(d.get("methodText") or "", 115, strip_colon=False)
        rt = clean_dlc_line(d.get("resultText") or "", 135, strip_colon=False)
        cv = clean_dlc_line(d.get("caveatNote") or "学术文献客观参数摘录，非医疗或行动建议", 58, strip_colon=False)
        db = clean_dlc_line(d.get("designBadge") or "实证研究", 22, strip_colon=True)
        ok, why = v22.passes_text_gates(hl, mt, rt, cv, db)
        if not ok:
            print(f"[v24-gap-skip] {cid} ({why}): {hl}", flush=True)
            continue

        en_title_full = str(raw.get("enTitle") or "")
        if re.search(r"\b(?:withdrawn|retracted)\b", en_title_full, re.I):
            continue

        tier = d.get("tier") if d.get("tier") in ("主干实证", "前沿探索") else "前沿探索"
        en_blob = f"{en_title_full} {raw.get('enAbstract') or ''}"
        is_obs = any(k in db for k in v22.OBS_DESIGN_KEYWORDS) or bool(
            re.search(r"\b(?:cohort|case-control|cross-sectional|observational)\b", en_blob, re.I)
            and not re.search(r"\b(?:randomized|randomised|meta-analysis|systematic review of randomized)\b", en_blob, re.I)
        )
        if is_obs:
            tier = "前沿探索"
            if not any(k in db for k in v22.OBS_DESIGN_KEYWORDS):
                db = f"观察队列·{db}"[:22]

        tags = [t for t in (d.get("tags") or []) if t in v22.NEW_TAG_SET][:2]
        if not tags:
            tags = [raw.get("defaultTag") if raw.get("defaultTag") in v22.NEW_TAG_SET else "#防病筛查"]

        a_codes = [c for c in (d.get("a") or []) if c in bc.ACTION_CODE_SET][:2] or ["m_goal"]
        o_codes = [c for c in (d.get("o") or []) if c in bc.OUTCOME_CODE_SET][:2] or ["BEH"]
        pop_cat = d.get("popCategory") if d.get("popCategory") in bc.POP_CATEGORIES else "常规成人"
        pop_badge = clean_dlc_line(d.get("popBadge") or pop_cat, 12, strip_colon=True) or pop_cat

        cost_money = d.get("costMoney") if d.get("costMoney") in ("zero", "low", "moderate", "high", "none") else "low"
        act_min = d.get("activeMinutes")
        if isinstance(act_min, (int, float)):
            act_min = int(act_min)
            if act_min <= 0 or (act_min <= 5 and not v22.ABSTRACT_QUICK5M_RX.search(en_blob)):
                act_min = None
        else:
            act_min = None

        if is_obs or pop_cat == "动物/细胞":
            cost_money = "none"
            act_min = None

        is_null = bool(d.get("isNullDebunk")) and not is_obs
        if is_null and "#省钱避坑" not in tags and len(tags) < 2:
            tags.append("#省钱避坑")
        if is_null and cost_money == "zero" and act_min is not None and act_min <= 5:
            cost_money = "none"

        is_one_off = bool(d.get("isOneOff")) and not is_obs and not is_null and pop_cat != "动物/细胞"
        k_slug = re.sub(r"[^a-z0-9_]+", "_", str(d.get("k") or "v24_gap_study").lower()).strip("_")[:42] or "v24_gap_study"

        papers[cid] = {
            "id": cid,
            "pmid": r_pmid,
            "doi": r_doi,
            "doiUrl": str(raw.get("doiUrl") or ""),
            "journal": str(raw.get("journal") or "Academic Journal"),
            "citedCount": int(raw.get("citedCount") or 0),
            "isOpenAccess": bool(raw.get("isOpenAccess")),
            "enTitle": en_title_full,
            "enAuthors": str(raw.get("enAuthors") or "Authors"),
            "enAbstract": str(raw.get("enAbstract") or ""),
            "tier": tier,
            "lane": tier,
            "designBadge": db,
            "sampleBadge": db,
            "popCategory": pop_cat,
            "popBadge": pop_badge,
            "adverseReported": False,
            "a": a_codes,
            "o": o_codes,
            "k": k_slug,
            "h": "D" if is_null else "P",
            "tags": tags,
            "headline": hl,
            "methodText": mt,
            "resultText": rt,
            "caveatNote": cv,
            "funding": raw.get("funding") or {
                "status": "unreported",
                "independentStrict": False,
                "badge": "公开库未录经费披露",
                "grants": [],
                "coiSnippet": "",
            },
            "costMoney": cost_money,
            "activeMinutes": act_min,
            "isNullDebunk": is_null,
            "isOneOff": is_one_off,
        }
        if r_doi:
            seen_dois.add(r_doi)
        if r_pmid:
            seen_pmids.add(r_pmid)
        ledger[cid] = {"status": "accepted_v24_gap_neon", "title": en_title_full, "updatedAt": bc.now_iso()}
        added += 1

    em.assign_sample_groups(papers)
    bc.atomic_write_json(PAPERS_MASTER_PATH, papers)
    bc.atomic_write_json(LEDGER_PATH, ledger)
    print(f"[v24-gap-merge] orig={orig_cnt} + added={added} => MASTER PAPERS={len(papers)}", flush=True)
    return added


def compile_dlc_bundles() -> None:
    DLC_OUT_DIR.mkdir(parents=True, exist_ok=True)
    dlc_raw = json.loads(DLC_RAW_PATH.read_text(encoding="utf-8"))
    dlc_synth = json.loads(DLC_SYNTH_PATH.read_text(encoding="utf-8"))

    # Group clusters cleanly using exact same chunking logic as workflow
    from collections import defaultdict
    dlc_clusters: dict[str, list[dict[str, Any]]] = {"first_aid": [], "cn_rules": []}
    for pack_name in ("first_aid", "cn_rules"):
        by_ch: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for ent in dlc_raw[pack_name]:
            by_ch[ent["chapterTitle"]].append(ent)
        for ch_title, items in sorted(by_ch.items()):
            step = 3 if pack_name == "first_aid" else 4
            for idx in range(0, len(items), step):
                chunk = items[idx : idx + step]
                if (
                    len(chunk) == 1
                    and dlc_clusters[pack_name]
                    and dlc_clusters[pack_name][-1]["chapterTitle"] == ch_title
                    and len(dlc_clusters[pack_name][-1]["entries"]) <= 4
                ):
                    dlc_clusters[pack_name][-1]["entries"].extend(chunk)
                    continue
                ckey = f"{pack_name}__{ch_title}__{idx // step + 1}"
                dlc_clusters[pack_name].append({
                    "clusterKey": ckey,
                    "dlcPack": pack_name,
                    "chapterTitle": ch_title,
                    "defaultTag": chunk[0]["defaultTag"],
                    "entries": chunk,
                })

    for pack_name, hex_prefix, pack_label, caveat_footer in (
        (
            "first_aid",
            "FA",
            "急救与高危避险规程 DLC",
            "公开急救与避险指南客观条文摘录（CC BY 4.0 改编自《高性价比人生指南》），非个案医疗意见",
        ),
        (
            "cn_rules",
            "CD",
            "中国法律·社保·财务防线 DLC",
            f"中国大陆现行法规与过程成本摘录（{SYNC_DATE}同步 · CC BY 4.0 改编自《高性价比人生指南》），非个案法律意见",
        ),
    ):
        trees_out: list[dict[str, Any]] = []
        papers_out: dict[str, dict[str, Any]] = {}
        p2t_out: dict[str, str] = {}

        for cl in dlc_clusters[pack_name]:
            ckey = cl["clusterKey"]
            synthed = dlc_synth.get(ckey) or {}
            ent_summaries = {s["id"]: s for s in (synthed.get("entrySummaries") or []) if isinstance(s, dict) and s.get("id")}

            tree_hex = hex_prefix + hashlib.sha256(ckey.encode("utf-8")).hexdigest()[:8].upper()
            tree_id = f"TREE_{tree_hex}"

            # Map raw `DLC_FA_xxxxxxxx` / `DLC_CN_xxxxxxxx` -> pure hex `APO_FAxxxxxxxx` / `APO_CDxxxxxxxx`
            raw_to_apo: dict[str, str] = {}
            all_apo_ids: list[str] = []
            for ent in cl["entries"]:
                raw_id = ent["id"]
                apo_hex = hex_prefix + hashlib.sha1(raw_id.encode("utf-8")).hexdigest()[:8].upper()
                apo_id = f"APO_{apo_hex}"
                raw_to_apo[raw_id] = apo_id
                all_apo_ids.append(apo_id)
                p2t_out[apo_id] = tree_id

                es = ent_summaries.get(raw_id) or {}
                doc_hl = clean_dlc_line(es.get("docHeadline") or ent["rawTitle"], 42, strip_colon=True)
                if len(doc_hl) < 10:
                    doc_hl = clean_dlc_line(f"{ent['chapterTitle']}第{ent['itemNo']}条客观规程摘录", 42, strip_colon=True)
                doc_rule = clean_dlc_line(es.get("docRule") or ent["plainText"], 125, strip_colon=False)
                doc_cost = clean_dlc_line(
                    es.get("docCostBoundary") or f"成本：{ent['costText']}；收益与边界：{ent['benefitText']} {ent['noteText']}",
                    130,
                    strip_colon=False,
                )

                ch_url = f"{HTLB_REPO_URL}/blob/main/book/{ent['chapterTitle']}.md"
                primary_url = (ent.get("urls") or [ch_url])[0]
                src_block = [
                    f"【条目溯源】《高性价比人生指南》{ent['chapterTitle']} · 第 {ent['itemNo']} 条（原证据分级：{ent['grade']} 级）",
                    f"【同步基准】{SYNC_DATE}（法规、补贴标准及行政窗口可能随年度调整，办理前请以官方最新文本为准）",
                    f"【成本与收益口径】投入成本：{ent['costText'] or '见正文'} ｜ 预期收益：{ent['benefitText'] or '见正文'}",
                    f"【依据与核验来源】{ent['sourceText'] or '公开法规与权威指南汇编'}",
                ]
                if ent.get("noteText"):
                    src_block.append(f"【适用边界与例外备注】{ent['noteText']}")
                src_block.append(
                    f"【CC BY 4.0 署名与改编声明】本卡改编自开源项目「高性价比人生指南」（{HTLB_REPO_URL}），"
                    f"遵循 CC BY 4.0 国际许可协议（{CC_BY_URL}），已由 APo 改写为客观纪实陈述格式。"
                )

                papers_out[apo_id] = {
                    "id": apo_id,
                    "isDlc": True,
                    "dlcPack": pack_name,
                    "pmid": "",
                    "doi": "",
                    "doiUrl": primary_url,
                    "htlbUrl": ch_url,
                    "licenseUrl": CC_BY_URL,
                    "journal": f"高性价比人生指南 · {ent['chapterTitle']} #{ent['itemNo']}",
                    "citedCount": 0,
                    "isOpenAccess": True,
                    "enTitle": f"{ent['chapterTitle']} · 第 {ent['itemNo']} 条（{doc_hl}）",
                    "enAuthors": f"CC BY 4.0 · 改编自 eternity4719/HowToLiveBetter（同步基准 {SYNC_DATE}）",
                    "enAbstract": "\n\n".join(src_block),
                    "tier": "主干实证",
                    "lane": "主干实证",
                    "designBadge": f"{'急救指南' if pack_name == 'first_aid' else '现行规定'}·{ent['grade']}级",
                    "sampleBadge": f"{'急救指南' if pack_name == 'first_aid' else '现行规定'}·{ent['grade']}级",
                    "popCategory": "常规成人",
                    "popBadge": "中国大陆" if pack_name == "cn_rules" else "现场急救",
                    "adverseReported": False,
                    "a": ["m_goal"],
                    "o": ["BEH"],
                    "k": ckey.lower()[:42],
                    "h": "P",
                    "tags": [cl["defaultTag"]],
                    "headline": doc_hl,
                    "methodText": doc_rule,
                    "resultText": doc_cost,
                    "caveatNote": caveat_footer,
                    "funding": {
                        "status": "dlc_cc_by_4",
                        "independentStrict": False,
                        "badge": f"同步基准：{SYNC_DATE} · CC BY 4.0",
                        "grants": [],
                        "coiSnippet": "",
                    },
                    "costMoney": "zero" if ent["zeroCost"] else "low",
                    "activeMinutes": 5 if ent["quick5m"] else None,
                    "isNullDebunk": "06-反面清单" in ent["chapterTitle"],
                    "isOneOff": bool(ent["oneOff"]),
                    "sampleGroupId": f"SG_{apo_id}",
                }

            title = clean_dlc_line(synthed.get("title") or cl["entries"][0]["rawTitle"], 38, strip_colon=True)
            cost_lbl = clean_dlc_line(
                synthed.get("costLabel") or ("现场标准规程 · 黄金窗口" if pack_name == "first_aid" else f"现行法规条文 · {SYNC_DATE}基准"),
                20,
                strip_colon=True,
            )
            root_sum = clean_dlc_line(
                synthed.get("rootSummary") or "；".join(papers_out[aid]["methodText"] for aid in all_apo_ids)[:150],
                155,
                strip_colon=False,
            )
            tags = [t for t in (synthed.get("tags") or []) if t in v22.NEW_TAG_SET][:2]
            if not tags:
                tags = [cl["defaultTag"]]

            norm_branches: list[dict[str, Any]] = []
            covered_apos: set[str] = set()
            for idx_b, rb in enumerate((synthed.get("branches") or [])[:6], 1):
                mapped_ids = [raw_to_apo[rid] for rid in (rb.get("entryIds") or []) if rid in raw_to_apo]
                if not mapped_ids:
                    mapped_ids = [all_apo_ids[min(idx_b - 1, len(all_apo_ids) - 1)]]
                covered_apos.update(mapped_ids)
                b_lbl = clean_dlc_line(rb.get("label") or papers_out[mapped_ids[0]]["headline"], 26, strip_colon=True)
                b_det = clean_dlc_line(rb.get("detail") or papers_out[mapped_ids[0]]["methodText"], 125, strip_colon=False)
                ax = rb.get("axis") if rb.get("axis") in st.ALLOWED_AXES else "design"
                ax_tag = clean_dlc_line(rb.get("axisTag") or "规程要点", 6, strip_colon=True) or "规程要点"
                backed_ps = [papers_out[aid] for aid in mapped_ids]
                b_meta = {
                    "zeroCost": all(p["costMoney"] == "zero" for p in backed_ps),
                    "quick5m": all(p["activeMinutes"] == 5 for p in backed_ps),
                    "oneOff": all(bool(p["isOneOff"]) for p in backed_ps),
                    "nullDebunk": any(bool(p["isNullDebunk"]) for p in backed_ps),
                    "strictIndep": False,
                    "costMoney": backed_ps[0]["costMoney"],
                    "activeMinutes": backed_ps[0]["activeMinutes"],
                }
                norm_branches.append({
                    "branchId": f"{tree_id}_B{idx_b}",
                    "axis": ax,
                    "axisTag": ax_tag,
                    "branchTier": "主干级",
                    "commercialDisclosed": False,
                    "designBadge": backed_ps[0]["designBadge"],
                    "label": b_lbl,
                    "detail": b_det,
                    "paperIds": mapped_ids,
                    "actionMeta": b_meta,
                })

            # Guarantee 100% lossless entry coverage across branches
            for miss_aid in all_apo_ids:
                if miss_aid not in covered_apos:
                    mp = papers_out[miss_aid]
                    norm_branches.append({
                        "branchId": f"{tree_id}_B{len(norm_branches)+1}",
                        "axis": "setting",
                        "axisTag": "补充条款",
                        "branchTier": "主干级",
                        "commercialDisclosed": False,
                        "designBadge": mp["designBadge"],
                        "label": clean_dlc_line(mp["headline"], 26, strip_colon=True),
                        "detail": clean_dlc_line(f"{mp['methodText']}；{mp['resultText']}", 125, strip_colon=False),
                        "paperIds": [miss_aid],
                        "actionMeta": {
                            "zeroCost": mp["costMoney"] == "zero",
                            "quick5m": mp["activeMinutes"] == 5,
                            "oneOff": bool(mp["isOneOff"]),
                            "nullDebunk": bool(mp["isNullDebunk"]),
                            "strictIndep": False,
                            "costMoney": mp["costMoney"],
                            "activeMinutes": mp["activeMinutes"],
                        },
                    })

            all_ps = [papers_out[aid] for aid in all_apo_ids]
            root_meta = {
                "zeroCost": all(p["costMoney"] == "zero" for p in all_ps),
                "quick5m": all(p["activeMinutes"] == 5 for p in all_ps),
                "oneOff": all(bool(p["isOneOff"]) for p in all_ps),
                "nullDebunk": all(bool(p["isNullDebunk"]) for p in all_ps),
                "strictIndep": False,
                "costMoney": all_ps[0]["costMoney"],
                "activeMinutes": all_ps[0]["activeMinutes"],
            }

            trees_out.append({
                "schemaVersion": 1,
                "id": tree_id,
                "treeId": tree_id,
                "isDlc": True,
                "dlcPack": pack_name,
                "revision": 1,
                "lane": "主干实证",
                "tier": "主干实证",
                "questionKey": ckey.lower(),
                "headline": title,
                "costLabel": cost_lbl,
                "exploreSummary": None,
                "root": {
                    "statement": root_sum,
                    "scope": f"{'急救与避险规程' if pack_name == 'first_aid' else '中国大陆现行规定'} · 聚合{len(all_apo_ids)}条",
                    "basisPaperIds": all_apo_ids,
                    "actionMeta": root_meta,
                },
                "branches": norm_branches,
                "primaryPaperId": all_apo_ids[0],
                "allPaperIds": all_apo_ids,
                "paperCount": len(all_apo_ids),
                "sampleGroupCount": len(all_apo_ids),
                "strictIndepRoot": False,
                "tags": tags,
                "popCategory": "常规成人",
                "popCategories": ["常规成人"],
                "designBadge": f"{'急救规程' if pack_name == 'first_aid' else '现行规定'}·{len(all_apo_ids)}条",
                "citedCount": 0,
                "a": ["m_goal"],
                "o": ["BEH"],
                "foils": [],
                "similarIds": [],
                "conflicts": [],
            })

        dlc_bundle = {
            "schemaVersion": 24,
            "dlcId": pack_name,
            "dlcLabel": pack_label,
            "syncBaseline": SYNC_DATE,
            "attribution": {
                "sourceTitle": "高性价比人生指南 (HowToLiveBetter)",
                "sourceRepo": HTLB_REPO_URL,
                "license": "CC BY 4.0",
                "licenseUrl": CC_BY_URL,
                "adaptationNote": f"由 APo 重铸为客观纪实命题树格式，法规与补贴口径同步基准为 {SYNC_DATE}，非个案法律或医疗建议。",
            },
            "generatedAt": bc.now_iso(),
            "allowedTags": list(em.NEW_ALLOWED_TAGS),
            "trees": trees_out,
            "papers": papers_out,
            "paperToTreeMap": p2t_out,
        }
        out_file = DLC_OUT_DIR / f"dlc_{pack_name}.json"
        out_file.write_text(json.dumps(dlc_bundle, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(
            f"[dlc-build] Wrote {out_file.name} ({out_file.stat().st_size / 1024:.1f} KB) => "
            f"{len(trees_out)} DLC trees covering {len(papers_out)}/{len(dlc_raw[pack_name])} entries | "
            f"tags={dict(Counter(t for tr in trees_out for t in tr['tags']))}",
            flush=True,
        )


def main() -> int:
    merge_v24_gap_papers()
    compile_dlc_bundles()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
