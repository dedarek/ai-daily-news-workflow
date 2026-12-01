#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import html
import io
import json
import math
import random
import re
import shutil
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from lunar_python import Solar
from lunar_python.util import HolidayUtil
from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / 'scripts'))
from news_highlights import FONT_STACK, render_highlights

SAMPLE_PATH = REPO_ROOT / 'skill' / 'samples' / '2026-06-21.html'
OUT_DIR = REPO_ROOT / 'docs' / 'ui-previews'
ASSET_DIR = OUT_DIR / 'assets'

MONO_STACK = "'SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace"
NUM_STACK = "'Helvetica Neue',Arial,sans-serif"

SUMMARY_BULLETS = [
    ('🔥 今日焦点', 'Midjourney 押注 60 秒全身超声扫描仪', '跳出文生图内卷，切入无辐射体检硬件与稀缺真实医疗数据入口。'),
    ('🚀 产品发布', 'VLC 作者推出机器人低延迟传输层 Kyber', '将流媒体时延控制经验迁入远程机器人，补齐实时动作闭环基础设施。'),
    ('💼 行业动态', '埃森哲下调指引，股价一度重挫约 18%', '企业客户自用生成式 AI 压缩交付成本，传统人力咨询高毛利模式承压。'),
    ('📜 政策 & 监管', '挪威新学期对小学生基本禁用生成式 AI', '校园 AI 从概念争论转向按年龄分层限制与教师主导的责任边界。'),
    ('💡 前沿研究', 'Gemma3-4B 借显式坐标框推理追平 27B 模型', '《Thinking with Visual Grounding》将中间推理步骤与图像证据强绑定。'),
    ('🔓 开源热榜', 'Kilo Code 开源多端协同 Coding Agent 平台', '打通 IDE、CLI 与云端评审链路，竞争重心从单点补全转向完整工程底座。'),
]

SEC_PALETTE = {
    '🔥 今日焦点': ('焦点', '#DC2626', '#FEF2F2', '#FECACA'),
    '🚀 产品发布': ('产品', '#2563EB', '#EFF6FF', '#BFDBFE'),
    '💼 行业动态': ('行业', '#0F766E', '#F0FDFA', '#99F6E4'),
    '📜 政策 & 监管': ('监管', '#7C3AED', '#F5F3FF', '#DDD6FE'),
    '💡 前沿研究': ('研究', '#0284C7', '#F0F9FF', '#BAE6FD'),
    '🔓 开源热榜': ('开源', '#059669', '#ECFDF5', '#A7F3D0'),
    '🤖 Agent & 工具': ('智能体', '#4F46E5', '#EEF2FF', '#C7D2FE'),
}

SWISS_PALETTE = {
    '🔥 今日焦点': ('FOCUS', '今日焦点', '#FF3B30', '#FFF1F0', '#FFE8E6', '#FECDD3'),
    '🚀 产品发布': ('SHIP', '产品发布', '#0052FF', '#EEF4FF', '#E4EEFF', '#BFDBFE'),
    '💼 行业动态': ('MARKET', '行业动态', '#0F766E', '#F0FDFA', '#DCFCE7', '#99F6E4'),
    '📜 政策 & 监管': ('POLICY', '政策监管', '#6D28D9', '#F5F3FF', '#EDE9FE', '#DDD6FE'),
    '💡 前沿研究': ('PAPER', '前沿研究', '#0284C7', '#F0F9FF', '#E0F2FE', '#BAE6FD'),
    '🔓 开源热榜': ('OSS', '开源热榜', '#059669', '#ECFDF5', '#DDF7EC', '#A7F3D0'),
    '🤖 Agent & 工具': ('AGENT', '智能工具', '#4338CA', '#EEF2FF', '#E2E8FF', '#C7D2FE'),
}


