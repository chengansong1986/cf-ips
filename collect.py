import re, urllib.request
from datetime import datetime, timezone, timedelta

REGIONS = ["JP", "KR", "SG", "US", "HK"]
FLAGS = {"JP": "🇯🇵", "KR": "🇰🇷", "SG": "🇸🇬", "US": "🇺🇸", "HK": "🇭🇰"}
PROMO = {"162.159.198.1", "162.159.197.1"}
CAP = 300
# Cloudflare colo -> region
COLO = {"HKG": "HK", "SIN": "SG", "NRT": "JP", "KIX": "JP", "ICN": "KR",
        "LAX": "US", "SJC": "US", "SFO": "US", "SEA": "US", "ORD": "US",
        "DFW": "US", "IAD": "US", "EWR": "US", "ATL": "US", "MIA": "US",
        "DEN": "US", "PHX": "US", "PDX": "US", "SLC": "US", "BOS": "US"}

B = "https://bestcf.tools12345.com"
# (url, forced_region or None)  None = parse region/colo from line tag
SOURCES = []
for cc in REGIONS:  # per-region sources
    SOURCES.append((f"{B}/tiancheng/{cc.lower()}.txt", cc))
    SOURCES.append((f"{B}/s5gy/{cc.lower()}.txt", cc))
for cc in REGIONS:  # YM aggregator per-region (fills KR etc.)
    SOURCES.append((f"https://cfip.ymblog.cc.cd/sub?regions={cc}&count=100&port=443", cc))
for cc in ["JP", "SG", "US"]:
    SOURCES.append((f"{B}/gslege/{cc}.txt", cc))
SOURCES += [
    (f"{B}/tiancheng/all.txt", None), (f"{B}/tiancheng/mini.txt", None),
    (f"{B}/s5gy/all.txt", None), (f"{B}/s5gy/mini.txt", None),
    (f"{B}/gslege/Cfxyz.txt", None),
    ("https://cf.junzhen.qzz.io/best_ips.txt", None),
    ("https://cf.junzhen.qzz.io/best_ips_bj.txt", None),
    ("https://raw.githubusercontent.com/LancelotRar/best-cf-ips/main/best-cf-ip-scanned-top400.txt", None),
    ("https://raw.githubusercontent.com/joname1/BestCFip/main/ipv4.txt", None),
    ("https://raw.githubusercontent.com/svip-s/cloudflare_ip/refs/heads/main/best_ips.txt", None),
    ("https://raw.githubusercontent.com/love-ztm/cfip/refs/heads/main/best_ips.txt", None),
    ("https://zip.cm.edu.kg/all.txt", None),
    # three-network sources (operator/colo tags)
    (f"{B}/wetest/ipv4.txt", None), (f"{B}/uouin/all.txt", None),
    (f"{B}/cfyes/ipv4.txt", None), (f"{B}/cmliu/all.txt", None),
    (f"{B}/cmliu2/all.txt", None), (f"{B}/luoli/all.txt", None),
    (f"{B}/xinyitang3/ipv4.txt", None), (f"{B}/vvhan/ipv4.txt", None),
    ("https://addressesapi.090227.xyz/CloudFlareYes", None),
]
# pure-IP sources (no port/region): go to generic pool in all.txt
PURE_SOURCES = [
    "https://raw.githubusercontent.com/camel52zhang/yxip/main/ip.txt",
    "https://ipdb.api.030101.xyz/?type=bestcfv4",
]
# preferred-domain sources -> domains.txt
DOMAIN_SOURCES = [
    f"{B}/domain/all.txt", f"{B}/domain/mini.txt",
    f"{B}/vps789/top100.txt",
]

LINE = re.compile(r"^(\d{1,3}(?:\.\d{1,3}){3}):(\d{2,5})#?(.*)$")
PURE = re.compile(r"^(\d{1,3}(?:\.\d{1,3}){3})$")
DOMAIN = re.compile(r"^([a-zA-Z0-9.-]+\.[a-zA-Z]{2,}):(\d{2,5})#?(.*)$")

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "cf-ips-collector"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "ignore")

CN = {"日本": "JP", "韩国": "KR", "新加坡": "SG", "美国": "US", "香港": "HK"}
def region_of(tag):
    for cn, cc in CN.items():
        if cn in tag:
            return cc
    tag = tag.upper()
    for cc in REGIONS:
        if re.search(rf"\b{cc}\b", tag):
            return cc
    for colo, cc in COLO.items():
        if re.search(rf"\b{colo}\b", tag):
            return cc
    return None

