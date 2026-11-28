import os,secrets
from flask import Response, Flask,request,session,redirect,render_template_string,abort,send_from_directory
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text
from werkzeug.security import generate_password_hash,check_password_hash
app=Flask(__name__)
app.config.update(SECRET_KEY=os.environ['SECRET_KEY'],SQLALCHEMY_DATABASE_URI=os.environ['DATABASE_URL'].replace('postgres://','postgresql://',1),SESSION_COOKIE_SECURE=True,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax')
db=SQLAlchemy(app)
class User(db.Model):
 id=db.Column(db.Integer,primary_key=True)
 phone=db.Column(db.String(80),unique=True,nullable=False)
 password=db.Column(db.String(255),nullable=False)
 role=db.Column(db.String(20),nullable=False)
 approved=db.Column(db.Boolean,default=False)
class Product(db.Model):
 id=db.Column(db.Integer,primary_key=True)
 owner=db.Column(db.Integer,db.ForeignKey('user.id'),nullable=False)
 name=db.Column(db.String(150),nullable=False)
 category=db.Column(db.String(40),nullable=False)
 price=db.Column(db.Integer,nullable=False)
class Order(db.Model):
 id=db.Column(db.Integer,primary_key=True)
 customer=db.Column(db.Integer,db.ForeignKey('user.id'),nullable=False)
 product=db.Column(db.Integer,db.ForeignKey('product.id'),nullable=False)
 owner=db.Column(db.Integer,db.ForeignKey('user.id'),nullable=False)
 driver=db.Column(db.Integer,db.ForeignKey('user.id'))
 total=db.Column(db.Integer,nullable=False)
 status=db.Column(db.String(30),default='جديد')
 address=db.Column(db.String(250),nullable=False)
class StoreProfile(db.Model):
 owner=db.Column(db.Integer,db.ForeignKey('user.id'),primary_key=True)
 name=db.Column(db.String(150),nullable=False)
 category=db.Column(db.String(40),nullable=False)
 lat=db.Column(db.Float,nullable=False)
 lon=db.Column(db.Float,nullable=False)
 address=db.Column(db.String(250),nullable=False)
class ProductExtra(db.Model):
 product_id=db.Column(db.Integer,db.ForeignKey('product.id'),primary_key=True)
 image=db.Column(db.String(500),default='')
 description=db.Column(db.String(500),default='')
 active=db.Column(db.Boolean,default=True)
class DriverLocation(db.Model):
 driver_id=db.Column(db.Integer,db.ForeignKey('user.id'),primary_key=True)
 lat=db.Column(db.Float,nullable=False)
 lon=db.Column(db.Float,nullable=False)
 updated=db.Column(db.DateTime,server_default=db.func.now(),onupdate=db.func.now())
class Audit(db.Model):
 id=db.Column(db.Integer,primary_key=True)
 actor=db.Column(db.Integer)
 action=db.Column(db.String(80))
 created=db.Column(db.DateTime,server_default=db.func.now())
with app.app_context():
 db.create_all()
 phone=os.getenv('ADMIN_PHONE','').strip()
 password=os.getenv('ADMIN_PASSWORD','')
 if phone and password:
  owner=User.query.filter_by(phone=phone).first()
  if owner is None:
   db.session.add(User(phone=phone,password=generate_password_hash(password),role='admin',approved=True))
  elif owner.role=='admin':
   if not check_password_hash(owner.password,password):
    owner.password=generate_password_hash(password)
   owner.approved=True
  else:
   app.logger.error('Configured admin identifier conflicts with a non-admin account')
  db.session.commit()
 else:
  app.logger.warning('Admin configuration missing')
def save_profile(u,f):
 try:lat=float(f['lat']);lon=float(f['lon'])
 except (ValueError,KeyError):abort(400,description='حدد موقع النشاط باستخدام GPS أو أدخل خط العرض وخط الطول.')
 name=f.get('store_name','').strip();address=f.get('store_address','').strip();cat=f.get('store_category')
 if not -90<=lat<=90 or not -180<=lon<=180 or not 1<=len(name)<=150 or not 3<=len(address)<=250 or cat not in CATS:abort(400,description='أكمل اسم النشاط والعنوان ونوع النشاط والإحداثيات الصحيحة.')
 db.session.merge(StoreProfile(owner=u.id,name=name,category=cat,lat=lat,lon=lon,address=address))
CATS=['مطاعم','صيدليات','بقالات','ورد وهدايا','متاجر']
@app.errorhandler(400)
def bad_request(e):
 db.session.rollback()
 return render_template_string('<html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><body style="font:20px Arial;padding:30px;background:#fff7ed"><h2 style="color:#c2410c">يرجى مراجعة البيانات</h2><p>{{message}}</p><button onclick="history.back()">العودة للنموذج</button> <a href="/">الصفحة الرئيسية</a></body></html>',message=e.description if e.description and not e.description.startswith('The browser') else 'تأكد من إكمال جميع الحقول المطلوبة وصحة البيانات ثم حاول مرة أخرى.'),400
@app.get('/manifest.webmanifest')
def manifest():
 return {'id':'/','name':'فاست دليفري','short_name':'فاست','start_url':'/','scope':'/','display':'standalone','background_color':'#fff7ed','theme_color':'#f97316','lang':'ar','dir':'rtl','icons':[{'src':'/logo.png','sizes':'any','type':'image/png','purpose':'any'}]}
@app.get('/logo.png')
def logo():
 return send_from_directory(app.root_path,'logo.png.png',mimetype='image/png',max_age=3600)
@app.get('/app-icon.svg')
def app_icon():
 return Response('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><rect width="512" height="512" rx="100" fill="#f97316"/><g fill="none" stroke="white" stroke-width="22" stroke-linecap="round" stroke-linejoin="round"><circle cx="125" cy="350" r="52"/><circle cx="386" cy="350" r="52"/><path d="M125 350l70-120 70 120H125m140 0h121l-65-165h-45M175 230h65M100 160h120v70H100z"/></g></svg>',mimetype='image/svg+xml')
@app.get('/sw.js')
def service_worker():
 return Response("self.addEventListener('install',()=>self.skipWaiting());self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()));self.addEventListener('fetch',e=>{if(e.request.method==='GET'&&e.request.mode==='navigate')e.respondWith(fetch(e.request).catch(()=>new Response('<html lang=ar dir=rtl><meta charset=utf-8>لا يوجد اتصال بالإنترنت. أعد المحاولة عند الاتصال.</html>',{headers:{'Content-Type':'text/html; charset=utf-8'}})))})",mimetype='application/javascript',headers={'Cache-Control':'no-cache'})
@app.get('/health')
def health():
 db.session.execute(text('SELECT 1'))
 return {'status':'ok'}
@app.route('/',methods=['GET','POST'])
def home():
 if 'csrf' not in session:session['csrf']=secrets.token_urlsafe(32)
 u=db.session.get(User,session['uid']) if 'uid' in session else None
 role=u.role if u and u.approved else ''
 if request.method=='POST':
  f=request.form;a=f.get('action')
  if not secrets.compare_digest(f.get('csrf',''),session['csrf']):abort(403)
  if a=='login' and not u:
   x=User.query.filter_by(phone=f.get('phone','').strip()).first()
   if not x or not check_password_hash(x.password,f.get('password','')):return 'بيانات الدخول غير صحيحة',401
   session.clear();session['uid']=x.id
  elif a=='profile' and u and u.role=='store':
   save_profile(u,f)
  elif a=='register' and not u:
   r=f.get('role');p=f.get('phone','').strip();pw=f.get('password','')
   if r not in ['customer','store','driver'] or not 7<=len(p)<=80 or not 8<=len(pw)<=128:abort(400,description='أدخل رقم هاتف من 7 أحرف على الأقل وكلمة مرور من 8 أحرف على الأقل.')
   if User.query.filter_by(phone=p).first():return 'رقم مسجل سابقاً',409
   x=User(phone=p,password=generate_password_hash(pw),role=r,approved=r=='customer')
   db.session.add(x);db.session.flush()
   if r=='store':save_profile(x,f)
   session['uid']=x.id
  elif a=='approve' and role=='admin':
   x=db.session.get(User,int(f['id']))
   if not x:abort(404)
   x.approved=True
  elif a=='toggle' and role=='admin':
   x=db.session.get(User,int(f['id']))
   if not x or x.role=='admin':abort(403)
   x.approved=not x.approved
  elif a=='location' and role=='driver':
   lat=float(f['lat']);lon=float(f['lon'])
   if not -90<=lat<=90 or not -180<=lon<=180:abort(400)
   loc=db.session.get(DriverLocation,u.id)
   if not loc:loc=DriverLocation(driver_id=u.id,lat=lat,lon=lon);db.session.add(loc)
   else:loc.lat=lat;loc.lon=lon
  elif a=='extra' and role in ['admin','store']:
   p=db.session.get(Product,int(f['id']))
   if not p or (role=='store' and p.owner!=u.id):abort(403)
   image=f.get('image','').strip()
   if not image.startswith('https://'):abort(400)
   extra=db.session.get(ProductExtra,p.id)
   if not extra:extra=ProductExtra(product_id=p.id);db.session.add(extra)
   extra.image=image[:500];extra.description=f.get('description','')[:500];extra.active=f.get('active')=='yes'
  elif a=='password' and role and role!='admin':
   pw=f.get('new_password','')
   if not check_password_hash(u.password,f.get('old_password','')) or not 12<=len(pw)<=128:abort(400)
   u.password=generate_password_hash(pw)
  elif a=='edit_product' and role in ['admin','store']:
   p=db.session.get(Product,int(f['id']))
   if not p or (role=='store' and p.owner!=u.id):abort(403)
   name=f['name'].strip();price=int(f['price'])
   if not 0<len(name)<=150 or not 0<price<=1000000000 or f['category'] not in CATS:abort(400)
   p.name=name;p.price=price;p.category=f['category']
  elif a=='product' and role in ['store','admin']:
   price=int(f['price']);name=f['name'].strip()
   if not 0<price<=1000000000 or not 0<len(name)<=150 or f['category'] not in CATS:abort(400)
   owner=u.id if role=='store' else int(f['owner'])
   x=db.session.get(User,owner)
   if not x or x.role!='store' or not x.approved:abort(400)
   image=f.get('image','').strip()
   profile=db.session.get(StoreProfile,owner)
   if not profile or not image.startswith('https://') or len(image)>500:abort(400,description='احفظ موقع النشاط أولاً وأدخل رابط صورة صالح يبدأ بـ HTTPS.')
   p=Product(owner=owner,name=name,category=profile.category,price=price)
   db.session.add(p);db.session.flush()
   db.session.add(ProductExtra(product_id=p.id,image=image,active=True))
  elif a=='order' and role=='customer':
   p=db.session.get(Product,int(f['id']));address=f.get('address','').strip()
   pickup=f.get('method')=='pickup'
   profile=db.session.get(StoreProfile,p.owner) if p else None
   if pickup and profile:address=profile.address
   if not profile or not p or not db.session.get(ProductExtra,p.id) or not db.session.get(ProductExtra,p.id).image:abort(400)
   if not p or (db.session.get(ProductExtra,p.id) and not db.session.get(ProductExtra,p.id).active) or not db.session.get(User,p.owner).approved or not 3<=len(address)<=250:abort(400)
   db.session.add(Order(customer=u.id,product=p.id,owner=p.owner,total=p.price,address=address,status='استلام جديد' if pickup else 'جديد'))
  elif a=='advance' and role in ['store','driver']:
   q=Order.query.filter_by(id=int(f['id']))
   if role=='store':
    n=q.filter_by(owner=u.id,status='جديد').update({'status':'جاهز'})
    if not n:n=q.filter_by(owner=u.id,status='استلام جديد').update({'status':'استلام جاهز'})
    if not n:n=q.filter_by(owner=u.id,status='استلام جاهز').update({'status':'تم التسليم'})
   else:
    n=q.filter_by(status='جاهز',driver=None).update({'status':'في الطريق','driver':u.id})
    if not n:n=q.filter_by(driver=u.id,status='في الطريق').update({'status':'تم التسليم'})
   if not n:abort(403)
  else:abort(403)
  if u:db.session.add(Audit(actor=u.id,action=a))
  db.session.commit();return redirect('/')
 orders=[];users=[];products=[]
 if role=='admin':users=User.query.all();orders=Order.query.all();products=Product.query.all()
 elif role=='customer' or not u:
  products=Product.query.join(User,Product.owner==User.id).filter(User.approved==True).all()
  if u:orders=Order.query.filter_by(customer=u.id).all()
 elif role=='store':orders=Order.query.filter_by(owner=u.id).all();products=Product.query.filter_by(owner=u.id).all()
 elif role=='driver':orders=Order.query.filter((Order.driver==u.id)|((Order.status=='جاهز')&(Order.driver==None))).all()
 extras={x.product_id:x for x in ProductExtra.query.filter(ProductExtra.product_id.in_([p.id for p in products])).all()}
 profiles={x.owner:x for x in StoreProfile.query.all()}
 if role=='customer' or not u:
  products=[p for p in products if (p.owner in profiles and p.id in extras and extras[p.id].active and extras[p.id].image) and (not request.args.get('store') or str(p.owner)==request.args.get('store')) and request.args.get('q','').lower() in p.name.lower() and (not request.args.get('cat') or p.category==request.args.get('cat'))]
 locations={x.driver_id:x for x in DriverLocation.query.filter(DriverLocation.driver_id.in_([o.driver for o in orders if o.driver and o.status=='في الطريق'])).all()}
 audit=Audit.query.order_by(Audit.id.desc()).limit(50).all() if role=='admin' else []
 return render_template_string(HTML,profiles=profiles,extras=extras,locations=locations,audit=audit,u=u,role=role,users=users,orders=orders,products=products,cats=CATS,csrf=session['csrf'])
@app.get('/logout')
def logout():
 session.clear();return redirect('/')
HTML='''<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>فاست دليفري</title><link rel="manifest" href="/manifest.webmanifest"><meta name="theme-color" content="#f97316"><link rel="icon" type="image/png" href="/logo.png"><link rel="apple-touch-icon" href="/logo.png"><style>body{font:18px Arial;background:#fff7ed;margin:0;color:#292524}header{background:#f97316;color:white;padding:24px}main{max-width:1200px;margin:auto;padding:18px}section{background:white;border-radius:18px;padding:20px;margin:12px 0;box-shadow:0 3px 12px #0001}input,select,button{font:inherit;padding:12px;border:1px solid #ddd;border-radius:10px;margin:5px;max-width:90%}button{background:#ea580c;color:white;border:0}a{color:#c2410c} .stats,.catalog{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:14px}.stats section{border-right:5px solid #f97316}.stats strong{display:block;font-size:30px;margin-top:10px}.nav{display:flex;gap:12px;flex-wrap:wrap;padding:15px;background:white;border-radius:14px}.nav a{text-decoration:none;font-weight:bold}button{cursor:pointer}h2{color:#9a3412}section{overflow-wrap:anywhere}input,select{box-sizing:border-box}details{margin-top:12px}summary{cursor:pointer;color:#c2410c}body{font-family:Tahoma,Arial,sans-serif;font-size:15px;background:#f5f6f8;color:#20242c}header{background:#fff;color:#20242c;padding:14px 24px;border-bottom:3px solid #f97316;display:flex;align-items:center;gap:16px;box-shadow:0 3px 16px #00000008}header img{width:72px!important;height:72px!important;object-fit:contain;border-radius:12px!important}header h1{font-size:23px;margin:0 0 6px;font-weight:800}header .subtitle{font-size:12px;color:#64748b}main{max-width:1280px;padding:24px;margin:auto}section{border:1px solid #e7e9ee;border-radius:14px;box-shadow:0 3px 10px #18223006;padding:18px;margin:8px 0}h2{font-size:20px;color:#20242c;margin:24px 0 14px}button{background:#f97316;font-weight:bold;border-radius:9px;padding:11px 18px}button:hover{background:#ea580c}input,select{background:#f8fafc;border:1px solid #dce1e8;border-radius:9px}input:focus,select:focus{outline:2px solid #fdba74}.stats{grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}.stats section{border-right:0;border-top:3px solid #f97316;min-height:82px;color:#64748b;font-size:13px}.stats strong{color:#20242c;font-size:28px}.nav{background:#20242c;padding:8px;gap:8px}.nav a{color:white;padding:12px 18px;border-radius:8px}.nav a:hover{background:#f97316}a[href="/logout"],a[href="/logout"]:visited{display:inline-block;background:#fff;color:#b45309;padding:9px 15px;border:1px solid #fed7aa;border-radius:8px;text-decoration:none}details{background:#fff;border-radius:12px;padding:12px}summary{font-weight:bold}#installApp{font-size:13px} @media(max-width:700px){main{padding:12px}header{padding:10px 14px;gap:10px}header img{width:56px!important;height:56px!important}header h1{font-size:19px}.stats{grid-template-columns:repeat(2,minmax(0,1fr))}.nav a{padding:10px}.catalog{grid-template-columns:repeat(auto-fit,minmax(145px,1fr))}}body{background:#f1f3f7;font-family:Tahoma,Arial,sans-serif}header{position:sticky;top:0;z-index:10;background:#171b24;color:white;border-bottom:0;padding:12px 5%;box-shadow:0 8px 24px #171b2422}header img{width:54px!important;height:54px!important}header .subtitle{color:#cbd5e1}main{max-width:1180px;padding:22px}.welcome{background:linear-gradient(115deg,#171b24,#343b49);color:white;border-radius:22px;padding:28px;margin:16px 0;position:relative;overflow:hidden}.welcome h2{color:white;margin:8px 0;font-size:27px}.welcome p{color:#d1d5db;margin:8px 0}.eyebrow{color:#ffad70;font-size:12px;font-weight:bold}.stats section{background:white;border:0;border-radius:18px;padding:20px;box-shadow:0 5px 20px #17203309}.stats section:before{content:"";display:block;width:12px;height:12px;background:#f97316;border-radius:4px;margin-bottom:12px}.stats strong{font-size:32px}.nav{background:white;border:1px solid #e4e7ec;padding:8px;border-radius:14px;position:sticky;top:80px;z-index:5}.nav a{color:#343b49;background:#f5f6f8;flex:1;text-align:center}.nav a:hover{color:white}section{border:0;box-shadow:0 4px 20px #17203308;border-radius:18px}button{box-shadow:0 3px 8px #f9731622}#login{max-width:680px;margin:18px auto}#login section{background:#f8fafc}#login input,#login select{width:100%;max-width:100%;margin:5px 0}#login button{width:100%;margin:8px 0}@media(max-width:700px){main{padding:12px}.welcome{padding:20px}.welcome h2{font-size:22px}.stats section{padding:14px}.nav{top:76px}.nav a{padding:10px 5px}}</style><header><img src="/logo.png" alt="FAST DELIVERY"><div><h1>فاست دليفري</h1><div class="subtitle">FAST DELIVERY · مطاعم • صيدليات • بقالات • هدايا | السودان</div></div></header><main><button id="installApp" type="button">تثبيت التطبيق ↓</button><p id="installHelp" hidden></p><script>let installEvent;window.addEventListener("beforeinstallprompt",e=>{e.preventDefault();installEvent=e});if("serviceWorker" in navigator)navigator.serviceWorker.register("/sw.js").catch(()=>{});document.getElementById("installApp").onclick=async()=>{if(installEvent){await installEvent.prompt();installEvent=null}else{let h=document.getElementById("installHelp");h.hidden=false;h.textContent="على آيفون: افتح Safari ثم مشاركة ثم إضافة إلى الشاشة الرئيسية. على Chrome أو Edge: افتح قائمة المتصفح واختر تثبيت التطبيق أو إضافة إلى الشاشة الرئيسية."}};window.addEventListener("appinstalled",()=>document.getElementById("installApp").hidden=true);if(matchMedia("(display-mode: standalone)").matches||navigator.standalone)document.getElementById("installApp").hidden=true;</script>{% macro token(action) %}<input type=hidden name=csrf value="{{csrf}}"><input type=hidden name=action value="{{action}}">{% endmacro %}{% macro fields() %}<input name=store_name placeholder='اسم النشاط'><select name=store_category>{% for cat in cats %}<option>{{cat}}</option>{% endfor %}</select><input name=store_address placeholder='عنوان النشاط'><input name=lat type=number step=any placeholder='خط العرض'><input name=lon type=number step=any placeholder='خط الطول'><button type=button onclick="let f=this.form;navigator.geolocation.getCurrentPosition(p=>{f.elements.lat.value=p.coords.latitude;f.elements.lon.value=p.coords.longitude},()=>alert('تعذر تحديد الموقع. اسمح بالوصول للموقع أو أدخل الإحداثيات يدوياً.'))">حدد موقع النشاط GPS</button>{% endmacro %}{% if not u %}<div class="welcome"><div class="eyebrow">FAST DELIVERY · SUDAN</div><h2>كل احتياجاتك، أقرب إليك</h2><p>تصفح المطاعم والمتاجر والصيدليات واطلب بسهولة.</p></div><details id=login><summary>دخول أو تسجيل حساب</summary><section><h2>تسجيل الدخول</h2><form method=post>{{token('login')}}<input name=phone placeholder="الهاتف" required><input name=password type=password placeholder="كلمة المرور" required><button>دخول</button></form></section><section><h2>حساب جديد</h2><form method=post>{{token('register')}}<input name=phone required placeholder="الهاتف"><input name=password type=password minlength=8 required placeholder="كلمة المرور"><select name=role onchange="let d=this.form.querySelector('.storefields');d.hidden=this.value!='store';d.querySelectorAll('input').forEach(i=>i.required=!d.hidden)"><option value=customer>عميل</option><option value=store>مطعم / صيدلية / بقالة / متجر</option><option value=driver>مندوب</option></select><div class=storefields hidden>{{fields()}}</div><button>تسجيل</button></form></section></details>{% endif %}{% if not u or role=='customer' %}<h2>تصفح الأنشطة</h2><div class=catalog>{% for x in profiles.values() %}{% if x.owner in products|map(attribute='owner')|list %}<section><b>{{x.name}}</b><p>{{x.category}} — {{x.address}}</p><a href='/?store={{x.owner}}'>عرض المنتجات</a> · <a href='https://www.openstreetmap.org/?mlat={{x.lat}}&amp;mlon={{x.lon}}#map=17/{{x.lat}}/{{x.lon}}'>الموقع</a></section>{% endif %}{% endfor %}</div>{% endif %}{% if u %}<a href=/logout>خروج</a>{% if u.role=='store' %}<section><h2>بيانات وموقع النشاط</h2><form method=post>{{token('profile')}}{{fields()}}<button>حفظ الموقع</button></form></section>{% endif %}{% if not role %}<section>بانتظار موافقة الإدارة</section>{% elif role=='admin' %}<div class="welcome"><div class="eyebrow">FAST DELIVERY · ADMIN</div><h2>لوحة تحكم المالك</h2><p>نظرة عامة على نشاط المنصة وإدارة العمليات من مكان واحد.</p></div><div class="stats"><section>الحسابات<strong>{{users|length}}</strong></section><section>الطلبات<strong>{{orders|length}}</strong></section><section>المنتجات<strong>{{products|length}}</strong></section><section>قيمة الطلبات المسلمة (ج.س)<strong>{{orders|selectattr('status','equalto','تم التسليم')|sum(attribute='total')}}</strong></section></div><nav class="nav"><a href="#accounts">الحسابات</a><a href="#products">المنتجات</a><a href="#orders">الطلبات</a></nav><h2 id="accounts">إدارة الحسابات</h2>{% for x in users %}<section><b>{{x.phone}}</b> — {{ {'admin':'المالك','store':'متجر','customer':'عميل','driver':'مندوب'}.get(x.role,x.role) }} — {{'نشط' if x.approved else 'موقوف أو قيد الاعتماد'}}{% if x.role!='admin' %}<form method=post>{{token('toggle')}}<input type=hidden name=id value="{{x.id}}"><button>{{'إيقاف' if x.approved else 'تفعيل'}}</button></form>{% endif %}</section>{% endfor %}{% endif %}{% if role in ['store','admin'] %}<section id="products"><h2>إضافة منتج</h2><form method=post>{{token('product')}}{% if role=='admin' %}<select name=owner required><option value="">اختر المتجر</option>{% for x in users if x.role=='store' and x.approved %}<option value="{{x.id}}">{{x.phone}}</option>{% endfor %}</select>{% endif %}<input name=name required placeholder="المنتج"><select name=category>{% for cat in cats %}<option>{{cat}}</option>{% endfor %}</select><input name=price type=number min=1 required placeholder="السعر بالجنيه"><input name=image type=url required placeholder='رابط صورة المنتج HTTPS'><button>إضافة</button></form></section><h2>إدارة المنتجات</h2><div class="catalog">{% for p in products %}<section><b>{{p.name}}</b><p>{{p.category}} — {{p.price}} ج.س</p><details><summary>تعديل المنتج</summary><form method=post>{{token('edit_product')}}<input type=hidden name=id value="{{p.id}}"><input name=name value="{{p.name}}" required><select name=category>{% for cat in cats %}<option {% if cat==p.category %}selected{% endif %}>{{cat}}</option>{% endfor %}</select><input name=price type=number min=1 value="{{p.price}}" required><button>حفظ</button></form><form method=post>{{token('extra')}}<input type=hidden name=id value="{{p.id}}"><input name=image required placeholder="رابط صورة HTTPS" value="{{extras[p.id].image if p.id in extras else ''}}"><input name=description placeholder="الوصف والعرض" value="{{extras[p.id].description if p.id in extras else ''}}"><select name=active><option value=yes>متاح</option><option value=no {% if p.id in extras and not extras[p.id].active %}selected{% endif %}>مخفي</option></select><button>حفظ التفاصيل</button></form></details></section>{% endfor %}</div>{% elif role=='customer' %}<h2>تسوق الآن</h2><form method=get><input name=q placeholder="ابحث عن منتج"><select name=cat><option value="">كل الأقسام</option>{% for cat in cats %}<option>{{cat}}</option>{% endfor %}</select><button>بحث</button></form>{% for p in products %}<section><small>{{p.category}}</small>{% if extras.get(p.id) and extras[p.id].image %}<img src="{{extras[p.id].image}}" referrerpolicy="no-referrer" style="max-width:100%;max-height:180px" alt="صورة المنتج">{% endif %}<h3>{{p.name}}</h3>{% if extras.get(p.id) %}<p>{{extras[p.id].description}}</p>{% endif %}{{p.price}} ج.س<form method=post>{{token('order')}}<input type=hidden name=id value="{{p.id}}"><select name=method><option value=delivery>توصيل</option><option value=pickup>استلام من الموقع</option></select><input name=address placeholder="عنوان التوصيل"><button>اطلب نقداً</button></form></section>{% else %}<section>لا توجد منتجات بعد</section>{% endfor %}{% endif %}{% if role=='driver' %}<section><h2>موقعي الحالي</h2><form method=post id=loc>{{token('location')}}<input type=hidden name=lat><input type=hidden name=lon><button type=button onclick="navigator.geolocation.getCurrentPosition(p=>{let f=document.getElementById('loc');f.elements.lat.value=p.coords.latitude;f.elements.lon.value=p.coords.longitude;f.submit()},()=>alert('تعذر تحديد الموقع'))">مشاركة موقعي الآن</button></form></section>{% endif %}{% if role and role!='admin' %}<details><summary>تغيير كلمة المرور</summary><form method=post>{{token('password')}}<input type=password name=old_password required placeholder="الحالية"><input type=password name=new_password minlength=12 required placeholder="الجديدة"><button>حفظ</button></form></details>{% endif %}<h2 id="orders">الطلبات</h2>{% for o in orders %}<section>طلب #{{o.id}} — {{o.status}} — {{o.total}} ج.س<br>{% if role!='driver' or o.driver==u.id %}{{o.address}}{% endif %}{% if o.status=='في الطريق' and locations.get(o.driver) %}<p><a target=_blank rel=noopener href="https://www.openstreetmap.org/?mlat={{locations[o.driver].lat}}&amp;mlon={{locations[o.driver].lon}}#map=16/{{locations[o.driver].lat}}/{{locations[o.driver].lon}}">آخر موقع شاركه المندوب</a> — {{locations[o.driver].updated}}</p>{% endif %}{% if (role=='store' and o.status in ['جديد','استلام جديد','استلام جاهز']) or (role=='driver' and o.status in ['جاهز','في الطريق']) %}<form method=post>{{token('advance')}}<input type=hidden name=id value="{{o.id}}"><button>تحديث حالة الطلب</button></form>{% endif %}</section>{% endfor %}{% endif %}{% if not u %}<h2>المنتجات المتاحة</h2><div class=catalog>{% for p in products %}<section><img src='{{extras[p.id].image}}' referrerpolicy='no-referrer' style='width:100%;height:150px;object-fit:contain' alt='صورة المنتج'><h3>{{p.name}}</h3><p>{{profiles[p.owner].name}} — {{p.price}} ج.س</p><button onclick="document.getElementById('login').open=true;document.getElementById('login').scrollIntoView()">سجل لتأكيد الطلب</button></section>{% endfor %}</div>{% endif %}{% if role=='admin' %}<section><h2>سجل العمليات</h2>{% for x in audit %}<p>{{x.created}} — حساب {{x.actor}} — {{x.action}}</p>{% endfor %}</section>{% endif %}<small>نسخة تجريبية — الدفع الإلكتروني والتتبع والتسويات غير مفعلة.</small></main></html>'''
