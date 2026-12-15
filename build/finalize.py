# -*- coding: utf-8 -*-
"""finalize.py - 双轮稳定性筛选：只保留两次检测都通过的条目"""
import re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import probe3

ROOT = Path(__file__).parent.parent
src = ROOT / "out" / "zhejiang.m3u"

blocks, name, group = [], None, None
head = None
for line in src.read_text(encoding="utf-8").splitlines():
    s = line.strip()
    if not s:
        continue
    if s.startswith("#EXTM3U"):
        head = s
    elif s.startswith("#EXTINF"):
        name = s.rsplit(",", 1)[-1]
        m = re.search(r'group-title="([^"]*)"', s)
        group = m.group(1) if m else ""
        cur = s
    elif not s.startswith("#"):
        blocks.append((cur, s, name, group))

print("待复验 %d 条" % len(blocks))
res = probe3.check_many([b[1] for b in blocks], workers=64, timeout=8)
good = [b for b in blocks if res[b[1]][0] == "OK"]
print("保留 %d / %d" % (len(good), len(blocks)))

# 每条线路都不留空：若频道只剩备线路也保留
by = {}
for b in good:
    by.setdefault(b[2].split("·")[0], 0)
    by[b[2].split("·")[0]] += 1

lines = ['#EXTM3U x-tvg-url="https://epg.112114.xyz/pp.xml"']
for ext, url, nm, gp in good:
    lines.append(ext)
    lines.append(url)
out = ROOT / "out" / "zhejiang.m3u"
out.write_text("\n".join(lines) + "\n", encoding="utf-8")
(ROOT / "out" / "channels.txt").write_text(
    "\n".join("%s  [%s]" % (k, next(g for e, u, n, g in good if n.split("·")[0] == k)) for k in sorted(by)),
    encoding="utf-8")
print("已写出", out, "频道数", len(by))
lost = [b[2] for b in blocks if res[b[1]][0] != "OK"]
print("剔除:", lost)
