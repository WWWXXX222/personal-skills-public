#!/usr/bin/env python3
"""Versioned reading archive and explicit, review-bound core-memory writes.

Approval JSON is an audit record, not identity authentication: the calling agent
must verify actual user consent in the conversation. No model or network calls.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import difflib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import urllib.parse

HERE = Path(__file__).resolve().parent
LIBRARY = "我的文摘"
PARTS = ["01-source.md", "02-content-analysis.md", "03-unified-analysis.md", "retrieval.json"]
FORBIDDEN = {".git", "raw-inputs", LIBRARY, "scripts", "templates", "indexes", "revisions"}


def now():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text())


def atomic(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    content = value.encode() if isinstance(value, str) else value
    fd, temporary = tempfile.mkstemp(prefix=".digest-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def write_json(path, value):
    atomic(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


@contextmanager
def lock(folder):
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / ".digest.lock").open("a") as f:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        yield


def identity(meta, evidence):
    if meta.get("platform") in {"youtube", "douyin"} and meta.get("id"):
        key = f"{meta['platform']}:{meta['id']}"
        prefix = meta["platform"]
    elif meta.get("canonical_url"):
        p = urllib.parse.urlsplit(meta["canonical_url"])
        query = [(k, v) for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=True)
                 if not k.lower().startswith("utm_") and k.lower() not in {"fbclid", "gclid"}]
        key = urllib.parse.urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path, urllib.parse.urlencode(sorted(query)), ""))
        prefix = "web"
    else:
        raw = next((evidence / n for n in ["raw.txt", "raw.html", "raw.pdf", "content.md", "transcript.md"] if (evidence / n).exists()), None)
        if raw is None:
            raise ValueError("Source needs a URL/platform ID or original content")
        key, prefix = "content:" + sha(raw), "text"
    return prefix + "-" + hashlib.sha256(key.encode()).hexdigest()[:16], key


def allowed_evidence(path):
    if path.parts[0] in {"frames", "contact-sheets"}:
        return path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
    return len(path.parts) == 1 and (path.name in {
        "source.json", "content.md", "images.json", "raw.html", "raw.txt", "raw.pdf",
        "audio.wav", "segments.json", "screen-text.md", "ocr.json", "frames.json", "chart-data.json"
    } or path.name.startswith("transcript.") or path.name == "transcript-corrected.md"
       or path.name.startswith("media."))


def rebase(text, evidence, destination):
    text = text.replace(str(evidence), str(destination))
    # The local vault may live in e.g. "Mobile Documents". Angle brackets keep
    # absolute Markdown links valid without changing JSON filesystem paths.
    return re.sub(r"\]\((/[^)\n]+)\)", r"](<\1>)", text)


def archive(vault, evidence, analysis, synthesis, retrieval):
    vault, evidence = Path(vault).resolve(), Path(evidence).resolve()
    meta = read_json(evidence / "source.json")
    a, s = Path(analysis).read_text().strip(), Path(synthesis).read_text().strip()
    if not a or not s:
        raise ValueError("Content analysis and database synthesis must be completed before archiving")
    history = read_json(retrieval)
    if history.get("status") not in {"completed", "no_relevant_history", "blocked"} or not isinstance(history.get("reads"), list) or not isinstance(history.get("searches"), list):
        raise ValueError("retrieval.json needs status, reads and searches")
    if history["status"] == "completed" and not history["reads"]:
        raise ValueError("Completed database synthesis needs actual read records")
    for item in history["reads"]:
        path = Path(item["path"])
        if not path.is_file():
            raise ValueError(f"Recorded read file is unavailable: {path}")
        current_hash = sha(path)
        if item.get("sha256") and item["sha256"] != current_hash:
            raise ValueError(f"Read file changed after review: {path}")
        item["sha256"] = current_hash
    source_id, source_key = identity(meta, evidence)
    library = vault / LIBRARY
    with lock(library):
        entry = library / source_id
        manifest_path = entry / "manifest.json"
        old = read_json(manifest_path) if manifest_path.exists() else None
        if old and old["source_key"] != source_key:
            raise ValueError("Source identity collision")
        revision = (old["current_revision"] + 1) if old else 1
        rev = entry / "revisions" / f"{revision:04d}"
        if rev.exists():
            raise ValueError("Revision already exists; inspect interrupted archive before retrying")
        rev.mkdir(parents=True)
        dest = rev / "source"
        dest.mkdir()
        for file in evidence.rglob("*"):
            rel = file.relative_to(evidence)
            if not file.is_file() or not allowed_evidence(rel):
                continue
            if file.is_symlink() or evidence not in file.resolve().parents:
                raise ValueError("Evidence symlinks are not archived")
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            # Derived references follow the durable copy; raw media/text remain byte-identical.
            if file.suffix in {".json", ".md"} and file.name not in {"source.json", "content.md"}:
                target.write_text(rebase(file.read_text(), evidence, dest))
            else:
                shutil.copy2(file, target)
        title = meta.get("title") or "Untitled source"
        url = meta.get("original_url") or (meta.get("input") if str(meta.get("input", "")).startswith(("http://", "https://")) else None)
        canonical = meta.get("canonical_url")
        body_file = next((dest / n for n in ["content.md", "transcript.md", "transcript.txt"] if (dest / n).exists()), None)
        body = body_file.read_text() if body_file else "未取得正文或语音转写；请查看已保存的来源及画面证据。"
        stream_types = {x.get("codec_type") for x in meta.get("streams", [])}
        source_type = meta.get("source_type") or ("video" if "video" in stream_types or meta.get("platform") in {"douyin", "youtube"} else "audio" if "audio" in stream_types else "note")
        frontmatter = "---\n" + "\n".join(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in {
            "type": "Source", "id": source_id, "title": title, "resource": canonical or url,
            "source_type": source_type, "captured": now(), "confidence": "unverified", "sensitivity": "private"
        }.items()) + "\n---\n\n"
        original_link = f"[原始内容]({url})" if url else "用户提供的本地内容，无外部链接"
        canonical_link = f"[规范来源]({canonical})" if canonical else "无"
        (rev / PARTS[0]).write_text(frontmatter + f"# 1. 原文 / 转写与原始链接\n\n原始链接：{original_link}\n\n规范来源：{canonical_link}\n\n获取范围：{meta.get('coverage', '音画抽样与自动识别，限制见分析')}\n\n" + body + "\n")
        (rev / PARTS[1]).write_text("# 2. 对内容的分析\n\n" + rebase(a, evidence, dest) + "\n")
        (rev / PARTS[2]).write_text("# 3. 基于数据库的统一分析\n\n**生成时为待确认草稿；当前批准及写回状态见第 4 部分。**\n\n" + rebase(s, evidence, dest) + "\n")
        write_json(rev / "retrieval.json", history)
        hashes = {str(p.relative_to(rev)): sha(p) for p in rev.rglob("*") if p.is_file()}
        write_json(rev / "checksums.json", hashes)
        manifest = {"schema_version": 1, "source_id": source_id, "source_key": source_key, "title": title,
                    "resource": canonical or url, "source_type": source_type, "current_revision": revision,
                    "created_at": old["created_at"] if old else now(), "updated_at": now(), "core_status": "proposed",
                    "skill_version": (HERE.parent / "VERSION").read_text().strip()}
        write_json(manifest_path, manifest)
        write_status(entry)
        log = library / "log.md"
        atomic(log, (log.read_text() if log.exists() else "# 我的文摘记录\n") + f"\n- {now()} — {source_id} r{revision:04d}：已归档，核心分析待确认。\n")
        build_index(vault)
        return entry


def current(entry):
    manifest = read_json(entry / "manifest.json")
    return manifest, entry / "revisions" / f"{manifest['current_revision']:04d}"


def verify_revision(rev):
    for name, expected in read_json(rev / "checksums.json").items():
        p = rev / name
        if not p.is_file() or sha(p) != expected:
            raise ValueError(f"Archived revision changed: {name}; create a new revision")


def build_index(vault):
    library = vault / LIBRARY
    rows, links = [], []
    for path in sorted(library.glob("*/manifest.json")):
        item = read_json(path)
        rev = path.parent / "revisions" / f"{item['current_revision']:04d}"
        row = {k: item.get(k) for k in ["source_id", "title", "resource", "source_type", "current_revision", "core_status", "updated_at"]}
        row["path"] = str((rev / "01-source.md").relative_to(vault))
        row["analysis_path"] = str((rev / "02-content-analysis.md").relative_to(vault))
        row["synthesis_path"] = str((rev / "03-unified-analysis.md").relative_to(vault))
        rows.append(row)
        label = str(item["title"]).replace("[", "(").replace("]", ")").replace("\n", " ")
        links.append(f"- [{label}](<{rev / '01-source.md'}>) — r{item['current_revision']:04d} · {item['core_status']} · [分析](<{rev / '02-content-analysis.md'}>) · [综合](<{rev / '03-unified-analysis.md'}>) · [写回](<{rev / '04-writeback.md'}>)")
    write_json(vault / "indexes" / "digests.json", rows)
    atomic(library / "index.md", "# 我的文摘\n\n来源与内容分析独立归档；综合判断经用户确认后才进入核心库。\n\n" + "\n".join(links) + "\n")


def write_status(entry):
    meta, rev = current(entry)
    plan_link = meta.get("latest_plan")
    text = f"# 4. 归档与核心写回\n\n文摘版本：{meta['current_revision']:04d}\n\n核心状态：{meta['core_status']}\n\n"
    if plan_link:
        plan_path = entry / plan_link
        text += f"[拟写回方案](<{plan_path}>) · [完整差异](<{plan_path.parent / 'diff.md'}>)\n\n"
    else:
        text += "来源、内容分析和综合草稿已归档；尚未执行核心写入。\n\n"
    receipts = list(rev.glob("proposals/*/receipt-*.json"))
    for p in sorted(receipts):
        text += f"- [写回回执](<{p}>)\n"
    text += "\n核心日志和生成索引须按相应数据库流程更新；仅有回执不证明索引已完成更新。\n"
    atomic(rev / "04-writeback.md", text)


def target_path(root, relative):
    root = Path(root).resolve()
    rel = Path(relative)
    if rel.is_absolute() or len(rel.parts) < 2 or ".." in rel.parts or any(x.startswith(".") or x in FORBIDDEN for x in rel.parts):
        raise ValueError("Target must be a core markdown page beneath the declared root")
    if rel.suffix != ".md" or rel.name in {"AGENTS.md", "CHATBOT.md", "SCHEMA.md", "SKILL.md"}:
        raise ValueError("Only core markdown pages can be promoted")
    target = root / rel
    for p in [target, *target.parents]:
        if p == root:
            break
        if p.is_symlink():
            raise ValueError("Symlink targets are not allowed")
    if root not in target.resolve().parents:
        raise ValueError("Target escapes declared core root")
    return target


def make_plan(entry, changes, roots):
    entry = Path(entry).resolve()
    with lock(entry.parent):
        meta, rev = current(entry)
        verify_revision(rev)
        specs = read_json(changes)["changes"]
        if not specs:
            raise ValueError("A proposal needs at least one concrete change")
        proposals = rev / "proposals"
        number = max([int(x.name) for x in proposals.glob("*") if x.is_dir() and x.name.isdigit()] or [0]) + 1
        dest = proposals / f"{number:04d}"
        staged, ids, targets, diffs = [], set(), set(), []
        for item in specs:
            cid = item["id"]
            if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,70}", cid) or cid in ids:
                raise ValueError("Change IDs must be unique safe identifiers")
            target = target_path(roots[item["root"]], item["path"])
            if str(target) in targets:
                raise ValueError("Duplicate target in proposal")
            ids.add(cid)
            targets.add(str(target))
            content = Path(item["content_file"]).read_text()
            if not content.strip():
                raise ValueError("Empty core payload")
            previous = target.read_text() if target.exists() else ""
            before = sha(target) if target.exists() else None
            staged.append({"id": cid, "root": str(Path(roots[item["root"]]).resolve()), "path": item["path"],
                           "before_sha256": before, "content_sha256": hashlib.sha256(content.encode()).hexdigest(),
                           "content_file": f"{cid}.md", "reason": item.get("reason", ""), "_content": content})
            diffs.append(f"## {cid}: {item.get('reason', '')}\n\n```diff\n" + "".join(difflib.unified_diff(previous.splitlines(True), content.splitlines(True), fromfile=str(target), tofile=str(target))) + "\n```\n")
        dest.mkdir(parents=True)
        for item in staged:
            (dest / item["content_file"]).write_text(item.pop("_content"))
        plan = {"schema_version": 1, "entry": str(entry), "revision": meta["current_revision"], "created_at": now(),
                "revision_checksums_sha256": sha(rev / "checksums.json"), "changes": staged}
        path = dest / "plan.json"
        write_json(path, plan)
        atomic(dest / "diff.md", "# 待确认的核心写回方案\n\n" + "\n".join(diffs))
        meta.update(latest_plan=str(path.relative_to(entry)), core_status="proposed", updated_at=now())
        write_json(entry / "manifest.json", meta)
        write_status(entry)
        build_index(entry.parent.parent)
        return path


def apply_plan(plan_path, approval_path):
    plan_path = Path(plan_path).resolve()
    plan, approval = read_json(plan_path), read_json(approval_path)
    plan_hash = sha(plan_path)
    if approval.get("origin") != "user_message" or not str(approval.get("user_quote", "")).strip() or not approval.get("approved_at"):
        raise ValueError("An audit record of explicit user approval is required")
    if approval.get("plan_sha256") != plan_hash:
        raise ValueError("Approval is for a different proposal")
    selected = approval.get("approved_change_ids")
    if not isinstance(selected, list) or not selected or len(selected) != len(set(selected)):
        raise ValueError("Approval must name specific change IDs")
    by_id = {x["id"]: x for x in plan["changes"]}
    if set(selected) - set(by_id):
        raise ValueError("Approval contains changes outside the reviewed proposal")
    entry = Path(plan["entry"])
    with lock(entry.parent):
        meta, rev = current(entry)
        if meta["current_revision"] != plan["revision"] or entry / meta.get("latest_plan", "") != plan_path:
            raise ValueError("Proposal is not the current reviewed revision/plan")
        if sha(rev / "checksums.json") != plan["revision_checksums_sha256"]:
            raise ValueError("Reading evidence version changed")
        verify_revision(rev)
        applied = set()
        for receipt in plan_path.parent.glob("receipt-*.json"):
            record = read_json(receipt)
            if record.get("plan_sha256") == plan_hash and record.get("status") == "applied":
                applied.update(record["applied_change_ids"])
        pending = []
        for cid in selected:
            item = by_id[cid]
            target = target_path(item["root"], item["path"])
            content_path = plan_path.parent / item["content_file"]
            if content_path.parent != plan_path.parent or content_path.is_symlink() or sha(content_path) != item["content_sha256"]:
                raise ValueError("Proposed payload was modified")
            actual = sha(target) if target.exists() else None
            if cid in applied:
                if actual != item["content_sha256"]:
                    raise ValueError("Previously applied target changed; do not replay old consent")
                continue
            if actual != item["before_sha256"]:
                raise ValueError(f"Core target changed since review: {target}")
            pending.append((cid, target, content_path.read_bytes()))
        if not pending:
            return {"status": "already_applied", "change_ids": selected}
        approval_id = sha(approval_path)[:16]
        backup = plan_path.parent / f"backup-{approval_id}"
        backup.mkdir(exist_ok=True)
        write_json(plan_path.parent / f"approval-{approval_id}.json", approval)
        completed = []
        originals = {}
        try:
            for cid, target, content in pending:
                originals[cid] = target.read_bytes() if target.exists() else None
                if originals[cid] is not None:
                    (backup / f"{cid}.md").write_bytes(originals[cid])
                # Recheck at write time as another process may not use our lock.
                if (sha(target) if target.exists() else None) != by_id[cid]["before_sha256"]:
                    raise ValueError(f"Concurrent core change: {target}")
                atomic(target, content)
                completed.append((cid, target))
        except Exception:
            for cid, target in reversed(completed):
                if sha(target) == by_id[cid]["content_sha256"]:
                    if originals[cid] is None:
                        target.unlink()
                    else:
                        atomic(target, originals[cid])
            write_json(plan_path.parent / f"receipt-{approval_id}.json", {"status": "failed_review_required", "plan_sha256": plan_hash, "attempted_change_ids": selected, "at": now()})
            raise
        applied.update(cid for cid, _, _ in pending)
        receipt = {"status": "applied", "plan_sha256": plan_hash, "approval_sha256": sha(approval_path),
                   "applied_change_ids": [cid for cid, _, _ in pending], "at": now(),
                   "files": [{"path": str(target), "sha256": sha(target)} for _, target, _ in pending],
                   "core_index_status": "not_updated_by_this_script"}
        write_json(plan_path.parent / f"receipt-{approval_id}.json", receipt)
        meta.update(core_status="applied" if applied == set(by_id) else "partially_applied", updated_at=now())
        write_json(entry / "manifest.json", meta)
        write_status(entry)
        build_index(entry.parent.parent)
        return receipt


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("archive")
    for name in ["vault", "evidence", "analysis", "synthesis", "retrieval"]:
        a.add_argument("--" + name, type=Path, required=True)
    b = sub.add_parser("plan")
    b.add_argument("--entry", type=Path, required=True)
    b.add_argument("--changes", type=Path, required=True)
    b.add_argument("--core-root", action="append", default=[], required=True)
    c = sub.add_parser("apply")
    c.add_argument("--plan", type=Path, required=True)
    c.add_argument("--approval", type=Path, required=True)
    d = sub.add_parser("index")
    d.add_argument("--vault", type=Path, required=True)
    args = p.parse_args()
    if args.command == "archive":
        entry = archive(args.vault, args.evidence, args.analysis, args.synthesis, args.retrieval)
        print(json.dumps({"entry": str(entry), **read_json(entry / "manifest.json")}, ensure_ascii=False, indent=2))
    elif args.command == "plan":
        roots = dict(x.split("=", 1) for x in args.core_root)
        path = make_plan(args.entry, args.changes, roots)
        print(json.dumps({"plan": str(path), "plan_sha256": sha(path)}, ensure_ascii=False))
    elif args.command == "apply":
        print(json.dumps(apply_plan(args.plan, args.approval), ensure_ascii=False, indent=2))
    else:
        with lock(args.vault.resolve() / LIBRARY):
            build_index(args.vault.resolve())


if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
