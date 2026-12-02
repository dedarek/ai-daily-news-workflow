import re
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit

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
