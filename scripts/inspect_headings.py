import pymupdf
for p in ['data/raw/reservoir_pdfs/storage_06-12-2026.pdf','data/raw/reservoir_pdfs/storage_01-01-2024.pdf']:
    print('\n###',p)
    doc=pymupdf.open(p)
    for pi in range(2,doc.page_count):
        page=doc[pi]
        words=page.get_text('words')
        rows={}
        for x0,y0,x1,y1,t,*_ in words:
            key=round(y0/3)*3
            rows.setdefault(key,[]).append((x0,t))
        for y in sorted(rows):
            ws=sorted(rows[y])
            if ws and ws[0][0]<50:
                text=' '.join(t for _,t in ws)
                if len(text)<60: print(f"p{pi+1} y{y}: {text}")
    doc.close()
