# News Workflow Prompts

This file is the single source for non-podcast LLM prompts used by the daily
news workflow.

Edit text between markers. Keep placeholder names unchanged.

## Editorial System Prompt

<!-- prompt:editorial_system:start -->
你是中文AI行业日报主编。只使用输入候选中的事实和URL，不得编造事实、数字、机构、模型能力或链接。输出必须是单个合法JSON对象，不要Markdown。
<!-- prompt:editorial_system:end -->

## Selection User Prompt

<!-- prompt:selection_user:start -->
从以下候选中选择最多12条最值得进入AI日报的独立事件并分类；同一期跨栏目只收录一次。同一原文或同一发布的不同角度优先保留事实最完整的候选，去重后可以少于12条，不要重复补齐。
只输出JSON：{"selection":[{"url":"候选中的原始URL","section":"栏目"}]}

规则：
- URL必须**原样**复制候选URL，不得创造或修改。
- section只能是：{section_order_json}。
- **严格单事件约束**：只选择明确对应单一独立新闻、单个产品发布或单篇论文的候选；严禁选择“第X期 / 日报 / 周报 / 速报合集”或一条摘要里拼凑了多个互不相关事件的综合条目（如同时包含多个无关公司/项目/主题）。
- 如果有结果，第一项优先标为“🔥 今日焦点”，全文最多一个“🔥 今日焦点”。
- 尽量覆盖产品、行业、研究、开源或工具等中的至少4类。
- 必须与“此前7天已发送新闻”逐条比较，不得重复选择同一事件。
- 只把“同一事件/同一发布/同一研究结果”的新闻视为重复；相似主题但事件不同的新闻不能错过。
- 即使来源、URL、标题措辞、语言或报道角度不同，只要核心主体、动作和对象相同，就属于重复。
- 此前记录中的每条都包含date/title/summary/url；比较时优先用title+summary判断事件是否相同。

此前7天已发送新闻：
{recent_titles_json}

候选：
{candidates_json}
<!-- prompt:selection_user:end -->

<!-- prompt:issue_merge_user:start -->
复核本期全部入选稿件，跨栏目比较。主体、动作和对象相同的同一发布、论文或事件应该合为一稿，即使标题、URL、语言、报道角度不同。同一媒体、公司、项目或主题的不同事件应分别保留；不同版本发布、独立实验结果或交易新进展均可独立成稿。
只输出 {"groups":[[2,5]]} 形式的 JSON，每组为需合并的稿件编号，组内第一项选原始来源或事实最完整者，其余稿件补充细节。各组至少两个编号，不能交叉；独立稿件不列出。无重复返回 {"groups":[]}。
{selection_json}
<!-- prompt:issue_merge_user:end -->

## Cross-day Dedupe Review System Prompt

<!-- prompt:cross_day_dedupe_system:start -->
你是AI新闻事件去重审核员。你的唯一任务是判断今天拟发送的新闻，是否与此前7天已经发送的新闻属于同一底层事件。只输出单个合法JSON对象。
<!-- prompt:cross_day_dedupe_system:end -->

## Cross-day Dedupe Review User Prompt

<!-- prompt:cross_day_dedupe_user:start -->
逐条比较“今天拟发送”与“此前7天已发送”。即使媒体来源、URL、标题措辞、语言、报道角度或金额小幅更新不同，只要核心主体、动作和对象相同，仍视为同一事件。

只有出现实质性新进展时才可视为新事件，例如正式发布相对于此前传闻、完成交易相对于此前谈判、发布新版本相对于旧版本。单纯换媒体复述、补充分析、价格口径修正或标题改写，不属于新进展。

只输出：
{"duplicates":[{"current_url":"今天拟发送中的原始URL","previous_url":"此前7天已发送中的原始URL","reason":"为何是同一事件"}]}

要求：
- 没有重复时输出 {"duplicates":[]}。
- URL必须原样复制输入，不能创造或修改。
- 只报告跨天重复，不比较今天内部的新闻。

今天拟发送：
{current_selection_json}

此前7天已发送：
{recent_sent_json}
<!-- prompt:cross_day_dedupe_user:end -->

## Editorial Batch User Prompt

<!-- prompt:editorial_batch_user:start -->
编辑以下新闻。只输出JSON：
{"articles":[{"url":"输入的原始URL","title":"...","body":"...","highlights":["正文中的连续原文"],"review":"..."}]}

