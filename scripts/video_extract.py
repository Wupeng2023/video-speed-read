#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
video_extract.py — B站视频链接 → 结构化素材包（字幕 + 元数据 + 图片 URL）

默认输出 JSON，供宿主 Agent 组装报告；--text 只输出纯文本字幕。
--out 自动按 bilibili-<BV号>-<日期> 建目录落盘 pack.json。

图片全部是外链，不下载、不存储：
  - cover_url  : 视频封面（view 接口 data.pic，顺带拿到）
  - avatar_url : UP主头像（view 接口 data.owner.face，顺带拿到）
  - shots      : 关键帧雪碧图 + 时间索引（videoshot 接口，可选 --shots）

拿不到字幕直接报错退出，不降级、不编造。

用法（PowerShell / Git Bash / macOS / Linux 通用）：
    $env:BILI_SESSDATA = "你的SESSDATA"        # PowerShell
    # export BILI_SESSDATA="你的SESSDATA"      # Git Bash / macOS / Linux
    python video_extract.py "https://www.bilibili.com/video/BVxxx" --out
    python video_extract.py BVxxx --shots --out
    python video_extract.py BVxxx --text > subs.txt

依赖：仅 Python 标准库。B站字幕必须登录；元数据和图片不需要登录。
"""
import argparse, datetime, html, json, os, re, sys, urllib.request, urllib.error

DEFAULT_OUT_ROOT = r"E:\Workbuddy工作空间\video-speed-read\output"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
API = "https://api.bilibili.com"


def die(msg):
    raise SystemExit("[错误] " + msg)


def cookie_header(required=True):
    cookie = os.environ.get("BILI_COOKIE", "").strip()
    if cookie:
        return cookie
    sess = os.environ.get("BILI_SESSDATA", "").strip()
    if sess:
        return "SESSDATA=" + sess.removeprefix("SESSDATA=")
    if required:
        die("请先设置环境变量 BILI_SESSDATA 或 BILI_COOKIE。B站字幕接口必须登录。")
    return ""


def get_json(url, cookie=""):
    headers = {"User-Agent": UA, "Referer": "https://www.bilibili.com/",
               "Accept": "application/json, text/plain, */*"}
    if cookie:
        headers["Cookie"] = cookie
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        die(f"请求失败 HTTP {e.code}：{url}")
    except urllib.error.URLError as e:
        die(f"网络请求失败：{e.reason}")
    except json.JSONDecodeError:
        die(f"接口返回的不是 JSON：{url}")


def parse_id(s):
    if s.startswith("http"):
        if "b23.tv" in s:
            try:
                req = urllib.request.Request(s, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=20) as r:
                    s = r.geturl()
            except Exception as e:
                die(f"短链解析失败：{e}")
        m = re.search(r"/BV([0-9A-Za-z]{10})", s)
        if m:
            return {"bvid": "BV" + m.group(1)}
        m = re.search(r"/av(\d+)", s) or re.search(r"[?&]aid=(\d+)", s)
        if m:
            return {"aid": m.group(1)}
        die("无法从链接识别 BV 号或 av 号")
    s = s.strip()
    if re.fullmatch(r"BV[0-9A-Za-z]{10}", s):
        return {"bvid": s}
    if re.fullmatch(r"av\d+", s):
        return {"aid": s[2:]}
    die("请提供 B站链接 / BV号 / av号 / b23.tv 短链")


def clean(s):
    s = html.unescape(s or "")
    return re.sub(r"<[^>]+>", "", s).strip()


def fmt_time(sec):
    sec = float(sec)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{s:05.2f}" if h else f"{int(m):02d}:{s:05.2f}"


def https(u):
    if not u:
        return ""
    if u.startswith("//"):
        return "https:" + u
    return u


def extract(url, page=1, lang=None, with_shots=False):
    vid = parse_id(url)
    key = "bvid" if "bvid" in vid else "aid"
    ck = cookie_header(required=False)
    view = get_json(f"{API}/x/web-interface/view?{key}={vid[key]}", ck)
    if view.get("code") != 0:
        die(f"视频信息获取失败：{view.get('message')}（code={view.get('code')}）")
    data = view["data"]
    bvid = data.get("bvid", "")
    pages = data.get("pages") or []
    if not (1 <= page <= len(pages)):
        die(f"分P 超出范围：本视频共 {len(pages)} 个分P")
    part = pages[page - 1]
    cid = part["cid"]
    owner = data.get("owner") or {}
    stat = data.get("stat") or {}

    pack = {
        "source": "bilibili",
        "bvid": bvid,
        "aid": data.get("aid"),
        "page": page,
        "page_count": len(pages),
        "part": part.get("part", ""),
        "url": f"https://www.bilibili.com/video/{bvid}?p={page}",
        "title": clean(data.get("title", "")),
        "desc": clean(data.get("desc", "")),
        "author": clean(owner.get("name", "")),
        "author_mid": owner.get("mid"),
        "cover_url": https(data.get("pic", "")),
        "avatar_url": https(owner.get("face", "")),
        "duration": part.get("duration", data.get("duration", 0)),
        "pubdate": data.get("pubdate"),
        "tname": data.get("tname", ""),
        "stats": {k: stat.get(k) for k in ("view", "danmaku", "reply", "like", "coin", "favorite", "share")},
    }

    # 字幕：必须登录
    ck_sub = cookie_header(required=True)
    p = get_json(f"{API}/x/player/v2?bvid={bvid}&cid={cid}", ck_sub)
    if p.get("code") != 0:
        die(f"字幕列表获取失败：{p.get('message')}")
    subs = ((p.get("data") or {}).get("subtitle") or {}).get("subtitles") or []
    pack["available_langs"] = [x.get("lan", "?") for x in subs]
    if not subs:
        die("该视频没有可获取的字幕，或 Cookie 已失效。"
            "（匿名请求 player/v2 永远返回空字幕列表）")

    if lang:
        chosen = next((x for x in subs if lang.lower() in x.get("lan", "").lower()), None)
        if not chosen:
            die(f"没有语言含 “{lang}” 的轨道；可用：{', '.join(pack['available_langs'])}")
    else:
        chosen = (next((x for x in subs if x.get("lan", "").startswith("zh-Hans")), None)
                  or next((x for x in subs if x.get("lan", "") == "ai-zh"), None)
                  or next((x for x in subs if x.get("lan", "").startswith("zh")), None)
                  or subs[0])
    pack["subtitle_lang"] = chosen.get("lan", "")
    pack["subtitle_kind"] = "ai" if "ai-" in chosen.get("lan", "") else "human"

    sub_url = https(chosen.get("subtitle_url", ""))
    if not sub_url:
        die("字幕地址为空（常见于限流降级），请稍后重试。")
    body = get_json(sub_url, ck_sub).get("body") or []
    if not body:
        die("字幕内容为空（常见于限流降级），请稍后重试。")
    duration = pack["duration"]
    if duration > 60 and len(body) < 10:
        print(f"[警告] 字幕仅 {len(body)} 条但视频长 {duration}s，疑似限流截断，建议重试。", file=sys.stderr)
    pack["subtitle"] = [
        {"start": round(float(x.get("from", 0)), 2),
         "end": round(float(x.get("to", 0)), 2),
         "text": clean(x.get("content", ""))}
        for x in body if clean(x.get("content", ""))
    ]

    # 关键帧雪碧图：公开 CDN，无需登录
    if with_shots:
        shot = get_json(f"{API}/x/player/videoshot?bvid={bvid}&cid={cid}", ck)
        sd = shot.get("data") or {}
        pack["shots"] = {
            "images": [https(u) for u in sd.get("image", [])],
            "index": sd.get("index", []),
            "grid": (sd.get("img_x_len", 0), sd.get("img_y_len", 0)),
            "cell": (sd.get("img_x_size", 0), sd.get("img_y_size", 0)),
        }
        print(f"[信息] 关键帧：{len(pack['shots']['images'])} 张雪碧图，"
              f"{len(pack['shots']['index'])} 个时间点", file=sys.stderr)

    print(f"[信息] {pack['title']} | {pack['author']} | 轨道 {pack['subtitle_lang']} "
          f"| {len(pack['subtitle'])} 条字幕", file=sys.stderr)
    return pack


def main():
    ap = argparse.ArgumentParser(description="B站链接 → 字幕 + 元数据 + 图片 URL")
    ap.add_argument("url")
    ap.add_argument("--text", action="store_true", help="只输出纯文本字幕（供 analyze.py 直接消费）")
    ap.add_argument("--timestamps", action="store_true", help="--text 时每行加时间戳")
    ap.add_argument("--no-meta", action="store_true", help="--text 时不输出标题和简介")
    ap.add_argument("--lang", help="指定字幕轨道，如 ai-zh / zh-Hans / en-US")
    ap.add_argument("--page", type=int, default=1)
    ap.add_argument("--shots", action="store_true", help="附带关键帧雪碧图信息（JSON 模式）")
    ap.add_argument("--out", action="store_true",
                    help="落盘到 output/bilibili-<BV号>-<日期>/pack.json（默认输出到 stdout）")
    ap.add_argument("--out-dir", default=DEFAULT_OUT_ROOT,
                    help=f"--out 的根目录（默认 {DEFAULT_OUT_ROOT}）")
    args = ap.parse_args()

    pack = extract(args.url, args.page, args.lang, args.shots)
    if args.text:
        lines = []
        if not args.no_meta:
            lines += ["# " + pack["title"], pack["desc"][:500], ""]
        for x in pack["subtitle"]:
            lines.append(f"[{fmt_time(x['start'])}] {x['text']}" if args.timestamps else x["text"])
        sys.stdout.write("\n".join(lines) + "\n")
    else:
        payload = json.dumps(pack, ensure_ascii=False, indent=2) + "\n"
        if args.out:
            vid = str(pack.get("bvid") or "unknown")
            day = datetime.date.today().strftime("%Y%m%d")
            out_dir = os.path.join(args.out_dir, f"bilibili-{vid}-{day}")
            os.makedirs(out_dir, exist_ok=True)
            out_path = os.path.join(out_dir, "pack.json")
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(payload)
            print("[信息] 素材已落盘：" + out_path, file=sys.stderr)
            print(out_path)
        else:
            sys.stdout.write(payload)


if __name__ == "__main__":
    main()
