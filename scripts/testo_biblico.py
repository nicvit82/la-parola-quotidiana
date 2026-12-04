import io, re, zipfile, requests
from functools import lru_cache
BOOKS=dict(zip('Gen Es Dt Gb Sal Pr Qo Is Ger Lam Ez Os Am Gio Mi Sof Rut Mt Mc Lc Gv At Rm 1Cor 2Cor Gal Ef Fil Col 1Ts 2Tm Tt Fm Eb Gc 1Pt 1Gv Gd Ap'.split(), 'GEN EXO DEU JOB PSA PRO ECC ISA JER LAM EZK HOS AMO JON MIC ZEP RUT MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TI TIT PHM HEB JAS 1PE 1JN JUD REV'.split()))
MARTINI={'Sap 7,7':("Quindi io desiderai l'intelligenza, e mi fu conceduta, e invocai lo spirito di sapienza, ed ei venne in me:",'https://digitalbiblestudies.com/it/martini/SAG_7.html'), 'Sir 7,10':("Non trascurar l'orazione, e il far limosina.",'https://digitalbiblestudies.com/it/martini/SIR_7.html')}
@lru_cache(maxsize=1)
def archive():
    r=requests.get('https://ebible.org/Scriptures/ita1927_vpl.zip',timeout=40); r.raise_for_status()
    verses={}
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        for name in z.namelist():
            if not name.lower().endswith(('.txt','.vpl')): continue
            for line in z.read(name).decode('utf-8-sig',errors='strict').splitlines():
                m=re.match(r'^\s*([1-3]?[A-Za-z]{2,8})\s+(\d+):(\d+)\s+(.+)$',line)
                if m: verses[(m[1].upper(),int(m[2]),int(m[3]))]=m[4].strip()
    if len(verses)<25000: raise ValueError('Formato archivio Riveduta non riconosciuto')
    return verses

def lookup(ref):
    if ref in MARTINI:
        t,u=MARTINI[ref]; return {'versetto_testo':t,'versetto_traduzione':'Martini','versetto_url':u}
    m=re.fullmatch(r'(\S+) (\d+),(\d+)(?:-(\d+))?',ref)
    if not m or m[1] not in BOOKS: raise ValueError('Riferimento non supportato: '+ref)
    book=BOOKS[m[1]]; ch=int(m[2]); a=int(m[3]); b=int(m[4] or a)
    verses=archive()
    aliases={'MRK':('MRK','MAR','MARK','MR','MK','MC'), 'EZK':('EZK','EZE','EZEK','EZ'), '1JN':('1JN','1JO','1JON','1JOH','1JHN','1JOHN'), 'JHN':('JHN','JOH','JON','JO'), 'JAS':('JAS','JAM'), 'PHP':('PHP','PHI'), '1TH':('1TH','1THS'), '2TI':('2TI','2TIM'), '1PE':('1PE','1PET'), 'PHM':('PHM','PHILE')}
    for code in aliases.get(book,(book,)):
        if all((code,ch,v) in verses for v in range(a,b+1)):
            t=' '.join(verses[code,ch,v] for v in range(a,b+1)); break
    else:
        raise KeyError(ref)
    return {'versetto_testo':t,'versetto_traduzione':'Riveduta 1927','versetto_url':f'https://ebible.org/ita1927/{book}{ch:02}.htm'}
