#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
render_report.py — 视频速读报告渲染器（数据驱动，单文件 HTML）

按 result.json 的 layout 字段选版式：
  - general  通用型：概览 / 结构 / 观点 / 时间线 / 金句 / 思维导图（默认）
  - history  历史叙事型：在位甘特图 / 传承图 / 事件标记 / 密度曲线 / 人物本纪
  - list     清单分享型：深度卡片 / 工作流 / 金句

所有图表纯 CSS/SVG，无外部库；时间戳转成可点击跳转链接；图片外链加
referrerpolicy="no-referrer"。图表数据必须来自真实字幕统计，不接受编造。

用法：
    python render_report.py result.json -o report.html
    python render_report.py result.json          # 打印到 stdout
"""
import argparse, html, json, os, re, sys

E = lambda s: html.escape(str(s if s is not None else ""))
TIME_RE = re.compile(r"(?<![\w:])(\d{1,2}:\d{2}(?::\d{2})?)(?![\w:])")

BASE_CSS = r"""
:root{--bg:#f5f3ee;--card:#fff;--line:#e6e1d6;--fg:#26221c;--mut:#7d7568;--acc:#9b2c2c;--gold:#b08d4f;--ink:#1c1915}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font-family:-apple-system,"Segoe UI","Microsoft YaHei",sans-serif;line-height:1.75;-webkit-font-smoothing:antialiased}
.hero{background:radial-gradient(900px 340px at 82% -20%,rgba(176,141,79,.25),transparent 60%),linear-gradient(135deg,#1e1a16,#33291f 60%,#241d17);color:#f6efe3;padding:30px 0 32px;position:relative;overflow:hidden;border-bottom:3px solid var(--gold)}
.hero:before{content:attr(data-mark);position:absolute;right:4%;top:-56px;font-size:250px;font-weight:800;color:rgba(255,255,255,.035);font-family:"Microsoft YaHei",serif}
.hero-in{max-width:1120px;margin:auto;padding:0 24px;position:relative;z-index:1;display:flex;gap:22px;align-items:center}
.hero .era{width:132px;height:88px;border:1px solid rgba(240,220,180,.35);border-radius:10px;display:flex;flex-direction:column;align-items:center;justify-content:center;flex-shrink:0;background:rgba(255,255,255,.04)}
.hero .era b{font-size:30px;color:#e8c98a;letter-spacing:2px;line-height:1}
.hero .era span{font-size:11px;color:#c3b395;margin-top:6px;letter-spacing:3px}
.hero h1{font-size:25px;margin:0 0 8px;font-weight:700;letter-spacing:.5px}
.hero .sub{font-size:13px;color:#cdbfa6;margin-bottom:12px}
.hero .meta{display:flex;gap:8px;flex-wrap:wrap;font-size:12px;color:#d9cbb0}
.hero .meta span{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.1);border-radius:14px;padding:3px 11px}
.hero .watch{display:inline-flex;gap:6px;align-items:center;background:#e8c98a;color:#2a2117;border-radius:20px;padding:6px 16px;font-size:13px;font-weight:700;text-decoration:none;margin-top:12px}
.nav{position:sticky;top:0;z-index:20;background:rgba(250,248,243,.94);backdrop-filter:blur(12px);border-bottom:1px solid var(--line)}
.nav-in{max-width:1120px;margin:auto;padding:0 24px;display:flex;gap:4px;overflow-x:auto}
.nav a{font-size:13px;color:var(--mut);text-decoration:none;padding:12px 13px;white-space:nowrap;border-bottom:2px solid transparent}
.nav a:hover{color:var(--acc);border-bottom-color:var(--acc)}
.nav .src{margin-left:auto;font-size:11px;color:#a89f8e;white-space:nowrap;padding:12px 0}
main{max-width:1120px;margin:auto;padding:0 24px 80px}
.sec{padding:36px 0 6px}
.sec-h{display:flex;align-items:baseline;gap:12px;margin-bottom:18px;border-bottom:1px solid var(--line);padding-bottom:10px}
.sec-h .no{font-size:12px;font-weight:700;color:var(--gold);letter-spacing:2px}
.sec-h h2{font-size:20px;margin:0;font-weight:700}
.sec-h .sub{font-size:12px;color:var(--mut);margin-left:auto}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:22px 0 0}
.kpi{background:#fff;border:1px solid var(--line);border-radius:12px;padding:16px 8px;text-align:center}
.kpi .n{font-size:24px;font-weight:800;color:var(--ink);letter-spacing:-.5px}
.kpi .l{font-size:12px;color:var(--mut);margin-top:2px}
.panel{background:#fff;border:1px solid var(--line);border-radius:16px;padding:20px}
.ins{display:grid;grid-template-columns:1.05fr .95fr;gap:16px}
.panel h3{margin:0 0 12px;font-size:15px}
.note{font-size:12px;color:#7d7568;margin-top:6px}
.q{padding:9px 0;border-bottom:1px solid #f2efe7;font-size:13px;line-height:1.7}
.q:last-child{border:0}
.jl{color:var(--acc);text-decoration:none;background:#f7eaea;padding:1px 7px;border-radius:6px;font-size:11.5px;white-space:nowrap}
.jl:hover{background:#f0d8d8}
.q .jl{float:right;margin-left:8px}
.summary{background:#fff;border:1px solid var(--line);border-left:4px solid var(--acc);border-radius:14px;padding:18px 22px}
.fold{background:#fff;border:1px solid var(--line);border-radius:16px;padding:0 20px;margin-top:16px}
.fold summary{cursor:pointer;list-style:none;padding:17px 0;font-size:14px;font-weight:600;display:flex;gap:9px;align-items:center}
.fold summary::-webkit-details-marker{display:none}
.fold summary .ic{color:var(--acc);font-size:12px;transition:transform .2s}
.fold[open] summary .ic{transform:rotate(90deg)}
.fold summary .tip{margin-left:auto;font-size:11.5px;color:var(--mut);font-weight:400}
.tl{max-height:430px;overflow:auto;border-top:1px solid var(--line)}
.tl table{width:100%;border-collapse:collapse;font-size:13px}
.tl th{position:sticky;top:0;background:#f8f6f1;text-align:left;padding:8px 10px;color:var(--mut);font-size:12px}
.tl td{border-top:1px solid #f2efe7;padding:7px 10px;vertical-align:top}
.ft{margin-top:34px;text-align:center;color:#a49a88;font-size:11.5px;line-height:1.9}
img{max-width:100%}
/* 通用模块 */
table.tbl{width:100%;border-collapse:collapse;font-size:13px}
table.tbl th{text-align:left;padding:8px 10px;color:var(--mut);font-size:12px;border-bottom:1px solid var(--line)}
table.tbl td{padding:8px 10px;border-bottom:1px solid #f2efe7;vertical-align:top}
.idea{padding:11px 0;border-bottom:1px solid #f2efe7}
.idea:last-child{border:0}
.idea b{font-size:13.5px}
.idea .ev{font-size:12.5px;color:#4a4439;margin-top:3px}
.idea .in{font-size:12.5px;color:var(--mut);margin-top:3px}
.mm{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px}
.mc{background:#f8f6f1;border:1px solid var(--line);border-radius:10px;padding:11px}
.mc h4{margin:0 0 5px;font-size:12.5px;color:var(--acc)}
.mc li{font-size:12px;color:var(--mut);margin:2px 0}
.chips span{display:inline-block;background:#f8f6f1;border:1px solid var(--line);border-radius:14px;padding:3px 11px;margin:0 6px 6px 0;font-size:12px;color:#7a6240}
/* 图表通用 */
.chart-h{font-size:14px;margin:0 0 3px;font-weight:700}
.chart-note{font-size:11.5px;color:var(--mut);margin:0 0 12px}
.bars{background:#fff;border:1px solid var(--line);border-radius:16px;padding:18px 22px}
.brow{display:grid;grid-template-columns:92px 1fr 44px;gap:9px;align-items:center;padding:5px 0}
.blab{font-size:12px;color:var(--fg);text-decoration:none;white-space:nowrap}
.blab:hover{color:var(--acc)}
.btrack{height:15px;background:#f4efe5;border-radius:4px;overflow:hidden}
.bfill{height:100%;border-radius:4px;background:linear-gradient(90deg,#c9a55f,var(--gold))}
.bfill.fall{background:linear-gradient(90deg,#c87979,var(--acc))}
.bval{font-size:11.5px;color:var(--mut);text-align:right;white-space:nowrap}
.succ{background:#fff;border:1px solid var(--line);border-radius:16px;padding:18px 22px;margin-top:16px}
.succ svg{width:100%;height:auto;display:block}
.succ .sn{font-size:11px;fill:#3a3021;font-weight:700}
.succ .st{font-size:9px;fill:#8a7b63}
.succ .sn.fall{fill:#8b2c2c}
.succ .st.fall{fill:#a86a6a}
.panel .gantt{width:100%;height:auto;display:block;margin:2px 0 4px}
.curve{width:100%;height:170px}
/* 历史叙事型：时间轨道 / 本纪卡 / 关键事件 */
.rail{background:#fff;border:1px solid var(--line);border-radius:16px;padding:24px 22px;margin-top:18px}
.rail .cap{font-size:12px;color:var(--mut);margin-bottom:16px}
.track{display:grid;grid-template-columns:repeat(auto-fit,minmax(84px,1fr));gap:4px;position:relative;padding-top:20px}
.track:before{content:"";position:absolute;left:5%;right:5%;top:10px;height:3px;background:linear-gradient(90deg,var(--gold),#c9a55f 55%,var(--acc));border-radius:2px}
.track .yr{text-align:center;position:relative;min-width:0}
.track .yr:before{content:"";position:absolute;top:-13px;left:50%;transform:translateX(-50%);width:9px;height:9px;border-radius:50%;background:var(--gold);border:2px solid #fff;box-shadow:0 0 0 1px var(--gold)}
.track .yr:last-child:before{background:var(--acc);box-shadow:0 0 0 1px var(--acc)}
.track .yr a{font-size:11px;color:var(--fg);text-decoration:none;display:block;line-height:1.35}
.track .yr a:hover{color:var(--acc)}
.track .yr .nm{font-weight:700;font-size:11.5px;display:block}
.track .yr .tm{font-size:10px;color:var(--mut);display:block}
.track .yr .ln{font-size:10px;color:var(--mut);display:block;margin-top:2px}
.emos{display:flex;flex-direction:column;gap:14px}
.emp{background:#fff;border:1px solid var(--line);border-radius:16px;display:grid;grid-template-columns:112px 1fr;overflow:hidden}
.emp .badge{background:linear-gradient(160deg,#2c241b,#4a3a28);color:#f0dcb4;padding:18px 12px;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center}
.emp .badge .ord{font-size:11px;letter-spacing:1px;color:#c9ab73}
.emp .badge .nm{font-size:19px;font-weight:800;margin:4px 0 2px;line-height:1.2}
.emp .badge .ti{font-size:10.5px;color:#bfa982}
.emp .badge .yr{font-size:11px;color:#e8c98a;margin-top:8px;border-top:1px solid rgba(255,255,255,.15);padding-top:7px}
.emp .body{padding:16px 20px 18px}
.emp .body .hd{display:flex;align-items:center;gap:10px;margin-bottom:8px}
.emp .body .hd b{font-size:14px}
.emp .body .desc{font-size:13.5px;color:#4a4439;line-height:1.78}
.emp .body .tags{display:flex;flex-wrap:wrap;gap:6px;margin-top:11px}
.emp .body .tags span{font-size:11px;background:#f7f3ea;border:1px solid #e9e0cd;color:#7a6240;border-radius:12px;padding:2px 9px}
.emp.fall .badge{background:linear-gradient(160deg,#4a1f1f,#7a2b2b);color:#f6d9d9}
.emp.fall .badge .yr{border-color:rgba(255,255,255,.18);color:#f0b9b9}
.emp.fall .body .tags span{background:#fff2f2;border-color:#f0d4d4;color:#9b2c2c}
.evs{background:#fff;border:1px solid var(--line);border-radius:16px;padding:20px 22px}
.ev-item{display:grid;grid-template-columns:78px 1fr;gap:14px;padding:12px 0;border-bottom:1px solid #f0ece2}
.ev-item:last-child{border:0}
.ev-item .when{font-size:12px;color:var(--acc);font-weight:700;line-height:1.5}
.ev-item .when a{display:block}
.ev-item h4{margin:0 0 3px;font-size:14px}
.ev-item p{margin:0;font-size:12.5px;color:var(--mut)}
/* 清单型 */
.steps{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:8px}
.step{background:linear-gradient(150deg,#2c241b,#4a3a28);color:#f0dcb4;border-radius:12px;padding:14px}
.step b{font-size:13px;display:block;color:#e8c98a}
.step .s{font-size:11.5px;color:#cbb995;margin-top:4px;display:block}
.step .h{font-size:11px;color:#a99a7c;margin-top:6px}
.sites{display:flex;flex-direction:column;gap:14px}
.site{background:#fff;border:1px solid var(--line);border-radius:14px;overflow:hidden;display:grid;grid-template-columns:6px 1fr}
.site .side{background:var(--c,#b08d4f)}
.site .inner{padding:15px 18px}
.site h3{margin:0;font-size:16px}
.site .role{font-size:12px;color:var(--mut);margin:2px 0 10px}
.site .row{font-size:13px;line-height:1.7;margin:6px 0;padding-left:26px;position:relative}
.site .row:before{content:attr(data-em);position:absolute;left:0}
.site .nums{margin-top:10px}
.site .nums span{display:inline-block;background:#f8f6f1;border:1px solid var(--line);border-radius:12px;padding:2px 10px;margin:0 6px 6px 0;font-size:11px;color:#7a6240}
body[data-layout="history"] .track{grid-template-columns:repeat(9,1fr)}
@media(max-width:760px){.kpis,.ins,.mm{grid-template-columns:1fr 1fr}.steps{grid-template-columns:1fr 1fr}.brow{grid-template-columns:74px 1fr 38px}.hero .era{width:96px;height:70px}.hero h1{font-size:19px}.emp{grid-template-columns:84px 1fr}.track{grid-template-columns:repeat(5,1fr);row-gap:14px}}
"""


def to_sec(s):
    parts = [int(x) for x in str(s).split(":")]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    return 0


def link_time(text, url):
    """把文本里的 mm:ss 转成跳转链接（转义后处理）。"""
    s = E(text)
    if not url:
        return s
    sep = "&" if "?" in url else "?"
    def repl(m):
        t = m.group(0)
        return '<a class="jl" href="%s%st=%d" target="_blank" rel="noopener">%s</a>' % (
            E(url), sep, to_sec(t), t)
    return TIME_RE.sub(repl, s)


def kpi_html(kpis):
    if not kpis:
        return ""
    return '<div class="kpis">%s</div>' % "".join(
        '<div class="kpi"><div class="n">%s</div><div class="l">%s</div></div>'
        % (E(k.get("n", "")), E(k.get("l", ""))) for k in kpis)


def quotes_html(quotes, url):
    if not quotes:
        return ""
    rows = []
    for q in quotes:
        if isinstance(q, dict):
            text, t = q.get("text", ""), q.get("t")
        else:
            text, t = (q[0], q[1]) if len(q) > 1 else (q[0], None)
        link = link_time(t, url) if t else ""
        rows.append('<div class="q">%s%s</div>' % (E(text), link))
    return "".join(rows)


def timeline_html(items, url):
    if not items:
        return ""
    rows = []
    for x in items:
        when, event = x.get("when", ""), x.get("event", "")
        rows.append('<tr><td>%s</td><td>%s</td></tr>' % (link_time(when, url), E(event)))
    return '<table class="tbl"><tr><th style="width:96px">时间</th><th>事件</th></tr>%s</table>' % "".join(rows)


def mindmap_html(items):
    if not items:
        return ""
    return '<div class="mm">%s</div>' % "".join(
        '<div class="mc"><h4>%s</h4><ul>%s</ul></div>'
        % (E(m.get("title", "")),
           "".join("<li>%s</li>" % E(i) for i in m.get("items", []))) for m in items)


def fold_html(subtitle, url, label="展开完整逐句时间轴"):
    if not subtitle:
        return ""
    rows = "".join(
        '<tr><td>%s</td><td>%s</td></tr>'
        % (link_time("%02d:%02d" % (int(x.get("start", 0)) // 60, int(x.get("start", 0)) % 60), url),
           E(x.get("text", ""))) for x in subtitle)
    return ('<details class="fold"><summary><span class="ic">▶</span>%s'
            '<span class="tip">每句均可点击跳回原视频</span></summary>'
            '<div class="tl"><table><tr><th style="width:92px">时间</th><th>字幕内容</th></tr>%s</table></div>'
            '</details>') % (E(label), rows)


def bars_html(rows, unit="", cap=""):
    """通用条形图。rows: [{name, value, sec, fall}]"""
    if not rows:
        return ""
    mx = max(float(r.get("value", 0)) for r in rows) or 1
    out = ['<div class="bars">']
    if cap:
        out.append('<div class="chart-note">%s</div>' % E(cap))
    for r in rows:
        val = r.get("value", 0)
        w = float(val) / mx * 100
        fall = bool(r.get("fall"))
        sec, url = r.get("sec"), r.get("url", "")
        name = E(r.get("name", ""))
        label = ('<a class="blab" href="%s?t=%d" target="_blank" rel="noopener">%s</a>'
                 % (E(url), int(sec), name)) if (sec is not None and url) else '<span class="blab">%s</span>' % name
        out.append('<div class="brow">%s<div class="btrack"><div class="bfill%s" style="width:%.1f%%"></div></div>'
                   '<span class="bval">%s%s</span></div>' % (label, " fall" if fall else "", w, val, E(unit)))
    out.append("</div>")
    return "".join(out)


def gantt_html(cfg, url):
    """在位甘特图。cfg: {rows:[{name,y0,y1,years,sec,fall}], events:[{owner,year,label,sec}], ymin,ymax}"""
    rows = cfg.get("rows") or []
    if not rows:
        return ""
    w = 560
    x0, x2 = 74, w - 34
    y0, rh, gap = 34, 16, 20
    ymax = y0 + len(rows) * (rh + gap)
    h = ymax + 14
    ymin = cfg.get("ymin", 960)
    ymax_year = cfg.get("ymax", 1127)
    span = max(1, ymax_year - ymin)
    sx = lambda yr: x0 + (yr - ymin) / span * (x2 - x0)
    ticks = cfg.get("ticks") or [ymin, ymin + 40, ymin + 80, ymin + 120, ymax_year - 7, ymax_year]
    out = ['<svg class="gantt" viewBox="0 0 %d %d" role="img" aria-label="在位时间轴">' % (w, h)]
    for yr in ticks:
        x = sx(yr)
        out.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="#eae3d5" stroke-width="0.7"/>' % (x, y0 - 7, x, ymax - 6))
        out.append('<text x="%.1f" y="%d" font-size="9.5" fill="#9c9282" text-anchor="middle">%d</text>' % (x, y0 - 11, yr))
    for i, r in enumerate(rows):
        y = y0 + i * (rh + gap)
        bx, bw = sx(r["y0"]), max(3, sx(r["y1"]) - sx(r["y0"]))
        fill = "#9b2c2c" if r.get("fall") else "#b08d4f"
        op = ".9" if r.get("fall") else ".82"
        sec = r.get("sec", 0)
        out.append('<a href="%s?t=%d" target="_blank" rel="noopener">' % (E(url), int(sec)))
        out.append('<text x="2" y="%.1f" font-size="10.5" fill="#4a4439">%s</text>' % (y + rh * 0.72, E(r["name"])))
        out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%d" rx="3" fill="%s" opacity="%s"/>' % (bx, y, bw, rh, fill, op))
        out.append('<text x="%.1f" y="%.1f" font-size="9.5" fill="%s">%s年</text>'
                   % (bx + bw + 5, y + rh * 0.72, "#9b2c2c" if r.get("fall") else "#7d7568", r.get("years", "")))
        out.append("</a>")
        marks = [m for m in (cfg.get("events") or []) if m.get("owner") == i]
        for k, m in enumerate(marks):
            ex = sx(m["year"])
            ty = y - 3 if k % 2 == 0 else y + rh + 10
            out.append('<a href="%s?t=%d" target="_blank" rel="noopener">' % (E(url), int(m.get("sec", 0))))
            out.append('<circle cx="%.1f" cy="%.1f" r="3" fill="#fff" stroke="%s" stroke-width="1.3"/>' % (ex, y + rh / 2, fill))
            out.append('<text x="%.1f" y="%.1f" font-size="8.5" fill="%s" text-anchor="middle">%s</text>'
                       % (ex, ty, "#9b2c2c" if r.get("fall") else "#6b5a3e", E(m.get("label", ""))))
            out.append("</a>")
    out.append("</svg>")
    return "".join(out)


def succession_html(nodes, url, title="", note=""):
    """传承脉络图。nodes: [{name, sub, sec, fall}]"""
    if not nodes:
        return ""
    n = len(nodes)
    cols = 3
    rows = (n + cols - 1) // cols
    w = 680
    nw, nh = 160, 56
    pos = []
    for i in range(n):
        row, col = divmod(i, cols)
        cc = col if row % 2 == 0 else cols - 1 - col
        pos.append((60 + cc * 210, 16 + row * 110))
    height = 16 + (rows - 1) * 110 + nh + 14
    out = ['<svg viewBox="0 0 %d %d" role="img" aria-label="%s">' % (w, height, E(title or "传承脉络"))]
    out.append('<defs><marker id="sarr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
               '<path d="M2 1L8 5L2 9" fill="none" stroke="#b08d4f" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></marker></defs>')
    for i in range(n - 1):
        ax, ay = pos[i]; bx, by = pos[i + 1]
        if ay == by:
            if bx > ax:
                x1, y1, x2, y2 = ax + nw, ay + 28, bx, by + 28
            else:
                x1, y1, x2, y2 = ax, ay + 28, bx + nw, by + 28
        else:
            x1, y1, x2, y2 = ax + nw / 2, ay + nh, bx + nw / 2, by
        out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#b08d4f" stroke-width="1.5" fill="none" marker-end="url(#sarr)"/>' % (x1, y1, x2, y2))
    for i, node in enumerate(nodes):
        x, y = pos[i]
        fall = bool(node.get("fall"))
        fill = "#fdf0f0" if fall else "#faf6ef"
        stroke = "#d9a5a5" if fall else "#c9b896"
        cls = " fall" if fall else ""
        out.append('<a href="%s?t=%d" target="_blank" rel="noopener">' % (E(url), int(node.get("sec", 0))))
        out.append('<rect x="%d" y="%d" width="%d" height="%d" rx="8" fill="%s" stroke="%s" stroke-width="0.8"/>' % (x, y, nw, nh, fill, stroke))
        out.append('<text class="sn%s" x="%.1f" y="%d" text-anchor="middle">%s</text>' % (cls, x + nw / 2, y + 22, E(node.get("name", ""))))
        out.append('<text class="st%s" x="%.1f" y="%d" text-anchor="middle">%s</text>' % (cls, x + nw / 2, y + 41, E(node.get("sub", ""))))
        out.append("</a>")
    out.append("</svg>")
    head = ('<h3 class="chart-h">%s</h3>' % E(title)) if title else ""
    sub = ('<p class="chart-note">%s</p>' % E(note)) if note else ""
    return '<div class="succ">%s%s%s</div>' % (head, sub, "".join(out))


def density_html(segs, url, cfg=None):
    """按字幕分段句数画柱状密度图。segs: [{start,text}]
    cfg.bounds 给自定义分段边界（秒），配合 labels/fall_from 可以还原历史叙事版密度图；
    不给 bounds 时按每 10 秒分桶。
    """
    cfg = cfg or {}
    bounds = cfg.get("bounds")
    labels = cfg.get("labels") or []
    fall_from = cfg.get("fall_from")
    if bounds:
        bs = [float(b) for b in bounds]
        counts = []
        for i in range(len(bs) - 1):
            counts.append(sum(1 for s in segs if bs[i] <= float(s.get("start", 0)) < bs[i + 1]))
    else:
        buckets = {}
        for s in segs:
            b = int(float(s.get("start", 0)) // 10) * 10
            buckets[b] = buckets.get(b, 0) + 1
        ks = sorted(buckets)
        counts = [buckets[k] for k in ks]
        labels = ["%02d:%02d" % (k // 60, k % 60) for k in ks]
    if not counts:
        return ""
    mx = max(counts) or 1
    w, h = 520, 170
    bw = w / len(counts)
    custom = bool(bounds)
    bar_w, xoff = (bw * 0.6, bw * 0.2) if custom else (bw * 0.7, bw * 0.15)
    bars, labs = [], []
    for i, c in enumerate(counts):
        bh = c / mx * (h - 42)
        x = i * bw + xoff
        col = "#9b2c2c" if (fall_from is not None and i >= int(fall_from)) else "#b08d4f"
        bars.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="3" fill="%s" opacity=".85"/>'
                    % (x, h - 30 - bh, bar_w, bh, col))
        lab = labels[i] if i < len(labels) else "%02d" % i
        labs.append('<text x="%.1f" y="%d" font-size="10" fill="#7d7568" text-anchor="middle">%s</text>'
                    % (i * bw + bw / 2, h - 9, E(lab)))
        labs.append('<text x="%.1f" y="%.1f" font-size="10" fill="#9c9282" text-anchor="middle">%d</text>'
                    % (i * bw + bw / 2, h - 34 - bh, c))
    title = cfg.get("title", "叙事密度")
    note = cfg.get("note", "每 10 秒区间的字幕句数，反映内容密度")
    return ('<div class="panel"><h3>📊 %s</h3><svg class="curve" viewBox="0 0 %d %d" preserveAspectRatio="none">%s%s</svg>'
            '<div class="note">%s</div></div>') % (E(title), w, h, "".join(bars), "".join(labs), E(note))


def rail_html(items, url, cap="点击年份跳到视频对应时刻"):
    """时间轨道：items [{year, name, sec, event}]"""
    if not items:
        return ""
    cells = []
    for x in items:
        sec = x.get("sec")
        tm = _fmt(sec) if sec is not None else x.get("year", "")
        cells.append(
            '<div class="yr"><a href="%s?t=%d" target="_blank" rel="noopener">'
            '<span class="nm">%s</span><span class="tm">%s</span>'
            '<span class="ln">%s</span></a></div>'
            % (E(url), int(sec or 0), E(x.get("name", "")), E(tm), E(x.get("event", ""))))
    cells = "".join(cells)
    return ('<div class="rail"><div class="cap">%s</div><div class="track">%s</div></div>'
            % (E(cap), cells))


def emperors_html(items, url):
    """人物本纪卡：items [{name, title, years, sec, desc, tags, fall}]"""
    if not items:
        return ""
    cards = []
    for i, x in enumerate(items):
        tags = "".join("<span>%s</span>" % E(t) for t in x.get("tags", []))
        head = ('<b>%s · %s</b>' % (E(x.get("name", "")), E(x.get("title", ""))))
        if x.get("sec") is not None:
            head += link_time(_fmt(x["sec"]), url)
        cards.append('<article class="emp%s"><div class="badge">'
                     '<span class="ord">第 %d 位</span><span class="nm">%s</span>'
                     '<span class="ti">%s</span><span class="yr">%s</span></div>'
                     '<div class="body"><div class="hd">%s</div>'
                     '<div class="desc">%s</div><div class="tags">%s</div></div></article>'
                     % (" fall" if x.get("fall") else "", i + 1,
                        E(x.get("name", "")), E(x.get("title", "")),
                        E(x.get("years", "")), head, E(x.get("desc", "")), tags))
    return '<div class="emos">%s</div>' % "".join(cards)


def events_html(items, url):
    """关键事件表：items [{sec, title, desc}]"""
    if not items:
        return ""
    return '<div class="evs">%s</div>' % "".join(
        '<div class="ev-item"><div class="when">%s</div><div><h4>%s</h4><p>%s</p></div></div>'
        % (link_time(_fmt(x.get("sec", 0)), url), E(x.get("title", "")), E(x.get("desc", "")))
        for x in items)


def _fmt(sec):
    sec = int(sec)
    return "%02d:%02d" % (sec // 60, sec % 60)


def render_block(blk, d):
    """渲染一个内容块。"""
    url = d.get("url", "")
    t = blk.get("type", "")
    if t == "text":
        txt = blk.get("text", "")
        return '<div class="summary">%s</div>' % (txt if blk.get("html") else E(txt))
    if t == "kpi":
        return kpi_html(blk.get("items"))
    if t == "quotes":
        return '<div class="panel"><h3>💬 %s</h3>%s</div>' % (E(blk.get("title", "关键原话")), quotes_html(blk.get("items"), url))
    if t == "timeline":
        return '<div class="panel"><h3>🕐 %s</h3>%s</div>' % (E(blk.get("title", "时间线")), timeline_html(blk.get("items"), url))
    if t == "rail":
        return rail_html(blk.get("items"), url, blk.get("cap", "点击年份跳到视频对应时刻"))
    if t == "emperors":
        return emperors_html(blk.get("items"), url)
    if t == "events":
        return events_html(blk.get("items"), url)
    if t == "mindmap":
        return '<div class="panel"><h3>🗺️ 内容地图</h3>%s</div>' % mindmap_html(blk.get("items"))
    if t == "bars":
        rows = blk.get("items") or []
        for r in rows:
            r.setdefault("url", url)
        panel = '<div class="panel"><h3>%s</h3>%s' % (E(blk.get("title", "📊 数据对比")), bars_html(rows, blk.get("unit", ""), blk.get("cap", "")))
        if blk.get("note"):
            panel += '<div class="note">%s</div>' % E(blk["note"])
        return panel + "</div>"
    if t == "gantt":
        note = blk.get("note", "")
        return ('<div class="panel"><h3>%s</h3>%s<div class="note">%s</div></div>'
                % (E(blk.get("title", "📊 在位时间轴")), gantt_html(blk, url), E(note)))
    if t == "succession":
        return succession_html(blk.get("nodes"), url, blk.get("title", ""), blk.get("note", ""))
    if t == "density":
        return density_html(d.get("subtitle") or [], url, blk)
    if t == "grid":
        cls = blk.get("class", "ins")
        return '<div class="%s">%s</div>' % (
            E(cls), "".join(render_block(x, d) for x in (blk.get("blocks") or [])))
    if t == "fold":
        return fold_html(d.get("subtitle") or [], url, blk.get("label", "展开完整逐句时间轴"))
    if t == "steps":
        items = blk.get("items") or []
        return '<div class="steps">%s</div>' % "".join(
            '<div class="step"><b>%s</b><span class="s">%s</span><span class="h">%s</span></div>'
            % (E(x.get("name", "")), E(x.get("sub", "")), E(x.get("hint", ""))) for x in items)
    if t == "sites":
        items = blk.get("items") or []
        cards = []
        for x in items:
            rows = "".join('<div class="row" data-em="%s"><b>%s</b> %s</div>'
                           % (E(x.get("labels", {}).get(k, "·")), E(k), E(v))
                           for k, v in (x.get("detail") or {}).items())
            nums = "".join('<span>%s</span>' % E(n) for n in x.get("nums", []))
            cards.append('<article class="site" style="--c:%s"><div class="side"></div><div class="inner">'
                         '<h3>%s %s</h3><div class="role">%s</div>%s<div class="nums">%s</div></div></article>'
                         % (E(x.get("color", "#b08d4f")), E(x.get("em", "")), E(x.get("name", "")),
                            E(x.get("role", "")), rows, nums))
        return '<div class="sites">%s</div>' % "".join(cards)
    if t == "ideas":
        items = blk.get("items") or []
        return '<div class="panel"><h3>💡 核心观点</h3>%s</div>' % "".join(
            '<div class="idea"><b>%s %s</b><div class="ev">%s</div><div class="in">%s</div></div>'
            % (link_time(x.get("t"), url) if x.get("t") else "", E(x.get("title", "")),
               E(x.get("evidence", "")), E(x.get("interpretation", ""))) for x in items)
    if t == "structure":
        items = blk.get("items") or []
        return '<div class="panel"><h3>📋 结构大纲</h3><table class="tbl">%s</table></div>' % "".join(
            '<tr><td>%s</td><td><b>%s</b></td><td>%s</td></tr>'
            % (link_time(x.get("t"), url) if x.get("t") else "", E(x.get("title", "")), E(x.get("summary", ""))) for x in items)
    return ""


def build(d):
    url = d.get("url", "")
    post_meta = d.get("card", {}) or {}
    p = []
    mark = E(d.get("mark", "视"))
    cover = post_meta.get("cover_url") or d.get("cover_url")
    cover_html = '<img src="%s" referrerpolicy="no-referrer" alt="封面" style="width:132px;border-radius:8px">' % E(cover) if cover else ''
    era = ('<div class="era"><b>%s</b><span>%s</span></div>' % (E(d.get("badge", "视频")), E(d.get("badge_sub", ""))))
    meta = "".join('<span>%s</span>' % E(x) for x in (post_meta.get("meta") or []))
    hero_sub = d.get("hero_sub")
    if hero_sub is None and isinstance(d.get("subtitle"), str):
        hero_sub = d.get("subtitle")
    title = E(d.get("title", "视频速读"))
    page_title = E(d["page_title"]) if d.get("page_title") else title + " · 视频速读"
    p.append('<div class="hero" data-mark="%s"><div class="hero-in">%s%s<div><h1>%s</h1>'
             '<div class="sub">%s</div><div class="meta">%s</div>'
             '<a class="watch" href="%s" target="_blank" rel="noopener">▶ 观看原视频</a>'
             '</div></div></div>'
             % (mark, era, cover_html, title, E(hero_sub or ""), meta, E(url)))

    sections = d.get("sections") or []
    nav = "".join('<a href="#s%d">%s</a>' % (i + 1, E(s.get("nav", s.get("title", "章节"))))
                  for i, s in enumerate(sections))
    note = d.get("source_note", "数据源：DataXAPI / B站 · 真实字幕")
    p.append('<div class="nav"><div class="nav-in">%s<span class="src">%s</span></div></div>' % (nav, E(note)))
    p.append("<main>")
    for blk in (d.get("header_blocks") or []):
        p.append(render_block(blk, d))

    for i, s in enumerate(sections):
        p.append('<section class="sec" id="s%d"><div class="sec-h"><span class="no">%02d</span>'
                 '<h2>%s</h2>%s</div>'
                 % (i + 1, i + 1, E(s.get("title", "")),
                    '<span class="sub">%s</span>' % E(s["sub"]) if s.get("sub") else ""))
        for blk in s.get("blocks") or []:
            p.append(render_block(blk, d))
        p.append("</section>")

    footer = d.get("footer_html") or E(d.get("footer", "视频速读报告 · 时间戳均可点击跳回原视频"))
    p.append('<div class="ft">%s</div></main>' % footer)
    return ('<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="referrer" content="no-referrer">'
            '<title>%s</title><style>%s</style></head><body data-layout="%s">%s</body></html>'
            % (page_title, BASE_CSS, E(d.get("layout", "general")), "".join(p)))


def main():
    ap = argparse.ArgumentParser(description="result.json → 单文件 HTML 视频速读报告")
    ap.add_argument("json_file")
    ap.add_argument("-o", "--output")
    args = ap.parse_args()
    with open(args.json_file, encoding="utf-8") as f:
        d = json.load(f)
    out = build(d)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(out)
        print("wrote", args.output, len(out), "bytes")
    else:
        sys.stdout.write(out)


if __name__ == "__main__":
    main()
