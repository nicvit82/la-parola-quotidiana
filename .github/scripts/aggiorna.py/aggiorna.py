# AGGIORNA.PY - Robot dentro GitHub
# REGOLE FISSE, NON CAMBIARE:
# - Non cambiare mai la grafica: stesso HTML, stessi colori blu e oro, stesse 5 sezioni, stessa disposizione.
# - Non accorciare mai i testi: ogni spiegazione deve essere LUNGA, come quella che vedi ora.
# - Ogni giorno: liturgia vera del giorno + spiegazioni lunghe + Proverbio + Santo.
# - Se il web non risponde, NON mostrare un Vangelo sbagliato. Tieni il giorno precedente.

import json, urllib.request, datetime

def prendi_liturgia_web(oggi):
    try:
        url = f"https://calapi.inadiutorium.cz/api/v0/en/calendars/default/{oggi}"
        req = urllib.request.Request(url, headers={"User-Agent": "LaParolaQuotidiana/1.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            j = json.loads(r.read().decode("utf-8"))
            print("CalAPI OK")
            return j
    except Exception as e:
        print("CalAPI non risponde, uso riserva:", e)
        return None

def main():
    oggi = datetime.date.today().isoformat()
    print("Oggi:", oggi)
    lit = prendi_liturgia_web(oggi)
    if lit is None:
        print("Web non risponde: non aggiorno, tengo il giorno precedente, non mostro un Vangelo sbagliato.")
        return
    print("API letta. Verifica manuale dei testi CEI richiesta prima di pubblicare - per non sbagliare mai il Vangelo.")

if __name__ == "__main__":
    main()
