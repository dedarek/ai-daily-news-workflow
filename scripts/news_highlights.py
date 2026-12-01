import html


FONT_STACK = "'PingFang SC','Microsoft YaHei','微软雅黑','Hiragino Sans GB','Helvetica Neue',Arial,sans-serif"


def validated_highlights(body: str, value: object) -> list[str]:
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        return []
    phrases = []
    for entry in value:
        phrase = entry.strip() if isinstance(entry, str) else ''
        if not 2 <= len(phrase) <= 28 or phrase not in body:
            return []
        phrases.append(phrase)
    phrases.sort(key=body.index)
    end = 0
    for phrase in phrases:
        start = body.index(phrase)
        if start < end:
            return []
        end = start + len(phrase)
    if len(phrases) > 1 and sum(map(len, phrases)) * 4 > len(body):
        return []
    return phrases


def render_highlights(body: str, value: object, primary: str = '') -> str:
    parts = []
    remaining = body
    phrases = validated_highlights(body, value)
    if phrases and primary not in phrases:
        primary = phrases[0]
    for phrase in phrases:
        before, _, remaining = remaining.partition(phrase)
        text = html.escape(phrase)
        if phrase == primary:
            marked = f'<strong data-role="news-highlight" style="font-weight:700;color:#111827;">{text}</strong>'
        else:
            marked = ('<span data-role="news-highlight" style="background-color:#FEF6D5;color:#1F2937;'
                      'font-weight:400;padding:1px 2px;border-radius:2px;'
                      f'-webkit-box-decoration-break:clone;box-decoration-break:clone;">{text}</span>')
        parts.extend([html.escape(before), marked])
    return ''.join(parts) + html.escape(remaining)
