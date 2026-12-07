import pymupdf
for p in ['data/raw/reservoir_pdfs/storage_06-12-2026.pdf','data/raw/reservoir_pdfs/storage_01-10-2026.pdf']:
    print('\n########',p)
    doc=pymupdf.open(p)
    print('pages',doc.page_count)
    for i in range(2,doc.page_count):
        page=doc[i]
        txt=page.get_text()
        print('\n--- PAGE',i+1,'len',len(txt))
        print(txt[:3500])
    doc.close()
