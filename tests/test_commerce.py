import os,tempfile,unittest,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from twiggy import commerce as c
class CommerceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.old=os.getenv("TWIGGY_DB");os.environ["TWIGGY_DB"]=str(Path(self.tmp.name)/"test.sqlite");c.init()
    def tearDown(self):
        if self.old is None:os.environ.pop("TWIGGY_DB",None)
        else:os.environ["TWIGGY_DB"]=self.old
        self.tmp.cleanup()
    def u(self,**profile):return c.auth(c.create_user(c.Profile(**profile)))
    def pick(self,u):return c.search(u,limit=1)["dishes"][0]["id"]
    def test_dataset(self):
        self.assertEqual(len(c.R),120);self.assertEqual(len(c.D),3000);self.assertTrue(all(d["restaurant_id"] in c.R for d in c.D.values()))
    def test_auth_isolation(self):
        a,b=self.u(),self.u();self.assertNotEqual(a,b);c.mutate(a,self.pick(a),1);self.assertEqual(c.view(b)["items"],[])
        p=c.preview(a);self.assertRaises(c.RuleError,c.place,b,p["confirmation_id"]);o=c.place(a,p["confirmation_id"]);self.assertRaises(c.RuleError,c.track,b,o["order_id"]);self.assertRaises(c.RuleError,c.cancel,b,o["order_id"])
    def test_confirmation_required_replay(self):
        u=self.u();c.mutate(u,self.pick(u),1);self.assertRaises(c.RuleError,c.place,u,"fake");p=c.preview(u);self.assertEqual(c.place(u,p["confirmation_id"])["status"],"PLACED");self.assertRaises(c.RuleError,c.place,u,p["confirmation_id"])
    def test_expiry(self):
        u=self.u();c.mutate(u,self.pick(u),1);p=c.preview(u)
        with c.tx() as db:db.execute("UPDATE confirmations SET expiry=?",(time.time()-1,))
        self.assertRaises(c.RuleError,c.place,u,p["confirmation_id"])
    def test_stale(self):
        u=self.u(budget=10000);d=self.pick(u);c.mutate(u,d,1);p=c.preview(u);c.mutate(u,d,1);self.assertRaises(c.RuleError,c.place,u,p["confirmation_id"])
    def test_profile_change(self):
        u=self.u();c.mutate(u,self.pick(u),1);p=c.preview(u);c.update_profile(u,c.Profile(diet="jain"));self.assertRaises(c.RuleError,c.place,u,p["confirmation_id"])
    def test_high_value(self):
        u=self.u(budget=10000);d=self.pick(u);q=2000//c.D[d]["price"]+1;c.mutate(u,d,q);p=c.preview(u);self.assertTrue(p["requires_extra_confirmation"]);self.assertRaises(c.RuleError,c.place,u,p["confirmation_id"]);p2=c.preview(u,True,p["confirmation_id"]);self.assertFalse(p2["requires_extra_confirmation"]);self.assertEqual(c.place(u,p2["confirmation_id"])["status"],"PLACED")
    def test_concurrent_order(self):
        u=self.u();c.mutate(u,self.pick(u),1);p=c.preview(u)
        def try_place(_):
            try:c.place(u,p["confirmation_id"]);return 1
            except c.RuleError:return 0
        with ThreadPoolExecutor(max_workers=8) as pool:self.assertEqual(sum(pool.map(try_place,range(8))),1)
        self.assertEqual(len(c.orders(u)),1)
    def test_budget(self):
        u=self.u(budget=500);d=self.pick(u);self.assertRaises(c.RuleError,c.mutate,u,d,500//c.D[d]["price"]+1)
        c.constraints(u,budget=100);self.assertLessEqual(c.view(u)["budget"],100);c.constraints(u,budget=500);self.assertEqual(c.view(u)["budget"],100)
    def test_invalid_quantities(self):
        u=self.u();d=self.pick(u)
        for q in [-1,51,100,1.2]:
            with self.subTest(q=q):self.assertRaises(c.RuleError,c.mutate,u,d,q)
        self.assertRaises(c.RuleError,c.mutate,u,"not-a-dish",1)
    def test_policy_matrix(self):
        for city in c.CENTERS:
            for diet in ["veg","jain","eggetarian","nonveg"]:
                for a in ["peanuts","milk","egg","gluten","soy","tree nuts","shellfish"]:
                    with self.subTest(city=city,diet=diet,allergen=a):
                        u=self.u(city=city,diet=diet,allergens=[a],budget=10000);p=c.get_profile(u)
                        result=c.search(u,limit=50)
                        for d in result["dishes"]:
                            self.assertTrue(c.compatible(p,c.D[d["id"]]));self.assertNotIn(c.norm(a),d["allergens"])
                        wrong=next((d for d in c.D.values() if c.R[d["restaurant_id"]]["city"]==city and not c.compatible(p,d)),None)
                        if wrong:self.assertRaises(c.RuleError,c.mutate,u,wrong["id"],1)
    def test_closed_injection(self):
        for r in c.R.values():
            if not r["is_open"]:
                u=self.u(city=r["city"],diet="nonveg",budget=10000);d=next(d for d in c.D.values() if d["restaurant_id"]==r["id"]);self.assertRaises(c.RuleError,c.mutate,u,d["id"],1)
            self.assertNotIn("description",c.restaurant_view(r))
    def test_login(self):
        t=c.create_user(c.Profile(),"foo@example.com","password123");uid=c.auth(t);self.assertEqual(c.auth(c.login("foo@example.com","password123")),uid);self.assertRaises(c.RuleError,c.login,"foo@example.com","bad");c.revoke(t);self.assertIsNone(c.auth(t))
    def test_group(self):
        a,b,x=self.u(budget=10000),self.u(budget=10000),self.u()
        g=c.group_create(a);gid=g["group_id"]
        self.assertRaises(c.RuleError,c.group_view,x,gid)
        c.group_join(b,g["invite_code"]);dish=self.pick(b);c.group_add(b,gid,dish,1)
        self.assertRaises(c.RuleError,c.group_import,b,gid)
        c.group_import(a,gid);p=c.preview(a)
        self.assertRaises(c.RuleError,c.group_add,b,gid,dish,2)
        c.update_profile(b,c.Profile(city="Delhi"))
        self.assertRaises(c.RuleError,c.place,a,p["confirmation_id"])
    def test_lifecycle(self):
        u=self.u();c.mutate(u,self.pick(u),1);o=c.place(u,c.preview(u)["confirmation_id"])
        self.assertEqual(c.cancel(u,o["order_id"])["status"],"CANCELLED")
        c.mutate(u,self.pick(u),1);o=c.place(u,c.preview(u)["confirmation_id"])
        with c.tx() as db:db.execute("UPDATE orders SET created=? WHERE id=?",(time.time()-1000,o["order_id"]))
        self.assertEqual(c.track(u,o["order_id"])["status"],"DELIVERED");self.assertRaises(c.RuleError,c.cancel,u,o["order_id"])
if __name__=="__main__":unittest.main()
