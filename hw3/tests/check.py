"""Запуск из корня проекта. Снимки пишутся в отдельную папку, исходный протокол остаётся без изменений."""
import json,os,sys,hashlib,base64
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from threading import Thread
from functools import partial
from playwright.sync_api import sync_playwright
from PIL import Image
import zxingcpp
folder=Path(sys.argv[1] if len(sys.argv)>1 else 'run-qr')
folder.mkdir(exist_ok=True,parents=True)
class Handler(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory='site'))
Thread(target=server.serve_forever,daemon=True).start()
url='http://127.0.0.1:%s/'%server.server_port
with sync_playwright() as pw:
 opts={}
 if os.environ.get('CHROME'):opts['executable_path']=os.environ['CHROME']
 if os.getenv('USE_SYSTEM_PROXY'):opts['proxy']={'server':os.environ['HTTPS_PROXY'],'bypass':'127.0.0.1,localhost'}
 b=pw.chromium.launch(**opts)
 ctx=b.new_context(viewport={'width':1200,'height':845},timezone_id='Europe/Moscow',locale='ru-RU')
 p=ctx.new_page();p.set_default_timeout(18500)
 reqs=[];responses=[];errors=[]
 p.on('request',lambda r:reqs.append(r.url) if 'api.qrserver.com/' in r.url else None)
 p.on('response',lambda r:responses.append(r) if 'api.qrserver.com/' in r.url else None)
 p.on('pageerror',lambda e:errors.append(str(e)))
 def see(s):p.get_by_text(s,exact=True).first.wait_for()
 def click(s):p.get_by_text(s,exact=True).first.click()
 def shot(s):
  assert p.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
  p.screenshot(path=folder/(s+'.png'),full_page=True)
 def buy():
  click('M');p.locator('[data-do=checkout]').click();click('Проверить заказ');see('Проверьте заказ');click('Подтвердить заказ');see('Заказ оформлен')
 def qr():
  click('Показать QR-код'); p.locator('.ticket img').wait_for()
 def scan():
  img=p.locator('.ticket img');img.evaluate('(im)=>im.decode()'); img.screenshot(path=folder/'display.png')
  return zxingcpp.read_barcode(Image.open(folder/'display.png').convert('RGB')).text
 def log():
  p.goto(url+'#qr-log');see('Скачать журнал JSON')
  with p.expect_download() as e:click('Скачать журнал JSON')
  e.value.save_as(folder/'journal.json')
  return json.loads((folder/'journal.json').read_text())
 p.goto(url);click('M');p.locator('[data-do=checkout]').click();click('Проверить заказ');see('Проверьте заказ');shot('01-input')
 click('Подтвердить заказ');see('Заказ оформлен');shot('02-order')
 number=p.locator('.receipt .split b').inner_text().split()[-1];print('Заказ',number)
 qr();shot('03-qr');decoded=scan()
 assert decoded=='CAMPUS-'+number
 assert len(responses)==1 and responses[0].status==200 and len(reqs)==1
 image=base64.b64decode(p.locator('.ticket img').get_attribute('src').split(',')[1]);(folder/'response.png').write_bytes(image)
 assert zxingcpp.read_barcode(Image.open(folder/'response.png').convert('RGB')).text==decoded
 result={'order':number,'endpoint':reqs[0],'http':responses[0].status,'content_type':responses[0].headers['content-type'],'size':len(image),'sha256':hashlib.sha256(image).hexdigest(),'scanned':decoded}
 print('QRServer',result)
 click('Закрыть');p.reload();see('Заказ оформлен');ctx.set_offline(True)
 qr();assert scan()==decoded and len(reqs)==1;shot('04-cached');click('Закрыть');ctx.set_offline(False)
 print('Повтор после перезагрузки без сети. Всего запросов',len(reqs))
 click('Новый заказ');p.locator('[data-sku=cup]').click();p.locator('[data-do=checkout]').click();click('Проверить заказ');click('Подтвердить заказ');see('Заказ оформлен')
 second=p.locator('.receipt .split b').inner_text().split()[-1]
 ctx.set_offline(True);click('Показать QR-код');see('Повторить запрос');shot('05-offline')
 assert second in p.locator('dialog').inner_text();print('Сеть отключена. Номер сохранён',second)
 ctx.set_offline(False);click('Повторить запрос');p.locator('.ticket img').wait_for();shot('06-retry')
 assert scan()=='CAMPUS-'+second;click('Закрыть')
 assert len(responses)==2 and len(reqs)==3
 assert reqs[1]==reqs[2] and responses[-1].status==200
 result.update({'reopen_additional_requests':0,'retry_order':second,'failed_request':reqs[1],'retry_request':reqs[2],'retry_http':responses[-1].status})
 (folder/'http.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
 rows=log();shot('07-log')
 assert len(rows)==2 and [e['event'] for e in rows[0]['qrLog']]==['request','ready','cache_hit']
 assert [e['event'] for e in rows[1]['qrLog']]==['request','error','request','ready']
 print('Повтор после включения сети',second,'HTTP 200. В журнале 2 заказа и 7 событий.')
 click('Мои заказы');p.locator('[data-cancel]').first.click();click('Да, отменить');see('Отменён')
 assert p.locator('[data-qr]').count()==1
 print('Отменённый заказ не показывает код.')
 p.set_viewport_size({'width':360,'height':805});p.goto(url+'?test=DEMO');see('Начать');shot('08-task')
 click('Начать');buy();qr();p.locator('#trialResult:not(:empty)').wait_for();shot('09-mobile')
 assert 'Задание выполнено' in p.locator('#trialResult').inner_text()
 print('Учебный прогон DEMO, экран 360 px. Не включается в выборку.')
 p.reload();see('Заказ оформлен');assert 'Задание выполнено' in p.locator('#study').inner_text()
 p.goto(url+'?test=P01');see('Начать');click('Начать');p.locator('.shop').wait_for()
 p.clock.install();p.clock.fast_forward(91000);p.reload();p.get_by_text('Время истекло',exact=False).first.wait_for()
 print('Изолированный технический тест. После 90 секунд получен тайм-аут.')
 assert not errors,errors
 b.close()
server.shutdown()
