"""Two printings of a poem side by side (wazan.synopse) as HTML."""
import html

from wazan.i18n import t


def leiste_html(reihen) -> str:
    """The whole comparison at a glance: one field per row, in reading order, dark where the wording
    differs. A field leads to its row."""
    if len(reihen) < 12 or not any(r["art"] != "gleich" for r in reihen):
        return ""
    felder = "".join(f"<a href='#vers-{i}' class='{r['art']}' title='{html.escape(t('art_' + r['art']))}'></a>"
                     if r["art"] != "gleich" else "<span></span>" for i, r in enumerate(reihen))
    arten = [k for k in ("geaendert", "umgestellt", "entfallen", "neu") if any(r["art"] == k for r in reihen)]
    legende = "".join(f"<span class='eintrag'><span class='feld {k}'></span>{html.escape(t('art_' + k))}</span>" for k in arten)
    return f"<div class='leiste'>{felder}</div><div class='leiste-legende'>{legende}</div>"


def tafel(reihen) -> str:
    """The rows of wazan.synopse as a table: earlier verse, what happened, later verse."""
    def seite(verse, klasse):
        return "<br>".join(f"<span class='nr'>{nr}</span>" + "".join(
            html.escape(x) if art == "gleich" else f"<span class='{'lesung' if art == 'lesung' else klasse}'>{html.escape(x)}</span>"
            for x, art in teile) for nr, teile in verse)
    zeilen = []
    for i, r in enumerate(reihen):
        was = "" if r["art"] == "gleich" else t("art_" + r["art"])
        if r["ziel"]:
            was = f"{was} ({'→' if r['a'] else '←'} {r['ziel']})"
        zeilen.append(f"<tr class='{r['art']}' id='vers-{i}'><td>{seite(r['a'], 'weg')}</td><td class='was'>{html.escape(was)}</td>"
                      f"<td>{seite(r['b'], 'dazu')}</td></tr>")
    return "<table class='synopse'>" + "".join(zeilen) + "</table>"


def stellen(zeilen) -> str:
    """Passages that differ between two printings (fassungsbaum.abweichungen), under the two volumes compared.
    Later volumes that differ in the same passages from the same earlier one stand together."""
    paare, gruppen = {}, {}
    for z in zeilen:
        paare.setdefault((z["von"], z["fassung"]), []).append(z)
    for (von, _), zs in sorted(paare.items(), key=lambda x: (x[1][0]["jahr_b"] or 9999, x[1][0]["jahr_a"] or 9999)):
        gruppen.setdefault((von, tuple((z["art"], z["frueher"], z["spaeter"], z["gesperrt"]) for z in zs)), []).append(zs[0])

    def band(z, k):
        return f"<b>{html.escape(str(z['band_' + k]))}</b> {z['jahr_' + k] or ''}"
    aus = []
    for (_, reihen), zs in gruppen.items():
        aus.append(f"<tr><td>{band(zs[0], 'a')}</td><td class='was'></td><td>{'<br>'.join(band(z, 'b') for z in zs)}</td></tr>")
        for art, a, b, gesperrt in reihen:
            a, b = html.escape(a), html.escape(b)
            if gesperrt:
                a, b = (f"<span class='gesperrt'>{x}</span>" if x else "" for x in (a, b))
            aus.append(f"<tr class='{art}'><td>{a}</td><td class='was'>{html.escape(t('art_' + art))}</td><td>{b}</td></tr>")
    return "<table class='synopse'>" + "".join(aus) + "</table>"
