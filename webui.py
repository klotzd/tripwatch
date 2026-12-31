"""Local page for Trip Watch. Started with: python tripwatch.py ui

Two modes, chosen automatically:
  connected  this folder's 'origin' is a private GitHub repository: changes to watches.json are pushed,
             GitHub does the scanning, and this page only reads the price history.
  local      no origin, or a public one, where your trips are never sent: scans run here, when you press Scan now, using SERPAPI_KEY."""
import json, re, shutil, socket, subprocess, tempfile, threading, time, tomllib, traceback, webbrowser, os
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tripwatch import App, SerpApi, Fake, DataError, DAYS, HERE, D, set_alerts, parse_airlines, airline_label, AIRLINES, ALLIANCES

LOCK = threading.RLock()
FIELDS = ("destination", "trip", "category", "origin", "airlines", "group", "long_haul", "direct", "travellers", "hotel_names",
          "from", "to", "every_days", "min_discount", "min_saving", "target_price", "target_only", "exact_only")


class Problem(Exception): pass


def listed(names):
    names = list(names); return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def labels(a, watches):
    """{id: destination}. Where several share a name, with as much of what differs as it takes to tell them apart."""
    def details(w):
        dates = [f"{word} {w[k]}" for word, k in (("from", "from"), ("until", "to")) if w.get(k)]
        n = w.get("travellers", 1)
        return (re.sub(r"(\d) star", r"\1-star", w["category"].replace("-", " ")), w["trip"].replace("-", " "),
                airline_label(w) or "any airline", "direct only" if w.get("direct") else "stops as the trip allows",
                "long haul" if w.get("long_haul") else "short haul", f"{n} traveller{'' if n == 1 else 's'}",
                f"from {w.get('origin') or a.s['origin_label']}", " ".join(dates) or "any dates",
                ", ".join(w.get("hotel_names") or []) or "hotels picked automatically", w["id"])
    out, same = {}, {}
    for w in watches:
        same.setdefault(w["destination"].casefold(), []).append(w)
    for ws in same.values():
        shown = {w["id"]: () for w in ws}
        for column in zip(*map(details, ws)):
            taken = list(shown.values())
            if len(set(column)) > 1:
                shown = {i: (*t, text) if taken.count(t) > 1 else t for (i, t), text in zip(shown.items(), column)}
        out.update({w["id"]: w["destination"] + (f" ({', '.join(shown[w['id']])})" if shown[w["id"]] else "") for w in ws})
    return out


def slug(url):
    """owner/repository of a github.com address, or None."""
    m = re.fullmatch(r"(?:https://(?:[^@/]+@)?github\.com/|git@github\.com:|ssh://git@github\.com/)([\w.-]+/[\w.-]+?)(?:\.git)?/?", url.strip())
    return m and m[1]


