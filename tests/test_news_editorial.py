import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import run_live_pipeline as pipeline


class EditorialTests(unittest.TestCase):
    def test_only_one_verbatim_phrase_is_rendered_and_escaped(self):
        body = '比较 A&B 与 <模型>，A&B 更快。'
        article = pipeline.Article('标题', body, 'https://example.org/a', pipeline.SECTION_ORDER[0])
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'issue.html'
            for phrase, expected in [('A&B', 1), ('不存在', 0), ('', 0)]:
                article.highlight = phrase
                pipeline.render_html('2026-06-21', '2026-06-21', [article], output, '摘要')
                markup = output.read_text(encoding='utf-8')
                self.assertEqual(markup.count('<mark '), expected)
                self.assertIn('&lt;模型&gt;', markup)
                if expected:
                    self.assertIn('>A&amp;B</mark>', markup)
        for invalid in [None, ['重点'], '字' * 29, '字']:
            self.assertEqual(pipeline.validated_highlight('字' * 50, invalid), '')
