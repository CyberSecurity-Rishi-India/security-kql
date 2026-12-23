from pathlib import Path
from collections import Counter
import csv,re
queries=list(csv.DictReader(open('catalog.csv',encoding='utf8')))
files={p.as_posix() for p in Path('queries').rglob('*.kql')}
assert len(queries)==len(files)==510 and files=={q['File'] for q in queries}
assert Counter(q['Engine'] for q in queries)=={'Sentinel':307,'Defender':203}
index=Path('INDEX.md').read_text(encoding='utf8')
seen=set()
for q in queries:
    path=q['File']
    assert path in index
    code='\n'.join(x for x in Path(path).read_text(encoding='utf8').splitlines() if not x.startswith('//'))
    assert code not in seen and q['Table'] in code and ('TimeGenerated' if q['Engine']=='Sentinel' else 'Timestamp') in code
    seen.add(code)
    assert not re.search(r'@[A-Z]|\{\w+\}',code)
    stack=[]
    for c in re.sub(r'"[^"]*"','',code):
        if c in '([': stack.append(c)
        if c in ')]': assert stack.pop()=={')':'(',']':'['}[c],path
    assert not stack and 'summarize' in code
for ext in ('spl','esql'):
    ports=list(Path('ports').rglob('*.'+ext))
    assert len(ports)==50
    for p in ports: assert '"'+p.stem+'"' in p.read_text()
print('Passed catalog, body uniqueness, delimiter, source, macro and port checks.',len(seen),'KQL queries')
