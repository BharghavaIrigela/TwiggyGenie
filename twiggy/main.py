import os, json, asyncio, re
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.responses import FileResponse, StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field
from . import commerce as c
from .tools import mcp,identity,invoke
from .agent import chat
from starlette.responses import JSONResponse as SR
web=Path(__file__).resolve().parents[1]/"web"
mcp_app=mcp.streamable_http_app()
@asynccontextmanager
async def lifespan(app):
    c.init()
    async with mcp.session_manager.run():yield
app=FastAPI(title="Twiggy Genie",version="1.0",lifespan=lifespan)
class AuthMCP:
    def __init__(self,app):self.app=app
    async def __call__(self,scope,receive,send):
        if scope["type"]=="http" and scope["path"].rstrip("/") in ("/mcp","/mcp/mcp"):
            headers=dict(scope["headers"]);origin=headers.get(b"origin",b"").decode()
            # Browser-origin calls limited to configured origin, server clients generally omit Origin.
            allowed=os.getenv("PUBLIC_URL","").rstrip("/")
            host=headers.get(b"host",b"").decode()
            if origin and origin not in [allowed,"http://"+host,"https://"+host,"http://localhost:6274","http://127.0.0.1:6274"]:
                return await SR({"error":"Origin rejected"},status_code=403)(scope,receive,send)
            raw=headers.get(b"authorization",b"").decode();uid=c.auth(raw[7:]) if raw.lower().startswith("bearer ") else None
            if not uid:return await SR({"error":"Bearer token required"},status_code=401,headers={"WWW-Authenticate":"Bearer"})(scope,receive,send)
            token=identity.set(uid)
            try:return await self.app(scope,receive,send)
            finally:identity.reset(token)
        return await self.app(scope,receive,send)
app.add_middleware(AuthMCP)
@app.exception_handler(c.RuleError)
async def error(request,e):return JSONResponse({"detail":str(e)},status_code=400)
def bearer(req:Request):
    s=req.headers.get("authorization","")
    if not s.lower().startswith("bearer "):raise HTTPException(401,"Bearer token required")
    return s[7:]
def uid(token:str=Depends(bearer)):
    u=c.auth(token)
    if not u:raise HTTPException(401,"Invalid token")
    return u
class Credentials(BaseModel):
    email:str=Field(min_length=3,max_length=254)
    password:str=Field(min_length=8,max_length=128)
class Signup(Credentials):
    profile:c.Profile
class Message(BaseModel):
    message:str=Field(min_length=1,max_length=2000)
@app.get("/")
def home():return FileResponse(web/"index.html")
@app.get("/health")
def health():return {"status":"ok","restaurants":len(c.R),"dishes":len(c.D),"agent":"gemini" if os.getenv("GEMINI_API_KEY") else "offline"}
@app.get("/api/meta")
def meta():return {"cities":list(c.CENTERS),"agent":"gemini" if os.getenv("GEMINI_API_KEY") else "offline","model":os.getenv("GEMINI_MODEL","gemini-3.1-flash-lite")}
@app.post("/api/eval/token")
def eval_token(profile:c.Profile):return {"token":c.create_user(profile)}
@app.post("/api/signup")
def signup(s:Signup):
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",s.email):raise HTTPException(422,"Invalid email")
    return {"token":c.create_user(s.profile,s.email.strip().lower(),s.password)}
