import re, urllib.request
from datetime import datetime, timezone, timedelta

REGIONS = ["JP", "KR", "SG", "US", "HK"]
FLAGS = {"JP": "🇯🇵", "KR": "🇰🇷", "SG": "🇸🇬", "US": "🇺🇸", "HK": "🇭🇰"}
PROMO = {"162.159.198.1", "162.159.197.1"}
CAP = 100

# (url, forced_region or None)  None = parse #CC from line
SOURCES = []
for cc in REGIONS:
    SOURCES.append((f"https://bestcf.tools12345.com/tiancheng/{cc.lower()}.txt", cc))
for cc in ["JP", "SG", "US"]:
    SOURCES.append((f"https://bestcf.tools12345.com/gslege/{cc}.txt", cc))
SOURCES += [
    ("https://cf.junzhen.qzz.io/best_ips.txt", None),
    ("https://cf.junzhen.qzz.io/best_ips_bj.txt", None),
    ("https://raw.githubusercontent.com/LancelotRar/best-cf-ips/main/best-cf-ip-scanned-top400.txt", None),
    ("https://raw.githubusercontent.com/joname1/BestCFip/main/ipv4.txt", None),
    ("https://zip.cm.edu.kg/all.txt", None),
]

LINE = re.compile(r"^(\d{1,3}(?:\.\d{1,3}){3}):(\d{2,5})#?(.*)$")

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "cf-ips-collector"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "ignore")

def main():
    pools = {cc: [] for cc in REGIONS}
    seen = {cc: set() for cc in REGIONS}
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
            ip, port, tag = m.group(1), m.group(2), m.group(3).upper()
            if ip in PROMO:
                continue
            cc = forced
            if cc is None:
                cc = next((r for r in REGIONS if re.search(rf"\b{r}\b", tag)), None)
            if cc is None or ip in seen[cc] or len(pools[cc]) >= CAP:
                continue
            seen[cc].add(ip)
            pools[cc].append(f"{ip}:{port}#{cc} {FLAGS[cc]}")
            added += 1
        print(f"{url} -> +{added}")
    now = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")
    all_lines = []
    for cc in REGIONS:
        lines = pools[cc]
        with open(f"{cc.lower()}.txt", "w", encoding="utf-8") as f:
            f.write(f"# {cc} preferred IPs, updated {now} CST, {len(lines)} entries\n")
            f.write("\n".join(lines) + "\n")
        all_lines += lines
        print(cc, len(lines))
    with open("all.txt", "w", encoding="utf-8") as f:
        f.write(f"# JP/KR/SG/US/HK preferred IPs, updated {now} CST, {len(all_lines)} entries\n")
        f.write("\n".join(all_lines) + "\n")

if __name__ == "__main__":
    main()
