from __future__ import annotations

import email.utils
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

from .base import (
    SourceAdapter,
    SourceArticle,
    SourceError,
    canonical_url,
    clean_text,
    decode_response,
    fetch_bytes,
    valid_http_url,
)


CHINA_TZ = timezone(timedelta(hours=8))
DIGEST_TITLE_RE = re.compile(
    r"(?:\b(?:daily|weekly|monthly|morning|evening)\s+"
    r"(?:[\w-]+\s+){0,2}(?:digest|roundup|recap|brief|briefing|newsletter)\b"
    r"|\b(?:ai|tech|news)\s+(?:digest|roundup|recap|briefing)\b"
    r"|\bweek\s+in\s+review\b"
    r"|第\s*\d+\s*[期辑]"
    r"|(?:AI|人工智能|科技|每日|每周)?(?:日报|早报|晚报|周报|速报合集|新闻合集))",
    re.IGNORECASE,
)
WP_TRAILER_RE = re.compile(
    r"\s*The\s+(?:article|post)\s+.+?\s+appeared\s+first\s+on\s+.+?\.?\s*$",
    re.IGNORECASE,
)


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _direct_child_text(item: ET.Element, names: tuple[str, ...]) -> str:
    by_name: dict[str, str] = {}
    for child in item:
        name = _local_name(child.tag)
        if name in names and name not in by_name and child.text and child.text.strip():
            by_name[name] = child.text.strip()
    for name in names:
        if name in by_name:
            return by_name[name]
    return ""


def _extract_link(item: ET.Element) -> str:
    text_link = _direct_child_text(item, ("link",))
    if text_link:
        return text_link
    fallback = ""
    for child in item:
        if _local_name(child.tag) != "link":
            continue
        href = (child.attrib.get("href") or "").strip()
        if not href:
            continue
        rel = (child.attrib.get("rel") or "alternate").lower()
        if rel == "alternate":
            return href
        if rel not in {"self", "enclosure", "replies"} and not fallback:
            fallback = href
    return fallback


def _extract_categories(item: ET.Element) -> list[str]:
    categories: list[str] = []
    for child in item:
        if _local_name(child.tag) != "category":
            continue
        value = clean_text(child.text or child.attrib.get("term") or "")
        if value:
            categories.append(value)
    return categories


def valid_single_article_url(url: str) -> bool:
    if not valid_http_url(url):
        return False
    parsed = urlparse(url)
    return parsed.path not in {"", "/"}


def parse_feed_datetime(value: str) -> datetime:
    raw = value.strip()
    parsed: datetime | None = None
    try:
        parsed = email.utils.parsedate_to_datetime(raw)
    except (TypeError, ValueError):
        try:
            parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError as exc:
            raise SourceError(f"invalid feed publication time {value!r}") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(CHINA_TZ)


def clean_feed_summary(raw_html: str) -> str:
    text = clean_text(raw_html)
    text = WP_TRAILER_RE.sub("", text)
    text = re.sub(r"\s*(?:\[\u2026\]|\[\.{3}\])\s*$", "", text)
    return text.strip()


def infer_section(title: str, categories: list[str], url: str) -> str:
    joined = f"{title} {' '.join(categories)}".lower()
    if "arxiv.org" in url.lower() or any(word in joined for word in ("research", "paper", "benchmark", "研究", "论文")):
        return "💡 前沿研究"
    if "github.com" in url.lower() or any(word in joined for word in ("open source", "open-weight", "open weight", "开源")):
        return "🔓 开源热榜"
    if any(word in joined for word in ("agent", "agents", "coding", "tool", "sdk", "cli", "智能体", "工具")):
        return "🤖 Agent & 工具"
    if any(word in joined for word in ("launch", "launches", "release", "releases", "unveils", "introduces", "发布", "推出")):
        return "🚀 产品发布"
    return "💼 行业动态"


def parse_single_article_rss(
    raw_xml: str,
    issue_date: str,
    *,
    maximum_items: int = 15,
    lookback_days: int = 1,
) -> tuple[list[SourceArticle], datetime | None, int]:
    try:
        root = ET.fromstring(raw_xml.lstrip())
    except ET.ParseError as exc:
        raise SourceError(f"invalid feed XML: {exc}") from exc

    issue_day = datetime.strptime(issue_date, "%Y-%m-%d").date()
    earliest_day = issue_day - timedelta(days=max(0, lookback_days))
    articles: list[SourceArticle] = []
    newest: datetime | None = None
    skipped_digests = 0
    seen: set[str] = set()

    for item in root.iter():
        if _local_name(item.tag) not in {"item", "entry"}:
            continue
        published_raw = _direct_child_text(item, ("pubdate", "published", "updated", "date"))
        if not published_raw:
            continue
        published_at = parse_feed_datetime(published_raw)
        if newest is None or published_at > newest:
            newest = published_at
        if not (earliest_day <= published_at.date() <= issue_day):
            continue

        title = clean_text(_direct_child_text(item, ("title",)))
        link = _extract_link(item)
        if not title or not valid_single_article_url(link):
            continue
        if DIGEST_TITLE_RE.search(title):
            skipped_digests += 1
            continue

        canonical = canonical_url(link)
        if canonical in seen:
            continue
        seen.add(canonical)

        summary_raw = _direct_child_text(item, ("description", "summary", "encoded", "content"))
        summary = clean_feed_summary(summary_raw) or f"{title}。"
        categories = _extract_categories(item)
        articles.append(
            SourceArticle(
                title=title,
                summary=summary[:500],
                url=link,
                section=infer_section(title, categories, link),
            )
        )
        if len(articles) >= maximum_items:
            break

    return articles, newest, skipped_digests


class SingleArticleRSSAdapter(SourceAdapter):
    adapter_name = "single_article_rss"

    def collect(self, issue_date: str):
        started = time.monotonic()
        try:
            lookback_days = int(self.config.get("lookback_days", 1))
            max_staleness_days = int(self.config.get("max_staleness_days", lookback_days))
            raw, content_type = fetch_bytes(
                self.source_url,
                max_bytes=int(self.config.get("maximum_bytes", 2_000_000)),
            )
            articles, newest, skipped_digests = parse_single_article_rss(
                decode_response(raw, content_type),
                issue_date,
                maximum_items=self.maximum_items,
                lookback_days=lookback_days,
            )
            if newest is None:
                raise SourceError("feed has no dated entries")
            issue_day = datetime.strptime(issue_date, "%Y-%m-%d").date()
            if (issue_day - newest.date()).days > max_staleness_days:
                raise SourceError(
                    f"stale feed: newest item is {newest.isoformat()}, "
                    f"expected within {max_staleness_days} day(s) of {issue_date}"
                )
            return self.ok(
                articles,
                started,
                content_date=newest.date().isoformat(),
                generated_at=newest.isoformat(),
                metadata={
                    "time_rule": f"entries published within {lookback_days} day(s) of issue date (Asia/Shanghai)",
                    "skipped_digest_entries": skipped_digests,
                },
            )
        except Exception as exc:
            return self.failed(exc, started)
