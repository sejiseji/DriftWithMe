from playwright.sync_api import sync_playwright
import subprocess,time,json,pathlib,sys,os
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from threading import Thread
server=ThreadingHTTPServer(('127.0.0.1',0),SimpleHTTPRequestHandler)
Thread(target=server.serve_forever,daemon=True).start()
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM','/tmp/chromium'),headless=True,args=['--no-sandbox','--mute-audio','--disable-dev-shm-usage'])
    page=browser.new_page()
    page.on('console',lambda m:print('console:',m.text[:1200],flush=True))
    page.on('pageerror',lambda e:print('page-error:',str(e)[:1200],flush=True))
    page.on('response',lambda r: print('failed-response:',r.status,r.url,flush=True) if r.status>=400 else None)
    page.goto(f'http://127.0.0.1:{server.server_port}/{sys.argv[1] if len(sys.argv)>1 else "browser.html"}')
    page.wait_for_function('window.result || window.failure',timeout=240000)
    failure=page.evaluate('window.failure')
    if failure:raise RuntimeError(failure)
    result=page.evaluate('window.result')
    pathlib.Path(sys.argv[2] if len(sys.argv)>2 else 'browser_results.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2),flush=True)
    browser.close()
