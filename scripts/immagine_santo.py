
import requests
import re
import hashlib
import unicodedata
from pathlib import Path
from urllib.parse import urlparse
from bs4 import BeautifulSoup

H = {
    'User-Agent': 'UnaVoceNellaStrada/1.8.4 (unavocenellastrada@gmail.com)'
}

COMMONS = 'https://commons.wikimedia.org/w/api.php'
WIKIDATA = 'https://www.wikidata.org/w/api.php'

ALLOWED_HOSTS = {
    'upload.wikimedia.org',
    'thumb.wikimedia.org'
}

LANGUAGES = ('it', 'en', 'es', 'fr')

RELIGIOUS = (
    r'sant|saint|santo|vescov|bishop|obispo|'
    r'monac|monk|martir|martyr|religios|religious|'
    r'presbiter|priest|sacerdot|teolog|theolog|'
    r'mistic|mystic|diacon|deacon|beato|beata|'
    r'blessed|abate|abbot|papa|pope|apostol|'
    r'virgin|vergine|madonna|dogma|concezione|'
    r'conception|canonizz|canoniz|canonised'
)

EXCLUDED = (
    r'disambiguazione|disambiguation|prenome|'
    r'given name|cantante|cantautore|singer|'
    r'edificio|building|stadio|stadium|'
    r'footballer|calciatore|actor|attore'
)

ALIASES = {
    'nicola': 'San Nicola di Bari',
    'nicola di bari': 'San Nicola di Bari',
    'nicola di myra': 'San Nicola di Bari',
    'ambrogio': "Sant'Ambrogio",
    'ambrogio di milano': "Sant'Ambrogio",
    'giovanni diego cuauhtlatoatzin':
        'Juan Diego Cuauhtlatoatzin',
    'giovanni diego':
        'Juan Diego Cuauhtlatoatzin',
    'damaso i': 'Papa Damaso I',
    'vergine maria di loreto': 'Madonna di Loreto',
    'immacolata concezione della beata vergine maria':
        'Immacolata Concezione'
}

CURATED = {
    'giovanni damasceno': [
        'SanGiovanniDamasceno.jpg'
    ],
    'nicola': [
        'St Nicholas Icon Sinai 13th century.jpg',
        'Icon with Saint Nicholas.jpg'
    ],
    'nicola di bari': [
        'St Nicholas Icon Sinai 13th century.jpg'
    ],
    'nicola di myra': [
        'St Nicholas Icon Sinai 13th century.jpg'
    ],
    'ambrogio': [
        'Claude Vignon - Saint Ambrose - 68.43 - Minneapolis Institute of Arts.jpg'
    ],
    'immacolata concezione':
        ['Imaculada - Murillo.jpg'],
    'immacolata concezione della beata vergine maria':
        ['Imaculada - Murillo.jpg']
}


def request_json(url, **params):
    r = requests.get(
        url,
        params={'format': 'json', **params},
        headers=H,
        timeout=15
    )
    r.raise_for_status()
    data = r.json()

    if 'error' in data:
        raise ValueError(str(data['error']))

    return data


def api(url, **params):
    return request_json(
        url,
        action='query',
        **params
    )['query']['pages']


def valid_url(url):
    p = urlparse(url)

    return (
        p.scheme == 'https'
        and p.hostname in ALLOWED_HOSTS
        and not p.username
        and not p.password
        and p.port in (None, 443)
    )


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
            print('File non trovato:', filename, flush=True)
            return None

        i = p['imageinfo'][0]
        m = i.get('extmetadata', {})
        lic = m.get('LicenseShortName', {}).get('value', '')

        if not re.fullmatch(
            r'(Public domain|Public Domain Mark(?: 1\.0)?|PDM|CC0(?: 1\.0)?|CC BY(?:-SA)? [1-4]\.0)',
            lic,
            re.I
        ):
            print('Licenza esclusa:', filename, lic, flush=True)
            return None

        if m.get('Restrictions', {}).get('value'):
            print('Restrizioni presenti:', filename, flush=True)
            return None

        source = i.get('descriptionurl', '')

        if not source.startswith(
            'https://commons.wikimedia.org/'
        ):
            return None

        urls = [
            i.get('thumburl', ''),
            i.get('url', '')
        ]

        for url in dict.fromkeys(urls):
            if not valid_url(url):
                continue

            try:
                clean_url = urlparse(url)._replace(
                    query='', fragment=''
                ).geturl()

                digest = hashlib.sha256(
                    clean_url.encode()
                ).hexdigest()[:20]

                folder = Path('anteprima/data/images')

                for ext in ('jpg', 'png', 'webp', 'gif'):
                    path = folder / (digest + '.' + ext)

                    if path.is_file() and path.stat().st_size > 100:
                        return image_data(path, source, lic, m)

                r = requests.get(
                    url,
                    headers=H,
                    timeout=20
                )
                r.raise_for_status()

                if not valid_url(r.url):
                    continue

                mime = r.headers.get(
                    'Content-Type', ''
                ).split(';')[0].strip().lower()

                ext = {
                    'image/jpeg': 'jpg',
                    'image/png': 'png',
                    'image/webp': 'webp',
                    'image/gif': 'gif'
                }.get(mime)

                if not ext:
                    continue

                if not 100 < len(r.content) < 3000000:
                    continue

                path = folder / (digest + '.' + ext)
                folder.mkdir(parents=True, exist_ok=True)
                path.write_bytes(r.content)

                print(
                    'Immagine recuperata:',
                    filename,
                    flush=True
                )

                return image_data(path, source, lic, m)

            except (requests.RequestException, OSError) as exc:
                print('Download fallito:', str(exc), flush=True)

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
            str(exc),
            flush=True
        )

    return None


