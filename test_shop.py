import unittest
from unittest.mock import patch
import db, shop

class ShopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(db,'FILE',':memory:'):
            cls.conn = db.connect()
        db.migrate(cls.conn)

    def setUp(self):
        self.c = self.conn
        self.c.execute('BEGIN')
        self.addCleanup(self.c.rollback)

    def test_migration(self):
        db.migrate(self.c)
        self.assertEqual(self.c.execute("SELECT count(*) FROM items").fetchone()[0],9)
        self.assertEqual(self.c.execute("PRAGMA foreign_key_check").fetchall(),[])

    def test_login(self):
        self.assertEqual(db.authenticate(self.c,'oleg','oleg123'),1)
        with self.assertRaises(ValueError):
            db.authenticate(self.c,'oleg','bad')

    def test_stock(self):
        for _ in range(12):
            shop.change_cart(self.c,1,1,1)
        with self.assertRaises(ValueError):
            shop.change_cart(self.c,1,1,1)
        self.assertEqual(shop.state(self.c,1)['cart'][0]['qty'],12)

    def test_rights(self):
        for uid in (1,3):
            with self.assertRaises(PermissionError):
                shop.action(self.c,uid,'save',{})
        with self.assertRaises(PermissionError):
            shop.action(self.c,1,'status',dict(id=104,status='Отменён'))

    def test_order_cancel(self):
        shop.change_cart(self.c,1,1,1)
        oid=shop.checkout(self.c,1)
        self.assertEqual(shop.state(self.c,1)['cart'],[])
        self.assertEqual(shop.state(self.c,1)['products'][0]['stock'],11)
        shop.advance(self.c,oid,'Отменён')
        with self.assertRaises(ValueError):
            shop.advance(self.c,oid,'Отменён')
        self.assertEqual(shop.state(self.c,1)['products'][0]['stock'],12)

    def test_rollback(self):
        for pid in (1,2):
            shop.change_cart(self.c,1,pid,1)
        self.c.execute('UPDATE products SET stock=0 WHERE id=2')
        self.c.execute('SAVEPOINT checkout')
        with self.assertRaises(ValueError):
            shop.checkout(self.c,1)
        self.c.execute('ROLLBACK TO checkout')
        s=shop.state(self.c,1)
        self.assertEqual((len(s['orders']),len(s['cart']),s['products'][0]['stock']),(2,2,12))

    def test_admin_references(self):
        for kind in ['brands','categories']:
            for uid in (1,3):
                with self.assertRaises(PermissionError):
                    shop.action(self.c,uid,'reference',dict(kind=kind,name='Новая марка'))
            shop.action(self.c,4,'reference',dict(kind=kind,name=' Новая   марка '))
            self.assertEqual(shop.state(self.c,4)[kind][-1]['name'],'Новая марка')
            for bad in [' ', 'НОВАЯ марка', 'x'*41]:
                with self.assertRaises(ValueError):
                    shop.add_reference(self.c,kind,bad)
        s=shop.state(self.c,4)
        product=dict(sku='T1',name='Test',price=900,stock=5,category_id=s['categories'][-1]['id'],
                     brand_id=s['brands'][-1]['id'])
        shop.action(self.c,4,'save',product)
        self.assertEqual(shop.state(self.c,4)['products'][-1]['brand_id'],product['brand_id'])
        shop.action(self.c,4,'save',dict(product,id=1,sku='SW01'))
        self.assertEqual(shop.state(self.c,4)['products'][0]['category_id'],product['category_id'])

    def test_customer_cancel(self):
        for bad in [dict(id=104,status='Отменён'),dict(id=103,status='Отменён'),dict(id=101,status='Отменён')]:
            with self.assertRaises(PermissionError):
                shop.action(self.c,1,'status',bad)
        shop.change_cart(self.c,1,1,1)
        oid=shop.checkout(self.c,1)
        with self.assertRaises(PermissionError):
            shop.action(self.c,1,'status',dict(id=oid,status='В сборке'))
        shop.action(self.c,1,'status',dict(id=oid,status='Отменён'))
        with self.assertRaises(PermissionError):
            shop.action(self.c,1,'status',dict(id=oid,status='Отменён'))
        self.assertEqual(shop.state(self.c,1)['products'][0]['stock'],12)

    def test_archive(self):
        old=shop.state(self.c,1)['orders']
        for uid in [1,4]:
            shop.action(self.c,uid,'cart',dict(id=1,delta=1))
            self.assertEqual(len(shop.state(self.c,uid)['cart']),1)
        with self.assertRaises(PermissionError):
            shop.action(self.c,3,'archive',dict(id=1))
        shop.action(self.c,4,'archive',dict(id=1))
        self.assertEqual(shop.state(self.c,1)['orders'],old)
        for uid in [1,4]:
            self.assertFalse(shop.state(self.c,uid)['cart'])
            with self.assertRaises(ValueError):
                shop.change_cart(self.c,uid,1,1)
        self.assertNotIn(1,[p['id'] for p in shop.state(self.c,4)['products']])

    def test_register_rejects_bad_input(self):
        for login,pw,repeat in [('ab','password','password'),('a b','password','password'),
                                 ('name','short','short'),('name','password','different'),
                                 ('ADMIN','password','password')]:
            with self.assertRaises(ValueError):
                db.register(self.c,login,pw,repeat)

    def test_registered_account_persists(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder, patch.object(db,'FILE',folder+'/test.db'):
            connection=db.connect()
            db.migrate(connection)
            uid=db.register(connection,'Покупатель_1','example123','example123')
            connection.commit()
            connection.close()
            again=db.connect()
            try:
                db.migrate(again)
                self.assertEqual(db.authenticate(again,'покупатель_1','example123'),uid)
                self.assertEqual(shop.account(again,uid)['role'],'Покупатель')
            finally:
                again.close()
