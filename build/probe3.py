# -*- coding: utf-8 -*-
"""probe3.py - IPTV 源验证器 v3（线程池 + IPv4 强制 + 跟随重定向）
判定: OK(真实分片可下载) / WEAK(列表正常但分片取不到) / DEAD(不可达)
"""
import re, ssl, time, socket, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin

UA = ("Mozilla/5.0 (Linux; Android 13; SmartTV) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

_CTX = ssl.create_default_context()
_CTX.check_hostname = False
_CTX.verify_mode = ssl.CERT_NONE

_ORIG_GAI = socket.getaddrinfo

def _v4_gai(host, port, family=0, type=0, proto=0, flags=0):
    """强制 IPv4：避免 IPv6 解析在部分网络上挂死"""
    try:
        return _ORIG_GAI(host, port, socket.AF_INET, type or socket.SOCK_STREAM, proto, flags)
    except socket.gaierror:
        return _ORIG_GAI(host, port, family, type, proto, flags)

def force_ipv4():
    socket.getaddrinfo = _v4_gai

def _fetch(url, timeout=7.0):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "identity"})
    return urllib.request.urlopen(req, timeout=timeout, context=_CTX)

def _ms(t0):
    return int((time.time() - t0) * 1000)

def check(url, timeout=7.0):
    t0 = time.time()
    try:
        with _fetch(url, timeout) as r:
            body = r.read(196608)
            final = r.geturl()
            st = r.status
        if st >= 400:
            return ("DEAD", _ms(t0), "http%d" % st, 0)
        if not body:
            return ("DEAD", _ms(t0), "empty", 0)
        if body[:1] == b"\x47" or b"ftyp" in body[:64]:
            return ("OK", _ms(t0), "direct", 0)
        txt = body.decode("utf-8", "ignore")
        if "#EXTM3U" not in txt:
            return ("WEAK", _ms(t0), "notm3u8", 0)
        bw = 0
        if "#EXT-X-STREAM-INF" in txt:
            vs = re.findall(r"#EXT-X-STREAM-INF:[^\n]*?BANDWIDTH=(\d+)[^\n]*?\n([^\n#]+)", txt)
            if not vs:
                return ("WEAK", _ms(t0), "novariant", 0)
            vs.sort(key=lambda x: int(x[0]), reverse=True)
            sub = urljoin(final, vs[0][1].strip())
            bw = int(vs[0][0])
            with _fetch(sub, timeout) as r2:
                txt = r2.read(196608).decode("utf-8", "ignore")
                final = r2.geturl()
        segs = [l.strip() for l in txt.splitlines() if l.strip() and not l.strip().startswith("#")]
        if not segs:
            return ("WEAK", _ms(t0), "noseg", bw)
        for s in reversed(segs[-2:]):
            try:
                with _fetch(urljoin(final, s), timeout) as r3:
                    b3 = r3.read(65536)
                if len(b3) > 1500 and (b3[:1] == b"\x47" or b3[:3] == b"ID3"
                                       or b3[:4] == b"\x00\x00\x00\x01" or b"ftyp" in b3[:64]):
                    return ("OK", _ms(t0), "seg-ok", bw)
            except Exception:
                continue
        return ("WEAK", _ms(t0), "segfail", bw)
    except urllib.error.HTTPError as e:
        return ("DEAD", _ms(t0), "http%d" % e.code, 0)
    except (socket.timeout, TimeoutError):
        return ("DEAD", int(timeout * 1000), "timeout", 0)
    except Exception as e:
        return ("DEAD", _ms(t0), type(e).__name__, 0)

def check_many(urls, workers=48, timeout=7.0):
    force_ipv4()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        res = list(ex.map(lambda u: check(u, timeout), urls))
    return dict(zip(urls, res))

if __name__ == "__main__":
    tests = [
        "https://iptv-org.github.io/iptv/countries/cn.m3u",
        "http://198.204.228.26/live/cctv1hd.m3u8",
        "https://liveplay-srs.voc.com.cn/hls/tv/134_180adf.m3u8",
        "https://live.fanmingming.com/tv/m3u/ipv6.m3u",
        "http://ivi.bupt.edu.cn/hls/btv1.m3u8",
        "https://raw.githubusercontent.com/YanG-1989/m3u/main/Gather.m3u",
    ]
    t = time.time()
    for u, r in check_many(tests, workers=6).items():
        print(r, u)
    print("elapsed %.1fs" % (time.time() - t))
