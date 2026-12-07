import pandas as pd
for f in ['data/raw/groundwater/gwl_manual_quarterly_cgwb_mh_1991_2020.csv','data/raw/groundwater/gwl_manual_quarterly_cgwb_mh_2021_2025.csv']:
    df=pd.read_csv(f,usecols=['Station','District','District LGD Code','Latitude','Longitude','Data Acquisition Time','Groundwater Level Quarterly Manual (meter)'])
    d=pd.to_datetime(df['Data Acquisition Time'],dayfirst=True,errors='coerce')
    print(f,len(df),d.min(),d.max(),'districts',df['District'].nunique(),'levels',df.iloc[:,-1].min(),df.iloc[:,-1].max(),'nulls',df.iloc[:,-1].isna().sum())
    print(sorted(df['District'].dropna().unique())[:40])
