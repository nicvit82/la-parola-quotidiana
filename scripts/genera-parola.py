import os, re, json, requests
from testo_biblico import lookup, MARTINI
from bs4 import BeautifulSoup
from datetime import datetime
from zoneinfo import ZoneInfo
day = datetime.now(ZoneInfo('Europe/Rome'))
from pathlib import Path
from datetime import timedelta
import sys
args = [a for a in sys.argv[1:] if a != '--force']
if args: day = datetime.fromisoformat(args[0]).replace(tzinfo=ZoneInfo('Europe/Rome'))
output = Path('anteprima/data') / (day.date().isoformat()+'.json')
if output.exists() and '--force' not in sys.argv: sys.exit(0)
base = 'https://www.chiesacattolica.it/'
date = day.strftime('%Y%m%d')
months = 'gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre'.split()
expected = f'{day.day} {months[day.month-1]} {day.year}'
def page(path):
    url = base + path + '/?data-liturgia=' + date
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    s = BeautifulSoup(r.text, 'html.parser')
    title = s.title.get_text(' ',strip=True) if s.title else ''
    normalized = re.sub(r'\b0([1-9])\b', r'\1', title.lower())
    if expected not in normalized:
        raise SystemExit('Data CEI non confermata nel titolo')
    return s, url
lit, url = page('liturgia-del-giorno')
saint, saint_url = page('santo-del-giorno')
labels = {'prima lettura':'Prima lettura','salmo responsoriale':'Salmo','seconda lettura':'Seconda lettura','vangelo':'Vangelo'}
readings = {}
headings = lit.find_all(re.compile('^h[1-6]$'))
for h in headings:
    label = labels.get(h.get_text(' ',strip=True).lower())
    if not label or label in readings: continue
    nodes = []
    for e in h.next_elements:
        if getattr(e,'name',None) in ('h1','h2'): break
        if getattr(e,'name',None) == 'a' and 'bibbiaedu.it' in e.get('href',''):
            nodes.append(e.get_text(' ',strip=True))
        elif label == 'Salmo' and isinstance(e,str):
            m = re.search(r'\b(?:Dal\s+)?Sal\s+\d+(?:\s*\(\d+\))?',e,re.I)
            if m: nodes.append(m.group())
    if nodes:
        readings[label] = nodes[0] if label == 'Salmo' else ''.join(nodes).strip()
if not all(readings.get(k) for k in ('Prima lettura','Salmo','Vangelo')):
    raise SystemExit('Riferimenti liturgici incompleti: verificare struttura CEI')
name = saint.title.get_text(' ',strip=True).split(':',1)[-1].split(' - sito ufficiale')[0].strip()
if not name or len(name)>200: raise SystemExit('Nome del santo non confermato')
key = os.environ.get('GEMINI_API_KEY')
if not key: raise SystemExit('Secret GEMINI_API_KEY assente')
data = {'schema_version': 4, 'data':day.date().isoformat(),'letture':readings,'santo':name,'fonte':url,'fonte_santo':saint_url}
# Fixed reference rotation; no invented quotations.
refs = ['Sal 119,105','Rm 12,2','Pr 3,5-6','Mt 6,34','Fil 4,6-7','Is 41,10','Gv 15,9','1Cor 13,4-7','Mi 6,8','Gc 1,19','Lc 10,41-42','Ef 4,32','Sal 23,1-4','2Cor 5,17','Gen 12,1-3','Dt 6,4-5','Eb 11,1','1Pt 5,7','Col 3,12-15','Qo 3,1-8','Sap 7,7-10','Sir 2,1-6','Tb 4,15-16','At 2,42','Ap 21,4','Os 6,6','Am 5,24','Gio 2,3','Rut 1,16','Es 3,7-8','Gb 19,25','Ger 29,11','Ez 36,26','Mc 10,45','1Gv 4,19','Gal 5,22-23','1Ts 5,16-18','2Tm 1,7','Tt 3,4-5','Fm 1,16','Gd 1,20-21']
refs += ['2Cor 5,7','Sal 46,2','Sal 34,19','Sal 51,12','Sal 121,1-2','Sal 130,5','Pr 4,23','Pr 15,1','Pr 16,9','Pr 17,17','Pr 19,11','Is 40,31','Is 43,1-2','Is 55,8-9','Lam 3,22-23','Sof 3,17','Mt 5,9','Mt 11,28-30','Mt 7,12','Mt 25,40','Mc 9,24','Lc 6,36','Lc 12,32','Gv 8,12','Gv 14,27','Gv 16,33','Rm 5,3-5','Rm 8,38-39','Rm 12,12','Rm 15,13','1Cor 10,13','2Cor 12,9','Ef 2,10','Ef 4,2','Fil 2,3-4','Col 3,23','1Ts 5,11','Eb 4,16','Eb 10,24','Gc 1,5','Gc 2,17','1Pt 3,15','1Gv 3,18','1Gv 4,7','Ap 3,20']
refs = [r for r in refs if not r.startswith(('Sap ', 'Sir ', 'Tb '))] + list(MARTINI)
# Validate all candidates before sending any reference to Gemini.
valid = {}
for ref in refs:
    try:
        valid[ref] = lookup(ref)
    except (KeyError, ValueError):
        print('Riferimento escluso:', ref, flush=True)
