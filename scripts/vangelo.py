import re
from testo_biblico import lookup

def gospel(ref):
    m=re.fullmatch(r'(Mt|Mc|Lc|Gv)\s+(\d+),(.+)',ref.strip())
    if not m: raise ValueError('Riferimento evangelico non riconosciuto: '+ref)
    book,ch,rest=m[1],int(m[2]),m[3].replace(' ','').replace('–','-').replace('—','-')
    # CEI may separate two explicit ranges across chapters with a hyphen.
    rest=re.sub(r'(\d+[a-d]?-\d+[a-d]?)-(\d+,)',r'\1;\2',rest)
    out=[]; partial=False
    def endpoint(s,default):
        nonlocal partial
        p=re.fullmatch(r'(?:(\d+),)?(\d+)([a-d]?)',s)
        if not p: raise ValueError('Estremo non riconosciuto: '+s)
        partial |= bool(p[3]); return int(p[1] or default),int(p[2])
    for segment in re.split(r'[.;]',rest):
        ends=segment.split('-'); a,v=endpoint(ends[0],ch)
        if len(ends)>2: raise ValueError('Intervallo ambiguo: '+segment)
        b,w=endpoint(ends[-1],a)
        if b<a or b-a>4 or (a==b and w<v): raise ValueError('Intervallo non valido')
        for c in range(a,b+1):
            i=v if c==a else 1
            while True:
                if c==b and i>w: break
                try: t=lookup(f'{book} {c},{i}')['versetto_testo']
                except KeyError:
                    if c==b or i==(v if c==a else 1): raise
                    break
                out.append({'capitolo':c,'versetto':i,'testo':t}); i+=1
                if i>180: raise ValueError('Capitolo troppo lungo')
        ch=b
    if not out: raise ValueError('Brano vuoto')
    return {'vangelo_versetti':out,'vangelo_traduzione':'Riveduta 1927','vangelo_parziale':partial,'vangelo_cei_url':f'https://www.bibbiaedu.it/CEI2008/nt/{book}/{m[2]}/'}
