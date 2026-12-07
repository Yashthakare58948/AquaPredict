import re, html
for name in ['vidarbha','marathwada','madhyamaharashtra']:
    p=f'data/raw/imd/{name}.html'
    s=open(p,encoding='utf-8',errors='ignore').read()
    print('\n===',name,'len',len(s))
    print('tables',s.lower().count('<table'))
    idx=s.lower().find('<table')
    print(s[idx:idx+1500] if idx>=0 else s[:1000])
