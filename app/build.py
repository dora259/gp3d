# Web版 (index.html) から、アプリに入れる www を作る。外部の部品はすべて中に入れて、通信なしでも起動できるようにする
import os, re, shutil, subprocess, sys, pathlib
here = pathlib.Path(__file__).resolve().parent
src, out = pathlib.Path(sys.argv[1]).resolve(), here / sys.argv[2]
shutil.rmtree(out, ignore_errors=True)
(out / 'vendor/fonts').mkdir(parents=True)
s = (src / 'index.html').read_text(encoding='utf-8')

def sub(a, b, n=1):
    global s
    assert s.count(a) == n, f'置き換える場所が {s.count(a)} か所: {a[:70]}'
    s = s.replace(a, b)

# 1) ブラウザ用の「縦持ちでも横表示」は使わない (アプリ側で横画面に固定する)
a = s.index('<script>/* 縦持ちでも横画面で表示する'); b = s.index('</script>', a) + len('</script>')
s = s[:a] + '<script>window.BOL_APP=true;</script>' + s[b:]
# 2) 「ホーム画面に追加してから遊ぶ」の案内は出さない
sub('const installed = navigator.standalone', 'const installed = window.BOL_APP || navigator.standalone')
# 3) 外部の部品を、中に入れたものに差し替える
nm = here / 'node_modules'
sub('<script src="https://cdn.tailwindcss.com/3.4.17"></script>', '')
sub('https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js', 'vendor/three.min.js')
shutil.copy(nm / 'three/build/three.min.js', out / 'vendor/three.min.js')
css = []
for name, weights in [('dotgothic16', [400]), ('inter', [400, 600, 800, 900]), ('jetbrains-mono', [600, 800]), ('noto-sans-jp', [400, 700, 900])]:
    pkg = nm / '@fontsource' / name
    shutil.copytree(pkg / 'files', out / 'vendor/fonts/files', dirs_exist_ok=True,
                    ignore=lambda d, fs: [f for f in fs if not (f.endswith('.woff2') and any(f'-{w}-normal' in f for w in weights))])
    for w in weights:
        css.append(re.sub(r",\s*url\([^)]*\.woff\) format\('woff'\)", '', (pkg / f'{w}.css').read_text(encoding='utf-8')))
(out / 'vendor/fonts/all.css').write_text('\n'.join(css).replace('./files/', 'files/'), encoding='utf-8')
a = s.index('<link href="https://fonts.googleapis.com/css2?family=Inter'); b = s.index('>', a) + 1
s = s[:a] + '<link href="vendor/fonts/all.css" rel="stylesheet">' + s[b:]
sub('https://fonts.googleapis.com/css2?family=DotGothic16&display=swap', 'vendor/fonts/all.css')
# 4) プライバシーポリシーはWebのページを開く
sub('href="privacy.html"', 'href="https://dora259.github.io/gp3d/privacy.html"')
(here / 'tw-input.css').write_text('@tailwind base;\n@tailwind components;\n@tailwind utilities;\n')
(here / 'tw-scan.html').write_text(s, encoding='utf-8')
subprocess.run(['npx', 'tailwindcss', '-i', 'tw-input.css', '-o', str(out / 'vendor/tw.css'), '--content', 'tw-scan.html', '--minify'], cwd=here, check=True)
os.remove(here / 'tw-input.css'); os.remove(here / 'tw-scan.html')
sub('</head>', '<link rel="stylesheet" href="vendor/tw.css">\n</head>')
# CIでの起動確認用: 画面に結果を出す (本番のビルドでは入れない)
if os.environ.get('SMOKE'):
    probe = """<script>window.__err=[];addEventListener('error',function(e){__err.push(String(e.message).slice(0,90))});addEventListener('unhandledrejection',function(e){__err.push('P '+String(e.reason).slice(0,90))});
setTimeout(async function(){var r;try{r=await rankConnect}catch(e){r=String(e)}var d=document.createElement('div');d.style.cssText='position:fixed;left:8px;bottom:8px;z-index:2147483647;background:#000d;color:#7dff8a;font:12px monospace;padding:6px;max-width:92vw';
d.textContent='secure='+isSecureContext+' crypto='+!!(window.crypto&&crypto.subtle)+' three='+(window.THREE&&THREE.REVISION)+' server='+r+' errors='+__err.length+' '+__err.slice(0,3).join(' | ');document.body.appendChild(d)},12000);</script>"""
    sub('<meta charset="UTF-8">', '<meta charset="UTF-8">' + probe)
(out / 'index.html').write_text(s, encoding='utf-8')
for f in src.iterdir():
    if f.suffix in ('.mp3', '.wav', '.png', '.webmanifest') or f.name == 'version.txt':
        shutil.copy(f, out / f.name)
left = re.findall(r'(?:src|href)="https://(?:cdn|fonts)[^"]*"', s)
assert not left, left
print('OK', sum(p.stat().st_size for p in out.rglob('*') if p.is_file()) // 1024 // 1024, 'MB')
