"""Einmalig (22.12.2026): drei Farzona-Einträge, zu denen der Band von 2003 je zwei Stücke druckt; am Seitenbild geprüft.

P0265  1994 S. 129–132: vor „Ҳоҷат ба ашк рехтанам нест“ steht „* * *“, also zwei Gedichte -> geteilt. Der Schluss
       „Эй, ёр, ёр, ёр!“ (3 Zeilen nach „* * *“) gehört nach dem Druck von 2003 zum zweiten Gedicht.
P0257  1994 S. 121–122 ohne Trennung gedruckt; 2003 und 2014 steht der Schluss als eigenes Gedicht „Себи ситора“
       -> P0257 bleibt, „Себи ситора“ wird eigener Eintrag (datiert 1994, Wiederabdruck).
P0361  1998 und 2014 ein Gedicht; 2003 beginnt die zweite Hälfte nur eine neue Seite, das Verzeichnis führt sie als
       „Фориғ шав“ -> die zwei Belege von 2003 werden einer.
Aufruf: muliyon_doppelt.py [--ausfuehren]"""
import json
import logging
import sys
from pathlib import Path

W = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(W / 'src'), str(W / 'scripts/import')]
logging.disable(logging.WARNING)
from wazan.analyzer import EnhancedTajikPoemAnalyzer  # noqa: E402
from wazan.corpus_core import Corpus, analyse_eintragen, text_hash  # noqa: E402

c = Corpus(W / 'tajik_corpus')
D = c.data
B = {p['id']: p for p in D['poems']}
an = EnhancedTajikPoemAnalyzer(enable_corpus=False)
W94, W03 = 'W_farzona_ояти-ишқ_1994', 'W_farzona_қатрае-аз-мулиен-ҷ-1_2003'
A94 = 'ФАРЗОНА_ОЯТИ_ИШҚ'


def nimm(p, titel):
    """Belege mit diesem Titel aus p herausnehmen."""
    x = [a for a in p['attestations'] if a['title_as_given'] == titel]
    p['attestations'] = [a for a in p['attestations'] if a['title_as_given'] != titel]
    return x


def neu(vorlage, titel, werk, text, belege, herkunft):
    p = {'id': c._next_poem_id(), 'title': titel, 'author_id': 'A_farzona', 'work_id': werk, 'text': text,
         'text_sha256': text_hash(text), 'incipit': c._incipit(text), 'added': vorlage['added'],
         'contributor': herkunft, 'attestations': belege}
    analyse_eintragen(p, an)
    D['poems'].append(p)
    return p


# P0265
p = B['P0265']
z = p['text'].split('\n')
i = z.index('Ҳоҷат ба ашк рехтанам нест,')
rest = [q for q in D['poems'] if q['contributor'].get('source_filename') == A94 and q['text'].startswith('Эй, ёр, ёр')
        or q['contributor'].get('source_filename') == A94 and 'Хуршедҳои гумшударо ҷустуҷӯ' in q['text'] and q is not p]
print('Schluss als eigener Eintrag:', [(q['id'], q['text']) for q in rest])
schluss = json.loads((W / 'data/ocr_farzona/hand_text/muliyon_doppelt.json').read_text(encoding='utf-8'))   # Verstext nur lokal
zwei = [x.replace('«Бо мижжагони', 'Бо мижжагони') for x in z[i:]] + schluss
p['text'] = '\n'.join(z[:i])
p['text_sha256'] = text_hash(p['text'])
p.pop('typografie', None)
print('P0265 fassungen', p.pop('fassungen', None))
analyse_eintragen(p, an)
h = dict(p['contributor'], page=130)
q = neu(p, 'Ҳоҷат ба ашк рехтанам нест,', W94, '\n'.join(zwei),
        [{'work_id': W94, 'title_as_given': '* * *', 'page': 130, 'added': p['added']}, *nimm(p, 'Хуршедҳои гумшуда')], h)
print('geteilt', p['id'], len(z[:i]), p['features']['meter_status'], [a['title_as_given'] for a in p['attestations']],
      '|', q['id'], len(zwei), q['features']['meter_status'], [(a['work_id'][-4:], a['title_as_given']) for a in q['attestations']])
for r in rest:
    D['poems'].remove(r)

# P0257
p = B['P0257']
bel = nimm(p, 'Себи ситора')
bel.sort(key=lambda a: a['work_id'] != W03)
text = bel[0]['text']
s = neu(p, 'Себи ситора', W03, text, bel, {
    'anonymous': True, 'source_filename': 'ФАРЗОНА_ҚАТРАЕ_АЗ_МӮЛИЁН_Ҷ_1', 'batch_id': 'ocr_ФАРЗОНА_ҚАТРАЕ_АЗ_МӮЛИЁН_Ҷ_1',
    'page': bel[0]['page'], 'erstbeleg_sammelausgabe': True,
    'datierung': {'von': 1994, 'bis': 1994, 'vor': None, 'nach': None, 'seite': 121,
                  'methode': '1994 ohne Trennung als Schluss von „Ҳамраҳи баргони ноҷунбон“ (P0257) gedruckt'}})
print('P0257 fassungen', p.get('fassungen'))
s['fassungen'] = [{'poem_id': 'P0257', 'werk': 'Ояти ишқ', 'beziehung': 'wiederabdruck', 'entschieden': True,
                   'quelle': 'Seitenbild 1994, S. 122'}]
print('eigener Eintrag', s['id'], s['features']['meter_status'], [(a['work_id'][-4:], a['title_as_given']) for a in s['attestations']])

# P0361
p = B['P0361']
a, b = [x for x in p['attestations'] if x['work_id'] == W03]
a['text'] = a['text'] + '\n\n' + b['text']
a['text_sha256'] = text_hash(a['text'])
a['hinweis'] = 'Verzeichnis 2003 führt die zweite Hälfte (S. 237) als eigenes Gedicht „Фориғ шав“'
p['attestations'].remove(b)
print('P0361 Belege', [(x['work_id'][-4:], x['title_as_given']) for x in p['attestations']])
print('Korpus', len(D['poems']))
if '--ausfuehren' in sys.argv:
    c.save()
    print('gespeichert')