if not valid:
    raise SystemExit('Nessun versetto verificato disponibile')
refs = list(valid)
# Avoid references used recently, and the same book as the Gospel or other readings where possible.
used = []
for file in sorted(output.parent.glob('*.json'), reverse=True):
    if file.stem >= day.date().isoformat(): continue
    try: used.append(json.loads(file.read_text(encoding='utf-8')).get('versetto_riferimento'))
    except (ValueError, OSError): continue
    if len(used) >= 60: break
books = {v.split()[0].lower() for v in readings.values()}
books.discard('dal')
if 'Salmo' in readings: books.add('sal')
choices = [r for r in refs if r not in used and r.split()[0].lower() not in books]
if not choices: choices = [r for r in refs if r not in used] or refs
start = day.date().toordinal() % len(choices)
choices = (choices[start:] + choices[:start])[:24]

prompt = ('Scrivi in italiano una meditazione cattolica originale, calda, concreta, comprensibile anche a chi è lontano dalla fede. Non inventare citazioni, non riprodurre testi biblici, non promettere guarigioni, non attribuire ansia, depressione o sofferenza psicologica a mancanza di fede, non colpevolizzare chi soffre, non presentare il testo come omelia ufficiale. Usa solo il santo e i riferimenti forniti; se incerto sulla biografia evita dettagli non sicuri. Scegli un versetto autonomo fra i riferimenti candidati: deve essere coerente con un tema spirituale del Vangelo, ma non essere la lettura liturgica stessa. Non scegliere riferimenti fuori elenco. Se nessuno è perfettamente coerente, scegli quello più utile per una meditazione distinta. Rispondi solo in JSON con questi campi stringa: versetto_riferimento (uno dei candidati esattamente come scritto), titolo (breve), contesto (80 parole sul Vangelo), meditazione (250 parole), applicazione (60 parole), versetto_parafrasi (una frase originale esplicitamente parafrasata), versetto_contesto (80 parole), versetto_applicazione (80 parole), santo_biografia (120 parole), santo_insegnamento (60 parole), preghiera (50 parole). Dati: '+json.dumps(data,ensure_ascii=False)+'\nRiferimenti candidati: '+json.dumps(choices,ensure_ascii=False))
response = requests.post('https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent',headers={'x-goog-api-key':key},json={'contents':[{'parts':[{'text':prompt}]}],'generationConfig':{'responseMimeType':'application/json','maxOutputTokens':4096}},timeout=90)
if not response.ok: raise SystemExit(f'Gemini HTTP {response.status_code} (verificare chiave, modello e quota)')
result = response.json()
parts = result.get('candidates',[{}])[0].get('content',{}).get('parts',[])
text = ''.join(p.get('text','') for p in parts if not p.get('thought'))
reflection = json.loads(text)
if not all(isinstance(reflection.get(k),str) and reflection[k].strip() for k in ('titolo','contesto','meditazione','applicazione','versetto_parafrasi','versetto_contesto','versetto_applicazione','santo_biografia','santo_insegnamento','preghiera')): raise SystemExit('Meditazione incompleta')
if reflection.get('versetto_riferimento') not in choices: raise SystemExit('Riferimento del versetto fuori elenco')
data['versetto_riferimento'] = reflection.pop('versetto_riferimento')
data.update(valid[data['versetto_riferimento']])
data['riflessione'] = reflection
output.parent.mkdir(parents=True,exist_ok=True)
output.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
print('Giornata generata:',output)