def load_font(size: int, bold: bool = False):
    candidates = [
        'C:/Windows/Fonts/msyhbd.ttc' if bold else 'C:/Windows/Fonts/msyh.ttc',
        'C:/Windows/Fonts/segoeuib.ttf' if bold else 'C:/Windows/Fonts/segoeui.ttf',
        'C:/Windows/Fonts/arialbd.ttf' if bold else 'C:/Windows/Fonts/arial.ttf',
    ]
    for fp in candidates:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def make_aligned_banners() -> None:
    """生成统一宽画幅比例 (1248x430) 的高质感宽幅配图，确保全篇左右边缘 100% 刀切般严整对齐"""
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    w, h = 1248, 430

    # 1. Hero banner: Midjourney Ultrasound
    img = Image.new('RGB', (w, h), '#0F172A')
    d = ImageDraw.Draw(img)
    for x in range(0, w, 48):
        d.line([(x, 0), (x, h)], fill='#1E293B', width=1)
    for y in range(0, h, 48):
        d.line([(0, y), (w, y)], fill='#1E293B', width=1)
    cx, cy = 940, 215
    for idx, r in enumerate([168, 130, 92, 54]):
        col = ['#1D4ED8', '#0284C7', '#06B6D4', '#38BDF8'][idx]
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=3)
    d.polygon([(cx, cy), (cx + 158, cy - 76), (cx + 158, cy + 76)], fill='#0C4A6E')
    d.ellipse([cx - 168, cy - 168, cx + 168, cy + 168], outline='#38BDF8', width=4)
    d.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], fill='#EF4444')

    d.rounded_rectangle([52, 48, 650, 382], radius=16, fill='#162238', outline='#334155', width=2)
    d.rounded_rectangle([78, 76, 232, 110], radius=6, fill='#DC2626')
    d.text((92, 82), '今日头号焦点', fill='#FFFFFF', font=load_font(16, True))
    d.text((78, 130), '60 秒全身无辐射超声环形阵列', fill='#F8FAFC', font=load_font(34, True))
    d.text((78, 184), '水介质耦合 · 环形声学芯片 · 旧金山首店瞄准 2027', fill='#94A3B8', font=load_font(20, False))
    for i in range(34):
        bx = 80 + i * 15
        bh = int(26 + 22 * abs(math.sin(i * 0.42)))
        d.rectangle([bx, 286 - bh, bx + 9, 286 + bh], fill='#38BDF8' if i % 3 else '#818CF8')
    d.text((78, 336), 'Midjourney Medical Lab  ·  Real-World Imaging Entry', fill='#64748B', font=load_font(16, False))
    img.save(ASSET_DIR / 'wide-ultrasound.jpg', quality=90)

    # 2. Wide Banner 2: Kyber Robotics Low-Latency
    img = Image.new('RGB', (w, h), '#F0F6FF')
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([36, 34, w - 36, h - 34], radius=18, fill='#FFFFFF', outline='#BFDBFE', width=2)
    d.rounded_rectangle([72, 68, 238, 102], radius=6, fill='#DBEAFE')
    d.text((88, 74), '低延迟远程控制架构', fill='#1D4ED8', font=load_font(16, True))
    d.text((72, 122), 'Kyber：把流媒体抗抖动技术迁入机器人闭环', fill='#0F172A', font=load_font(30, True))
    d.text((72, 174), 'VLC 核心作者操刀 · 解决无人机与具身设备跨网毫秒级同步难题', fill='#64748B', font=load_font(19, False))
    # Clean pipeline diagram
    nodes = [('远程操作台', '#EFF6FF', '#2563EB', 72), ('Kyber 实时传输层', '#1E40AF', '#FFFFFF', 460), ('机器人执行端', '#ECFDF5', '#059669', 880)]
    d.line([(292, 294), (880, 294)], fill='#93C5FD', width=5)
    for label, bg, fg, nx in nodes:
        nw = 290 if nx == 460 else 230
        d.rounded_rectangle([nx, 252, nx + nw, 336], radius=12, fill=bg, outline='#93C5FD' if bg != '#1E40AF' else '#1E40AF', width=2)
        d.text((nx + 34, 281), label, fill=fg, font=load_font(22, True))
    img.save(ASSET_DIR / 'wide-kyber.jpg', quality=90)

    # 3. Wide Banner 3: Visual Grounding Paper
    img = Image.new('RGB', (w, h), '#FFFBEB')
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([36, 34, w - 36, h - 34], radius=18, fill='#FFFFFF', outline='#FDE68A', width=2)
    d.rounded_rectangle([72, 68, 252, 102], radius=6, fill='#FEF3C7')
    d.text((88, 74), 'arXiv 视觉推理新范式', fill='#B45309', font=load_font(16, True))
    d.text((72, 124), 'Thinking with Visual Grounding：指图说话', fill='#0F172A', font=load_font(30, True))
    d.text((72, 178), '中间推理显式绑定坐标框  ·  4B 模型越级追平 27B 空间推理表现', fill='#64748B', font=load_font(19, False))
    d.rounded_rectangle([72, 236, 620, 342], radius=10, fill='#F8FAFC', outline='#E2E8F0', width=2)
    d.text((96, 260), '传统 VLM：只输出看似合理的文字解释，无法验证它看没看对位置', fill='#64748B', font=load_font(17, False))
    d.text((96, 296), '视觉接地：每步推理输出 [Box / Point] 证据坐标 + 强化学习对齐奖励', fill='#0F172A', font=load_font(17, True))
    # Right visual box demo
    d.rounded_rectangle([700, 74, 1164, 342], radius=12, fill='#F8FAFC', outline='#CBD5E1', width=2)
    d.rectangle([740, 106, 885, 250], outline='#DC2626', width=4)
    d.rounded_rectangle([740, 82, 845, 106], radius=4, fill='#DC2626')
    d.text((750, 85), '目标 A [0.98]', fill='#FFFFFF', font=load_font(14, True))
    d.rectangle([935, 145, 1115, 305], outline='#2563EB', width=4)
    d.rounded_rectangle([935, 121, 1040, 145], radius=4, fill='#2563EB')
    d.text((945, 124), '目标 B [0.95]', fill='#FFFFFF', font=load_font(14, True))
    img.save(ASSET_DIR / 'wide-grounding.jpg', quality=90)

    # 4. Wide Banner 4: Kilo Code Open Source Platform
    img = Image.new('RGB', (w, h), '#ECFDF5')
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([36, 34, w - 36, h - 34], radius=18, fill='#0F172A')
    d.rounded_rectangle([74, 68, 224, 102], radius=6, fill='#059669')
    d.text((90, 74), 'GitHub 开源热榜', fill='#FFFFFF', font=load_font(16, True))
    d.text((74, 126), 'Kilo-Org / kilocode', fill='#F8FAFC', font=load_font(36, True))
    d.text((74, 184), '支持 500+ 模型无缝切换  ·  打通 VS Code / JetBrains / CLI / Cloud 全链路', fill='#94A3B8', font=load_font(20, False))
    tags = ['按原价透明计费', '免配 API Key 即开即用', '内置自动化代码评审', '多端状态同步']
    tx = 74
    for t in tags:
        tw = len(t) * 19 + 34
        d.rounded_rectangle([tx, 264, tx + tw, 314], radius=8, fill='#1E293B', outline='#334155', width=2)
        d.text((tx + 17, 277), t, fill='#34D399', font=load_font(18, True))
        tx += tw + 18
    img.save(ASSET_DIR / 'wide-kilocode.jpg', quality=90)


def highlight_body(item: dict) -> str:
    markup = render_highlights(item['summary'], item['highlights'])
    if 'data-role="news-highlight"' not in markup:
        raise ValueError(f'Highlight missing from preview body: {item["url"]}')
    return markup


def parse_sample(path: Path) -> dict:
    raw = path.read_text(encoding='utf-8')
    editorial = json.loads((OUT_DIR / 'data' / f'{path.stem}-editorial.json').read_text(encoding='utf-8'))
    display_date = html.unescape(re.search(r'<p style="color:rgba\(255,255,255,0\.85\)[^>]*>(.*?)</p>', raw, re.S).group(1)).strip()
    image_map = {
        'techcrunch.com': ('assets/real-kyber.jpg', '图源：TechCrunch 原文配图'),
        '2606.16122': ('assets/real-grounding.jpg', '图源：arXiv 论文 Figure 1'),
        'kilocode': ('assets/real-kilocode.jpg', '图源：GitHub 仓库卡片'),
    }
    sections = []
    parts = re.split(r'<h2[^>]*>(.*?)</h2>', raw, flags=re.S)[1:]
    for idx in range(0, len(parts), 2):
        sec_title = html.unescape(parts[idx]).strip()
        sec_html = parts[idx + 1].split('background-color:#edf0f4')[0]
        items = []
        for card in re.findall(
            r'<table width="100%" cellpadding="0" cellspacing="0" style="margin-bottom:\d+px;border:1px solid [^"]+">.*?🔗.*?</table>',
            sec_html,
            re.S,
        ):
            tm = re.search(r'<h3[^>]*>\s*<a href="([^"]+)"[^>]*>(.*?)</a>\s*</h3>', card, re.S)
            bm = re.search(r'<p[^>]*data-role="news-body"[^>]*>(.*?)</p>', card, re.S)
            rm = re.search(r'AI锐评：(.*?)</p>', card, re.S)
            if tm and bm:
                url = html.unescape(tm.group(1)).strip()
                entry = editorial[url]
                if entry.get('section', sec_title) != sec_title:
                    continue
                img_src, img_cap = None, ''
                for k, v in image_map.items():
                    if k in url:
                        img_src, img_cap = v
                        break
                items.append({
                    'title': html.unescape(tm.group(2)).strip(),
                    'url': url,
                    'domain': urlparse(url).netloc.replace('www.', ''),
                    'summary': entry.get('summary') or html.unescape(bm.group(1)).strip(),
                    'highlights': entry.get('highlights', entry.get('highlight')),
                    'review': html.unescape(rm.group(1)).strip() if rm else '',
                    'image': img_src,
                    'caption': img_cap,
                })
        sections.append({'title': sec_title, 'items': items})
    return {'issue_date': path.stem, 'display_date': display_date, 'sections': sections}


