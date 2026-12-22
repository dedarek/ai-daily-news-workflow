import hashlib
import io
import os
import re
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen

BODY_CONTAINER_CLASSES = {
    'article',
    'entry-content',
    'post-content',
    'article-content',
    'content-wrapper',
    'blog-content',
    'markdown-body',
}
EXCLUDED_CONTAINER_CLASSES = {
    'article_info',
    'article-sidebar',
    'sidebar',
    'person_box',
    'related-posts',
    'comments',
}
_GENERIC_PATH_RE = re.compile(
    r'(?:^|[/._-])(logo|logos|icon|icons|avatar|avatars|qrcode|favicon|brand|badge|emoji|spinner|placeholder)(?:$|[/._-]|[0-9])'
    r'|logo-wall|qbitai[-_]?(?:logo|icon)|arxiv-logo',
    re.I,
)

DEFAULT_IMAGE_BASE_URL = (
    'https://raw.githubusercontent.com/dedarek/ai-daily-news-workflow/gh-pages/images'
)
MAX_IMAGE_BYTES = 8 * 1024 * 1024
IMAGE_USER_AGENT = (
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
    'AppleWebKit/537.36 (KHTML, like Gecko) '
    'Chrome/131.0.0.0 Safari/537.36'
)


def _download_image_bytes(url: str) -> bytes:
    parsed = urlsplit(url)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('unsupported image URL')
    request = Request(url, headers={'User-Agent': IMAGE_USER_AGENT})
    with urlopen(request, timeout=20) as response:
        content_length = response.headers.get('Content-Length')
        if content_length:
            try:
                declared_size = int(content_length)
            except ValueError:
                declared_size = None
            if declared_size is not None and declared_size > MAX_IMAGE_BYTES:
                raise ValueError('image response exceeds 8MB limit')
        content = response.read(MAX_IMAGE_BYTES + 1)
    if len(content) > MAX_IMAGE_BYTES:
        raise ValueError('image response exceeds 8MB limit')
    return content


def _jpeg_bytes(image_bytes: bytes) -> bytes:
    from PIL import Image

    with Image.open(io.BytesIO(image_bytes)) as source:
        source.load()
        image = source.convert('RGB')
    if image.width > 1200:
        height = max(1, round(image.height * 1200 / image.width))
        resampling = getattr(Image, 'Resampling', Image).LANCZOS
        image = image.resize((1200, height), resampling)
    output = io.BytesIO()
    image.save(output, format='JPEG', quality=82)
    return output.getvalue()


def localize_article_images(
    articles,
    image_dir: Path,
    issue_date: str,
    base_url: str | None = None,
    download_bytes=None,
) -> None:
    """Download article images as dated JPEGs and rewrite successful URLs."""
    base = (base_url or os.environ.get('AI_DAILY_IMAGE_BASE_URL') or DEFAULT_IMAGE_BASE_URL).rstrip('/')
    if not base:
        base = DEFAULT_IMAGE_BASE_URL
    fetch = download_bytes or _download_image_bytes
    processed: dict[str, str | None] = {}

    for article in articles:
        original_url = getattr(article, 'image_url', '')
        if not original_url:
            continue
        if original_url in processed:
            if processed[original_url]:
                article.image_url = processed[original_url]
            continue

        filename = f'{hashlib.sha1(original_url.encode("utf-8")).hexdigest()[:16]}.jpg'
        image_path = image_dir / filename
        try:
            if not image_path.is_file() or image_path.stat().st_size == 0:
                image_dir.mkdir(parents=True, exist_ok=True)
                temporary_path = image_path.with_suffix('.jpg.tmp')
                try:
                    temporary_path.write_bytes(_jpeg_bytes(fetch(original_url)))
                    temporary_path.replace(image_path)
                finally:
                    temporary_path.unlink(missing_ok=True)
            hosted_url = f'{base}/{issue_date}/{filename}'
            processed[original_url] = hosted_url
            article.image_url = hosted_url
        except Exception as exc:
            processed[original_url] = None
            image_hash = hashlib.sha1(original_url.encode('utf-8')).hexdigest()[:16]
            print(
                f'WARN image_localization_failed date={issue_date} image_sha1={image_hash} '
                f'error={type(exc).__name__}',
                flush=True,
            )


