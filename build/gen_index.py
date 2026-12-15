# -*- coding: utf-8 -*-
"""gen_index.py - 生成站点首页（从 channels.txt 和 zhejiang.m3u 读）"""
import re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "out"
SITE = ROOT  # 仓库根即 Pages 根目录

def main():
    m3u = OUT / "zhejiang.m3u"
    ch = OUT / "channels.txt"
    txt = m3u.read_text(encoding="utf-8") if m3u.exists() else ""
    lines = [l for l in txt.splitlines() if l.startswith("#EXTINF")]
    n = len(lines)
    groups = {}
    for l in lines:
        m = re.search(r'group-title="([^"]*)"', l)
        g = m.group(1) if m else "未分组"
        groups[g] = groups.get(g, 0) + 1

    names = []
    if ch.exists():
        for l in ch.read_text(encoding="utf-8").splitlines():
            if l.strip():
                names.append(l.strip())

    cards = "".join(
        "<div class='k'><span>%s</span><b>%d</b></div>" % (g, c)
        for g, c in sorted(groups.items())
    )
    items = "".join("<li>%s</li>" % x for x in names)

    html = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>浙江 IPTV 直播源</title>
<style>
:root{color-scheme:dark}
body{margin:0;background:#0e1116;color:#e4e7eb;font:15px/1.7 -apple-system,"Segoe UI",system-ui,sans-serif}
.wrap{max-width:860px;margin:0 auto;padding:52px 24px}
h1{font-size:27px;margin:0 0 4px;letter-spacing:.5px}
.sub{color:#8892a0;font-size:13px;margin-bottom:30px}
.card{background:#141a22;border:1px solid #222a36;border-radius:12px;padding:22px 24px;margin-bottom:16px}
h2{font-size:12px;color:#7dd3fc;margin:0 0 16px;letter-spacing:1.2px;text-transform:uppercase}
code{display:block;background:#0a0d12;border:1px solid #222a36;padding:13px 15px;border-radius:8px;
 font:13px/1.65 ui-monospace,Consolas,monospace;color:#9ae6b4;word-break:break-all}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:12px}
.k{background:#161d27;border-radius:10px;padding:14px 16px}
.k span{display:block;font-size:12px;color:#8892a0}
.k b{font-size:22px;font-weight:600;color:#e4e7eb}
ol{padding-left:20px;margin:0}ol li{margin:7px 0}
ul.cols{columns:3;column-gap:24px;list-style:none;padding:0;font-size:12.5px;color:#b4bcc8;max-height:420px;overflow:auto}
ul.cols li{padding:2px 0;break-inside:avoid}
.note{color:#7b8494;font-size:13px;margin:0}
</style></head><body><div class="wrap">
<h1>浙江 IPTV 直播源</h1>
<div class="sub">自动验证 · 每日 06:30 / 18:30（北京时间）</div>

<div class="card"><h2>订阅地址</h2>
<code>https://marsares0221.github.io/tv-iptv-zj/zhejiang.m3u</code>
</div>

<div class="card"><h2>播放器</h2>
<ol>
<li><b>PotPlayer</b>：F12 → 粘贴地址</li>
<li><b>TiviMate</b>：添加播放列表 → M3U URL → 粘贴</li>
<li><b>VLC</b>：媒体 → 打开网络串流</li>
</ol>
</div>

<div class="card"><h2>分组构成</h2><div class="grid">%CARDS%</div></div>

<div class="card"><h2>频道清单 (%N%)</h2><ul class="cols">%ITEMS%</ul></div>

<div class="card"><h2>说明</h2>
<p class="note">所有线路均经真实分片下载验证（只看 HTTP 200 不算可用）。浙江省级频道走浙江广电官方 CDN，延迟 84–330ms。
EPG：https://epg.112114.xyz/pp.xml</p>
</div>
</div></body></html>"""
    html = html.replace("%CARDS%", cards).replace("%ITEMS%", items).replace("%N%", str(n))
    (SITE / "index.html").write_text(html, encoding="utf-8")
    print("index.html 已生成，%d 条线路，频道 %d" % (n, len(names)))

if __name__ == "__main__":
    main()