import pdfplumber
p='data/raw/reservoir_pdfs/storage_06-12-2026.pdf'
with pdfplumber.open(p) as pdf:
    print('pages',len(pdf.pages))
    for i,page in enumerate(pdf.pages[:2]):
        print('\n--- PAGE',i+1,'size',page.width,page.height)
        txt=page.extract_text() or ''
        print(txt[:4000])
        tabs=page.extract_tables()
        print('\nTABLES',len(tabs))
        for t in tabs[:2]:
            print('rows',len(t),'cols',[len(r) for r in t[:3]])
            for r in t[:6]: print(r)
