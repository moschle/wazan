"""Importiert einen zerlegten Band (gedichte/<ordner>.jsonl) ins Korpus; Nachdrucke werden als Beleg beim Erstdruck
eingetragen (dubletten.json), ebenso Stücke, die korpus_abgleich.py schon unter den Korpusgedichten gefunden hat
(korpus_treffer.json). Aufruf: WAZAN_OCR_BASIS=<basis> python3 band_importieren.py ORDNER"""
import json,sys,logging
from dataclasses import asdict
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import basis
R=basis.ROOT; V=sys.argv[1]
sys.path.insert(0,str(R/"src"))
logging.disable(logging.WARNING)
from wazan.analyzer import EnhancedTajikPoemAnalyzer
from wazan.corpus_core import Corpus
from wazan.abgleich import beleg_vergleichen, dichternamen   # der Wortlaut jedes Nachdrucks bleibt beim Gedicht
from importieren import autor
from trennen import norm
G=basis.OUT/'gedichte'
erst=json.load(open(basis.OUT/'dubletten.json'))
_kt=basis.OUT/'korpus_treffer.json'
im_korpus=json.loads(_kt.read_text(encoding='utf-8')) if _kt.exists() else {}   # Erstbeleg der Basis -> Gedicht-ID im Korpus
_fs=basis.eingabe('fassungen.json')
fassungen=json.load(open(_fs,encoding='utf-8')) if _fs.exists() else {}   # am Bild bestaetigte ueberarbeitete Fassungen
_df=basis.OUT/'datierung.json'
dat=json.load(open(_df,encoding='utf-8')) if _df.exists() else {}
def datierung(k,pm):
    """Zeitraum aus datierung.json, sonst das Jahr der Handkorrektur (pm['datum'], am Seitenbild geprueft)."""
    if dat.get(k): return dat[k]
    j=pm.get('datum')
    if isinstance(j,int): return {"von":j,"bis":j,"vor":None,"nach":None,"seite":pm['page'],"methode":"Jahreszahl beim Gedicht (Handkorrektur am Seitenbild)"}
    return None
_rf=basis.eingabe('rechte.json')
_r=json.load(open(_rf,encoding='utf-8')) if _rf.exists() else {}
def rechte(pm):
    """Rechtsstatus und Verfasser eines Gedichts: je Gedicht (Sammelband, z. B. namuna.py), je Seite oder je Band."""
    s=_r.get('seiten',{}).get(V,{}).get(str(pm['page']))
    if s: return s.get('verfasser'),{k:v for k,v in s.items() if k!='verfasser'}
    return pm.get('verfasser'),pm.get('rechte') or _r.get('baende',{}).get(V)
from werke import werk
def vorpruefung():
    """Gründe, aus denen der Band noch nicht ins Korpus darf (leer: alles da)."""
    g=json.loads((R/'data/import/gattung.json').read_text(encoding='utf-8')).get(V)
    f=[]
    if not g or g.get('gattung')!='lyrik': f.append('data/import/gattung.json nennt den Band nicht als Gedichtband (Impressum lesen, Wortlaut und Seite eintragen)')
    if not (R/'data/import/verzeichnis'/f'{V}.tsv').exists() and not (g or {}).get('kein_verzeichnis'):
        f.append('kein Abgleich mit dem Inhaltsverzeichnis: verzeichnis_abgleich.py --vor-import, oder "kein_verzeichnis": true in gattung.json')
    return f
if vorpruefung(): sys.exit(f'{V} wird nicht eingelesen:\n- '+'\n- '.join(vorpruefung()))
c=Corpus(R/'tajik_corpus')
def jl(v): return {f"{v}#{p['nr']}":p for p in (json.loads(l) for l in open(G/f'{v}.jsonl'))}
cache={}
def find(k):
    v=k.split('#')[0]
    if v not in cache: cache[v]=jl(v)
    pm=cache[v][k]; head=norm(' '.join(pm['lines'][:2]))[:60]
    for p in c.data['poems']:
        cb=p.get('contributor') or {}
        if cb.get('source_filename')==v and cb.get('page')==pm['page'] and norm(p['text'])[:200].find(head[:30])>=0:
            return p
    return None