def swiss_section_header(code: str, title: str, count: int | None, accent: str, background: str = '#F8FAFC') -> str:
    badge = f'[{count:02d}]' if count is not None else ''
    return f'''
<tr><td style="padding:0;border-top:2px solid #111827;border-bottom:1px solid #111827;background-color:{background};">
  <table width="100%" cellpadding="0" cellspacing="0"><tr class="section-heading">
    <td class="section-code" width="141" style="box-sizing:border-box;width:141px;padding:10px 12px 10px 30px;background-color:{accent};color:#FFFFFF;font-family:{MONO_STACK};font-size:11px;font-weight:700;letter-spacing:1.2px;">/{code}</td>
    <td class="section-title" style="padding:10px 20px;font-family:{FONT_STACK};"><h2 style="margin:0;font-size:16px;font-weight:700;color:#111827;font-family:{FONT_STACK};">{html.escape(title)}</h2></td>
    <td class="section-count" align="right" style="padding:10px 30px 10px 0;font-family:{MONO_STACK};font-size:11px;color:#6B7280;">{badge}</td>
  </tr></table>
</td></tr>'''


def swiss_calendar_line(issue_date: str) -> str:
    day = date.fromisoformat(issue_date)
    weekday = day.weekday()
    lunar = Solar.fromYmd(day.year, day.month, day.day).getLunar()
    occasion = lunar.getJieQi() or '、'.join(lunar.getFestivals())
    if not occasion:
        holiday = HolidayUtil.getHoliday(issue_date)
        is_workday = holiday.isWork() if holiday else weekday < 5
        note_file = OUT_DIR / 'data' / ('workday-notes.txt' if is_workday else 'rest-day-notes.txt')
        notes = [line.strip() for line in note_file.read_text(encoding='utf-8-sig').splitlines() if line.strip()]
        if not notes:
            raise ValueError(f'寄语文件为空：{note_file}')
        occasion = '今日宜' + random.Random(issue_date).choice(notes)
    return f"周{'一二三四五六日'[weekday]} · 农历{lunar.getMonthInChinese()}月{lunar.getDayInChinese()} · {occasion}"


