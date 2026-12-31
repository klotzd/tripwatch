# Trip Watch

Tell it the kind of trip you want: a **destination**, a **trip type** (such as a long weekend) and **what to price** (such as business
flights, or economy flight + 4-star hotel). It checks prices, works out what that trip normally costs, and tells you when exact
dates are well below normal or reach your target price.

![The page, on made-up prices](docs/demo.png)

**Status, December 2026:** an early version for personal use. Real prices load and the first live checks look sound, but scheduled
scans and emails have not yet run for real, and it is not yet known whether its alerts beat free tools. The reasoning, results so
far and plans are in [idea.md](idea.md).

The branch `main` is the released version. The steps below use it. Other branches may hold unfinished work.

There are three ways to use it. Each builds on the one before.

| | You need | You get |
|---|---|---|
| **1. Try the demo** | Python 3.11 or later | The full page on made-up prices |
| **2. Use real prices** | A free SerpApi key | Real scans when you press a button, on your own computer |
| **3. Automate it** | A GitHub account | Weekly scans and emails, with your computer off |

On Windows, type `py` wherever this page says `python`.

## 1. Try the demo
Download the code with git, or use [the ZIP file](https://github.com/klotzd/tripwatch/archive/refs/heads/main.zip). Then, in a terminal:
```
git clone --branch main https://github.com/klotzd/tripwatch
cd tripwatch
python tripwatch.py ui --demo
```
A page opens in your browser. Nothing else needs installing, and nothing leaves your computer.

## 2. Use real prices
1. Create a free account at https://serpapi.com and copy your API key. The free plan allows 250 lookups a month; Trip Watch stops at 240.
2. Set the key in the terminal you will start the page from. Never put it in a file in this folder.

   Windows (PowerShell), which asks for the key and hides it:
   ```
   $env:SERPAPI_KEY = [Net.NetworkCredential]::new('', (Read-Host 'SerpApi key' -AsSecureString)).Password
   ```
   Mac or Linux:
   ```
   read -rs SERPAPI_KEY && export SERPAPI_KEY
   ```
3. Start the page with `python tripwatch.py ui`, choose *Add a search*, and press *Start watching*. The first scan runs at once.
4. Check the *Searching …* line on the search card: it should name the right city and airports.

Your searches and prices stay on your computer. Nothing is scheduled: scans run when you press *Scan now*. The key lasts until you
close the terminal.

**To update:** stop the page with Ctrl+C, run `git pull`, then start it again. If the page says an older copy is still running, close
the other terminal windows first.

## 3. Automate it
**The code can be public; your trips should not be.** The scheduled scan does nothing in a public repository. Instead, make a private
copy, which holds your trips, prices and alert emails and runs the schedule. GitHub does not allow a private *fork* of a public
repository, so this makes an ordinary private repository that can still pull updates from here.

1. Install git and the GitHub CLI (`gh`), and sign in with `gh auth login`.
2. Run these one at a time. They work in PowerShell, and on Mac and Linux:
   ```
   git clone --branch main https://github.com/klotzd/tripwatch my-trips
   cd my-trips
   git remote rename origin public
   git remote set-url --push public DISABLED
   gh repo create my-trips --private --source . --remote origin --push
   gh repo set-default "$(gh api user --jq .login)/my-trips"
   gh secret set SERPAPI_KEY
   ```
   The fourth line stops your trips being pushed to the public code. The last asks for the key and stores it encrypted on GitHub.
3. Run `python tripwatch.py ui` in that folder and add a search. The first scan starts on GitHub.
4. Open `STATUS.md` in the private repository and check that the origin and destination matched the right cities.

The first scheduled run also emails you a summary, so you can check that email reaches you.

**To get code updates later:** in `my-trips`, run `git pull --no-rebase public main`, then `git push`. Your trips and prices are
not in the public repository, so they are not touched. If you edit `presets.toml` in both places, git may ask you to choose.

## What a search card tells you
- **The cheapest dates against normal**, with a chart of every departure date and a table of the best 15.
- **Dates with no prices.** Stretches of two weeks or more are listed, with a likely reason.
- **Fixed-step fares.** On some routes most dates cost exactly the same lowest fare. That fare is then "normal", so only a deep sale
  counts as a discount. The card says so and offers a target price 15% lower. That is a starting point, not a forecast.
- **How far to trust "normal".** For about the first five weekly scans, prices are only compared with each other, so a sale that cuts every
  date at once is missed. A target price covers this.
- **Other options**, if you limited the search to direct flights or to an airline. Each scan then also prices the same trip with any
  airline and the stops that trip type allows, and names up to four real flights. The headline is a fare found live. The month-by-month
  table comes from the price calendar, which cannot filter by journey time, so some of its prices may be for longer flights.

Other options add a little over the same number of flight lookups again, are always done last, and never send an alert. To turn them
off, choose *Only my exact request*, or use `--exact-only`.

## Emails
These need the private copy from step 3.

- **Alerts**, as they are found: a price materially below normal, or at or below your own target price.
- **A summary every Sunday:** cheapest price, change on the week, distance to target and the best dates for each watch.
  Change the day with `summary_day` in `presets.toml`.

Each email is a GitHub issue assigned to you. If none arrive, check that email is ticked for *Participating, @mentions
and custom* at https://github.com/settings/notifications. You can choose the address there too. An email that fails to
send is retried on the next run for up to a week, and a failed scan shows as a failed run. Results are saved before anything
is sent, so a run that breaks off cannot lose an alert. In rare cases the same email can arrive twice.

## When each watch alerts you
Every watch starts with its category's thresholds from `presets.toml`. Change them for one watch when adding it, or later
with *Settings* on the page, the `alerts` action in the GitHub form, or:
```
python tripwatch.py alerts ID --below 30 --saving 400 --target 2500
python tripwatch.py alerts ID --below default --target default      # back to the category setting, no target
```
Anything you leave out is unchanged. The page updates at once; emails use the new settings from the next scan.

### Target prices
A target is per person, for the whole trip. Reaching it sends one alert for the cheapest date, repeated within
30 days only if the price falls a further 5%. Another date that is also well below normal can still alert, as a discount. Choose
*Only my target price* to ignore discounts.

## Add a search
The page says "search"; the commands and files say "watch". They are the same thing.

**On the page:** `python tripwatch.py ui`, choose *Add a search*, type a city and pick it from the list, choose the rest from the
dropdowns and press *Start watching*. *Current searches* shows results and settings. With a private copy, the change is pushed to
GitHub and the first scan runs there, so you can close the page and scans carry on. The page is reachable only from the computer it
runs on.

**From a phone:** in your private copy on GitHub, Actions > *Add or change a watch* > Run workflow, and fill in the form.

**From a terminal:** run a command below. With a private copy, then run `git add -f watches.json`, `git commit -m "Watches"` and `git push`.
```
python tripwatch.py add "Cape Town" --trip long-weekend --category business-flights --long-haul
python tripwatch.py add "Lima" --trip one-week --category luxury-trip --travellers 2 --from 2027-09-01 --to 2027-09-30
python tripwatch.py add "Tokyo" --trip two-weeks --category business-flights --long-haul --airline oneworld
python tripwatch.py add "Copenhagen" --trip weekend --category hotel-5-star --hotels "Hotel A; Hotel B"
python tripwatch.py list | pause ID | resume ID | remove ID
```

**Groups:** compare several destinations for the same kind of trip, under a name such as *Spring weekend*. Press *Add another
destination* and name the group, or in a terminal:
```
python tripwatch.py add "Lisbon" "Rome" "Porto" --group "Spring weekend" --trip weekend --category economy-flights
```
The page and the weekly summary rank a group's destinations by price if the searches price the same thing. If not (say, a
flight and a hotel), they are listed with what each one covers and are not ranked. Each group's alerts come in their own email. Each
destination is a separate search, so three destinations use three times the lookups. To add one later, use *Add a
destination* on the group. To move an existing search, use its *Settings*. *Set % below normal for all* changes the percentage and the
minimum saving for the whole group and leaves everything else, such as target prices, as it is.

