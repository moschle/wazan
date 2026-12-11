"""p3r_abdeckung.py P3R.csv -- share of the couplets in P3R (Shahrestani & Haghir Chehreghani 2025,
1.34 million classical Persian couplets from Ganjoor with their metre, CC BY 4.0) whose metre is in
persian_meters.METREN. Download: https://github.com/m-shahrestani/Prosody-Recognition-in-Persian-Poetry
(dataset/P3R.csv, git lfs). Prints the coverage and the most frequent metres that are missing."""
import collections
import csv
from pathlib import Path
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "src"))
from wazan.persian_meters import METREN

# afāʿīl as written in Ganjoor -> L long, S short
FUSS = {"فع": "L", "فعولن": "SLL", "مفتعلن": "LSSL", "فاعلاتن": "LSLL", "مفاعلن": "SLSL", "فاعلن": "LSL",
        "مفعول": "LLS", "فعلاتن": "SSLL", "مفاعیلن": "SLLL", "مستفعلن": "LLSL", "مفاعیل": "SLLS",
        "فاعلات": "LSLS", "مفعولن": "LLL", "فعلن": "SSL", "فعلات": "SSLS", "فعل": "SL", "متفاعلن": "SSLSL",
        "متفاعلتن": "SSLSSL", "مفاعلتن": "SLSSL", "فاعلُ": "LSS", "متفعلن": "SLSL", "لن": "L", "مستفعل": "LLS",
        "متفاعلاتن": "SSLSLL", "مستفعلتن": "LLSSL", "مفتعلات": "LSSLS", "فاع": "L"}


def muster(prosodie):
    try:
        return "".join(FUSS[f] for f in prosodie.replace("(", " ").replace(")", " ").split())
    except KeyError:
        return None


def bekannt():
    """Our patterns without the free last syllable; final faʿilun and faʿlun count alike; a printed
    line may hold a bayt of two short hemistichs."""
    o = set()
    for _, m in METREN:
        k = m.replace(" ", "")
        for v in (k, k + k):
            o.add(v[:-1])
        if k.endswith("SSL"):
            o.add((k[:-3] + "LL")[:-1])
        if k.endswith("LL"):
            o.add((k[:-2] + "SSL")[:-1])
    return o


if __name__ == "__main__":
    n = collections.Counter(r["PROSODY"].strip() for r in csv.DictReader(Path(sys.argv[1]).read_text(encoding="utf-8").splitlines()))
    o, ges = bekannt(), sum(n.values())
    fehlt = [(c, p) for p, c in n.most_common() if not ((m := muster(p)) and m[:-1] in o)]
    print(f"{ges} couplets, {len(n)} metres, covered {100 * (1 - sum(c for c, _ in fehlt) / ges):.1f} %")
    for c, p in fehlt[:15]:
        print(f"{c:8d}  {100 * c / ges:.2f} %  {p}")
