import html
import re

from emoji import replace_emoji


def section_label(label):
    return re.sub(r'商业\s*&\s*融资', '商业&融资', label)


def section_heading_html(label):
    return html.escape(label.removeprefix('🇨🇳 '))


def brief_text(text):
    return ' '.join(replace_emoji(text, replace='').split())


def group_brief(sections, brief):
    groups = {section_label(section): [] for section in sections}
    for item in brief:
        groups[section_label(item['section'])].append(dict(item, headline=brief_text(item['headline']),
                                                          detail=brief_text(item['detail'])))
    missing = [section for section, items in groups.items() if not items]
    if missing:
        raise ValueError('速览缺少正文栏目：' + '、'.join(missing))
    return groups
