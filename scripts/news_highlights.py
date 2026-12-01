import html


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


def render_highlights(body: str, value: object, style: str) -> str:
    parts = []
    remaining = body
    for phrase in validated_highlights(body, value):
        before, _, remaining = remaining.partition(phrase)
        parts.extend([html.escape(before), f'<mark style="{style}">{html.escape(phrase)}</mark>'])
    return ''.join(parts) + html.escape(remaining)
