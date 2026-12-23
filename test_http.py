"""Проверка HTTP API как чёрного ящика, без обращения к таблицам."""
import json, unittest, threading, tempfile
from urllib.request import Request, build_opener, HTTPCookieProcessor, ProxyHandler
from urllib.error import HTTPError
from unittest.mock import patch
import app, db


class HttpTest(unittest.TestCase):
    def test_purchase(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(db,'FILE',folder+'/test.db'):
            c=db.connect()
            db.migrate(c)
            c.close()
            with app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler) as server:
                threading.Thread(target=server.serve_forever,daemon=True).start()
                client=build_opener(ProxyHandler({}),HTTPCookieProcessor())

                def post(path,**body):
                    request=Request(f'http://127.0.0.1:{server.server_port}/'+path,
                                    json.dumps(body).encode(),{'Content-Type':'application/json'})
                    with client.open(request, timeout=5) as r:
                        return json.load(r)

                try:
                    with self.assertRaises(HTTPError) as err:
                        post('login',login='oleg',password='wrong')
                    self.assertEqual(err.exception.code,400)
                    new=post('register',login='Demo',password='test-123',confirm='test-123',role='Администратор')
                    self.assertEqual(new['user']['role'],'Покупатель')
                    self.assertEqual((new['orders'],new['cart']),([],[]))
                    post('logout')
                    post('login',login='DEMO',password='test-123')
                    with self.assertRaises(HTTPError) as err:
                        post('save',name='Test')
                    self.assertEqual(err.exception.code,403)
                    post('cart',id=3,delta=1)
                    result=post('buy')
                    self.assertEqual(result['cart'],[])
                    self.assertEqual(result['orders'][0]['items'][0]['price'],1450)
                    post('logout')
                    with self.assertRaises(HTTPError) as err:
                        post('state')
                    self.assertEqual(err.exception.code,401)
                finally:
                    server.shutdown()
