"""Build both entry points from the same reader. Keep the previous case library intact."""
import hashlib, json, shutil, sys, zipfile
from pathlib import Path

def build(dist):
    app=Path(__file__).resolve().parents[1]/'webapp'
    cases=dist/'examples.html'
    if not cases.exists():
        shutil.copyfile(dist/'index.html', cases)
    html=cases.read_text()
    pack=json.JSONDecoder().raw_decode(html.split('window.EXAMPLES=')[1])[0]['H02']
    result=pack['result']
    assert hashlib.sha256((dist/'sample.pdf').read_bytes()).hexdigest()==result['sha256']
    records=[]
    for i,(img,folio) in enumerate(zip(pack['pages'],result['split']['raw'],strict=True),1):
        d=next(d for d in result['docs'] if d['range']['first']<=i<=d['range']['last'])
        records.append(dict(image=img,folio=folio,kind=d['adapted']['joint'],rows=[r for r in d['rows'] if r['page']==i]))
    (dist/'example.json').write_text(json.dumps(dict(pages=records,sha256=result['sha256']),ensure_ascii=False))
    for name in ['review.html','reader.js','reader.css','models.js','understand.js','workspace.js']:
        shutil.copyfile(app/name,dist/name)
    shutil.copyfile(app/'review.html',dist/'index.html')
    # Keep prior deep links usable, including the saved synthetic statement reconciliations.
    html=html.replace('id="analyzeLink" href="review.html"','id="analyzeLink" href="review.html?upload"')
    if '검수 작업대' not in html:
        html=html.replace('<body>','<body><a style="display:block;text-align:center;padding:8px;background:#eaf0ff;color:#1746ca" href="./">검수 작업대</a>')
    cases.write_text(html)
    kit=dist/'ai/credit-local.zip'
    if 'kit' in sys.argv:
        with zipfile.ZipFile(kit) as oldkit,zipfile.ZipFile(kit.with_suffix('.tmp'),'w',zipfile.ZIP_DEFLATED) as z:
            for file in oldkit.namelist():
                if file in ['ui/example.json','ui/workspace.js','START.md']:continue
                new=dist/file[3:] if file.startswith('ui/') else None
                if new and new.is_file():z.write(new,file)
                else:z.writestr(file,oldkit.read(file))
            z.write(app.parent/'stage130'/'START.md','START.md')
            for name in ['example.json','workspace.js']:z.write(dist/name,'ui/'+name)
        kit.with_suffix('.tmp').replace(kit)
if __name__=='__main__':build(Path(sys.argv[1]))