def score_of(tag):
    t = tag.lower()
    speed = 0.0
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:mb/s|mbps|m\b)", t)
    if m:
        speed = float(m.group(1))
    lat = 9999.0
    m = re.search(r"(\d+(?:\.\d+)?)\s*ms", t)
    if m:
        lat = float(m.group(1))
    # speed-known first (desc), then low latency, source order breaks ties
    return (1 if speed else 0, speed, -lat)

INDEX_URLS = [
    "https://raw.githubusercontent.com/free-nodes/bestcf/main/README.md",
]
URL_RE = re.compile(r"https://[^\s)\]\"'<>]+?\.txt")

def discover(known):
    """Auto-discover new subscription sources from index pages."""
    found = []
    for idx in INDEX_URLS:
        try:
            text = fetch(idx)
        except Exception as e:
            print(f"skip index {idx}: {e}")
            continue
        for url in URL_RE.findall(text):
            url = url.rstrip(".,")
            if url in known or "ipv6" in url.lower():
                continue
            known.add(url)
            found.append(url)
    print(f"discovered {len(found)} new sources")
    return found[:60]

def main():
    known = {u for u, _ in SOURCES} | set(PURE_SOURCES) | set(DOMAIN_SOURCES)
    for url in discover(known):
        if "/domain/" in url or "/vps789/" in url:
            DOMAIN_SOURCES.append(url)
        else:
            SOURCES.append((url, None))
    pools = {cc: [] for cc in REGIONS}
    seen = {cc: set() for cc in REGIONS}
    generic, generic_seen = [], set()
    for url, forced in SOURCES:
        try:
            text = fetch(url)
        except Exception as e:
            print(f"skip {url}: {e}")
            continue
        added = 0
        for raw in text.splitlines():
            m = LINE.match(raw.strip())
            if not m:
                continue
            ip, port, tag = m.group(1), m.group(2), m.group(3)
            if ip in PROMO or port != "443":
                continue
            cc = forced or region_of(tag)
            if cc is None:
                if ip not in generic_seen:
                    generic_seen.add(ip)
                    generic.append((score_of(tag), -len(generic), f"{ip}:{port}#优选"))
                    added += 1
                continue
            if ip in seen[cc]:
                continue
            seen[cc].add(ip)
            pools[cc].append((score_of(tag), -len(pools[cc]), f"{ip}:{port}#{cc}"))
            added += 1
        print(f"{url} -> +{added}")
    for url in PURE_SOURCES:
        try:
            text = fetch(url)
        except Exception as e:
            print(f"skip {url}: {e}")
            continue
        added = 0
        for raw in text.splitlines():
            m = PURE.match(raw.strip())
            if m and m.group(1) not in PROMO and m.group(1) not in generic_seen :
                generic_seen.add(m.group(1))
                generic.append(((0, 0.0, -9999.0), -len(generic), f"{m.group(1)}:443#优选"))
                added += 1
        print(f"{url} -> +{added}")
    domains, dom_seen = [], set()
    for url in DOMAIN_SOURCES:
        try:
            text = fetch(url)
        except Exception as e:
            print(f"skip {url}: {e}")
            continue
        added = 0
        for raw in text.splitlines():
            m = DOMAIN.match(raw.strip())
            if m and m.group(1) not in dom_seen and len(domains) < 200:
                dom_seen.add(m.group(1))
                domains.append(f"{m.group(1)}:{m.group(2)}#优选域名")
                added += 1
        print(f"{url} -> +{added}")
    now = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")
    generic = [x[2] for x in sorted(generic, reverse=True)[:CAP]]
    all_lines = []
    for cc in REGIONS:
        ranked = [x[2] for x in sorted(pools[cc], reverse=True)]
        lines = ranked[:CAP]
        with open(f"{cc.lower()}.txt", "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        all_lines += ranked[:60]  # all.txt: best 60 per region = 300 total
        print(cc, len(lines))
    if len(all_lines) < 300:  # fill shortfall (e.g. KR < 60) with best generic
        all_lines += generic[:300 - len(all_lines)]
    print("generic", len(generic), "domains", len(domains), "all", len(all_lines))
    with open("all.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(all_lines) + "\n")
    with open("domains.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(domains) + "\n")

if __name__ == "__main__":
    main()
