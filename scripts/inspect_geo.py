import json
for f in ['data/raw/boundaries/LGD_States.geojson','data/raw/boundaries/LGD_Districts.geojson','data/raw/boundaries/dam.geojson']:
    print('\n===',f)
    with open(f,encoding='utf-8') as fh: d=json.load(fh)
    print('type',d.get('type'),'features',len(d.get('features',[])),'crs',d.get('crs'))
    for feat in d.get('features',[]):
        p=feat.get('properties',{})
        if f.endswith('LGD_States.geojson'):
            if 'Maharashtra' in str(p): print('STATE',p); print('geom type',feat['geometry']['type']); print('first coord',str(feat['geometry']['coordinates'])[:200]); break
        elif f.endswith('LGD_Districts.geojson'):
            if 'Maharashtra' in str(p) or 'Pune' in str(p): print('DIST',p); print('geom',feat['geometry']['type']); print('coord',str(feat['geometry']['coordinates'])[:200]); break
        else:
            print('DAM',p); print('geom',feat['geometry']['type'],str(feat['geometry']['coordinates'])[:120]); break