def build_plan_1_aligned(data: dict, with_images: bool = True, *, summary_bullets) -> str:
    """方案 1（原汁原味还原 + 精修版 · 瑞士先锋网格志 Swiss Architectural Grid）：
    1. 完整恢复建筑级 2px 直角黑线网格、暖纸灰背景、AI SIGNAL INDEX + 朱红大数字撞色报头、/CODE 栏目横幅、左栏大数字+域名锚点轨、引语式锐评与深黑页脚；
    2. 中文和拉丁字符共用中文优先字体栈，等宽字体用于英文标签；
    3. 今日速览与后续栏目共用标题栏和正文对齐线；
    4. 左栏锁死 92px 垂直网格线纹丝不动，右栏有图时嵌直角硬黑框等宽配图 + FIG 图注，正文以淡黄底标出重点。
    """
    active_secs = [s for s in data['sections'] if s['items']]
    total = sum(len(s['items']) for s in active_secs)

    calendar_line = swiss_calendar_line(data['issue_date'])

    bullet_rows = []
    for idx, (sec_key, headline, desc) in enumerate(summary_bullets):
        _, section_name, mod_color, _, _, _ = SWISS_PALETTE.get(sec_key, ('NEWS', sec_key, '#374151', '', '', ''))
        b_bottom = 'border-bottom:1px solid #E5E7EB;' if idx < len(summary_bullets) - 1 else ''
        # 注意内部闭合使用 </td>\n</tr> 避免触发流水线 insert_after_summary 对字面量 </td></tr> 的提前匹配
        bullet_rows.append(
            f'<tr>'
            f'<td class="summary-label" width="111" valign="top" style="box-sizing:border-box;width:111px;padding:6px 0;border-right:1px solid #E5E7EB;{b_bottom}white-space:nowrap;font-family:{FONT_STACK};font-size:11px;font-weight:700;line-height:1.5;">'
            f'<span style="color:#6B7280;">{idx + 1:02d}</span>'
            f'<span aria-hidden="true" style="display:inline-block;width:16px;height:3px;background-color:{mod_color};vertical-align:middle;margin-left:6px;"></span><br>'
            f'<span style="font-size:12px;color:#111827;">{html.escape(section_name)}</span>'
            f'</td>\n'
            f'<td class="summary-copy" valign="top" style="padding:6px 0 6px 20px;background-color:#FFFFFF;{b_bottom}font-size:14px;line-height:1.55;color:#4B5563;font-family:{FONT_STACK};">'
            f'<strong style="color:#111827;font-weight:700;">{html.escape(headline)}</strong>'
            f'<span style="color:#6B7280;"> · </span>{html.escape(desc)}'
            f'</td>\n'
            f'</tr>'
        )

    if not bullet_rows and data.get('digest_summary'):
        bullet_rows.append(f'<tr><td style="font:14px/1.8 {FONT_STACK};color:#374151;">'
                           f'{html.escape(data["digest_summary"])}</td></tr>')

    sec_html_parts = []
    num = 0
    fig_no = 0
    for sec in active_secs:
        icon, _, original_name = sec['title'].partition(' ')
        en_code, section_name, accent, _, sep_bg, sep_border = SWISS_PALETTE.get(
            sec['title'], ('NEWS', original_name, '#0052FF', '#EEF4FF', '#E4EEFF', '#BFDBFE')
        )
        is_focus = sec['title'] == '🔥 今日焦点'

        sec_html_parts.append(swiss_section_header(en_code, f'{icon} {section_name}', len(sec['items']), accent,
                                                  '#FFF5F5' if is_focus else '#F8FAFC'))

        for idx, item in enumerate(sec['items']):
            num += 1
            u = html.escape(item['url'], quote=True)
            t = html.escape(item['title'])
            b_rich = highlight_body(item)
            r = html.escape(item['review'])
            d = html.escape(item['domain'])
            img_src = item.get('image') if with_images else None
            cap = html.escape(item.get('caption') or '')
            is_last_in_sec = idx == len(sec['items']) - 1

            img_block = ''
            if img_src:
                fig_no += 1
                img_block = f'''
        <table width="100%" cellpadding="0" cellspacing="0" style="margin:0 0 14px;border:1px solid #111827;background-color:#F8FAFC;">
          <tr><td style="font-family:{FONT_STACK};">
            <a href="{u}" style="text-decoration:none;">
              <img src="{html.escape(img_src, quote=True)}" alt="{cap}" width="502" style="display:block;width:100%;max-width:502px;height:auto;border:0;" />
            </a>
          </td></tr>
          <tr><td style="padding:5px 10px;background-color:#F3F4F6;border-top:1px solid #111827;font-size:11px;color:#4B5563;font-family:{FONT_STACK};">
            <span style="font-family:{MONO_STACK};font-size:11px;font-weight:700;color:#111827;">▲ FIG.{fig_no:02d} //</span> {cap}
          </td></tr>
        </table>'''

            review_block = f'''<table width="100%" cellpadding="0" cellspacing="0" style="border-top:1px solid #111827;border-bottom:1px solid #111827;background-color:#FBFBFB;">
          <tr>
            <td width="34" valign="top" style="padding:10px 0 10px 12px;font-family:{FONT_STACK};font-size:28px;line-height:1;color:#FF3B30;font-weight:700;">“</td>
            <td style="padding:10px 14px 10px 2px;font-family:{FONT_STACK};">
              <p style="margin:0;font-size:13px;line-height:1.78;color:#111827;font-weight:700;font-family:{FONT_STACK};">AI锐评：{r}</p>
            </td>
          </tr>
        </table>'''

            if is_focus:
                sec_html_parts.append(f'''
<tr><td style="padding:26px 30px;background-color:#FFFFFF;">
  <table width="100%" cellpadding="0" cellspacing="0">
    <tr>
      <td valign="top" width="92" style="width:92px;padding-right:18px;border-right:1px solid #E5E7EB;">
        <table width="92" cellpadding="0" cellspacing="0" style="table-layout:fixed;width:92px;"><tr><td style="font-family:{FONT_STACK};">
          <div style="font-family:{NUM_STACK};font-size:38px;font-weight:700;line-height:1;color:#FF3B30;">01</div>
          <div style="margin-top:8px;display:inline-block;padding:2px 6px;background-color:#111827;color:#FFFFFF;font-family:{MONO_STACK};font-size:11px;font-weight:700;letter-spacing:0.6px;">COVER</div>
          <div style="margin-top:10px;font-family:{FONT_STACK};font-size:11px;color:#6B7280;word-break:break-all;line-height:1.4;">{d}</div>
        </td></tr></table>
      </td>
      <td valign="top" style="padding-left:20px;font-family:{FONT_STACK};">
        <h3 style="margin:0 0 12px;font-size:20px;font-weight:700;line-height:1.42;font-family:{FONT_STACK};">
          <a href="{u}" style="color:#111827;text-decoration:none;">{t}</a>
        </h3>
        {img_block}
        <p data-role="news-body" style="margin:0 0 16px;font-size:14px;line-height:1.92;color:#374151;font-family:{FONT_STACK};">{b_rich}</p>
        {review_block}
        <p style="margin:10px 0 0;font-family:{FONT_STACK};font-size:11px;color:#9CA3AF;">
          ↗ <a href="{u}" style="color:#0052FF;text-decoration:none;word-break:break-all;">{u}</a>
        </p>
      </td>
    </tr>
  </table>
</td></tr>''')
            else:
                sec_html_parts.append(f'''
<tr><td style="padding:22px 30px;background-color:#FFFFFF;">
  <table width="100%" cellpadding="0" cellspacing="0">
    <tr>
      <td valign="top" width="92" style="width:92px;padding-right:18px;border-right:1px solid #F1F5F9;">
        <table width="92" cellpadding="0" cellspacing="0" style="table-layout:fixed;width:92px;"><tr><td style="font-family:{FONT_STACK};">
          <div style="font-family:{NUM_STACK};font-size:20px;font-weight:700;line-height:1.1;color:#111827;">{num:02d}</div>
          <div style="margin-top:6px;width:20px;height:3px;background-color:{accent};font-size:0;line-height:0;">&nbsp;</div>
          <div style="margin-top:8px;font-family:{FONT_STACK};font-size:11px;color:#6B7280;word-break:break-all;line-height:1.4;">{d}</div>
        </td></tr></table>
      </td>
      <td valign="top" style="padding-left:20px;font-family:{FONT_STACK};">
        <h3 style="margin:0 0 9px;font-size:17px;font-weight:700;line-height:1.48;font-family:{FONT_STACK};">
          <a href="{u}" style="color:#111827;text-decoration:none;">{t}</a>
        </h3>
        {img_block}
        <p data-role="news-body" style="margin:0 0 12px;font-size:14px;line-height:1.9;color:#4B5563;font-family:{FONT_STACK};">{b_rich}</p>
        {review_block}
        <p style="margin:8px 0 0;font-family:{FONT_STACK};font-size:11px;color:#9CA3AF;">
          ↗ <a href="{u}" style="color:#6B7280;text-decoration:none;word-break:break-all;">{u}</a>
        </p>
      </td>
    </tr>
  </table>
</td></tr>''')

            if not is_last_in_sec:
                sec_html_parts.append(f'''
<tr><td height="10" style="height:10px;padding:0;background-color:{sep_bg};border-top:1px solid {sep_border};border-bottom:1px solid {sep_border};font-size:0;line-height:0;">&nbsp;</td></tr>''')

    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>每日AI热点新闻 · 瑞士先锋网格志 — {data['issue_date']}</title>
