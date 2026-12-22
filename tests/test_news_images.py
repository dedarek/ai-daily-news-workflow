import hashlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / 'scripts'))

import build_content_site
from news_images import DEFAULT_IMAGE_BASE_URL, email_image_url, localize_article_images


class NewsImageLocalizationTests(unittest.TestCase):
    def webp_bytes(self, size=(1600, 900)) -> bytes:
        buffer = io.BytesIO()
        Image.new('RGBA', size, (20, 80, 140, 180)).save(buffer, format='WEBP')
        return buffer.getvalue()

    def test_webp_is_localized_as_resized_jpeg_and_duplicate_url_downloads_once(self):
        original_url = 'https://images.example.test/photo.webp?width=1600'
        issue_date = '2026-12-20'
        articles = [SimpleNamespace(image_url=original_url), SimpleNamespace(image_url=original_url)]
        payload = self.webp_bytes()
        download_calls = []

        def download(url):
            download_calls.append(url)
            return payload

        with tempfile.TemporaryDirectory() as temp_dir:
            image_dir = Path(temp_dir) / 'images' / issue_date
            localize_article_images(
                articles,
                image_dir,
                issue_date,
                base_url='https://assets.example.test/images/',
                download_bytes=download,
            )
            filename = f'{hashlib.sha1(original_url.encode()).hexdigest()[:16]}.jpg'
            expected_url = f'https://assets.example.test/images/{issue_date}/{filename}'
            self.assertEqual([article.image_url for article in articles], [expected_url, expected_url])
            self.assertEqual(download_calls, [original_url])
            with Image.open(image_dir / filename) as localized:
                self.assertEqual(localized.format, 'JPEG')
                self.assertEqual(localized.mode, 'RGB')
                self.assertEqual(localized.size, (1200, 675))
            self.assertEqual(email_image_url(expected_url), expected_url)
            default_hosted_url = f'{DEFAULT_IMAGE_BASE_URL}/{issue_date}/{filename}'
            self.assertEqual(email_image_url(default_hosted_url), default_hosted_url)

    def test_download_failure_keeps_original_url(self):
        original_url = 'https://images.example.test/missing.png'
        article = SimpleNamespace(image_url=original_url)
        calls = []

        def fail_download(url):
            calls.append(url)
            raise OSError('network unavailable')

        with tempfile.TemporaryDirectory() as temp_dir:
            localize_article_images(
                [article], Path(temp_dir) / '2026-12-20', '2026-12-20', download_bytes=fail_download
            )

        self.assertEqual(article.image_url, original_url)
        self.assertEqual(calls, [original_url])

    def test_sync_copies_issue_images_and_only_removes_dates_over_30_days_old(self):
        issue_date = '2026-12-20'
        with tempfile.TemporaryDirectory() as temp_dir:
            dist = Path(temp_dir) / 'dist'
            site = Path(temp_dir) / 'site'
            (dist / 'images' / issue_date).mkdir(parents=True)
            (dist / 'images' / issue_date / 'new.jpg').write_bytes(b'jpeg')
            image_root = site / 'images'
            for name in ('2026-11-19', '2026-11-20', '2026-12-20', 'not-a-date'):
                (image_root / name).mkdir(parents=True, exist_ok=True)
                (image_root / name / 'keep.txt').write_text('existing', encoding='utf-8')

            build_content_site.sync_issue_images(dist, site, issue_date)

            self.assertFalse((image_root / '2026-11-19').exists())
            self.assertTrue((image_root / '2026-11-20' / 'keep.txt').exists())
            self.assertTrue((image_root / '2026-12-20' / 'keep.txt').exists())
            self.assertTrue((image_root / 'not-a-date' / 'keep.txt').exists())
            self.assertEqual((image_root / issue_date / 'new.jpg').read_bytes(), b'jpeg')


if __name__ == '__main__':
    unittest.main()
