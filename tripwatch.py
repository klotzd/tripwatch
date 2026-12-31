#!/usr/bin/env python3
"""Trip Watch: log destination + trip type + category, scan persistently, alert on
prices materially below normal. Standard library only; Python 3.11+.

  python tripwatch.py add "Cape Town" --trip long-weekend --category business-flights --long-haul
  python tripwatch.py add "Lisbon" "Rome" "Porto" --group "Spring weekend" --trip weekend --category economy-flights
  python tripwatch.py group ID "Spring weekend"   (move one watch into a group; "" takes it out)
  python tripwatch.py list | pause ID | resume ID | remove ID 
  python tripwatch.py alerts ID [--below 30] [--saving 400] [--target 2500]   (change one watch; "default" resets)
  python tripwatch.py scan [--watch ID] [--force]
  python tripwatch.py ui          # the page for adding watches and reading results
  python tripwatch.py ui --demo   # the same page on synthetic prices: no key, no network
  python tripwatch.py demo        # sample alert as text, synthetic prices
"""
import argparse, collections, http.client, json, math, os, re, secrets, sqlite3, statistics, subprocess, sys, tempfile, tomllib
import urllib.error, urllib.parse, urllib.request
from datetime import date, timedelta
from math import ceil
from pathlib import Path

HERE = Path(__file__).resolve().parent
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
CABIN = {"economy": 1, "premium": 2, "business": 3, "first": 4}
D = date.fromisoformat


RESOLVED = ("origin_id", "dest_id", "origin_resolved", "dest_resolved", "hotels")


def typical(rows, dep):
    """Median price of comparable departures. Taken separately for earlier and later departures and
    the lower one kept, so an off-peak date is not judged against the peak season next to it."""
    sides = [[p for d, p in rows if d <= dep], [p for d, p in rows if d >= dep]]
    if min(map(len, sides)) < 3: return statistics.median(p for _, p in rows)
    return min(map(statistics.median, sides))


ALLIANCES = {"ONEWORLD": "oneworld", "STAR_ALLIANCE": "Star Alliance", "SKYTEAM": "SkyTeam"}
# Names people can type. Any other airline works by its two-character code.
AIRLINES = {"BA": "British Airways", "IB": "Iberia", "AA": "American Airlines", "AY": "Finnair", "CX": "Cathay Pacific", "QF": "Qantas", "QR": "Qatar Airways",
    "JL": "Japan Airlines", "MH": "Malaysia Airlines", "AT": "Royal Air Maroc", "RJ": "Royal Jordanian", "UL": "SriLankan Airlines", "AS": "Alaska Airlines",
    "LH": "Lufthansa", "LX": "Swiss", "OS": "Austrian", "SN": "Brussels Airlines", "UA": "United", "AC": "Air Canada", "SQ": "Singapore Airlines",
    "TK": "Turkish Airlines", "TP": "TAP Air Portugal", "NH": "ANA", "A3": "Aegean", "LO": "LOT", "ET": "Ethiopian Airlines", "TG": "Thai Airways",
    "NZ": "Air New Zealand", "AI": "Air India", "AV": "Avianca", "CM": "Copa", "AF": "Air France", "KL": "KLM", "DL": "Delta", "AZ": "ITA Airways",
    "SK": "SAS", "UX": "Air Europa", "KE": "Korean Air", "VS": "Virgin Atlantic", "AM": "Aeromexico", "AR": "Aerolineas Argentinas", "EK": "Emirates",
    "EY": "Etihad", "LA": "LATAM", "EI": "Aer Lingus", "B6": "JetBlue", "DY": "Norwegian", "U2": "easyJet", "FR": "Ryanair", "VY": "Vueling",
    "W6": "Wizz Air", "LS": "Jet2"}


def parse_airlines(text):
    """'BA, Iberia' or 'oneworld' -> codes the search understands. Empty, or 'any airline', means no filter."""
    plain = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
    names = {plain(n): c for d in (AIRLINES, ALLIANCES) for c, n in d.items()} | {"staralliance": "STAR_ALLIANCE", "star": "STAR_ALLIANCE"}
    out = []
    for part in text if isinstance(text, list) else re.split(r"[,;]", text or ""):
        part = re.sub(r"\(.*?\)", "", part).strip()
        if plain(part) in ("", "any", "anyairline"): continue
        code = names.get(plain(part)) or (part.upper() if part.upper() in ALLIANCES or re.fullmatch(r"(?=.*[A-Z])[A-Z0-9]{2}", part.upper()) else None)
        if not code: raise SystemExit(f"Airline not recognised: '{part}'. Use its two-character code, such as BA, or an alliance.")
        if code not in out: out.append(code)
    if len(out) > 1 and any(c in ALLIANCES for c in out): raise SystemExit("Choose one alliance, or one or more airlines, not both.")
    return out


# Supplier responses are checked here, so a missing or odd value can never pass for a good one.
def num(v):
    """A usable positive number, or None."""
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0 else None


def iso(v):
    try: return D(v).isoformat() if isinstance(v, str) else None
    except ValueError: return None


def dicts(v): return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []
def sub(v): return v if isinstance(v, dict) else {}


def calendar_rows(out, row):
    """Priced rows of a price calendar. An empty calendar is a real answer; one that cannot be read is an error."""
    if "prices" not in out and not out.get("error") or not isinstance(out.get("prices", []), list): raise DataError("the price calendar came back in a form that could not be read")
    offers = [q for q in out.get("prices", []) if not isinstance(q, dict) or any(q.get(k) is not None for k in ("price", "extracted_after_taxes_fees", "extracted_display_price"))]
    good = [x for x in (row(q) for q in dicts(offers)) if x]
    if len(good) * 2 < len(offers): raise DataError(f"{len(offers) - len(good)} of {len(offers)} prices could not be read")
    return good


def airline_label(w): return " or ".join({**AIRLINES, **ALLIANCES}.get(c, c) for c in w.get("airlines") or [])


class BudgetReached(Exception): pass
class DataError(Exception): pass


# ---------------------------------------------------------------- data source
class SerpApi:
    """The only class that knows about SerpApi. Swap it to change supplier."""
    def __init__(self, key):
        if not key:
            sys.exit("SERPAPI_KEY is not set. See README.md, step 2.")
        self.key = key

    def get(self, **p):
        url = "https://serpapi.com/search.json?" + urllib.parse.urlencode({**p, "api_key": self.key})
        try:
            with urllib.request.urlopen(url, timeout=90) as r:
                out = json.load(r)
        except urllib.error.HTTPError as e:
            try: msg = json.load(e).get("error", "")
            except Exception: msg = ""
            raise DataError(f"SerpApi HTTP {e.code} {msg}".replace(self.key, "***")) from None
        except (OSError, http.client.HTTPException, ValueError) as e:
            raise DataError(f"SerpApi unreachable: {type(e).__name__}") from None
        if not isinstance(out, dict): raise DataError("SerpApi sent a reply that could not be read")
        err = str(out.get("error") or "")
        if not err and sub(out.get("search_metadata")).get("status") == "Error": err = "SerpApi reported a failed search"
        if err and "any results" not in err:
            raise DataError(err.replace(self.key, "***"))
        return out


# -------------------------------------------------------------------- storage
class Store:
    def __init__(self, path):
        self.c = sqlite3.connect(path)
        self.c.executescript("""
        create table if not exists obs(scanned text, series text, d1 text, d2 text, price real,
            primary key(scanned, series, d1, d2));
        create table if not exists fetched(scanned text, req text, primary key(scanned, req));
        create table if not exists calls(day text, engine text);
        create table if not exists alerts(day text, watch text, d1 text, d2 text, item text,
            total real, normal real, kind text, detail text);
        create table if not exists pending(id integer primary key, grp text, head text, body text);
        create table if not exists wider(watch text primary key, day text, data text);
        create table if not exists rejected(day text, watch text, d1 text, d2 text, reason text);
        create table if not exists scans(day text, watch text, note text);""")

    # Emails wait here until GitHub accepts them, so a failed send is retried, not lost.
    def post(self, day, kind, title, body, commit=True):
        self.c.execute("create table if not exists outbox(id integer primary key, day text, kind text, title text, body text, sent text)")
        self.c.execute("insert into outbox(day,kind,title,body) values(?,?,?,?)", (day.isoformat(), kind, title, body))
        if commit: self.c.commit()

    def mail(self, since, kind=None, pending=False):
        if not self.c.execute("select 1 from sqlite_master where name='outbox'").fetchone(): return []
        return self.c.execute("select id,title,body from outbox where day>=? and (? is null or kind=?) and (sent is null or not ?) order by id",
                              (since.isoformat(), kind, kind, pending)).fetchall()

    def used(self, today):
        return self.c.execute("select count(*) from calls where day like ?", (today.isoformat()[:7] + "%",)).fetchone()[0]