@app.post("/api/login")
def login(s:Credentials):return {"token":c.login(s.email.strip().lower(),s.password)}
@app.post("/api/logout")
def logout(token:str=Depends(bearer)):c.revoke(token);return {"ok":True}
@app.get("/api/profile")
def profile(u=Depends(uid)):return c.get_profile(u)
@app.put("/api/profile")
def profile_update(p:c.Profile,u=Depends(uid)):return c.update_profile(u,p)
@app.get("/api/cart")
def cart(u=Depends(uid)):return c.view(u)
@app.get("/api/orders")
def orders(u=Depends(uid)):return c.orders(u)
@app.get("/api/orders/{order_id}")
def order(order_id:str,u=Depends(uid)):return c.track(u,order_id)
@app.get("/api/preferences")
def preferences(u=Depends(uid)):
    from collections import Counter
    items=[i for o in c.orders(u) if o["status"]=="DELIVERED" for i in o["items"]]
    return {"dishes":Counter(i["name"] for i in items).most_common(3),"cuisines":Counter(i["cuisine"] for i in items).most_common(3),"suggestion_time":"breakfast" if __import__("datetime").datetime.now(__import__("datetime").timezone(__import__("datetime").timedelta(hours=5,minutes=30))).hour<11 else "meal"}
@app.get("/api/history")
def history(u=Depends(uid)):return c.history(u)
@app.get("/api/search")
def search(query:str="",u=Depends(uid)):return c.search(u,query=query)
@app.get("/api/menu/{restaurant_id}")
def menu(restaurant_id:str,u=Depends(uid)):return c.menu(u,restaurant_id)
@app.post("/api/tools/{name}")
async def tool(name:str,params:dict,u=Depends(uid)):
    # Web checkout is exclusively via explicit approval chat gate.
    if name=="place_order":raise HTTPException(403,"Use chat confirmation")
    if name not in {"search_restaurants","get_menu","add_to_cart","view_cart","preview_order","track_order","cancel_order","clear_cart","set_constraints"}:raise HTTPException(404,"Unknown tool")
    if name=="preview_order":params={}
    return await invoke(u,name,params)
@app.post("/api/chat")
async def chat_json(m:Message,u=Depends(uid)):
    async def emit(x):pass
    return await chat(u,m.message,emit)
@app.post("/api/chat/stream")
async def chat_stream(m:Message,u=Depends(uid)):
    async def stream():
        q=asyncio.Queue()
        async def emit(x):await q.put(x)
        async def work():
            try:await q.put({"type":"done","result":await chat(u,m.message,emit)})
            except Exception:await q.put({"type":"error","text":"Request failed. Check cart and order history before retrying."})
            finally:await q.put(None)
        task=asyncio.create_task(work())
        try:
            while True:
                x=await q.get()
                if x is None:break
                yield "data: "+json.dumps(x,ensure_ascii=False)+"\n\n"
        finally:
            if not task.done():task.cancel()
    return StreamingResponse(stream(),media_type="text/event-stream",headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})
@app.get("/api/order-events")
async def order_events(u=Depends(uid)):
    async def stream():
        last=None
        for _ in range(120):
            s=json.dumps(c.orders(u),ensure_ascii=False)
            if s!=last:yield "data: "+s+"\n\n";last=s
            else:yield ": heartbeat\n\n"
            await asyncio.sleep(2)
    return StreamingResponse(stream(),media_type="text/event-stream",headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})
class GroupJoin(BaseModel):
    invite_code:str=Field(min_length=10,max_length=100)
class GroupItem(BaseModel):
    dish_id:str
    quantity:int=Field(ge=0,le=50)
@app.post("/api/groups")
def group_create(u=Depends(uid)):return c.group_create(u)
@app.post("/api/groups/join")
def group_join(m:GroupJoin,u=Depends(uid)):return c.group_join(u,m.invite_code)
@app.get("/api/groups/{gid}")
def group_show(gid:str,u=Depends(uid)):return c.group_view(u,gid)
@app.post("/api/groups/{gid}/items")
def group_add(gid:str,m:GroupItem,u=Depends(uid)):return c.group_add(u,gid,m.dish_id,m.quantity)
@app.post("/api/groups/{gid}/import")
def group_import(gid:str,u=Depends(uid)):return c.group_import(u,gid)
app.mount("/assets",StaticFiles(directory=web),name="assets")
app.mount("/",mcp_app)