def email_image_url(url: str) -> str:
    parsed = urlsplit(url)
    if parsed.hostname == 'i.qbitai.com' and parsed.path.startswith('/wp-content/uploads/'):
        return parsed._replace(scheme='https', netloc='www.qbitai.com').geturl()
    if parsed.hostname not in ('techcrunch.com', 'www.techcrunch.com') or not parsed.path.startswith('/wp-content/uploads/'):
        return url
    query = [(name, value) for name, value in parse_qsl(parsed.query, keep_blank_values=True) if name != 'format']
    return parsed._replace(query=urlencode([*query, ('format', 'jpeg')], safe=',')).geturl()


def _normalized_https_url(page_url: str, raw_url: str) -> str:
    candidate = email_image_url(urljoin(page_url, raw_url.strip()))
    parsed = urlsplit(candidate)
    if parsed.scheme == 'http' and parsed.hostname in ('www.qbitai.com', 'qbitai.com') and parsed.path.startswith('/wp-content/uploads/'):
        parsed = parsed._replace(scheme='https', netloc='www.qbitai.com')
        candidate = parsed.geturl()
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password:
        return ''
    lower_path = parsed.path.lower()
    if lower_path.endswith(('.svg', '.webp', '.ico', '.avif')):
        return ''
    return candidate


def _is_camo_badge(parsed) -> bool:
    if parsed.hostname != 'camo.githubusercontent.com':
        return False
    tail = parsed.path.rsplit('/', 1)[-1]
    try:
        decoded = bytes.fromhex(tail).decode('utf-8', errors='ignore').lower()
    except ValueError:
        return False
    return decoded.endswith(('.svg', '.webp', '.ico', '.avif')) or bool(_GENERIC_PATH_RE.search(decoded)) or 'shields.io' in decoded


def is_generic_image_url(url: str) -> bool:
    parsed = urlsplit(url)
    if not parsed.hostname:
        return True
    if parsed.hostname == 'opengraph.githubassets.com' or _is_camo_badge(parsed):
        return True
    return bool(_GENERIC_PATH_RE.search(parsed.path))


def _small_dimension(attrs: dict[str, str | None]) -> bool:
    for key in ('width', 'height'):
        raw = (attrs.get(key) or '').strip().rstrip('px')
        if raw.isdigit() and int(raw) < 200:
            return True
    return False


def usable_body_image_url(page_url: str, attrs: dict[str, str | None]) -> str:
    classes = (attrs.get('class') or '').lower()
    if any(token in classes for token in ('avatar', 'emoji', 'wp-smiley', 'custom-logo', 'site-logo', 'attachment-thumbnail', 'size-thumbnail')):
        return ''
    if _small_dimension(attrs):
        return ''
    raw_src = (attrs.get('src') or attrs.get('data-src') or attrs.get('data-original') or '').strip()
    if not raw_src or raw_src.startswith('data:'):
        return ''
    candidate = _normalized_https_url(page_url, raw_src)
    if not candidate or is_generic_image_url(candidate):
        return ''
    return candidate


def select_article_image_url(page_url: str, meta_image: str, body_images: list[dict[str, str | None]]) -> str:
    normalized_meta = _normalized_https_url(page_url, meta_image) if meta_image else ''
    valid_body = [url for attrs in body_images if (url := usable_body_image_url(page_url, attrs))]
    if valid_body and (not normalized_meta or is_generic_image_url(normalized_meta)):
        return valid_body[0]
    if normalized_meta and not is_generic_image_url(normalized_meta):
        return normalized_meta
    return valid_body[0] if valid_body else ''
