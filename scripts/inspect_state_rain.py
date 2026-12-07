import pandas as pd
f='data/raw/rainfall/rainfall_statewise_daily_imd.csv'
df=pd.read_csv(f,nrows=5)
print(df.columns.tolist()); print(df.head(3).to_string())
df2=pd.read_csv(f,usecols=[0])
print('states',df2.iloc[:,0].nunique(), sorted(df2.iloc[:,0].dropna().unique())[:5])
