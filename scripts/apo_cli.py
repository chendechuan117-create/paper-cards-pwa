#!/usr/bin/env python3
"""APo External AI / Agent CLI (`apo_cli.py`) — Zero-Backend Structured Evidence Interface.

Designed for AI Agents (e.g., Antigravity AGY, Claude Code, Codex, local scripts) and power users
to query, filter, inspect original English abstracts, audit funding/COI, package IME-safe exports,
and emit PWA-compatible schedule/note receipts without loading the entire multi-megabyte pack into context.

Subcommands:
  stats        Show distribution across the 8 "人生四本账" tags, lanes, ROI flags, and funding status.
  query        Multi-axis token-compact search (tags, lane, single-node ROI intersection, keywords, funding).
  debunk       Shortcut to retrieve large-sample null/no-net-benefit consumer & health myth-busting trials.
  show         Inspect full untruncated Evidence Tree(s) or single Paper(s), optionally with original abstracts.
  export       Compile AI packet for given TREE_/APO_ IDs (auto-packages .md or multi-volume .zip > 4,500 chars).
  make-receipt Validate and emit a PWA-importable AI receipt JSON (`{"notes":[...],"gaps":[...]}`).
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
import urllib.request
import zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_PACK_PATH = ROOT_DIR / "public" / "trees_pack.json"
REMOTE_PACK_URL = "https://chendechuan117-create.github.io/paper-cards-pwa/trees_pack.json"
DLC_PACK_FILES = {
    "first_aid": "dlc/dlc_first_aid.json",
    "cn_rules": "dlc/dlc_cn_rules.json",
}
REMOTE_BASE_URL = "https://chendechuan117-create.github.io/paper-cards-pwa/"
PWA_BASE_URL = "https://chendechuan117-create.github.io/paper-cards-pwa/"

IME_CLIPBOARD_CAP = 5000
IME_SAFETY_MARGIN = 500
IME_PASTE_SAFE_LIMIT = IME_CLIPBOARD_CAP - IME_SAFETY_MARGIN  # 4500 chars
SINGLE_MD_BUNDLE_LIMIT = 120000
ZIP_VOLUME_CHAR_CAP = 75000

ALLOWED_TAGS = [
    "#防病筛查",
    "#睡眠精力",
    "#专注记忆",
    "#运动体能",
    "#饮食代谢",
    "#省钱避坑",
    "#居家安全",
    "#感官护眼",
]


def to_apo_id(raw_id: str) -> str:
    s = str(raw_id or "").strip().lstrip("#")
    if s.startswith("PUB_"):
        return "APO_" + s[4:]
    return s


def _fetch_remote_json(url: str) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "apo-cli/1.2", "Accept-Encoding": "gzip"},
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        raw = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip" or raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        return json.loads(raw.decode("utf-8"))


def load_bundle(pack_path: Path | None = None, use_remote: bool = False, dlc_mode: str = "none") -> dict[str, Any]:
    if not use_remote:
        target = pack_path or DEFAULT_PACK_PATH
        if target.is_file():
            base = json.loads(target.read_text(encoding="utf-8"))
        else:
            base = _fetch_remote_json(REMOTE_PACK_URL)
    else:
        base = _fetch_remote_json(REMOTE_PACK_URL)

    mode = (dlc_mode or "none").strip().lower()
    if mode in ("none", ""):
        return base

    want_dlcs = list(DLC_PACK_FILES.keys()) if mode == "all" else [k.strip() for k in mode.split(",") if k.strip() in DLC_PACK_FILES]
    if not want_dlcs:
        return base

    merged_trees = list(base.get("trees") or [])
    merged_papers = dict(base.get("papers") or {})
    merged_p2t = dict(base.get("paperToTreeMap") or {})
    for dk in want_dlcs:
        rel = DLC_PACK_FILES[dk]
        d_obj = None
        if not use_remote:
            lp = (pack_path.parent if pack_path else (ROOT_DIR / "public")) / rel
            if lp.is_file():
                d_obj = json.loads(lp.read_text(encoding="utf-8"))
        if d_obj is None:
            d_obj = _fetch_remote_json(REMOTE_BASE_URL + rel)
        merged_trees.extend(d_obj.get("trees") or [])
        merged_papers.update(d_obj.get("papers") or {})
        merged_p2t.update(d_obj.get("paperToTreeMap") or {})

    out = dict(base)
    out["trees"] = merged_trees
    out["papers"] = merged_papers
    out["paperToTreeMap"] = merged_p2t
    out["mountedDlcs"] = want_dlcs
    return out


def node_matches_roi_set(action_meta: dict[str, Any] | None, roi_set: set[str], tree: dict[str, Any]) -> bool:
    if not roi_set:
        return True
    if "strictIndep" in roi_set and not tree.get("strictIndepRoot"):
        return False
    if not action_meta:
        return False
    if "zeroCost" in roi_set and not action_meta.get("zeroCost"):
        return False
    if "quick5m" in roi_set and not action_meta.get("quick5m"):
        return False
    if "oneOff" in roi_set and not action_meta.get("oneOff"):
        return False
    if "nullDebunk" in roi_set and not action_meta.get("nullDebunk"):
        return False
    if "strictIndep" in roi_set and not action_meta.get("strictIndep"):
        return False
    return True


def tree_matches_roi_set(tree: dict[str, Any], roi_set: set[str]) -> tuple[bool, int | None]:
    if not roi_set:
        return True, None
    if "strictIndep" in roi_set and not tree.get("strictIndepRoot"):
        return False, None
    if roi_set == {"strictIndep"}:
        return True, -1
    root = tree.get("root")
    if root and node_matches_roi_set(root.get("actionMeta"), roi_set, tree):
        return True, -1
    for idx, br in enumerate(tree.get("branches") or []):
        if node_matches_roi_set(br.get("actionMeta"), roi_set, tree):
            return True, idx
    return False, None


def cmd_stats(args: argparse.Namespace) -> int:
    bundle = load_bundle(args.pack, args.remote, getattr(args, "dlc", "none"))
    trees = bundle.get("trees") or []
    papers = bundle.get("papers") or {}
    lane_cnt = Counter(t.get("lane") or t.get("tier") or "主干实证" for t in trees)
    tag_cnt = Counter(tag for t in trees for tag in (t.get("tags") or []))
    roi_cnt = {
        roi: sum(1 for t in trees if tree_matches_roi_set(t, {roi})[0])
        for roi in ("zeroCost", "quick5m", "oneOff", "nullDebunk", "strictIndep")
    }
    roi_cnt["zeroCost+quick5m"] = sum(1 for t in trees if tree_matches_roi_set(t, {"zeroCost", "quick5m"})[0])
    roi_cnt["zeroCost+oneOff"] = sum(1 for t in trees if tree_matches_roi_set(t, {"zeroCost", "oneOff"})[0])
    fund_cnt = Counter((p.get("funding") or {}).get("status") or "unknown" for p in papers.values())
    payload = {
        "bundleVersion": bundle.get("version") or f"schema-v{bundle.get('schemaVersion', 22)}",
        "treeCount": len(trees),
        "paperCount": len(papers),
        "lanes": dict(lane_cnt),
        "tags": {t: tag_cnt.get(t, 0) for t in ALLOWED_TAGS},
        "roiHits": roi_cnt,
        "paperFunding": dict(fund_cnt),
        "imePasteSafeLimit": IME_PASTE_SAFE_LIMIT,
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"APo Evidence Pack ({payload['bundleVersion']}) — {len(trees)} 棵命题证据树 / {len(papers)} 篇同行评审论文")
        print(f"分栏: {dict(lane_cnt)}")
        print("人生四本账 8 标签分布:")
        for t in ALLOWED_TAGS:
            print(f"  {t}: {tag_cnt.get(t, 0)} 棵树")
        print(f"高性价比硬筛命中: {roi_cnt}")
        print(f"论文经费披露分布: {dict(fund_cnt)}")
    return 0


def cmd_query(args: argparse.Namespace, force_debunk: bool = False) -> int:
    bundle = load_bundle(args.pack, args.remote, getattr(args, "dlc", "none"))
    trees = bundle.get("trees") or []
    papers = bundle.get("papers") or {}

    raw_tags = [t.strip() for t in (args.tags or "").split(",") if t.strip()]
    norm_tags = {t if t.startswith("#") else f"#{t}" for t in raw_tags}
    roi_set = {r.strip() for r in (getattr(args, "roi", "") or "").split(",") if r.strip()}
    if force_debunk:
        roi_set.add("nullDebunk")
    lane_filter = getattr(args, "lane", "全部") or "全部"
    pop_filter = (getattr(args, "pop", "") or "").strip()
    excl_comm = bool(getattr(args, "exclude_commercial", False))
    kw_tokens = [w.lower() for w in re.split(r"\s+", (getattr(args, "q", "") or "").strip()) if w]

    hits: list[dict[str, Any]] = []
    for t in trees:
        t_lane = t.get("lane") or t.get("tier") or "主干实证"
        if lane_filter != "全部" and t_lane != lane_filter:
            continue
        if norm_tags and not (set(t.get("tags") or []) & norm_tags):
            continue
        if pop_filter:
            pops = set(t.get("popCategories") or [t.get("popCategory") or "常规成人"])
            if pop_filter not in pops:
                continue
        roi_ok, matched_branch = tree_matches_roi_set(t, roi_set)
        if not roi_ok:
            continue
        if excl_comm:
            all_comm = all(
                str((papers.get(pid, {}).get("funding") or {}).get("status") or "").startswith("commercial")
                for pid in (t.get("allPaperIds") or [])
            )
            if all_comm:
                continue
        if kw_tokens:
            blob_parts = [
                t.get("id", ""),
                t.get("headline", ""),
                (t.get("root") or {}).get("statement", ""),
                t.get("exploreSummary", ""),
                " ".join(t.get("tags") or []),
            ]
            for br in t.get("branches") or []:
                blob_parts.append(br.get("label", ""))
                blob_parts.append(br.get("detail", ""))
            for pid in t.get("allPaperIds") or []:
                p = papers.get(pid) or {}
                blob_parts.extend([pid, p.get("pmid", ""), p.get("doi", ""), p.get("enTitle", ""), p.get("headline", "")])
            hay = " ".join(str(x) for x in blob_parts if x).lower()
            if not all(tok in hay for tok in kw_tokens):
                continue

        root = t.get("root")
        summary = root.get("statement") if root else (t.get("exploreSummary") or "")
        matched_desc = "root" if matched_branch == -1 else (f"branch[{matched_branch}]" if matched_branch is not None else "tree")
        hits.append({
            "id": t["id"],
            "lane": t_lane,
            "tags": t.get("tags") or [],
            "headline": t.get("headline") or "",
            "costLabel": t.get("costLabel") or "",
            "paperCount": t.get("paperCount") or len(t.get("allPaperIds") or []),
            "strictIndepRoot": bool(t.get("strictIndepRoot")),
            "matchedNode": matched_desc,
            "summary": summary,
            "allPaperIds": t.get("allPaperIds") or [],
        })

    # Prioritize 主干实证 -> strictIndepRoot -> multi-paper synthesis
    hits.sort(key=lambda x: (0 if x["lane"] == "主干实证" else 1, 0 if x["strictIndepRoot"] else 1, -int(x["paperCount"])))
    total_hits = len(hits)
    limited = hits[: max(1, args.limit)]

    if args.json:
        print(json.dumps({"totalHits": total_hits, "returned": len(limited), "items": limited}, ensure_ascii=False, indent=2))
    else:
        print(f"命中 {total_hits} 棵命题树（展示前 {len(limited)} 棵）：")
        for idx, item in enumerate(limited, 1):
            indep_flag = "｜🏛公共经费主干" if item["strictIndepRoot"] else ""
            print(
                f"{idx}. [{item['id']}] [{item['lane']}·{item['paperCount']}篇{indep_flag}] "
                f"{' '.join(item['tags'])} ｜ {item['costLabel']}\n"
                f"   首句: {item['headline']}\n"
                f"   摘要: {item['summary']}"
            )
    return 0


def format_tree_markdown(tree: dict[str, Any], papers: dict[str, Any], include_abstracts: bool = True, focus_paper_id: str | None = None) -> str:
    lines: list[str] = []
    lane = tree.get("lane") or tree.get("tier") or "主干实证"
    p_ids = tree.get("allPaperIds") or []
    lines.append(f"# 命题实证证据树资料包 [#{tree['id']}]")
    if focus_paper_id:
        lines.append(f"> **当前聚焦文献**：#{focus_paper_id}")
    lines.append(f"> **命题核心结论**：{tree.get('headline', '')}")
    lines.append(f"- **证据分栏与规模**：{lane} ｜ 纳入独立论文 {len(p_ids)} 篇")
    lines.append(f"- **日常投入与场景**：{tree.get('costLabel', '—')} ｜ 场景：{'、'.join(tree.get('tags') or [])}")
    lines.append(f"- **回溯链接**：{PWA_BASE_URL}?card={tree['id']}")
    lines.append("")
    branches = tree.get("branches") or []
    lines.append(f"## 1. 主干短摘要与全量条件分支树（共 {len(branches)} 条分支 · 未截断）")
    if tree.get("root"):
        root = tree["root"]
        indep = "｜🏛 公共科研经费主干" if tree.get("strictIndepRoot") else ""
        basis = ", ".join(f"#{x}" for x in (root.get("basisPaperIds") or []))
        lines.append(f"- **主干共识（{root.get('scope', '常规成人')}{indep}）**：{root.get('statement', '')}（依据：{basis}）")
    else:
        lines.append(f"- **⚠️ 探索实测概览（尚无大样本共识主干）**：{tree.get('exploreSummary', '—')}")
    for i, br in enumerate(branches, 1):
        comm = " · 原文披露商业资助/厂商署名" if br.get("commercialDisclosed") else ""
        pids = ", ".join(f"#{x}" for x in (br.get("paperIds") or []))
        lbl = str(br.get("label") or "").strip()
        det = str(br.get("detail") or "").strip()
        full_b = f"{lbl} —— {det}" if (lbl and det and lbl not in det) else (det or lbl)
        lines.append(f"- **分支 {i} [{br.get('axisTag', '分支')} · {br.get('branchTier', '实证')}{comm}]**（{br.get('designBadge', '')}｜{pids}）：{full_b}")
    lines.append("")
    if include_abstracts:
        lines.append(f"## 2. 纳入文献溯源地址与原始英文摘要全文（共 {len(p_ids)} 篇）")
        for i, pid in enumerate(p_ids, 1):
            p = papers.get(pid) or {}
            mark = " ⭐[聚焦单篇]" if pid == focus_paper_id else ""
            lines.append(f"### [{i}/{len(p_ids)}] [#{pid}]{mark} {p.get('enTitle') or p.get('headline', '')}")
            fund_badge = (p.get("funding") or {}).get("badge") or "公开库未录经费披露"
            lines.append(f"- **来源与设计**：{p.get('enAuthors', 'Authors')} ｜ *{p.get('journal', '')}* ｜ {p.get('designBadge', '')} ｜ 经费：{fund_badge}")
            lines.append(f"- **中文提炼**：怎么测的：{p.get('methodText', '—')} ｜ 实测结果：{p.get('resultText', '—')}")
            if p.get("doiUrl") or p.get("doi"):
                lines.append(f"- **DOI**：{p.get('doiUrl') or ('https://doi.org/' + p['doi'])}")
            if p.get("pmid"):
                lines.append(f"- **PubMed**：https://pubmed.ncbi.nlm.nih.gov/{p['pmid']}/")
            lines.append(f"- **Original Abstract**：\n{p.get('enAbstract', '—')}")
            lines.append("")
    return "\n".join(lines)


def resolve_ids_to_trees(raw_ids: list[str], bundle: dict[str, Any]) -> list[tuple[dict[str, Any], str | None]]:
    trees_by_id = {t["id"]: t for t in (bundle.get("trees") or [])}
    p2t = bundle.get("paperToTreeMap") or {}
    resolved: list[tuple[dict[str, Any], str | None]] = []
    seen_tids: set[str] = set()
    for raw in raw_ids:
        cid = to_apo_id(raw)
        focus_pid = None
        if cid in trees_by_id:
            tid = cid
        elif cid in p2t and p2t[cid] in trees_by_id:
            tid = p2t[cid]
            focus_pid = cid
        else:
            print(f"[warn] 未找到 ID: {raw}", file=sys.stderr)
            continue
        if tid not in seen_tids:
            seen_tids.add(tid)
            resolved.append((trees_by_id[tid], focus_pid))
    return resolved


def cmd_show(args: argparse.Namespace) -> int:
    bundle = load_bundle(args.pack, args.remote, getattr(args, "dlc", "none"))
    papers = bundle.get("papers") or {}
    pairs = resolve_ids_to_trees(args.ids, bundle)
    if not pairs:
        return 1
    if args.json:
        out = []
        for t, focus_pid in pairs:
            entry = dict(t)
            entry["focusPaperId"] = focus_pid
            if args.abstracts:
                entry["papers"] = [papers.get(pid) for pid in (t.get("allPaperIds") or []) if pid in papers]
            out.append(entry)
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        chunks = [format_tree_markdown(t, papers, include_abstracts=args.abstracts, focus_paper_id=fpid) for t, fpid in pairs]
        print("\n---\n\n".join(chunks))
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    bundle = load_bundle(args.pack, args.remote, getattr(args, "dlc", "none"))
    papers = bundle.get("papers") or {}
    pairs = resolve_ids_to_trees(args.ids, bundle)
    if not pairs:
        return 1
    full_md = "\n---\n\n".join(
        format_tree_markdown(t, papers, include_abstracts=not args.no_abstracts, focus_paper_id=fpid)
        for t, fpid in pairs
    )
    char_len = len(full_md)
    ime_limit = int(args.ime_limit)
    d_str = datetime.now().strftime("%Y%m%d")

    if not args.zip and char_len <= ime_limit and not args.out:
        print(full_md)
        print(f"\n[apo-export] 共 {char_len} 字（<= {ime_limit} 字输入法粘贴安全线，可直接粘贴）", file=sys.stderr)
        return 0

    use_zip = bool(args.zip or char_len > SINGLE_MD_BUNDLE_LIMIT or (args.out and str(args.out).endswith(".zip")))
    if use_zip:
        out_path = Path(args.out) if args.out else Path(f"apotheosis-export-{d_str}-{len(pairs)}trees.zip")
        if out_path.suffix.lower() != ".zip":
            out_path = out_path.with_suffix(".zip")
        with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            toc = [
                "# 00 · APo 导出总览目录",
                f"- 共导出 {len(pairs)} 棵命题证据树（总计 {char_len} 字）",
                "",
            ]
            for idx, (t, fpid) in enumerate(pairs, 1):
                fname = f"{idx:02d}-{t['id']}.md"
                toc.append(f"- `{fname}` → **[#{t['id']}]** {t.get('headline', '')}")
                zf.writestr(fname, format_tree_markdown(t, papers, include_abstracts=not args.no_abstracts, focus_paper_id=fpid))
            zf.writestr("00-总览目录.md", "\n".join(toc) + "\n")
        print(json.dumps({"mode": "zip", "path": str(out_path.resolve()), "charLen": char_len, "treeCount": len(pairs)}, ensure_ascii=False))
        return 0

    out_path = Path(args.out) if args.out else Path(f"apotheosis-export-{d_str}-{len(pairs)}trees.md")
    out_path.write_text(full_md, encoding="utf-8")
    print(json.dumps({"mode": "md", "path": str(out_path.resolve()), "charLen": char_len, "treeCount": len(pairs)}, ensure_ascii=False))
    return 0


def cmd_make_receipt(args: argparse.Namespace) -> int:
    bundle = load_bundle(args.pack, args.remote, getattr(args, "dlc", "none"))
    trees_by_id = {t["id"] for t in (bundle.get("trees") or [])}
    papers_by_id = set((bundle.get("papers") or {}).keys())
    raw_notes = json.loads(args.notes_json or "[]")
    raw_gaps = json.loads(args.gaps_json or "[]")

    clean_notes = []
    for item in raw_notes:
        cid = to_apo_id(item.get("id") or item.get("cardId") or "")
        note = str(item.get("note") or "").strip()[:120]
        if cid not in trees_by_id and cid not in papers_by_id:
            print(f"[error] 回执包含未知卡片/证据树 ID: {cid}", file=sys.stderr)
            return 1
        if note:
            clean_notes.append({"id": cid, "note": note})

    clean_gaps = []
    for g in raw_gaps:
        anchors = [to_apo_id(x) for x in (g.get("anchorCardIds") or [])]
        valid_anchors = [a for a in anchors if a in trees_by_id or a in papers_by_id]
        q = str(g.get("question") or "").strip()[:120]
        if valid_anchors and q:
            clean_gaps.append({"anchorCardIds": valid_anchors, "question": q})

    receipt = {"notes": clean_notes, "gaps": clean_gaps}
    rendered = json.dumps(receipt, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="APo Evidence Tree CLI for AI Agents & Power Users")
    p.add_argument("--pack", type=Path, default=None, help="Local path to trees_pack.json")
    p.add_argument("--remote", action="store_true", help="Fetch latest trees_pack.json from GitHub Pages")
    p.add_argument("--dlc", default="none", help="Mount optional DLC packs: none (default), all, first_aid, cn_rules")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp_stats = sub.add_parser("stats", help="Show 8-tag ledger, lane, ROI, and funding statistics")
    sp_stats.add_argument("--json", action="store_true")

    sp_q = sub.add_parser("query", help="Token-compact multi-axis query over Evidence Trees")
    sp_q.add_argument("--q", default="", help="Space-separated keywords (Chinese/English/DOI/PMID)")
    sp_q.add_argument("--tags", default="", help="Comma-separated tags, e.g. #感官护眼,#防病筛查")
    sp_q.add_argument("--lane", default="全部", choices=["全部", "主干实证", "前沿探索"])
    sp_q.add_argument("--roi", default="", help="Comma-separated single-node ROI flags: zeroCost,quick5m,oneOff,nullDebunk,strictIndep")
    sp_q.add_argument("--pop", default="", help="Population filter, e.g. 常规成人")
    sp_q.add_argument("--exclude-commercial", action="store_true", help="Exclude trees whose papers are 100%% commercial")
    sp_q.add_argument("--limit", type=int, default=20)
    sp_q.add_argument("--json", action="store_true")

    sp_d = sub.add_parser("debunk", help="Retrieve null/no-net-benefit myth-busting Evidence Trees")
    sp_d.add_argument("--q", default="")
    sp_d.add_argument("--tags", default="")
    sp_d.add_argument("--lane", default="全部", choices=["全部", "主干实证", "前沿探索"])
    sp_d.add_argument("--limit", type=int, default=20)
    sp_d.add_argument("--json", action="store_true")

    sp_s = sub.add_parser("show", help="Inspect full untruncated Evidence Tree(s) or Paper(s)")
    sp_s.add_argument("ids", nargs="+", help="TREE_xxx or APO_xxx IDs")
    sp_s.add_argument("--abstracts", action="store_true", help="Include verbatim English abstracts & DOIs")
    sp_s.add_argument("--json", action="store_true")

    sp_e = sub.add_parser("export", help="Export AI packet with automatic >4,500-char IME-safe packaging")
    sp_e.add_argument("ids", nargs="+", help="TREE_xxx or APO_xxx IDs")
    sp_e.add_argument("--no-abstracts", action="store_true")
    sp_e.add_argument("--ime-limit", type=int, default=IME_PASTE_SAFE_LIMIT)
    sp_e.add_argument("--zip", action="store_true", help="Force .zip multi-file archive output")
    sp_e.add_argument("--out", default="", help="Output .md or .zip path")

    sp_r = sub.add_parser("make-receipt", help="Validate IDs and emit a PWA-importable AI receipt JSON")
    sp_r.add_argument("--notes-json", required=True, help='JSON array: [{"id":"TREE_xxx","note":"..."}]')
    sp_r.add_argument("--gaps-json", default="[]", help='JSON array: [{"anchorCardIds":["TREE_x","TREE_y"],"question":"..."}]')
    sp_r.add_argument("--out", default="", help="Optional output file path")

    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if args.cmd == "stats":
        return cmd_stats(args)
    if args.cmd == "query":
        return cmd_query(args, force_debunk=False)
    if args.cmd == "debunk":
        return cmd_query(args, force_debunk=True)
    if args.cmd == "show":
        return cmd_show(args)
    if args.cmd == "export":
        return cmd_export(args)
    if args.cmd == "make-receipt":
        return cmd_make_receipt(args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
