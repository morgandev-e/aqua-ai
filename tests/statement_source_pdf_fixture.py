"""Optional fixture generation and independent PDF text check (reportlab, pypdf).
Not a production parser. No dependency is required for the standard runtime.
"""
import json
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from pypdf import PdfReader
from statement_source import locate, verify
from statements import FIELDS

root=Path(__file__).parent/"fixtures/finance"
lines=(root/"source-single-year.txt").read_text().splitlines()
path=root/"source-single-year.pdf"
pdf=canvas.Canvas(str(path),pagesize=letter,invariant=1)
for i,chunk in enumerate((lines[:9],lines[9:19],lines[19:]),1):
    pdf.setFont("Helvetica",12)
    for n,line in enumerate(chunk):
        pdf.drawString(54,735-n*24,line)
    pdf.setFont("Helvetica",10)
    pdf.drawString(54,45,f"Printed section {i-1} — Synthetic educational fixture")
    pdf.showPage()
pdf.save()
reader=PdfReader(path)
pages=[{"physical":i+1,"label":str(i),"text":page.extract_text()} for i,page in enumerate(reader.pages)]
assert len(pages)==3
body="AQUA-PDF\n"+json.dumps({"question":"","total":len(pages),"pages":pages})
m=locate(body);verify(body,m)
assert set(m["candidates"])==set(FIELDS)
assert all(len(m["candidates"][k])==1 for k in FIELDS)
assert m["candidates"]["revenue"][0][1]=="Physical PDF page 2"
assert m["candidates"]["cash_from_investing"][0][1]=="Physical PDF page 3"
assert m["candidates"]["cash_from_investing"][0][3]=="-75"
print("PASS: actual three-page synthetic PDF parsed independently with pypdf; 23/23 candidates, revenue page 2, investing cash page 3.")
print("Browser PDF.js and review rendering not verified by this check.")
