
import requests
import re
import hashlib
from pathlib import Path
from bs4 import BeautifulSoup

H = {
    'User-Agent': 'UnaVoceNellaStrada/1.8.4 (unavocenellastrada@gmail.com)'
}

COMMONS = 'https://commons.wikimedia.org/w/api.php'
WIKI = 'https://it.wikipedia.org/w/api.php'


def api(url, **params):
    r = requests.get(
        url,
        params={
            'action': 'query',
            'format': 'json',
            **params
        },
        headers=H,
        timeout=15
    )
    r.raise_for_status()
    return r.json()['query']['pages']


def asset(filename, width=640):
    try:
        filename = re.sub(
            r'^File:', '', filename, flags=re.I
        )

        p = next(iter(api(
            COMMONS,
            titles='File:' + filename,
            redirects=1,
            prop='imageinfo',
            iiprop='url|extmetadata|mime',
            iiurlwidth=width
        ).values()))

        if not p.get('imageinfo'):
            print(
                'DEBUG File non trovato:',
                filename,
                flush=True
            )
            return None

        i = p['imageinfo'][0]
        m = i.get('extmetadata', {})
        lic = m.get('LicenseShortName', {}).get('value', '')

        print(
            'DEBUG Wikimedia:',
            filename,
            repr(lic),
            'Restrictions:',
            repr(m.get('Restrictions')),
            flush=True
        )

        if not re.fullmatch(
            r'(Public domain|Public Domain Mark(?: 1\.0)?|PDM|CC0(?: 1\.0)?|CC BY(?:-SA)? [1-4]\.0)',
            lic,
            re.I
        ):
            print('Licenza non accettata:', lic, flush=True)
            return None

        restrictions = m.get('Restrictions', {}).get('value', '')

        if restrictions:
            print(
                'Restrizioni presenti:',
                restrictions,
                flush=True
            )
            return None

        url = i.get('thumburl') or i['url']
        source = i['descriptionurl']

        if not url.startswith('https://upload.wikimedia.org/'):
            print('URL immagine non valido:', url, flush=True)
            return None

        if not source.startswith('https://commons.wikimedia.org/'):
            return None

        ext = {
            'image/jpeg': 'jpg',
            'image/png': 'png',
            'image/gif': 'gif',
            'image/webp': 'webp'
        }.get(i.get('mime'))

        if not ext:
            print(
                'Formato non supportato:',
                i.get('mime'),
                flush=True
            )
            return None

        path = Path('anteprima/data/images') / (
            hashlib.sha256(url.encode()).hexdigest()[:20]
            + '.' + ext
        )

        if not path.exists() or path.stat().st_size <= 100:
            r = requests.get(
                url,
                headers=H,
                timeout=20
            )
            r.raise_for_status()

            if not r.headers.get('Content-Type', '').startswith('image/'):
                print('Risposta non valida:', url, flush=True)
                return None

            if not 100 < len(r.content) < 3000000:
                print(
                    'Dimensione immagine non valida:',
                    len(r.content),
                    flush=True
                )
                return None

            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(r.content)

        artist = BeautifulSoup(
            m.get('Artist', {}).get(
                'value',
                'Autore non indicato'
            ),
            'html.parser'
        ).get_text(' ', strip=True)

        print(
            'Immagine recuperata:',
            filename,
            flush=True
        )

        return {
            'url': 'data/images/' + path.name,
            'fonte': source,
            'licenza': lic,
            'autore': artist,
            'licenza_url': m.get(
                'LicenseUrl', {}
            ).get('value', '')
        }

    except (
        requests.RequestException,
        KeyError,
        ValueError,
        TypeError,
        StopIteration,
        OSError,
        IndexError
    ) as exc:
        print(
            'Errore Wikimedia:',
            filename,
            type(exc).__name__,
            str(exc),
            flush=True
        )
        return None


def clean_name(name):
    return re.sub(
        r'^(?:San|Santa|Santo|Beato|Beata)\s+|^Sant[’\']',
        '',
        name.split(',')[0].strip(),
        flags=re.I
    ).strip()


def wiki_portrait(candidate, expected):
    try:
        p = next(iter(api(
            WIKI,
            redirects=1,
            prop='pageimages|pageterms',
            piprop='name',
            wbptterms='description',
            titles=candidate
        ).values()))

        desc = ' '.join(
            p.get('terms', {}).get('description', [])
        ).lower()

        title = p.get('title', '')
        filename = p.get('pageimage')

        print(
            'DEBUG Wikipedia:',
            candidate,
            'Titolo:', title,
            'Descrizione:', desc,
            'File:', filename,
            flush=True
        )

        if expected.casefold() not in title.casefold():
            return None

        if filename and re.search(
            r'sant|vescov|monac|martir|religios|presbiter|teolog|mist[ic]|sacerdot|diacon|beato|beata|abate|papa|apostol|dogma|maria|concezione',
            desc
        ):
            return asset(filename, 320)

    except (
        requests.RequestException,
        KeyError,
        ValueError,
        TypeError,
        StopIteration
    ) as exc:
        print(
            'Errore Wikipedia:',
            candidate,
            str(exc),
            flush=True
        )

    return None


def portrait(name):
    title = clean_name(name)
    normalized = title.casefold()

    curated = {
        'giovanni damasceno': [
            'SanGiovanniDamasceno.jpg'
        ],
        'nicola': [
            'St Nicholas Icon Sinai 13th century.jpg',
            'Icon with Saint Nicholas.jpg'
        ],
        'nicola di bari': [
            'St Nicholas Icon Sinai 13th century.jpg',
            'Icon with Saint Nicholas.jpg'
        ],
        'nicola di myra': [
            'St Nicholas Icon Sinai 13th century.jpg',
            'Icon with Saint Nicholas.jpg'
        ]
    }

    print(
        'Ricerca santo:',
        name,
        'Nome normalizzato:',
        normalized,
        flush=True
    )

    for filename in curated.get(normalized, []):
        found = asset(filename, 320)
        if found:
            return found

    aliases = {
        'nicola': 'Nicola di Bari',
        'nicola di myra': 'Nicola di Bari',
        'ambrogio': 'Ambrogio di Milano',
        'immacolata concezione della beata vergine maria':
            'Immacolata Concezione'
    }

    canonical = aliases.get(normalized, title)

    candidates = [
        canonical,
        title,
        name.split(',')[0].strip()
    ]

    for candidate in dict.fromkeys(candidates):
        found = wiki_portrait(candidate, canonical)
        if found:
            return found

    try:
        r = requests.get(
            WIKI,
            params={
                'action': 'query',
                'format': 'json',
                'list': 'search',
                'srsearch': canonical,
                'srlimit': 5
            },
            headers=H,
            timeout=15
        )
        r.raise_for_status()

        for item in r.json().get(
            'query', {}
        ).get('search', []):
            found = wiki_portrait(
                item['title'],
                canonical
            )

            if found:
                return found

    except (
        requests.RequestException,
        KeyError,
        ValueError,
        TypeError
    ) as exc:
        print(
            'Errore ricerca alternativa:',
            str(exc),
            flush=True
        )

    print(
        'Nessuna immagine verificata per:',
        name,
        flush=True
    )

    return None


def gospel_image(ref):
    if re.match(r'^Mt\s+9,27\s*[-–]\s*31$', ref):
        return asset(
            'Christus geneest twee blinden en een doofstomme, RP-P-OB-2039.jpg',
            900
        )

    return None
                
