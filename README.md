# Trip Watch

Log a **destination + trip type + category**. It is then scanned weekly until you pause or remove it, and
you are emailed when an exact set of dates is materially below normal.

## Try it first
```
python tripwatch.py ui --demo
```
Opens the page on synthetic prices. No key, account or installation beyond Python 3.11+ is needed.

## Set up
**The code can be public; your trips should not be.** This repository holds code only, and its scheduled scan does nothing
while it is public. To use it, make a private copy, which holds your trips, prices and alert emails and runs the schedule.
GitHub does not allow a private *fork* of a public repository, so this makes an ordinary private repository that can still
pull updates from here.

1. Create a free SerpApi account at https://serpapi.com and copy the API key.
2. With Python 3.11+, git and the GitHub CLI (`gh`) installed and signed in:
   ```
   git clone https://github.com/klotzd/tripwatch my-trips && cd my-trips
   git remote rename origin public
   git remote set-url --push public DISABLED      # so your trips cannot be pushed to the public code
   gh repo create my-trips --private --source . --remote origin --push
   gh repo set-default "$(gh api user --jq .login)/my-trips"
   gh secret set SERPAPI_KEY                      # paste the key when prompted; never put it in a file
   ```
3. Run `python tripwatch.py ui` and add a watch. The first scan starts on GitHub.
4. Open `STATUS.md` in the private repository and check that the origin and destination matched the right cities.

The first run also emails you a summary, so you can check that email reaches you.

**To get code updates later:** in `my-trips`, run `git pull --no-rebase public main && git push`. Your trips and prices are
not in the public repository, so they are not touched. If you edit `presets.toml` in both places, git may ask you to choose.

## Emails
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
30 days only if the price falls a further 5%. Another date that is also well below normal can still alert, as a discount. Use *Only alert at my target price* to ignore discounts.

## Add a watch
**On the page:** `python tripwatch.py ui`, choose *Add a search*, type a city and pick it from the list, choose the rest from the
dropdowns and press *Start watching*. *Current searches*
shows results and settings. The change is pushed to
GitHub and a first scan starts. The page is only for adding and reading: close it and scans carry on.
It is reachable only from the computer it runs on.

**From a phone:** Actions > *Add or change a watch* > Run workflow, and fill in the form.

**From a terminal:** run a command, then `git add -f watches.json && git commit -m "Watches" && git push`.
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
flight and a hotel), they are listed with what each one covers and are not ranked. Also, each group's alerts come in their own email. Each
destination is a separate search, so three destinations use three times the lookups. To add one later, use *Add a
destination* on the group. To move an existing search, use its *Settings*.

**One airline or alliance:** choose it on the page, or use `--airline`. In a terminal, give one alliance (oneworld, Star Alliance,
SkyTeam), or one or more airlines by name or two-character code (`BA, Iberia`). "Normal" is then worked out from those fares
alone. An alert says so if a flight in the itinerary is sold by another airline.

**Other options:** if you limit a search to direct flights or to an airline, each scan also prices the same trip with any airline
and the stops that trip type allows. The search card and weekly email show how much cheaper that is, month by month, and name up to four
real flights. Its headline price is one found live, because the price calendar cannot filter by journey time. It roughly doubles the flight lookups, is always done last, and never sends an alert. To turn it off, choose *Only my
exact request* in the form or *Settings*, or use `--exact-only`.

## When scans run
- GitHub wakes daily at 05:17 UTC (it can start late when GitHub is busy) and scans each watch that is due.
- A watch is due 7 days after its last good scan, or at the frequency you set for it. A failed scan is retried the next day.
- To change the time, edit `cron` in `.github/workflows/scan.yml`.
- Without GitHub nothing is scheduled. Scans then run on your computer, only when you press *Scan now*, and need
  `SERPAPI_KEY` set in the terminal that starts the page.

- *Scan now* (or `scan --watch ID`) always fetches new prices, so each press uses lookups.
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

Some fares move in fixed steps, and most dates cost exactly the lowest one. "Normal" is then that fare, so only a deep sale counts as
a discount. The search card points this out and suggests a target price, 15% lower. That is a starting point, not a forecast.

The card also lists stretches of two weeks or more with no prices, and says until when prices are only provisional.

A below-normal alert needs both the minimum discount and the minimum saving. A target price ignores both.
Either way, the exact dates are re-priced live before you are emailed. A reply with a missing price, journey time or flight
details never alerts. On the page, a deal moves to *Earlier deals* if its search has since failed or missed a scan. If your dates are limited, prices up to 60 days
either side are also fetched for comparison.

## Files
`watches.json` your list · `resolved.json` cities and hotels it matched · `presets.toml` definitions · `prices.sqlite` price history · `STATUS.md` latest position,
calls used, rejected candidates · `save.sh` and `edit.sh` save scan results and list changes on GitHub · `tests.py` offline tests · `python tripwatch.py demo` sample emails, synthetic prices · `webui.py` and `ui.html` the page · `places.json` cities to pick from, with airports from [OurAirports](https://ourairports.com/data/) (public domain)

## Tests
`python tests.py` runs offline. GitHub runs it on Python 3.11, 3.12 and 3.13 for every code change and pull request.

## Known limits
- Without `--long-haul`, most trip types ignore outbound journeys over a few hours, so distant places find nothing. The page warns you.
- Fares are priced for one adult. Seats for a larger party are not checked.
- The page sends your list only to the private repository in `origin`, and checks that it is still private each time. A
  `git push` you type yourself has no such check.
- "Business" is the cabin searched. Check for mixed-cabin legs before booking.
- Only the outbound journey time is checked. Check the return.
- Hotels are up to three pinned properties, not the whole market. Check the choice in `STATUS.md`.
- Packages (e.g. BA Holidays), Avios and member rates are not covered.
- If the monthly cap is hit, scanning stops and says so. The longest-waiting watch goes first next time.
