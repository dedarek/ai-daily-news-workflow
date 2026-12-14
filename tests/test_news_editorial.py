import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / 'scripts'))
sys.path.insert(0, str(REPO_ROOT / 'skill' / 'scripts'))
import run_live_pipeline as pipeline
import build_content_site
import send_all
from news_sources.base import SourceArticle, SourceResult
from news_sources.collector import merge_round_robin


class EditorialTests(unittest.TestCase):
    def test_domestic_section_and_source_link_in_email(self):
        article = pipeline.Article('标题', '正文', 'https://techcrunch.com/story', '🇨🇳 国内 AI',
                                   image_url='https://techcrunch.com/wp-content/uploads/photo.jpg?resize=1200,800')
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'issue.html'
            pipeline.render_html('2026-12-01', '2026-12-01', [article], output, '导语')
            markup = output.read_text(encoding='utf-8')
        self.assertIn('>国内 AI</h2>', markup)
        self.assertNotIn('🇨🇳', markup)
        self.assertIn('>原文 · techcrunch.com ↗</a>', markup)
        self.assertIn('photo.jpg?resize=1200,800&amp;format=jpeg', markup)
        with_site = send_all.append_daily_site_link(markup)
        self.assertLess(with_site.index('data-role="daily-site-entry"'), with_site.index('>国内 AI</h2>'))
        with_video = build_content_site.insert_video_player_after_summary(markup, 'https://example.org/issue.mp4')
        self.assertLess(with_video.index('data-role="video-player"'), with_video.index('>国内 AI</h2>'))

    def test_brief_strips_emoji_and_normalizes_legacy_finance_label(self):
        article = pipeline.Article('融资', '正文', 'https://example.org/news', '💰 商业 & 融资')
        row = {'article_id': 1, 'headline': '📢 融资 5 亿', 'detail': '🇨🇳 新进展 👩🏽‍💻 4.7% 1️⃣'}
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'issue.html'
            pipeline.render_html('2026-12-01', '2026-12-01', [article], output, '', [dict(row, section='💰 商业&融资')])
            page = output.read_text(encoding='utf-8')
            brief = page.split('data-role="summary-section"', 1)[1].split('</td></tr>', 1)[0]
            self.assertIn('1 栏', page)
            self.assertIn('商业&amp;融资', brief)
            self.assertIn('融资 5 亿</strong><span style="color:#6B7280;"> · </span>新进展 4.7%', brief)
            self.assertFalse(any(symbol in brief for symbol in ('💰', '📢', '🇨🇳', '👩', '1️⃣')))
            self.assertIn('💰 商业&amp;融资</h2>', page)
        self.assertEqual(pipeline.normalize_section_label(article.section), '💰 商业&融资')
        with self.assertRaises(ValueError):
            pipeline.validated_brief([dict(row, headline='🔥')], article.section, {1})

    def test_brief_covers_actual_sections_and_retries_missing_or_repeated_stories(self):
        sections = [*pipeline.SECTION_ORDER[:7], '本期新增栏目', '本期新增栏目']
        articles = [pipeline.Article(str(index), '正文', f'https://example.org/{index}', section)
                    for index, section in enumerate(sections, 1)]
        rows = [{'article_id': index, 'headline': f'标题{index}', 'detail': '补充事实'}
                for index in range(1, len(articles) + 1)]
        requests = []

        def reply(**kwargs):
            if kwargs['task_name'] == 'digest_summary':
                return {'summary': '导语', 'brief': []}, {}, 'test'
            prompt = kwargs['user_prompt']
            stories, _ = json.JSONDecoder().raw_decode(prompt.split('本栏定稿：\n')[1])
            ids = [story['article_id'] for story in stories]
            self.assertEqual(len({sections[index - 1] for index in ids}), 1)
            requests.append(ids)
            if ids == [2] and requests.count(ids) == 1:
                return {'brief': rows[:1]}, {}, 'test'
            return {'brief': [rows[index - 1] for index in ids]}, {}, 'test'

        with patch.object(pipeline, 'request_deepseek_json', side_effect=reply):
            digest, calls, _ = pipeline.generate_digest_summary(endpoint='', models=['test'], api_key='',
                                                            system_prompt='', articles=articles)
        self.assertEqual(requests, [[1], [2], [2], [3], [4], [5], [6], [7], [8, 9]])
        self.assertEqual(len(calls), len(requests))
        self.assertEqual([item['section'] for item in digest['brief']], sections)
        for bad in [rows[:1] * 2, [{'article_id': 0}], [{'article_id': 1, 'headline': '标题'}]]:
            with self.assertRaises(ValueError):
                pipeline.validated_brief(bad, sections[0], {1})
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'issue.html'
            pipeline.render_html('2026-12-01', '2026-12-01', articles, path, **digest)
            markup = path.read_text(encoding='utf-8')
            self.assertEqual(markup.count('data-role="brief-item"'), len(rows))
            self.assertEqual(markup.count('data-role="brief-section"'), len(set(sections)))
            self.assertIn('>8 栏<', markup)
            self.assertEqual(markup.count('<p data-role="news-body"'), len(articles))
            self.assertIn('AI SIGNAL INDEX', markup)

    def test_source_image_survives_short_source_text_and_is_escaped_in_email(self):
        source = pipeline.Article('一张图', '来源摘要', 'https://example.org/news/item', pipeline.SECTION_ORDER[0])
        with patch.object(pipeline, 'urlopen') as fetch:
            page = fetch.return_value.__enter__.return_value
            page.headers = {'Content-Type': 'text/html; charset=utf-8'}
            page.geturl.return_value = source.url
            page.read.return_value = b'<meta content="/photo.jpg?w=900&amp;h=500" property="og:image">'
            article, = pipeline.enrich_articles_with_source_text([source])
        self.assertEqual(article.image_url, 'https://example.org/photo.jpg?w=900&h=500')
        self.assertEqual(article.source_text_status, 'fallback')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'issue.html'
            pipeline.render_html('2026-12-01', '2026-12-01', [article], path, '摘要')
            self.assertIn('src="https://example.org/photo.jpg?w=900&amp;h=500"', path.read_text(encoding='utf-8'))

    def test_review_precedes_writing_and_highlights_follow_the_source_url(self):
        candidates = [pipeline.Article(f'标题{index}', f'事实{index}', f'https://example.org/{index}', section)
                      for index, section in enumerate(pipeline.SECTION_ORDER[:3])]
        primary, independent, duplicate = candidates
        editing = []

        def respond(**args):
            task = args['task_name']
            if task.startswith('selection_'):
                result = {'selection': [{'url': item.url, 'section': item.section} for item in candidates]}
            elif task == 'issue_merge_1':
                result = {'groups': [[1, 3]]}
            elif task == 'article_draft':
                source = json.loads(args['user_prompt'].split('输入：\n')[1])
                item = next(item for item in (primary, independent) if item.url == source['url'])
                self.assertEqual(duplicate.summary in source['source_summary'], item == primary)
                editing.append((task, item.url))
                result = {'title': '定稿' + item.title, 'body': item.summary * 30}
            elif task == 'article_annotation':
                draft = json.loads(args['user_prompt'].split('定稿：\n')[1])
                item = next(item for item in (primary, independent) if item.url == draft['url'])
                self.assertEqual(draft, {'url': item.url, 'title': '定稿' + item.title, 'body': item.summary * 30})
                editing.append((task, item.url))
                result = {'highlights': [item.summary], 'review': '定稿锐评', 'body': '不应覆盖定稿'}
            else:
                self.fail(f'unexpected LLM request {task}')
            return result, {}, 'test'

        with (patch.object(pipeline, 'load_recent_titles_for_selection', return_value={}),
              patch.object(pipeline, 'request_deepseek_json', side_effect=respond),
              patch.object(pipeline, 'enrich_articles_with_source_text', side_effect=lambda articles: articles),
              patch.object(pipeline, 'generate_digest_summary', return_value=({'digest_summary': '摘要', 'brief': []}, [], {})) as digest,
              patch.object(pipeline, 'generate_podcast_dialogue', return_value=([], {})) as podcast):
            articles, _, _, _ = pipeline.call_deepseek(candidates, 'test', '2026-06-21')
        self.assertEqual([(item.url, item.highlight) for item in articles],
                         [(item.url, item.summary) for item in (primary, independent)])
        self.assertEqual(editing, [(stage, item.url) for item in (primary, independent)
                                   for stage in ('article_draft', 'article_annotation')])
        self.assertEqual([item.summary for item in articles], [item.summary * 30 for item in (primary, independent)])
        self.assertEqual(digest.call_args.kwargs['articles'], articles)
        self.assertEqual(podcast.call_args.args[0], articles)

    def test_body_length_is_checked_before_annotation(self):
        source = pipeline.Article('标题', '摘要', 'https://example.org/news', pipeline.SECTION_ORDER[0])
        body = 'AI 5。' * 110
        long_draft = {'title': source.title, 'body': body + '超'}
        for retry_body in (body, long_draft['body']):
            replies = [(long_draft, {}, 'test'), ({'title': source.title, 'body': retry_body}, {}, 'test'),
                       ({'highlights': ['AI'], 'review': '锐评'}, {}, 'test')]
            with (self.subTest(length=len(retry_body)),
                  patch.object(pipeline, 'enrich_articles_with_source_text', return_value=[source]),
                  patch.object(pipeline, 'request_deepseek_json', side_effect=replies) as request):
                args = ([(source, source.section)], '', [], '', '')
                if len(retry_body) == 550:
                    articles, _ = pipeline.generate_editorial_articles(*args)
                    self.assertEqual(articles[0].summary, body)
                    self.assertEqual(request.call_args.kwargs['task_name'], 'article_annotation')
                else:
                    with self.assertRaisesRegex(RuntimeError, '551 个字符'):
                        pipeline.generate_editorial_articles(*args)
                    self.assertEqual(request.call_count, 2)
                self.assertIn('精简至 550', request.call_args_list[1].kwargs['user_prompt'])

    def test_source_variants_combine_facts_even_at_candidate_limit(self):
        candidates = [SourceArticle('标题一', '事实一', 'https://example.org/repo'),
                      SourceArticle('标题二', '事实二', 'https://example.org/repo/?utm_source=x#docs')]
        source = SourceResult('id', 'name', 'rss', 'https://example.org', 'ok', articles=candidates)
        merged = merge_round_robin([source], maximum_candidates=1)
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0].summary.splitlines(), ['事实一', '事实二'])

    def test_merge_retains_primary_source_earliest_slot_and_independent_event(self):
        selected = [(pipeline.Article(f'标题{index}', f'事实{index}', f'https://example.org/{index}', section), section)
                    for index, section in enumerate(pipeline.SECTION_ORDER[:3])]
        merged = pipeline.merge_issue_groups(selected, [[3, 1]])
        self.assertEqual(len(merged), 2)
        self.assertEqual(merged[0][0].url, selected[2][0].url)
        self.assertEqual(merged[0][0].summary.splitlines(), ['事实2', '事实0'])
        self.assertEqual(merged[0][1], selected[0][1])
        self.assertEqual(merged[1], selected[1])
        for groups in [None, [[True, 2]], [[1, 4]], [[1, 1]], [[1, 2], [1, 3]]]:
            with self.assertRaises(ValueError):
                pipeline.merge_issue_groups(selected, groups)

    def test_verbatim_highlights_are_rendered_and_escaped(self):
        body = '比较 A&B 与 <模型>，A&B 更快。'
        article = pipeline.Article('标题', body, 'https://example.org/a', pipeline.SECTION_ORDER[0])
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'issue.html'
            for phrase, expected in [('A&B', 1), ('不存在', 0), ('', 0)]:
                article.highlight = phrase
                pipeline.render_html('2026-06-21', '2026-06-21', [article], output, '摘要')
                markup = output.read_text(encoding='utf-8')
                self.assertEqual(markup.count('data-role="news-highlight"'), expected)
                self.assertIn('&lt;模型&gt;', markup)
                if expected:
                    self.assertIn('>A&amp;B</strong>', markup)
                self.assertIn('技术创新中心 · <a href="mailto:TIC@lenovo.com"', markup)
        for invalid in [None, ['重点'], '字' * 29, '字']:
            self.assertEqual(pipeline.validated_highlights('字' * 50, invalid), [])

    def test_highlights_keep_primary_and_render_at_most_three_in_reading_order(self):
        body = '方法是使用 A&B，结论仅限于<样本>。' + '正文的其他部分。' * 8
        article = pipeline.Article('标题', body, 'https://example.org/a', pipeline.SECTION_ORDER[0])
        article.set_highlights({'highlights': ['<样本>', 'A&B', '正文的其他部分', '方法是使用']})
        self.assertEqual(article.highlights, ['<样本>', 'A&B', '正文的其他部分'])
        self.assertEqual(article.highlight, '<样本>')
        markup = pipeline.render_highlights(body, article.highlights)
        self.assertEqual(markup.count('data-role="news-highlight"'), 3)
        self.assertIn('A&amp;B</strong>，结论仅限于<strong ', markup)
        self.assertIn('>&lt;样本&gt;</strong>', markup)
        self.assertEqual(pipeline.validated_highlights(body, ['不是原文', 'A&B']), [])
        self.assertEqual(pipeline.validated_highlights(body, ['<样本>', '样本', 'A&B']), ['<样本>', 'A&B'])
        self.assertEqual(pipeline.validated_highlights('甲乙，丙丁。', ['甲乙', '丙丁']), ['甲乙'])

    def test_render_highlights_does_not_encode_quotes_as_numeric_entities(self):
        body = "让'大模型'和\"跑得动\"成为可能，A&B <模型> 更快。"
        article = pipeline.Article(
            '标题', body, 'https://example.org/a', pipeline.SECTION_ORDER[0], review="让'大模型'和\"跑得动\"成为可能"
        )
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'issue.html'
            pipeline.render_html('2026-12-14', '2026-12-14', [article], output, '摘要')
            markup = output.read_text(encoding='utf-8')

        self.assertNotIn('&#x', markup)
        self.assertIn("让'大模型'和\"跑得动\"成为可能", markup)
        self.assertIn('&lt;模型&gt;', markup)

    def test_article_image_replaces_generic_logo_rewrites_qbitai_and_skips_badges(self):
        qbitai_html = '''
        <html><head><meta property="og:image" content="https://www.qbitai.com/wp-content/uploads/imgs/qbitai-logo-1.png"></head>
        <body>
          <div class="article_info"><img src="https://i.qbitai.com/wp-content/uploads/2026/12/author.png"></div>
          <div class="article">
            <img class="avatar" src="https://i.qbitai.com/wp-content/uploads/2026/12/avatar.png">
            <img src="https://i.qbitai.com/wp-content/uploads/2026/12/chart.webp">
            <img src="https://i.qbitai.com/wp-content/uploads/2026/12/step5-bench.png">
          </div>
        </body></html>'''
        parser = pipeline.SourceTextParser()
        pipeline.extract_source_text(qbitai_html, parser)
        self.assertEqual(
            pipeline.select_article_image_url('https://www.qbitai.com/2026/12/999.html', parser.image, parser.body_images),
            'https://www.qbitai.com/wp-content/uploads/2026/12/step5-bench.png',
        )

        decoder_short = '''
        <html><head><meta property="og:image" content="https://the-decoder.com/wp-content/uploads/2026/02/mistral-logo-wall-1200x686.jpg"></head>
        <body><div class="entry-content"><div class="content-wrapper">
          <img src="https://the-decoder.com/wp-content/uploads/2026/12/clipstral-02-overview.jpg" width="1800" height="944">
        </div></div></body></html>'''
        parser = pipeline.SourceTextParser()
        pipeline.extract_source_text(decoder_short, parser)
        self.assertEqual(
            pipeline.select_article_image_url('https://the-decoder.com/clipstral/', parser.image, parser.body_images),
            'https://the-decoder.com/wp-content/uploads/2026/12/clipstral-02-overview.jpg',
        )

        self.assertEqual(
            pipeline.select_article_image_url(
                'https://the-decoder.com/kyber/',
                'https://the-decoder.com/wp-content/uploads/2026/12/nvidia_spacex_kyber.png',
                [{'src': 'https://the-decoder.com/wp-content/uploads/2026/12/inline.png'}],
            ),
            'https://the-decoder.com/wp-content/uploads/2026/12/nvidia_spacex_kyber.png',
        )
        badge_hex = 'https://img.shields.io/badge/license-MIT-blue.svg'.encode().hex()
        self.assertEqual(
            pipeline.select_article_image_url(
                'https://github.com/org/repo',
                'https://opengraph.githubassets.com/hash/org/repo',
                [{'src': f'https://camo.githubusercontent.com/abcd/{badge_hex}'}],
            ),
            '',
        )