<style>
@media (max-width: 600px) {{
  body > table {{ padding: 8px 4px !important; }}
  table[width="700"] > tbody > tr > td:not([height]) {{ padding-left: 14px !important; padding-right: 14px !important; }}
  td[width="92"], td[width="92"] + td {{ display: block; width: auto !important; padding: 0 !important; border: 0 !important; }}
  td[width="92"] table {{ width: 100% !important; margin-bottom: 8px; }}
  td[width="92"] div {{ display: inline-block; vertical-align: middle; margin: 0 6px 0 0 !important; }}
  td[width="92"] div:first-child {{ font-size: 16px !important; }}
  td[width="92"] div[style*="height:3px"] {{ display: none; }}
  td[width="130"] {{ width: 64px; padding: 8px !important; }}
  .section-heading {{ display: flex; align-items: center; }}
  .section-title {{ order: -1; flex: 1; padding: 9px 0 !important; }}
  .section-code {{ width: auto !important; padding: 3px 6px !important; }}
  .section-count {{ padding: 8px 0 8px 10px !important; }}
  .summary-label, .summary-copy {{ display: block; width: auto !important; }}
  .summary-label {{ padding: 6px 0 0 !important; border: 0 !important; }}
  .summary-copy {{ padding: 2px 0 6px !important; }}
  .issue-meta, .masthead-title {{ padding-left: 0 !important; }}
  .issue-brand {{ padding-right: 0 !important; }}
  p[data-role="news-body"] {{ line-height: 1.75 !important; }}
}}
</style>
</head>
<body style="margin:0;padding:0;background-color:#E5E5E0;font-family:{FONT_STACK};color:#111827;-webkit-font-smoothing:antialiased;">
<table width="100%" cellpadding="0" cellspacing="0" style="padding:28px 10px;background-color:#E5E5E0;">
<tr><td align="center">
<table width="700" cellpadding="0" cellspacing="0" style="max-width:700px;width:100%;background-color:#FFFFFF;border:2px solid #111827;">

  <!-- 瑞士主义建筑感报头 -->
  <tr><td style="padding:0;">
    <table width="100%" cellpadding="0" cellspacing="0" style="border-bottom:1px solid #111827;">
      <tr>
        <td class="issue-meta" style="padding:8px 30px;font-family:{MONO_STACK};font-size:11px;font-weight:700;letter-spacing:1px;color:#111827;">
          ISSUE // {data['issue_date']}
        </td>
        <td class="issue-brand" align="right" style="padding:8px 30px;font-family:{FONT_STACK};font-size:11px;color:#111827;">
          LENOVO TIC · INTELLIGENCE DISPATCH
        </td>
      </tr>
    </table>
    <table width="100%" cellpadding="0" cellspacing="0">
      <tr>
        <td class="masthead-title" style="padding:26px 30px 22px;font-family:{FONT_STACK};">
          <div style="display:inline-block;background-color:#0052FF;color:#FFFFFF;font-family:{MONO_STACK};font-size:11px;font-weight:700;padding:3px 8px;letter-spacing:1px;margin-bottom:10px;">AI SIGNAL INDEX</div>
          <h1 style="margin:0;font-size:32px;font-weight:700;line-height:1.15;color:#111827;font-family:{FONT_STACK};">每日 AI 热点新闻</h1>
          <p style="margin:8px 0 0;font-size:13px;color:#4B5563;font-family:{FONT_STACK};">{calendar_line}</p>
        </td>
        <td width="130" align="center" valign="middle" style="border-left:1px solid #111827;background-color:#FF3B30;color:#FFFFFF;padding:16px;font-family:{FONT_STACK};">
          <div style="font-family:{NUM_STACK};font-size:42px;line-height:1;font-weight:700;">{total}</div>
          <div style="font-size:11px;letter-spacing:1px;margin-top:4px;">SIGNALS TODAY</div>
        </td>
      </tr>
    </table>
  </td></tr>

{swiss_section_header('BRIEF', '30 秒速览', len(summary_bullets), '#374151') if summary_bullets else swiss_section_header('INTRO', '本期导语', None, '#374151')}
  <tr><td style="padding:22px 36px 18px;padding:12px 30px 10px;background-color:#FFFFFF;">
    <table width="100%" cellpadding="0" cellspacing="0" style="table-layout:fixed;background-color:#FFFFFF;">
      {''.join(bullet_rows)}
    </table>
  </td></tr>

  {''.join(sec_html_parts)}

  <!-- 页脚 -->
  <tr><td style="padding:20px 30px;background-color:#F8FAFC;color:#4B5563;border-top:2px solid #111827;">
    <table width="100%" cellpadding="0" cellspacing="0">
      <tr>
        <td style="font-size:12px;line-height:1.8;color:#4B5563;font-family:{FONT_STACK};">
          联系我们：<a href="mailto:yangyc13@lenovo.com" style="color:#0052FF;text-decoration:none;font-weight:700;">yangyc13@lenovo.com</a>
          &nbsp;｜&nbsp; 技术创新中心：<a href="mailto:-TIC@lenovo.com" style="color:#0052FF;text-decoration:none;font-weight:700;">-TIC@lenovo.com</a>
        </td>
        <td align="right" style="font-family:{FONT_STACK};font-size:11px;color:#6B7280;">END OF DISPATCH ■</td>
      </tr>
    </table>
  </td></tr>

