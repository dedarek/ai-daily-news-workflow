from urllib.parse import parse_qsl, urlencode, urlsplit


def email_image_url(url: str) -> str:
    parsed = urlsplit(url)
    if parsed.hostname not in ('techcrunch.com', 'www.techcrunch.com') or not parsed.path.startswith('/wp-content/uploads/'):
        return url
    query = [(name, value) for name, value in parse_qsl(parsed.query, keep_blank_values=True) if name != 'format']
    return parsed._replace(query=urlencode([*query, ('format', 'jpeg')], safe=',')).geturl()
