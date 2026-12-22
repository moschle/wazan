"""Einmalig (22.12.2026): Farzona, Қатрае аз Мӯлиён, Bd. 1 (2003) ins Korpus.

Drei Fälle, nach Versdeckung (teilbelege.deckung >= 0,7) gegen alle Farzona-Gedichte des Korpus:
  alt    Gedicht aus einem Band bis 2003 vorhanden -> der Druck von 2003 wird Beleg mit Wortlaut
  spaet  bisher nur aus Drucken ab 2014 (Sammelausgabe, Девон) -> die Kennung bleibt, Text und Werk werden die von 2003,
         der Wortlaut von 2014 steht am Beleg
  neu    neues Gedicht
Datierung 1987/1989 nur, wo der Titel im Inhaltsverzeichnis der Erstausgabe steht (titelbeleg_1987_1989.json);
sonst gilt das Druckjahr 2003. Die alte, aus der Stelle in der Sammelausgabe geschätzte Datierung bleibt in
contributor.datierung_vorher.  Aufruf: muliyon_import.py [--ausfuehren]"""
import json
import logging
import re
import sys
from collections import Counter
from pathlib import Path

W = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(W / 'src'), str(W / 'scripts/import')]
logging.disable(logging.WARNING)
from importieren import SAMMELBAENDE  # noqa: E402
from teilbelege import deckung, schluessel  # noqa: E402
from wazan.analyzer import EnhancedTajikPoemAnalyzer  # noqa: E402
from wazan.corpus_core import Corpus, analyse_eintragen, text_hash  # noqa: E402
from wazan.typografie import berichtigen, vermerk  # noqa: E402

V = 'ФАРЗОНА_ҚАТРАЕ_АЗ_МӮЛИЁН_Ҷ_1'
P = [json.loads(z) for z in open(W / f'data/ocr_farzona/gedichte/{V}.jsonl', encoding='utf-8')]
JAHR = json.loads((W / 'data/import/ocr_farzona/titelbeleg_1987_1989.json').read_text(encoding='utf-8'))[V]
WIDMUNG = {85: 1, 170: 1, 267: 1, 334: 1, 336: 3}      # Seite -> Widmungszeilen am Anfang, am Bild gelesen
c = Corpus(W / 'tajik_corpus')
D = c.data
assert not any((p.get('contributor') or {}).get('source_filename') == V for p in D['poems']), 'schon importiert'
F = [p for p in D['poems'] if p['author_id'] == 'A_farzona']


def sch(ls):
    return [k for k in map(schluessel, ls) if len(k) > 3]


def jahr(p):
    return min(D['works'][a['work_id']]['publication_year'] for a in p['attestations'])


K = {p['id']: sch(p['text'].split('\n')) for p in F}
t, j, ort, verl, aufl = SAMMELBAENDE[V]
wid = c.upsert_work('A_farzona', t, source_type='printed', publication_year=j, city=ort, publisher=verl,
                    notes=f'Auswahlausgabe, Bd. 1 von 3; Auflage {aufl}; OCR tgk')
an = EnhancedTajikPoemAnalyzer(enable_corpus=False)
n, stand, vergeben = Counter(), Counter(), set()
for pm in P:
    ls = [re.sub(r'\s+([,.!?;:])', r'\1', x).replace('ІШ', 'Ш') for x in pm['lines']]
    k = WIDMUNG.get(pm['page'], 0)
    beitext = [{'art': 'Beischrift', 'zeile': x} for x in ls[:k]]
    text = '\n'.join(ls[k:]).strip('\n')
    h, q = text_hash(text), sch(ls[k:])
    b = (0, 0, None)
    for p in F:
        if {x[:9] for x in q} & {x[:9] for x in K[p['id']]}:
            kurz, lang = sorted((q, K[p['id']]), key=len)
            b = max(b, (deckung(kurz, lang), -jahr(p), p), key=lambda x: x[:2])
    beleg = {'work_id': wid, 'title_as_given': pm['title'], 'page': pm['page'], 'match': 'versdeckung'}
    J = JAHR.get(str(pm['nr']))
    dat = {'von': J, 'bis': J, 'vor': None, 'nach': None, 'seite': pm['page'],
           'methode': f'Titel im Inhaltsverzeichnis des Bandes von {J} (Mirzoyunus 2022); '
                      'Wortlaut erst aus dem Druck von 2003'} if J else None
    if J:
        beleg['titel_belegt'] = J
    herkunft = {'anonymous': True, 'source_filename': V, 'batch_id': f'ocr_{V}', 'page': pm['page'],
                'erstbeleg_sammelausgabe': True, 'datierung': dat}
    if b[0] >= .7 and -b[1] <= 2003:
        beleg |= {'text': berichtigen(text)[0], 'text_sha256': h}
        if pm['title'].startswith('Ҷӯ мекашад'):
            beleg['luecke'] = 'Druckseite 420 fehlt im Scan (Gedichtende)'
        b[2]['attestations'].append(beleg)
        n['alt'] += 1
        continue
    if b[0] >= .7:
        p = b[2]
        assert p['id'] not in vergeben, p['id']
        vergeben.add(p['id'])
        a = next(x for x in p['attestations'] if x['work_id'] == p['work_id'])
        a |= {'page': p['contributor']['page'], 'match': 'versdeckung', 'text': p['text'],
              'text_sha256': p['text_sha256']}
        herkunft['datierung_vorher'] = p['contributor'].get('datierung')
        text, typo = berichtigen(text)
        for f in ('typografie', 'beitext', 'fassungen'):
            p.pop(f, None)
        p |= {'title': pm['title'], 'work_id': wid, 'text': text, 'text_sha256': h, 'incipit': c._incipit(text),
              'contributor': herkunft, 'attestations': [beleg, *p['attestations']]}
        vermerk(p, typo)
        n['spaet'] += 1
    else:
        i = c.add_poem(title=pm['title'], text=text, author='Farzona', work_title=t, contributor=herkunft)
        p = next(x for x in D['poems'] if x['id'] == i)
        p['attestations'][0] |= beleg
        n['neu'] += 1
    if beitext:
        p['beitext'] = beitext
    analyse_eintragen(p, an)
    stand[J or 2003] += 1
    stand[p['features']['meter_status']] += 1
print(dict(n), dict(stand), 'Korpus', len(D['poems']))
if '--ausfuehren' in sys.argv:
    c.save()
    print('gespeichert')
