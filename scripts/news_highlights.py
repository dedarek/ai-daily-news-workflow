def escape_text(value: str) -> str:
    # HTML text nodes do not require quote escaping; the quality gate forbids &#x entities.
    return value.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


FONT_STACK = "'PingFang SC','Microsoft YaHei','微软雅黑','Hiragino Sans GB','Helvetica Neue',Arial,sans-serif"


def validated_highlights(body: str, value: object) -> list[str]:
    candidates = value if isinstance(value, list) else [value]
    phrases = []
    spans = []
    for candidate in candidates[:3]:
        phrase = candidate.strip() if isinstance(candidate, str) else ''
        start = body.find(phrase)
        end = start + len(phrase)
        if not 2 <= len(phrase) <= 28 or start < 0:
            return []
        if any(start < right and left < end for left, right in spans):
            continue
        if phrases and 4 * (sum(map(len, phrases)) + len(phrase)) > len(body):
            continue
        phrases.append(phrase)
        spans.append((start, end))
    return phrases


def render_highlights(body: str, value: object) -> str:
    parts = []
    remaining = body
    for phrase in sorted(validated_highlights(body, value), key=body.index):
        before, _, remaining = remaining.partition(phrase)
        text = escape_text(phrase)
        marked = f'<strong data-role="news-highlight" style="font-weight:700;">{text}</strong>'
        parts.extend([escape_text(before), marked])
    return ''.join(parts) + escape_text(remaining)
