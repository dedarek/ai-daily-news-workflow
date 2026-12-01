import html


FONT_STACK = "'PingFang SC','Microsoft YaHei','微软雅黑','Hiragino Sans GB','Helvetica Neue',Arial,sans-serif"


def validated_highlights(body: str, value: object) -> list[str]:
    if isinstance(value, list) and value:
        value = value[0]
    phrase = value.strip() if isinstance(value, str) else ''
    return [phrase] if 2 <= len(phrase) <= 28 and phrase in body else []


def render_highlights(body: str, value: object) -> str:
    parts = []
    remaining = body
    for phrase in validated_highlights(body, value):
        before, _, remaining = remaining.partition(phrase)
        text = html.escape(phrase)
        marked = f'<strong data-role="news-highlight" style="font-weight:700;">{text}</strong>'
        parts.extend([html.escape(before), marked])
    return ''.join(parts) + html.escape(remaining)