class App:
    def __init__(self, source, root=HERE, today=None):
        self.src, self.root, self.today = source, Path(root), today or date.today()
        cfg = tomllib.loads((HERE / "presets.toml").read_text("utf-8"))
        self.s, self.trips, self.cats = cfg["settings"], cfg["trip"], cfg["category"]
        self.db = Store(self.root / "prices.sqlite"); self.fetched = set()    # requests made by this run
        self.wfile = self.root / "watches.json"
        self.watches = self.read(self.wfile, [])

        # Scanner findings live in their own file, so scans never edit your list.
        self.rfile = self.root / "resolved.json"
        self.found = self.read(self.rfile, {})
        for w in self.watches: w.update(self.found.get(self.rkey(w), {}))

    @staticmethod
    def read(f, none):
        """A missing or empty file means nothing yet. Notepad and PowerShell can add an invisible mark at the start, which is ignored."""
        text = f.read_text("utf-8-sig").strip() if f.exists() else ""
        try: out = json.loads(text) if text else none
        except ValueError as e: raise SystemExit(f"{f.name} is damaged and could not be read ({e}). Nothing was changed.") from None
        if not isinstance(out, type(none)): raise SystemExit(f"{f.name} does not hold what it should. Nothing was changed.")
        return out

    def rkey(self, w):
        return json.dumps([w["destination"], w.get("origin") or self.s["origin"], self.s["country"], self.cats.get(w["category"], {}).get("hotel_class"), w.get("hotel_names")], ensure_ascii=False)

    def save(self):
        self.wfile.write_text(json.dumps([{k: v for k, v in w.items() if k not in RESOLVED} for w in self.watches], indent=2, ensure_ascii=False) + "\n", "utf-8")

    def call(self, **p):
        if self.db.used(self.today) >= self.s["monthly_call_cap"]:
            raise BudgetReached(f"monthly cap of {self.s['monthly_call_cap']} calls reached")
        # Logged before the request, so the count can only overstate usage.
        self.db.c.execute("insert into calls values(?,?)", (self.today.isoformat(), p["engine"]))
        self.db.c.commit()
        return self.src.get(**p)

    # ------------------------------------------------------------ the watch
    def rules(self, w):
        t, c = self.trips[w["trip"]], self.cats[w["category"]]
        g = lambda k: t.get("long_haul_" + k, t[k]) if w.get("long_haul") else t[k]
        r = {k: g(k) for k in ("days", "depart", "return", "max_stops", "max_outbound_hours")}
        if w.get("direct"): r["max_stops"] = 0
        own = {k: w[k] for k in ("min_discount", "min_saving") if w.get(k) is not None}   # per-watch thresholds win
        return {**r, **c, "cabin": c.get("cabin"), "hotel_class": c.get("hotel_class"), **own}

    def every(self, w): return int(w.get("every_days") or self.s["every_days"])

    def window(self, w):
        a = self.today + timedelta(self.s["min_lead_days"])
        b = self.today + timedelta(self.s["horizon_days"])
        if w.get("from"): a = max(a, D(w["from"]))
        if w.get("to"): b = min(b, D(w["to"]))
        return a, b

    def span(self, w):
        """Dates to fetch: your window plus 60 days either side, so a narrow window still has a normal to compare with."""
        a, b = self.window(w)
        return max(self.today + timedelta(self.s["min_lead_days"]), a - timedelta(60)), min(self.today + timedelta(self.s["horizon_days"]), b + timedelta(60))

    def feasible(self, w):
        """Whether any departure in the window fits the trip's weekdays and length."""
        r, (a, b) = self.rules(w), self.window(w)
        return any(DAYS[d.weekday()] in r["depart"] and any(DAYS[(d + timedelta(n)).weekday()] in r["return"] for n in r["days"])
                   for d in (a + timedelta(i) for i in range(min(7, (b - a).days + 1))))

    def check_dates(self, w):
        (a, b), r = self.window(w), self.rules(w)
        if a > b: raise SystemExit(f"Those dates cannot be scanned. Departures from {self.today + timedelta(self.s['min_lead_days']):%d %b %Y} to {self.today + timedelta(self.s['horizon_days']):%d %b %Y} are covered.")
        if not self.feasible(w): raise SystemExit(f"No trip fits those dates. This trip leaves on {' or '.join(r['depart'])}, but the departure dates allowed are {a:%a %d %b} to {b:%a %d %b %Y}.")

    def covers(self, w):
        """What the price includes, in words."""
        r, n = self.rules(w), w.get("travellers", 1); rooms, L = ceil(n / 2), []
        if r["cabin"]: L.append(f"return {r['cabin'].replace('premium', 'premium economy')} flight from {w.get('origin') or self.s['origin_label']}, priced for one adult")
        if r["hotel_class"]: L.append(("your chosen hotel" if w.get("hotel_names") else f"{r['hotel_class']}-star hotel") + (f", {n} people sharing {rooms} room{'s' if rooms > 1 else ''}" if n > 1 else ", one person paying for the room"))
        return "Per person: " + ", plus ".join(L) + "."

    def unchecked(self, w):
        """What nobody has checked about a price, even after the live check."""
        r, n = self.rules(w), w.get("travellers", 1); L = []
        if r["cabin"]: L += ["the length of the return journey"] + (["that every leg is in that cabin"] if r["cabin"] != "economy" else []) + ([f"seats for all {n} of you"] if n > 1 else [])
        if r["hotel_class"] and n > 2: L.append(f"that {ceil(n / 2)} rooms are free")
        return f"Not checked: {', '.join(L)}." if L else ""

    def hint(self, w):
        """Trips have a long-haul version. Without it, far-away places find nothing."""
        t = self.trips[w["trip"]]; h, far = t["max_outbound_hours"], t.get("long_haul_max_outbound_hours")
        return f"Short haul is selected, so flights out of over {h} hours are ignored." if self.rules(w)["cabin"] and far and not w.get("long_haul") else ""

    def scope(self, w):
        """What must match for two watches' prices to be comparable."""
        r = self.rules(w); fly = bool(r["cabin"])
        return (w["trip"], w["category"], bool(w.get("long_haul")), w.get("from"), w.get("to"), *((w.get("origin"), bool(w.get("direct")), tuple(w.get("airlines") or ())) if fly else ()), w["travellers"] if r["hotel_class"] else 1)

    def mixed(self, members): return len({self.scope(w) for w in members}) > 1

    def wide(self, w):
        """The same search without your airline and direct-only choices, or None if that changes nothing or you turned it off."""
        if w.get("exact_only") or not self.rules(w)["cabin"]: return None
        v = {k: x for k, x in w.items() if k not in ("airlines", "direct")}
        return v if w.get("airlines") or self.rules(v)["max_stops"] > self.rules(w)["max_stops"] else None

    def wide_label(self, w):
        v = self.wide(w); n = self.rules(v)["max_stops"]
        return ("any airline" if w.get("airlines") else airline_label(w) or "any airline") + (f", up to {n} stop{'s' if n > 1 else ''}" if n else ", direct")

    def cost(self, w):
        """Calls for one scan, excluding confirmation searches. Includes looking wider, if you limited the airline or stops."""
        v = self.wide(w); r, (a, b) = self.rules(w), self.span(w)
        return self.exact_cost(w) + (len(r["days"]) * max(0, ceil(((b - a).days + 1) / 200)) + 1 if v else 0)

    def exact_cost(self, w):
        r, (a, b) = self.rules(w), self.span(w)
        chunks = max(0, ceil(((b - a).days + 1) / 200))
        n = len(r["days"]) * chunks if r["cabin"] else 0
        if r["hotel_class"]: n += len(w.get("hotels") or []) or self.s["hotels_per_watch"]
        return n

    def add(self, dest, trip, cat, **opt):
        if trip not in self.trips: raise SystemExit(f"Unknown trip type '{trip}'. Choose from: {', '.join(self.trips)}")
        if cat not in self.cats: raise SystemExit(f"Unknown category '{cat}'. Choose from: {', '.join(self.cats)}")
        for k in ("from", "to"):
            if opt.get(k):
                try: D(opt[k])
                except ValueError: raise SystemExit(f"'{opt[k]}' is not a YYYY-MM-DD date")
        w = {"destination": dest.strip(), "trip": trip, "category": cat, **{k: v for k, v in opt.items() if v or (k == "min_saving" and v == 0)}}
        w["airlines"] = parse_airlines(w.get("airlines"))
        if not w["airlines"]: del w["airlines"]
        elif not self.cats[cat].get("cabin"): raise SystemExit("An airline can only be chosen for a category that includes flights.")
        if not w["destination"]: raise SystemExit("Enter a destination.")
        w.setdefault("travellers", 1)
        check_alerts(w)
        same = lambda x: {k: x.get(k) for k in ("destination", "trip", "category", "origin", "long_haul", "direct", "travellers", "from", "to", "hotel_names", "airlines")}
        if any(same(x) == same(w) for x in self.watches): raise SystemExit(f"You already have this search for {w['destination']}. To change its alerts or group, use Settings on that search.")
        base = re.sub(r"[^a-z0-9]+", "-", f"{dest} {trip} {cat} {airline_label(w)}".lower()).strip("-")
        # The random ending means an id is never reused, even after removal: a search added again is due at once and can alert
        # afresh. Price history is stored by route, not by id, so it still counts towards "normal".
        i = f"{base}-{secrets.token_hex(3)}"
        w = {"id": i, **w, "status": "active", "added": self.today.isoformat()}
        self.check_dates(w)
        self.watches.append(w); self.save()
        return w

    def group_name(self, name):
        """Tidy a group name, reusing the spelling of an existing group."""
        name = " ".join((name or "").split())
        if len(name) > 60: raise SystemExit("Keep the group name to 60 characters or fewer.")
        if not name: return ""
        return next((w["group"] for w in self.watches if w.get("group", "").lower() == name.lower()), name)

    def set_group(self, w, name):
        name = self.group_name(name)
        if name: w["group"] = name
        else: w.pop("group", None)

    def add_many(self, dests, trip, cat, group="", **opt):
        """One watch per destination, with the same settings. Either all are added or none."""
        names = list({d.strip().lower(): d.strip() for d in reversed(dests) if d.strip()}.values())[::-1]; group = self.group_name(group)
        if not names: raise SystemExit("Enter a destination.")
        if len(names) > 10: raise SystemExit("Add up to 10 destinations at a time.")
        if len(names) > 1 and not group: raise SystemExit("Give the group a name, so these destinations can be compared.")
        if len(names) > 1 and opt.get("hotel_names"): raise SystemExit("Named hotels only work with one destination. Leave hotels empty, or add each destination separately.")
        before = list(self.watches)
        try: return [self.add(d, trip, cat, group=group, **opt) for d in names]
        except SystemExit as e:
            self.watches[:] = before; self.save()
            raise SystemExit(f"Nothing was added. {e}" if len(names) > 1 else str(e)) from None

    def by_group(self, watches):
        """[(group name or "", its watches)]: groups in the order first added, then the ungrouped ones."""
        out = {}
        for w in watches: out.setdefault(w.get("group", ""), []).append(w)
        return [(g, out[g]) for g in sorted(out, key=lambda g: not g)]

    def resolve(self, w):
        """Turn names into ids once, then keep them in resolved.json for inspection."""
        r = self.rules(w)
        if r["cabin"]:
            for side in ("origin", "dest"):
                if w.get(side + "_id"): continue
                name = w["destination"] if side == "dest" else w.get("origin") or self.s["origin"]
                if re.fullmatch(r"[A-Z]{3}|/[mg]/\w+", name):
                    w[side + "_id"] = name
                    w[side + "_resolved"] = self.s["origin_label"] if name == self.s["origin"] else name
                    continue
                out = self.call(engine="google_flights_autocomplete", q=name, gl=self.s["country"], hl="en", exclude_regions="true")
                hit = next((x for x in dicts(out.get("suggestions")) if x.get("id") and any(a.get("id") for a in dicts(x.get("airports")))), None)
                if not hit: raise DataError(f"no airport or city found for '{name}'")
                w[side + "_id"] = hit["id"]
                w[side + "_resolved"] = f"{hit.get('name')} ({', '.join([a['id'] for a in dicts(hit['airports']) if a.get('id')][:4])}); {hit.get('description', '')}".rstrip("; ")
        if r["hotel_class"] and not w.get("hotels"):
            d = self.today + timedelta(60); common = dict(engine="google_hotels", check_in_date=d.isoformat(),
                check_out_date=(d + timedelta(2)).isoformat(), currency=self.s["currency"], gl=self.s["country"], hl="en")
            found = []
            if w.get("hotel_names"):
                for n in w["hotel_names"]:
                    out = self.call(q=f"{n} {w['destination']}", **common)
                    p = out if out.get("property_token") else next(iter(dicts(out.get("properties"))), None)
                    if not p or not p.get("property_token") or not p.get("name"): raise DataError(f"hotel not found: '{n}'")
                    found.append(p)
            else:
                out = self.call(q=f"hotels in {w['destination']}", hotel_class=r["hotel_class"], rating=8, **common)
                found = [p for p in dicts(out.get("properties")) if p.get("property_token") and p.get("name")][: self.s["hotels_per_watch"]]
            if not found: raise DataError("no matching hotels found")
            w["hotels"] = [{"name": p["name"], "token": p["property_token"]} for p in found]
        self.found[self.rkey(w)] = {k: w[k] for k in RESOLVED if k in w}
        self.rfile.write_text(json.dumps(self.found, indent=2, ensure_ascii=False) + "\n", "utf-8")

    # -------------------------------------------------------------- fetching
    def series(self, w):
        r = self.rules(w)
        f = "|".join(["F", w.get("origin_id", ""), w.get("dest_id", ""), r["cabin"] or "", str(r["max_stops"]), self.s["currency"], *w.get("airlines", [])])
        ad = min(w["travellers"], 2)
        return f, {h["name"]: f"H|{h['token']}|{ad}|{self.s['currency']}" for h in w.get("hotels", [])}

    def carrier(self, w): return {"include_airlines": ",".join(w["airlines"])} if w.get("airlines") else {}

    def once(self, req, save, fresh=False):
        """Make a request unless this run already has, and save its rows. Unless fresh, today's stored prices from an earlier
        run will also do. Fresh requests also skip SerpApi's own one-hour cache."""
        k = json.dumps(req, sort_keys=True)
        if k in self.fetched or not fresh and self.db.c.execute("select 1 from fetched where scanned=? and req=?", (self.today.isoformat(), k)).fetchone(): return
        save(self.call(**req, **({"no_cache": "true"} if fresh else {})))      # an error here leaves the earlier prices alone
        self.db.c.execute("insert or replace into fetched values(?,?)", (self.today.isoformat(), k)); self.db.c.commit(); self.fetched.add(k)

    def fetch(self, w, fresh=False):
        r, (a, b), t = self.rules(w), self.span(w), self.today.isoformat()
        fs, hs = self.series(w)
        def replace(where, args, rows):                   # the new answer replaces the old one, even if it is empty
            self.db.c.execute(f"delete from obs where scanned=? and series=? and {where}", (t, *args))
            self.db.c.executemany("insert or replace into obs values(?,?,?,?,?)", [(t, args[0], *x) for x in rows])
        if r["cabin"]:
            for days in r["days"]:
                x = a
                while x <= b:
                    y = min(b, x + timedelta(199)); lo, hi = x.isoformat(), y.isoformat()
                    def fare(q):
                        o, i, p = iso(q.get("outbound_date")), iso(q.get("return_date")), num(q.get("price"))
                        return (o, i, p) if o and i and p and lo <= o <= hi and (D(i) - D(o)).days == days else None
                    self.once(dict(engine="google_flights_calendar", departure_id=w["origin_id"], arrival_id=w["dest_id"],
                        type=1, round_trip_days=days, date_range_start=lo, date_range_end=hi,
                        travel_class=CABIN[r["cabin"]], stops=r["max_stops"] + 1, adults=1,
                        currency=self.s["currency"], gl=self.s["country"], hl="en", **self.carrier(w)),
                        lambda out: replace("d1 between ? and ? and julianday(d2)-julianday(d1)=?", (fs, lo, hi, days), calendar_rows(out, fare)), fresh)
                    x = y + timedelta(1)
        for h in w.get("hotels", []) if r["hotel_class"] else []:
            lo, hi = a.isoformat(), (b + timedelta(max(r["days"]))).isoformat()
            def night(q):
                d, p = iso(q.get("date")), num(q.get("extracted_after_taxes_fees")) or num(q.get("extracted_display_price"))
                return (d, "", p) if d and p and lo <= d <= hi else None
            self.once(dict(engine="google_hotels_price_calendar", property_token=h["token"], start_date=lo,
                end_date=hi, adults=min(w["travellers"], 2), currency=self.s["currency"], gl=self.s["country"], hl="en"),
                lambda out: replace("d1 between ? and ?", (hs[h["name"]], lo, hi), calendar_rows(out, night)), fresh)

    # -------------------------------------------------------------- analysis
    def stay(self, w, d1, d2):
        """Hotel check-in and check-out for a trip."""
        i = D(d1) + timedelta(1 if w.get("long_haul") and self.rules(w)["cabin"] else 0)
        return i, D(d2)

    def totals(self, w):
        """{item: [(scan date, out, back, total per person)]} for every permitted date pair."""
        r, (fs, hs), res = self.rules(w), self.series(w), {}
        since = (self.today - timedelta(180)).isoformat()
        def load(s): return self.db.c.execute("select scanned,d1,d2,price from obs where series=? and scanned>=?", (s, since)).fetchall()
        ok = lambda a, b: DAYS[D(a).weekday()] in r["depart"] and DAYS[D(b).weekday()] in r["return"] and (D(b) - D(a)).days in r["days"]
        flights = [(s, a, b, p) for s, a, b, p in load(fs) if ok(a, b)] if r["cabin"] else None
        if not r["hotel_class"]: return {"Flights": flights}
        rooms, n = ceil(w["travellers"] / 2), w["travellers"]
        for name, s in hs.items():
            night = {(sc, d): p for sc, d, _, p in load(s)}; rows = []
            if flights is None:
                cand = {(sc, d, (D(d) + timedelta(k)).isoformat(), 0) for sc, d in night for k in r["days"]}
                cand = [x for x in cand if ok(x[1], x[2])]
            else: cand = flights
            for sc, a, b, f in cand:
                i, o = self.stay(w, a, b)
                ps = [night.get((sc, (i + timedelta(k)).isoformat())) for k in range((o - i).days)]
                if ps and all(ps): rows.append((sc, a, b, f + sum(ps) * rooms / n))
            res[name] = rows
        return res

    def assess(self, w):
        """Every current date pair with its normal price. Returns list of dicts, best first."""
        r, (lo, hi), out, now = self.rules(w), self.window(w), [], self.today.isoformat()
        for item, rows in self.totals(w).items():
            groups, today = {}, self.today.toordinal()
            for s, a, b, p in rows:                       # (scan day, departure, price) by trip length and weekday
                da = D(a); groups.setdefault(((D(b) - da).days, da.weekday()), []).append((D(s).toordinal(), da.toordinal(), p))
            scans = sorted({D(s) for s in {x[0] for x in rows} if D(s) < self.today})
            mature = len(scans) >= 5 and (scans[-1] - scans[0]).days >= 28
            for s, a, b, p in rows:
                if s != now or not lo <= D(a) <= hi: continue
                da, n = D(a), (D(b) - D(a)).days
                dep = da.toordinal(); lead = dep - today
                peer = [x for x in groups[n, da.weekday()] if abs(x[1] - dep) <= 60]
                cur = [x[1:] for x in peer if x[0] == today and x[1] != dep]
                old = [x for x in peer if x[0] < today]
                close = [x[1:] for x in old if abs(x[1] - x[0] - lead) <= 45]
                if mature and len(close) >= 12: base, kind = close, "established"
                elif mature and len(old) >= 12: base, kind = [x[1:] for x in old], "established"
                elif len(cur) >= 6: base, kind = cur, "provisional"
                else: base, kind = [], "none"             # too few comparable dates to call anything normal
                normal = typical(base, dep) if base else None
                out.append(self.judge(w, r, dict(item=item, out=a, back=b, normal=normal, kind=kind, n=len(base)), p))
        return sorted(out, key=lambda x: (x["disc"] is None, -(x["disc"] or 0), x["total"]))

    @staticmethod
    def judge(w, r, x, total):
        """Two independent tests: cheap against normal, and at or below your own target price."""
        n, t = x["normal"], w.get("target_price")
        x.update(total=total, saving=n - total if n else None, disc=1 - total / n if n else None)
        x["cheap"] = bool(n and not w.get("target_only") and x["disc"] >= r["min_discount"] and x["saving"] >= r["min_saving"])
        x["target"] = bool(t and total <= t)
        x["hit"] = x["cheap"] or x["target"]
        return x

    def confirm(self, w, x):
        """Re-price the exact dates live. Returns (ok, reason, details). No details means that it is already covered by an alert."""
        r, total, det, dear = self.rules(w), 0, [], False
        if r["cabin"]:
            o = self.call(engine="google_flights", departure_id=w["origin_id"], arrival_id=w["dest_id"], type=1,
                outbound_date=x["out"], return_date=x["back"], travel_class=CABIN[r["cabin"]], stops=r["max_stops"] + 1,
                adults=1, currency=self.s["currency"], gl=self.s["country"], hl="en", no_cache="true", **self.carrier(w))
            its = [i for i in dicts(o.get("best_flights")) + dicts(o.get("other_flights")) if num(i.get("price"))]
            if not its: return False, "fare no longer returned", None
            its = [i for i in its if num(i.get("total_duration")) and dicts(i.get("flights"))]
            if not its: return False, "fare came without a journey time or flight details", None
            fit = [i for i in its if i["total_duration"] <= r["max_outbound_hours"] * 60 and len(dicts(i["flights"])) <= r["max_stops"] + 1]
            if not fit: return False, "no fare within the limits on journey time and stops", None
            i = min(fit, key=lambda i: i["price"]); total += i["price"]
            rng = sub(o.get("price_insights")).get("typical_price_range")
            rng = rng if isinstance(rng, list) and len(rng) == 2 and all(map(num, rng)) else None
            dear = bool(rng and i["price"] > rng[1])
            legs = dicts(i["flights"]); m = int(i["total_duration"])
            det.append(f"Flight {money(i['price'], self.s)}pp: {', '.join(dict.fromkeys(str(l.get('airline') or 'airline not given') for l in legs))}, "
                       f"{['direct', '1 stop'][len(legs) - 1] if len(legs) < 3 else f'{len(legs) - 1} stops'}, {m // 60}h{m % 60:02d} outbound")
            other = [str(l["airline"]) for l in legs if w.get("airlines") and w["airlines"][0] not in ALLIANCES and l.get("airline") and str(l.get("flight_number") or "")[:2] not in w["airlines"]]
            if other: det.append(f"Check before booking: includes a flight sold by {', '.join(dict.fromkeys(other))}")
            det.append(f"Google's typical range: {money(rng[0], self.s)}–{money(rng[1], self.s)}" if rng else "Google gave no typical range for this fare")
            link = sub(o.get("search_metadata")).get("google_flights_url")
            if link: det.append(f"[Open in Google Flights]({link})")
        if r["hotel_class"]:
            h = next(h for h in w["hotels"] if h["name"] == x["item"]); i, o_ = self.stay(w, x["out"], x["back"])
            o = self.call(engine="google_hotels", q=h["name"], property_token=h["token"], check_in_date=i.isoformat(),
                check_out_date=o_.isoformat(), adults=min(w["travellers"], 2), currency=self.s["currency"], gl=self.s["country"], hl="en", no_cache="true")
            p = num(sub(o.get("total_rate")).get("extracted_lowest"))
            if not p: return False, "hotel unavailable for the full stay", None
            total += p * ceil(w["travellers"] / 2) / w["travellers"]
            det.append(f"Hotel {money(p, self.s)} per room for {(o_ - i).days} nights: {h['name']}, {i:%a %d %b}–{o_:%a %d %b}")
        self.judge(w, r, x, total)
        if not x["hit"]: return False, f"live price {money(total, self.s)}pp is no longer low enough", None
        x["cheap"], x["target"] = self.news(w, x)         # from here on, only what has not been said already
        if not x["cheap"] and not x["target"]: return True, "", None
        if dear and not x["target"]: return False, "fare is above Google's typical range", None
        if x["target"]: det.insert(0, f"At or below your {money(w['target_price'], self.s)} target")
        return True, "", det + [y for y in (self.covers(w), self.unchecked(w)) if y]

    def news(self, w, x):
        """(deal, target): which of the two reasons to alert has not already been used in the last 30 days, unless now 5%+ cheaper.
        Deals are tracked by date, within a week. A target is tracked for the whole watch: one alert, not one per date."""
        old = self.db.c.execute("select d1,total from alerts where watch=? and day>=?", (w["id"], (self.today - timedelta(30)).isoformat())).fetchall()
        deal = x["cheap"] and not any(abs((D(d) - D(x["out"])).days) <= 7 and x["total"] > .95 * t for d, t in old)
        return deal, x["target"] and not any(t <= w["target_price"] and x["total"] > .95 * t for _, t in old)

    # ------------------------------------------------------------------ scan
    def candidates(self, hits):
        """Best date of each cluster first (dates within 7 days), then the neighbours of any that failed the live check.
        The caller sends back "alerted", "failed" or "no fare" (the flight itself is gone, whichever hotel) for each."""
        near = lambda x, days: any(abs((D(x["out"]) - d).days) <= 7 for d in days)
        done, failed, tried, gone = [], [], set(), set()
        for neighbours in (False, True):
            for x in hits:
                k, trip = (x["item"], x["out"], x["back"]), (x["out"], x["back"])
                if k in tried or trip in gone or near(x, done) or (near(x, failed) and not neighbours): continue
                tried.add(k); how = yield x
                (done if how == "alerted" else failed).append(D(x["out"]))
                if how == "no fare": gone.add(trip)

    def check(self, w, found, alerts):
        """Re-price the most promising dates live, adding those that pass to alerts and recording those that fail."""
        tries = 0
        hits = sorted((x for x in found if x["hit"]), key=lambda x: (not x["target"], x["total"] if x["target"] else -x["disc"]))
        queue = self.candidates([x for x in hits if any(self.news(w, x))]); x = next(queue, None)
        while x and tries < self.s["max_checks_per_watch"]:
            how = "alerted"
            if any(self.news(w, x)):                      # an alert a moment ago may already cover it
                tries += 1; ok, why, det = self.confirm(w, x)
                if not ok:
                    how = "no fare" if "fare" in why else "failed"
                    self.db.c.execute("insert into rejected values(?,?,?,?,?)", (self.today.isoformat(), w["id"], x["out"], x["back"], why))
                elif det:
                    self.db.c.execute("insert into alerts values(?,?,?,?,?,?,?,?,?)", (self.today.isoformat(), w["id"], x["out"], x["back"], x["item"], x["total"], x["normal"], x["kind"], json.dumps(det)))
                    # Saved together with its email text, so an alert can never be recorded as sent and then lost.
                    self.db.c.execute("insert into pending(grp,head,body) values(?,?,?)", (w.get("group", ""), self.headline(w, x), self.describe(w, x, det)))
                    self.db.c.commit(); alerts.append((w, x, det))
            try: x = queue.send(how)
            except StopIteration: break

    def scan(self, only=None, force=False, fresh=None):
        """Scan what is due, or one watch now. Asking for one watch (or --force) fetches new prices even if it was scanned today."""
        fresh = bool(only or force) if fresh is None else fresh
        last = dict(self.db.c.execute("select watch,max(day) from scans where note='ok' group by watch"))
        todo = [w for w in self.watches if w["status"] == "active" and (not only or w["id"] == only)]
        if only and not todo: raise SystemExit(f"No active watch with id '{only}'")
        todo.sort(key=lambda w: last.get(w["id"], ""))    # longest-waiting first if budget runs short
        alerts, problems, scanned = [], [], []
        for w in todo:
            if not (force or only) and w["id"] in last and (self.today - D(last[w["id"]])).days < self.every(w): continue
            if not self.feasible(w): continue             # its dates have passed
            note = "ok"
            try:
                self.resolve(w); self.fetch(w, fresh)
                found = self.assess(w)
                if not found: raise DataError(" ".join(["no prices were returned for these dates.", self.hint(w)]).strip())
                self.check(w, found, alerts)
            except (DataError, BudgetReached) as e:
                note = str(e); problems.append((w["id"], note))
            except Exception as e:                        # one bad reply must not stop the other watches, but it is still reported
                self.db.c.rollback(); note = f"unexpected problem, {type(e).__name__}: {e}"; problems.append((w["id"], note))
            self.db.c.execute("insert into scans values(?,?,?)", (self.today.isoformat(), w["id"], note)); self.db.c.commit(); scanned.append(w)
        for w in scanned: self.look_wider(w, fresh)       # last, so it never takes lookups that an exact request needs
        self.queue(); self.status(problems)
        if not only: self.summary(problems)
        return alerts, problems

    def look_wider(self, w, fresh=False):
        """Price the search without your airline and direct-only choices, and name the flights if that is cheaper or your exact
        request has no prices. It never alerts, and a failure here does not count as a failed scan."""
        v = self.wide(w); t = self.today.isoformat()
        if not v or not v.get("dest_id") or not v.get("origin_id"): return
        data = dict(note="", out="", back="", options=[])
        try:
            self.fetch(v, fresh); mine, found = self.assess(w), sorted(self.assess(v), key=lambda x: x["total"])
            best = min((x["total"] for x in mine), default=None)
            better = [x for x in found if best is None or x["total"] < best * .98]
            # The calendar cannot filter by journey time, so its cheapest price may be for a flight that is too long. Each low
            # price is looked up live, moving on to a clearly different one until the live fare agrees. Three lookups at most.
            for _ in range(3):
                if not better: break
                x = better[0]; opts, long = self.flights(v, x); fare, = self.db.c.execute("select price from obs where scanned=? and series=? and d1=? and d2=?", (t, self.series(v)[0], x["out"], x["back"])).fetchone()
                live = opts[0]["price"] + x["total"] - fare if opts else None
                if live and (not data["options"] or live < data["live"]): data.update(out=x["out"], back=x["back"], options=opts, live=round(live))
                if live and live <= x["total"] * 1.02: break
                if not data.get("missed"): data["missed"] = dict(out=x["out"], back=x["back"], total=round(x["total"]), minutes=long["minutes"] if long and long["price"] <= fare * 1.02 else None)
                better = [y for y in better if y["total"] > x["total"] * 1.02 and y["total"] < data.get("live", 1e9) * .98]
        except (DataError, BudgetReached) as e: data["note"] = f"Other options could not be checked: {e}"
        except Exception as e: self.db.c.rollback(); data["note"] = f"Other options could not be checked: {type(e).__name__}"
        self.db.c.execute("insert or replace into wider values(?,?,?)", (w["id"], t, json.dumps(data))); self.db.c.commit()

    def flights(self, v, x):
        """Live look at one set of dates: the cheapest fare for each airline and number of stops, up to four, and the
        cheapest one left out for taking too long."""
        r = self.rules(v)
        o = self.call(engine="google_flights", departure_id=v["origin_id"], arrival_id=v["dest_id"], type=1, outbound_date=x["out"], return_date=x["back"],
            travel_class=CABIN[r["cabin"]], stops=r["max_stops"] + 1, adults=1, currency=self.s["currency"], gl=self.s["country"], hl="en", no_cache="true")
        best, long = {}, None
        for i in dicts(o.get("best_flights")) + dicts(o.get("other_flights")):
            legs, p, m = dicts(i.get("flights")), num(i.get("price")), num(i.get("total_duration"))
            if not p or not m or not legs or len(legs) > r["max_stops"] + 1: continue
            if m > r["max_outbound_hours"] * 60:
                if not long or p < long["price"]: long = dict(price=p, minutes=int(m))
                continue
            k = " and ".join(dict.fromkeys(str(l.get("airline") or "airline not given") for l in legs)), len(legs) - 1
            if k not in best or p < best[k][0]: best[k] = p, int(m)
        return [dict(price=round(p), airline=k[0], stops=k[1], minutes=m) for k, (p, m) in sorted(best.items(), key=lambda b: b[1][0])][:4], long

    def other(self, w, mine):
        """What looking wider found, set against mine (the prices for the exact request). None if there is nothing to show."""
        v = self.wide(w); got = v and self.db.c.execute("select day,data from wider where watch=?", (w["id"],)).fetchone()
        if not got: return None
        now, d = self.today.isoformat(), json.loads(got[1]); xs = [x for x in self.latest(v, got[0]) if x["out"] >= now]
        if d["out"] < now: d.update(out="", back="", options=[], missed=None)
        cal = min(xs, key=lambda x: x["total"], default=None); low = cal and dict(total=cal["total"], out=cal["out"], back=cal["back"], live=False)
        if d["options"]:                                  # a fare that was found beats a calendar price that was not
            shown = next((x["total"] for x in xs if (x["out"], x["back"]) == (d["out"], d["back"])), None); live = d.get("live") or d["options"][0]["price"]
            if "live" not in d and shown and live > shown * 1.02: d["missed"] = dict(out=d["out"], back=d["back"], total=shown, minutes=None)      # saved by an earlier version
            low = dict(total=live, out=d["out"], back=d["back"], live=True)
        m = d.get("missed"); why = ""
        if m: why = f"The price calendar shows {money(m['total'], self.s)} for {D(m['out']).day} {D(m['out']):%b} to {D(m['back']).day} {D(m['back']):%b %Y}, but " + (f"that flight takes {m['minutes'] // 60}h{m['minutes'] % 60:02d} out, over your limit of {self.rules(w)['max_outbound_hours']} hours." if m["minutes"] else "no flight within your limits was found at that price.")
        best = min((x["total"] for x in mine), default=None); months = {}
        for i, L in enumerate((mine, xs)):
            for x in L: m = months.setdefault(x["out"][:7], [None, None]); m[i] = min(m[i] or 1e9, x["total"])
        return dict(d, why=why, label=self.wide_label(w), day=got[0], hotel=bool(self.rules(w)["hotel_class"]), low=low,
                    saving=best - low["total"] if low and best else None, months=[[m, *months[m]] for m in sorted(months)], dates=sorted({x["out"] for x in xs}))

    def gaps(self, w, day, xs, other=None):
        """Stretches of two weeks or more, within your dates, for which no price came back."""
        if not day or not xs: return []
        real, self.today = self.today, D(day); a, b = self.window(w); self.today = real; r, have, runs = self.rules(w), {x["out"] for x in xs}, []
        want = [d for d in (a + timedelta(i) for i in range((b - a).days + 1)) if d >= real and DAYS[d.weekday()] in r["depart"] and any(DAYS[(d + timedelta(n)).weekday()] in r["return"] for n in r["days"])]
        new = True
        for d in want:
            if d.isoformat() in have: new = True; continue
            if new: runs.append([d, d])
            runs[-1][1], new = d, False
        out = []
        for lo, hi in runs:
            if (hi - lo).days < 13: continue
            why = "They may not be on sale yet." if hi == want[-1] and (hi - D(day)).days > 270 else "What you asked for may not run then, or may be sold out."
            wider = other and any(lo.isoformat() <= x <= hi.isoformat() for x in other["dates"])
            out.append(f"No prices for departures from {lo.day} {lo:%b %Y} to {hi.day} {hi:%b %Y}. {why}" + (f" There are prices with {other['label']}." if wider else ""))
        return out

    def steps(self, w, xs):
        """Some fares move in fixed steps: most dates cost exactly the lowest one, so "normal" is that fare and a discount rule
        needs a deep sale. Returns that fare, what would alert, and a target to consider."""
        r = self.rules(w)
        if not r["cabin"] or r["hotel_class"] or len(xs) < 20: return None
        top, n = collections.Counter(round(x["total"]) for x in xs).most_common(1)[0]
        if n < .4 * len(xs) or sum(x["total"] < top * .97 for x in xs) > .05 * len(xs): return None
        need = min(top * (1 - r["min_discount"]), top - r["min_saving"]); unit = 50 if top >= 500 else 5; idea = int(top * .85 // unit * unit)
        return dict(price=top, n=n, of=len(xs), need=max(0, round(need)), idea=idea if idea > need and not w.get("target_price") else None)

    def early(self, w, xs):
        """Until there is history, a sale that cuts every date looks normal."""
        if not any(x["kind"] == "provisional" for x in xs): return ""
        days = [D(d) for d, in self.db.c.execute("select distinct day from scans where watch=? and note='ok' order by day", (w["id"],))]
        if not days: return ""
        when = max(days[0] + timedelta(28), days[-1] + timedelta(max(1, 6 - len(days)) * self.every(w)))
        return f"Until about {when.day} {when:%b %Y}, prices are only compared with each other, so a sale that cuts every date at once will not count as a discount. " + ("Your target price covers this." if w.get("target_price") else "A target price would cover this.")

    def notes(self, w, day, xs, other=None):
        """The same points in words, for the weekly email and STATUS.md."""
        L, s = self.gaps(w, day, xs, other), self.steps(w, xs)
        if s: L.append(f"Lowest usual fare: {money(s['price'], self.s)}, on {s['n']} of {s['of']} possible trips." + ("" if w.get("target_only") else f" A discount alert needs {money(s['need'], self.s)} or less.") + (f" Consider a target price, such as {money(s['idea'], self.s)}." if s["idea"] else ""))
        if self.early(w, xs): L.append(self.early(w, xs))
        if other and other["low"]:
            x, save = other["low"], other["saving"] if other["low"]["live"] else None; many = [f"{o['airline']}, {'direct' if not o['stops'] else str(o['stops']) + ' stop' + 's' * (o['stops'] > 1)}, {money(o['price'], self.s)}" for o in other["options"]]
            L.append(f"With {other['label']}: {'from' if x['live'] else 'calendar price, not confirmed,'} {money(x['total'], self.s)}, {D(x['out']):%a %d %b} to {D(x['back']):%a %d %b %Y}" + ("" if save is None else f", {money(save, self.s)} less than your exact request" if save >= 1 else ", no cheaper than your exact request") + "."
                     + (f" Found: {'; '.join(many)}." if many else ""))
        if other and other["why"]: L.append(other["why"])
        if other and other["note"]: L.append(other["note"])
        return L

    def describe(self, w, x, det):
        L = [f"## {self.headline(w, x)}",
             f"{D(x['out']):%a %d %b %Y} to {D(x['back']):%a %d %b %Y} · {w['trip']} · {w['category']}{' · ' + airline_label(w) if w.get('airlines') else ''}", ""] + [f"- {d}" for d in det]
        L.append(f"- Price checked {self.today:%a %d %b %Y}")
        if x["normal"]: L.append(f"- Normal is c. {money(x['normal'], self.s)} per person")
        L.append("- Too few comparable dates to say what is normal" if not x["normal"] else f"- Baseline: {x['kind']}, {x['n']} comparable prices" + ("" if x["kind"] == "established" else
                 ". **Provisional:** compared only with other dates seen today, not with price history"))
        return "\n".join(L) + "\n"

    def queue(self):
        """Turn saved alerts into emails: one per group, and one for everything ungrouped, so a group's can be shared on its own.
        Runs after each scan and again before sending, so alerts from a scan that broke off still go out."""
        out = {}
        for grp, head, body in self.db.c.execute("select grp,head,body from pending order by id"): out.setdefault(grp, []).append((head, body))
        for g in sorted(out, key=lambda g: not g):
            more = len(out[g]) - 1
            self.db.post(self.today, "alert", (f"{g}: " if g else "") + out[g][0][0] + (f" (+{more} more)" if more else ""), "\n".join(b for _, b in out[g]), commit=False)
        self.db.c.execute("delete from pending"); self.db.c.commit()

    def headline(self, w, x):
        return f"{w['destination']}: {money(x['total'], self.s)} per person, " + (f"at or below your {money(w['target_price'], self.s)} target" if x["target"] else against(x))

    def movement(self, w):
        """Cheapest permitted price at the last scan and about a week earlier, over the same dates."""
        lo, hi = (d.isoformat() for d in self.window(w)); by = {}
        for rows in self.totals(w).values():
            for s, a, b, p in rows:
                if lo <= a <= hi: by.setdefault(s, {})[a, b] = min(p, by.get(s, {}).get((a, b), p))
        if not by: return None, None
        new = max(by); old = max((s for s in by if (D(new) - D(s)).days >= 6), default=None)
        both = by[new].keys() & by[old].keys() if old else ()
        return min(by[new].values()), min(by[new][k] for k in both) - min(by[old][k] for k in both) if both else None

    def summary(self, problems=(), force=False):
        """Queue the weekly email. Catches up if the day itself was missed; the very first scheduled run also sends one."""
        day = self.s.get("summary_day")
        if not day and not force: return
        since = self.today - timedelta((self.today.weekday() - DAYS.index(day)) % 7) if day else self.today
        live = [w for w in self.watches if w["status"] == "active" and self.feasible(w)]
        if not live or (self.db.mail(since, "summary") and not force): return
        L, heads, wrong = ["Prices per person, from each watch's last scan. They are not re-checked live, so confirm before booking.", ""], [], dict(problems)
        seen = {}
        for w in live:
            ls, = self.db.c.execute("select max(day) from scans where watch=? and note='ok'", (w["id"],)).fetchone()
            xs = [x for x in self.latest(w, ls) if x["out"] >= self.today.isoformat()]
            seen[w["id"]] = ls, xs, min(xs, key=lambda x: x["total"], default=None)
        for group, members in self.by_group(live):
          rows = sorted(((seen[w["id"]][2], w) for w in members if seen[w["id"]][2]), key=lambda r: r[0]["total"])
          mixed = self.mixed(members)
          if group:
            row = lambda w, *c: "| " + " | ".join([w["destination"], *([self.covers(w).removeprefix("Per person: ").rstrip(".") + f"; {w['trip'].replace('-', ' ')}"] if mixed else []), *c]) + " |"
            if mixed: rows = [(seen[w["id"]][2], w) for w in members if seen[w["id"]][2]]
            L += [f"## {group}", ""] + (["These searches price different things, so they are not ranked.", ""] if mixed else [])
            L += ["| Destination | " + ("What is priced | " if mixed else "") + "Cheapest | Dates | Against normal |", "|---|---|---|---|" + ("---|" if mixed else "")]
            L += [row(w, money(x["total"], self.s), f"{D(x['out']):%a %d %b} to {D(x['back']):%a %d %b %Y}", against(x)) for x, w in rows]
            L += [row(w, "No prices yet", "", "") for w in members if not seen[w["id"]][2]] + [""]
            if rows: heads.append(f"{group}: " + (f"{len(members)} searches" if mixed else f"{rows[0][1]['destination']} from {money(rows[0][0]['total'], self.s)}"))
          for w in members:
            L += [f"{'###' if group else '##'} {w['destination']}: {w['trip'].replace('-', ' ')}, {w['category'].replace('-', ' ')}{', ' + airline_label(w) if w.get('airlines') else ''}", "", self.covers(w), ""]
            ls, xs, _ = seen[w["id"]]
            if w["id"] in wrong: L += [f"**Last scan failed:** {wrong[w['id']]}", ""]
            info = [f"- {t}" for t in self.notes(w, ls, xs, self.other(w, xs))]
            if not xs: L += ["No prices yet.", "", *info, ""]; continue
            low, move = self.movement(w)
            if low is None: low = min(x["total"] for x in xs)
            if not group: heads.append(f"{w['destination']} from {money(low, self.s)}")
            L.append(f"- **Cheapest: {money(low, self.s)}**" + ("" if move is None else ", unchanged on a week earlier" if abs(move) < 1 else f", {'up' if move > 0 else 'down'} {money(abs(move), self.s)} on a week earlier for the same dates"))
            t = w.get("target_price")
            if t: L.append(f"- Your target is {money(t, self.s)}: " + ("reached" if low <= t else f"{money(low - t, self.s)} to go"))
            n, = self.db.c.execute("select count(*) from alerts where watch=? and day>?", (w["id"], (self.today - timedelta(7)).isoformat())).fetchone()
            L += [f"- Alerts in the past week: {n}", f"- Last scanned: {D(ls):%a %d %b}", *info, "", "| Best value dates | Price | Against normal |", "|---|---|---|"]
            top = []
            for x in xs:
                if len(top) < 3 and all(abs((D(x["out"]) - D(y["out"])).days) > 7 for y in top): top.append(x)
            L += [f"| {D(x['out']):%a %d %b} to {D(x['back']):%a %d %b %Y} | {money(x['total'], self.s)} | {against(x)}{' (provisional)' if x['kind'] == 'provisional' else ''} |" for x in top] + [""]
        L.append(f"Searches used this month: {self.db.used(self.today)} of {self.s['monthly_call_cap']}.")
        self.db.post(self.today, "summary", "Trip Watch weekly: " + (", ".join(heads[:3]) + (f" (+{len(heads) - 3} more)" if len(heads) > 3 else "") or "no prices yet"), "\n".join(L))

    def send(self):
        """Raise queued emails as GitHub issues assigned to you. Anything over a week old is stale and is skipped."""
        self.queue(); failed = 0; repo = os.environ.get("GITHUB_REPOSITORY")
        for i, title, body in self.db.mail(self.today - timedelta(7), pending=True):
            p = subprocess.run(["gh", "issue", "create", "--title", title, "--body-file", "-", "--assignee", os.environ["GITHUB_REPOSITORY_OWNER"], *(["--repo", repo] if repo else [])],
                               input=body, text=True, encoding="utf-8", capture_output=True)
            if p.returncode: failed += 1; print(f"NOT SENT, will retry: {title}: {p.stderr.strip()[-300:]}", file=sys.stderr)
            else: self.db.c.execute("update outbox set sent=? where id=?", (self.today.isoformat(), i)); self.db.c.commit()
        return failed

    def status(self, problems=()):
        used, cap = self.db.used(self.today), self.s["monthly_call_cap"]
        L = [f"# Trip Watch status, {self.today}", "", f"SerpApi calls this month: {used} of {cap}. "
             f"Active watches need c. {self.monthly():.0f} a month before confirmations.", "",
             "| Watch | Status | Best now (pp) | Dates | Normal | vs normal | Baseline | Last good scan |", "|---|---|---|---|---|---|---|---|"]
        for w in self.watches:
            ls = self.db.c.execute("select max(day) from scans where watch=? and note='ok'", (w["id"],)).fetchone()[0]
            xs = self.latest(w, ls)
            if xs:
                x = xs[0]; gap = (f"{-x['disc']:+.0%}" if round(x["disc"], 2) else "same") if x["normal"] else "–"; L.append(f"| {w['id']} | {w['status']} | {money(x['total'], self.s)} | {x['out']} to {x['back']} | {money(x['normal'], self.s) if x['normal'] else '–'} | {gap} | {x['kind']} | {ls} |")
            else: L.append(f"| {w['id']} | {w['status']} | – | – | – | – | – | {ls or 'never'} |")
        L += ["", "## How names were resolved", ""] + [f"- {w['id']}: {w.get('origin_resolved', '–')} → {w.get('dest_resolved', w['destination'])}"
              + ("; hotels: " + ", ".join(h["name"] for h in w["hotels"]) if w.get("hotels") else "") for w in self.watches]
        for w in self.watches:
            ls = self.db.c.execute("select max(day) from scans where watch=? and note='ok'", (w["id"],)).fetchone()[0]; xs = [x for x in self.latest(w, ls) if x["out"] >= self.today.isoformat()]
            info = self.notes(w, ls, xs, self.other(w, xs))
            if info: L += ["", f"## Worth knowing: {w['id']}", ""] + [f"- {t}" for t in info]
        rej = self.db.c.execute("select day,watch,d1,d2,reason from rejected order by rowid desc limit 10").fetchall()
        if rej: L += ["", "## Recent candidates that failed confirmation", ""] + [f"- {a}: {b}, {c} to {d}: {e}" for a, b, c, d, e in rej]
        if problems: L += ["", "## Problems in the last run", ""] + [f"- {a}: {b}" for a, b in problems]
        (self.root / "STATUS.md").write_text("\n".join(L) + "\n", "utf-8")

    def latest(self, w, day):
        """Assessment as it stood at the last good scan."""
        if not day: return []
        real, self.today = self.today, D(day)
        try: return self.assess(w)
        finally: self.today = real

    def monthly(self):
        return sum(self.cost(w) * 30.4 / self.every(w) for w in self.watches if w["status"] == "active")


def against(x):
    if x["disc"] is None: return "no normal price yet"
    if not round(x["disc"], 2): return "the same as normal"
    return f"{abs(x['disc']):.0%} {'below' if x['disc'] >= 0 else 'above'} normal"


def money(x, s): return {"GBP": "£", "EUR": "€", "USD": "$"}.get(s["currency"], s["currency"] + " ") + f"{x:,.0f}"


def check_alerts(w):
    if not .01 <= w.get("min_discount", .2) <= .99: raise SystemExit("The discount must be between 1% and 99%.")
    if not 0 <= w.get("min_saving", 0) < 1e6: raise SystemExit("The minimum saving must be zero or more.")
    if not 0 < w.get("target_price", 1) < 1e6: raise SystemExit("The target price must be above zero.")
    if w.get("target_only") and not w.get("target_price"): raise SystemExit("Set a target price, or untick 'only alert at my target price'.")


def set_alerts(w, **new):
    """Change one watch's alert settings. None goes back to the category's figure (or to no target). Anything left out stays."""
    for k, name in (("min_discount", "discount"), ("min_saving", "minimum saving"), ("target_price", "target price")):
        if isinstance(new.get(k), bool) or not isinstance(new.get(k), (int, float, type(None))): raise SystemExit(f"The {name} must be a number.")
    trial = {k: v for k, v in {**w, **new}.items() if k not in new or v is not None and (k != "target_only" or v)}
    check_alerts(trial); w.clear(); w.update(trial)


# --------------------------------------------------------------------- demo
class Fake:
    """Synthetic prices with the documented SerpApi response shapes. Not market data."""
    def __init__(self, deals=(), level=1.0, live=1.0): self.deals, self.level, self.live, self.n, self.scale = set(deals), level, live, 0, {}
    def fare(self, a, cabin, dest=""):
        d = D(a); base = {1: 700, 2: 1500, 3: 3200, 4: 6000}[int(cabin)]
        p = base * (1.35 if d.month in (7, 8, 12) else 1) * (1 + ((d.toordinal() * 37) % 13 - 6) / 100) * self.level * self.scale.get(dest, 1)
        return round(p * (.62 if a in self.deals else 1))
    def get(self, **p):
        self.n += 1; e = p["engine"]
        if e == "google_flights_autocomplete":
            return {"suggestions": [{"name": p["q"], "type": "city", "description": "synthetic", "id": "/m/" + re.sub(r"\W", "", p["q"].lower()), "airports": [{"id": "AAA"}, {"id": "BBB"}]}]}
        if e == "google_flights_calendar":
            a, b = D(p["date_range_start"]), D(p["date_range_end"])
            assert (b - a).days < 200
            ds = [a + timedelta(i) for i in range((b - a).days + 1)]
            return {"prices": [{"outbound_date": d.isoformat(), "return_date": (d + timedelta(p["round_trip_days"])).isoformat(), "price": self.fare(d.isoformat(), p["travel_class"], p["arrival_id"]) + 40 * ("include_airlines" in p)} for d in ds]}
        if e == "google_flights":
            f = round((self.fare(p["outbound_date"], p["travel_class"], p["arrival_id"]) + 40 * ("include_airlines" in p)) * self.live)
            return {"best_flights": [{"price": round(f * .8), "total_duration": 2400, "flights": [{"airline": "Too Slow Air"}] * 2},
                                     {"price": f, "total_duration": 1010, "flights": [{"airline": "Demo Air"}] * 2}],
                    "price_insights": {"typical_price_range": [2600, 4600]}}
        if e == "google_hotels_price_calendar":
            a, b = D(p["start_date"]), D(p["end_date"])
            return {"prices": [{"date": (a + timedelta(i)).isoformat(), "extracted_after_taxes_fees": 200 + i % 7} for i in range((b - a).days + 1)]}
        if e == "google_hotels":
            if p.get("property_token"): return {"name": "Hotel", "total_rate": {"extracted_lowest": 203 * (D(p["check_out_date"]) - D(p["check_in_date"])).days}}
            return {"properties": [{"name": f"Hotel {i}", "property_token": f"t{i}"} for i in range(5)]}


def demo():
    with tempfile.TemporaryDirectory() as t:
        day = date(2027, 1, 4); deal = "2027-04-15"
        a = App(Fake([deal]), t, day)
        a.add("Cape Town", "long-weekend", "business-flights", long_haul=True)
        a.scan()
        print("SYNTHETIC PRICES: shows the output format only\n")
        for _, title, body in a.db.mail(day): print(f"===== EMAIL: {title}\n\n{body}\n")
        a.db.c.close()


# ---------------------------------------------------------------------- cli
def main():
    P = argparse.ArgumentParser(description="Watch trips for prices materially below normal."); S = P.add_subparsers(dest="cmd", required=True)
    p = S.add_parser("add"); p.add_argument("destination", nargs="+", help="one or more; several need --group"); p.add_argument("--group", default=""); p.add_argument("--trip", required=True); p.add_argument("--category", required=True)
    p.add_argument("--origin", help="city name or airport code; default London"); p.add_argument("--long-haul", action="store_true")
    p.add_argument("--airline", default="", help="airlines or one alliance, e.g. \"BA, Iberia\" or oneworld")
    p.add_argument("--direct", action="store_true"); p.add_argument("--exact-only", action="store_true", help="do not also price other airlines or stops"); p.add_argument("--travellers", type=int, default=1, choices=range(1, 10))
    p.add_argument("--hotels", default="", help="names separated by ;"); p.add_argument("--from", dest="from_"); p.add_argument("--to")
    p.add_argument("--every", type=int, choices=(1, 3, 7, 14), help="days between scans; default 7")
    p.add_argument("--target", type=float, help="also alert at or below this price per person"); p.add_argument("--target-only", action="store_true", help="ignore the discount test")
    def num(v): return v if v == "keep" else None if v == "default" else float(v)
    p.add_argument("--below", type=float, help="alert at this %% below normal; default from the category"); p.add_argument("--saving", type=float, help="and at least this saving per person")
    p = S.add_parser("alerts", help="change when one watch alerts you"); p.add_argument("id")
    for k in ("--below", "--saving", "--target"): p.add_argument(k, type=num, default="keep", help='a number, or "default"')
    p.add_argument("--target-only", action=argparse.BooleanOptionalAction, default="keep")
    S.add_parser("send")
    p = S.add_parser("group", help="move one watch into a group"); p.add_argument("id"); p.add_argument("name")
    for c in ("pause", "resume", "remove"): S.add_parser(c).add_argument("id")
    S.add_parser("list"); S.add_parser("demo")
    p = S.add_parser("ui"); p.add_argument("--demo", action="store_true"); p.add_argument("--port", type=int, default=8765); p.add_argument("--no-browser", action="store_true")
    p = S.add_parser("scan"); p.add_argument("--watch"); p.add_argument("--force", action="store_true")
    n = P.parse_args()
    if n.cmd == "demo": return demo()
    if n.cmd == "ui":
        import webui; return webui.serve(n.port, n.demo, not n.no_browser)
    app = App(SerpApi(os.environ.get("SERPAPI_KEY")) if n.cmd == "scan" else None)
    if n.cmd == "add":
        new = app.add_many([d for a in n.destination for d in a.split(";")], n.trip, n.category, group=n.group, origin=n.origin, airlines=n.airline, long_haul=n.long_haul, direct=n.direct, exact_only=n.exact_only, travellers=n.travellers, every_days=n.every, target_price=n.target, target_only=n.target_only,
                    min_discount=n.below / 100 if n.below is not None else None, min_saving=n.saving,
                    hotel_names=[h.strip() for h in n.hotels.split(";") if h.strip()], **{"from": n.from_, "to": n.to})
        print(*(f"Logged {w['id']}" for w in new), sep="\n")
        if app.wide(new[0]): print(f"Also pricing {app.wide_label(new[0])}, for comparison. This roughly doubles the flight lookups; --exact-only turns it off.")
        print(f"{sum(map(app.cost, new))} calls per scan. All active watches: c. {app.monthly():.0f} of {app.s['monthly_call_cap']} calls a month.")
        if app.hint(new[0]): print(f"NOTE: {app.hint(new[0])} For places further away, add it again as long haul and remove this one.")
        if app.monthly() > app.s["monthly_call_cap"]: print("WARNING: over the cap. Some scans will be delayed. Raise every_days, narrow dates or upgrade the plan.")
    elif n.cmd == "send": sys.exit(1 if app.send() else 0)
    elif n.cmd == "list":
        for w in app.watches: print(f"{w['status']:8} {w['id']}  ({app.cost(w)} calls per scan){'  group: ' + w['group'] if w.get('group') else ''}")
    elif n.cmd == "scan":
        al, pr = app.scan(n.watch, n.force); print(f"{len(al)} alert(s), {len(pr)} problem(s). See STATUS.md")
        for a, b in pr: print(f"PROBLEM {a}: {b}", file=sys.stderr)
        if pr: sys.exit(1)
    else:
        w = next((w for w in app.watches if w["id"] == n.id), None)
        if not w: sys.exit(f"No watch with id '{n.id}'. Run: python tripwatch.py list")
        if n.cmd == "remove": app.watches.remove(w)
        elif n.cmd == "group": app.set_group(w, n.name)
        elif n.cmd == "alerts":
            new = {k: v for k, v in dict(min_discount=n.below / 100 if isinstance(n.below, float) else n.below, min_saving=n.saving, target_price=n.target, target_only=n.target_only).items() if v != "keep"}
            if "target_price" in new and new["target_price"] is None: new["target_only"] = None
            set_alerts(w, **new)
        else: w["status"] = "paused" if n.cmd == "pause" else "active"
        app.save(); print(f"{n.cmd}: {n.id}")

if __name__ == "__main__": main()