class Backend:
    def __init__(self, demo=False, root=HERE, private=None):
        self.demo, self.root, self.cache, self.pulled, self.sync_error = demo, Path(root), {}, 0, ""
        code, url = (1, "") if demo or not (self.root / ".git").exists() else self.run("git", "remote", "get-url", "origin", check=False)
        self.repo, self.told = slug(url), private
        private = code == 0 and self.is_private()
        self.connected = private                              # never push trips unless GitHub confirms the repository is private
        self.unshared = code == 0 and not private

    def run(self, *cmd, check=True):
        if not shutil.which(cmd[0]):
            if check: raise Problem(f"{cmd[0]} is not installed on this computer.")
            return 1, ""
        try:
            p = subprocess.run(cmd, cwd=self.root, capture_output=True, text=True, timeout=60, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
        except subprocess.TimeoutExpired: raise Problem(f"{cmd[0]} {cmd[1]} took longer than 60 seconds.") from None
        if check and p.returncode: raise Problem(f"{cmd[0]} {cmd[1]} failed: {(p.stderr or p.stdout).strip()[-300:]}")
        return p.returncode, p.stdout.strip()

    def app(self, source=None): return App(source, self.root)

    def is_private(self):
        if self.told is not None: return self.told            # set by the tests only
        return bool(self.repo) and self.run("gh", "api", f"repos/{self.repo}", "--jq", ".private", check=False)[1] == "true"

    def branch(self):
        """The branch of 'origin' to sync with. Refuses if git is set up to send 'origin' anywhere but the repository that was checked."""
        same = lambda u: slug(u) or u
        fetch, push = (self.run("git", "remote", "get-url", *o, "--all", "origin")[1].split() for o in ((), ("--push",)))
        if len(fetch) != 1 or len(push) != 1 or same(fetch[0]) != same(push[0]) or self.repo and slug(push[0]) != self.repo:
            raise Problem("Nothing was sent: git's 'origin' no longer points to the one private repository this page started with. Check it with: git remote -v")
        name = self.run("git", "symbolic-ref", "--short", "HEAD")[1]
        up = self.run("git", "config", f"branch.{name}.merge", check=False)[1]
        return up.removeprefix("refs/heads/") if up and self.run("git", "config", f"branch.{name}.remote", check=False)[1] == "origin" else name

    def pull(self, force=False):
        if not self.connected or (not force and time.time() - self.pulled < 60): return
        self.run("git", "pull", "-q", "--rebase", "--autostash", "origin", self.branch()); self.pulled, self.sync_error = time.time(), ""

    def push(self, message):
        if not self.connected: return
        to = self.branch()
        if not self.is_private(): raise Problem("Saved on this computer but not sent: GitHub did not confirm that the repository is still private.")
        self.run("git", "add", "-f", "watches.json")
        if self.run("git", "diff", "--cached", "--quiet", check=False)[0]:
            self.run("git", "commit", "-qm", message, "--", "watches.json")
        # Named in full, so no other git setting can redirect it. Also sends anything an earlier failure left behind.
        self.run("git", "push", "-q", "origin", f"HEAD:refs/heads/{to}")

    # ----------------------------------------------------------------- read
    def options(self):
        """What the form offers. Needs neither your searches nor prices, so a fault there cannot empty the dropdowns."""
        cfg = tomllib.loads((HERE / "presets.toml").read_text("utf-8"))
        return dict(trips=list(cfg["trip"]), airlines=[*ALLIANCES.values(), *sorted(f"{n} ({c})" for c, n in AIRLINES.items())],
                    categories=[dict(id=k, cabin=c.get("cabin"), hotel=c.get("hotel_class"), min_discount=c["min_discount"], min_saving=c["min_saving"]) for k, c in cfg["category"].items()],
                    every_days=cfg["settings"]["every_days"], currency=cfg["settings"]["currency"], places=json.loads((HERE / "places.json").read_text("utf-8")))

    def state(self):
        try: self.pull()
        except Problem as e: self.sync_error = str(e)
        a = self.app()
        try:
            wm, db = a.wfile.stat().st_mtime_ns if a.wfile.exists() else 0, (self.root / "prices.sqlite").stat().st_mtime_ns
            alerts = [dict(day=d, watch=w, out=o, back=b, item=i, total=t, normal=n, kind=k, detail=json.loads(x or "[]"),
                           destination=next((v["destination"] for v in a.watches if v["id"] == w), w), group=next((v.get("group") for v in a.watches if v["id"] == w), None))
                      for d, w, o, b, i, t, n, k, x in a.db.c.execute("select day,watch,d1,d2,item,total,normal,kind,detail from alerts where day>=? order by rowid desc limit 20", ((a.today - timedelta(60)).isoformat(),))
                      if o >= a.today.isoformat()]
            mixed = {g: a.mixed(ws) for g, ws in a.by_group(a.watches) if g}
            label = labels(a, a.watches)
            shown = [{**self.watch(a, w, (wm, db)), "mixed": mixed.get(w.get("group"), False), "label": label[w["id"]]} for w in a.watches]
            alerts = self.current(alerts, shown)
            return dict(mode="demo" if self.demo else "connected" if self.connected else "local", sync_error=self.sync_error, unshared=self.unshared, today=a.today.isoformat(),
                        has_key=bool(os.environ.get("SERPAPI_KEY")) or self.demo, currency=a.s["currency"], origin=a.s["origin_label"],
                        summary_day=a.s.get("summary_day", ""), used=a.db.used(a.today), cap=a.s["monthly_call_cap"], monthly=round(a.monthly()),
                        watches=shown, alerts=alerts)
        finally: a.db.c.close()

    @staticmethod
    def current(alerts, watches):
        """Newest alert for each set of dates, only while the latest scan still shows about that price and it still meets your settings.
        "stale" says why an alert should not be relied on, if the watch has since failed or missed a scan."""
        by = {w["id"]: w for w in watches}
        live, out = {(w["id"], x["out"]): x["total"] for w in watches if w["status"] == "active" for x in w["prices"] if x["hit"]}, []
        for x in alerts:
            same = any(y["watch"] == x["watch"] and abs((D(y["out"]) - D(x["out"])).days) <= 7 for y in out)
            if not same and live.get((x["watch"], x["out"]), 1e9) <= x["total"] * 1.05: out.append({**x, "stale": by[x["watch"]].get("stale", ""), "last_ok": by[x["watch"]].get("last_ok")})
        return sorted(out, key=lambda x: x["total"] / (x["normal"] or x["total"]))

    def describe(self, a, w):
        r = a.rules(w)
        return dict(airline=airline_label(w), covers=a.covers(w), unchecked=a.unchecked(w), hint=a.hint(w), wide=a.wide_label(w) if a.wide(w) else "", can_widen=bool(a.wide({**w, "exact_only": None})), rules={k: r[k] for k in ("days", "depart", "return", "max_stops", "max_outbound_hours", "cabin", "hotel_class", "min_discount", "min_saving")},
                    cost=a.cost(w), monthly=round(a.cost(w) * 30.4 / a.every(w)), every_days=a.every(w))

    def watch(self, a, w, stamp):
        ls, = a.db.c.execute("select max(day) from scans where watch=? and note='ok'", (w["id"],)).fetchone()
        last = a.db.c.execute("select day,note from scans where watch=? order by rowid desc limit 1", (w["id"],)).fetchone()
        key = (w["id"], stamp, a.today, *(w.get(k) for k in ("min_discount", "min_saving", "target_price", "target_only", "exact_only")))
        if key not in self.cache:
            self.cache = {k: v for k, v in self.cache.items() if k[1] == stamp}
            best = {}                                                    # best-value option for each departure date
            xs = [x for x in a.latest(w, ls) if x["out"] >= a.today.isoformat()]; other = a.other(w, xs)
            for x in xs: best.setdefault(x["out"], x)
            info = dict(gaps=a.gaps(w, ls, xs, other), steps=a.steps(w, xs), early=a.early(w, xs), other=other and {k: v for k, v in other.items() if k != "dates"})
            self.cache[key] = info, [dict(out=x["out"], back=x["back"], total=round(x["total"]), normal=x["normal"] and round(x["normal"]), disc=x["disc"] if x["disc"] is None else round(x["disc"], 4), hit=x["hit"],
                                    kind=x["kind"], item=x["item"]) for x in sorted(best.values(), key=lambda x: x["out"])]
        n, = a.db.c.execute("select count(distinct day) from scans where watch=? and note='ok'", (w["id"],)).fetchone()
        due = max(a.today, D(ls) + timedelta(a.every(w))).isoformat() if ls else a.today.isoformat()
        error = last[1] if last and last[1] != "ok" else ""
        stale = "The last scan failed" if error else f"No scan since {D(ls):%d %b}" if ls and (a.today - D(ls)).days > a.every(w) + 1 else ""
        bad = a.db.c.execute("select reason,count(*) from rejected where watch=? and day=? group by reason order by 2 desc", (w["id"], ls)).fetchall() if ls else []
        checks = f"{sum(n for _, n in bad)} low prices failed the live check at the last scan. Main reason: {bad[0][0]}." if bad else ""
        return {**{k: w.get(k) for k in ("id", "status", "destination", "group", "trip", "category", "long_haul", "direct", "travellers", "from", "to", "origin", "target_price", "target_only", "exact_only", "min_discount", "min_saving", "dest_resolved", "origin_resolved")},
                **self.describe(a, w), "defaults": {k: a.cats[w["category"]][k] for k in ("min_discount", "min_saving")}, "hotels": [h["name"] for h in w.get("hotels", [])], "ended": not a.feasible(w), "stale": stale, "checks": checks, "last_ok": ls, "scans": n, "due": due,
                "error": error, "prices": self.cache[key][1], **self.cache[key][0]}

    # ---------------------------------------------------------------- write
    def clean(self, b):
        w = {k: b[k] for k in FIELDS if b.get(k) is not False and b.get(k) not in (None, "", [])}
        try:
            for k in ("travellers", "every_days"):
                if k in w: w[k] = int(w[k])
            for k in ("min_discount", "min_saving", "target_price"):
                if k in w: w[k] = float(w[k])
        except (TypeError, ValueError): raise Problem("Travellers, frequency and thresholds must be numbers.") from None
        if not 1 <= w.get("travellers", 1) <= 9: raise Problem("Travellers must be between 1 and 9.")
        if not 1 <= w.get("every_days", 7) <= 31: raise Problem("Scan frequency must be between 1 and 31 days.")
        return w

    def preview(self, b):
        a = self.app()
        try:
            w = {"travellers": 1, **self.clean(b)}
            if w.get("trip") not in a.trips or w.get("category") not in a.cats: raise Problem("Choose a trip type and a category.")
            w["airlines"] = parse_airlines(w.get("airlines")); a.check_dates(w)
            d, n = self.describe(a, w), max(1, len(self.names(b)))
            return {**d, "count": n, "monthly": d["monthly"] * n}
        except ValueError: raise Problem("Dates must be real calendar dates.") from None
        finally: a.db.c.close()

    @staticmethod
    def names(b):
        return [str(d) for d in b.get("destinations") or [b.get("destination") or ""] if str(d).strip()]

    def add(self, b):
        self.pull(True); a = self.app(); w = self.clean(b); w.pop("destination", None)
        try: new = a.add_many(self.names(b), w.pop("trip", ""), w.pop("category", ""), **w)
        finally: a.db.c.close()
        self.push(f"Watch {', '.join(w['id'] for w in new)}"); ids = [w["id"] for w in new]
        try: msg = self.scan({"ids": ids, "all_due": True})["message"]
        except Problem as e: msg = f"The first scan had a problem: {e}"
        return dict(id=ids[0], message=f"Watching {listed(w['destination'] for w in new)}{' in ' + new[0]['group'] if new[0].get('group') else ''}. {msg}")

    @staticmethod
    def alert_settings(b):
        """The alert settings this request names, for set_alerts, which checks them. Null or empty text asks to remove one; one that is missing is not touched."""
        new = {}
        for k in ("min_discount", "min_saving", "target_price"):
            if k in b:
                v = b[k]
                try:
                    new[k] = None if v == "" else float(v) if isinstance(v, (str, int)) and not isinstance(v, bool) else v
                except (ValueError, OverflowError):
                    name = {"min_discount": "discount", "min_saving": "minimum saving", "target_price": "target price"}[k]
                    raise Problem(f"The {name} must be a number.") from None
        if "target_only" in b:
            if not isinstance(b["target_only"], (bool, type(None))):
                raise Problem("The choice of alerts must be yes or no.")
            new["target_only"] = b["target_only"]
        return new

    def change(self, b):
        ids, act = b.get("ids") or [b.get("id")], b.get("action")
        if not isinstance(ids, list): raise Problem("Nothing was changed: the list of searches could not be read. Reload the page and try again.")
        if len(ids) > 1:                                  # as requested, even if some have been removed since
            if act == "target" or set(b) - {"id", "ids", "action", "min_discount", "min_saving"}:
                raise Problem("Nothing was changed. For several destinations at once, only the discount and the minimum saving can be set. Reload the page and try again.")
            if act == "alerts" and not self.alert_settings(b): return dict(message="Nothing was changed, because nothing was chosen.")
        self.pull(True); a = self.app()
        try:
            ws = [w for w in a.watches if w["id"] in ids]; label = labels(a, a.watches)
            if not ws: raise Problem("That search no longer exists.")
            before = [dict(w) for w in ws]
            for w in ws: self.change_one(a, w, act, b)
            if act == "alerts" and len(ids) > 1:
                already = [w for w, old in zip(ws, before) if w == old]; ws = [w for w in ws if w not in already]
                note = f" Already set for {listed(label[w['id']] for w in already)}." if already else ""
            else: note, label = "", {w["id"]: w["destination"] for w in ws}
            a.save()                                      # only reached if every change was valid
        finally: a.db.c.close()
        self.push(f"{act} {', '.join(w['id'] for w in ws or already)}")       # also if nothing is new: an earlier change may still be unsent
        if not ws: return dict(message="Nothing was changed." + note)
        return dict(message={"remove": "Removed", "pause": "Paused", "resume": "Resumed", "alerts": "Settings saved for", "target": "Target price saved for"}[act] + f" {listed(label[w['id']] for w in ws)}.{note}")

    def change_one(self, a, w, act, b):
            if act == "remove": a.watches.remove(w)
            elif act in ("pause", "resume"): w["status"] = "paused" if act == "pause" else "active"
            elif act == "target": set_alerts(w, target_price=self.clean({"target_price": b.get("target_price")}).get("target_price"))
            elif act == "alerts":
                if b.get("exact_only") is True: w["exact_only"] = True
                elif b.get("exact_only") is False: w.pop("exact_only", None)
                if b.get("group") is not None: a.set_group(w, str(b["group"]))
                set_alerts(w, **self.alert_settings(b))
            else: raise Problem("Unknown action.")

    def scan(self, b):
        if self.connected:
            # A new watch triggers a scan of everything due: GitHub keeps only one queued run, so
            # runs for single watches could replace each other when several are added quickly.
            self.run("gh", "workflow", "run", "scan.yml", "--ref", self.branch(), *(["-R", self.repo] if self.repo else []), *([] if b.get("all_due") else ["-f", f"watch={b['id']}"]))
            return dict(message="Scan started on GitHub. Prices usually appear here within a few minutes.")
        if not self.demo and not os.environ.get("SERPAPI_KEY"): raise Problem("Set SERPAPI_KEY before starting this page, or connect the folder to GitHub.")
        a = self.app(demo_source() if self.demo else SerpApi(os.environ["SERPAPI_KEY"]))
        al, pr = [], []
        try:
            for i in b.get("ids") or [b["id"]]:
                x, y = a.scan(i, fresh=not b.get("all_due")); al += x; pr += y
        finally: a.db.c.close()
        if pr: raise Problem("; ".join(f"{i}: {why}" for i, why in pr) if len(pr) > 1 else pr[0][1])
        return dict(message=f"Scan finished: {len(al)} new alert{'' if len(al) == 1 else 's'}.")

    def refresh(self, b): self.pull(True); return dict(message="Up to date.")


# --------------------------------------------------------------------- demo
def demo_source():
    t = date.today(); on = lambda n, wd: t + timedelta(n + (wd - (t + timedelta(n)).weekday()) % 7)
    f = Fake([on(108, 3).isoformat(), on(205, 4).isoformat()]); f.scale = {"/m/kyoto": .9, "/m/copenhagen": .16, "/m/lisbon": .21, "/m/porto": .18, "/m/lima": 1.05}
    return f


def seed(root):
    """Six weekly scans of three watches, on synthetic prices."""
    t = date.today(); src = demo_source(); deals, src.deals = src.deals, set()
    a = App(src, root, t - timedelta(42))
    a.add("Cape Town", "long-weekend", "business-flights", long_haul=True)
    a.add("Kyoto", "two-weeks", "standard-trip", long_haul=True, travellers=2, target_price=1700)
    for w, target in zip(a.add_many(["Copenhagen", "Lisbon", "Porto"], "weekend", "economy-flights", group="City weekend"), (60, 80, 70)): set_alerts(w, target_price=target)
    a.save(); a.db.c.close()
    for k in range(6, -1, -1):
        src.deals, src.level = (deals if k == 0 else set()), 1 + .02 * (k % 3)
        a = App(src, root, t - timedelta(7 * k)); a.s["monthly_call_cap"] = 10**6
        if k == 6: a.watches[2]["added"] = a.today.isoformat()
        a.scan(); a.db.c.close()


# ------------------------------------------------------------------- server
def handler(be, port):
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def send(self, code, body, kind="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(code)
            for k, v in (("Content-Type", kind + "; charset=utf-8"), ("Content-Length", str(len(data))), ("Cache-Control", "no-store"), ("X-Frame-Options", "DENY"),
                         ("X-Content-Type-Options", "nosniff")): self.send_header(k, v)
            self.end_headers(); self.wfile.write(data)
        def allowed(self):          # refuse other websites open in the same browser
            o = self.headers.get("Origin")
            return self.headers.get("Host") in hosts and (o is None or o.removeprefix("http://") in hosts)
        def do_GET(self):
            if not self.allowed(): return self.send(403, {"error": "Refused"})
            if self.path == "/": return self.page()
            if self.path == "/api/state": return self.answer(lambda b: be.state(), {})
            self.send(404, {"error": "Not found"})
        def page(self):
            """The form's choices are part of the page, so its dropdowns never depend on a second request."""
            try: self.send(200, (HERE / "ui.html").read_text("utf-8").replace("/*OPTIONS*/null", json.dumps(be.options()).replace("<", "\\u003c"), 1).encode(), "text/html")
            except ConnectionError: pass
            except Exception as e: traceback.print_exc(); self.send(500, f"Trip Watch could not prepare this page: {type(e).__name__}: {e}".encode(), "text/plain")
        def do_POST(self):
            if not self.allowed() or self.headers.get("Content-Type", "").split(";")[0] != "application/json": return self.send(403, {"error": "Refused"})
            f = {"/api/preview": be.preview, "/api/add": be.add, "/api/change": be.change, "/api/scan": be.scan, "/api/refresh": be.refresh}.get(self.path)
            if not f: return self.send(404, {"error": "Not found"})
            try: b = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 100_000)) or b"{}"); assert isinstance(b, dict)
            except (ValueError, AssertionError): return self.send(400, {"error": "Bad request"})
            self.answer(f, b)
        def answer(self, f, b):
            try:
                with LOCK: out = f(b)
                self.send(200, out)
            except (Problem, DataError, SystemExit) as e: self.send(400, {"error": str(e)})
            except ConnectionError: pass                  # the browser has moved on. Windows reports this in several ways.
            except Exception as e:
                traceback.print_exc()                     # the full details, in the window this was started from
                self.send(500, {"error": f"{type(e).__name__}: {e}"})
    return H


