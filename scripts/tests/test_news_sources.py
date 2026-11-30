import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_DIR))

from news_sources.daheiai import parse_daheiai_rss
from news_sources.hex2077 import parse_hex_daily_html
from news_sources.rss_single import parse_single_article_rss
from news_sources.satori import parse_satori_html


class SourceParserTests(unittest.TestCase):
    def test_hex2077(self):
        raw = """
        <h2>产品发布</h2><ul><li><strong>模型 A 正式发布</strong>
        模型 A 带来新的推理能力。
        <a href="https://example.com/news/a">原文</a></li></ul>
        """
        items = parse_hex_daily_html(raw)
        self.assertEqual(items[0].url, "https://example.com/news/a")

    def test_satori_dates_and_cards(self):
        raw = """
        <title>每日 AI 速览 · 2026-07-26</title>
        <div class="meta">生成于 2026-07-27 04:12</div>
        <article class="card">
        <p class="title"><a href="https://example.com/a">Agent 模型 A 发布</a></p>
        <div class="src">Example · 07-26 18:00 UTC+8</div>
        <p class="sum">这是完整摘要。</p></article>
        """
        content_date, generated_at, items = parse_satori_html(raw)
        self.assertEqual(content_date, "2026-07-26")
        self.assertTrue(generated_at.startswith("2026-07-27"))
        self.assertEqual(len(items), 1)

    def test_daheiai_rss_time(self):
        raw = """<rss><channel><item>
        <title>第 1563 期</title>
        <link>https://news.daheiai.com/1563</link>
        <pubDate>Mon, 27 Jul 2026 08:01:00 +0800</pubDate>
        <description>本期 AI 速报摘要</description>
        </item></channel></rss>"""
        items, newest, entries = parse_daheiai_rss(raw, "2026-07-27")
        self.assertEqual(entries, 1)
        self.assertEqual(newest.date().isoformat(), "2026-07-27")
        self.assertEqual(len(items), 1)

    def test_single_article_rss_filters_digests_and_cleans_wp_trailer(self):
        raw = """<rss version="2.0"><channel>
        <item>
          <title>Weekly AI Digest: Everything that happened</title>
          <link>https://the-decoder.com/weekly-ai-digest/</link>
          <pubDate>Sun, 29 Nov 2026 20:00:00 +0000</pubDate>
          <description>Multi-story roundup.</description>
        </item>
        <item>
          <title>第2294期 - 2026-11-30</title>
          <link>https://example.com/issue-2294</link>
          <pubDate>Sun, 29 Nov 2026 20:00:00 +0000</pubDate>
          <description>合集内容</description>
        </item>
        <item>
          <title>Anthropic launches new agent safety monitor</title>
          <link>https://the-decoder.com/anthropic-agent-safety-monitor/</link>
          <pubDate>Sun, 29 Nov 2026 19:04:31 +0000</pubDate>
          <category>AI research</category>
          <description>&lt;p&gt;Anthropic detailed a new runtime monitor.&lt;/p&gt; The article Anthropic launches new agent safety monitor appeared first on The Decoder .</description>
        </item>
        </channel></rss>"""
        items, newest, skipped = parse_single_article_rss(raw, "2026-11-30")
        self.assertEqual(skipped, 2)
        self.assertEqual(newest.date().isoformat(), "2026-11-30")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].url, "https://the-decoder.com/anthropic-agent-safety-monitor/")
        self.assertEqual(items[0].summary, "Anthropic detailed a new runtime monitor.")
        self.assertEqual(items[0].section, "💡 前沿研究")

    def test_single_article_atom_and_stale_filtering(self):
        raw = """<feed xmlns="http://www.w3.org/2005/Atom">
        <entry>
          <title>New open-weight coding agent SDK</title>
          <link rel="self" href="https://example.com/atom.xml"/>
          <link rel="alternate" href="https://example.com/posts/agent-sdk"/>
          <published>2026-11-29T22:30:00Z</published>
          <summary>Single-topic release note.</summary>
        </entry>
        <entry>
          <title>Old post from last week</title>
          <link rel="alternate" href="https://example.com/posts/old"/>
          <published>2026-11-25T10:00:00Z</published>
          <summary>Should be outside lookback window.</summary>
        </entry>
        </feed>"""
        items, newest, skipped = parse_single_article_rss(raw, "2026-11-30")
        self.assertEqual(skipped, 0)
        self.assertEqual(newest.date().isoformat(), "2026-11-30")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].url, "https://example.com/posts/agent-sdk")
        self.assertEqual(items[0].section, "🔓 开源热榜")


if __name__ == "__main__":
    unittest.main()
