# -*- coding: utf-8 -*-
"""build_final.py - 最终版构建：官方 cztv 优先进线"""
import argparse, csv, re, sys, time, urllib.request
from pathlib import Path
from collections import defaultdict

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RAW, OUT = ROOT / "raw", ROOT / "out"
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(HERE))
from canon import canonical
import probe3

SOURCES = {
    "Guovin/iptv-api":  "https://github.com/Guovin/iptv-api/releases/download/playlist-latest/result.m3u",
    "fanmingming/live": "https://live.fanmingming.com/tv/m3u/ipv6.m3u",
    "iptv-org/cn":      "https://raw.githubusercontent.com/iptv-org/iptv/master/streams/cn.m3u",
    "zbefine/iptv":     "https://raw.githubusercontent.com/zbefine/iptv/main/iptv.m3u",
    "qwerttvv/北京IPTV":  "https://raw.githubusercontent.com/qwerttvv/Beijing-IPTV/master/IPTV-Unicom.m3u",
    "YanG-1989/Gather": "https://raw.githubusercontent.com/YanG-1989/m3u/main/Gather.m3u",
    "maleiyh/Gather":   "https://raw.githubusercontent.com/maleiyh/YanG-1989-m3u/main/Gather.m3u",
}

# 浙江广电官方 CDN（cztv.com）：号段稳定，优先级最高
Cztv = {
    "浙江卫视": 1, "钱江都市": 2, "经济生活": 3, "教育科技": 4,
    "民生休闲": 6, "浙江新闻": 7, "浙江少儿": 8, "浙江国际": 10,
    "之江纪录": 12, "数码时代": 13,
}
CZTV_TPL = [
    "http://ali-m-l.cztv.com/channels/lantian/channel%03d/720p.m3u8",
    "https://ali-m-l.cztv.com/channels/lantian/channel%03d/1080p.m3u8",
]
CZTV_LOGO = "https://live.fanmingming.cn/tv/%s.png"

GROUP_ORDER = {"浙江省级": 0, "浙江地市": 1, "央视": 2, "其他卫视": 3}
ATTR = re.compile(r'([a-zA-Z0-9\-]+)="([^"]*)"')
EPG = "https://epg.112114.xyz/pp.xml"


def fetch_all():
    RAW.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        p = RAW / (re.sub(r"[^\w\-]+", "_", name) + ".m3u")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=40) as r:
                data = r.read()
            if len(data) > 500:
                p.write_bytes(data)
                print("  OK   %-20s %8d B  %4d 条" % (name, len(data), data.count(b"#EXTINF")))
        except Exception as e:
            print("  FAIL %-20s %s" % (name, str(e)[:50]))


def parse_m3u(p):
    out, cur = [], None
    for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("#EXTINF"):
            attrs = dict(ATTR.findall(s))
            nm = s.rsplit(",", 1)[-1].strip() if "," in s else ""
            cur = {"name": nm or attrs.get("tvg-name", ""), "attrs": attrs}
        elif s.startswith("#"):
            continue
        elif cur is not None:
            cur["url"] = s
            out.append(cur)
            cur = None
    return out


def official_entries():
    """浙广电官方源，逐条实测"""
    cands = []
    for std, num in Cztv.items():
        for tpl in CZTV_TPL:
            cands.append({"std": std, "group": "浙江省级",
                          "url": tpl % num,
                          "logo": CZTV_LOGO % std, "src": "cztv-official"})
    res = probe3.check_many([c["url"] for c in cands], workers=24, timeout=8)
    ok = []
    for c in cands:
        lvl, ms, why, bw = res[c["url"]]
        if lvl == "OK":
            c.update(level=lvl, ms=ms, why=why, bw=bw)
            ok.append(c)
    print("     官方源可用 %d / %d" % (len(ok), len(cands)))
    return ok


