"""Правила магазина. Изменения выполняются внутри транзакции сервера."""
NEXT = {'Новый':['В сборке','Отменён'], 'В сборке':['Выдан','Отменён']}


def rows(db, sql, *args):
    return [dict(r) for r in db.execute(sql, args)]


def account(db, uid):
    return dict(db.execute("""SELECT login,roles.name AS role FROM users
        JOIN roles ON role_id=roles.id WHERE users.id=?""", (uid,)).fetchone())


def state(db, uid):
    user = account(db, uid)
    orders = rows(db, """SELECT o.*,login FROM orders o JOIN users u ON u.id=o.user_id
                  WHERE o.user_id=? OR ? ORDER BY o.id DESC""", uid, user['role']!='Покупатель')
    for order in orders:
        order['items'] = rows(db, """SELECT name,qty,i.price FROM items i
            JOIN products p ON p.id=i.product_id WHERE order_id=?""", order['id'])
    return dict(user=user, orders=orders, steps=NEXT,
                products=rows(db,'SELECT * FROM products WHERE archived=0 ORDER BY id'),
                categories=rows(db,'SELECT * FROM categories'), brands=rows(db,'SELECT * FROM brands'),
                cart=rows(db,'SELECT * FROM cart WHERE user_id=?',uid))


def number(n, low=1):
    if type(n) != int or not low <= n <= 1000000:
        raise ValueError(f'Укажите целое число от {low} до 1 000 000')
    return n


def change_cart(db, uid, pid, delta):
    p = db.execute('SELECT stock FROM products WHERE id=? AND archived=0',(pid,)).fetchone()
    if not p or delta not in (-1,1):
        raise ValueError('Проверьте товар и количество')
    row = db.execute('SELECT qty FROM cart WHERE user_id=? AND product_id=?',(uid,pid)).fetchone()
    qty = (row[0] if row else 0) + delta
    if delta > 0 and qty > p[0]:
        raise ValueError('Недостаточно товара на складе')
    if qty <= 0:
        db.execute('DELETE FROM cart WHERE user_id=? AND product_id=?',(uid,pid))
    else:
        db.execute('INSERT OR REPLACE INTO cart VALUES(?,?,?)',(uid,pid,qty))


def checkout(db, uid):
    goods = rows(db, """SELECT product_id,qty,price FROM cart JOIN products ON product_id=id
                         WHERE user_id=?""", uid)
    if not goods:
        raise ValueError('Корзина пуста')
    order = db.execute('INSERT INTO orders(user_id) VALUES(?)',(uid,)).lastrowid
    for item in goods:
        pid, qty = item['product_id'], item['qty']
        if not db.execute('UPDATE products SET stock=stock-? WHERE id=? AND stock>=?',
                          (qty,pid,qty)).rowcount:
            raise ValueError('Остаток изменился. Проверьте корзину')
        db.execute('INSERT INTO items VALUES(?,?,?,?)',(order,pid,qty,item['price']))
    db.execute('DELETE FROM cart WHERE user_id=?',(uid,))
    return order


def save_product(db, data):
    name, sku = data['name'].strip(), data['sku'].strip().upper()
    if not 1 <= len(name) <= 50 or not 1 <= len(sku) <= 16:
        raise ValueError('Проверьте название и артикул')
    fields = (sku,name,number(data['category_id']),number(data['brand_id']),
              number(data['price']),number(data['stock'],0))
    if data.get('id'):
        if not db.execute("""UPDATE products SET sku=?,name=?,category_id=?,brand_id=?,price=?,stock=?
                          WHERE id=? AND archived=0""",fields+(number(data['id']),)).rowcount:
            raise ValueError('Товар не найден')
    else:
        db.execute('INSERT INTO products(sku,name,category_id,brand_id,price,stock) VALUES(?,?,?,?,?,?)',fields)


def advance(db, oid, status):
    old = db.execute('SELECT status FROM orders WHERE id=?',(oid,)).fetchone()
    if not old or status not in NEXT.get(old[0],[]):
        raise ValueError('Нельзя изменить статус этого заказа')
    db.execute('UPDATE orders SET status=? WHERE id=?',(status,oid))
    if status == 'Отменён':
        for pid, qty in db.execute('SELECT product_id,qty FROM items WHERE order_id=?',(oid,)):
            db.execute('UPDATE products SET stock=stock+? WHERE id=?',(qty,pid))


def add_reference(db, kind, name):
    if kind not in ('brands','categories'):
        raise ValueError('Неизвестный справочник')
    name = ' '.join(name.split())
    if not 1 <= len(name) <= 40:
        raise ValueError('Введите название длиной от 1 до 40 символов')
    if any(row[0].casefold()==name.casefold() for row in db.execute(f'SELECT name FROM {kind}')):
        raise ValueError('Такое название уже есть в списке')
    db.execute(f'INSERT INTO {kind}(name) VALUES(?)',(name,))


def archive(db, pid):
    # Старые позиции заказа продолжают ссылаться на товар.
    if not db.execute('UPDATE products SET archived=1 WHERE id=? AND archived=0',(pid,)).rowcount:
        raise ValueError('Товар уже удалён')
    db.execute('DELETE FROM cart WHERE product_id=?',(pid,))


def action(db, uid, path, data):
    role = account(db,uid)['role']
    if path=='cart':
        change_cart(db,uid,number(data['id']),number(data['delta'],-1))
    elif path=='buy':
        return f'Заказ №{checkout(db,uid)} оформлен'
    elif path=='save' and role=='Администратор':
        save_product(db,data)
        return 'Товар сохранён'
    elif path=='reference' and role=='Администратор':
        add_reference(db,data['kind'],data['name'])
        return 'Название добавлено'
    elif path=='archive' and role=='Администратор':
        archive(db,number(data['id']))
        return 'Товар удалён из каталога'
    elif path=='status':
        oid = number(data['id'])
        if role=='Покупатель':
            own = db.execute("SELECT 1 FROM orders WHERE id=? AND user_id=? AND status='Новый'",(oid,uid)).fetchone()
            if not own or data['status']!='Отменён':
                raise PermissionError
        advance(db,oid,data['status'])
        return 'Статус обновлён'
    else:
        raise PermissionError
