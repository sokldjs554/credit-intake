"""Assemble static analysis files from installed npm packages and local traineddata."""
from pathlib import Path
from shutil import copyfile
import sys
import json


def attach(html):
    """Expose the browser reader from the gallery, including file:// exports."""
    if 'id="analyzeLink"' in html:
        return html
    marker='<button id="save"'
    assert html.count(marker)==1
    css="""<style>
#analyzeLink{font-weight:675;font-size:14px;padding:10px 13px;border-radius:9px;color:white;background:#c44009;text-decoration:none;white-space:nowrap}
#analyzeLink:hover{background:#a53202}
@media(min-width:871px) and (max-width:1260px){.end #mode{max-width:62px;line-height:1.25;text-align:center}.end{gap:6px}.nav #save span{display:none}.nav #save{width:36px;padding:0}}
@media(min-width:871px) and (max-width:975px){.nav #save{display:none}}
@media(max-width:870px){.end #mode{max-width:53px;line-height:1.2;font-size:11px;text-align:center}#analyzeLink{padding:8px 10px;font-size:13px}}
@media(max-width:424px){.nav .brand{font-size:0;gap:0}.nav .brand:after{margin-left:4px}.nav #cases{font-size:13px;gap:1px}.nav .end{gap:3px}#analyzeLink{padding:8px;font-size:12px}}
</style>"""
    link='<a id="analyzeLink" href="review.html">내 PDF 분석</a>'
    script="""<script>if(location.protocol==='file:')document.getElementById('analyzeLink').href='https://credit-packet.ykh13571.chatgpt.site/review.html';</script>"""
    return html.replace(marker,link+marker).replace('</head>',css+'</head>').replace('</body>',script+'</body>')


def build(modules, lang, dist):
    home=dist/'index.html'
    if home.is_file():
        raw=home.read_text()
        if raw!=attach(raw):
            home.write_text(attach(raw))
    assets = dist/'reader'
    def put(src, dst):
        dst.parent.mkdir(parents=True,exist_ok=True)
        copyfile(src,dst)

    for name, version in [('pdfjs-dist','5.6.205'),('pdf-lib','1.17.1'),('tesseract.js','7.0.0'),('tesseract.js-core','7.0.0')]:
        root=modules/name
        assert json.loads((root/'package.json').read_text())['version']==version
        put(next(root.glob('LICENSE*')),assets/(name+'-LICENSE.txt'))
    pdf=modules/'pdfjs-dist'
    for name in ('pdf.min','pdf.worker.min'):
        put(pdf/'legacy/build'/(name+'.mjs'), assets/(name+'.js'))
    for sub in ('cmaps','standard_fonts','wasm'):
        for f in (pdf/sub).iterdir():
            if sub!='cmaps' or f.name.startswith(('LICENSE','KSC','UniKS','Adobe-Korea')):
                put(f,assets/sub/f.name)
    for f in ('worker.min.js','tesseract.min.js'):
        for suffix in ('','.LICENSE.txt'):
            put(modules/'tesseract.js/dist'/(f+suffix),assets/(f+suffix))
    put(modules/'tesseract.js-core/tesseract-core-simd-lstm.wasm.js',assets/'core.js')
    put(modules/'pdf-lib/dist/pdf-lib.min.js',assets/'pdf-lib.js')
    put(lang.parent/'licenses/tessdata.txt',assets/'tessdata-LICENSE.txt')
    put(lang/'kor.traineddata.gz',assets/'kor.traineddata.gz')
    for f in ('review.html','reader.js','models.js','workspace.js','reader.css','understand.js','PretendardVariable.woff2','Pretendard-LICENSE.txt'):
        src=Path(__file__).resolve().parents[1]/'webapp'/f
        copyfile(src,dist/f)


if __name__=='__main__':
    build(*map(Path,sys.argv[1:]))
