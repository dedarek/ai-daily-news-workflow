import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / 'skill' / 'scripts'))

import send_all


class SendAllInlineImageTests(unittest.TestCase):
    def test_hosted_image_is_rewritten_and_attached_once_inside_related(self):
        issue_date = '2026-12-24'
        filename = '0123456789abcdef.jpg'
        image_bytes = b'\xff\xd8fake-jpeg-data\xff\xd9'
        with tempfile.TemporaryDirectory() as temp_dir:
            artifact_dir = Path(temp_dir)
            image_path = artifact_dir / 'images' / issue_date / filename
            image_path.parent.mkdir(parents=True)
            image_path.write_bytes(image_bytes)
            media_path = artifact_dir / 'daily-news.mp3'
            media_path.write_bytes(b'test-audio')
            cdn_url = f'https://cdn.jsdelivr.net/gh/dedarek/ai-daily-news-workflow@gh-pages/images/{issue_date}/{filename}'
            raw_url = f'https://raw.githubusercontent.com/dedarek/ai-daily-news-workflow/gh-pages/images/{issue_date}/{filename}'
            html = f'<html><body><img src="{cdn_url}"><img src=\'{raw_url}\'></body></html>'

            message = send_all.build_message(
                issue_date, 'bot@example.com', 'user@example.com', html,
                media_path, 'audio', artifact_dir=artifact_dir,
            )

        self.assertEqual(message.get_content_type(), 'multipart/mixed')
        mixed_parts = message.get_payload()
        self.assertEqual([part.get_content_type() for part in mixed_parts], [
            'multipart/related', 'multipart/mixed',
        ])
        media_container = mixed_parts[1]
        media_parts = media_container.get_payload()
        self.assertEqual(len(media_parts), 1)
        self.assertEqual(media_parts[0].get_content_type(), 'audio/mpeg')
        self.assertEqual(media_parts[0].get_content_disposition(), 'attachment')

        related = mixed_parts[0]
        related_parts = related.get_payload()
        self.assertEqual([part.get_content_type() for part in related_parts], [
            'multipart/alternative', 'image/jpeg',
        ])
        alternative = related_parts[0]
        html_part = next(part for part in alternative.get_payload() if part.get_content_type() == 'text/html')
        rewritten_html = html_part.get_payload(decode=True).decode('utf-8')
        image_part = related_parts[1]
        content_id = image_part['Content-ID'].strip('<>')
        self.assertEqual(rewritten_html.count(f'cid:{content_id}'), 2)
        self.assertNotIn(cdn_url, rewritten_html)
        self.assertNotIn(raw_url, rewritten_html)
        self.assertEqual(image_part.get_content_type(), 'image/jpeg')
        self.assertEqual(image_part.get_content_disposition(), 'inline')
        self.assertEqual(image_part.get_payload(decode=True), image_bytes)

    def test_missing_hosted_image_keeps_original_url_and_warns(self):
        issue_date = '2026-12-24'
        url = f'https://cdn.jsdelivr.net/gh/dedarek/ai-daily-news-workflow@gh-pages/images/{issue_date}/missing.jpg'
        html = f'<html><body><img src="{url}"></body></html>'
        with tempfile.TemporaryDirectory() as temp_dir:
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                message = send_all.build_message(
                    issue_date, 'bot@example.com', 'user@example.com', html,
                    None, 'audio', artifact_dir=Path(temp_dir),
                )

        self.assertEqual(message.get_content_type(), 'multipart/mixed')
        self.assertEqual([part.get_content_type() for part in message.get_payload()], ['multipart/alternative'])
        html_part = next(part for part in message.walk() if part.get_content_type() == 'text/html')
        self.assertIn(url, html_part.get_payload(decode=True).decode('utf-8'))
        self.assertIn('WARN inline_image_unavailable', stderr.getvalue())

    def test_no_hosted_images_preserves_original_structure_and_external_src(self):
        external_url = 'https://images.example.test/photo.jpg'
        html = f'<html><body><img src="{external_url}"><p>hello</p></body></html>'
        with tempfile.TemporaryDirectory() as temp_dir:
            message = send_all.build_message(
                '2026-12-24', 'bot@example.com', 'user@example.com', html,
                None, 'audio', artifact_dir=Path(temp_dir),
            )

        self.assertEqual(message.get_content_type(), 'multipart/mixed')
        self.assertEqual([part.get_content_type() for part in message.get_payload()], ['multipart/alternative'])
        alternative = message.get_payload()[0]
        self.assertEqual([part.get_content_type() for part in alternative.get_payload()], ['text/plain', 'text/html'])
        html_part = alternative.get_payload()[1]
        self.assertIn(external_url, html_part.get_payload(decode=True).decode('utf-8'))


if __name__ == '__main__':
    unittest.main()
