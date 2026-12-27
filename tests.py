"""Offline tests on synthetic prices. Run: python tests.py"""
import re, tempfile, unittest
from datetime import date, timedelta
from pathlib import Path
from tripwatch import App, Fake, DataError, HERE
from webui import Backend, Problem
import contextlib, io, os, shutil, subprocess, unittest.mock
T0 = date(2027, 1, 4)

class T(unittest.TestCase):
    def setUp(self): self.t = tempfile.TemporaryDirectory()
    def tearDown(self): self.a.db.c.close(); self.t.cleanup()
    def app(self, src, day=T0):
        if hasattr(self, "a"): self.a.db.c.close()
        self.a = App(src, self.t.name, day); return self.a
    def ba(self, src, **k):
        a = self.app(src); a.add("Cape Town", "long-weekend", "business-flights", long_haul=True, **k); return a

    def test_deal_found_once_and_slow_itinerary_ignored(self):
        al, pr = self.ba(Fake(["2027-04-15"])).scan()
        self.assertEqual((len(al), pr), (1, [])); self.assertEqual(al[0][1]["out"], "2027-04-15")
        self.assertIn("Demo Air", al[0][2][0])
    def test_season_edges_not_flagged(self):
        a = self.ba(Fake()); a.scan(); a.watches[0]["min_discount"] = .1
        self.assertEqual([x["out"] for x in a.assess(a.watches[0]) if x["hit"]], [])
        for i in range(1, 7): a = self.app(Fake(), T0 + timedelta(7 * i)); a.scan()
        a.watches[0]["min_discount"] = .12; self.assertEqual([x["out"] for x in a.assess(a.watches[0]) if x["hit"]], [])
    def test_scans_never_edit_your_list(self):
        a = self.ba(Fake()); b = a.wfile.read_text(); a.scan(); self.assertEqual(a.wfile.read_text(), b); self.assertTrue(a.rfile.exists())
    def test_own_threshold_and_frequency(self):
        a = self.ba(Fake(["2027-04-15"]), min_discount=.5, every_days=1); self.assertEqual(a.scan()[0], [])
        self.assertAlmostEqual(a.monthly(), a.cost(a.watches[0]) * 30.4)
    @unittest.skipUnless(shutil.which("git") and os.name != "nt", "needs git")
    def test_page_syncs_through_git(self):
        self.app(Fake()); t = Path(self.t.name); r, me, gh = t / "r.git", t / "me", t / "gh"
        g = lambda *c, d=t: subprocess.run(["git", *c], cwd=d, check=True, capture_output=True, text=True).stdout
        ident = lambda d: (g("config", "user.name", "t", d=d), g("config", "user.email", "t@example.com", d=d))
        g("init", "-q", "--bare", "-b", "main", str(r)); g("clone", "-q", str(r), str(me)); ident(me)
        App(None, me).db.c.close(); shutil.copy(HERE / ".gitignore", me); g("add", ".", d=me); g("commit", "-qm", "i", d=me); g("push", "-q", "origin", "HEAD:main", d=me); g("branch", "-u", "origin/main", d=me)
        self.assertFalse(Backend(root=me).connected)                 # not confirmed private: nothing may be pushed
        be, sent = Backend(root=me, private=True), []; real = be.run
        be.run = lambda *c, **k: sent.append(c) or (0, "") if c[0] == "gh" else real(*c, **k)
        self.assertTrue(be.connected); be.add(dict(destination="Kyoto", trip="one-week", category="economy-flights")); self.assertEqual(sent[0][:3], ("gh", "workflow", "run"))
        g("clone", "-q", str(r), str(gh)); ident(gh); s = App(Fake(), gh); self.assertEqual(s.scan()[1], []); s.db.c.close()   # the scheduled scan
        be.add(dict(destination="Porto", trip="weekend", category="economy-flights"))                                        # while it is running
        g("add", "-f", "resolved.json", "prices.sqlite", d=gh); g("commit", "-qm", "s", d=gh); g("pull", "-q", "--rebase", d=gh); g("push", "-q", d=gh)
        be.pull(True); st = be.state(); self.assertEqual([bool(w["prices"]) for w in st["watches"]], [True, False]); self.assertEqual(st["sync_error"], "")
        be.change(dict(id=st["watches"][0]["id"], action="pause")); self.assertIn("paused", g("show", "main:watches.json", d=r)); self.assertEqual(g("status", "--porcelain", d=me), "")
    def test_public_repository_never_receives_trips(self):
        self.app(Fake()); t = Path(self.t.name); (t / ".git").mkdir(); calls = []
        class B(Backend):
            def run(self, *c, check=True):
                calls.append(c); return (0, {"git": "https://github.com/dom/tripwatch.git", "gh": answer}[c[0]])
        for answer, want in (("true", True), ("false", False), ("", False)): self.assertEqual(B(root=t).connected, want)
        calls.clear(); be = B(root=t); be.scan = lambda b: dict(message="")
        be.add(dict(destination="Lima", trip="weekend", category="economy-flights")); self.assertEqual([c for c in calls if c[:2] in (("git", "add"), ("git", "push"), ("git", "commit"))], [])
    def test_page_shows_only_live_alerts(self):
        self.ba(Fake(["2027-04-15"])).scan(); x = dict(watch="w", out="2027-04-15", total=100, normal=200)
        w = lambda p, s="active", h=True: [dict(id="w", status=s, prices=[dict(out="2027-04-15", total=p, hit=h)])]
        self.assertEqual([len(Backend.current([x, x], w(p))) for p in (100, 150)], [1, 0]); self.assertEqual(Backend.current([x], w(100, "paused")) + Backend.current([x], w(100, h=False)), [])
    def test_target_price(self):
        a = self.ba(Fake(), target_price=3100); al, _ = a.scan()                    # not a deal, but under the named price
        self.assertEqual(len(al), 1); self.assertTrue(al[0][1]["target"] and not al[0][1]["cheap"]); self.assertIn("target", al[0][2][0])
        self.assertEqual(al[0][1]["total"], min(x["total"] for x in a.assess(a.watches[0])))
        a = self.app(Fake(), T0 + timedelta(7)); self.assertEqual(a.scan()[0], [])  # still under: no repeat
        a = self.app(Fake(level=.9), T0 + timedelta(14)); self.assertEqual(len(a.scan()[0]), 1)
    def test_alert_settings_can_be_changed(self):
        from tripwatch import set_alerts
        a = self.ba(Fake(["2027-04-15"]), min_discount=.5); self.assertEqual(a.scan()[0], []); a.db.c.close()
        be = Backend(root=self.t.name); i = a.watches[0]["id"]; st = lambda: be.state()["watches"][0]
        def hits():
            b = App(None, self.t.name, T0); r = sorted({x["out"] for x in b.latest(b.watches[0], T0.isoformat()) if x["hit"]}); b.db.c.close(); return r
        self.assertEqual(hits(), []); be.change(dict(id=i, action="alerts", min_discount=.3, min_saving="0")); self.assertEqual(hits(), ["2027-04-15"])
        self.assertEqual((st()["rules"]["min_discount"], st()["rules"]["min_saving"]), (.3, 0))                    # zero is a real setting
        be.change(dict(id=i, action="alerts", min_discount=None, min_saving="", target_price="")); self.assertEqual(st()["rules"]["min_discount"], .25)
        self.assertEqual(st()["rules"]["min_saving"], 300); self.assertNotIn("min_discount", (Path(self.t.name) / "watches.json").read_text())
        for bad in (dict(min_discount=2), dict(min_saving=-5), dict(target_only=True)):
            with self.assertRaises(SystemExit): be.change(dict(id=i, action="alerts", **bad))
        w = dict(a.watches[0], min_discount=.4, min_saving=10.0); set_alerts(w, min_discount=.2); self.assertEqual((w["min_discount"], w["min_saving"]), (.2, 10.0))
        self.a = App(Fake(), self.t.name, T0); self.assertEqual(self.a.add("X", "weekend", "economy-flights", min_saving=0)["min_saving"], 0)
    def test_airline_names_and_codes(self):
        self.app(Fake())
        from tripwatch import parse_airlines as p
        for t, want in (("BA", ["BA"]), ("british airways (BA), iberia", ["BA", "IB"]), ("oneworld", ["ONEWORLD"]), ("Star Alliance", ["STAR_ALLIANCE"]), ("a3; zz", ["A3", "ZZ"]), ("", []), ("Any airline", []), (None, [])):
            self.assertEqual(p(t), want)
        for bad in ("Britsh", "oneworld, BA", "42"): self.assertRaises(SystemExit, p, bad)
    def test_airline_filter_reaches_every_flight_search(self):
        seen = []
        class Spy(Fake):
            def get(self, **q): seen.append(q); return super().get(**q)
        a = self.app(Spy(["2027-04-15"])); add = lambda **k: a.add("Cape Town", "long-weekend", "business-flights", long_haul=True, **k)
        add(airlines="oneworld"); add(); self.assertRaises(SystemExit, add, airlines="oneworld"); al, pr = a.scan(); self.assertEqual((len(al), pr), (2, []))
        for e in ("google_flights_calendar", "google_flights"):
            self.assertEqual({q.get("include_airlines") for q in seen if q["engine"] == e}, {"ONEWORLD", None})
        best = lambda w: a.assess(w)[0]["total"]; self.assertEqual(best(a.watches[0]) - best(a.watches[1]), 40)      # histories kept apart
        self.assertIn("oneworld", a.watches[0]["id"]); self.assertRaises(SystemExit, a.add, "Lima", "weekend", "hotel-5-star", airlines="BA")
    def test_group_is_all_or_nothing_and_emails_separately(self):
        a = self.app(Fake(["2027-04-16"])); names = lambda: [w["destination"] for w in a.watches]
        many = lambda d, **k: a.add_many(d, "weekend", "economy-flights", **k)
        self.assertRaises(SystemExit, many, ["Rome", "Porto"]); many(["Lima"]); self.assertRaises(SystemExit, many, ["Rome", "Lima"], group="G"); self.assertEqual(names(), ["Lima"])
        many(["Rome", " rome ", "Porto", ""], group="Spring  weekend"); many(["Oslo"], group="spring weekend"); self.assertEqual(names(), ["Lima", "Rome", "Porto", "Oslo"])
        self.assertEqual({w.get("group") for w in a.watches}, {None, "Spring weekend"})
        a.src.get = (lambda g: lambda **p: g(**p) if p["engine"] != "google_flights" else {"best_flights": [{"price": a.src.fare(p["outbound_date"], 1), "total_duration": 120, "flights": [{"airline": "Demo Air"}]}]})(a.src.get)
        al, pr = a.scan(); self.assertEqual((len(al), pr), (4, [])); mails = a.db.mail(T0, "alert"); self.assertEqual(len(mails), 2)
        self.assertTrue(mails[0][1].startswith("Spring weekend: ")); self.assertNotIn("Lima", mails[0][2]); self.assertIn("Lima", mails[1][2]); self.assertNotIn("Rome", mails[1][2])
        s = a.db.mail(T0, "summary")[0]; self.assertIn("## Spring weekend", s[2]); self.assertIn("| Rome | £", s[2]); self.assertIn("Spring weekend: ", s[1])
    def test_page_changes_a_whole_group_or_nothing(self):
        self.app(Fake()); be = Backend(root=self.t.name); be.scan = lambda b: dict(message="")
        self.assertIn("Rome and Porto in G", be.add(dict(destinations=["Rome", "Porto"], group="G", trip="weekend", category="economy-flights"))["message"])
        ws = lambda: be.state()["watches"]; ids = [w["id"] for w in ws()]
        be.change(dict(ids=ids, action="alerts", target_price="90", group="H")); self.assertEqual([(w["target_price"], w["group"]) for w in ws()], [(90, "H")] * 2)
        with self.assertRaises(SystemExit): be.change(dict(ids=ids, action="alerts", target_price="-1", group="Z"))
        self.assertEqual([w["group"] for w in ws()], ["H", "H"]); be.change(dict(ids=ids[:1], action="alerts", group="")); self.assertEqual([w["group"] for w in ws()], [None, "H"])
        self.assertEqual(be.preview(dict(destinations=["A", "B", "C"], trip="weekend", category="economy-flights"))["monthly"], 3 * ws()[0]["monthly"])
        be.change(dict(ids=ids, action="remove")); self.assertEqual(ws(), [])
    def test_target_only_ignores_discounts(self):
        self.assertEqual(self.ba(Fake(["2027-04-15"]), target_price=500, target_only=True).scan()[0], [])
        self.assertRaises(SystemExit, self.a.add, "X", "weekend", "economy-flights", target_only=True)
    def test_deal_alert_does_not_hide_target(self):
        self.ba(Fake(["2027-04-15"])).scan(); a = self.app(Fake(["2027-04-15"], level=.98), T0 + timedelta(7)); a.watches[0]["target_price"] = 2000
        self.assertEqual(len(a.scan()[0]), 1)
    def test_narrow_window_still_has_a_normal(self):
        a = self.app(Fake(["2027-05-14"])); a.add("Lima", "one-week", "economy-flights", **{"from": "2027-05-01", "to": "2027-05-31"}); al, pr = a.scan()
        self.assertEqual(pr, []); self.assertEqual([x[1]["out"] for x in al], ["2027-05-14"])
        self.assertTrue(all("2027-05-01" <= x["out"] <= "2027-05-31" and x["normal"] for x in a.assess(a.watches[0])))
    def test_weekly_summary(self):
        a = self.ba(Fake(), target_price=2000); a.scan(); get = lambda: self.a.db.mail(T0, "summary")
        self.assertEqual(len(get()), 1); self.assertIn("to go", get()[0][2])        # first run proves the email works
        for i in range(1, 6): self.app(Fake(), T0 + timedelta(i)).scan()
        self.assertEqual(len(get()), 1); self.app(Fake(level=.95), T0 + timedelta(7)).scan(); self.assertEqual(len(get()), 2)   # Monday: Sunday's was missed
        self.assertIn("down £", get()[1][2]); self.app(Fake(), T0 + timedelta(13)).scan(); self.assertEqual(len(get()), 3)
    @unittest.skipIf(os.name == "nt", "needs a shell")
    def test_failed_email_is_retried_not_lost(self):
        a = self.ba(Fake(["2027-04-15"])); a.scan(); d = Path(self.t.name) / "bin"; d.mkdir(); gh = d / "gh"; log = d / "log"
        env = dict(PATH=f"{d}:{os.environ['PATH']}", GITHUB_REPOSITORY_OWNER="dom")
        with unittest.mock.patch.dict(os.environ, env), contextlib.redirect_stderr(io.StringIO()):
            gh.write_text("#!/bin/sh\nexit 1\n"); gh.chmod(0o755); self.assertEqual(a.send(), 2)
            gh.write_text(f'#!/bin/sh\necho "$4" >> {log}\ncat > /dev/null\n'); self.assertEqual(a.send(), 0); self.assertEqual(a.send(), 0)
        self.assertEqual(len(log.read_text().splitlines()), 2)
    def test_no_deal_no_alert_and_season_not_flagged(self): self.assertEqual(self.ba(Fake()).scan()[0], [])
    def test_wrong_weekday_ignored(self): self.assertEqual(self.ba(Fake(["2027-04-13"])).scan()[0], [])   # Tuesday
    def test_vanished_price_rejected(self):
        a = self.ba(Fake(["2027-04-15"], live=1.6)); self.assertEqual(a.scan()[0], [])
        self.assertEqual(a.db.c.execute("select count(*) from rejected").fetchone()[0], 1)
    def test_no_repeat_unless_cheaper(self):
        self.ba(Fake(["2027-04-15"])).scan()
        self.assertEqual(self.app(Fake(["2027-04-15"]), T0 + timedelta(7)).scan()[0], [])
        self.assertEqual(len(self.app(Fake(["2027-04-15"], level=.9), T0 + timedelta(14)).scan()[0]), 1)
    def test_sale_across_all_dates_needs_history(self):
        a = self.ba(Fake(level=.7)); self.assertEqual(a.scan()[0], [])          # provisional: blind to it
        a.db.c.executescript("delete from obs; delete from scans; delete from fetched;")
        for i in range(6): self.app(Fake(), T0 + timedelta(7 * i)).scan()
        al, _ = self.app(Fake(level=.7), T0 + timedelta(42)).scan()
        self.assertTrue(al); self.assertEqual(al[0][1]["kind"], "established")
    def test_only_scanned_when_due(self):
        self.ba(Fake()).scan(); f = Fake(); self.app(f, T0 + timedelta(3)).scan(); self.assertEqual(f.n, 0)
    def test_budget_cap_is_hard_and_reported(self):
        a = self.ba(Fake()); a.s["monthly_call_cap"] = 2; _, pr = a.scan()
        self.assertEqual(a.src.n, 2); self.assertIn("cap", pr[0][1])
    def test_source_failure_is_loud(self):
        class Bad(Fake):
            def get(self, **p): raise DataError("down")
        self.assertEqual(self.ba(Bad()).scan()[1][0][1], "down")
    def test_same_route_shared_between_watches(self):
        f = Fake(); a = self.ba(f); n = a.cost(a.watches[0]); a.add("Cape Town", "long-weekend", "luxury-trip", long_haul=True); a.scan()
        self.assertEqual(sum(1 for (e,) in a.db.c.execute("select engine from calls") if e == "google_flights_calendar"), n)
    def test_combined_total_and_overnight_checkin(self):
        a = self.app(Fake()); a.add("Cape Town", "long-weekend", "luxury-trip", long_haul=True, travellers=2); a.scan(); w = a.watches[0]
        s, o, b, tot = a.totals(w)["Hotel 0"][0]; i, c = a.stay(w, o, b)
        self.assertEqual((i - date.fromisoformat(o)).days, 1)
        night = dict(a.db.c.execute("select d1,price from obs where series like 'H|t0|%'"))
        want = a.src.fare(o, 3) + sum(night[(i + timedelta(k)).isoformat()] for k in range((c - i).days)) / 2
        self.assertAlmostEqual(tot, want)
    def test_hotel_only(self):
        a = self.app(Fake()); a.add("Kyoto", "one-week", "hotel-5-star"); self.assertEqual(a.scan(), ([], [])); self.assertEqual(len(a.watches[0]["hotels"]), 3)
    def test_every_preset_pair_runs(self):
        a = self.app(Fake()); a.s["monthly_call_cap"] = 10**6
        for t in a.trips:
            for c in a.cats: a.add("X", t, c)
        # Fake flights take c. 17h, so short-haul limits may reject deals, but nothing should error
        self.assertEqual(a.scan()[1], [])
    def test_bad_input_and_duplicates(self):
        a = self.ba(Fake())
        for args in (("X", "nope", "business-flights"), ("X", "weekend", "nope")): self.assertRaises(SystemExit, a.add, *args)
        self.assertRaises(SystemExit, a.add, "Cape Town", "long-weekend", "business-flights", long_haul=True)
        self.assertRaises(SystemExit, a.add, "X", "weekend", "economy-flights", **{"from": "2026-01-01", "to": "2026-02-01"})
    def test_form_matches_presets(self):
        a = self.app(Fake()); y = (HERE / ".github/workflows/watch.yml").read_text()
        for k, d in (("trip", a.trips), ("category", a.cats)):
            self.assertEqual(set(re.search(rf"\n      {k}:.*options: \[(.*?)\]", y)[1].split(", ")), set(d))
if __name__ == "__main__": unittest.main()
