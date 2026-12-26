import sys
from playwright.sync_api import sync_playwright
out=sys.argv[1]
with sync_playwright() as p:
 b=p.chromium.launch()
 pg=b.new_page(viewport={"width":430,"height":900},device_scale_factor=2)
 pg.goto("http://127.0.0.1:8765/login/")
 pg.fill("input[name=username]","aria"); pg.fill("input[name=password]","demo12345")
 pg.click("button[type=submit], button")
 pg.wait_for_load_state("networkidle"); pg.wait_for_timeout(800)
 pg.screenshot(path=out,full_page=True)
 b.close()
print(out)
