def group_brief(sections, brief):
    groups = {section: [] for section in sections}
    for item in brief:
        groups[item['section']].append(item)
    missing = [section for section, items in groups.items() if not items]
    if missing:
        raise ValueError('速览缺少正文栏目：' + '、'.join(missing))
    return groups
