import os,secrets
from flask import Flask,request,session,redirect,render_template_string,abort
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
CATS=['مطاعم','صيدليات','بقالات','ورد وهدايا']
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
  elif a=='register' and not u:
   r=f.get('role');p=f.get('phone','').strip();pw=f.get('password','')
   if r not in ['customer','store','driver'] or not 7<=len(p)<=80 or not 8<=len(pw)<=128:abort(400)
   if User.query.filter_by(phone=p).first():return 'رقم مسجل سابقاً',409
   db.session.add(User(phone=p,password=generate_password_hash(pw),role=r,approved=r=='customer'))
  elif a=='approve' and role=='admin':
   x=db.session.get(User,int(f['id']))
   if not x:abort(404)
   x.approved=True
  elif a=='product' and role=='store':
   price=int(f['price']);name=f['name'].strip()
   if not 0<price<=1000000000 or not 0<len(name)<=150 or f['category'] not in CATS:abort(400)
   db.session.add(Product(owner=u.id,name=name,category=f['category'],price=price))
  elif a=='order' and role=='customer':
   p=db.session.get(Product,int(f['id']));address=f['address'].strip()
   if not p or not 3<=len(address)<=250:abort(400)
   db.session.add(Order(customer=u.id,product=p.id,owner=p.owner,total=p.price,address=address,status='جديد'))
  elif a=='advance' and role in ['store','driver']:
   q=Order.query.filter_by(id=int(f['id']))
   if role=='store':n=q.filter_by(owner=u.id,status='جديد').update({'status':'جاهز'})
   else:
    n=q.filter_by(status='جاهز',driver=None).update({'status':'في الطريق','driver':u.id})
    if not n:n=q.filter_by(driver=u.id,status='في الطريق').update({'status':'تم التسليم'})
   if not n:abort(403)
  else:abort(403)
  db.session.commit();return redirect('/')
 orders=[];users=[];products=[]
 if role=='admin':users=User.query.all();orders=Order.query.all()
 elif role=='customer':products=Product.query.all();orders=Order.query.filter_by(customer=u.id).all()
 elif role=='store':orders=Order.query.filter_by(owner=u.id).all()
 elif role=='driver':orders=Order.query.filter((Order.driver==u.id)|((Order.status=='جاهز')&(Order.driver==None))).all()
 return render_template_string(HTML,u=u,role=role,users=users,orders=orders,products=products,cats=CATS,csrf=session['csrf'])
@app.get('/logout')
def logout():
 session.clear();return redirect('/')
HTML='''<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>دبورة للتوصيل</title><style>body{font:18px Arial;background:#fff7ed;margin:0;color:#292524}header{background:#f97316;color:white;padding:24px}main{max-width:850px;margin:auto;padding:18px}section{background:white;border-radius:18px;padding:20px;margin:12px 0;box-shadow:0 3px 12px #0001}input,select,button{font:inherit;padding:12px;border:1px solid #ddd;border-radius:10px;margin:5px;max-width:90%}button{background:#ea580c;color:white;border:0}a{color:#c2410c}</style><header><h1>دبورة للتوصيل 🛵</h1>مطاعم • صيدليات • بقالات • هدايا | السودان</header><main>{% macro token(action) %}<input type=hidden name=csrf value="{{csrf}}"><input type=hidden name=action value="{{action}}">{% endmacro %}{% if not u %}<section><h2>تسجيل الدخول</h2><form method=post>{{token('login')}}<input name=phone placeholder="الهاتف" required><input name=password type=password placeholder="كلمة المرور" required><button>دخول</button></form></section><section><h2>حساب جديد</h2><form method=post>{{token('register')}}<input name=phone required placeholder="الهاتف"><input name=password type=password minlength=8 required placeholder="كلمة المرور"><select name=role><option value=customer>عميل</option><option value=store>متجر</option><option value=driver>مندوب</option></select><button>تسجيل</button></form></section>{% else %}<a href=/logout>خروج</a>{% if not role %}<section>بانتظار موافقة الإدارة</section>{% elif role=='admin' %}<h2>إدارة الحسابات</h2>{% for x in users %}<section>{{x.phone}} — {{x.role}} — {{x.approved}}{% if not x.approved %}<form method=post>{{token('approve')}}<input type=hidden name=id value="{{x.id}}"><button>اعتماد</button></form>{% endif %}</section>{% endfor %}{% elif role=='store' %}<section><h2>إضافة منتج</h2><form method=post>{{token('product')}}<input name=name required placeholder="المنتج"><select name=category>{% for cat in cats %}<option>{{cat}}</option>{% endfor %}</select><input name=price type=number min=1 required placeholder="السعر بالجنيه"><button>إضافة</button></form></section>{% elif role=='customer' %}<h2>تسوق الآن</h2>{% for p in products %}<section><small>{{p.category}}</small><h3>{{p.name}}</h3>{{p.price}} ج.س<form method=post>{{token('order')}}<input type=hidden name=id value="{{p.id}}"><input name=address required placeholder="عنوان التوصيل"><button>اطلب نقداً</button></form></section>{% else %}<section>لا توجد منتجات بعد</section>{% endfor %}{% endif %}<h2>الطلبات</h2>{% for o in orders %}<section>طلب #{{o.id}} — {{o.status}} — {{o.total}} ج.س<br>{% if role!='driver' or o.driver==u.id %}{{o.address}}{% endif %}{% if (role=='store' and o.status=='جديد') or (role=='driver' and o.status in ['جاهز','في الطريق']) %}<form method=post>{{token('advance')}}<input type=hidden name=id value="{{o.id}}"><button>تحديث حالة الطلب</button></form>{% endif %}</section>{% endfor %}{% endif %}<small>نسخة تجريبية — الدفع الإلكتروني والتتبع والتسويات غير مفعلة.</small></main></html>'''
