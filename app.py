import json, secrets, sqlite3
from contextlib import closing
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from db import connect, migrate, authenticate, register, ROOT
from shop import state, action

sessions = {}


class Handler(BaseHTTPRequestHandler):
    def reply(self, data, status=200, cookie=None, mime='application/json'):
        if not isinstance(data,bytes):
            data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type', mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        if cookie is not None:
            self.send_header('Set-Cookie',f'sid={cookie}; HttpOnly; SameSite=Strict; Path=/')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path
        files = {'/':('index.html','text/html'), '/app.js':('app.js','text/javascript'),
                 '/style.css':('style.css','text/css')}
        if path not in files:
            return self.send_error(404)
        name, mime = files[path]
        self.reply((ROOT/'static'/name).read_bytes(),mime=mime)

    def do_POST(self):
        if self.headers.get_content_type()!='application/json':
            return self.reply({'error':'Ожидается JSON'},415)
        cookie = SimpleCookie(self.headers.get('Cookie','')).get('sid')
        sid = cookie.value if cookie else ''
        uid = sessions.get(sid)
        path = self.path[1:]
        try:
            size = int(self.headers.get('Content-Length',0))
            if not 0 < size <= 8192:
                raise TypeError
            data = json.loads(self.rfile.read(size))
            if not isinstance(data,dict):
                raise TypeError
            with closing(connect()) as db, db:
                if path in ('login','register'):
                    if path=='register':
                        uid = register(db,data['login'],data['password'],data['confirm'])
                        db.commit()
                    else:
                        uid = authenticate(db,data['login'],data['password'])
                    sessions.pop(sid,None)
                    sid = secrets.token_hex(24)
                    sessions[sid] = uid
                    return self.reply(state(db,uid),cookie=sid)
                if path=='logout':
                    sessions.pop(sid,None)
                    return self.reply({},cookie='')
                if not uid:
                    return self.reply({},401)
                db.execute('BEGIN IMMEDIATE')
                msg = action(db,uid,path,data) if path!='state' else None
                result = state(db,uid)
            self.reply(dict(result,message=msg))
        except PermissionError:
            self.reply({'error':'Недостаточно прав'},403)
        except sqlite3.IntegrityError:
            self.reply({'error':'Артикул уже занят или неверно выбрана категория либо марка'},409)
        except sqlite3.Error:
            self.reply({'error':'База данных временно недоступна'},503)
        except (KeyError,TypeError,AttributeError,json.JSONDecodeError,UnicodeError):
            self.reply({'error':'Проверьте формат данных'},400)
        except ValueError as e:
            self.reply({'error':str(e)},400)


if __name__=='__main__':
    with closing(connect()) as db:
        migrate(db)
    server = ThreadingHTTPServer(("127.0.0.1",8080),Handler)
    import sys, webbrowser
    if "--open" in sys.argv:
        webbrowser.open("http://127.0.0.1:8080")
    print('SwitchLab • http://127.0.0.1:8080',flush=True)
    server.serve_forever()
