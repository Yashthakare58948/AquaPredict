import pymupdf
doc=pymupdf.open('data/raw/reservoir_pdfs/storage_01-10-2026.pdf')
page=doc[2]
words=page.get_text('words')
for w in words[:120]:
    x0,y0,x1,y1,t=w[0],w[1],w[2],w[3],w[4]
    print(f"{x0:7.1f} {y0:7.1f} {x1:7.1f} {y1:7.1f} {t}")
doc.close()
