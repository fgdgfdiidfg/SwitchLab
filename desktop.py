"""Дополнительный клиент для демонстрации HTTP API. Сначала запустите app.py."""
import json, sys
from urllib.request import build_opener, HTTPCookieProcessor, Request, ProxyHandler
from urllib.error import HTTPError, URLError
from PyQt5.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QInputDialog, QComboBox, QLineEdit, QTableWidget, QTableWidgetItem, QMessageBox,
    QHeaderView, QAbstractItemView)
from PyQt5.QtCore import Qt

STYLE = """
QWidget {font:16px 'DejaVu Sans';color:#1b273e;background:#f3f6fa}
QPushButton,QLineEdit,QComboBox {padding:11px;background:white;border:1px solid #cad4e0;border-radius:7px}
QPushButton {font-weight:bold;color:#184080} QPushButton:hover {background:#e6eeff}
#title {font:bold 27px 'DejaVu Sans';padding:8px 0}
#brand {font:bold 23px 'DejaVu Sans';background:#182943;color:white;padding:17px}
#primary {background:#2451cc;color:white;border:none}
#notice {background:#dbf4eb;color:#13604c;padding:12px}
#error {background:#ffe3db;color:#a32a0d;padding:12px}
QTableWidget {background:white;alternate-background-color:#f7faff;border:1px solid #dce3ef;selection-background-color:#dce8ff;selection-color:#122c60}
QHeaderView::section {padding:12px;background:#e4ebf5;color:#344e72;border:none;font-weight:bold}
"""
def button(text,func,primary=False):
    b=QPushButton(text)
    b.clicked.connect(lambda:func())
    if primary: b.setObjectName('primary')
    return b