</table>
</td></tr>
</table>
</body>
</html>'''


def build_plan_2_aligned(data: dict, with_images: bool = True) -> str:
    """方案 2（精修严整版 · 极简信号光谱）：
    1. 统一清爽现代字体栈，正文两端对齐；
    2. 顶部保留备受欢迎的「今日赛道彩色光谱条」+ 结构化 4 点速览清单；
    3. 去掉任何左右参差缩进，全篇卡片、图片、段落 100% 严格对齐同一左右边界（624px 净宽）；
    4. 正文关键突破用淡黄底标出。
    """
    active_secs = [s for s in data['sections'] if s['items']]
    total = sum(len(s['items']) for s in active_secs)

    spectrum_tds = []
    legend_spans = []
    for s in active_secs:
        cn_short, color, _, _ = SEC_PALETTE.get(s['title'], ('资讯', '#4F46E5', '#EEF2FF', '#C7D2FE'))
        pct = max(7, round(len(s['items']) * 100 / total))
        spectrum_tds.append(f'<td width="{pct}%" height="8" style="background-color:{color};font-size:0;line-height:0;border-right:2px solid #FFFFFF;">&nbsp;</td>')
        legend_spans.append(
            f'<span style="display:inline-block;margin:0 14px 4px 0;font-size:12px;color:#475569;">'
            f'<span style="display:inline-block;width:8px;height:8px;border-radius:50%;background-color:{color};vertical-align:middle;margin-right:5px;"></span>'
            f'{cn_short} <strong style="color:#0F172A;">{len(s["items"])}</strong></span>'
        )

    bullet_rows = []
    for idx, (sec_key, headline, desc) in enumerate(SUMMARY_BULLETS):
        cn_mod, mod_color, mod_bg, _ = SEC_PALETTE.get(sec_key, ('资讯', '#4F46E5', '#EEF2FF', '#C7D2FE'))
        b_bottom = 'border-bottom:1px solid #EEF2F6;padding-bottom:8px;margin-bottom:8px;' if idx < len(SUMMARY_BULLETS) - 1 else ''
        bullet_rows.append(
            f'<table width="100%" cellpadding="0" cellspacing="0" style="{b_bottom}">'
            f'<tr>'
            f'<td width="64" valign="top" style="padding-top:2px;font-family:{FONT_STACK};">'
            f'<span style="display:inline-block;background-color:{mod_bg};color:{mod_color};font-size:11px;font-weight:700;padding:2px 7px;border-radius:4px;">{cn_mod}</span>'
            f'</td>\n'
            f'<td valign="top" style="padding-left:8px;font-size:14px;line-height:1.75;color:#334155;font-family:{FONT_STACK};">'
            f'<strong style="color:#0F172A;font-weight:700;">{headline}：</strong>{desc}'
            f'</td>\n'
            f'</tr></table>'
        )

    sec_blocks = []
    num = 0
    for sec in active_secs:
        cn_short, accent, soft_bg, border_tint = SEC_PALETTE.get(sec['title'], ('资讯', '#4F46E5', '#EEF2FF', '#C7D2FE'))
        is_focus = sec['title'] == '🔥 今日焦点'

        cards = []
        for idx, item in enumerate(sec['items']):
            num += 1
            u = html.escape(item['url'], quote=True)
            t = html.escape(item['title'])
            b_rich = highlight_body(item)
            r = html.escape(item['review'])
            d = html.escape(item['domain'])
            img_src = item.get('image') if with_images else None
            cap = html.escape(item.get('caption') or '')

            if is_focus:
                hero_banner = f'''
    <tr><td style="padding:0;background-color:#0F172A;font-family:{FONT_STACK};">
      <a href="{u}" style="text-decoration:none;">
        <img src="{img_src}" alt="{cap}" width="626" style="display:block;width:100%;max-width:626px;height:auto;border:0;" />
      </a>
    </td></tr>''' if img_src else ''
                cards.append(f'''
  <table width="100%" cellpadding="0" cellspacing="0" style="background-color:#FFFFFF;border:1.5px solid #CBD5E1;border-radius:12px;overflow:hidden;">
    <tr><td style="padding:9px 22px;background-color:#0F172A;color:#F8FAFC;">
      <table width="100%" cellpadding="0" cellspacing="0">
        <tr>
          <td style="font-size:12px;font-weight:700;color:#FCA5A5;font-family:{FONT_STACK};">🔥 NO.01 · 今日头号焦点</td>
          <td align="right" style="font-size:12px;color:#94A3B8;font-family:{FONT_STACK};">{d}</td>
        </tr>
      </table>
    </td></tr>
    {hero_banner}
    <tr><td style="padding:22px 24px;font-family:{FONT_STACK};">
      <h3 style="margin:0 0 12px;font-size:20px;font-weight:700;line-height:1.46;font-family:{FONT_STACK};">
        <a href="{u}" style="color:#0F172A;text-decoration:none;">{t}</a>
      </h3>
      <p data-role="news-body" style="margin:0 0 14px;font-size:14px;line-height:1.88;color:#334155;text-align:justify;font-family:{FONT_STACK};">{b_rich}</p>
      <table width="100%" cellpadding="0" cellspacing="0" style="background-color:#FEF2F2;border-left:3.5px solid #DC2626;border-radius:6px;">
        <tr><td style="padding:10px 14px;font-family:{FONT_STACK};">
          <p style="margin:0;font-size:13px;line-height:1.78;color:#1E293B;text-align:justify;font-family:{FONT_STACK};">
            <strong style="color:#DC2626;font-weight:700;">AI 锐评：</strong>{r}
          </p>
        </td></tr>
      </table>
      <table width="100%" cellpadding="0" cellspacing="0" style="margin-top:12px;">
        <tr>
          <td style="font-size:12px;color:#94A3B8;font-family:{FONT_STACK};">🔗 <a href="{u}" style="color:#64748B;text-decoration:none;">{d}</a></td>
          <td align="right" style="font-size:12px;font-family:{FONT_STACK};"><a href="{u}" style="color:#2563EB;text-decoration:none;font-weight:700;">查看原文 →</a></td>
        </tr>
      </table>
    </td></tr>
  </table>''')
            else:
                img_banner = f'''
      <table width="100%" cellpadding="0" cellspacing="0" style="margin:0 0 14px;border:1px solid #E2E8F0;border-radius:8px;overflow:hidden;">
        <tr><td style="font-family:{FONT_STACK};">
          <a href="{u}" style="text-decoration:none;">
            <img src="{img_src}" alt="{cap}" width="582" style="display:block;width:100%;max-width:582px;height:auto;border:0;" />
          </a>
        </td></tr>
      </table>''' if img_src else ''

                cards.append(f'''
  <table width="100%" cellpadding="0" cellspacing="0" style="margin-bottom:14px;background-color:#FFFFFF;border:1px solid #E2E8F0;border-radius:12px;overflow:hidden;">
    <tr><td style="padding:20px 22px;">
      <table width="100%" cellpadding="0" cellspacing="0" style="margin-bottom:8px;">
        <tr>
          <td style="font-family:{FONT_STACK};">
            <span style="display:inline-block;background-color:{soft_bg};color:{accent};font-size:11px;font-weight:700;padding:2px 8px;border-radius:5px;">NO.{num:02d} · {cn_short}</span>
          </td>
          <td align="right" style="font-size:12px;color:#94A3B8;font-family:{FONT_STACK};">{d}</td>
        </tr>
      </table>
      <h3 style="margin:0 0 10px;font-size:17px;font-weight:700;line-height:1.5;font-family:{FONT_STACK};">
        <a href="{u}" style="color:#0F172A;text-decoration:none;">{t}</a>
      </h3>
      {img_banner}
      <p data-role="news-body" style="margin:0 0 13px;font-size:14px;line-height:1.88;color:#334155;text-align:justify;font-family:{FONT_STACK};">{b_rich}</p>
      <table width="100%" cellpadding="0" cellspacing="0" style="background-color:#F8FAFC;border-left:3.5px solid {accent};border-radius:6px;">
        <tr><td style="padding:9px 14px;font-family:{FONT_STACK};">
          <p style="margin:0;font-size:13px;line-height:1.78;color:#334155;text-align:justify;font-family:{FONT_STACK};">
            <strong style="color:{accent};font-weight:700;">AI 锐评：</strong>{r}
          </p>
        </td></tr>
      </table>
      <table width="100%" cellpadding="0" cellspacing="0" style="margin-top:10px;">
        <tr>
          <td style="font-size:11px;color:#94A3B8;font-family:{FONT_STACK};">来源：{d}</td>
          <td align="right" style="font-size:12px;font-family:{FONT_STACK};"><a href="{u}" style="color:{accent};text-decoration:none;font-weight:700;">阅读原文 →</a></td>
        </tr>
      </table>
    </td></tr>
  </table>''')

        sec_header = (
            f'<div style="display:none;"><h2 style="font-family:{FONT_STACK};">{html.escape(sec["title"])}</h2></div>'
            if is_focus else
            f'''<table width="100%" cellpadding="0" cellspacing="0" style="margin:8px 0 14px;">
              <tr>
                <td width="1%" style="font-family:{FONT_STACK};"><h2 style="margin:0;white-space:nowrap;font-size:16px;font-weight:700;color:#0F172A;background-color:#FFFFFF;border:1px solid #E2E8F0;padding:5px 14px;border-radius:999px;font-family:{FONT_STACK};">{html.escape(sec["title"])}</h2></td>
                <td style="padding-left:12px;"><div style="height:1px;background-color:#CBD5E1;font-size:0;line-height:0;">&nbsp;</div></td>
                <td width="1%" style="padding-left:10px;white-space:nowrap;font-size:12px;color:#64748B;font-family:{FONT_STACK};">{len(sec["items"])} 篇</td>
              </tr>
            </table>'''
        )
        sec_blocks.append(f'<tr><td style="padding:6px 36px 14px;font-family:{FONT_STACK};">{sec_header}{"".join(cards)}</td></tr>')

    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>每日AI热点新闻 · 方案2清爽光谱版 — {data['issue_date']}</title>
</head>
<body style="margin:0;padding:0;background-color:#EEF2F6;font-family:{FONT_STACK};color:#0F172A;-webkit-font-smoothing:antialiased;">
<table width="100%" cellpadding="0" cellspacing="0" style="padding:26px 12px;background-color:#EEF2F6;">
<tr><td align="center">
<table width="700" cellpadding="0" cellspacing="0" style="max-width:700px;width:100%;background-color:#F8FAFC;border:1px solid #CBD5E1;border-radius:16px;overflow:hidden;">

  <!-- 清爽白底报头 + 赛道分布光谱条 -->
  <tr><td style="padding:30px 36px 22px;background-color:#FFFFFF;border-bottom:1px solid #E2E8F0;">
    <table width="100%" cellpadding="0" cellspacing="0" style="margin-bottom:10px;">
      <tr>
        <td style="font-size:12px;font-weight:700;color:#4F46E5;letter-spacing:0.6px;font-family:{FONT_STACK};">LENOVO TIC · AI DAILY PULSE</td>
        <td align="right" style="font-size:13px;color:#64748B;font-family:{FONT_STACK};">{html.escape(data['display_date'])}</td>
      </tr>
    </table>
    <h1 style="margin:0 0 16px;font-size:26px;font-weight:700;color:#0F172A;font-family:{FONT_STACK};">
      每日 AI 热点新闻 <span style="font-size:15px;font-weight:700;color:#64748B;margin-left:6px;">本期共 {total} 条精选</span>
    </h1>
    <table width="100%" cellpadding="0" cellspacing="0" style="border-radius:4px;overflow:hidden;margin-bottom:10px;">
      <tr>{''.join(spectrum_tds)}</tr>
    </table>
    <div>{''.join(legend_spans)}</div>
  </td></tr>

  <!-- 结构化 4 点核心看点（保留 padding:22px 36px 18px; 注入锚点） -->
  <tr><td style="padding:22px 36px 18px;">
    <table width="100%" cellpadding="0" cellspacing="0" style="background-color:#FFFFFF;border:1px solid #E2E8F0;border-top:3px solid #4F46E5;border-radius:12px;">
      <tr><td style="padding:18px 22px;font-family:{FONT_STACK};">
        <p style="margin:0 0 12px;font-size:14px;font-weight:700;color:#0F172A;font-family:{FONT_STACK};">⚡ 今日核心看点（30 秒速览）</p>
        {''.join(bullet_rows)}
      </td></tr>
    </table>
  </td></tr>

  {''.join(sec_blocks)}

  <!-- 页脚 -->
  <tr><td style="padding:22px 36px;background-color:#FFFFFF;border-top:1px solid #E2E8F0;text-align:center;font-family:{FONT_STACK};">
    <p style="font-size:12px;color:#64748B;line-height:1.8;margin:0;font-family:{FONT_STACK};">
      联系我们：<a href="mailto:yangyc13@lenovo.com" style="color:#4F46E5;text-decoration:none;font-weight:700;">yangyc13@lenovo.com</a>
      &nbsp;｜&nbsp; 技术创新中心：<a href="mailto:-TIC@lenovo.com" style="color:#4F46E5;text-decoration:none;font-weight:700;">-TIC@lenovo.com</a>
    </p>
  </td></tr>

</table>
</td></tr>
</table>
</body>
</html>'''


