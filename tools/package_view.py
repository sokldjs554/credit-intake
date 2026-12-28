"""Export a read-only, offline viewer with synthetic examples only."""
import json
from base64 import b64encode
from pathlib import Path
import sys
from webapp import server as app


def build(samples, output):
    app.SAMPLES = samples
    items = {k: app.example(k, app.sample(k)) for k in app.NAMES}
    html = (app.WEB/'index.html').read_text()
    face = b64encode((app.WEB/'PretendardVariable.woff2').read_bytes()).decode('ascii')
    license = (app.WEB/'Pretendard-LICENSE.txt').read_text()
    html = html.replace('</head>', '<!--'+license+'--><style>@font-face{font-family:PrintSans;'+
                        'font-weight:45 920;src:url(data:font/woff2;base64,'+face+') format("woff2")}</style></head>')
    html = html.replace('<link rel="stylesheet" href="/style.css">',
                        '<style>'+(app.WEB/'style.css').read_text()+'</style>')
    script = 'window.EXAMPLES='+json.dumps(items,ensure_ascii=False).replace('<',r'\u003c')+';\n'
    js = '<script>'+script+(app.WEB/'app.js').read_text()+'</script>'
    from tools.browser_assets import attach
    output.write_text(attach(html.replace('<script src="/app.js"></script>',js)))


if __name__=='__main__':
    build(*map(Path,sys.argv[1:]))
