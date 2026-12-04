import requests, re
from bs4 import BeautifulSoup

def portrait(name):
    try:
        title=re.sub(r'^(San|Santa|Sant[’\']|Santo|Beato|Beata)\s*','',name,flags=re.I).strip()
        headers={'User-Agent':'UnaVoceNellaStrada/1.8 (unavocenellastrada@gmail.com)'}
        r=requests.get('https://it.wikipedia.org/w/api.php',params={'action':'query','format':'json','redirects':1,'prop':'pageimages|pageterms','piprop':'name','titles':title},headers=headers,timeout=12);r.raise_for_status()
        p=next(iter(r.json()['query']['pages'].values())); desc=' '.join(p.get('terms',{}).get('description',[])).lower()
        if not p.get('pageimage') or not re.search(r'sant[oa]|vescov|monac|martir|religios|presbiter|teolog|mist[ic]',desc): return None
        r=requests.get('https://commons.wikimedia.org/w/api.php',params={'action':'query','format':'json','titles':'File:'+p['pageimage'],'prop':'imageinfo','iiprop':'url|extmetadata','iiurlwidth':320},headers=headers,timeout=12);r.raise_for_status()
        i=next(iter(r.json()['query']['pages'].values()))['imageinfo'][0]; meta=i['extmetadata']; license=meta.get('LicenseShortName',{}).get('value','')
        if not re.fullmatch(r'(Public domain|PDM|CC0|CC BY(?:-SA)? [234]\.0)',license,re.I): return None
        if meta.get('Restrictions',{}).get('value'): return None
        url=i.get('thumburl',''); source=i.get('descriptionurl','')
        if not url.startswith('https://upload.wikimedia.org/') or not source.startswith('https://commons.wikimedia.org/'): return None
        artist=BeautifulSoup(meta.get('Artist',{}).get('value','Autore non indicato'),'html.parser').get_text(' ',strip=True)
        return {'url':url,'fonte':source,'licenza':license,'autore':artist,'licenza_url':meta.get('LicenseUrl',{}).get('value','')}
    except (requests.RequestException,KeyError,ValueError,TypeError,StopIteration): return None
