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
            shop.action(self.c,1,'status',{})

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