def image_data(path, source, lic, metadata):
    artist = BeautifulSoup(
        metadata.get('Artist', {}).get(
            'value',
            'Autore non indicato'
        ),
        'html.parser'
    ).get_text(' ', strip=True)

    return {
        'url': 'data/images/' + path.name,
        'fonte': source,
        'licenza': lic,
        'autore': artist,
        'licenza_url': metadata.get(
            'LicenseUrl', {}
        ).get('value', '')
    }


def clean_name(name):
    name = name.replace('’', "'")

    return re.sub(
        r"^(?:San|Santa|Santo|Saint|St|Beato|Beata|Blessed)\s+|^Sant'",
        '',
        name.split(',')[0].strip(),
        flags=re.I
    ).strip()


def normalize(name):
    name = clean_name(name).casefold()

    name = ''.join(
        c for c in unicodedata.normalize('NFKD', name)
        if not unicodedata.combining(c)
    )

    name = re.sub(
        r'^(?:papa|pope)\s+',
        '',
        name
    )

    return ' '.join(
        re.findall(r'\w+', name)
    )


def matching_name(candidate, expected):
    a = normalize(candidate)
    b = normalize(expected)

    return bool(a and b and a == b)


def religious_description(desc):
    return bool(
        re.search(RELIGIOUS, desc, re.I)
        and not re.search(EXCLUDED, desc, re.I)
    )


def wiki_page(lang, title):
    url = f'https://{lang}.wikipedia.org/w/api.php'

    return next(iter(api(
        url,
        redirects=1,
        titles=title,
        prop='pageimages|pageterms|pageprops',
        piprop='name',
        wbptterms='description'
    ).values()))


def entity_image(qid, expected_names):
    try:
        data = request_json(
            WIKIDATA,
            action='wbgetentities',
            ids=qid,
            props='labels|aliases|descriptions|claims|sitelinks'
        )

        entity = data['entities'][qid]

        names = [
            item['value']
            for item in entity.get('labels', {}).values()
        ]

        for group in entity.get('aliases', {}).values():
            names.extend(
                item['value'] for item in group
            )

        descriptions = ' '.join(
            entity.get('descriptions', {})
            .get(lang, {}).get('value', '')
            for lang in LANGUAGES
        )

        if not any(
            matching_name(n, expected)
            for n in names
            for expected in expected_names
        ):
            return None

        if not religious_description(descriptions):
            return None

        print(
            'Identita Wikidata confermata:',
            qid,
            flush=True
        )

        claims = entity.get('claims', {}).get('P18', [])

        for claim in claims:
            if claim.get('rank') == 'deprecated':
                continue

            filename = (
                claim.get('mainsnak', {})
                .get('datavalue', {})
                .get('value')
            )

            if isinstance(filename, str):
                found = asset(filename, 320)

                if found:
                    return found

        for lang in LANGUAGES:
            link = entity.get(
                'sitelinks', {}
            ).get(lang + 'wiki', {})

            title = link.get('title')

            if not title:
                continue

            try:
                page = wiki_page(lang, title)

                if page.get('pageprops', {}).get(
                    'wikibase_item'
                ) != qid:
                    continue

                filename = page.get('pageimage')

                if filename:
                    found = asset(filename, 320)

                    if found:
                        return found

            except (
                requests.RequestException,
                ValueError,
                KeyError,
                TypeError,
                StopIteration
            ):
                continue

    except (
        requests.RequestException,
        ValueError,
        KeyError,
        TypeError
    ) as exc:
        print('Errore Wikidata:', str(exc), flush=True)

    return None


def portrait(name):
    title = clean_name(name)
    normalized = normalize(name)

    canonical = ALIASES.get(
        normalized, title
    )

    candidates = list(dict.fromkeys([
        canonical,
        name.split(',')[0].strip().replace('’', "'"),
        title
    ]))

    print('Ricerca santo:', name, flush=True)

    for filename in CURATED.get(normalized, []):
        found = asset(filename, 320)

        if found:
            return found

    checked_entities = set()

    # Ricerca diretta nelle Wikipedia multilingue.
    for lang in LANGUAGES:
        for candidate in candidates:
            try:
                page = wiki_page(lang, candidate)

                if 'missing' in page:
                    continue

                actual = page.get('title', '')
                filename = page.get('pageimage')

                desc = ' '.join(
                    page.get('terms', {})
                    .get('description', [])
                )

                qid = page.get(
                    'pageprops', {}
                ).get('wikibase_item')

                if (
                    filename
                    and religious_description(desc)
                    and any(
                        matching_name(actual, n)
                        for n in candidates
                    )
                ):
                    found = asset(filename, 320)

                    if found:
                        return found

                if qid and qid not in checked_entities:
                    checked_entities.add(qid)

                    found = entity_image(
                        qid, candidates
                    )

                    if found:
                        return found

            except (
                requests.RequestException,
                KeyError,
                ValueError,
                TypeError,
                StopIteration
            ) as exc:
                print(
                    'Ricerca Wikipedia:',
                    lang,
                    str(exc),
                    flush=True
                )

    # Ricerca Wikidata anche attraverso nomi alternativi.
    for lang in LANGUAGES:
        for candidate in candidates:
            try:
                result = request_json(
                    WIKIDATA,
                    action='wbsearchentities',
                    search=candidate,
                    language=lang,
                    type='item',
                    limit=5
                )

                for item in result.get('search', []):
                    qid = item.get('id')

                    if not qid or qid in checked_entities:
                        continue

                    checked_entities.add(qid)

                    found = entity_image(
                        qid, candidates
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
                    'Ricerca Wikidata:',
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