an=EnhancedTajikPoemAnalyzer(enable_corpus=False)
new=bel=miss=leer=0
for k,pm in jl(V).items():
    if pm.get('uebersetzung'): continue
    e=erst.get(k)
    pid_alt=im_korpus.get(e or k)
    if pid_alt:
        rec=next((p for p in c.data['poems'] if p['id']==pid_alt),None)
        if rec:
            wt,wa,wkw=werk(V)
            wid=c.upsert_work(c.find_author_by_name(wa) or c.upsert_author(wa),wt,**wkw)
            rec['attestations'].append({"work_id":wid,"title_as_given":pm['title'] or pm['lines'][0][:50],"page":pm['page'],"match":"fuzzy_incipit_korpus"}); beleg_vergleichen(rec,rec['attestations'][-1],"\n".join(pm['lines']).strip(), dichternamen(c.data, rec)); bel+=1; continue
    e=erst.get(k)
    if e and e!=k:
        rec=find(e)
        if rec:
            wt,wa,wkw=werk(V)
            wid=c.upsert_work(c.find_author_by_name(wa) or c.upsert_author(wa),wt,**wkw)
            rec['attestations'].append({"work_id":wid,"title_as_given":pm['title'] or pm['lines'][0][:50],"page":pm['page'],"match":"fassung_hand" if k in fassungen else "fuzzy_incipit"}); beleg_vergleichen(rec,rec['attestations'][-1],"\n".join(pm['lines']).strip(), dichternamen(c.data, rec)); bel+=1; continue
        miss+=1
    text="\n".join(pm['lines']).strip()
    try: analysis=json.loads(json.dumps(asdict(an.analyze_poem(text)),default=str))
    except Exception as ex: analysis={"error":str(ex)[:200]}
    if "No valid lines" in analysis.get("error",""):   # nach Abzug des Titels keine Verszeile: Überschrift, Widmung, Splitter
        leer+=1; continue
    vf,rs=rechte(pm)
    if vf:   # Verfasser je Gedicht: an einen vorhandenen Dichter anschliessen (Namensvarianten), sonst neu
        a0=c.find_author_by_name(vf); vf=c.data['authors'][a0]['name'] if a0 else vf
    wt,wa,wkw=werk(V)
    a0=c.find_author_by_name(wa); wa=c.data['authors'][a0]['name'] if a0 else wa
    pid=c.add_poem(title=pm['title'] or pm['lines'][0][:50],text=text,author=vf or autor(V)[0],author_kw={"name_variants":[] if vf else autor(V)[1]},work_title=wt,
      work_author=wa if wa!=(vf or autor(V)[0]) else None,work_kw=wkw,
      analysis=analysis,contributor={"anonymous":True,"source_filename":V,"batch_id":f"ocr_{V}","page":pm['page'],"datierung":datierung(k,pm)})
    if rs:   # gemeinfrei: Grund und Beleg (data/import/<basis>/rechte.json bzw. je Gedicht)
        next(p for p in c.data['poems'] if p['id']==pid)['rechte']=rs
    if pm.get('ergaenzt'):   # Seite fehlt im Scan; Text aus anderer Ausgabe (Quelle und Luecke vermerkt)
        next(p for p in c.data['poems'] if p['id']==pid)['ergaenzt']=pm['ergaenzt']
    if pm.get('teil_von'):   # Doston-Abschnitt oder Stueck einer Reihe: zaehlt einzeln, gehoert zum Ganzen
        next(p for p in c.data['poems'] if p['id']==pid)['teil_von']=pm['teil_von']
    new+=1
c.save(); print('neu',new,'Belege',bel,'Erstbeleg nicht gefunden (als neu)',miss,'ohne Verszeile übergangen',leer,'Korpus',len(c.data['poems']))
from unsicherheiten_liste import melden
_n,_g=melden(V)   # zweiter Scan eines Werks: zuerst die vermerkten unsicheren Stellen der ersten Lesung dagegenhalten
if _n: print(f'{_n} unsichere Stellen desselben Werks, {_g} in diesem Scan gefunden: tajik_corpus/corpus/gegenpruefung_{V}.tsv durchsehen')
