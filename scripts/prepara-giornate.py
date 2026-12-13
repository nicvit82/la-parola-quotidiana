
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
from immagine_santo import portrait
import subprocess
import sys
import json
import time

oggi = datetime.now(ZoneInfo('Europe/Rome')).date()
failed = []
ready = []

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


def contenuto_valido(d, giorno):
    try:
        return (
            d.get('schema_version') == 8
            and d['data'] == giorno
            and all(
                d['letture'].get(k)
                for k in (
                    'Prima lettura', 'Salmo', 'Vangelo'
                )
            )
            and all(
                d['riflessione'].get(k)
                for k in (
                    'racconto', 'contesto',
                    'meditazione', 'applicazione', 'passo'
                )
            )
            and d.get('versetto_testo')
            and d.get('versetto_traduzione')
        )
    except (ValueError, KeyError, TypeError, AttributeError):
        return False


# Priorita a oggi e ai prossimi due giorni.
# Successivamente recupera i sette giorni precedenti.
offsets = [0, 1, 2] + list(range(-1, -8, -1))

for offset in offsets:
    giorno = (oggi + timedelta(days=offset)).isoformat()
    p = Path('anteprima/data') / (giorno + '.json')

    if p.exists():
        try:
            d = json.loads(p.read_text(encoding='utf-8'))

            if not contenuto_valido(d, giorno):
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

                except Exception as exc:
                    print('Errore immagine:', str(exc), flush=True)

            print('Gia disponibile:', giorno, flush=True)
            ready.append(giorno)
            continue

        except (ValueError, KeyError, TypeError, OSError):
            pass

    success = False

    for attempt in range(2):
        print(
            f'Generazione {giorno}: tentativo {attempt + 1}/2',
            flush=True
        )

        try:
            result = subprocess.run(
                [
                    sys.executable,
                    'scripts/genera-parola.py',
                    giorno,
                    '--force'
                ],
                timeout=420
            )

            if result.returncode == 0 and p.exists():
                d = json.loads(p.read_text(encoding='utf-8'))

                if contenuto_valido(d, giorno):
                    success = True
                    break

        except (
            subprocess.TimeoutExpired,
            OSError,
            ValueError
        ) as exc:
            print('Errore:', str(exc), flush=True)

        if attempt == 0:
            time.sleep(15)

    if success:
        ready.append(giorno)
        print('Giornata pronta:', giorno, flush=True)
    else:
        failed.append(giorno)
        print(
            f'::warning::Generazione non riuscita: {giorno}',
            flush=True
        )

print('Giornate disponibili:', ', '.join(ready), flush=True)

if failed:
    print(
        '::warning::Giornate mancanti: ' + ', '.join(failed),
        flush=True
    )

if not ready:
    sys.exit('Nessuna giornata valida disponibile')

print('Preparazione completata', flush=True)