class Server(ThreadingHTTPServer):
    # Windows would let a second copy share the address, and the browser could keep reaching the old one.
    allow_reuse_address = os.name != "nt"
    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"): self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def listen(be, port, tries=10):
    """Start on this port, or the next free one if another copy is still running."""
    for p in range(port, port + tries):
        try: return Server(("127.0.0.1", p), handler(be, p)), p
        except OSError: pass
    raise SystemExit(f"Ports {port} to {port + tries - 1} are all in use. Close other copies of Trip Watch and try again.")


def serve(port, demo=False, browser=True):
    tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True) if demo else None
    if demo: print("Preparing synthetic prices..."); seed(tmp.name)
    be = Backend(demo, tmp.name if demo else HERE)
    srv, got = listen(be, port)
    if got != port: print(f"Another copy of Trip Watch may still be running at http://127.0.0.1:{port}. Use the address below, and close the other window.")
    port = got
    print(f"Trip Watch is open at http://127.0.0.1:{port}  (Ctrl+C to stop)")
    if browser: webbrowser.open(f"http://127.0.0.1:{port}")
    try: srv.serve_forever()
    except KeyboardInterrupt: print("\nStopped. Scheduled scans on GitHub are unaffected.")
    finally:
        srv.server_close()
        if tmp: tmp.cleanup()
