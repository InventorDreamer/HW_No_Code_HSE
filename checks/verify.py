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
 p=b.new_page(viewport={'width':1340,'height':930})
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
 shutil.copyfile('../site/index.html',f)
 p.goto(url+'#metrics');check('Средний чек')
 assert num()==['—','—','0','0','0 руб.','—'] and not rows()
 assert p.locator('nav a').count()==3
 print('01. Чистый профиль, 6 метрик, без демонстрационных данных.')
 click('Магазин');check('Худи Campus')
 action('checkout');check('Выберите размер перед оформлением.')
 first=rows()[0];assert first['sku']=='hoodie' and not first.get('checkout_start')
 print('02. Просмотр записан, при пустом размере оформление заблокировано.')
 click('M');click('Мои заказы');check('Продолжить выбор');p.reload();check('Продолжить выбор')
 resume('Худи');check('Худи Campus');assert p.locator('[data-size=M]').get_attribute('aria-pressed')=='true'
 action('checkout');check('Оформление заказа');check('Главный корпус')
 assert not p.locator('select').count()
 p.reload();check('Оформление заказа')
 click('Мои заказы');check('Продолжить оформление');action('new');sku('bag')
 p.get_by_label('Увеличить').click()
 p.reload();check('Шопер Campus');assert p.locator('.counter b').inner_text()=='2'
 click('Мои заказы');check('Продолжить оформление');check('Продолжить выбор');img('drafts')
 assert len(rows())==2
 print('03. Два независимых черновика после обновления. Худи M и два шопера.')
 screen(360);img('mobile');resume('Худи');check('Оформление заказа');width();img('checkout')
 assert rows()[0]['id']==first['id']
 action('back');check('Худи Campus');width();action('checkout');check('Оформление заказа')
 assert len(rows())==2 and rows()[0]['checkout_start'] is not None
 action('review');check('Проверьте заказ');width();action('close');assert 'order_created' not in rows()[0]
 print('04. На экране 360 px доступны выбор, проверка и возврат. Отказ от подтверждения не создаёт заказ.')
 action('review');check('Проверьте заказ')
 p.evaluate("""()=>{const save=IDBObjectStore.prototype.put;IDBObjectStore.prototype.put=function(...a){if(this.name==='attempts'&&a[0].order_created){IDBObjectStore.prototype.put=save;this.transaction.abort();return}return save.apply(this,a)}}""")
 action('order');p.locator('[role=alert]').wait_for()
 assert 'order_created' not in rows()[0];img('failure')
 print('05. Принудительный откат записи. Сообщение:',p.locator('[role=alert]').inner_text())
 action('review');check('Проверьте заказ')
 p.locator('[data-do=order]').evaluate('b=>{b.click();b.click()}')
 check('Заказ оформлен');p.reload();check('Заказ оформлен')
 assert len(rows())==2 and rows()[0]['id']==first['id'] and rows()[0]['order_created']
 assert first['id'][:8].upper() in p.locator('.receipt').inner_text()
 print('06. Повтор после сбоя и двойное подтверждение. Номер сохранился, создан один заказ.')
 click('Мои заказы');check('Продолжить выбор');width();resume('Шопер');check('Шопер Campus');buy()
 action('new');sku('cup');buy()
 p.locator('[data-cancel]').click();action('cancel');check('Отменён')
 action('new');sku('tee');click('XL');action('checkout');check('Оформление заказа')
 p.goto(url+'#mine');check('Продолжить оформление');width()
 assert len(rows())==4 and p.locator('.receipt').count()==3
 screen(1240);img('mine')
 click('Метрики');check('Средний чек');screen(360);width();screen(1240);img('metrics')
 a=sorted(rows(),key=lambda x:x['catalog_view'])
 assert sum('order_created' in x for x in a)==3 and sum('order_cancelled' in x for x in a)==1
 assert sum(x['price']*x['qty'] for x in a if x.get('order_created') and not x.get('order_cancelled'))==5880
 print('07. Сверка панели по четырём учебным попыткам:',num())
 assert num()==['75 %','33,3 %','2','3','5 880 руб.','2 940 руб.']
 assert p.locator('.bars b').all_text_contents()==['0','0','1','0','0']
 Path('attempts.json').write_text(json.dumps(a,ensure_ascii=False,indent=2))
 other=b.new_page();other.goto(url+'#mine');other.get_by_text('Здесь появятся черновики и оформленные заказы.').wait_for(timeout=4000)
 assert other.locator('.draft,.receipt').count()==0;other.close()
 print('08. Второй профиль браузера не видит заказов и черновиков первого.')
 p.goto(url+'#events');p.locator('.shop').wait_for()
 assert not p.locator('.log,[data-do=rows],[data-do=reset],#raw').count()
 print('09. Старый адрес журнала не открывает записи.')
 p.goto(url+'#mine');resume('Футболка');check('Оформление заказа');action('review');action('order');check('Заказ оформлен')
 assert len(rows())==4 and all(x['order_created'] for x in rows())
 print('10. Все четыре товара прошли оформление. Возврат к футболке сохранил ID.')
 p.goto(Path('../site/index.html').resolve().as_uri()+'#shop');check('Худи Campus');sku('cup');buy();p.reload();check('Заказ оформлен')
 assert not errors,errors
 print('11. Отдельный файл открывается в Chromium и сохраняет заказ. Ошибок JavaScript нет.')
 b.close()
server.shutdown()
