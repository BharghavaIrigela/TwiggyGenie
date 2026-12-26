"""Real remote SDK client. Run with server running."""
import argparse,asyncio
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
async def main():
    ap=argparse.ArgumentParser();ap.add_argument("--url",default="http://127.0.0.1:8000");a=ap.parse_args()
    url=a.url.rstrip("/")
    async with httpx.AsyncClient(trust_env=False) as h:
        assert (await h.post(url+"/mcp",json={})).status_code==401
        t=(await h.post(url+"/api/eval/token",json={"diet":"veg","allergens":["peanuts"],"city":"Hyderabad","budget":500})).json()["token"]
        async with streamablehttp_client(url+"/mcp",headers={"Authorization":"Bearer "+t}) as (r,w,_):
            async with ClientSession(r,w) as s:
                info=await s.initialize();names={x.name for x in (await s.list_tools()).tools};assert {"search_restaurants","get_menu","add_to_cart","view_cart","preview_order","place_order","track_order","cancel_order"}<=names
                async def call(name,args={}):
                    x=await s.call_tool(name,args);return x.structuredContent
                a=await call("search_restaurants",{"limit":1});assert a["ok"];d=a["data"]["dishes"][0];assert "peanut" not in d["allergens"]
                assert (await call("get_menu",{"restaurant_id":d["restaurant_id"]}))["ok"]
                assert not (await call("place_order",{"confirmation_id":"invalid"}))["ok"]
                assert (await call("add_to_cart",{"dish_id":d["id"]}))["ok"]
                assert (await call("view_cart"))["data"]["total"]==d["price"]
                p=(await call("preview_order"))["data"];o=await call("place_order",{"confirmation_id":p["confirmation_id"]});assert o["ok"]
                assert not (await call("place_order",{"confirmation_id":p["confirmation_id"]}))["ok"]
                oid=o["data"]["order_id"];assert (await call("track_order",{"order_id":oid}))["ok"]
                assert (await call("cancel_order",{"order_id":oid}))["ok"]
                print("PASS: real MCP SDK initialize, list, all 8 required tools, invalid/replayed confirmation, unauthorized rejection.")
if __name__=="__main__":asyncio.run(main())
