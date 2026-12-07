import pandas as pd
f='data/raw/rainfall/rainfall_districtwise_daily_imd.csv'
df=pd.read_csv(f)
df.columns=[c.replace('\n',' ').strip() for c in df.columns]
print(df.columns.tolist())
print('states',df['State'].nunique(),'districts',df['District'].nunique(),'dates',df['Date'].min(),df['Date'].max())
mh=df[df['State'].str.upper().str.contains('MAHARASHTRA')]
print('MH rows',len(mh),'districts',sorted(mh['District'].unique()))
print(mh.tail(3).to_string())
