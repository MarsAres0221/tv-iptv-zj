# -*- coding: utf-8 -*-
"""probe3.py - IPTV 源验证器 v4（识别静态假直播）
判定:
  OK     真实分片可下载，且流随时间推进（非录播/静态切片）
  STATIC 列表正常、分片也能下，但内容是固定录播（序列号不变 或 PDT 时间过期）
  WEAK   列表正常但分片取不到
  DEAD   不可达
"""
import re, ssl, time, socket, urllib.request, urllib.error
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin

UA = ("Mozilla/5.0 (Linux; Android 13; SmartTV) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

_CTX = ssl.create_default_context()
_CTX.check_hostname = False
_CTX.verify_mode = ssl.CERT_NONE

_ORIG_GAI = socket.getaddrinfo

def _v4_gai(host, port, family=0, type=0, proto=0, flags=0):
    try:
        return _ORIG_GAI(host, port, socket.AF_INET, type or socket.SOCK_STREAM, proto, flags)
    except socket.gaierror:
        return _ORIG_GAI(host, port, family, type, proto, flags)

def force_ipv4():
    socket.getaddrinfo = _v4_gai

def _fetch(url, timeout=7.0):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "identity",
        "Cache-Control": "no-cache", "Pragma": "no-cache"})
    return urllib.request.urlopen(req, timeout=timeout, context=_CTX)

def _ms(t0):
    return int((time.time() - t0) * 1000)

def _latest_pdt_ts(txt):
    """返回最新的 PROGRAM-DATE-TIME 的 unix 时间戳，无则 None"""
    best = None
    for m in re.finditer(r"#EXT-X-PROGRAM-DATE-TIME:([^\r\n]+)", txt):
        s = m.group(1).strip()
        try:
            dt = datetime.fromisoformat(s)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            ts = dt.timestamp()
            if best is None or ts > best:
                best = ts
        except Exception:
            continue
    return best

def _seq(txt):
    m = re.search(r"#EXT-X-MEDIA-SEQUENCE:(\d+)", txt)
    return m.group(1) if m else None

def _segs(txt):
    return [l.strip() for l in txt.splitlines() if l.strip() and not l.strip().startswith("#")]

def _looks_media(b):
    return len(b) > 1500 and (b[:1] == b"\x47" or b[:3] == b"ID3"
                              or b[:4] == b"\x00\x00\x00\x01" or b"ftyp" in b[:64])

def check(url, timeout=7.0, verify_realtime=True):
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

        # 点播文件标记
        if "#EXT-X-ENDLIST" in txt:
            return ("STATIC", _ms(t0), "endlist(点播文件)", 0)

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
            if "#EXT-X-ENDLIST" in txt:
                return ("STATIC", _ms(t0), "endlist(点播子列表)", bw)

        # 1) PDT 时间检测（无需等待即可识别）
        pdt_ts = _latest_pdt_ts(txt)
        if pdt_ts is not None:
            drift = time.time() - pdt_ts
            if abs(drift) > 1800:  # 偏差超过 30 分钟即非当前直播
                return ("STATIC", _ms(t0), "pdt过期(%d分钟前)" % int(drift / 60), bw)

        segs = _segs(txt)
        if not segs:
            return ("WEAK", _ms(t0), "noseg", bw)

        seg_ok = False
        for s in reversed(segs[-2:]):
            try:
                with _fetch(urljoin(final, s), timeout) as r3:
                    b3 = r3.read(65536)
                if _looks_media(b3):
                    seg_ok = True
                    break
            except Exception:
                continue
        if not seg_ok:
            return ("WEAK", _ms(t0), "segfail", bw)

        # 带当前时间 PDT 的 HLS 已是实时直播铁证，直接通过
        if pdt_ts is not None:
            return ("OK", _ms(t0), "seg-ok+pdt-live", bw)

        # 2) 无 PDT 的流：按分片时长等待后复测序列号/分片名是否推进
        if verify_realtime:
            durs = [float(x) for x in re.findall(r"#EXTINF:([\d.]+)", txt)]
            seg_dur = max(durs) if durs else 6.0
            wait_s = min(16.0, max(8.0, seg_dur + 4.0))
            for attempt in range(2):
                time.sleep(wait_s)
                try:
                    with _fetch(final, timeout) as r4:
                        txt2 = r4.read(196608).decode("utf-8", "ignore")
                    s2, seg2 = _seq(txt2), _segs(txt2)
                    if (_seq(txt) != s2) or (seg2 != segs):
                        return ("OK", _ms(t0), "seg-ok+live", bw)
                except Exception:
                    pass
            return ("STATIC", _ms(t0), "序列未推进(固定窗口)", bw)

        return ("OK", _ms(t0), "seg-ok", bw)
    except urllib.error.HTTPError as e:
        return ("DEAD", _ms(t0), "http%d" % e.code, 0)
    except (socket.timeout, TimeoutError):
        return ("DEAD", int(timeout * 1000), "timeout", 0)
    except Exception as e:
        return ("DEAD", _ms(t0), type(e).__name__, 0)

def check_many(urls, workers=48, timeout=7.0, verify_realtime=True):
    force_ipv4()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        res = list(ex.map(lambda u: check(u, timeout, verify_realtime), urls))
    return dict(zip(urls, res))