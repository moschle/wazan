"""The wazan mark: the syllables of the name, wa-zan (∪ —), eight times around a centre.

Inner ring: eight shorts (∪), outer ring: eight longs (—), set half a step apart. In the animated
form the longs drift outwards and turn by half a step while the shorts draw together, then all
falls back; the app shows it while it is computing.
"""
import base64

KURZ = "M-4.5,-2.5 A4.5,4.5 0 0 0 4.5,-2.5"
LANG = "M-7,0 H7"

BEWEGUNG = """<style>
@keyframes aus { 0%,12% { transform: translateY(0) } 50% { transform: translateY(-9px) } 88%,100% { transform: translateY(0) } }
@keyframes ein { 0%,12% { transform: translateY(0) } 50% { transform: translateY(4px) } 88%,100% { transform: translateY(0) } }
@keyframes dreh { 0%,12% { transform: rotate(0deg) } 50% { transform: rotate(22.5deg) } 88%,100% { transform: rotate(0deg) } }
.aus { animation: aus 2.8s cubic-bezier(.6,0,.4,1) infinite }
.ein { animation: ein 2.8s cubic-bezier(.6,0,.4,1) infinite }
.dreh { animation: dreh 2.8s cubic-bezier(.6,0,.4,1) infinite; transform-origin: 0 0 }
@media (prefers-reduced-motion: reduce) { .aus, .ein, .dreh { animation: none } }
</style>"""


def rosette(animiert: bool = False, farbe: str = "#000", grund: str = "", rand: float = 0,
            strich: float = 4.2) -> str:
    """The mark as an SVG document. grund: colour of a square behind it; rand: margin around
    that square, in units of the 100-unit drawing (for app icons); strich: stroke width, finer
    for large sizes."""
    innen = "".join(
        f'<g transform="rotate({i * 45})"><g class="ein"><path transform="translate(0,-21)" d="{KURZ}"/></g></g>'
        for i in range(8))
    aussen = "".join(
        f'<g transform="rotate({i * 45 + 22.5})"><g class="aus"><path transform="translate(0,-38)" d="{LANG}"/></g></g>'
        for i in range(8))
    h = 60 if animiert else 50  # room for the longs to drift
    h += rand
    flaeche = f'<rect x="{-h + rand}" y="{-h + rand}" width="{2 * (h - rand)}" height="{2 * (h - rand)}" fill="{grund}"/>' if grund else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-h} {-h} {2 * h} {2 * h}">'
            f'{BEWEGUNG if animiert else ""}{flaeche}'
            f'<g fill="none" stroke="{farbe}" stroke-width="{strich}">{innen}<g class="dreh">{aussen}</g></g></svg>')


def als_daten_uri(svg: str) -> str:
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")
