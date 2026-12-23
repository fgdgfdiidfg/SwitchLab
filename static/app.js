const refBox=document.querySelector('#reference')
const $ = s => document.querySelector(s)
const main=$('main'), modal=$('dialog')
const esc=v=>String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const money=n=>n.toLocaleString('ru-RU')+' ₽'
const logo='<div class="logo"><b>↵</b>SwitchLab</div>'
let data, page='catalog', query='', category='', sort='', timer
const find=(list,id)=>list.find(x=>x.id===id)
const options=(list,id)=>list.map(x=>`<option value="${x.id}" ${x.id==id?'selected':''}>${esc(x.name)}</option>`).join('')
function notify(message){
  clearTimeout(timer)
  $('#toast').textContent=message
  timer=setTimeout(()=>$('#toast').textContent='',3200)
}
async function api(path,body={}){
  try{
    const res=await fetch('/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
    const result=await res.json()
    if(res.status===401 || path==='logout'){
      refBox.close(); modal.close(); page='catalog'; query=category=sort=''
      return login()
    }
    if(!res.ok) throw Error(result.error)
    data=result
    if(path==='reference'){
      const key=body.kind==='brands'?'brand_id':'category_id'
      const list=data[body.kind]
      const created=list.find(v=>v.name===body.name)
      modal.querySelector('[name='+key+']').innerHTML=options(list,created.id)
      refBox.close()
      catalog()
      return
    }
    if(path==='save') query=category=''
    modal.close()
    if(path==='buy') page='orders'
    show()
    if(data.message) notify(data.message)
  }catch(e){
    const error=refBox.open?$('#reference .error'):modal.open?modal.querySelector('.error'):$('main .error')
    const text=e instanceof TypeError?'Нет связи с сервером':e.message
    if(error) error.textContent=text
    else notify(text)
  }
}

// Иллюстрации компонентов из геометрических фигур SVG.
function art(id,cat){
  const [bg,top,base]=[
    ['#ffe4d6','#ff946e','#b94929'],['#dfeaf5','#f7fbff','#7c98b1'],
    ['#d7efe4','#73d7ae','#287961'],['#e6e3f7','#a997f9','#5e4ab1'],
    ['#f7dedc','#f89083','#aa4050'],['#dedfe5','#525970','#22283a'],
    ['#e6ebd5','#b1cb7a','#607637'],['#ffedcb','#ffc35d','#bc7720']
  ][(id-1)%8]
  const key=(x,y,face,side,letter)=>`<g transform="translate(${x} ${y})">
   <rect width="70" height="73" y="9" rx="12" fill="#101522" opacity=".12"/>
   <rect width="70" height="74" rx="11" fill="${side}"/>
   <path d="M2 65L11 9H60L68 65Z" fill="${face}" opacity=".45"/>
   <rect x="6" width="58" height="59" rx="10" fill="${face}" stroke="#fff" stroke-opacity=".4"/>
   <text x="34" y="39" text-anchor="middle" font-family="Arial" font-size="25" fill="#161b2b">${letter}</text></g>`
  let shape=key(48,53,top,base,'A')+key(123,53,top,base,'S')+key(198,53,'#fff','#9ba1b0','D')
  if(cat===1) shape=`<rect x="98" y="58" width="124" height="105" rx="16" fill="${base}"/>
    <rect x="98" y="42" width="124" height="100" rx="14" fill="#fff" opacity=".84"/>
    <rect x="110" y="49" width="100" height="83" rx="13" fill="${top}"/>
    <circle cx="160" cy="90" r="35" fill="${base}"/>
    <path d="M134 63h18V45h16v18h18v17h-18v18h-16V80h-18Z" fill="#fff" stroke="${base}" stroke-width="3"/>`
  if(cat===3) shape=id===4?`<rect x="60" y="69" width="123" height="45" rx="17" fill="${top}" stroke="${base}" stroke-width="5"/>
    <path d="M182 80h70v-9m-70 32h70v9" fill="none" stroke="#43485a" stroke-width="6"/>`:key(125,52,top,base,'✚')
  return `<div class="art" style="background:${bg}"><svg viewBox="0 0 320 188"><g transform="rotate(-13 160 94)">${shape}</g></svg></div>`
}
function login(signup=false){
  $('header').innerHTML=`<div class="bar">${logo}<span>Магазин компонентов</span></div>`
  main.innerHTML=`<div class="login"><section class="hero"><p>SWITCHLAB / 01</p><h1>Собери клавиатуру<br>под себя.</h1>${art(1,2)}</section>
    <form><h1>${signup?'Регистрация':'Вход'}</h1>
    <p class="muted">${signup?'Создайте аккаунт покупателя':'Войдите, чтобы открыть каталог'}</p>
    <label for="user">Логин</label><input id="user" name="login" required autocomplete="username" maxlength="30">
    ${signup?'<small>3–30 символов, без пробелов</small>':''}
    <label for="pass">Пароль</label><input id="pass" name="password" type="password" required
      autocomplete="${signup?'new-password':'current-password'}">
    ${signup?`<small>От 8 до 128 символов</small>
      <label for="repeat">Повторите пароль</label><input id="repeat" name="confirm" type="password" required autocomplete="new-password">`:''}
    <p class="error" role="alert"></p><button class="dark" type="submit">${signup?'Создать аккаунт':'Войти'}</button>
    <button class="quiet" type="button" onclick="window.login(${!signup})">${signup?'Вернуться ко входу':'Регистрация'}</button>
    </form></div>`
  $('form').onsubmit=async e=>{
    e.preventDefault()
    const form=e.target, btn=form.querySelector('[type=submit]')
    const body=Object.fromEntries(new FormData(form))
    if(signup && body.password!==body.confirm){
      form.querySelector('.error').textContent='Пароли не совпадают'
      return
    }
    btn.disabled=true
    try{await api(signup?'register':'login',body)}
    finally{btn.disabled=false}
  }
}
function go(name){page=name;api('state')}
function show(){
  const {user,cart}=data
  const tabs={catalog:'Каталог',cart:'Корзина · '+cart.reduce((s,i)=>s+i.qty,0),orders:user.role==='Покупатель'?'Мои заказы':'Заказы'}
  $('header').innerHTML=`<div class="bar">${logo}<nav>${Object.entries(tabs).map(([k,v])=>`<button class="${k===page?'active':''}" onclick="go('${k}')">${v}</button>`).join('')}</nav>
    <div class="row"><div>${esc(user.login)}<small>${user.role}</small></div><button onclick="api('logout')">Выйти</button></div></div>`
  if(page==='catalog') catalog()
  if(page==='cart') basket()
  if(page==='orders') orders()
}
function catalog(){
  main.innerHTML=`<div class="row title"><h1>Каталог</h1>${data.user.role==='Администратор'?'<button class="dark" onclick="edit()">＋ Добавить товар</button>':''}</div>
    <div class="controls"><input placeholder="Поиск по названию, бренду или артикулу" value="${esc(query)}" oninput="query=this.value;cards()">
    <select onchange="category=this.value;cards()"><option value="">Все категории</option>${options(data.categories,category)}</select>
    <select id="sort" onchange="sort=this.value;cards()"><option value="">По умолчанию</option><option value="asc">Сначала дешевле</option><option value="desc">Сначала дороже</option></select>
    <button onclick="query=category=sort='';catalog()">Сбросить</button></div><div class="grid"></div>`
  $('#sort').value=sort
  cards()
}
function cards(){
  const brand=p=>find(data.brands,p.brand_id).name
  const list=data.products.filter(p=>(!category||p.category_id==category)&&
    (p.name+' '+brand(p)+' '+p.sku).toLowerCase().includes(query.trim().toLowerCase()))
  if(sort) list.sort((a,b)=>(a.price-b.price)*(sort==='asc'?1:-1))
  $('.grid').innerHTML=list.map(p=>`<article class="card">${art(p.id,p.category_id)}<span class="tag">${esc(p.sku)}</span>
    <div class="info"><small>${esc(brand(p))} · ${esc(find(data.categories,p.category_id).name)}</small>
    <h2>${esc(p.name)}</h2><div class="stock">На складе · ${p.stock} шт.</div>
    <div class="row"><span class="price">${money(p.price)}</span>
      <button class="dark" ${p.stock?'':'disabled'} onclick="add(${p.id},1)">В корзину</button></div>
    ${data.user.role==='Администратор'?`<div class="tools"><button onclick="edit(${p.id})">Изменить</button>
      <button class="danger" onclick="removeProduct(${p.id})">Удалить</button></div>`:''}</div></article>`).join('')||'Ничего не найдено'
}
const add=(id,delta)=>api('cart',{id,delta})
function removeProduct(id){
  const p=find(data.products,id)
  if(confirm('Удалить «'+p.name+'» из каталога и всех корзин? История заказов сохранится. Артикул останется занят.'))
    api('archive',{id})
}
function newReference(kind){
  const brand=kind==='brands'
  refBox.innerHTML=`<form><h2>${brand?'Новый бренд':'Новая категория'}</h2>
    <label for="refName">Название</label><input id="refName" maxlength="40" required autofocus>
    <p class="error"></p><div class="step"><button type="button" onclick="refBox.close()">Отмена</button>
    <button class="dark">Добавить</button></div></form>`
  refBox.querySelector('form').onsubmit=async e=>{
    e.preventDefault()
    const btn=e.target.querySelector('.dark')
    btn.disabled=true
    await api('reference',{kind,name:$('#refName').value.trim().replace(/\s+/g,' ')})
    btn.disabled=false
  }
  refBox.showModal()
}
function edit(id){
  const p=find(data.products,id)||{}
  modal.innerHTML=`<form><div class="row"><h2>${id?'Изменить товар':'Новый товар'}</h2><button type="button" style="width:auto;margin:0" onclick="modal.close()">×</button></div>
    <label>Название</label><input required name="name" maxlength="50" value="${esc(p.name||'')}">
    <label>Артикул</label><input required name="sku" maxlength="16" value="${esc(p.sku||'')}">
    <label>Бренд</label><div class="step"><select name="brand_id">${options(data.brands,p.brand_id)}</select><button class="plus" type="button" aria-label="Добавить бренд" title="Добавить бренд" onclick="newReference('brands')">＋</button></div>
    <label>Категория</label><div class="step"><select name="category_id">${options(data.categories,p.category_id)}</select><button class="plus" type="button" aria-label="Добавить категорию" title="Добавить категорию" onclick="newReference('categories')">＋</button></div>
    <div class="row"><div><label>Цена, ₽</label><input type="number" required name="price" value="${p.price??''}"></div>
    <div><label>Остаток</label><input type="number" required name="stock" value="${p.stock??''}"></div></div>
    <p class="error"></p><button class="dark">Сохранить</button></form>`
  modal.showModal()
  $('dialog form').onsubmit=e=>{
    e.preventDefault()
    const item=Object.fromEntries(new FormData(e.target))
    for(const k of ['price','stock','category_id','brand_id']) item[k]=Number(item[k])
    api('save',{id,...item})
  }
}
function basket(){
  let total=0
  const items=data.cart.map(i=>{
    const p=find(data.products,i.product_id)
    total+=i.qty*p.price
    return `<div class="row panel"><div style="width:120px">${art(p.id,p.category_id)}</div>
      <div><h2>${esc(p.name)}</h2>${money(p.price)} за шт.</div>
      <div class="step"><button onclick="add(${p.id},-1)">−</button>${i.qty}<button onclick="add(${p.id},1)">+</button></div>
      <b class="price">${money(i.qty*p.price)}</b></div>`
  }).join('')
  main.innerHTML=`<h1 class="title">Корзина</h1>${items||'<p>Корзина пуста</p>'}
    <div class="panel row"><button onclick="go('catalog')">К каталогу</button><b class="price">Итого · ${money(total)}</b>
    <button class="primary" ${total?'':'disabled'} onclick="if(confirm('Подтвердить заказ на ${money(total)}?'))api('buy')">Оформить заказ</button></div>`
}
function update(id,status){
  if(confirm('Перевести заказ №'+id+' в статус «'+status+'»?'))api('status',{id,status})
}
function orders(){
  main.innerHTML='<h1 class="title">Заказы</h1>'+(data.orders.length?'':'<p>У вас пока нет заказов.</p>')+data.orders.map(o=>`<section class="panel">
    <div class="row line"><h2>№ ${o.id} · ${esc(o.login)}</h2><span class="muted">${o.created.slice(0,10)}</span><span class="badge" data-state="${o.status}">${o.status}</span></div>
    ${o.items.map(i=>`<p class="row">${esc(i.name)} × ${i.qty}<span>${money(i.price*i.qty)}</span></p>`).join('')}
    <div class="row"><b class="price">Итого · ${money(o.items.reduce((n,i)=>n+i.qty*i.price,0))}</b><div class="step">
    ${(data.user.role==='Покупатель'?(o.status==='Новый'?['Отменён']:[]):(data.steps[o.status]||[])).map(s=>`<button onclick="update(${o.id},'${s}')">${s==='Отменён'?'Отменить':s==='Выдан'?'Выдать':'Взять в сборку'}</button>`).join('')}</div></div></section>`).join('')
}
api('state')
