"""把 HTML 以 1920x1080、2 倍解析度輸出成 3840x2160 PNG，並產生 1440 寬預覽。
用法：python render.py page.html out.png
"""
import sys
from playwright.sync_api import sync_playwright
from PIL import Image
html,out=sys.argv[1],sys.argv[2]
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':1920,'height':1080},device_scale_factor=2)
    pg.goto('file://'+__import__('os').path.abspath(html)); pg.wait_for_timeout(2500)
    pg.screenshot(path=out); b.close()
Image.open(out).resize((1440,810)).save(out.replace('.png','_preview.png'))
print(out)
