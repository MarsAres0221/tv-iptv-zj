# -*- coding: utf-8 -*-
"""gen_status.py - 生成 status.html 与 status.json（每次 CI 跑完更新）"""
import json, re, time
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "out"

def main():
    m3u = OUT / "zhejiang.m3u"
    rep = OUT / "report.csv"
    txt = m3u.read_text(encoding="utf-8") if m3u.exists() else ""
    lines = [l for l in txt.splitlines() if l.startswith("#EXTINF")]

    groups = {}
    for l in lines:
        m = re.search(r'group-title="([^"]*)"', l)
        g = m.group(1) if m else "未分组"
        groups[g] = groups.get(g, 0) + 1

    names = []
    ch = OUT / "channels.txt"
    if ch.exists():
        names = [l.strip() for l in ch.read_text(encoding="utf-8").splitlines() if l.strip()]

    # report.csv: 频道,分组,等级,延迟ms,来源,URL
    total = ok = 0
    if rep.exists():
        rows = [x for x in rep.read_text(encoding="utf-8-sig").splitlines() if x.strip()]
        total = max(len(rows) - 1, 0)
        ok = sum(1 for r in rows[1:] if ",OK," in r or r.split(",")[2:3] == ["OK"])

    bj = timezone(timedelta(hours=8))
    now = datetime.now(bj).strftime("%Y-%m-%d %H:%M")
    data = {
        "updated_at": now + " (UTC+8)",
        "updated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "channels": len(names),
        "lines": len(lines),
        "groups": groups,
        "probe": {"total": total, "ok": ok},
        "source_url": "https://marsares0221.github.io/tv-iptv-zj/zhejiang.m3u",
    }
    (ROOT / "status.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    cards = "".join(
        "<div class='k'><span>%s</span><b>%d</b></div>" % (g, c) for g, c in sorted(groups.items())
    )
    items = "".join("<li>%s</li>" % x for x in names)

    html = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>IPTV 自检状态</title>
<style>
:root{color-scheme:dark}
body{margin:0;background:#0e1116;color:#e4e7eb;font:15px/1.7 -apple-system,"Segoe UI",system-ui,sans-serif}
.wrap{max-width:820px;margin:0 auto;padding:48px 24px}
h1{font-size:24px;margin:0 0 4px}
.sub{color:#8892a0;font-size:13px;margin-bottom:26px}
.card{background:#141a22;border:1px solid #222a36;border-radius:12px;padding:20px 24px;margin-bottom:14px}
h2{font-size:12px;color:#7dd3fc;margin:0 0 14px;letter-spacing:1.2px;text-transform:uppercase}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:12px}
.k{background:#161d27;border-radius:10px;padding:13px 15px}
.k span{display:block;font-size:12px;color:#8892a0}
.k b{font-size:21px;font-weight:600}
code{display:block;background:#0a0d12;border:1px solid #222a36;padding:12px 14px;border-radius:8px;
 font:13px/1.6 ui-monospace,Consolas,monospace;color:#9ae6b4;word-break:break-all}
ul.cols{columns:3;column-gap:22px;list-style:none;padding:0;font-size:12.5px;color:#b4bcc8;max-height:400px;overflow:auto}
ul.cols li{padding:2px 0;break-inside:avoid}
.note{color:#7b8494;font-size:13px;margin:0}
a{color:#7dd3fc}
</style></head><body><div class="wrap">
<h1>IPTV 自检状态</h1>
<div class="sub">最后自检：%NOW%</div>

<div class="card"><h2>概览</h2>
<div class="grid">
<div class="k"><span>频道</span><b>%CH%</b></div>
<div class="k"><span>可用线路</span><b>%LINES%</b></div>
<div class="k"><span>候选源</span><b>%TOTAL%</b></div>
<div class="k"><span>通过验证</span><b>%OK%</b></div>
</div></div>

<div class="card"><h2>分组</h2><div class="grid">%CARDS%</div></div>

<div class="card"><h2>订阅地址</h2>
<code>%URL%</code></div>

<div class="card"><h2>频道清单</h2><ul class="cols">%ITEMS%</ul></div>

<div class="card"><h2>说明</h2>
<p class="note">此页由 GitHub Actions 每 12 小时自动生成。验证方式：跟随重定向 → 解析 m3u8 → 真实下载 TS 分片。
可用线路 = 通过分片下载的线路数；候选源 = 本次参与验证的全部线路。</p></div>
</div></body></html>"""
    html = (html.replace("%NOW%", now).replace("%CH%", str(len(names)))
                .replace("%LINES%", str(len(lines))).replace("%TOTAL%", str(total))
                .replace("%OK%", str(ok)).replace("%CARDS%", cards)
                .replace("%URL%", data["source_url"]).replace("%ITEMS%", items))
    (ROOT / "status.html").write_text(html, encoding="utf-8")
    print("status.html / status.json 已生成: 频道 %d 线路 %d 通过 %d/%d" % (len(names), len(lines), ok, total))

if __name__ == "__main__":
    main()