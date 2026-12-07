import pandas as pd, json, os
for f in ['data/raw/groundwater/gwl_manual_quarterly_cgwb_mh_1991_2020.csv','data/raw/groundwater/gwl_manual_quarterly_cgwb_mh_2021_2025.csv','data/raw/rainfall/rainfall_manual_daily_maharashtra_2021_2025.csv','data/raw/rainfall/rainfall_manual_daily_maharashtra_2026_2030.csv','data/raw/rainfall/rainfall_districtwise_daily_imd.csv']:
    print('\n===',f, os.path.getsize(f))
    try:
        df=pd.read_csv(f, nrows=5, low_memory=False)
        print(df.columns.tolist())
        print(df.head(3).to_string())
    except Exception as e:
        print('ERR',e)
