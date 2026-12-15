# -*- coding: utf-8 -*-
"""canon.py - 频道名归一化（浙江优先，最终版）"""
import re, unicodedata

PROV = [
    ("浙江卫视", [r"^浙江卫视$", r"浙江.*卫视"]),
    ("钱江都市", [r"钱江"]),
    ("经济生活", [r"浙江经视", r"^经视", r"经济生活", r"浙江经济(生活)?$"]),
    ("教育科技", [r"浙江教科", r"教育科技", r"教科影视", r"浙江教育$"]),
    ("影视娱乐", [r"浙江影视娱乐", r"^浙江影视$", r"^影视娱乐$"]),
    ("民生休闲", [r"民生休闲", r"浙江民生$"]),
    ("之江纪录", [r"之江纪[录錄]", r"浙江纪录"]),
    ("浙江新闻", [r"浙江新闻", r"浙江公共新闻", r"公共[·\.]?新闻", r"公共[·\.]?新农村"]),
    ("浙江少儿", [r"浙江少儿", r"浙江青少"]),
    ("浙江国际", [r"浙江国际", r"Zhejiang\s*TV\s*International"]),
    ("数码时代", [r"数码时代"]),
    ("留学世界", [r"留学世界"]),
    ("好易购", [r"好易购"]),
]

CITY_MAP = [
    ("杭州", ["杭州", "萧山", "余杭", "临安", "富阳", "桐庐", "建德", "淳安", "临平", "钱塘"]),
    ("宁波", ["宁波", "慈溪", "余姚", "奉化", "镇海", "北仑", "鄞州", "姚江", "象山", "宁海"]),
    ("温州", ["温州", "瑞安", "乐清", "永嘉", "平阳", "苍南", "洞头", "文成", "泰顺", "龙湾", "瓯海"]),
    ("绍兴", ["绍兴", "上虞", "嵊州", "诸暨", "新昌"]),
    ("嘉兴", ["嘉兴", "海宁", "平湖", "桐乡", "嘉善", "海盐"]),
    ("湖州", ["湖州", "德清", "长兴", "安吉"]),
    ("金华", ["金华", "义乌", "东阳", "永康", "兰溪", "浦江", "武义", "磐安"]),
    ("衢州", ["衢州", "衢江", "龙游", "江山", "常山", "开化"]),
    ("台州", ["台州", "温岭", "临海", "玉环", "天台", "仙居", "三门", "椒江", "黄岩", "路桥"]),
    ("丽水", ["丽水", "青田", "龙泉", "缙云", "云和", "遂昌", "松阳", "庆元", "景宁"]),
    ("舟山", ["舟山", "普陀", "岱山", "嵊泗"]),
]

CCTV_NUMS = {1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17}
NOISE = re.compile(r"(Not\s*24/?7|Not24|24/7|IPV[46]|HD|SD|FHD|UHD|高清|超清|超高清|蓝光|备用源?|测试)")

def _clean(n):
    n = unicodedata.normalize("NFKC", n)
    n = NOISE.sub("", n)
    n = re.sub(r"[（(]([^)）]*)[)）]", "", n)
    n = re.sub(r"[\[\]【】「」《》【】]", "", n)
    n = re.sub(r"[\s\u3000·•・\-_/|]+", "", n)
    n = re.sub(r"^(\d+[、.]?)", "", n)
    n = re.sub(r"\d{3,4}[pPiI]$", "", n)
    for ch in "ⅠⅡⅢ":
        n = n.replace(ch, "")
    return n.strip()

def canonical(name):
    if not name:
        return None, None
    n = _clean(name)
    if not n or len(n) > 20:
        return None, None

    is_city = any(k in n for k in sum([v for _, v in CITY_MAP], []))

    for std, pats in PROV:
        for p in pats:
            if re.search(p, n) and not is_city:
                return std, "浙江省级"

    m = re.search(r"CCTV[\-\s]?0?(\d{1,2})(\+|K|k)?", n, re.I)
    if m:
        num, suf = int(m.group(1)), (m.group(2) or "")
        if suf in ("K", "k"):
            return "CCTV-4K", "央视"
        if suf == "+" and num == 5:
            return "CCTV-5+", "央视"
        if num in CCTV_NUMS:
            return "CCTV-%d" % num, "央视"
        return None, None
    if n.upper().startswith("CCTV") or "CGTN" in n.upper():
        return None, None

    for city, keys in CITY_MAP:
        for k in keys:
            if k in n:
                t = re.sub(r"(广播电视台|电视台|频道|台)$", "", n)
                t = re.sub(r"^浙江", "", t)
                if len(t) >= 2:
                    return t, "浙江地市"

    if n.endswith("卫视") and 2 <= len(n) <= 9:
        return n, "其他卫视"
    return None, None

if __name__ == "__main__":
    for s in ["影视娱乐","浙江影视娱乐","南宁影视娱乐","南通影视娱乐","浙江新闻","浙江公共新闻",
              "浙江国际","Zhejiang TV International","之江纪录","浙江数码时代","萧山生活[]",
              "上虞經濟文化[]","新昌新聞綜合[]"]:
        print("%-26s -> %s" % (s, canonical(s)))
