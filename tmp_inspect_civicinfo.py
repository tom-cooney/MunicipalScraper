from urllib.request import urlopen, Request
import re
url='https://www.civicinfo.bc.ca/municipalities'
req=Request(url, headers={'User-Agent':'Mozilla/5.0'})
html=urlopen(req, timeout=30).read().decode('utf-8', errors='ignore')
print('FETCHED', len(html))
for href in re.findall(r'href=["\']([^"\']+)', html):
    if href and ('municip' in href.lower() or 'directory' in href.lower() or 'contact' in href.lower() or 'staff' in href.lower() or 'org' in href.lower()):
        print(href)
