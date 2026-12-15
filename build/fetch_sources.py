# -*- coding: utf-8 -*-
"""fetch_sources.py - 仅拉取各公开源到 raw/（CI 用）"""
import re, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RAW = ROOT / "raw"
RAW.mkdir(parents=True, exist_ok=True)

SOURCES = {
    "Guovin/iptv-api":  "https://github.com/Guovin/iptv-api/releases/download/playlist-latest/result.m3u",
    "fanmingming/live": "https://live.fanmingming.com/tv/m3u/ipv6.m3u",
    "iptv-org/cn":      "https://raw.githubusercontent.com/iptv-org/iptv/master/streams/cn.m3u",
    "zbefine/iptv":     "https://raw.githubusercontent.com/zbefine/iptv/main/iptv.m3u",
    "qwerttvv/北京IPTV":  "https://raw.githubusercontent.com/qwerttvv/Beijing-IPTV/master/IPTV-Unicom.m3u",
    "YanG-1989/Gather": "https://raw.githubusercontent.com/YanG-1989/m3u/main/Gather.m3u",
    "maleiyh/Gather":   "https://raw.githubusercontent.com/maleiyh/YanG-1989-m3u/main/Gather.m3u",
}

def main():
    for name, url in SOURCES.items():
        p = RAW / (re.sub(r"[^\w\-]+", "_", name) + ".m3u")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=45) as r:
                data = r.read()
            if len(data) > 500:
                p.write_bytes(data)
                print("OK   %-20s %8d B" % (name, len(data)))
        except Exception as e:
            print("FAIL %-20s %s" % (name, str(e)[:60]))

if __name__ == "__main__":
    main()