def build_index() -> str:
    latest = max((OUT_DIR / 'issues').glob('????-??-??-img.html'), default=None)
    first_page = f'issues/{latest.name}' if latest else 'plan-1-swiss-grid-img.html'
    return '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AI 日报邮件改版预览台（V3 严整对齐 + 重点高亮版）</title>
<style>
  * { box-sizing: border-box; }
  body {
    margin: 0; height: 100vh; display: flex; flex-direction: column;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Microsoft YaHei UI', 'Microsoft YaHei', sans-serif;
    background: #0F172A; color: #F8FAFC;
  }
  .bar {
    padding: 12px 20px; background: #1E293B; border-bottom: 1px solid #334155;
    display: flex; align-items: center; justify-content: space-between; gap: 14px; flex-wrap: wrap;
  }
  .tabs, .viewports { display: flex; gap: 8px; flex-wrap: wrap; }
  button.tab, button.vp {
    border: 1px solid #475569; background: #0F172A; color: #CBD5E1;
    padding: 8px 14px; border-radius: 8px; font-size: 13px; font-weight: 600; cursor: pointer;
  }
  button.tab.active { background: #2563EB; border-color: #3B82F6; color: #FFFFFF; }
  button.vp.active { background: #334155; color: #FFFFFF; border-color: #94A3B8; }
  .desc-bar {
    padding: 9px 20px; background: #090D16; border-bottom: 1px solid #1E293B;
    font-size: 12.5px; color: #94A3B8; display: flex; justify-content: space-between; gap: 16px; flex-wrap: wrap;
  }
  .desc-bar strong { color: #F8FAFC; }
  .stage {
    flex: 1; display: flex; justify-content: center; align-items: stretch;
    background: #06090F; overflow: auto;
  }
  iframe {
    border: none; width: 100%; height: 100%; background: #fff;
    transition: width .22s ease;
  }
  iframe.vp-mail { width: 760px; box-shadow: 0 0 48px rgba(0,0,0,.65); }
  iframe.vp-mobile { width: 390px; box-shadow: 0 0 48px rgba(0,0,0,.65); }
</style>
</head>
<body>
  <div class="bar">
    <div style="font-weight:700;font-size:15px;">✨ AI 日报改版预览台（原版瑞士网格已恢复 + 真实配图 + 重点高亮）</div>
    <div class="tabs">
      <button class="tab active" data-src="__FIRST_PAGE__" data-desc="最新带图日报。">最新日报</button>
      <button class="tab" data-src="plan-1-swiss-grid-img.html" data-desc="瑞士先锋网格带图样刊。">方案 1（瑞士先锋网格 · 带图）</button>
      <button class="tab" data-src="plan-2-signal-pulse-img.html" data-desc="方案 2【清爽光谱 · 带图版】：顶部栏目色条、4 条导读和等宽原文配图。淡黄底标出正文重点。">⭐ 方案 2（清爽光谱 · 带图）</button>
      <button class="tab" data-src="plan-1-swiss-grid.html" data-desc="方案 1【瑞士先锋网格志 · 纯文版】：无配图时的瑞士网格排版对照。">方案 1（纯文版）</button>
      <button class="tab" data-src="plan-2-signal-pulse.html" data-desc="方案 2【清爽光谱 · 纯文版】：无配图时的严整排版对照。">方案 2（纯文版）</button>
      <button class="tab" data-src="baseline-current.html" data-desc="当前线上模板（v4）：原版对比参考。">原版对比</button>
    </div>
    <div class="viewports">
      <button class="vp active" data-vp="vp-mail">邮件宽度 760px</button>
      <button class="vp" data-vp="full">桌面全宽</button>
      <button class="vp" data-vp="vp-mobile">手机 390px</button>
    </div>
  </div>
  <div class="desc-bar">
    <span id="descText">最新带图日报</span>
    <span>纯 Table 邮件安全 · Outlook 直发兼容</span>
  </div>
  <div class="stage">
    <iframe id="frame" class="vp-mail" src="__FIRST_PAGE__"></iframe>
  </div>
  <script>
    const frame = document.getElementById('frame');
    const desc = document.getElementById('descText');
    document.querySelectorAll('button.tab').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('button.tab').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        frame.src = btn.dataset.src + '?t=' + Date.now();
        desc.innerHTML = '<strong>本版改进：</strong>' + btn.dataset.desc;
      });
    });
    document.querySelectorAll('button.vp').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('button.vp').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        frame.className = btn.dataset.vp === 'full' ? '' : btn.dataset.vp;
      });
    });
  </script>
