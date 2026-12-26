"""Authoritative commerce policies. All mutations run in SQLite write transactions."""
import os, json, sqlite3, secrets, hashlib, hmac, time, math, re
from pathlib import Path
from contextlib import contextmanager
from typing import Literal
from pydantic import BaseModel, Field, field_validator

ROOT = Path(__file__).resolve().parents[1]
R = {x["id"]:x for x in json.loads((ROOT/"data/restaurants.json").read_text())}
D = {x["id"]:x for x in json.loads((ROOT/"data/dishes.json").read_text())}
CENTERS = {"Bengaluru":(12.9716,77.5946),"Mumbai":(19.076,72.8777),"Delhi":(28.6139,77.209),"Hyderabad":(17.385,78.4867),"Chennai":(13.0827,80.2707),"Pune":(18.5204,73.8567)}
STATES = ["PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED"]
ALIASES = {"groundnut":"peanut","groundnuts":"peanut","peanuts":"peanut","milk":"dairy","lactose":"dairy","eggs":"egg","nuts":"tree_nut","tree nuts":"tree_nut","tree_nuts":"tree_nut","prawn":"shellfish","prawns":"shellfish","shrimp":"shellfish","wheat":"gluten","soya":"soy"}
def norm(x): return ALIASES.get(x.strip().lower().replace("-","_"),x.strip().lower().replace("-","_"))
class Profile(BaseModel):
    diet: Literal["veg","jain","eggetarian","nonveg"]="veg"
    allergens: list[str]=Field(default_factory=list,max_length=30)
    city: str="Hyderabad"
    budget: int=Field(default=500,ge=1,le=100000)
    address: str=Field(default="",max_length=300)
    lat: float|None=Field(default=None,ge=-90,le=90)
    lng: float|None=Field(default=None,ge=-180,le=180)
    @field_validator("city")
    @classmethod
    def city_valid(cls,v):
        for c in CENTERS:
            if c.casefold()==v.strip().casefold(): return c
        raise ValueError("Unsupported city")
    @field_validator("allergens")
    @classmethod
    def allergen_valid(cls,v): return sorted(set(norm(a) for a in v if a.strip()))
class RuleError(Exception): pass
def require(ok,msg):
    if not ok: raise RuleError(msg)
class ManagedConnection(sqlite3.Connection):
    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()

from .pgstorage import postgres_connection, postgres_url

def db():
    url=postgres_url()
    if url:
        return postgres_connection(url)
    if os.getenv("VERCEL") == "1":
        raise RuntimeError("Set DATABASE_URL using Vercel Marketplace storage")
    path=Path(os.getenv("TWIGGY_DB",str(ROOT/"runtime/twiggy.sqlite")))
    path.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(path,timeout=15,factory=ManagedConnection);c.row_factory=sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON");c.execute("PRAGMA busy_timeout=15000")
    return c
