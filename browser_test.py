from playwright.sync_api import sync_playwright
import os,sys
import tempfile
folder=tempfile.TemporaryDirectory()
os.makedirs('docs/screens',exist_ok=True)
sys.path.insert(0,os.getcwd())
import app,db,threading
db.FILE=folder.name+'/browser.db'
if os.path.exists(db.FILE):os.unlink(db.FILE)
with db.connect() as c:db.migrate(c)
server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
with sync_playwright() as pw:
 b=pw.chromium.launch(headless=True)
 p=b.new_page(viewport={'width':1280,'height':860})
 p.on('pageerror',lambda e:print(e))
 p.set_default_timeout(8000)
 p.on('dialog',lambda d:d.accept())
 p.goto('http://127.0.0.1:'+str(server.server_port))
 def click(s):p.get_by_text(s,exact=True).first.click()
 def fill(k,v):p.fill('[name='+k+']',v)
 def login(u,pw=None):
  fill('login',u);fill('password',pw or u+'123');click('Войти')
 def shot(s):
  p.wait_for_timeout(300)
  p.screenshot(path='docs/screens/'+s+'.png')
 login('oleg','wrong');p.wait_for_selector('.error');shot('01-login')
 login('oleg');p.wait_for_selector('.card');shot('02-products')
 p.fill('.controls input','kumo')
 p.select_option('.controls select:first-of-type','1')
 p.select_option('#sort','desc')
 assert p.locator('.card h2').all_text_contents()==['Mint Tactile','Peach Linear']
 shot('03-search')
 click('В корзину');click('Корзина · 1');click('+');click('Корзина · 2');shot('04-cart')
 click('Оформить заказ');p.wait_for_selector('text=Заказ №105 оформлен');shot('05-ordered')
 click('Выйти');login('manager');click('Заказы');click('Взять в сборку');p.wait_for_selector('text=Статус обновлён');shot('06-manager')
 click('Выйти');login('admin');click('＋ Добавить товар')
 for k,v in dict(name='Lavender Linear',sku='SW04',price='1590',stock='8').items():fill(k,v)
 shot('07-new');click('Сохранить');p.wait_for_selector('text=Товар сохранён')
 p.fill('.controls input','lavender');click('Изменить');fill('price','-5');click('Сохранить')
 p.wait_for_selector('text=Укажите целое');shot('08-error');fill('price','1550');click('Сохранить')
 p.wait_for_selector('dialog',state='hidden');shot('09-edited')
 click('Заказы');click('Выдать');p.wait_for_selector('section:first-of-type [data-state=Выдан]');shot('10-admin')
 p.set_viewport_size({'width':390,'height':844});click('Каталог');click('Сбросить');p.wait_for_timeout(400)
 assert p.evaluate('document.documentElement.scrollWidth<=390')
 b.close()
 print('BROWSER PASS')