</body>
</html>'''.replace('__FIRST_PAGE__', html.escape(first_page, quote=True))


def save_preview_image(url: str, issue_dir: Path) -> str:
    if urlparse(url).scheme != 'https':
        raise ValueError('Preview image must use HTTPS')
    request = Request(url, headers={'User-Agent': 'Mozilla/5.0 AI-Daily-News-Workflow/1.0'})
    with urlopen(request, timeout=25) as response:
        content = response.read(8_000_001)
    if len(content) > 8_000_000:
        raise ValueError(f'Preview image exceeds 8 MB: {url}')
    with Image.open(io.BytesIO(content)) as image:
        suffix = {'JPEG': 'jpg', 'PNG': 'png', 'WEBP': 'webp', 'GIF': 'gif'}[image.format]
        image.verify()
    filename = f'{hashlib.sha256(content).hexdigest()[:16]}.{suffix}'
    issue_dir.mkdir(parents=True, exist_ok=True)
    (issue_dir / filename).write_bytes(content)
    return f'{issue_dir.name}/{filename}'


def build_run_preview(report_path: Path, image_urls: list[str]) -> Path:
    report = json.loads(report_path.read_text(encoding='utf-8'))
    issue_date = date.fromisoformat(report['issue_date']).isoformat()
    articles_file = report_path.with_name(f'news-data-{issue_date}.json')
    if not articles_file.exists():
        articles_file = report_path.with_name(f'articles-{issue_date}.json')
    articles = json.loads(articles_file.read_text(encoding='utf-8'))
    if set(image_urls) - {item.get('image_url') for item in articles}:
        raise ValueError('Selected image does not belong to this issue')
    local_images = {url: save_preview_image(url, OUT_DIR / 'issues' / f'{issue_date}-images') for url in image_urls}
    sections = {name: [] for name in SWISS_PALETTE}
    for article in articles:
        domain = urlparse(article['url']).netloc.removeprefix('www.')
        image_url = article.get('image_url')
        image = local_images.get(image_url) if local_images else image_url
        sections.setdefault(article['section'], []).append(dict(article, domain=domain, image=image,
                                                  caption=f'原文配图 · {domain}',
                                                  highlights=article.get('highlights') or article.get('highlight')))
    data = {'issue_date': issue_date, 'digest_summary': report['digest_summary'],
            'sections': [{'title': name, 'items': items} for name, items in sections.items() if items]}
    output = OUT_DIR / 'issues' / f'{issue_date}-img.html'
    output.parent.mkdir(exist_ok=True)
    bullets = [(item['section'], item['headline'], item['detail']) for item in report.get('brief', [])]
    page = build_plan_1_aligned(data, summary_bullets=bullets)
    output.write_text('\n'.join(line.rstrip() for line in page.splitlines()) + '\n', encoding='utf-8')
    (OUT_DIR / 'index.html').write_text(build_index(), encoding='utf-8')
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-report', type=Path, help='Render the Swiss image edition from a local pipeline report')
    parser.add_argument('--image-url', action='append', default=[], help='Save a selected source image with the preview (repeatable)')
    args = parser.parse_args()
    if args.run_report:
        print(build_run_preview(args.run_report, args.image_url))
        sys.exit(0)
    make_aligned_banners()
    data = parse_sample(SAMPLE_PATH)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in ('plan-1-swiss-rail-img.html', 'plan-3-risograph-zine.html'):
        p = OUT_DIR / old
        if p.exists():
            p.unlink()
    shutil.copy2(SAMPLE_PATH, OUT_DIR / 'baseline-current.html')
    (OUT_DIR / 'plan-1-swiss-grid-img.html').write_text(build_plan_1_aligned(data, True, summary_bullets=SUMMARY_BULLETS), encoding='utf-8')
    (OUT_DIR / 'plan-1-swiss-grid.html').write_text(build_plan_1_aligned(data, False, summary_bullets=SUMMARY_BULLETS), encoding='utf-8')
    (OUT_DIR / 'plan-2-signal-pulse-img.html').write_text(build_plan_2_aligned(data, True), encoding='utf-8')
    (OUT_DIR / 'plan-2-signal-pulse.html').write_text(build_plan_2_aligned(data, False), encoding='utf-8')
    (OUT_DIR / 'index.html').write_text(build_index(), encoding='utf-8')
    print('Built V3 aligned & highlighted previews!')
