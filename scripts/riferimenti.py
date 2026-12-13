
import re

labels = {
    'prima lettura': 'Prima lettura',
    'salmo responsoriale': 'Salmo',
    'seconda lettura': 'Seconda lettura',
    'vangelo': 'Vangelo'
}

def extract_readings(lit):
    readings = {}

    for h in lit.find_all(re.compile('^h[1-6]$')):
        heading = ' '.join(
            h.get_text(' ', strip=True).lower().split()
        )
        label = labels.get(heading)

        if not label or label in readings:
            continue

        elements = []

        for e in h.next_elements:
            if getattr(e, 'name', None) in ('h1', 'h2'):
                break
            elements.append(e)

        if label == 'Salmo':
            for e in elements:
                if not isinstance(e, str):
                    continue

                text = ' '.join(e.split())

                # Salmi tradizionali
                m = re.search(
                    r'^(?:Dal\s+)?Sal\s+\d+'
                    r'(?:\s*\(\d+\))?'
                    r'(?:\s*,\s*[\d.,;a-z–—-]+)?',
                    text, re.I
                )

                if m:
                    readings[label] = m.group()
                    break

                # Cantici biblici usati come salmo
                m = re.search(
                    r'^(?:Da|Dal|Dalla)\s+'
                    r'([1-3]?\s*[A-Za-z]{2,8}\s+'
                    r'\d+\s*,\s*[\d.,;a-z–—-]+)',
                    text, re.I
                )

                if m:
                    readings[label] = m.group(1)
                    break

            continue

        anchors = [
            i for i, e in enumerate(elements)
            if getattr(e, 'name', None) == 'a'
            and 'bibbiaedu.it' in e.get('href', '')
        ]

        if not anchors:
            continue

        first = elements[anchors[0]]
        ref = first.get_text('', strip=True)
        previous = first

        for i, j in zip(anchors, anchors[1:]):
            current = elements[j]

            between = ''.join(
                str(e) for e in elements[i+1:j]
                if isinstance(e, str)
                and previous not in e.parents
            )

            if not re.fullmatch(
                r'[\s.,;:–—-]*', between
            ):
                break

            fragment = current.get_text('', strip=True)
            sep = re.sub(r'\s+', '', between)

            if (
                not sep
                and ref[-1:].isdigit()
                and fragment[:1].isdigit()
            ):
                raise ValueError(
                    'Separatore liturgico assente: '
                    + ref + ' / ' + fragment
                )

            ref += sep + fragment
            previous = current

        readings[label] = ref

    print('Riferimenti estratti:', readings, flush=True)

    return readings
