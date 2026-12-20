"""Ersetzt in korrekturen.json den Zeilenanfang "z" (Verstext) durch die Stelle auf der OCR-Seite.

    WAZAN_OCR_BASIS=data/dushanbe_neu_2026-12-17 python3 scripts/import/korrekturen_stellen.py

"zeile" ist die Zeile in pNNNN.txt (ab 1), "zeichen" die Länge des Zeilenanfangs; basis.korrekturen() setzt den
Wortlaut daraus wieder ein. Steht die Zeile nicht wörtlich auf der OCR-Seite, kommt der Wortlaut in die nur lokale
Datei <basis>/korrekturen_text.json. Danach muss trennen.py dieselben Gedichte liefern wie vorher."""
import json
import re

from basis import OUT, eingabe, seiten


def norm(s):
    return re.sub(r"[^а-яёғӣқӯҳҷ]", "", s.lower())


def stelle(zeilen, text):
    """(Zeile ab 1, Zeichen) der ersten Zeile, die mit text beginnt, sonst None."""
    z = norm(text)
    for i, t in enumerate(zeilen, 1):
        if not z:
            if t.strip() == text.strip():
                return i, len(t)
        elif norm(t).startswith(z):
            return i, next(k for k in range(1, len(t) + 1) if len(norm(t[:k])) == len(z))
    return None


def main():
    f, lokal = eingabe("korrekturen.json"), OUT / "korrekturen_text.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    texte = json.loads(lokal.read_text(encoding="utf-8")) if lokal.exists() else {}
    n = 0
    for ordner, eintraege in d.items():
        for j, c in enumerate(eintraege):
            if not c.get("z"):
                continue
            q = seiten(ordner) / f"p{c['s']:04d}.txt"
            st = stelle(q.read_text(encoding="utf-8").split("\n"), c["z"]) if q.exists() else None
            if st:
                neu = {"zeile": st[0], "zeichen": st[1]}
            else:
                neu = {"text": f"{ordner}:{j}"}
                texte.setdefault(ordner, {})[str(j)] = c["z"]
            eintraege[j] = {k: v for a, b in c.items() for k, v in (neu.items() if a == "z" else [(a, b)])}
            n += 1
    if texte:
        lokal.write_text(json.dumps(texte, ensure_ascii=False, indent=1), encoding="utf-8")
    f.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{n} Zeilenanfänge umgestellt, {sum(map(len, texte.values()))} nur lokal")


if __name__ == "__main__":
    main()
