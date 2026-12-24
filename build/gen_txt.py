# -*- coding: utf-8 -*-
"""gen_txt.py - 把验证通过的 zhejiang.m3u 拆成 TVBox/影视仓 live.txt 格式的三个文件
输出到仓库根（Pages 可直接访问）：cctv.txt / weishi.txt / zhejiang.txt
格式：UTF-8 无 BOM、CRLF、分组,#genre#、每频道 1 条最优线路
"""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
M3U = ROOT / "out" / "zhejiang.m3u"
if not M3U.exists():
    M3U = ROOT / "zhejiang.m3u"

def load():
    items, cur = [], None
    for line in M3U.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s.startswith("#EXTINF"):
            name = s.rsplit(",", 1)[-1].strip()
            if "·备" in name:
                cur = None  # txt 只取主线路
                continue
            m = re.search(r'group-title="([^"]*)"', s)
            cur = (name, m.group(1) if m else "")
        elif s and not s.startswith("#") and cur:
            items.append((cur[0], cur[1], s))
            cur = None
    return items

def write_txt(path, group, rows):
    lines = ["%s,#genre#" % group]
    lines += ["%s,%s" % (n, u) for n, u in rows]
    # UTF-8 无 BOM + CRLF
    path.write_bytes(("\r\n".join(lines) + "\r\n").encode("utf-8"))
    print("  %-16s %-6s %d 个频道" % (path.name, group, len(rows)))

def main():
    items = load()
    cctv, ws, zj = [], [], []
    for name, grp, url in items:
        if grp == "央视":
            label = re.sub(r"^CCTV-", "CCTV", name)
            cctv.append((label, url))
        elif grp == "其他卫视":
            ws.append((name, url))
        elif grp in ("浙江省级", "浙江地市"):
            zj.append((name, url))

    # CCTV 按编号数字排序
    def ckey(r):
        m = re.search(r"CCTV(\d+)(\+|K)?", r[0])
        return (int(m.group(1)) if m else 99, m.group(2) or "") if m else (99, "")
    cctv.sort(key=ckey)

    for out_dir in {M3U.parent, ROOT}:
        write_txt(out_dir / "cctv.txt", "央视", cctv)
        write_txt(out_dir / "weishi.txt", "卫视", ws)
        write_txt(out_dir / "zhejiang.txt", "浙江本地", zj)

if __name__ == "__main__":
    main()