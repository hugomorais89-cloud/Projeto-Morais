"""Extrai quadros de um vídeo MP4 da equipe abrindo-o no Chrome do sistema.

Uso (com o .venv do projeto):
  .venv\\Scripts\\python .claude\\skills\\nova-seguradora\\scripts\\quadros.py <video.mp4> <pasta_saida> [passo_em_segundos]

Por que assim: o ffmpeg que vem com o Playwright não lê MP4, e page.set_content não carrega
vídeo file://. Abrir o arquivo direto (page.goto(file uri)) e ir pulando o currentTime funciona.
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

video, pasta = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
passo = float(sys.argv[3]) if len(sys.argv) > 3 else 3
pasta.mkdir(parents=True, exist_ok=True)
with sync_playwright() as pw:
    nav = pw.chromium.launch(executable_path=CHROME)
    page = nav.new_page(viewport={"width": 1600, "height": 900})
    page.goto(video.as_uri())
    page.wait_for_selector("video")
    page.evaluate("""() => { const v = document.querySelector('video'); v.id = 'v'; v.pause();
        v.removeAttribute('autoplay'); v.style.cssText = 'width:1600px;height:900px;object-fit:contain'; }""")
    dur = page.evaluate("""() => new Promise(r => { const v = document.getElementById('v');
        if (v.readyState >= 1) r(v.duration); else v.onloadedmetadata = () => r(v.duration); })""")
    print("duracao", dur)
    t, i = 0.5, 0
    while t < dur:
        page.evaluate("""(t) => new Promise(r => { const v = document.getElementById('v');
            v.onseeked = () => r(); v.currentTime = t; })""", t)
        page.wait_for_timeout(150)
        page.screenshot(path=str(pasta / f"q{i:03d}_{t:06.1f}.png"))
        t += passo
        i += 1
    nav.close()
print("quadros", i)