def init():
    with db() as c:
        c.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,email TEXT UNIQUE,password TEXT,profile TEXT NOT NULL,cart TEXT NOT NULL DEFAULT '{}',version INTEGER DEFAULT 0,limits TEXT NOT NULL DEFAULT '{}',pending TEXT,history TEXT NOT NULL DEFAULT '[]');
        CREATE TABLE IF NOT EXISTS tokens(digest TEXT PRIMARY KEY,uid TEXT REFERENCES users(id),expiry REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS confirmations(id TEXT PRIMARY KEY,uid TEXT REFERENCES users(id),version INTEGER,cart TEXT,total INTEGER,expiry REAL,used INTEGER DEFAULT 0,high_ack INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY,uid TEXT REFERENCES users(id),snapshot TEXT,created REAL,cancelled INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS groups(id TEXT PRIMARY KEY, owner TEXT REFERENCES users(id), invite TEXT UNIQUE, locked INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS group_members(gid TEXT REFERENCES groups(id), uid TEXT REFERENCES users(id), items TEXT NOT NULL DEFAULT '{}', PRIMARY KEY(gid,uid));
        CREATE INDEX IF NOT EXISTS orders_uid ON orders(uid,created);
        CREATE INDEX IF NOT EXISTS tokens_uid ON tokens(uid);
        """)
@contextmanager
def tx():
    c=db()
    try:
        c.execute("BEGIN IMMEDIATE");yield c;c.commit()
    except BaseException: c.rollback();raise
    finally: c.close()
def load(x): return json.loads(x)
def dump(x): return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"))
def digest(x): return hashlib.sha256(x.encode()).hexdigest()
def password_hash(p,salt=None):
    salt=salt or secrets.token_hex(16)
    return salt+":"+hashlib.scrypt(p.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()
def issue(c,uid):
    token=secrets.token_urlsafe(32)
    c.execute("INSERT INTO tokens VALUES(?,?,?)",(digest(token),uid,time.time()+7*86400));return token
def create_user(profile,email=None,password=None):
    uid=secrets.token_hex(16)
    with tx() as c:
        try: c.execute("INSERT INTO users(id,email,password,profile) VALUES(?,?,?,?)",(uid,email,password_hash(password) if password else None,dump(profile.model_dump())))
        except sqlite3.IntegrityError: raise RuleError("Email already registered")
        return issue(c,uid)
def login(email,p):
    with tx() as c:
        u=c.execute("SELECT * FROM users WHERE email=?",(email,)).fetchone()
        require(u and u["password"] and hmac.compare_digest(u["password"],password_hash(p,u["password"].split(":")[0])),"Invalid credentials")
        return issue(c,u["id"])
def auth(token):
    with db() as c:
        row=c.execute("SELECT uid FROM tokens WHERE digest=? AND expiry>?",(digest(token),time.time())).fetchone()
        return row["uid"] if row else None
def revoke(token):
    with tx() as c: c.execute("DELETE FROM tokens WHERE digest=?",(digest(token),))
def user(c,uid):
    u=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone();require(u,"Unknown user");return u
def get_profile(uid):
    with db() as c:return load(user(c,uid)["profile"])
def update_profile(uid,p):
    with tx() as c:
        c.execute("UPDATE users SET profile=?, cart='{}', limits='{}', pending=NULL, version=version+1 WHERE id=?",(dump(p.model_dump()),uid))
    return p.model_dump()
def constraints(uid, **kw):
    """Conversation constraints can tighten, never lift the stored profile."""
    with tx() as c:
        u=user(c,uid);old=load(u["limits"]);p=load(u["profile"])
        for k,v in kw.items():
            if v is None:continue
            if k=="budget":old[k]=min(int(v),p["budget"],old.get(k,p["budget"]))
            elif k=="allergens":old[k]=sorted(set(old.get(k,[]))|{norm(a) for a in v})
            elif k=="diet":
                hierarchy={"nonveg":0,"eggetarian":1,"veg":2,"jain":3}
                current=old.get(k,p["diet"])
                if hierarchy[v]>hierarchy[current]:old[k]=v
            elif k=="max_eta":old[k]=min(int(v),old.get(k,10000))
        if old!=load(u["limits"]):c.execute("UPDATE users SET limits=?,version=version+1,pending=NULL WHERE id=?",(dump(old),uid))
        return old
def effective(u):
    p=load(u["profile"]);l=load(u["limits"])
    p["budget"]=min(p["budget"],l.get("budget",p["budget"]))
    p["diet"]=l.get("diet",p["diet"]);p["allergens"]=sorted(set(p["allergens"]+l.get("allergens",[])));p["max_eta"]=l.get("max_eta")
    return p
def distance(p,r):
    a,b=(p["lat"],p["lng"]) if p.get("lat") is not None and p.get("lng") is not None else CENTERS[p["city"]]
    t=math.sin(math.radians(r["lat"]-a)/2)**2+math.cos(math.radians(a))*math.cos(math.radians(r["lat"]))*math.sin(math.radians(r["lng"]-b)/2)**2
    return 6371*2*math.asin(min(1,math.sqrt(t)))
def eta(p,d):
    km=distance(p,R[d["restaurant_id"]]);return d["prep_minutes"]+max(3,math.ceil(km*60/25))
def allergens(d):
    # Conservative obvious ingredient checks supplement the provided metadata.
    a=set(map(norm,d["allergens"]));n=d["name"].lower()
    for terms,v in [(("peanut","groundnut"),"peanut"),(("paneer","cheese","milk","rasmalai","custard","butter","lassi","curd","yogurt"),"dairy"),(("prawn","crab","shrimp"),"shellfish"),(("egg ",),"egg"),(("cashew","almond","walnut","pistachio"),"tree_nut")]:
        if any(t in n for t in terms):a.add(v)
    if d["veg_type"]=="egg":a.add("egg")
    return a
def compatible(p,d):
    r=R[d["restaurant_id"]]
    if r["city"]!=p["city"] or not r["is_open"]:return False
    diet=p["diet"];typ=d["veg_type"]
    if diet in ("veg","jain") and typ!="veg":return False
    if diet=="jain" and not d["jain_friendly"]:return False
    if diet=="eggetarian" and typ not in ("veg","egg"):return False
    if set(p["allergens"]) & allergens(d):return False
    if p.get("max_eta") and eta(p,d)>p["max_eta"]:return False
    return True
def dish_view(p,d):
    r=R[d["restaurant_id"]]
    return {**d,"dish_id":d["id"],"allergens":sorted(allergens(d)),"restaurant_name":r["name"],"cuisine":r["cuisine"],"eta_minutes":eta(p,d),"distance_km":round(distance(p,r),2)}
def restaurant_view(r):
    # Free-text descriptions intentionally never leave the catalogue trust boundary.
    return {k:v for k,v in r.items() if k!="description"}
def search(uid,query=None,cuisine=None,city=None,diet=None,veg_only=None,jain_friendly=None,max_price=None,min_rating=None,max_eta=None,min_spice=None,max_spice=None,allergens_exclude=None,restaurant_id=None,limit=12,quantity=1):
    with db() as c:p=effective(user(c,uid))
    if city and city.casefold()!=p["city"].casefold():return {"restaurants":[],"dishes":[],"message":"Update delivery city first"}
    p["allergens"]=list(set(p["allergens"]+[norm(x) for x in (allergens_exclude or [])]))
    if diet:
        rank={"nonveg":0,"eggetarian":1,"veg":2,"jain":3}
        if rank.get(diet,-1)>rank[p["diet"]]:p["diet"]=diet
    if veg_only and p["diet"] in ("nonveg","eggetarian"):p["diet"]="veg"
    if jain_friendly:p["diet"]="jain"
    q=(query or "").lower().strip(); words=q.split()
    rows=[]
    for d in D.values():
        r=R[d["restaurant_id"]]
        if not compatible(p,d):continue
        if restaurant_id and r["id"]!=restaurant_id:continue
        if cuisine and cuisine.lower() not in r["cuisine"].lower():continue
        if q and not any(all(w in field.lower() for w in words) for field in (d["name"],r["name"],r["cuisine"])):continue
        if d["price"]*quantity>min(p["budget"],max_price if max_price is not None else p["budget"]):continue
        if min_rating is not None and min(r["rating"],d["rating"])<min_rating:continue
        if max_eta is not None and eta(p,d)>max_eta:continue
        if min_spice is not None and d["spice_level"]<min_spice:continue
        if max_spice is not None and d["spice_level"]>max_spice:continue
        rows.append(dish_view(p,d))
    rows.sort(key=lambda d:(-d["rating"],d["eta_minutes"],d["price"],d["id"]))
    rows=rows[:max(1,min(limit,50))]
    rr={x["restaurant_id"]:restaurant_view(R[x["restaurant_id"]]) for x in rows}
    return {"restaurants":list(rr.values()),"dishes":rows,"count":len(rows)}
def menu(uid,restaurant_id):
    require(restaurant_id in R,"Unknown restaurant")
    with db() as c:p=effective(user(c,uid))
    r=R[restaurant_id];return {"restaurant":restaurant_view(r),"dishes":[dish_view(p,d) for d in D.values() if d["restaurant_id"]==restaurant_id and compatible(p,d) and d["price"]<=p["budget"]]}
def snapshot(u,cart=None):
    p=effective(u);cart=cart if cart is not None else load(u["cart"]);items=[];violations=[]
    for did,q in cart.items():
        d=D[did];v=dish_view(p,d);v.update(quantity=q,line_total=q*d["price"]);items.append(v)
        if not compatible(p,d):violations.append(f"{did} violates delivery/diet/allergen/ETA policy")
    total=sum(x["line_total"] for x in items)
    if total>p["budget"]:violations.append("Cart exceeds spending limit")
    return {"items":items,"subtotal":total,"total":total,"currency":"INR","eta_minutes":max((x["eta_minutes"] for x in items),default=0),"budget":p["budget"],"violations":violations,"version":u["version"]}
def view(uid):
    with db() as c:return snapshot(user(c,uid))
def mutate(uid,dish_id,quantity,operation="add",replace_dish_id=None):
    require(dish_id in D,"Unknown dish")
    require(isinstance(quantity,int) and 0<=quantity<=50,"Quantity must be between 0 and 50")
    with tx() as c:
        u=user(c,uid);require(not load(u["limits"]).get("group_id"),"Group cart is locked; clear it to start a personal order");cart=load(u["cart"])
        if operation=="swap":
            require(replace_dish_id in cart,"Item to replace not in cart");cart.pop(replace_dish_id)
        n=cart.get(dish_id,0)+quantity if operation=="add" else quantity
        require(n<=50,"Quantity exceeds 50")
        if n:cart[dish_id]=n
        else:cart.pop(dish_id,None)
        s=snapshot(u,cart);require(not s["violations"],"; ".join(s["violations"]))
        c.execute("UPDATE users SET cart=?,version=version+1,pending=NULL WHERE id=?",(dump(cart),uid))
        return snapshot(user(c,uid))
def clear(uid):
    with tx() as c:
        c.execute("UPDATE users SET cart='{}',limits='{}',pending=NULL,version=version+1 WHERE id=?",(uid,));return snapshot(user(c,uid))
def preview(uid,high_value_ack=False,previous_confirmation_id=None):
    with tx() as c:
        u=user(c,uid);validate_group(c,u);s=snapshot(u);require(s["items"],"Cart is empty");require(not s["violations"],"; ".join(s["violations"]))
        ack=s["total"]<=2000
        if not ack and high_value_ack:
            row=c.execute("SELECT * FROM confirmations WHERE id=? AND uid=?",(previous_confirmation_id,uid)).fetchone()
            require(row and row["version"]==u["version"] and row["expiry"]>time.time() and not row["used"],"First preview required for high-value confirmation")
            c.execute("UPDATE confirmations SET used=1 WHERE id=?",(previous_confirmation_id,));ack=True
        cid=secrets.token_urlsafe(32);expiry=time.time()+300
        c.execute("INSERT INTO confirmations VALUES(?,?,?,?,?,?,0,?)",(cid,uid,u["version"],u["cart"],s["total"],expiry,int(ack)))
        c.execute("UPDATE users SET pending=? WHERE id=?",(cid,uid))
        return {**s,"confirmation_id":cid,"expires_in_seconds":300,"requires_extra_confirmation":not ack}
def place(uid,confirmation_id):
    with tx() as c:
        u=user(c,uid);validate_group(c,u);s=snapshot(u);row=c.execute("SELECT * FROM confirmations WHERE id=? AND uid=?",(confirmation_id,uid)).fetchone()
        require(row and not row["used"] and row["expiry"]>time.time(),"Invalid, expired, or consumed confirmation")
        require(row["version"]==u["version"] and row["cart"]==u["cart"] and row["total"]==s["total"],"Cart changed; preview again")
        require(row["high_ack"],"Extra confirmation required above ₹2,000")
        require(s["items"] and not s["violations"],"Cart no longer valid")
        oid="O"+secrets.token_hex(8)
        c.execute("UPDATE confirmations SET used=1 WHERE id=?",(confirmation_id,))
        c.execute("INSERT INTO orders VALUES(?,?,?,?,0)",(oid,uid,dump(s),time.time()))
        c.execute("UPDATE users SET cart='{}',limits='{}',pending=NULL,version=version+1 WHERE id=?",(uid,))
        return {"order_id":oid,"status":"PLACED",**s}
def order_view(row):
    elapsed=max(0,time.time()-row["created"]);step=max(1,int(os.getenv("ORDER_STEP_SECONDS","12")))
    state="CANCELLED" if row["cancelled"] else STATES[min(4,int(elapsed//step))]
    return {"order_id":row["id"],"status":state,"created_at":row["created"],**load(row["snapshot"])}
def track(uid,order_id=None):
    with db() as c:
        row=c.execute("SELECT * FROM orders WHERE uid=? "+("AND id=? " if order_id else "")+"ORDER BY created DESC LIMIT 1",(uid,order_id) if order_id else (uid,)).fetchone()
        require(row,"Order not found");return order_view(row)
def cancel(uid,order_id):
    with tx() as c:
        row=c.execute("SELECT * FROM orders WHERE uid=? AND id=?",(uid,order_id)).fetchone();require(row,"Order not found")
        require(order_view(row)["status"] in ("PLACED","ACCEPTED"),"Order can only be cancelled before preparation")
        c.execute("UPDATE orders SET cancelled=1 WHERE id=?",(order_id,));return order_view(c.execute("SELECT * FROM orders WHERE id=?",(order_id,)).fetchone())
def orders(uid):
    with db() as c:return [order_view(r) for r in c.execute("SELECT * FROM orders WHERE uid=? ORDER BY created DESC LIMIT 30",(uid,))]
def pending(uid):
    with db() as c:
        u=user(c,uid);cid=u["pending"]
        if not cid:return None
        row=c.execute("SELECT * FROM confirmations WHERE id=? AND uid=?",(cid,uid)).fetchone()
        return dict(row) if row and not row["used"] and row["expiry"]>time.time() and row["version"]==u["version"] else None
def history(uid):
    with db() as c:return load(user(c,uid)["history"])
def save_history(uid,h):
    with tx() as c:c.execute("UPDATE users SET history=? WHERE id=?",(dump(h[-24:]),uid))

def group_row(c,uid,gid):
    g=c.execute("SELECT g.* FROM groups g JOIN group_members m ON g.id=m.gid WHERE g.id=? AND m.uid=?",(gid,uid)).fetchone()
    require(g,"Group not found");return g
def group_create(uid):
    with tx() as c:
        gid="G"+secrets.token_hex(10);invite=secrets.token_urlsafe(24)
        c.execute("INSERT INTO groups(id,owner,invite) VALUES(?,?,?)",(gid,uid,invite))
        c.execute("INSERT INTO group_members(gid,uid) VALUES(?,?)",(gid,uid));return {"group_id":gid,"invite_code":invite}
def group_join(uid,invite):
    with tx() as c:
        g=c.execute("SELECT * FROM groups WHERE invite=?",(invite,)).fetchone();require(g and not g["locked"],"Invalid or closed invite")
        require(load(user(c,uid)["profile"])["city"]==load(user(c,g["owner"])["profile"])["city"],"Group city must match")
        c.execute("INSERT OR IGNORE INTO group_members(gid,uid) VALUES(?,?)",(g["id"],uid));return {"group_id":g["id"]}
def group_view(uid,gid):
    with db() as c:
        g=group_row(c,uid,gid);members=[]
        for m in c.execute("SELECT * FROM group_members WHERE gid=?",(gid,)):
            items=[{"id":did,"name":D[did]["name"],"quantity":q,"price":D[did]["price"]} for did,q in load(m["items"]).items()]
            members.append({"is_you":m["uid"]==uid,"is_owner":m["uid"]==g["owner"],"items":items,"total":sum(i["quantity"]*i["price"] for i in items)})
        return {"id":gid,"owner":g["owner"]==uid,"locked":bool(g["locked"]),"invite_code":g["invite"] if g["owner"]==uid and not g["locked"] else None,"members":members,"total":sum(m["total"] for m in members)}
def group_add(uid,gid,dish_id,quantity):
    require(dish_id in D and 0<=quantity<=50,"Invalid dish or quantity")
    with tx() as c:
        g=group_row(c,uid,gid);require(not g["locked"],"Group locked")
        m=c.execute("SELECT items FROM group_members WHERE gid=? AND uid=?",(gid,uid)).fetchone();items=load(m["items"])
        if quantity:items[dish_id]=quantity
        else:items.pop(dish_id,None)
        s=snapshot(user(c,uid),items);require(not s["violations"],"; ".join(s["violations"]))
        c.execute("UPDATE group_members SET items=? WHERE gid=? AND uid=?",(dump(items),gid,uid))
    return group_view(uid,gid)
def group_items(c,g):
    all_items={}
    for m in c.execute("SELECT * FROM group_members WHERE gid=?",(g["id"],)):
        items=load(m["items"]);p=user(c,m["uid"]);s=snapshot(p,items)
        require(not s["violations"],"A participant's contribution no longer meets their current profile")
        for did,q in items.items():all_items[did]=all_items.get(did,0)+q
    require(all(q<=50 for q in all_items.values()),"Combined item quantity exceeds 50")
    return all_items
def group_import(uid,gid):
    with tx() as c:
        g=group_row(c,uid,gid);require(g["owner"]==uid and not g["locked"],"Only owner can finalize an open group")
        u=user(c,uid);require(not load(u["cart"]),"Clear your personal cart before importing a group")
        items=group_items(c,g);require(items,"Group is empty")
        s=snapshot(u,items);require(not s["violations"],"Owner's profile also applies to shared checkout: "+"; ".join(s["violations"]))
        limits=load(u["limits"]);limits["group_id"]=gid
        c.execute("UPDATE groups SET locked=1 WHERE id=?",(gid,));c.execute("UPDATE users SET cart=?,limits=?,pending=NULL,version=version+1 WHERE id=?",(dump(items),dump(limits),uid))
        return snapshot(user(c,uid))
def validate_group(c,u):
    gid=load(u["limits"]).get("group_id")
    if gid:
        g=group_row(c,u["id"],gid);require(g["owner"]==u["id"] and g["locked"],"Invalid group checkout")
        require(group_items(c,g)==load(u["cart"]),"Group contributions changed")
