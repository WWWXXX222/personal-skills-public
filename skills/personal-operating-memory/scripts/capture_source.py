#!/usr/bin/env python3
"""Capture public web/text evidence, or route supported video to local ASR/OCR.

Extraction is not analysis or a guarantee of complete article coverage. Stdlib only.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import sys
import urllib.parse
import urllib.request

HERE = Path(__file__).resolve().parent
MAX_BYTES = 15 * 1024 * 1024
VIDEO_HOSTS = {"youtu.be", "youtube.com", "www.youtube.com", "m.youtube.com",
               "douyin.com", "www.douyin.com", "v.douyin.com", "m.douyin.com",
               "iesdouyin.com", "www.iesdouyin.com"}


def source_url(text):
    # A video share URL takes precedence over incidental links in share copy.
    urls = [x.rstrip("，。；！）)]}") for x in re.findall(r"https?://[^\s<>\"']+", text)]
    for url in urls:
        if urllib.parse.urlsplit(url).hostname in VIDEO_HOSTS:
            return url
    return urls[0] if urls else None


def clean_url(url):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Expected a public HTTP(S) URL without embedded credentials")
    # Do not silently remove query parameters that may identify the article.
    return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path, parsed.query, ""))


class ArticleHTML(HTMLParser):
    VOID = {"img", "br", "hr", "meta", "link", "input", "source", "wbr", "area", "base", "embed"}
    SKIP = {"script", "style", "nav", "footer", "noscript", "svg", "form"}
    BLOCK = {"p", "div", "section", "article", "main", "li", "blockquote", "tr", "h1", "h2", "h3", "h4", "pre"}

    def __init__(self, base):
        super().__init__(convert_charrefs=True)
        self.base, self.stack, self.all, self.candidates = base, [], [], []
        self.active, self.metadata, self.images, self.title_parts = [], {}, [], []

    def emit(self, value):
        if any(tag in self.SKIP for tag in self.stack):
            return
        self.all.append(value)
        for item in self.active:
            item["parts"].append(value)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag not in self.VOID:
            self.stack.append(tag)
        if tag in {"article", "main"}:
            self.active.append({"tag": tag, "depth": len(self.stack), "parts": []})
        if tag == "meta":
            key = a.get("property", a.get("name", "")).lower()
            if key in {"og:title", "author", "article:published_time", "description", "og:url"}:
                self.metadata[key] = a.get("content", "")
        if tag == "link" and a.get("rel") == "canonical" and a.get("href"):
            self.metadata["canonical_url"] = urllib.parse.urljoin(self.base, a["href"])
        if tag in self.BLOCK or tag == "br":
            self.emit("\n\n")
        if tag in {"td", "th"}:
            self.emit(" | ")
        if tag == "img":
            src = a.get("src", a.get("data-src", ""))
            if src and not src.startswith("data:"):
                img = {"url": urllib.parse.urljoin(self.base, src), "alt": a.get("alt", "")}
                self.images.append(img)
                self.emit(f"\n[Image: {img['alt'] or 'unlabeled'}]({img['url']})\n")
        if tag == "a" and a.get("href"):
            target = urllib.parse.urljoin(self.base, a["href"])
            if target.startswith(("http://", "https://")):
                self.emit(f" [link: {target}] ")

    def handle_endtag(self, tag):
        if tag not in self.stack:
            return
        depth = len(self.stack) - self.stack[::-1].index(tag)
        self.emit("\n\n" if tag in self.BLOCK else "")
        for item in list(self.active):
            if item["depth"] >= depth:
                self.candidates.append(item)
                self.active.remove(item)
        self.stack = self.stack[:depth - 1]

    def handle_data(self, data):
        if "title" in self.stack:
            self.title_parts.append(data)
        self.emit(data)

    def result(self):
        candidates = self.candidates + self.active
        def normalized(parts):
            text = "".join(parts)
            return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+", " ", text)).strip()
        suitable = [x for x in candidates if len(normalized(x["parts"])) >= 200]
        articles = [x for x in suitable if x["tag"] == "article"]
        selection = max(articles or suitable, key=lambda x: len(normalized(x["parts"])), default=None)
        text = normalized(selection["parts"] if selection else self.all)
        return text, {"title": self.metadata.get("og:title") or "".join(self.title_parts).strip() or "Untitled source",
                      "author": self.metadata.get("author") or None,
                      "published": self.metadata.get("article:published_time") or None,
                      "canonical_url": self.metadata.get("canonical_url") or self.base or None,
                      "extraction_method": f"stdlib_html_{selection['tag'] if selection else 'fallback'}",
                      "coverage": "needs_manual_review" if len(text) >= 200 else "partial_or_dynamic_page"}


def capture(source, out, text_file=None):
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if (out / "source.json").exists():
        raise ValueError("Use a fresh evidence directory; existing source evidence is preserved")
    metadata = {"captured_at": datetime.now(timezone.utc).isoformat(), "source_type": "article"}
    if text_file:
        body = Path(text_file).read_bytes()
        metadata.update(input=str(Path(text_file).resolve()), canonical_url=None, source_type="note",
                        title=Path(text_file).stem, extraction_method="user_text", coverage="provided_text")
        content_type, base = "text/plain", ""
    elif source and not source.startswith(("http://", "https://")) and len(source) < 2048 and Path(source).is_file():
        p = Path(source).resolve()
        body = p.read_bytes()
        content_type = "text/html" if p.suffix.lower() in {".html", ".htm"} else "application/pdf" if p.suffix.lower() == ".pdf" else "text/plain"
        metadata.update(input=str(p), title=p.stem, canonical_url=None)
        base = ""
    else:
        url = clean_url(source_url(source or "") or "")
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; PersonalMemorySourceReader/1.0)", "Accept-Encoding": "identity"})
        with urllib.request.urlopen(request, timeout=40) as response:
            body = response.read(MAX_BYTES + 1)
            base = clean_url(response.url)
            content_type = response.headers.get_content_type()
            metadata["encoding"] = response.headers.get_content_charset() or "utf-8"
        metadata.update(input=url, original_url=url, canonical_url=base, final_url=base)
    if len(body) > MAX_BYTES:
        raise ValueError("Source exceeds 15 MiB; use the appropriate document/media reader")
    if body.startswith(b"%PDF") or content_type == "application/pdf":
        (out / "raw.pdf").write_bytes(body)
        metadata.update(source_type="report", extraction_method="pdf_preserved", coverage="requires_document_reader")
        text = "PDF preserved; body extraction has not been completed."
    elif content_type == "text/html":
        (out / "raw.html").write_bytes(body)
        parser = ArticleHTML(base)
        parser.feed(body.decode(metadata.get("encoding", "utf-8"), errors="replace"))
        text, extracted = parser.result()
        # Preserve a readable file title when an exported HTML has none.
        if extracted["title"] == "Untitled source" and metadata.get("title"):
            extracted["title"] = metadata["title"]
        metadata.update(extracted)
        (out / "images.json").write_text(json.dumps(parser.images, ensure_ascii=False, indent=2) + "\n")
    else:
        (out / "raw.txt").write_bytes(body)
        text = body.decode(metadata.get("encoding", "utf-8"), errors="replace")
        metadata.setdefault("title", "Text source")
        metadata.setdefault("extraction_method", "plain_text")
        metadata.setdefault("coverage", "retrieved_text_needs_review")
    (out / "content.md").write_text(text + "\n")
    (out / "source.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n")
    return metadata


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", nargs="?")
    p.add_argument("--text-file", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--model")
    p.add_argument("--language", default="auto")
    p.add_argument("--prompt", help="Verified proper names for speech recognition")
    p.add_argument("--cpu", action="store_true")
    args = p.parse_args()
    if bool(args.source) == bool(args.text_file):
        p.error("Provide a source or --text-file, not both")
    url = source_url(args.source or "")
    media_suffixes = {".mp4", ".mov", ".mkv", ".webm", ".mp3", ".wav", ".m4a", ".aac"}
    local_media = bool(args.source and not url and Path(args.source).suffix.lower() in media_suffixes)
    if not args.text_file and ((url and urllib.parse.urlsplit(url).hostname in VIDEO_HOSTS) or local_media):
        command = [sys.executable, str(HERE / "video_insight.py"), "run", args.source, "--output", str(args.output), "--language", args.language]
        if args.model:
            command += ["--model", args.model]
        if args.cpu:
            command.append("--cpu")
        if args.prompt:
            command += ["--prompt", args.prompt]
        return subprocess.run(command).returncode
    print(json.dumps(capture(args.source, args.output, args.text_file), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (Exception, KeyboardInterrupt) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