**One airline or alliance:** choose it on the page, or use `--airline`, which takes one alliance (oneworld, Star Alliance,
SkyTeam), or one or more airlines by name or two-character code (`BA, Iberia`). "Normal" is then worked out from those fares
alone. An alert says so if a flight in the itinerary is sold by another airline.

## When scans run
- GitHub wakes daily at 05:17 UTC (it can start late when GitHub is busy) and scans each watch that is due.
- A watch is due 7 days after its last good scan, or at the frequency you set for it. A failed scan is retried the next day.
- To change the time, edit `cron` in `.github/workflows/scan.yml`.
- *Scan now* (or `scan --watch ID`) always fetches new prices, so each press uses lookups: about 4 to 10 for a flight search.
- These, and the live re-check before every alert, also bypass SerpApi's one-hour cache.
- Each watch gets up to 5 live re-checks per scan, however many watches are due. Change `max_checks_per_watch` in `presets.toml`.

## Change what the words mean
`presets.toml` defines every trip type (days away, permitted weekdays, stops, journey time) and category
(cabin, hotel stars, discount and saving thresholds). Add a block and it works from the terminal; add its
name to `.github/workflows/watch.yml` to show it in the form.

## How "normal" is calculated
Comparable = same destination, category, trip length and departure weekday, departing within 60 days either side.
- **Provisional** (first 4+ weeks): median of comparable dates in today's scan. Cannot see a sale that cuts every date.
- **Established** (5+ earlier scans over 28+ days): median of comparable prices from up to 180 days of earlier scans,
  matched to a similar booking lead time when there are enough.