class Window(QWidget):
    def __init__(self, url='http://127.0.0.1:8080/'):
        super().__init__()
        self.url=url
        self.client=build_opener(ProxyHandler({}),HTTPCookieProcessor())
        self.setWindowTitle('SwitchLab')
        self.resize(1180,710)
        self.setStyleSheet(STYLE)
        self.layout_=QVBoxLayout(self)
        self.layout_.setContentsMargins(26,22,26,22)
        self.layout_.setSpacing(14)
        self.page='Вход'
        self.render()

    def request(self,path,body=None,page=None):
        req=Request(self.url+path,json.dumps(body or {}).encode(),{'Content-Type':'application/json'})
        try:
            with self.client.open(req,timeout=5) as response:
                self.data=json.load(response)
            if path=='reference':
                return True
            if page: self.page=page
            self.render()
        except HTTPError as e:
            self.notice.setText(json.load(e).get('error','Войдите повторно'))
            self.notice.setStyleSheet('background:#ffe3db;color:#a32a0d;padding:12px')
        except URLError:
            self.notice.setText('Нет связи. Запустите app.py')

    def row(self,*controls):
        holder=QWidget()
        layout=QHBoxLayout(holder)
        layout.setContentsMargins(0,0,0,0)
        for w in controls: layout.addWidget(w)
        self.layout_.addWidget(holder)

    def auth_page(self,page):
        self.page=page
        self.render()

    def render(self):
        while self.layout_.count():
            old=self.layout_.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        welcome=self.page in ('Вход','Регистрация')
        role='' if welcome else self.data['user']['role']
        self.layout_.addWidget(QLabel('SwitchLab     /     Компоненты клавиатур' if welcome else
            'SwitchLab     /     '+role+'     ·     '+self.data['user']['login'],objectName='brand'))
        self.notice=QLabel('Введите логин и пароль' if welcome else
            self.data.get('message') or 'Сервер подключён     •     '+self.url+'     •     SQLite',objectName='notice')
        self.layout_.addWidget(self.notice)
        if welcome:
            signup=self.page=='Регистрация'
            self.layout_.addWidget(QLabel('Регистрация покупателя' if signup else 'Вход в магазин',objectName='title'))
            self.login=QLineEdit(placeholderText='Логин')
            self.pwd=QLineEdit(placeholderText='Пароль')
            self.pwd.setEchoMode(QLineEdit.Password)
            if signup:
                self.notice.setText('Логин от 3 до 30 символов без пробелов. Пароль от 8 до 128 символов.')
                self.repeat=QLineEdit(placeholderText='Повторите пароль')
                self.repeat.setEchoMode(QLineEdit.Password)
                self.row(self.login,self.pwd,self.repeat)
                self.row(button('Вернуться ко входу',lambda:self.auth_page('Вход')),
                         button('Создать аккаунт',lambda:self.request('register',
                            dict(login=self.login.text(),password=self.pwd.text(),confirm=self.repeat.text()),'Каталог'),True))
            else:
                self.row(self.login,self.pwd,button('Войти',lambda:self.request('login',
                    dict(login=self.login.text(),password=self.pwd.text()),'Каталог'),True),
                    button('Регистрация',lambda:self.auth_page('Регистрация')))
            self.layout_.addWidget(QWidget(),1)
            return
        self.row(*[button(t,lambda t=t:self.request('state',page=t),t==self.page)
                   for t in ['Каталог','Корзина','Заказы']],button('Выйти',lambda:self.request('logout',page='Вход')))
        self.table=QTableWidget()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        self.table.setShowGrid(False)
        self.table.verticalHeader().setDefaultSectionSize(43)
        if self.page=='Каталог':
            self.search=QLineEdit(placeholderText='Поиск по названию, бренду или артикулу')
            self.cat=QComboBox()
            self.cat.addItem('Все категории')
            for c in self.data['categories']: self.cat.addItem(c['name'],c['id'])
            self.sort=QComboBox()
            self.sort.addItems(['По умолчанию','Сначала дешевле','Сначала дороже'])
            self.row(self.search,self.cat,self.sort)
            self.search.textChanged.connect(self.catalog)
            self.cat.currentIndexChanged.connect(self.catalog)
            self.sort.currentIndexChanged.connect(self.catalog)
            self.catalog()
        elif self.page=='Корзина':
            products={p['id']:p for p in self.data['products']}
            rows=[]
            for i in self.data['cart']:
                p=products[i['product_id']]
                rows.append([p['name'],p['price'],i['qty'],p['price']*i['qty']])
            self.grid(['Название','Цена, ₽','Количество','Сумма, ₽'],rows,0)
            self.row(QLabel(f"Итого   {sum(r[3] for r in rows)} ₽",objectName='title'),
                     button('Оформить заказ',lambda:self.confirm('buy',{},'Оформить заказ?'),True))
        else:
            rows=[]
            for o in self.data['orders']:
                goods=', '.join(f"{i['name']} × {i['qty']}" for i in o['items'])
                rows.append([o['id'],o['login'],goods,sum(i['price']*i['qty'] for i in o['items']),o['status']])
            self.grid(['№','Клиент','Состав заказа','Итого, ₽','Статус'],rows,2)
            if role!='Покупатель':
                self.row(*[button(s,lambda s=s:self.status(s)) for s in ['В сборке','Выдан','Отменён']])
            else:
                self.cancel=button('Отменить заказ',lambda:self.status('Отменён'))
                self.layout_.addWidget(self.cancel)
                self.table.itemSelectionChanged.connect(self.cancel_access)
                self.cancel_access()
        self.layout_.addWidget(self.table,1)
        if self.page=='Каталог':
            self.row(button('Добавить выделенный товар в корзину',lambda:self.request('cart',
                dict(id=self.visible[self.table.currentRow()]['id'],delta=1)) if self.visible else None,True))
            if role=='Администратор':
                self.fields=[QLineEdit(placeholderText=k) for k in ['Артикул','Название','Цена','Остаток']]
                self.row(*self.fields,button('Загрузить строку',self.load),button('Сохранить',self.save,True))
                self.edited={}
                self.refs={}
                controls=[]
                for kind,label in [('brands','Бренд'),('categories','Категория')]:
                    box=QComboBox()
                    self.refs[kind]=box
                    for r in self.data[kind]: box.addItem(r['name'],r['id'])
                    controls.extend([QLabel(label),box,button('＋',lambda k=kind:self.add_ref(k))])
                self.row(*controls,button('Удалить товар',self.remove_item))

    def cancel_access(self):
        idx=self.table.currentRow()
        self.cancel.setEnabled(idx>=0 and self.data['orders'][idx]['status']=='Новый')

    def add_ref(self,kind):
        title='Новый бренд' if kind=='brands' else 'Новая категория'
        name,ok=QInputDialog.getText(self,title,'Название')
        if not ok: return
        name=' '.join(name.split())
        if self.request('reference',dict(kind=kind,name=name)):
            box=self.refs[kind]
            box.clear()
            for r in self.data[kind]:box.addItem(r['name'],r['id'])
            box.setCurrentText(name)
            if kind=='categories':self.cat.addItem(name,box.currentData())
            self.notice.setText('Добавлено: '+name)

    def remove_item(self):
        if self.table.currentRow()<0:return
        p=self.visible[self.table.currentRow()]
        if QMessageBox.question(self,'Удаление',f"Удалить {p['name']} из каталога и корзин? Артикул останется занят.")==QMessageBox.Yes:
            self.request('archive',dict(id=p['id']))

    def grid(self,columns,rows,wide):
        self.table.setColumnCount(len(columns))
        self.table.setHorizontalHeaderLabels(columns)
        self.table.setRowCount(len(rows))
        for i,row in enumerate(rows):
            for j,v in enumerate(row):
                item=QTableWidgetItem(str(v))
                item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(i,j,item)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(wide,QHeaderView.Stretch)
        if rows:self.table.selectRow(0)

    def catalog(self):
        brands={b['id']:b['name'] for b in self.data['brands']}
        cats={c['id']:c['name'] for c in self.data['categories']}
        self.visible=[p for p in self.data['products'] if self.cat.currentData() in (None,p['category_id'])
            and self.search.text().lower() in (p['sku']+' '+p['name']+' '+brands[p['brand_id']]).lower()]
        if self.sort.currentIndex():
            self.visible.sort(key=lambda p:p['price'],reverse=self.sort.currentIndex()==2)
        self.grid(['Артикул','Название','Бренд','Категория','Цена, ₽','Остаток'],
            [[p['sku'],p['name'],brands[p['brand_id']],cats[p['category_id']],p['price'],p['stock']] for p in self.visible],1)

    def load(self):
        if not self.visible:return
        self.edited=self.visible[self.table.currentRow()].copy()
        for key,col in [('brands','brand_id'),('categories','category_id')]:
            box=self.refs[key]
            box.setCurrentIndex(box.findData(self.edited[col]))
        for w,k in zip(self.fields,['sku','name','price','stock']):w.setText(str(self.edited[k]))

    def save(self):
        sku,name,price,stock=[w.text() for w in self.fields]
        try:
            p=dict(self.edited,category_id=self.refs['categories'].currentData(),brand_id=self.refs['brands'].currentData())
            self.request('save',dict(p,sku=sku,name=name,price=int(price),stock=int(stock)))
        except ValueError:self.notice.setText('Цена и остаток должны быть целыми числами')

    def status(self,s):
        if self.table.currentRow()<0:return
        order=self.data['orders'][self.table.currentRow()]
        self.confirm('status',dict(id=order['id'],status=s),f"Заказ №{order['id']} → {s}?")

    def confirm(self,path,body,msg):
        if QMessageBox.question(self,'Подтверждение',msg)==QMessageBox.Yes:
            self.request(path,body,'Заказы')


if __name__=='__main__':
    app=QApplication(sys.argv)
    win=Window()
    win.show()
    app.exec()
