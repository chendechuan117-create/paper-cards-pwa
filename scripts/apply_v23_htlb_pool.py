#!/usr/bin/env python3
"""v23 Deterministic Pool Merger for《高性价比人生指南》(HowToLiveBetter) Harvest:
1. Merges `v23_neon_distilled_htlb.json` + `v23_htlb_raw_candidates.json` into `data/raw_cache/v21_papers_master.json`;
2. Enforces `FORBIDDEN_OPINION_RX`, `FORBIDDEN_ACADEMIC_JARGON_RX`, zero `?`/`？`, zero `:`/`：` in headlines;
3. Enforces verbatim English-abstract duration check for `activeMinutes <= 5` (`quick5m`);
4. Enforces observational/cohort `tier="前沿探索"`, `costMoney="none"`, `activeMinutes=None`, `isOneOff=False`;
5. Backfills deterministic `isOneOff` onto existing 1,111 papers as well so the entire pool supports `⚡ 免毅力/一次性`!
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
import apply_v22_neon_pool as v22  # noqa: E402
import build_cards as bc  # noqa: E402
import enrich_and_mine_v21 as em  # noqa: E402
import synthesize_v21_trees as st  # noqa: E402

SCRATCH_DIR = Path("/home/chendechusn/.gemini/antigravity-cli/brain/55be3353-717a-4e4b-b959-48229bde1c39/scratch")
PAPERS_MASTER_PATH = ROOT_DIR / "data" / "raw_cache" / "v21_papers_master.json"
LEDGER_PATH = ROOT_DIR / "data" / "processed_ledger.json"

RAW_V23_PATH = SCRATCH_DIR / "v23_htlb_raw_candidates.json"
DISTILLED_V23_PATH = SCRATCH_DIR / "v23_neon_distilled_htlb.json"


def extra_clean_text(text: str, strip_colon: bool = False) -> str:
    s = v22.clean_card_text(text, strip_colon=strip_colon)
    # Strip any residual imperative words that might echo HTLB entry titles
    s = (
        s.replace("不要为了", "为")
        .replace("不要指望", "")
        .replace("不要", "不")
        .replace("别做", "不做")
        .replace("别用", "不用")
        .replace("建议你", "")
        .replace("你应该", "")
        .replace("值得尝试", "")
        .replace("强烈推荐", "")
        .replace("首选方案", "对照优效方案")
    )
    s = re.sub(r"\s+", " ", s).strip(" ，、；。")
    return s


def main() -> int:
    papers: dict[str, dict[str, Any]] = json.loads(PAPERS_MASTER_PATH.read_text(encoding="utf-8"))
    ledger: dict[str, Any] = json.loads(LEDGER_PATH.read_text(encoding="utf-8")) if LEDGER_PATH.is_file() else {}
    orig_count = len(papers)

    # Backfill deterministic isOneOff onto existing papers that don't have it yet
    for p in papers.values():
        if "isOneOff" not in p:
            p["isOneOff"] = st.is_paper_one_off(p)

    raw_cands = {c["id"]: c for c in json.loads(RAW_V23_PATH.read_text(encoding="utf-8"))}
    distilled_map = json.loads(DISTILLED_V23_PATH.read_text(encoding="utf-8"))

    added_cnt = 0
    rejected_by_neon = 0
    rejected_by_gate = 0

    seen_dois = {str(p.get("doi") or "").strip().lower() for p in papers.values() if p.get("doi")}
    seen_pmids = {str(p.get("pmid") or "").strip() for p in papers.values() if p.get("pmid")}

    for cid, d in distilled_map.items():
        raw = raw_cands.get(cid)
        if not raw:
            continue
        if cid in papers:
            continue
        r_doi = str(raw.get("doi") or "").strip().lower()
        r_pmid = str(raw.get("pmid") or "").strip()
        if (r_doi and r_doi in seen_dois) or (r_pmid and r_pmid in seen_pmids):
            continue

        if not d.get("accept"):
            rejected_by_neon += 1
            ledger[cid] = {
                "status": "neon_v23_rejected_scope",
                "title": raw.get("enTitle", ""),
                "reason": d.get("rejectReason", "off-scope"),
                "updatedAt": bc.now_iso(),
            }
            continue

        hl = extra_clean_text(d.get("headline") or "", strip_colon=True)
        mt = extra_clean_text(d.get("methodText") or "", strip_colon=False)
        rt = extra_clean_text(d.get("resultText") or "", strip_colon=False)
        cv = extra_clean_text(d.get("caveatNote") or "学术文献客观参数摘录，非医疗或行动建议", strip_colon=False)
        db = extra_clean_text(d.get("designBadge") or "实证研究", strip_colon=True)[:22]
        if len(hl) > 44:
            hl = st.sanitize_cn_line(hl, 44)
        if len(mt) > 115:
            mt = st.sanitize_cn_line(mt, 115)
        if len(rt) > 135:
            rt = st.sanitize_cn_line(rt, 135)

        ok, why = v22.passes_text_gates(hl, mt, rt, cv, db)
        if not ok:
            rejected_by_gate += 1
            print(f"[v23-gate-skip] {cid} ({why}): {hl}", flush=True)
            continue

        en_title_full = str(raw.get("enTitle") or "")
        if re.search(r"\b(?:withdrawn|retracted)\b", en_title_full, re.I):
            rejected_by_gate += 1
            continue

        tier = d.get("tier") if d.get("tier") in ("主干实证", "前沿探索") else "前沿探索"
        is_obs = any(k in db for k in v22.OBS_DESIGN_KEYWORDS) or bool(
            re.search(r"\b(?:cohort|case-control|cross-sectional|observational)\b", f"{en_title_full} {raw.get('enAbstract') or ''}", re.I)
            and not re.search(r"\b(?:randomized|randomised|meta-analysis|systematic review of randomized)\b", f"{en_title_full} {raw.get('enAbstract') or ''}", re.I)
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
        pop_badge = extra_clean_text(d.get("popBadge") or pop_cat, strip_colon=True)[:12] or pop_cat

        cost_money = d.get("costMoney") if d.get("costMoney") in ("zero", "low", "moderate", "high", "none") else "low"
        act_min = d.get("activeMinutes")
        if isinstance(act_min, (int, float)):
            act_min = int(act_min)
            if act_min <= 0:
                act_min = None
            elif act_min <= 5:
                en_blob = f"{en_title_full} {raw.get('enAbstract') or ''}"
                if not v22.ABSTRACT_QUICK5M_RX.search(en_blob):
                    act_min = None
        else:
            act_min = None

        if is_obs or pop_cat == "动物/细胞":
            cost_money = "none"
            act_min = None

        is_null = bool(d.get("isNullDebunk")) and not is_obs
        if is_null and "#省钱避坑" not in tags and len(tags) < 2:
            tags.append("#省钱避坑")

        # Strict guard: never allow all 4 legacy ROI flags simultaneously on a debunk trial
        if is_null and cost_money == "zero" and act_min is not None and act_min <= 5:
            cost_money = "none"

        is_one_off = bool(d.get("isOneOff")) and not is_obs and not is_null and pop_cat != "动物/细胞"
        if is_one_off and st.PAPER_DAILY_WILLPOWER_RX.search(f"{hl} {mt}") and not st.PAPER_ONEOFF_POSITIVE_RX.search(f"{hl} {mt}"):
            is_one_off = False

        k_slug = re.sub(r"[^a-z0-9_]+", "_", str(d.get("k") or "htlb_evidence_study").lower()).strip("_")[:42] or "htlb_evidence_study"

        paper_rec = {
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
        papers[cid] = paper_rec
        if r_doi:
            seen_dois.add(r_doi)
        if r_pmid:
            seen_pmids.add(r_pmid)
        ledger[cid] = {
            "status": "accepted_v23_htlb_neon",
            "title": en_title_full,
            "updatedAt": bc.now_iso(),
        }
        added_cnt += 1

    em.assign_sample_groups(papers)
    bc.atomic_write_json(PAPERS_MASTER_PATH, papers)
    bc.atomic_write_json(LEDGER_PATH, ledger)

    tag_dist = Counter(t for p in papers.values() for t in (p.get("tags") or []))
    oneoff_cnt = sum(1 for p in papers.values() if p.get("isOneOff"))
    debunk_cnt = sum(1 for p in papers.values() if p.get("isNullDebunk"))
    print(
        f"[v23-merge] orig={orig_count} + added={added_cnt} (neon_rej={rejected_by_neon}, gate_skip={rejected_by_gate}) "
        f"=> FINAL PAPERS={len(papers)} | oneOff_papers={oneoff_cnt}, debunk_papers={debunk_cnt}"
    )
    print(f"[v23-merge] Paper tag distribution: {dict(sorted(tag_dist.items(), key=lambda x: x[1]))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