The median is taken separately for earlier and later departures and the lower one is used. This stops early September
looking cheap just because August is dear. The cost: genuine deals inside short peaks, such as Christmas, are under-reported.

A below-normal alert needs both the minimum discount and the minimum saving. A target price ignores both.
Either way, the exact dates are re-priced live before you are emailed. A reply with a missing price, journey time or flight
details never alerts. On the page, a deal moves to *Earlier deals* if its search has since failed or missed a scan. If your
dates are limited, prices up to 60 days either side are also fetched for comparison.

## Files
`watches.json` your list · `resolved.json` cities and hotels it matched · `presets.toml` definitions · `prices.sqlite` price history · `STATUS.md` latest position,
calls used, rejected candidates · `save.sh` and `edit.sh` save scan results and list changes on GitHub · `tests.py` offline tests · `python tripwatch.py demo` sample emails, synthetic prices · `webui.py` and `ui.html` the page · `places.json` cities to pick from, with airports from [OurAirports](https://ourairports.com/data/) (public domain)

## Tests
`python tests.py` runs offline. GitHub runs them for every code change and pull request, on Linux (Python 3.11 to 3.13)
and Windows, where it also starts the page.

## Known limits
- The tests use made-up prices. Live results so far are a handful of checks: see [idea.md](idea.md).
- For weekends and long weekends, short haul ignores outbound journeys over 5 or 6 hours. For distant places choose *Long haul* on a long
  weekend; the page warns you.
- Prices come from Google Flights and Google Hotels through one supplier, SerpApi. Always check the price before booking.
- Fares are priced for one adult. Seats for a larger party are not checked.
- The page sends your list only to the private repository in `origin`, and checks that it is still private each time. A
  `git push` you type yourself has no such check.
- In a private copy, a change can be refused if your list was changed on GitHub in the meantime. The page then reports a failure, although
  the change is saved on this computer. If it keeps failing, run `git rebase --abort`, `git fetch` and `git reset --keep origin/main` in the
  folder. If git says that no rebase is in progress, go on. This takes GitHub's version: changes that were not sent are lost, so enter
  them again.
- "Business" is the cabin searched. Check for mixed-cabin legs before booking.
- Only the outbound journey time is checked. Check the return.
- Hotels are up to three pinned properties, not the whole market. Check the choice in `STATUS.md`.
- Packages (e.g. BA Holidays), Avios and member rates are not covered.
- If the monthly cap is hit, scanning stops and says so. The longest-waiting watch goes first next time.