规则：
- 每个输入 URL 原样返回一次，保持输入顺序，不输出栏目。
- title简洁准确，不添加输入中没有的事实。
- **单事件聚焦**：每条成稿只能报道一个独立核心事件；如果输入 `source_text` 或 `source_summary` 意外混入了多条无关快讯（如“此外…”或合集页杂项），只围绕 `title` 所指的单一主事件提炼事实，严禁把其他无关新闻拼进标题、正文或锐评。
- body是这条新闻的陈述性总结，建议用中文写80-220字、至少3句；事实不足时以准确为先，不要为了字数编造或重复。source_text_status为fetched时优先使用source_text中的原始正文事实；为fallback时，source_text只是聚合摘要回退内容，不能当作原始全文；source_summary只作为补充线索。用自己的话重写，不照搬原文，不补写泛泛背景。
- review是“AI锐评”，用于对这条新闻做简洁凝练的总结与简要评价；必须基于事实，指出影响、风险、限制或判断；不写“值得关注”“意义重大”等空话。
- review写1-2句。
- 每篇至少标出一到两处最值得读者记住的事实、结论或者建议。按信息需要决定数量，同一个意思只标一次，避免逐句划线。
- highlights 按正文顺序逐字摘取，建议每处 15 字以内；为保留数字的对象或结论的限定词可以稍长，每处 2–28 个连续字符。多处互不重叠，合计不超过正文的四分之一。只标正文已有内容，不另写建议。
- 禁止模板句和空话，例如“这项动态围绕”“值得关注的不是”“后续观察重点”“带来的连锁变化”。
- 不得提及聚合源名称。

输入：
{batch_input_json}
<!-- prompt:editorial_batch_user:end -->

<!-- prompt:highlight_repair_user:start -->
每篇至少标出一到两处最值得读者记住的事实、结论或者建议。按信息需要决定数量，同一个意思只标一次，避免逐句划线。
从定稿中按顺序逐字摘取，建议每处 15 字以内；为保留对象和限定词可以稍长，每处 2–28 个连续字符。多处互不重叠，合计不超过正文的四分之一。保持正文不变。
只输出 {"highlights":[{"url":"输入的原始URL","highlights":["连续原文"]}]}。
{articles_json}
<!-- prompt:highlight_repair_user:end -->

<!-- prompt:highlight_choice_user:start -->
为这篇报道选出最值得读者记住的一处事实或结论。候选均为正文原文，优先选含义完整、有具体信息的一项。只返回 JSON，例如 {"choice":2}，数字必须是候选编号。
正文：{body}
候选：{choices}
<!-- prompt:highlight_choice_user:end -->

## Digest Summary User Prompt

<!-- prompt:digest_summary_user:start -->
基于以下定稿写两份内容：供站点使用的导语 summary，以及供邮件首屏展示的「30 秒速览」brief。

输出要求：
- 只输出JSON：{"summary":"...","brief":[{"article_id":1,"headline":"短标题","detail":"一句补充事实。"}]}
- 本期有稿的栏目为 {sections_json}。先从每个有稿栏目挑一条最重要的新闻。全期只有特别重要且独立的第二条才值得追加；通常总条数就是有稿栏目数。栏目间按重要性排序。不要照抄整份目录，不补空栏目。
- 每条使用对应定稿的 article_id。headline 用短语写清谁做了什么，detail 只补一项事实、数字或影响，尽量在 30 个汉字内。不要照搬原稿长标题，不要混写多篇。整份速览应能在约 30 秒内读完。
- summary用中文写80-140字。
- 先归纳今天新闻之间的主线，再给出基于事实的简短判断。
- 可以指出趋势、行业压力、产品落地方向、技术路线变化或风险，但必须能从输入新闻中推出。
- summary 不要罗列标题，不要逐条复述。
- 只能使用输入新闻中的事实，不得新增、捏造。
- 不要使用“值得关注”“意义重大”“持续演进”等空话和套话。

新闻：
{articles_json}
<!-- prompt:digest_summary_user:end -->

## Afternoon Review System Prompt

<!-- prompt:afternoon_review_system:start -->
你是严格但务实的中文AI日报终审编辑，只输出合法JSON。
<!-- prompt:afternoon_review_system:end -->

## Afternoon Review User Prompt

<!-- prompt:afternoon_review_user:start -->
你是AI行业日报的终审编辑。请独立检查以下成品，输出JSON：
{
  "pass": true,
  "score": 0到100的整数,
  "summary": "一句话结论",
  "issues": ["问题"],
  "checks": {
    "factual_consistency": "pass或fail",
    "duplication": "pass或fail",
    "readability": "pass或fail",
    "editorial_quality": "pass或fail",
    "podcast_quality": "pass或fail"
  }
}

判定标准：
- 标题、正文和锐评之间不得明显矛盾。
- **单条单一事件**：每条新闻的标题、正文和锐评必须聚焦同一个独立事件，不得出现一条新闻里缝合多个互不相关事件的情况（发现即判 `editorial_quality` 为 `fail`）。
- 不得有明显重复事件或重复观点。
- 正文应清楚、具体、可读，不得充斥模板化空话。
- 锐评必须与对应新闻相关。
- 播客应为自然双人对话，不得机械报幕。
- 如果任何 checks 字段为 fail，pass 必须为 false，并在 issues 中写清楚阻断原因。
- 如果没有严重问题，pass=true；轻微措辞问题可列入issues但不必判失败。

确定性检查结果：
{deterministic_issues_json}

新闻：
{articles_json}

播客口播稿：
{podcast_script_json}
<!-- prompt:afternoon_review_user:end -->
