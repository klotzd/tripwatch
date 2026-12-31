"""Offline tests on synthetic prices. Run: python tests.py"""
import re, tempfile, unittest
from datetime import date, timedelta
from pathlib import Path
from tripwatch import App, Fake, DataError, HERE
from tripwatch import parse_airlines
from webui import Backend, Problem
import contextlib, io, json, os, shutil, sys, subprocess, threading, unittest.mock, urllib.error, urllib.request
T0 = date(2027, 1, 4)

class Stepped(Fake):
    """One fixed fare on most dates for the exact request, nothing before May, and cheaper flights with other airlines or a stop."""
    def __init__(self, fare=3000, wide=2000, **k): super().__init__(**k); self.f, self.w, self.log = fare, wide, []
    def get(self, **p):
        out = super().get(**p); exact = "include_airlines" in p or p.get("stops") == 1
        if p["engine"].startswith("google_flights") and "autocomplete" not in p["engine"]: self.log.append((p["engine"], exact))
        if p["engine"] == "google_flights_calendar":
            for q in out["prices"]:
                early = q["outbound_date"] < "2027-05-01"; dear = "2027-10-01" <= q["outbound_date"]
                q["price"] = (None if early or not self.f else self.f * 2 if dear else self.f) if exact else self.w
        if p["engine"] == "google_flights" and not exact:
            leg = lambda *a: [{"airline": x} for x in a]
            return {"best_flights": [dict(price=self.w, total_duration=1100, flights=leg("Demo Air", "Other Air")), dict(price=self.w + 90, total_duration=1100, flights=leg("Demo Air", "Other Air")),
                                     dict(price=self.w - 500, total_duration=2400, flights=leg("Slow Air", "Slow Air")), dict(price=self.w + 300, total_duration=800, flights=leg("Direct Air")), dict(price=None, total_duration=800, flights=leg("X"))]}
        return out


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
        be.change(dict(ids=ids, action="alerts", min_discount=.3, min_saving="10")); self.assertEqual([(w["min_discount"], w["min_saving"]) for w in ws()], [(.3, 10)] * 2)
        with self.assertRaises(SystemExit): be.change(dict(ids=ids, action="alerts", min_discount=.4, min_saving="-1"))
        self.assertEqual([(w["min_discount"], w["min_saving"], w["group"]) for w in ws()], [(.3, 10, "G")] * 2); be.change(dict(ids=ids[:1], action="alerts", group="")); self.assertEqual([w["group"] for w in ws()], [None, "G"])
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
        self.assertEqual(a.db.c.execute("select distinct d1 from rejected").fetchall(), [("2027-04-15",)])   # both trip lengths tried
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
    def test_search_added_again_is_scanned_and_can_alert(self):
        self.ba(Fake(["2027-04-15"])).scan(); a = self.app(Fake(["2027-04-15"]), T0 + timedelta(1)); old = a.watches.pop()["id"]; a.save()
        w = a.add("Cape Town", "long-weekend", "business-flights", long_haul=True); self.assertNotEqual(w["id"], old)
        al, pr = a.scan(); self.assertEqual((len(al), pr), (1, [])); self.assertGreater(a.src.n, 0)
    def test_scan_now_fetches_again_and_drops_sold_out_dates(self):
        a = self.ba(Fake()); w = a.watches[0]; a.scan(); n = a.cost(w); count = lambda: self.a.db.c.execute("select count(*) from obs where d1='2027-04-15'").fetchone()[0]
        self.assertEqual(count(), 2); a = self.app(Fake(level=.9)); real = a.src.get; low = lambda: min(x["total"] for x in a.assess(a.watches[0])); before = low()
        a.src.get = lambda **p: {k: [q for q in v if q.get("outbound_date") != "2027-04-15"] if k == "prices" else v for k, v in real(**p).items()}
        a.scan(a.watches[0]["id"]); self.assertEqual(a.src.n, n); self.assertEqual(count(), 0); self.assertLess(low(), before)
        b = self.app(Fake()); b.scan(b.watches[0]["id"], fresh=False); self.assertEqual(b.src.n, 0)               # adding a search reuses today's prices
    def test_hotel_refetch_keeps_dates_outside_its_window(self):
        a = self.app(Fake()); add = lambda **k: a.add("Kyoto", "weekend", "hotel-5-star", **k); add(); add(**{"from": "2027-05-01", "to": "2027-05-31"}); a.scan()
        count = lambda: a.db.c.execute("select count(*) from obs").fetchone()[0]; n = count(); a.fetched.clear(); a.scan(a.watches[1]["id"]); self.assertEqual(count(), n)
    def test_every_watch_can_alert_in_one_scan(self):
        a = self.app(Fake()); a.add_many([f"C{i}" for i in range(8)], "long-weekend", "business-flights", group="G", long_haul=True, target_price=9000)
        self.assertEqual(len({w["id"] for w, _, _ in a.scan()[0]}), 8)
    def test_failed_check_does_not_hide_the_neighbours(self):
        class Gone(Fake):
            bad, asked = (), 0
            def get(self, **p):
                self.asked += p["engine"] == "google_flights"
                return {"best_flights": []} if p["engine"] == "google_flights" and (self.bad == "all" or p["outbound_date"] in self.bad) else super().get(**p)
        f = Gone(["2027-04-15", "2027-04-16", "2027-06-10"]); f.bad = ["2027-04-16"]; al, pr = self.ba(f).scan()
        self.assertEqual((sorted(x["out"] for _, x, _ in al), pr), (["2027-04-15", "2027-06-10"], []))
        f = Gone(); f.bad = "all"; a = self.app(f); a.add("Lima", "long-weekend", "business-flights", long_haul=True, target_price=9000)
        self.assertEqual(a.scan()[0], []); self.assertEqual(f.asked, a.s["max_checks_per_watch"])                 # and the cost stays bounded
    @unittest.skipUnless(shutil.which("git") and shutil.which("bash") and os.name != "nt", "needs git and bash")
    def test_simultaneous_edits_and_a_scan_all_survive(self):
        self.app(Fake()); t = Path(self.t.name); r, first, towns = t / "r.git", t / "first", ["Lima", "Oslo", "Porto", "Rome"]
        env = {**os.environ, "GITHUB_ACTIONS": "true", "GITHUB_REF_NAME": "main", "GITHUB_REPOSITORY_OWNER": "dom", "PATH": f"{t}:{os.environ['PATH']}"}
        g = lambda *c, d=t: subprocess.run(["git", *c], cwd=d, check=True, capture_output=True, text=True).stdout
        for name, body in (("gh", "cat > /dev/null"), ("python", f'exec "{sys.executable}" "$@"')): (t / name).write_text(f"#!/bin/sh\n{body}\n"); (t / name).chmod(0o755)
        g("init", "-q", "--bare", "-b", "main", str(r)); g("clone", "-q", str(r), str(first))
        for f in ("tripwatch.py", "presets.toml", "edit.sh", "save.sh", ".gitignore"): shutil.copy(HERE / f, first)
        g("add", ".", d=first); g("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "i", d=first); g("push", "-q", "origin", "HEAD:main", d=first)
        for n in ("scan", *towns): g("clone", "-q", str(r), n)
        s = App(Fake(), t / "scan"); s.add("Kyoto", "weekend", "economy-flights"); s.scan(); s.db.c.close(); (t / "scan" / "watches.json").unlink()      # results only
        start = lambda d, *c: subprocess.Popen(["bash", *c], cwd=t / d, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        ps = [start(n, "edit.sh", "python", "tripwatch.py", "add", "--trip", "weekend", "--category", "economy-flights", "--", n) for n in towns] + [start("scan", "save.sh")]
        self.assertEqual([p.wait(120) for p in ps], [0] * 5); self.assertEqual(sorted(w["destination"] for w in json.loads(g("show", "main:watches.json", d=r))), towns)
        self.assertIn("prices.sqlite", g("ls-tree", "--name-only", "main", d=r))
        self.assertEqual(subprocess.run(["bash", "edit.sh", "true"], cwd=t / "Rome", env={**env, "GITHUB_ACTIONS": ""}, capture_output=True).returncode, 1)   # never on your own computer
    def test_bad_supplier_replies_never_alert_and_never_stop_other_watches(self):
        flight = dict(price=100, total_duration=600, flights=[{"airline": "X"}]); day = "2027-04-15"
        bad = [{k: v for k, v in flight.items() if k != "total_duration"}, {**flight, "total_duration": "600"}, {**flight, "total_duration": 0}, {**flight, "flights": []},
               {**flight, "price": -5}, {**flight, "price": float("nan")}, {**flight, "price": "100"}, {**flight, "flights": [{}] * 3}, "text"]
        for i, b in enumerate(bad):
            f = Fake([day]); g = f.get; f.get = lambda **p: {"best_flights": [b]} if p["engine"] == "google_flights" else g(**p)
            a = self.app(f); a.add(f"C{i}", "long-weekend", "business-flights", long_haul=True); self.assertEqual(a.scan(), ([], []), b)
            self.assertTrue(a.db.c.execute("select 1 from rejected where watch=?", (a.watches[-1]["id"],)).fetchone())
        for i, reply in enumerate(({}, {"prices": None}, {"prices": [{"price": 5, "return_date": "x"}]}, {"prices": ["a", 3]}, {"prices": [{"outbound_date": day, "return_date": "2027-04-19", "price": "£9"}]})):
            f = Fake([day]); g = f.get; f.get = lambda **p: reply if p["engine"] == "google_flights_calendar" and "tokyo" in p["arrival_id"] else g(**p)
            a = self.app(f, T0 + timedelta(i + 1)); a.watches.clear()
            t, l = a.add_many(["Tokyo", "Lima"], "long-weekend", "business-flights", group="G", long_haul=True); al, pr = a.scan()
            self.assertEqual(([w["id"] for w, _, _ in al], [p[0] for p in pr]), ([l["id"]], [t["id"]])); self.assertIn("could not be read", pr[0][1])
    def test_alert_survives_a_crash_and_is_sent_once(self):
        a = self.app(Fake(["2027-04-15"])); a.add("Lima", "long-weekend", "business-flights", long_haul=True); a.add("Oslo", "long-weekend", "business-flights", long_haul=True)
        real = a.assess
        def crash(w):
            if w["destination"] == "Oslo": raise KeyboardInterrupt       # as when the machine is stopped
            return real(w)
        a.assess = crash; self.assertRaises(KeyboardInterrupt, a.scan)
        a = self.app(Fake()); self.assertEqual((a.db.c.execute("select count(*) from alerts").fetchone()[0], a.db.mail(T0, "alert")), (1, []))
        with unittest.mock.patch.dict(os.environ, GITHUB_REPOSITORY_OWNER="dom"), unittest.mock.patch("tripwatch.subprocess.run", return_value=unittest.mock.Mock(returncode=0)) as run: self.assertEqual((a.send(), a.send()), (0, 0))
        self.assertEqual(run.call_count, 1); self.assertIn("Lima", run.call_args.args[0][4]); self.assertEqual(len(a.db.mail(T0, "alert")), 1)
    def test_unexpected_error_in_one_watch_is_reported_and_isolated(self):
        a = self.app(Fake(["2027-04-15"])); a.add_many(["Oslo", "Lima"], "long-weekend", "business-flights", group="G", long_haul=True); real = a.assess
        a.assess = lambda w: 1 / 0 if w["destination"] == "Oslo" else real(w); al, pr = a.scan()
        self.assertEqual(len(al), 1); self.assertIn("ZeroDivisionError", pr[0][1]); self.assertEqual(len(a.db.mail(T0, "alert")), 1)
    def test_empty_refresh_clears_prices_but_a_failed_one_keeps_them(self):
        self.ba(Fake()).scan(); count = lambda: self.a.db.c.execute("select count(*) from obs").fetchone()[0]; n = count()
        def source(reply):
            f = Fake(); g = f.get
            def get(**p):
                if "calendar" not in p["engine"]: return g(**p)
                if isinstance(reply, Exception): raise reply
                return reply
            f.get = get; return f
        for bad in (DataError("down"), {"oops": 1}):
            a = self.app(source(bad)); self.assertEqual(len(a.scan(a.watches[0]["id"])[1]), 1); self.assertEqual(count(), n)
        for empty in ({"prices": []}, {"error": "Google hasn't returned any results for this query."}):
            a = self.app(source(empty)); self.assertIn("no prices were returned", a.scan(a.watches[0]["id"])[1][0][1]); self.assertEqual(count(), 0)
            self.assertEqual(a.latest(a.watches[0], T0.isoformat()), []); a = self.app(Fake()); a.scan(a.watches[0]["id"]); self.assertEqual(count(), n)
    def test_live_checks_and_scan_now_skip_the_suppliers_cache(self):
        seen = []
        class Spy(Fake):
            def get(self, **q): seen.append((q["engine"], q.get("no_cache"))); return super().get(**q)
        a = self.app(Spy(["2027-04-15"])); a.add("Lima", "long-weekend", "luxury-trip", long_haul=True); a.scan(); self.assertEqual({q for q in seen if "calendar" in q[0]}, {("google_flights_calendar", None), ("google_hotels_price_calendar", None)})
        self.assertIn(("google_flights", "true"), seen); self.assertIn(("google_hotels", "true"), seen); seen.clear()
        a = self.app(Spy()); a.scan(a.watches[0]["id"]); self.assertEqual({c for e, c in seen if "calendar" in e}, {"true"})
    def test_target_is_announced_once_even_when_dates_are_also_deals(self):
        a = self.ba(Fake(["2027-04-15", "2027-06-17"]), target_price=4000); al, _ = a.scan()
        self.assertEqual([(x["out"], x["target"]) for _, x, _ in al], [("2027-04-15", True), ("2027-06-17", False)])
        self.assertEqual([("target" in a.headline(w, x)) for w, x, _ in al], [True, False])
    def test_dates_that_no_trip_fits_are_refused_before_any_lookup(self):
        a = self.app(Fake()); tue = {"from": "2027-02-09", "to": "2027-02-09"}
        with self.assertRaises(SystemExit) as e: a.add("Oslo", "long-weekend", "business-flights", long_haul=True, **tue)
        self.assertIn("Wed or Thu or Fri", str(e.exception)); self.assertEqual((a.watches, a.src.n), ([], 0))
        a.add("Oslo", "long-weekend", "business-flights", long_haul=True, **{"from": "2027-02-09", "to": "2027-02-14"}); b = self.app(Fake(), date(2027, 2, 3)); b.scan(); self.assertEqual(b.src.n, 0)   # only a weekend is left in the window
        d = date.today() + timedelta(60); d += timedelta((1 - d.weekday()) % 7)
        with self.assertRaises(SystemExit): Backend(root=self.t.name).preview(dict(destination="Oslo", trip="weekend", category="economy-flights", **{"from": d.isoformat(), "to": d.isoformat()}))
    def test_unlike_searches_in_a_group_are_not_ranked(self):
        a = self.app(Fake()); a.add_many(["Rome", "Oslo"], "long-weekend", "business-flights", group="Same", long_haul=True)
        a.add("Lima", "long-weekend", "business-flights", group="Mix", long_haul=True); a.add("Paris", "weekend", "hotel-5-star", group="Mix", travellers=4); a.scan()
        same, mix = a.db.mail(T0, "summary")[0][2].split("## Mix"); self.assertNotIn("not ranked", same); self.assertIn("not ranked", mix); self.assertLess(mix.index("| Lima |"), mix.index("| Paris |"))
        self.assertIn("4 people sharing 2 rooms", mix); self.assertIn("priced for one adult", mix); self.assertIn("Mix: 2 searches", a.db.mail(T0, "summary")[0][1])
        self.assertEqual({w["group"]: w["mixed"] for w in Backend(root=self.t.name).state()["watches"]}, {"Same": False, "Mix": True})
    def test_old_deal_is_marked_stale_after_a_failed_or_missed_scan(self):
        now = date.today(); thu = now + timedelta(100); thu += timedelta((3 - thu.weekday()) % 7); state = lambda: Backend(root=self.t.name).state()["alerts"]
        a = self.app(Fake([thu.isoformat()]), now - timedelta(7)); a.add("Lima", "long-weekend", "business-flights", long_haul=True); a.scan(); self.assertEqual([x["stale"] for x in state()], [""])
        class Bad(Fake):
            def get(self, **p): raise DataError("down")
        self.app(Bad(), now).scan(); self.assertEqual([x["stale"] for x in state()], ["The last scan failed"])
        self.a.db.c.execute("delete from scans where note='down'"); self.a.db.c.execute("update scans set day=?", ((now - timedelta(20)).isoformat(),))
        self.a.db.c.execute("update obs set scanned=?", ((now - timedelta(20)).isoformat(),)); self.a.db.c.commit(); self.assertIn("No scan since", state()[0]["stale"])
    def test_price_coverage_and_long_haul_are_spelled_out(self):
        a = self.app(Fake(["2027-04-15"])); w = a.add("Lima", "long-weekend", "luxury-trip", long_haul=True, travellers=3); al, _ = a.scan(); text = " ".join(al[0][2])
        for want in ("return business flight from London (all airports), priced for one adult", "3 people sharing 2 rooms", "seats for all 3 of you", "2 rooms are free"): self.assertIn(want, text)
        self.assertEqual(a.hint(w), ""); self.assertIn("over 6 hours", a.hint(dict(w, long_haul=False))); self.assertEqual(a.hint(dict(w, trip="one-week", long_haul=False)), "")
    def test_id_is_not_reused_even_before_the_first_scan(self):
        a = self.ba(Fake()); old = a.watches.pop()["id"]; a.save(); self.assertNotEqual(a.add("Cape Town", "long-weekend", "business-flights", long_haul=True)["id"], old)
    def test_changing_the_home_airport_looks_the_city_up_again(self):
        a = self.ba(Fake()); a.scan(); self.assertEqual(self.app(Fake()).watches[0]["origin_id"], "/m/04jpl"); a = self.a; a.s["origin"] = "Madrid"; self.assertNotIn(a.rkey(a.watches[0]), a.found)
    @unittest.skipUnless(shutil.which("git") and os.name != "nt", "needs git")
    def test_trips_only_ever_go_to_the_checked_repository(self):
        self.app(Fake()); t = Path(self.t.name); me = t / "me"; g = lambda *c, d=me: subprocess.run(["git", *c], cwd=d, check=True, capture_output=True, text=True).stdout
        for r in ("private", "public"): g("init", "-q", "--bare", "-b", "main", str(t / r), d=t)
        g("clone", "-q", str(t / "private"), "me", d=t); g("config", "user.name", "t"); g("config", "user.email", "t@example.com"); shutil.copy(HERE / ".gitignore", me); g("add", "."); g("commit", "-qm", "i")
        g("remote", "add", "public", str(t / "public")); g("push", "-q", "-u", "origin", "HEAD:main"); g("push", "-q", "public", "HEAD:main")
        be = Backend(root=me, private=True); be.scan = lambda b: dict(message=""); add = lambda d: be.add(dict(destination=d, trip="weekend", category="economy-flights")); held = lambda r: "watches.json" in g("ls-tree", "--name-only", "main", d=t / r)
        g("config", "remote.pushDefault", "public"); g("config", "push.default", "current"); g("config", "branch.main.pushRemote", "public"); add("Lima"); self.assertEqual((held("private"), held("public")), (True, False))
        g("remote", "set-url", "--push", "origin", str(t / "public")); self.assertRaises(Problem, add, "Oslo"); g("remote", "set-url", "--delete", "--push", "origin", ".*"); g("remote", "set-url", "--add", "--push", "origin", str(t / "private")); g("remote", "set-url", "--add", "--push", "origin", str(t / "public")); self.assertRaises(Problem, add, "Oslo")
        g("remote", "set-url", "--delete", "--push", "origin", ".*public"); be.told = False; self.assertRaises(Problem, add, "Rome")                       # made public since the page started
        self.assertFalse(held("public")); self.assertNotIn("Rome", g("show", "main:watches.json", d=t / "private"))
        from webui import slug
        self.assertEqual([slug(u) for u in ("https://github.com/a/b.git", "git@github.com:a/b", "https://evil.com/github.com/a/b", "https://github.com.evil.com/a/b")], ["a/b", "a/b", None, None])
    @unittest.skipUnless(shutil.which("git") and shutil.which("bash") and os.name != "nt", "needs git and bash")
    def test_nothing_is_emailed_until_the_results_are_saved(self):
        self.app(Fake()); t = Path(self.t.name); me = t / "me"; log = t / "log"; env = {**os.environ, "GITHUB_REPOSITORY_OWNER": "dom", "PATH": f"{t}:{os.environ['PATH']}"}
        g = lambda *c, d=me: subprocess.run(["git", *c], cwd=d, check=True, capture_output=True, text=True).stdout
        for name, body in (("gh", f'echo sent >> "{log}"; git -C "{t}/r.git" ls-tree --name-only main >> "{log}"; cat > /dev/null'), ("python", f'exec "{sys.executable}" "$@"'), ("sleep", ":")): (t / name).write_text(f"#!/bin/sh\n{body}\n"); (t / name).chmod(0o755)
        g("init", "-q", "--bare", "-b", "main", str(t / "r.git"), d=t); g("clone", "-q", str(t / "r.git"), "me", d=t)
        for f in ("tripwatch.py", "presets.toml", "save.sh", ".gitignore"): shutil.copy(HERE / f, me)
        g("add", "."); g("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "i"); g("push", "-q", "-u", "origin", "HEAD:main")
        s = App(Fake(), me); s.add("Kyoto", "weekend", "economy-flights"); s.scan(); s.db.c.close(); hook = t / "r.git/hooks/pre-receive"; hook.write_text("#!/bin/sh\nexit 1\n"); hook.chmod(0o755)
        run = lambda: subprocess.run(["bash", "save.sh"], cwd=me, env=env, capture_output=True, text=True).returncode
        self.assertEqual((run(), log.exists()), (1, False)); hook.unlink(); s = App(None, me); s.db.post(date.today(), "alert", "x", "y"); s.db.c.close()
        self.assertEqual(run(), 0); self.assertTrue(log.read_text().startswith("sent")); self.assertIn("prices.sqlite", log.read_text()); n = log.read_text().count("sent"); self.assertEqual((run(), log.read_text().count("sent")), (0, n))
    def test_empty_or_marked_files_open_as_nothing_yet(self):
        self.app(Fake())
        for data in (b"", b"  \r\n", b"[]", b"\xef\xbb\xbf[]"):
            for f in ("watches.json", "resolved.json"): (Path(self.t.name) / f).write_bytes(data if f == "watches.json" else data.replace(b"[]", b"{}"))
            self.assertEqual(Backend(root=self.t.name).state()["watches"], [])
        f = Path(self.t.name) / "watches.json"
        for bad in ('[{"id": ', '{}'):
            f.write_text(bad); be = Backend(root=self.t.name)
            with self.assertRaises(SystemExit) as e: be.state()
            self.assertIn("watches.json", str(e.exception)); self.assertEqual(f.read_text(), bad); self.assertTrue(be.options()["categories"])      # the form still works
    def test_form_options_are_all_accepted(self):
        self.app(Fake()); be = Backend(root=self.t.name); o = be.options(); p = o["places"]
        for t in o["trips"]:
            for c in o["categories"]: self.assertEqual(be.preview(dict(trip=t, category=c["id"], travellers="1", every_days="7", airlines=""))["count"], 1)
        for a in o["airlines"]: self.assertTrue(parse_airlines(a.split(" (")[0]), a)
        self.assertTrue(all(len(x) in (3, 4) and x[0] and all(re.fullmatch("[A-Z0-9]{3}", k) for k in x[2].split(",")) for x in p)); names = [", ".join(filter(None, x[:2])) for x in p]
        self.assertEqual(len(names), len(set(names))); self.assertIn("Lima, Peru", names); self.assertFalse([n for n in names if ";" in n or len(n) > 80])
    def test_page_carries_its_own_choices_and_a_second_copy_moves_aside(self):
        from webui import listen
        self.app(Fake()); be = Backend(root=self.t.name); be.state = lambda: 1 / 0; a, p = listen(be, 8860); b, q = listen(be, p)
        try:
            self.assertNotEqual(p, q); threading.Thread(target=b.serve_forever, daemon=True).start()
            html = urllib.request.urlopen(f"http://127.0.0.1:{q}/").read().decode(); self.assertNotIn("/*OPTIONS*/", html)
            o = json.loads(re.search(r"^const O=(.*?);   //", html, re.M)[1]); self.assertEqual(o, json.loads(json.dumps(be.options()))); b.shutdown()
        finally: a.server_close(); b.server_close()
        self.assertEqual((HERE / "ui.html").read_text("utf-8").count("/*OPTIONS*/null"), 1)
    def lim(self, src, day=T0, **k):
        a = self.app(src, day); a.add("Lima", "long-weekend", "business-flights", long_haul=True, **{"direct": True, "airlines": "oneworld", **k}); return a, a.watches[-1]
    def test_other_options_are_priced_after_exact_requests_and_never_alert(self):
        a, w = self.lim(Stepped(), target_price=2500); a.add("Oslo", "long-weekend", "business-flights", long_haul=True, airlines="BA"); al, pr = a.scan(); self.assertEqual((al, pr), ([], []))
        cal = [e for n, e in a.src.log if "calendar" in n]; self.assertEqual(cal, sorted(cal, reverse=True)); self.assertEqual(len(cal), 16); self.assertEqual(a.src.log.count(("google_flights", False)), 2)
        self.assertEqual(sum(n != "google_flights_autocomplete" for n, in a.db.c.execute("select engine from calls")), sum(map(a.cost, a.watches)))
        o = a.other(w, a.assess(w)); self.assertEqual((o["label"], o["saving"], o["low"]["total"], o["note"]), ("any airline, up to 1 stop", 1000, 2000, ""))
        self.assertEqual([(x["price"], x["airline"], x["stops"]) for x in o["options"]], [(2000, "Demo Air and Other Air", 1), (2300, "Direct Air", 0)])
        self.assertEqual(o["months"][0], ["2027-01", None, 2000]); mail = a.db.mail(T0, "summary")[0][2]; self.assertIn("£1,000 less than your exact request", mail); self.assertIn("Direct Air, direct, £2,300", mail)
        n = a.src.n; a = self.app(a.src); a.scan(); self.assertEqual(a.src.n, n)                                                  # nothing is due, so nothing is looked up again
    def test_a_calendar_price_nobody_can_book_is_not_presented_as_an_offer(self):
        class Long(Stepped):                              # two cheap dates are really a 27-hour flight; the next cheapest is genuine
            real = 2400
            def get(self, **p):
                out = super().get(**p); exact = "include_airlines" in p or p.get("stops") == 1
                if exact: return out
                if p["engine"] == "google_flights_calendar":
                    for q in out["prices"]: q["price"] = {"2027-02-18": 1500, "2027-08-12": 1510, "2027-06-10": 2400}.get(q["outbound_date"], 2700)
                if p["engine"] == "google_flights":
                    d = p["outbound_date"]; leg = [{"airline": "A"}, {"airline": "B"}]
                    return {"best_flights": [dict(price=self.real if d == "2027-06-10" else 2700, total_duration=1000, flights=leg)] + ([dict(price=1500, total_duration=1625, flights=leg)] if d == "2027-02-18" else [])}
                return out
        a, w = self.lim(Long()); a.scan(); o = a.other(w, a.assess(w)); self.assertEqual((o["low"], o["saving"]), (dict(total=2400, out="2027-06-10", back=o["low"]["back"], live=True), 600))
        self.assertIn("shows £1,500 for 18 Feb", o["why"]); self.assertIn("takes 27h05 out, over your limit of 20 hours", o["why"]); self.assertEqual(a.src.log.count(("google_flights", False)), 2)
        text = " ".join(a.notes(w, T0.isoformat(), a.assess(w), o)); self.assertIn("from £2,400", text); self.assertIn("£600 less", text)
        a.watches.clear(); a.save(); f = Long(); f.real = 2900; a, w = self.lim(f, T0 + timedelta(1)); a.scan(w["id"]); o = a.other(w, a.assess(w)); self.assertEqual((o["low"]["total"], o["saving"]), (2700, 300))      # the best live fare wins
        a.db.c.execute("update wider set data=?", (json.dumps(dict(note="", out="2027-02-18", back="2027-02-22", options=[dict(price=2700, airline="A", stops=1, minutes=9)])),)); o = a.other(w, a.assess(w))       # saved by the version before
        self.assertEqual((o["low"]["total"], o["saving"]), (2700, 300)); self.assertIn("no flight within your limits was found", o["why"])
    def test_other_options_fill_in_when_the_exact_request_finds_nothing(self):
        a, w = self.lim(Stepped(fare=0)); al, pr = a.scan(); self.assertIn("no prices were returned", pr[0][1]); o = a.other(w, []); self.assertEqual((o["saving"], len(o["options"])), (None, 2))
        s = Backend(root=self.t.name).state()["watches"][0]; self.assertEqual((s["prices"], s["other"]["low"]["total"]), ([], 2000))
    def test_other_options_are_skipped_when_pointless_unwanted_or_unaffordable(self):
        for k in (dict(direct=False, airlines=""), dict(exact_only=True)): a, w = self.lim(Stepped(), **k); self.assertIsNone(a.wide(w)); self.assertEqual(a.cost(w), a.exact_cost(w)); a.watches.clear(); a.save()
        w = a.add("Rome", "weekend", "economy-flights", direct=True); self.assertIsNone(a.wide(w)); a.watches.clear()                   # weekends are direct only anyway
        self.assertIsNone(a.wide(a.add("Rome", "weekend", "hotel-5-star", direct=True))); a.watches.clear()
        a, w = self.lim(Stepped(wide=3000)); a.scan(); o = a.other(w, a.assess(w)); self.assertEqual((o["saving"], o["options"]), (0, [])); self.assertNotIn(("google_flights", False), a.src.log); a.watches.clear(); a.save()
        a, w = self.lim(Stepped(), T0 + timedelta(1)); a.s["monthly_call_cap"] = a.db.used(a.today) + 5; al, pr = a.scan(w["id"]); self.assertEqual(pr, []); self.assertIn("monthly cap", a.other(w, a.assess(w))["note"])
    def test_a_failure_while_looking_wider_is_not_a_failed_scan(self):
        for i, bad in enumerate((DataError("down"), KeyError("x"))):
            f = Stepped(); g = f.get
            def get(**p):
                if p["engine"] == "google_flights_calendar" and "include_airlines" not in p: raise bad
                return g(**p)
            f.get = get; a, w = self.lim(f, T0 + timedelta(i)); self.assertEqual(a.scan(w["id"])[1], []); self.assertIn("could not be checked", a.other(w, a.assess(w))["note"]); a.watches.clear(); a.save()
    def test_dates_without_prices_are_pointed_out(self):
        a, w = self.lim(Stepped()); a.scan(); xs = a.assess(w); g = a.gaps(w, T0.isoformat(), xs, a.other(w, xs)); self.assertEqual(len(g), 1)
        self.assertIn("from 14 Jan 2027 to 30 Apr 2027. What you asked for may not run then", g[0]); self.assertIn("There are prices with any airline", g[0])
        late = [x for x in xs if x["out"] < "2027-10-20"]; self.assertIn("may not be on sale yet", a.gaps(w, T0.isoformat(), late)[1]); self.assertEqual(a.gaps(w, T0.isoformat(), [x for x in late if not "2027-07-01" < x["out"] < "2027-07-10"][:0]), [])
        b = self.app(Fake()); b.watches.clear(); v = b.add("Cape Town", "long-weekend", "business-flights", long_haul=True); b.scan(v["id"]); self.assertEqual(b.gaps(v, T0.isoformat(), b.assess(v)), [])
    def test_fixed_step_fares_suggest_a_target(self):
        a, w = self.lim(Stepped()); a.scan(); s = a.steps(w, a.assess(w)); self.assertEqual((s["price"], s["need"], s["idea"]), (3000, 2250, 2550)); self.assertGreater(s["n"], s["of"] * .4)
        self.assertEqual(sum(x["cheap"] for x in a.assess(w)), 0); be = Backend(root=self.t.name); be.change(dict(id=w["id"], action="target", target_price=2550)); w = self.app(Stepped(wide=1000)).watches[0]
        self.assertEqual((w["target_price"], w["direct"], self.a.steps(w, self.a.assess(w))["idea"]), (2550, True, None))
        b = self.app(Fake()); b.watches.clear(); v = b.add("Cape Town", "long-weekend", "business-flights", long_haul=True); b.scan(v["id"]); self.assertIsNone(b.steps(v, b.assess(v)))      # ordinary, varied fares
    def test_early_warning_ends_with_history(self):
        a, w = self.lim(Stepped(), exact_only=True); a.scan(); self.assertIn("Until about 8 Feb 2027", a.early(w, a.assess(w))); self.assertIn("would cover this", a.early(w, a.assess(w)))
        self.assertIn("covers this", a.early(dict(w, target_price=9), a.assess(w)))
        for i in range(1, 6): a = self.app(Stepped(), T0 + timedelta(7 * i)); a.scan()
        self.assertEqual(a.early(a.watches[0], [x for x in a.assess(a.watches[0]) if x["kind"] != "provisional"]), ""); self.assertTrue(any(x["kind"] == "established" for x in a.assess(a.watches[0])))
    def test_form_matches_presets(self):
        a = self.app(Fake()); y = (HERE / ".github/workflows/watch.yml").read_text()
        for k, d in (("trip", a.trips), ("category", a.cats)):
            self.assertEqual(set(re.search(rf"\n      {k}:.*options: \[(.*?)\]", y)[1].split(", ")), set(d))


def three_targets(root):
    """An invented group with a target price of its own for each destination, and no prices."""
    a = App(Fake(), root)
    new = a.add_many(["Copenhagen", "Lisbon", "Porto"], "weekend", "economy-flights", group="City weekend")
    for w, target in zip(new, (60, 80, 70)):
        w["target_price"] = float(target)
    a.save()
    a.db.c.close()
    return [w["id"] for w in new]


def saved(root):
    return json.loads((Path(root) / "watches.json").read_text("utf-8"))


@contextlib.contextmanager
def serving(be, wrap=lambda h: h):
    """The real server for this backend. wrap may extend its request handler."""
    import webui
    real = webui.handler
    with unittest.mock.patch("webui.handler", lambda *a: wrap(real(*a))):
        srv, port = webui.listen(be, 8870)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        srv.shutdown()
        srv.server_close()


class GroupDiscount(unittest.TestCase):
    """Changing the discount of a group: the program's side."""
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = t.name
        self.ids = three_targets(self.root)
        self.be = Backend(root=self.root)

    def change(self, **b):
        return self.be.change({"ids": self.ids, "action": "alerts", **b})["message"]

    def refused(self, *words, **b):
        before = (Path(self.root) / "watches.json").read_bytes()
        with self.assertRaises((Problem, SystemExit), msg=str(b)) as e:
            self.change(**b)
        for word in words:
            self.assertIn(word, str(e.exception), b)
        self.assertEqual((Path(self.root) / "watches.json").read_bytes(), before, b)

    def test_group_percentage_leaves_targets_alone(self):
        self.change(min_discount=.3)
        self.assertEqual([w.get("target_price") for w in saved(self.root)], [60, 80, 70])

    def test_each_half_changes_alone_and_both_together(self):
        for new in ({"min_discount": .3}, {"min_saving": 0}, {"min_discount": .4, "min_saving": 25},
                    {"min_discount": None}, {"min_saving": None}):
            want = [{k: v for k, v in {**w, **new}.items() if v is not None} for w in saved(self.root)]
            self.assertEqual(self.change(**new), "Settings saved for Copenhagen, Lisbon and Porto.")
            self.assertEqual(saved(self.root), want, new)

    def test_nothing_chosen_changes_nothing(self):
        before = (Path(self.root) / "watches.json").read_bytes()
        self.assertIn("Nothing was changed", self.change())
        self.assertEqual((Path(self.root) / "watches.json").read_bytes(), before)

    def test_message_names_only_the_changed(self):
        self.be.change(dict(id=self.ids[1], action="alerts", min_discount=.3))
        self.be.change(dict(id=self.ids[0], action="remove"))
        self.assertEqual(self.change(min_discount=.3), "Settings saved for Porto. Already set for Lisbon.")
        self.assertIn("Nothing was changed", self.change(min_discount=.3))

    def test_no_commit_without_a_change_in_connected_mode(self):
        sent = []

        class Recorded(Backend):
            def run(self, *c, check=True):
                sent.append(c)
                return (1 if "--quiet" in c else 0), "main" if c[0] == "git" else "true"

        self.be = Recorded(root=self.root, private=True)
        self.be.repo = None
        self.be.connected = True
        done = lambda: [c[1] for c in sent if c[1] in ("add", "commit", "push")]
        self.change()
        self.assertEqual(done(), [])
        self.change(min_discount=.3)
        self.assertEqual(done(), ["add", "commit", "push"])

    @unittest.skipUnless(shutil.which("git") and os.name != "nt", "needs git")
    def test_saving_again_sends_what_a_failure_left_behind(self):
        remote, me = Path(self.root) / "remote.git", Path(self.root) / "me"
        me.mkdir()
        g = lambda *c, d=me: subprocess.run(["git", *c], cwd=d, check=True, capture_output=True, text=True).stdout
        self.ids = three_targets(me)
        shutil.copy(HERE / ".gitignore", me)
        g("init", "-q", "--bare", "-b", "main", str(remote))
        g("init", "-q", "-b", "main")
        g("config", "user.name", "t")
        g("config", "user.email", "t@example.com")
        g("add", ".gitignore")
        g("add", "-f", "watches.json")
        g("commit", "-qm", "i")
        g("remote", "add", "origin", str(remote))
        g("push", "-q", "-u", "origin", "main")
        self.be = Backend(root=me, private=True)
        there = lambda: [w.get("min_discount") for w in json.loads(g("show", "main:watches.json", d=remote))]
        count = lambda: int(g("rev-list", "--count", "main", d=remote))
        # GitHub does not confirm that the repository is private.
        self.be.told = False
        self.assertRaises(Problem, self.change, min_discount=.3)
        self.be.told = True
        self.assertIn("Already set for", self.change(min_discount=.3))
        self.assertEqual((there(), count()), ([.3] * 3, 2))
        # The push itself is refused, after the commit.
        hook = remote / "hooks" / "pre-receive"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        self.assertRaises(Problem, self.change, min_discount=.4)
        self.assertRaises(Problem, self.change, min_discount=.4)
        self.assertEqual(there(), [.3] * 3)
        hook.unlink()
        self.assertIn("Already set for", self.change(min_discount=.4))
        self.assertEqual((there(), count()), ([.4] * 3, 3))
        # Nothing is left to send, so there is no new commit.
        self.change(min_discount=.4)
        self.change()
        self.assertEqual(count(), 3)

    def test_invalid_discount_is_refused(self):
        self.change(min_discount=.3, min_saving=10)
        for bad in (0, "0", .009, .991, 1, -.1, "abc", True, False, [], [.3], {}, float("nan"), float("inf"), 10**400):
            self.refused("discount", min_discount=bad)
            self.refused("discount", ids=self.ids[:1], min_discount=bad)
            self.refused("discount", min_discount=bad, min_saving=20)
        for bad in (-1, "-1", "abc", True, False, [], [5], {}, float("nan"), float("inf"), 10**400):
            self.refused("saving", min_saving=bad)
            self.refused("saving", ids=self.ids[:1], min_saving=bad)
        for good in (.01, .99):
            self.change(min_discount=good)
        self.change(min_saving=0)
        self.assertEqual([w["min_saving"] for w in saved(self.root)], [0, 0, 0])

    def test_zero_is_refused_on_the_command_line(self):
        shutil.copy(HERE / "tripwatch.py", self.root)
        shutil.copy(HERE / "presets.toml", self.root)
        run = lambda *a: subprocess.run([sys.executable, "tripwatch.py", "alerts", self.ids[0], *a], cwd=self.root,
                                        capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(run("--below", "30").returncode, 0)
        before = saved(self.root)
        self.assertEqual((before[0]["min_discount"], before[0]["target_price"]), (.3, 60))
        for option, word in (("--below", "discount"), ("--target", "target")):
            p = run(option, "0")
            self.assertNotEqual(p.returncode, 0)
            self.assertIn(word, p.stderr)
            self.assertEqual(saved(self.root), before)
        self.assertEqual(run("--saving", "0").returncode, 0)
        self.assertEqual(saved(self.root)[0]["min_saving"], 0)
        self.assertEqual(run("--below", "default", "--target", "default").returncode, 0)
        self.assertFalse({"min_discount", "target_price"} & set(saved(self.root)[0]))

    def test_group_request_with_any_other_setting_is_refused(self):
        old_page = dict(group="City weekend", min_discount=.3, min_saving="", target_price="60", target_only=False)
        self.refused("Reload the page", **old_page)
        for other in (dict(target_price=None), dict(target_only=False), dict(exact_only=True), dict(group=""), dict(status="paused")):
            self.refused("Reload the page", min_discount=.3, **other)
        self.refused("Reload the page", action="target", target_price=50)
        for rest in ({}, dict(min_discount=.3), dict(ids=[self.ids[0], "removed-meanwhile"])):
            self.refused("Reload the page", action="target", **rest)            # without a price: it must not remove the targets
        self.refused("Reload the page", ids=[self.ids[0], "removed-meanwhile"], target_price=50)
        self.refused(ids=" ".join(self.ids), target_price=50)

    def test_single_destination_keeps_what_is_missing(self):
        one = lambda **b: self.be.change(dict(id=self.ids[0], action="alerts", **b))
        one(min_discount=.3, min_saving="0", target_only=True, exact_only=True)
        full = saved(self.root)[0]
        self.assertEqual((full["min_discount"], full["min_saving"], full["target_price"], full["target_only"], full["exact_only"]), (.3, 0, 60, True, True))
        one(min_discount=.4)
        self.assertEqual(saved(self.root)[0], {**full, "min_discount": .4})
        one()
        self.assertEqual(saved(self.root)[0], {**full, "min_discount": .4})
        # What the page sends when the target field was emptied.
        one(group="City weekend", min_discount=.4, min_saving="0", target_price="", target_only=False, exact_only=False)
        self.assertEqual(saved(self.root)[0], {k: v for k, v in {**full, "min_discount": .4}.items() if k not in ("target_price", "target_only", "exact_only")})

    def test_same_names_are_told_apart(self):
        a = App(Fake(), self.root)
        hotel = a.add("Lisbon", "weekend", "hotel-5-star", group="City weekend")
        far = a.add("Lisbon", "weekend", "hotel-5-star", group="City weekend", travellers=2)
        a.db.c.close()
        self.ids += [hotel["id"], far["id"]]
        names = ["Lisbon (economy flights)", "Lisbon (hotel 5-star, 1 traveller)", "Lisbon (hotel 5-star, 2 travellers)"]
        self.assertEqual([w["label"] for w in self.be.state()["watches"]], ["Copenhagen", names[0], "Porto", *names[1:]])
        self.assertEqual(self.change(min_discount=.3), f"Settings saved for Copenhagen, {names[0]}, Porto, {names[1]} and {names[2]}.")

    def test_file_from_the_version_before(self):
        # Written by commit 563d902, for a search with every alert setting.
        old = """[
  {
    "id": "lisbon-weekend-economy-flights-0a1b2c",
    "destination": "Lisbon",
    "trip": "weekend",
    "category": "economy-flights",
    "group": "City weekend",
    "exact_only": true,
    "travellers": 1,
    "every_days": 7,
    "target_price": 80.0,
    "target_only": true,
    "min_discount": 0.25,
    "min_saving": 0.0,
    "status": "active",
    "added": "2026-12-01"
  },
  {
    "id": "porto-weekend-economy-flights-0a1b2d",
    "destination": "Porto",
    "trip": "weekend",
    "category": "economy-flights",
    "group": "City weekend",
    "travellers": 1,
    "status": "active",
    "added": "2026-12-01"
  }
]
"""
        f = Path(self.root) / "watches.json"
        f.write_text(old, "utf-8")
        self.ids = [w["id"] for w in json.loads(old)]
        self.assertEqual(len(self.be.state()["watches"]), 2)
        self.change()
        self.assertEqual(f.read_text("utf-8"), old)
        self.change(min_discount=.3)
        self.assertEqual(f.read_text("utf-8"), old.replace("0.25", "0.3").replace('"added": "2026-12-01"\n  }\n]', '"added": "2026-12-01",\n    "min_discount": 0.3\n  }\n]'))

    def test_other_websites_cannot_change_a_group(self):
        before = saved(self.root)
        body = json.dumps(dict(ids=self.ids, action="alerts", min_discount=.3)).encode()
        with serving(self.be) as url:
            def status(data=body, **headers):
                q = urllib.request.Request(url + "/api/change", data, {"Content-Type": "application/json", **headers})
                try:
                    return urllib.request.urlopen(q).status
                except urllib.error.HTTPError as e:
                    with e:
                        return e.code
            self.assertEqual(status(Origin="https://example.com"), 403)
            self.assertEqual(status(Host="example.com"), 403)
            for kind in ("text/plain", "application/x-www-form-urlencoded"):
                self.assertEqual(status(**{"Content-Type": kind}), 403)
            self.assertEqual(status(None), 404)
            self.assertEqual(saved(self.root), before)
            self.assertEqual(status(Origin=url), 200)
            self.assertNotEqual(saved(self.root), before)

    def test_demo_shows_the_case(self):
        from webui import seed

        class Day(date):
            """The invented prices depend on the day, so the test always uses the same one."""
            @classmethod
            def today(cls):
                return cls(2026, 12, 31)

        with tempfile.TemporaryDirectory() as t, unittest.mock.patch("webui.date", Day), unittest.mock.patch("tripwatch.date", Day):
            seed(t)
            be = Backend(demo=True, root=t)
            s = be.state()
            group = [w for w in s["watches"] if w["group"] == "City weekend"]
            self.assertEqual([(w["destination"], w["target_price"]) for w in group], [("Copenhagen", 60), ("Lisbon", 80), ("Porto", 70)])
            # The same as in the version before, which had no targets for the group.
            self.assertEqual(sorted((a["destination"], a["out"]) for a in s["alerts"]), [("Cape Town", "2027-04-22"), ("Cape Town", "2027-07-30")])


def find_browser():
    names = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome")
    places = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Chromium.app/Contents/MacOS/Chromium"]
    places += [str(Path(os.environ[k]) / "Google/Chrome/Application/chrome.exe") for k in ("ProgramFiles", "ProgramFiles(x86)", "LocalAppData") if os.environ.get(k)]
    return next(filter(None, map(shutil.which, names)), None) or next((p for p in places if Path(p).is_file()), None)


BROWSER = find_browser()
MUST_HAVE_BROWSER = sys.platform == "linux" and os.environ.get("GITHUB_ACTIONS") == "true"

# Added to the real page. A test's own steps follow it. note() reports to the test, which also records what is saved at that moment.
DRIVER = """<script>(async()=>{
const wait=async(f,what)=>{for(let i=0;i<400;i++){const x=f();if(x)return x;await new Promise(r=>setTimeout(r,25))}throw Error('Waited in vain for '+what)};
const note=(name,value)=>fetch('/note',{method:'POST',body:JSON.stringify({name,value})});
const box=()=>document.querySelector('.group'),form=()=>box().querySelector('form.aform');
const open=async()=>{await wait(()=>box(),'the group');[...box().querySelectorAll(':scope>.foot button')].find(b=>/for all$/.test(b.textContent)).click();return wait(form,'the form')};
const field=start=>[...form().querySelectorAll('label')].find(l=>l.textContent.startsWith(start)).querySelector('select');
const percent=()=>field('Alert when below normal by'),saving=()=>field('and saving per person');
const save=async()=>{const m=document.querySelector('#msg');m.textContent='';form().querySelector('.primary').click();await wait(()=>!form()&&m.textContent,'the message');return m.textContent};
try{%s}catch(e){await note('error',String(e))}await note('end')})()</script>"""


class PageInBrowser(unittest.TestCase):
    """The real page in an installed Chrome or Chromium."""
    def setUp(self):
        if not BROWSER:
            if MUST_HAVE_BROWSER:
                self.fail("No Chrome or Chromium found. On GitHub's Linux machines the page has to be tested.")
            self.skipTest("no Chrome or Chromium found, so the page itself is not tested")
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.root = Path(t.name) / "data"
        self.root.mkdir()
        self.profile = Path(t.name) / "profile"
        self.ids = three_targets(self.root)

    def drive(self, steps):
        """Run the steps in the page. Returns {name: (what the page reported, what was saved then)}."""
        notes, ended, root = {}, threading.Event(), self.root

        def wrap(handler):
            class Driven(handler):
                def send(self, code, body, kind="application/json"):
                    if kind == "text/html":
                        body = body.replace(b"</body>", (DRIVER % steps).encode() + b"</body>")
                    super().send(code, body, kind)

                def do_POST(self):
                    if self.path != "/note":
                        return super().do_POST()
                    n = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                    notes[n["name"]] = n.get("value"), saved(root)
                    self.send(200, {})
                    if n["name"] == "end":
                        ended.set()
            return Driven

        with serving(Backend(root=self.root), wrap) as url:
            p = subprocess.Popen([BROWSER, "--headless=new", "--disable-gpu", "--no-first-run", "--disable-background-networking", "--disable-dev-shm-usage",
                                  *(["--no-sandbox"] if sys.platform == "linux" else []), f"--user-data-dir={self.profile}", url + "/"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                self.assertTrue(ended.wait(60), f"The page did not finish. So far: {list(notes)}")
            finally:
                p.terminate()
                p.wait(20)
        self.assertNotIn("error", notes, notes.get("error", [""])[0])
        return notes

    def test_percentage_for_all_keeps_each_target(self):
        got = self.drive("await open();percent().value='30';await note('saved',await save())")["saved"][1]
        self.assertEqual([w.get("target_price") for w in got], [60, 80, 70])
        self.assertEqual([w.get("min_discount") for w in got], [.3, .3, .3])

    def test_group_form_changes_only_what_was_chosen(self):
        before = saved(self.root)
        got = self.drive("""
            await open();await note('nothing',await save());
            await open();percent().value='30';await note('percent',await save());
            await open();saving().value='0';await note('saving',await save());
            await open();percent().value='40';saving().value='25';await note('both',await save());
            await open();percent().value='';await note('usual',await save());
            await note('cards',[...box().querySelectorAll('.watch')].map(x=>x.textContent))""")
        self.assertIn("Nothing was changed", got["nothing"][0])
        self.assertEqual(got["nothing"][1], before)
        want = lambda **new: [{**w, **new} for w in before]
        self.assertEqual(got["percent"], ("Settings saved for Copenhagen, Lisbon and Porto.", want(min_discount=.3)))
        self.assertEqual(got["saving"][1], want(min_discount=.3, min_saving=0))
        self.assertEqual(got["both"][1], want(min_discount=.4, min_saving=25))
        self.assertEqual(got["usual"][1], want(min_saving=25))
        for card, target in zip(got["cards"][0], (60, 80, 70)):
            self.assertIn(f"Alerts at £{target} per person or less, or at 20% below normal and £25 saved per person.", card)

    def test_outcome_is_in_view_after_saving(self):
        got = self.drive("""
            const seen=async()=>{const text=await save();await new Promise(r=>setTimeout(r,200));const m=document.querySelector('#msg').getBoundingClientRect();
              return{text,away:scrollY,inside:m.top>=0&&m.bottom<=innerHeight}};
            const far=async()=>{await open();box().querySelector('details').open=true;await new Promise(r=>setTimeout(r,200));form().querySelector('.primary').scrollIntoView();return scrollY};
            const a=await far();await note('nothing',[a,await seen()]);
            const b=await far();percent().value='30';await note('changed',[b,await seen()])""")
        for name, text in (("nothing", "Nothing was changed"), ("changed", "Settings saved for")):
            scrolled, after = got[name][0]
            self.assertGreater(scrolled, 200)
            self.assertIn(text, after["text"])
            self.assertTrue(after["inside"], after)

    def test_group_form_shows_what_each_destination_has(self):
        markup = "<img src=x onerror=document.title='run'>"
        a = App(Fake(), self.root)
        a.watches[2].update(target_only=True)
        a.watches[0].update(min_discount=.35)
        for name, category in (("Lisbon", "hotel-5-star"), (markup, "economy-flights")):
            a.add(name, "weekend", category, group="City weekend")
        a.db.c.close()
        got = self.drive("""
            const f=await open();await new Promise(r=>setTimeout(r,200));
            await note('form',{controls:[...f.querySelectorAll('input,select,textarea')].map(x=>[x.tagName,x.closest('label').firstChild.textContent,x.selectedOptions[0].textContent]),
              usual:[percent(),saving()].map(s=>[...s.options].filter(o=>o.textContent.startsWith('Usual')).map(o=>o.textContent)),
              lines:[...f.querySelectorAll('li')].map(x=>x.textContent),images:document.images.length,title:document.title,
              buttons:[...box().querySelectorAll(':scope>.foot button')].map(b=>b.textContent)});
            await note('saved',await save())""")["form"][0]
        self.assertEqual(got["controls"], [["SELECT", "Alert when below normal by", "Leave unchanged"], ["SELECT", "and saving per person at least", "Leave unchanged"]])
        self.assertEqual(got["usual"], [["Usual"], ["Usual"]])
        self.assertEqual(got["lines"], [
            "Copenhagen: Alerts at £60 per person or less, or at 35% below normal and £50 saved per person.",
            "Lisbon (economy flights): Alerts at £80 per person or less, or at 20% below normal and £50 saved per person.",
            "Porto: Alerts at £70 per person or less. Set to “Only my target price”, so the discount has no effect here.",
            "Lisbon (hotel 5-star): Alerts at 25% below normal and £150 saved per person.",
            f"{markup}: Alerts at 20% below normal and £50 saved per person."])
        self.assertIn("Set % below normal for all", got["buttons"])
        self.assertEqual((got["images"], got["title"]), (0, "Current searches | Trip Watch"))


if __name__ == "__main__": unittest.main()
