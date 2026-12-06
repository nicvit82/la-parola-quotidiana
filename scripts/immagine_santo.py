
import requests, re, hashlib
from pathlib import Path
from bs4 import BeautifulSoup

H = {'User-Agent': 'UnaVoceNellaStrada/1.8.4 (unavocenellastrada@gmail.com)'}
COMMONS = 'https://commons.wikimedia.org/w/api.php'
WIKI = 'https://it.wikipedia.org/w/api.php'

def api(url, **params):
    r = requests.get(
        url,
        params={'action': 'query', 'format': 'json', **params},
        headers=H,
        timeout=15
    )
    r.raise_for_status()
    return r.json()['query']['pages']

def asset(filename, width=640):
    try:
        p = next(iter(api(
            COMMONS,
            titles='File:' + filename,
            prop='imageinfo',
            iiprop='url|extmetadata|mime',
            iiurlwidth=width
        ).values()))
        i = p['imageinfo'][0]
        m = i['extmetadata']
        lic = m.get('LicenseShortName', {}).get('value', '')

        if not re.fullmatch(
            r'(Public domain|Public Domain Mark(?: 1\.0)?|PDM|CC0(?: 1\.0)?|CC BY(?:-SA)? [1-4]\.0)',
            lic, re.I
        ) or m.get('Restrictions', {}).get('value'):
            return None

        url = i.get('thumburl') or i['url']
        source = i['descriptionurl']

        if not url.startswith('https://upload.wikimedia.org/') or not source.startswith('https://commons.wikimedia.org/'):
            return None

        ext = {
            'image/jpeg': 'jpg',
            'image/png': 'png',
            'image/gif': 'gif',
            'image/webp': 'webp'
        }.get(i.get('mime'))

        if not ext:
            return None

        path = Path('anteprima/data/images') / (
            hashlib.sha256(url.encode()).hexdigest()[:20] + '.' + ext
        )

        if not path.exists() or path.stat().st_size <= 100:
            r = requests.get(url, headers=H, timeout=20)
            r.raise_for_status()

            if not r.headers.get('Content-Type', '').startswith('image/') or not 100 < len(r.content) < 3000000:
                return None

            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(r.content)

        artist = BeautifulSoup(
            m.get('Artist', {}).get('value', 'Autore non indicato'),
            'html.parser'
        ).get_text(' ', strip=True)

        print('Immagine recuperata:', filename, flush=True)

        return {
            'url': 'data/images/' + path.name,
            'fonte': source,
            'licenza': lic,
            'autore': artist,
            'licenza_url': m.get('LicenseUrl', {}).get('value', '')
        }

    except (requests.RequestException, KeyError, ValueError,
            TypeError, StopIteration, OSError, IndexError) as exc:
        print('Immagine non disponibile:', filename, type(exc).__name__, flush=True)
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
            titles=candidate
        ).values()))

        desc = ' '.join(
            p.get('terms', {}).get('description', [])
        ).lower()

        title = p.get('title', '').casefold()

        if expected.casefold() not in title:
            return None

        if p.get('pageimage') and re.search(
            r'sant|vescov|monac|martir|religios|presbiter|teolog|mist[ic]|sacerdot|diacon|beato|beata|abate|papa|apostol',
            desc
        ):
            return asset(p['pageimage'], 320)

    except (requests.RequestException, KeyError, ValueError,
            TypeError, StopIteration):
        pass

    return None

def portrait(name):
    title = clean_name(name)
    normalized = title.casefold()

    # Immagini autentiche selezionate e verificate.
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

    for filename in curated.get(normalized, []):
        found = asset(filename, 320)
        if found:
            return found

    aliases = {
        'nicola': 'Nicola di Bari',
        'nicola di myra': 'Nicola di Bari'
    }

    candidates = [
        aliases.get(normalized, title),
        title,
        name.split(',')[0].strip()
    ]

    # Ricerca diretta su Wikipedia.
    for candidate in dict.fromkeys(candidates):
        found = wiki_portrait(candidate, title)
        if found:
            return found

    # Ricerca alternativa delle voci Wikipedia.
    try:
        r = requests.get(
            WIKI,
            params={
                'action': 'query',
                'format': 'json',
                'list': 'search',
                'srsearch': name.split(',')[0].strip(),
                'srlimit': 5
            },
            headers=H,
            timeout=15
        )
        r.raise_for_status()

        for item in r.json().get('query', {}).get('search', []):
            found = wiki_portrait(item['title'], title)
            if found:
                return found

    except (requests.RequestException, KeyError, ValueError, TypeError):
        pass

    print('Nessuna immagine verificata per:', name, flush=True)
    return None

def gospel_image(ref):
    if re.match(r'^Mt\s+9,27\s*[-–]\s*31$', ref):
        return asset(
            'Christus geneest twee blinden en een doofstomme, RP-P-OB-2039.jpg',
            900
        )
    return None
        
