import requests, re, hashlib
from pathlib import Path
from bs4 import BeautifulSoup
H={'User-Agent':'UnaVoceNellaStrada/1.8.1 (unavocenellastrada@gmail.com)'}
COMMONS='https://commons.wikimedia.org/w/api.php'
def api(url, **params):
    r=requests.get(url,params={'action':'query','format':'json',**params},headers=H,timeout=12);r.raise_for_status();return r.json()['query']['pages']
def asset(filename,width=640):
    try:
        p=next(iter(api(COMMONS,titles='File:'+filename,prop='imageinfo',iiprop='url|extmetadata|mime',iiurlwidth=width).values()));i=p['imageinfo'][0];m=i['extmetadata'];lic=m.get('LicenseShortName',{}).get('value','')
        if not re.fullmatch(r'(Public domain|PDM|CC0(?: 1\.0)?|CC BY(?:-SA)? [1-4]\.0)',lic,re.I) or m.get('Restrictions',{}).get('value'):return None
        url=i.get('thumburl') or i['url'];source=i['descriptionurl']
        if not url.startswith('https://upload.wikimedia.org/') or not source.startswith('https://commons.wikimedia.org/'):return None
        ext={'image/jpeg':'jpg','image/png':'png','image/gif':'gif','image/webp':'webp'}.get(i.get('mime'))
        if not ext:return None
        path=Path('anteprima/data/images')/(hashlib.sha256(url.encode()).hexdigest()[:20]+'.'+ext)
        if not path.exists():
            r=requests.get(url,headers=H,timeout=15);r.raise_for_status()
            if not r.headers.get('Content-Type','').startswith('image/') or not 100<len(r.content)<3000000:return None
            path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(r.content)
        artist=BeautifulSoup(m.get('Artist',{}).get('value','Autore non indicato'),'html.parser').get_text(' ',strip=True)
        return {'url':'data/images/'+path.name,'fonte':source,'licenza':lic,'autore':artist,'licenza_url':m.get('LicenseUrl',{}).get('value','')}
    except (requests.RequestException,KeyError,ValueError,TypeError,StopIteration,OSError,IndexError):return None

def clean_name(name):return re.sub(r'^(?:San|Santa|Santo|Beato|Beata)\s+|^Sant[’\']','',name.split(',')[0].strip(),flags=re.I).strip()
def portrait(name):
    title=clean_name(name)
    if title.casefold()=='giovanni damasceno':
        found=asset('SanGiovanniDamasceno.jpg',320)
        if found:return found
    try:
        for candidate in (title,name.split(',')[0].strip()):
            p=next(iter(api('https://it.wikipedia.org/w/api.php',redirects=1,prop='pageimages|pageterms',piprop='name',titles=candidate).values()));desc=' '.join(p.get('terms',{}).get('description',[])).lower()
            if p.get('pageimage') and re.search(r'sant|vescov|monac|martir|religios|presbiter|teolog|mist[ic]|sacerdot|diacon|beato|beata|abate|papa|apostol',desc):
                found=asset(p['pageimage'],320)
                if found:return found
    except (requests.RequestException,KeyError,ValueError,TypeError,StopIteration):pass
    return None

def gospel_image(ref):
    # Only curated mappings; never guess that a painting depicts the exact passage.
    if re.match(r'^Mt\s+9,27\s*[-–]\s*31$',ref):return asset('Christus geneest twee blinden en een doofstomme, RP-P-OB-2039.jpg',900)
    return None