def main(workers=80, timeout=6.0, keep=2):
    print("[1/5] 拉取第三方源")
    fetch_all()
    print("[2/5] 抓官方 CDN")
    official = official_entries()

    print("[3/5] 归一化第三方")
    entries, seen = list(official), {e["url"] for e in official}
    for p in sorted(RAW.glob("*.m3u")):
        items, hit = parse_m3u(p), 0
        for it in items:
            std, grp = canonical(it["name"])
            u = it.get("url")
            if not std or not u or u in seen:
                continue
            seen.add(u)
            entries.append({"std": std, "group": grp, "url": u,
                            "logo": it["attrs"].get("tvg-logo", ""), "src": p.stem})
            hit += 1
        print("     %-30s %4d/%5d" % (p.stem, hit, len(items)))
    print("     候选 %d 条" % len(entries))

    print("[4/5] 真实验证第三方（并发 %d）" % workers)
    third = [e for e in entries if e["src"] != "cztv-official"]
    t0 = time.time()
    res = probe3.check_many([e["url"] for e in third], workers=workers, timeout=timeout)
    for e in third:
        lvl, ms, why, bw = res[e["url"]]
        e.update(level=lvl, ms=ms, why=why, bw=bw)
    print("     OK %d / %d   %.0fs" % (sum(1 for e in third if e["level"] == "OK"), len(third), time.time() - t0))

    ok = [e for e in entries if e.get("level") == "OK"]
    by = defaultdict(list)
    for e in ok:
        by[e["std"]].append(e)

    picked = []
    for std, lst in by.items():
        lst.sort(key=lambda x: (0 if x["src"] == "cztv-official" else 1,
                                x["ms"] if x["ms"] else 99999))
        for i, e in enumerate(lst[:keep]):
            d = dict(e)
            d["display"] = std if i == 0 else "%s·备%d" % (std, i)
            picked.append(d)
    picked.sort(key=lambda e: (GROUP_ORDER.get(e["group"], 9), e["std"],
                               0 if "备" not in e["display"] else 1))

    print("[5/5] 写出")
    lines = ['#EXTM3U x-tvg-url="%s"' % EPG]
    for e in picked:
        logo = ' tvg-logo="%s"' % e["logo"] if e["logo"] else ""
        lines.append('#EXTINF:-1 tvg-id="%s" tvg-name="%s"%s group-title="%s",%s'
                     % (e["std"], e["std"], logo, e["group"], e["display"]))
        lines.append(e["url"])
    (OUT / "zhejiang.m3u").write_text("\n".join(lines) + "\n", encoding="utf-8")

    with open(OUT / "report.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["频道", "分组", "等级", "延迟ms", "来源", "URL"])
        for e in sorted(entries, key=lambda x: (GROUP_ORDER.get(x["group"], 9), x["std"])):
            w.writerow([e["std"], e["group"], e.get("level", "-"), e.get("ms", 0), e["src"], e["url"]])

    stat = defaultdict(int)
    for e in picked:
        stat[e["group"]] += 1
    order = {}
    for e in picked:
        order.setdefault(e["std"], e["group"])
    (OUT / "channels.txt").write_text(
        "\n".join("%s  [%s]" % (k, v) for k, v in
                  sorted(order.items(), key=lambda kv: (GROUP_ORDER.get(kv[1], 9), kv[0]))),
        encoding="utf-8")

    print("     条目 %d / 频道 %d" % (len(picked), len(order)))
    for g in sorted(stat, key=lambda x: GROUP_ORDER.get(x, 9)):
        print("       %-8s %3d 条" % (g, stat[g]))
    zj_prov = [e["std"] for e in picked if e["group"] == "浙江省级"]
    print("     浙江省级: %s" % "、".join(sorted(set(zj_prov))))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=80)
    ap.add_argument("--timeout", type=float, default=6.0)
    ap.add_argument("--keep", type=int, default=2)
    a = ap.parse_args()
    main(a.workers, a.timeout, a.keep)
