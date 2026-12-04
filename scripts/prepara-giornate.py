from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
import subprocess, sys, json
oggi = datetime.now(ZoneInfo('Europe/Rome')).date()
for offset in range(3):
    giorno = (oggi + timedelta(days=offset)).isoformat()
    p = Path('anteprima/data') / (giorno + '.json')
    if p.exists():
        try:
            d = json.loads(p.read_text(encoding='utf-8'))
            if d['data'] != giorno or not d['letture']['Vangelo'] or not d['riflessione']['meditazione']:
                raise ValueError('Contenuto incompleto')
            print('Gia disponibile:', giorno, flush=True)
            continue
        except (ValueError, KeyError, TypeError):
            p.unlink()
    result = subprocess.run([sys.executable, 'scripts/genera-parola.py', giorno])
    if result.returncode:
        print('Generazione non riuscita:', giorno, flush=True)
        if offset == 0:
            sys.exit(1)
    else:
        print('Giornata pronta:', giorno, flush=True)
