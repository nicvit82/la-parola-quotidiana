
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
from immagine_santo import portrait
import subprocess, sys, json

oggi = datetime.now(ZoneInfo('Europe/Rome')).date()
failed = []

def immagine_valida(image):
    if not isinstance(image, dict):
        return False

    url = image.get('url', '')

    if not isinstance(url, str):
        return False

    if not url.startswith('data/images/'):
        return False

    path = Path('anteprima') / url
    return path.is_file() and path.stat().st_size > 100

for offset in range(3):
    giorno = (oggi + timedelta(days=offset)).isoformat()
    p = Path('anteprima/data') / (giorno + '.json')

    if p.exists():
        try:
            d = json.loads(p.read_text(encoding='utf-8'))

            if (
                d.get('schema_version') != 8
                or d['data'] != giorno
                or not d['letture']['Vangelo']
                or not all(
                    d['riflessione'].get(k)
                    for k in (
                        'racconto', 'contesto',
                        'meditazione', 'applicazione', 'passo'
                    )
                )
                or not d.get('versetto_testo')
                or not d.get('versetto_traduzione')
            ):
                raise ValueError('Contenuto incompleto')

            if not immagine_valida(d.get('santo_immagine')):
                print('Recupero immagine santo:', giorno, flush=True)

                try:
                    nome = d.get('santo', '')
                    image = portrait(nome) if nome else None

                    if immagine_valida(image):
                        d['santo_immagine'] = image
                        p.write_text(
                            json.dumps(d, ensure_ascii=False, indent=2),
                            encoding='utf-8'
                        )
                        print('Immagine aggiornata:', giorno, flush=True)
                    else:
                        print('Immagine non trovata:', giorno, flush=True)

                except Exception as exc:
                    print('Errore recupero immagine:', str(exc), flush=True)

            print('Gia disponibile:', giorno, flush=True)
            continue

        except (ValueError, KeyError, TypeError):
            pass

    result = subprocess.run([
        sys.executable,
        'scripts/genera-parola.py',
        giorno,
        '--force'
    ])

    if result.returncode:
        print('Generazione non riuscita:', giorno, flush=True)
        failed.append(giorno)
    else:
        print('Giornata pronta:', giorno, flush=True)

if failed:
    sys.exit("Giornate mancanti: " + ", ".join(failed))
    
