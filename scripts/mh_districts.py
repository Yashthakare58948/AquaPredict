import json
with open('data/raw/boundaries/LGD_Districts.geojson',encoding='utf-8') as f: d=json.load(f)
mh=[]
for feat in d['features']:
    p=feat['properties']
    if p.get('state_lgd')==27 or p.get('stname','').upper()=='MAHARASHTRA':
        mh.append((p.get('dist_lgd'),p.get('dtname') or p.get('Dist'),p.get('dtcode11')))
print(len(mh))
for x in sorted(mh,key=lambda z:(z[0] or 0)): print(x)
