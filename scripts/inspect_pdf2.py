import pdfplumber
for p in ['data/raw/reservoir_pdfs/storage_06-12-2026.pdf','data/raw/reservoir_pdfs/storage_01-10-2026.pdf']:
    print('\n########',p)
    with pdfplumber.open(p) as pdf:
        print('pages',len(pdf.pages))
        for i,page in enumerate(pdf.pages[2:6],start=3):
            print('\n--- PAGE',i)
            txt=page.extract_text() or ''
            print(txt[:5000])
            tabs=page.extract_tables()
            print('TABLES',len(tabs),[len(t) for t in tabs])
