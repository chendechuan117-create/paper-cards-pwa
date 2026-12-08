#!/usr/bin/env python3
"""v22 Deterministic Pool Merger & Sanitizer (100% Gemini 4 Neon outputs, 0 DeepSeek calls):
1. Applies Gemini 4 Neon audit results (`neon_audit_results.json`) onto existing unpinned papers:
   - Archives the 4 verified non-empirical / rat-only papers into `data/processed_ledger.json`;
   - Applies 665 plain-Chinese rewrites & enriched 4-ledger tags after strict regex & abstract-consistency checks.
2. Merges newly distilled 4-ledger papers (`v22_neon_distilled_new.json` + `v22_new_raw_candidates.json`):
   - Enforces `FORBIDDEN_OPINION_RX`, `FORBIDDEN_ACADEMIC_JARGON_RX`, zero `?`/`？`, zero `:`/`：` in headlines;
   - Enforces verbatim English-abstract duration check for `activeMinutes <= 5` (`quick5m`);
   - Enforces observational/cohort `costMoney = "none"`, `activeMinutes = None`;
   - Assigns `sampleGroupId` and writes updated `data/raw_cache/v21_papers_master.json`.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "scripts"))
import build_cards as bc  # noqa: E402
import enrich_and_mine_v21 as em  # noqa: E402

SCRATCH_DIR = Path("/home/chendechusn/.gemini/antigravity-cli/brain/55be3353-717a-4e4b-b959-48229bde1c39/scratch")
PAPERS_MASTER_PATH = ROOT_DIR / "data" / "raw_cache" / "v21_papers_master.json"
LEDGER_PATH = ROOT_DIR / "data" / "processed_ledger.json"

AUDIT_RES_PATH = SCRATCH_DIR / "neon_audit_results.json"
NEW_RAW_PATH = SCRATCH_DIR / "v22_new_raw_candidates.json"
NEW_DISTILLED_PATH = SCRATCH_DIR / "v22_neon_distilled_new.json"

NEW_TAG_SET = set(em.NEW_ALLOWED_TAGS)

ABSTRACT_QUICK5M_RX = re.compile(
    r"\b(?:(?:1|2|3|4|5|one|two|three|four|five)\s*[-‑–]?\s*(?:min|mins|minute|minutes)|"
    r"(?:10|15|20|30|45|60|90|120|180|240|300)\s*[-‑–]?\s*(?:s|sec|secs|second|seconds))\b",
    flags=re.I,
)

OBS_DESIGN_KEYWORDS = ("观察", "队列", "横断面", "病例对照", "仅相关", "事后相关")


def clean_card_text(text: str, strip_colon: bool = False) -> str:
    s = str(text or "").strip()
    s = (
        s.replace("效应量", "幅度")
        .replace("标准差单位", "个单位")
        .replace("置信区间", "波动范围")
        .replace("显著性", "明显程度")
        .replace("随机效应模型", "综合汇总")
        .replace("固定效应模型", "综合汇总")
        .replace("森林图", "汇总图")
        .replace("漏斗图", "分布图")
        .replace("±", "约")
        .replace("?", "，")
        .replace("？", "，")
    )
    s = re.sub(r"\b(?:PubMed|EMBASE|Cochrane|Web of Science|MEDLINE|CINAHL|Scopus)\b", "文献库", s, flags=re.I)
    s = re.sub(r"\b95%\s*(?:CI|PI)\b[^，。；)]*", "", s, flags=re.I)
    s = re.sub(r"[（(]?\b[pP]\s*[<=>]\s*0\.\d+[)）]?", "", s)
    s = re.sub(r"\b(?:SMD|WMD|OR|RR|HR)\s*[=:<>]\s*-?\d+(?:\.\d+)?", "", s, flags=re.I)
    s = re.sub(r"\b[dg]\s*=\s*-?\d+\.\d+", "", s)
    s = s.replace("HOMA-IR", "胰岛素抵抗指标").replace("R²", "解释度")
    if strip_colon:
        s = s.replace(":", "，").replace("：", "，")
    s = re.sub(r"[，、]{2,}", "，", s)
    s = re.sub(r"\(\s*\)|（\s*）", "", s)
    s = re.sub(r"\s+", " ", s).strip(" ，、；。")
    return s


def passes_text_gates(headline: str, method_t: str, result_t: str, caveat_t: str, design_badge: str) -> tuple[bool, str]:
    if not (12 <= len(headline) <= 44):
        return False, f"headline_len={len(headline)}"
    if not (16 <= len(method_t) <= 115):
        return False, f"method_len={len(method_t)}"
    if not (18 <= len(result_t) <= 135):
        return False, f"result_len={len(result_t)}"
    if ":" in headline or "：" in headline:
        return False, "colon_in_headline"
    is_multi_review = ("荟萃" in design_badge or "系统评价" in design_badge) and "·1篇" not in design_badge
    for field_name, txt in (("headline", headline), ("method", method_t), ("result", result_t), ("caveat", caveat_t)):
        if not txt:
            continue
        m1 = bc.FORBIDDEN_OPINION_RX.search(txt)
        if m1:
            return False, f"opinion:{field_name}:{m1.group(0)}"
        m2 = bc.FORBIDDEN_ACADEMIC_JARGON_RX.search(txt)
        if m2:
            return False, f"jargon:{field_name}:{m2.group(0)}"
        if "?" in txt or "？" in txt:
            return False, f"qmark:{field_name}"
        if is_multi_review and field_name != "caveat" and ("同一批" in txt or "同批" in txt):
            return False, f"tongyipi_on_review:{field_name}"
    return True, "ok"


def main() -> int:
    papers: dict[str, dict[str, Any]] = json.loads(PAPERS_MASTER_PATH.read_text(encoding="utf-8"))
    ledger: dict[str, Any] = json.loads(LEDGER_PATH.read_text(encoding="utf-8")) if LEDGER_PATH.is_file() else {}
    orig_count = len(papers)

    # 1. Apply Neon Audit over existing unpinned cards
    audit_batches = json.loads(AUDIT_RES_PATH.read_text(encoding="utf-8"))
    pruned_cnt = 0
    rewritten_cnt = 0
    rewrite_fallback_cnt = 0
    rewritten_pids: set[str] = set()

    for dec_list in audit_batches.values():
        for dec in dec_list:
            pid = dec.get("id")
            if not pid or pid not in papers:
                continue
            act = dec.get("action", "keep")
            p = papers[pid]
            if act == "prune":
                ledger[pid] = {
                    "status": "neon_pruned_low_roi",
                    "title": p.get("enTitle", ""),
                    "reason": dec.get("reason", "non-empirical or pure animal model"),
                    "updatedAt": bc.now_iso(),
                }
                del papers[pid]
                pruned_cnt += 1
                continue
            if act == "rewrite":
                new_tags = [t for t in (dec.get("tags") or []) if t in NEW_TAG_SET][:2]
                if new_tags:
                    p["tags"] = new_tags
                hl = clean_card_text(dec.get("headline") or p.get("headline", ""), strip_colon=True)
                mt = clean_card_text(dec.get("methodText") or p.get("methodText", ""), strip_colon=False)
                rt = clean_card_text(dec.get("resultText") or p.get("resultText", ""), strip_colon=False)
                cv = clean_card_text(p.get("caveatNote", ""), strip_colon=False)
                ok, _why = passes_text_gates(hl, mt, rt, cv, str(p.get("designBadge") or ""))
                if ok:
                    p["headline"] = hl
                    p["methodText"] = mt
                    p["resultText"] = rt
                    rewritten_cnt += 1
                    rewritten_pids.add(pid)
                else:
                    rewrite_fallback_cnt += 1

    # 2. Merge newly distilled 4-ledger papers
    raw_cands = {c["id"]: c for c in json.loads(NEW_RAW_PATH.read_text(encoding="utf-8"))}
    distilled_map = json.loads(NEW_DISTILLED_PATH.read_text(encoding="utf-8"))

    added_cnt = 0
    rejected_by_neon = 0
    rejected_by_gate = 0

    for cid, d in distilled_map.items():
        raw = raw_cands.get(cid)
        if not raw:
            continue
        if not d.get("accept"):
            rejected_by_neon += 1
            ledger[cid] = {
                "status": "neon_rejected_scope",
                "title": raw.get("enTitle", ""),
                "reason": d.get("rejectReason", "off-scope"),
                "updatedAt": bc.now_iso(),
            }
            continue

        hl = clean_card_text(d.get("headline") or "", strip_colon=True)
        mt = clean_card_text(d.get("methodText") or "", strip_colon=False)
        rt = clean_card_text(d.get("resultText") or "", strip_colon=False)
        cv = clean_card_text(d.get("caveatNote") or "学术文献客观参数摘录，非医疗或行动建议", strip_colon=False)
        db = clean_card_text(d.get("designBadge") or "随机对照", strip_colon=True)[:22]
        ok, why = passes_text_gates(hl, mt, rt, cv, db)
        if not ok:
            rejected_by_gate += 1
            print(f"[gate-skip] {cid} ({why}): {hl}", flush=True)
            continue

        tier = d.get("tier") if d.get("tier") in ("主干实证", "前沿探索") else "前沿探索"
        # Enforce observational/cohort -> 前沿探索 & non-executable cost/duration
        is_obs = any(k in db for k in OBS_DESIGN_KEYWORDS)
        if is_obs:
            tier = "前沿探索"

        # Withdrawn/retracted title check
        en_title_Full = str(raw.get("enTitle") or "")
        if re.search(r"\b(?:withdrawn|retracted)\b", en_title_Full, re.I):
            rejected_by_gate += 1
            continue

        tags = [t for t in (d.get("tags") or []) if t in NEW_TAG_SET][:2]
        if not tags:
            tags = [raw.get("defaultTag") if raw.get("defaultTag") in NEW_TAG_SET else "#省钱避坑"]

        a_codes = [c for c in (d.get("a") or []) if c in bc.ACTION_CODE_SET][:2] or ["m_goal"]
        o_codes = [c for c in (d.get("o") or []) if c in bc.OUTCOME_CODE_SET][:2] or ["BEH"]
        pop_cat = d.get("popCategory") if d.get("popCategory") in bc.POP_CATEGORIES else "常规成人"
        pop_badge = clean_card_text(d.get("popBadge") or pop_cat, strip_colon=True)[:12] or pop_cat

        cost_money = d.get("costMoney") if d.get("costMoney") in ("zero", "low", "moderate", "high", "none") else "low"
        act_min = d.get("activeMinutes")
        if isinstance(act_min, (int, float)):
            act_min = int(act_min)
            if act_min <= 0:
                act_min = None
            elif act_min <= 5:
                # Strict verbatim English abstract verification for quick5m!
                en_blob = f"{en_title_Full} {raw.get('enAbstract') or ''}"
                if not ABSTRACT_QUICK5M_RX.search(en_blob):
                    act_min = None
        else:
            act_min = None

        if is_obs or pop_cat == "动物/细胞":
            cost_money = "none"
            act_min = None

        is_null = bool(d.get("isNullDebunk")) and not is_obs
        if is_null and "#省钱避坑" not in tags and len(tags) < 2:
            tags.append("#省钱避坑")

        k_slug = re.sub(r"[^a-z0-9_]+", "_", str(d.get("k") or "daily_evidence_trial").lower()).strip("_")[:42] or "daily_evidence_trial"

        paper_rec = {
            "id": cid,
            "pmid": str(raw.get("pmid") or ""),
            "doi": str(raw.get("doi") or ""),
            "doiUrl": str(raw.get("doiUrl") or ""),
            "journal": str(raw.get("journal") or "Academic Journal"),
            "citedCount": int(raw.get("citedCount") or 0),
            "isOpenAccess": bool(raw.get("isOpenAccess")),
            "enTitle": en_title_Full,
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
        }
        papers[cid] = paper_rec
        ledger[cid] = {
            "status": "accepted_v22_neon",
            "title": en_title_Full,
            "updatedAt": bc.now_iso(),
        }
        added_cnt += 1

    em.assign_sample_groups(papers)
    bc.atomic_write_json(PAPERS_MASTER_PATH, papers)
    bc.atomic_write_json(LEDGER_PATH, ledger)

    # Propagate Neon-polished headline/summary/tags onto cached 1-paper unpinned trees while keeping questionKey (TREE_xxx ID) stable!
    synth_cache_p = ROOT_DIR / "data" / "raw_cache" / "v21_tree_synth_cache.json"
    if synth_cache_p.is_file() and rewritten_pids:
        synth_cache = json.loads(synth_cache_p.read_text(encoding="utf-8"))
        synced_solo_trees = 0
        for _ck, ent in synth_cache.items():
            trees_list = ent.get("trees") or []
            if len(trees_list) != 1:
                continue
            rt_obj = trees_list[0]
            ref_pids = set(rt_obj.get("basisPaperIds") or []) | {
                x for br in (rt_obj.get("branches") or []) for x in (br.get("paperIds") or [])
            }
            if len(ref_pids) == 1:
                only_pid = next(iter(ref_pids))
                if only_pid in rewritten_pids and only_pid in papers:
                    p_up = papers[only_pid]
                    rt_obj["title"] = p_up["headline"]
                    rt_obj["rootSummary"] = f"{p_up['methodText']}；{p_up['resultText']}"
                    rt_obj["tags"] = list(p_up["tags"])
                    synced_solo_trees += 1
        bc.atomic_write_json(synth_cache_p, synth_cache)
        print(f"[v22-merge] Synced Neon-polished face text onto {synced_solo_trees} cached single-paper trees")

    tag_dist = Counter(t for p in papers.values() for t in (p.get("tags") or []))
    print(
        f"[v22-merge] Done! orig={orig_count} - pruned={pruned_cnt} (rewritten={rewritten_cnt}, fallback={rewrite_fallback_cnt}) "
        f"+ added={added_cnt} (neon_rej={rejected_by_neon}, gate_skip={rejected_by_gate}) => FINAL PAPERS={len(papers)}"
    )
    print(f"[v22-merge] Paper tag distribution: {dict(sorted(tag_dist.items(), key=lambda x: x[1]))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
