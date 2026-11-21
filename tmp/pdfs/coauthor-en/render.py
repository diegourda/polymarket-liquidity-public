from pathlib import Path
from types import ModuleType
import re

root = Path.cwd()
stage = root / 'tmp/pdfs/coauthor-en'
renderer = root / 'scripts/render_coauthor_report.py'
code = renderer.read_text(encoding='utf-8')
for original, replacement in [
    ('18 de noviembre de 2026', '18 November 2026'),
    ('Incentivos de liquidez en Polymarket International', 'Liquidity Incentives at Polymarket International'),
    ('Proyecto de incentivos de liquidez', 'Claudio Martel (English translation)'),
    ('Fuentes {group[0]} a {group[-1]}', 'Sources {group[0]} to {group[-1]}'),
    ('Referencias documentales', 'References'),
    ('if not full:\n            chosen', 'if not full and not name.startswith("coauthor-summary"):\n            chosen'),
    ('name.startswith("revision")', 'name.startswith("polymarket-liquidity")'),
    ('text, y, 10.6, 14.4', 'text, y, 10.3, 13.8'),
]:
    code = code.replace(original, replacement)

module = ModuleType('english_renderer')
module.__file__ = str(renderer)
exec(compile(code, str(renderer), 'exec'), module.__dict__)
for name, file in (('Nota', 'Vera.ttf'), ('NotaB', 'VeraBd.ttf')):
    module.pdfmetrics.registerFont(module.TTFont(name, str(Path(module.reportlab.__file__).parent / 'fonts' / file)))

def split_sections(data):
    return [chapter.strip().split('\n\n', 2) for chapter in data.split('\n## ')[1:]]

source, bibliography = module.SOURCE.read_text(encoding='utf-8').split('\n## Referencias documentales\n')
labels = (stage/'3.txt').read_text(encoding='utf-8-sig').splitlines()
urls = re.findall(r'^\[f(\d+)\]: (\S+) "[^"]+"$', bibliography, re.M)
assert len(urls) == len(labels) == 53
refs = {int(i): (url, labels[int(i)-1]) for i, url in urls}
translated_text = ''.join((stage/f'{i}.txt').read_text(encoding='utf-8-sig') for i in range(3))
translated = split_sections('\n'+re.sub(r'^(## [^\n]+)\n(?=\*)', r'\1\n\n', translated_text, flags=re.M))
original = split_sections(source)
assert len(translated) == len(original) == 12
sections = []
for en, es in zip(translated, original, strict=True):
    output = []
    for dst, src in zip(en[2].split('\n\n'), es[2].split('\n\n'), strict=True):
        assert dst.startswith('### ') == src.startswith('### '), en[0]
        citations = [m.group(0) for m in module.CITATION.finditer(src)]
        output.append(' '.join([dst, *citations]))
    sections.append((en[0], en[1].strip('*'), '\n\n'.join(output)))

module.OUTPUT = stage
module.render('polymarket-liquidity-incentives-2026-full-report-en', sections, refs, True)
module.render('polymarket-liquidity-incentives-review-en', sections[:1], refs, False)
module.render('polymarket-s2-rewards-and-fills-proposal-en', sections[1:2], refs, False)
module.render('coauthor-summary-en', [('What Claudio did and what remains open', 'Polymarket liquidity incentives | Separate summary', (stage/'summary.md').read_text(encoding='utf-8-sig').strip())], refs, False)


