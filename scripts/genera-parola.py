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
from riferimenti import extract_readings
readings = extract_readings(lit)
if not all(readings.get(k) for k in ('Prima lettura','Salmo','Vangelo')):
    raise SystemExit('Riferimenti liturgici incompleti: verificare struttura CEI')
name = saint.title.get_text(' ',strip=True).split(':',1)[-1].split(' - sito ufficiale')[0].strip()
if not name or len(name)>200: raise SystemExit('Nome del santo non confermato')
key = os.environ.get('GEMINI_API_KEY')
if not key: raise SystemExit('Secret GEMINI_API_KEY assente')
data = {'schema_version': 8, 'data':day.date().isoformat(),'letture':readings,'santo':name,'fonte':url,'fonte_santo':saint_url}
from vangelo import gospel
from immagine_santo import portrait, gospel_image
try:
    data.update(gospel(readings['Vangelo']))
except (ValueError, KeyError) as exc:
    print('Vangelo integrale non disponibile:', exc, flush=True)
    data['vangelo_avviso'] = 'Testo integrale non disponibile: consulta la fonte ufficiale.'
data['santo_immagine'] = portrait(name)
data['vangelo_immagine'] = gospel_image(readings['Vangelo'])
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

# Supply verified candidate texts so the reflection is grounded in the actual verse.
# The Gospel reference is the official liturgical reference; the reader has a direct CEI link.
prompt = ("""Scrivi in italiano un percorso quotidiano di lettura cristiana cattolica, originale e accogliente, anche per chi non conosce la Bibbia o non crede. Costruisci un filo narrativo unico, senza ripetere gli stessi concetti, con paragrafi brevi separati da due a capo. Non inventare citazioni, episodi o dettagli storici; non riprodurre testi biblici, non promettere guarigioni, non attribuire sofferenza psicologica a mancanza di fede, non colpevolizzare chi soffre. Non presentare il testo come omelia ufficiale. Distingui il racconto evangelico dall'interpretazione e dalle applicazioni di oggi. Spiega termini religiosi poco comuni quando compaiono. Parti sempre dall'esatto riferimento Vangelo fornito, senza confonderlo con altre letture; se un dettaglio è incerto omettilo. Evita formule vaghe, moralismi e conclusioni stereotipate. Usa il santo fornito e solo dettagli biografici sicuri. Scegli un versetto fra i candidati, coerente con il tema spirituale ma distinto dalle letture; fonda il commento sul suo testo fornito, senza inventare parole. Rispondi solo in JSON, con tutti questi campi stringa:
liturgia_sintesi (35-55 parole: filo conduttore delle letture indicate, senza inventare dettagli), santo_intro (25-40 parole: invito a conoscere il santo), versetto_riferimento (uno dei candidati esattamente come scritto), titolo (breve, specifico al Vangelo), racconto (120-180 parole: racconta in parole proprie chi agisce, cosa accade e come si conclude il brano, senza presupporre che sia stato letto), contesto (120-180 parole: collega esplicitamente l'episodio appena raccontato al libro, al contesto storico e biblico; spiega solo elementi pertinenti), meditazione (200-300 parole: sviluppa il significato spirituale dell'episodio, collegando i gesti e le parole di Gesù alla fede cristiana), applicazione (180-250 parole: passa naturalmente alla vita di oggi con esempi concreti e realistici, senza giudicare il lettore), passo (50-80 parole: proponi un gesto semplice e praticabile oggi), versetto_parafrasi (una frase originale esplicitamente parafrasata), versetto_contesto (100-150 parole: chi parla, a chi, in quale circostanza se nota e cosa significa nel suo contesto), versetto_applicazione (100-150 parole: approfondisci il messaggio specifico e il collegamento al tema del giorno), santo_biografia (220-300 parole, narrativa), santo_curiosita (80-120 parole: fatto documentato o contesto storico sicuro, senza inventare aneddoti), santo_rubrica_titolo (scegli Una pagina di storia, Una scelta decisiva, La prova della fede oppure Una testimonianza), santo_rubrica (80-120 parole, senza ripetizioni), santo_insegnamento (80-120 parole), santo_passo (30-50 parole), santo_preghiera (40-60 parole), preghiera (50-80 parole, collegata al percorso). Le lunghezze sono indicative, non aggiungere riempitivi; punta a circa 1200-1700 parole complessive. Il testo evangelico eventualmente fornito è Riveduta 1927: usalo come base del racconto senza citarlo; se è indicata una porzione di versetto, non ampliare l’interpretazione oltre il riferimento liturgico. Non inventare fatti sul santo: se una curiosità è incerta, spiega il contesto storico generale. Dati: """ + json.dumps(data,ensure_ascii=False) + '\nRiferimenti candidati e testi: ' + json.dumps({r:valid[r]['versetto_testo'] for r in choices},ensure_ascii=False))
import time
required = 'liturgia_sintesi santo_intro titolo racconto contesto meditazione applicazione passo versetto_parafrasi versetto_contesto versetto_applicazione santo_biografia santo_curiosita santo_rubrica_titolo santo_rubrica santo_insegnamento santo_passo santo_preghiera preghiera versetto_riferimento'.split()
# The model may select only verified references. If that still fails, the
# program fixes a verified reference before requesting an entirely new reflection.
for attempt in range(3):
    fixed_ref = choices[0] if attempt else None
    active_choices = [fixed_ref] if fixed_ref else choices
    active_required = [k for k in required if not (fixed_ref and k == 'versetto_riferimento')]
    schema = {'type':'OBJECT','properties':{k:{'type':'STRING'} for k in active_required},'required':active_required}
    active_prompt = prompt
    if fixed_ref:
        active_prompt = prompt.rsplit('\nRiferimenti candidati e testi: ',1)[0]
        active_prompt = active_prompt.replace('Scegli un versetto fra i candidati, coerente con il tema spirituale ma distinto dalle letture; fonda il commento sul suo testo fornito, senza inventare parole.', 'Il versetto è già scelto dal programma: sviluppa il commento esclusivamente sul testo fornito, senza inventare parole. Collega il suo messaggio al Vangelo solo se il legame è naturale.')
        active_prompt = active_prompt.replace('versetto_riferimento (uno dei candidati esattamente come scritto), ', '')
        active_prompt += '\nVersetto obbligatorio (non restituire il campo versetto_riferimento): ' + json.dumps({fixed_ref:valid[fixed_ref]['versetto_testo']},ensure_ascii=False)
        print('Recupero con versetto verificato:', fixed_ref, flush=True)
    else:
        schema['properties']['versetto_riferimento']['enum'] = active_choices
    try:
        response = requests.post('https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent',headers={'x-goog-api-key':key},json={'contents':[{'parts':[{'text':active_prompt}]}],'generationConfig':{'responseMimeType':'application/json','responseSchema':schema,'maxOutputTokens':10000}},timeout=(15,180))
        if not response.ok:
            if response.status_code not in (408,429,500,502,503,504):
                raise SystemExit(f'Gemini HTTP {response.status_code}')
            response.raise_for_status()
        result=response.json()
        candidate=result.get('candidates',[{}])[0]
        text=''.join(p.get('text','') for p in candidate.get('content',{}).get('parts',[]) if not p.get('thought'))
        reflection=json.loads(text)
        missing=[k for k in active_required if not isinstance(reflection.get(k),str) or not reflection[k].strip()]
        if missing: raise ValueError('Campi mancanti: '+', '.join(missing))
        if fixed_ref:
            # Never relabel a response that explicitly claims a different verse.
            if 'versetto_riferimento' in reflection and reflection['versetto_riferimento'] != fixed_ref:
                raise ValueError('Riferimento fuori elenco')
            reflection['versetto_riferimento'] = fixed_ref
        elif reflection['versetto_riferimento'] not in active_choices:
            raise ValueError('Riferimento fuori elenco')
        break
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
        print(f'Gemini tentativo {attempt+1}/3: {type(exc).__name__}',flush=True)
        if isinstance(exc,ValueError) and str(exc).startswith(('Campi mancanti:', 'Riferimento fuori elenco')): print(str(exc),flush=True)
        if attempt==2: raise SystemExit('Generazione non riuscita dopo tre tentativi')
        time.sleep(20*(attempt+1))

data['versetto_riferimento'] = reflection.pop('versetto_riferimento')
data.update(valid[data['versetto_riferimento']])
data['riflessione'] = reflection
output.parent.mkdir(parents=True,exist_ok=True)
output.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
print('Giornata generata:',output)
