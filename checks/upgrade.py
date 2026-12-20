from playwright.sync_api import sync_playwright
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from threading import Thread
from functools import partial
from tempfile import TemporaryDirectory
import shutil,json,os
folder=TemporaryDirectory()
f=Path(folder.name)/'index.html'
class Silent(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Silent,directory=folder.name))
Thread(target=server.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{server.server_port}/'
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.getenv('CHROME'))
 p=b.new_context(viewport={'width':1340,'height':930}).new_page()
 p.set_default_timeout(3700)
 errors=[];p.on('pageerror',lambda e: errors.append(str(e)))
 def click(name):p.get_by_text(name,exact=True).first.click()
 def action(name):p.locator('[data-do='+name+']').first.click()
 def check(s):p.get_by_text(s,exact=True).first.wait_for()
 def num():return [v.replace(chr(160),' ') for v in p.locator('.cards strong').all_text_contents()]
 def width():assert p.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
 def img(name):p.screenshot(path=name+'.png',full_page=True)
 def sku(s):p.locator('[data-sku='+s+']').click()
 def rows():return p.evaluate("""async()=>await new Promise((ok,fail)=>{let r=indexedDB.open('campus-drop-v1');r.onerror=fail;r.onsuccess=()=>{let q=r.result.transaction('attempts').objectStore('attempts').getAll();q.onsuccess=()=>{r.result.close();ok(q.result.sort((a,b)=>a.catalog_view-b.catalog_view))}}})""")
 def screen(w):p.set_viewport_size({'width':w,'height':815}); width()
 def resume(item):p.locator('.draft').filter(has_text=item).locator('button').click()
 def buy():
  action('checkout');check('Оформление заказа');check('Главный корпус');width()
  action('review');check('Проверьте заказ');action('order');check('Заказ оформлен');width()
 shutil.copyfile('before.html',f)
 p.goto(url);click('M');action('checkout');p.locator('#point').select_option('Главный корпус')
 action('review');action('order');check('Заказ оформлен')
 action('new');sku('tee');click('XL');action('checkout');check('Оформление заказа')
 original=rows();assert len(original)==2 and not original[1].get('sku')
 shutil.copyfile('../site/index.html',f)
 p.goto(url+'?new#mine');check('Продолжить выбор');check('Принят')
 assert rows()==original
 click('Продолжить выбор');sku('tee');click('L');action('checkout');check('Оформление заказа')
 assert len(rows())==2 and rows()[1]['id']==original[1]['id']
 print('12. Обновление прежней локальной версии. Сохранены принятый заказ и ID незавершённой попытки. Недостающий выбор внесён заново.')
 ctx=p.context;p.close();p=ctx.new_page();p.set_default_timeout(3900);p.goto(url+'?new');check('Оформление заказа')
 assert 'L' in p.locator('.item').inner_text() and rows()[1]['size']=='L'
 print('13. Закрытие вкладки и повторный вход в том же профиле. Открыта футболка L на этапе оформления.')
 action('back');check('Футболка Campus')
 for i in [2,3,4,5]:
  p.get_by_label('Увеличить').click();p.reload();check('Футболка Campus')
  assert p.locator('.counter b').inner_text()==str(i)
 assert p.get_by_label('Увеличить').is_disabled()
 print('14. При немедленном обновлении после каждого нажатия «+» количество дошло до 5. Шестую единицу добавить нельзя.')
 b.close()
server.shutdown()
