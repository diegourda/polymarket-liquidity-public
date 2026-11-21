from pathlib import Path
from pypdf import PdfReader
from PIL import Image, ImageOps
from subprocess import run

stage = Path('tmp/pdfs/coauthor-en')
out = Path('output/pdf')
originals = {
    'polymarket-liquidity-incentives-2026-full-report-en': 'informe-incentivos-polymarket-2026',
    'polymarket-liquidity-incentives-review-en': 'revision-incentivos-polymarket',
    'polymarket-s2-rewards-and-fills-proposal-en': 'propuesta-s2-recompensas-y-ejecuciones',
}
def links(page):
    return [str(a.get_object()['/A']['/URI']) for a in page.get('/Annots', []) if '/A' in a.get_object()]
images = []
for path in sorted(stage.glob('*.pdf')):
    pages = PdfReader(path).pages
    if path.stem in originals:
        originals_pages = PdfReader(out / (originals[path.stem]+'.pdf')).pages
        assert len(pages) == len(originals_pages), path
        for a,b in zip(pages, originals_pages, strict=True):
            assert list(dict.fromkeys(links(a))) == list(dict.fromkeys(links(b))), (path, a.page_number)
    for p in pages:
        text = p.extract_text()
        assert '18 November 2026' in text and '\u25a0' not in text and '\ufffd' not in text, (path, p.page_number)
    prefix = stage / path.stem
    run(['pdftoppm','-r','80','-png',str(path),str(prefix)], check=True)
    for thumb in sorted(stage.glob(path.stem+'-*.png')):
        images.append(ImageOps.contain(Image.open(thumb).convert('RGB'), (275, 390)))
    print(path.name, len(pages), sum(map(lambda p: len(links(p)), pages)))
for offset in range(0,len(images),9):
    sheet = Image.new('RGB', (840,1190), '#d6dce3')
    for idx,im in enumerate(images[offset:offset+9]):
        sheet.paste(im, (5+280*(idx%3),5+395*(idx//3)))
    sheet.save(stage/f'proof-{offset}.png')


