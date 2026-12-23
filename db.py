import csv, hashlib, hmac, os, secrets, sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILE = os.getenv("SHOP_DB", str(ROOT / "shop.db"))


def connect():
    db = sqlite3.connect(FILE)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


def password(text, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac('sha256', text.encode(), bytes.fromhex(salt), 600000)
    return salt + ':' + digest.hex()


def register(db, login, text, confirm):
    login = login.strip().lower()
    if not (3 <= len(login) <= 30 and all(c.isalnum() or c in '_-' for c in login)):
        raise ValueError('Логин должен содержать от 3 до 30 букв, цифр, дефисов или знаков подчёркивания')
    if not isinstance(text,str) or not 8 <= len(text) <= 128 or not text.strip():
        raise ValueError('Введите пароль длиной от 8 до 128 символов')
    if text != confirm:
        raise ValueError('Пароли не совпадают')
    # Роль назначает сервер. Уникальность логина гарантирует SQLite.
    row = db.execute("""INSERT INTO users(login,password,role_id)
        VALUES(?,?,(SELECT id FROM roles WHERE name='Покупатель'))
        ON CONFLICT(login) DO NOTHING""", (login,password(text)))
    if not row.rowcount:
        raise ValueError('Этот логин уже занят')
    return row.lastrowid


def authenticate(db, login, text):
    login = login.strip().lower()
    u = db.execute("SELECT * FROM users WHERE login=?", (login,)).fetchone()
    if u and hmac.compare_digest(u['password'], password(text, u['password'].split(':')[0])):
        return u['id']
    raise ValueError("Неверный логин или пароль")


def migrate(db):
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='users'").fetchone():
        # Обновляем старую базу без повторного импорта заказов.
        if 'archived' not in {r[1] for r in db.execute("PRAGMA table_info(products)")}:
            db.execute("ALTER TABLE products ADD COLUMN archived INTEGER NOT NULL DEFAULT 0 CHECK(archived IN (0,1))")
            db.commit()
        return
    db.executescript("BEGIN;\n" + (ROOT/'schema.sql').read_text(encoding='utf8'))
    for login, role in [('oleg','Покупатель'), ('anna','Покупатель'),
                        ('manager','Менеджер'), ('admin','Администратор')]:
        db.execute("INSERT OR IGNORE INTO roles(name) VALUES(?)", (role,))
        db.execute("INSERT INTO users(login,password,role_id) SELECT ?,?,id FROM roles WHERE name=?",
                   (login, password(login+'123'), role))
    with (ROOT/'raw.csv').open(encoding='utf8') as file:
        rows = csv.reader(file, delimiter=';')
        next(rows)
        for num, day, login, status, goods in rows:
            uid = db.execute("SELECT id FROM users WHERE login=?", (login,)).fetchone()[0]
            db.execute("INSERT INTO orders VALUES(?,?,?,?)", (num, uid, day, status))
            for entry in goods.split(','):
                sku, name, category, brand, price, qty = entry.split('|')
                db.execute("INSERT OR IGNORE INTO categories(name) VALUES(?)", (category,))
                db.execute("INSERT OR IGNORE INTO brands(name) VALUES(?)", (brand,))
                # Остаток на момент импорта задаётся отдельно от истории продаж.
                db.execute("""INSERT INTO products(sku,name,category_id,brand_id,price,stock)
                    SELECT ?,?,c.id,b.id,?,12 FROM categories c, brands b WHERE c.name=? AND b.name=?
                    ON CONFLICT(sku) DO NOTHING""", (sku,name,price,category,brand))
                db.execute("INSERT INTO items SELECT ?,id,?,? FROM products WHERE sku=?", (num,qty,price,sku))
    db.commit()


if __name__ == '__main__':
    with connect() as db:
        migrate(db)
        print("SQLite", sqlite3.sqlite_version, " • ", FILE)
        print("foreign_key_check:", list(db.execute('PRAGMA foreign_key_check')))
        for name, in db.execute("SELECT name FROM sqlite_master WHERE type='table'"):
            print(name, db.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0])
