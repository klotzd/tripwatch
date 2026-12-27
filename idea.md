# Trip Watch: the idea

*Updated 27 December 2026. Competitors and suppliers were checked by web search in December 2026, not tested. Judgements are marked as such.
To try the demo, see [README.md](README.md). If you were sent this for input, start with [the questions at the end](#input-wanted).*

## The pitch

**Tell it the kind of trip you want. It tells you when that trip is unusually cheap.**

Most flight alerts follow a route. People plan trips: "a long weekend in Cape Town, in business class, leaving on a Thursday". Trip
Watch takes that sentence, checks the prices every week, works out what that trip normally costs, and emails you when a specific
set of dates is well below normal or reaches your target price.

- **Your kind of trip.** Destination + trip type + category. The trip type sets the length, weekdays, stops and journey time.
- **The whole cost.** Flight and hotel can be judged on their combined price.
- **Alerts that explain themselves.** Each gives the dates, price, normal price, and how that normal was worked out.
- **Checked before you hear about it.** Exact dates are priced again before an email is sent.
- **It shows what your rules cost you.** Ask for direct flights on one airline, and it also prices other airlines and one-stop flights.
- **Groups.** Compare several destinations for one trip, such as three cities for a spring weekend.
- **Private and cheap to run.** The code is public. Your trips, prices and emails stay in your own private copy.

**Who it is for now:** one person with flexible dates, a few places in mind, and firm views on what makes a trip worth taking.

## Where it stands

| Works with real prices | Works on made-up prices only | Not yet known |
|---|---|---|
| Matching cities and airports | Hotels, and flight + hotel totals | Whether alerts find trips you would book |
| Reading a year of fares | Scheduled scans and emails on GitHub | Whether the thresholds are right |
| Live checks, and alerts shown on the page | Groups, weekly summary, phone form | How accurate prices are on ordinary dates |
| Other airlines and stops, for comparison | "Normal" based on weeks of history | |

### What the first live scans showed
Three real searches, all flights, on one day. Too few to prove anything, but enough to change the product.

- **The price calendar matched the live price in 4 of 5 checks.** All three direct flights matched to the pound. Of two one-stop trips, one
  matched and one did not: the calendar price was 25% below any flight that could be found. So a calendar price is now treated as a
  lead, not an offer. Both prices come through the same supplier, so this still needs comparing with Google Flights itself.
- **Some fares are steps, not curves.** On one long-haul route, two-thirds of possible trips cost exactly the same lowest fare. "25%
  below normal" would miss a 15% sale there. A target price works better, so the page now suggests one.
- **Strict requests hide a lot.** One airline, direct only, had no prices for months of the year. That led to the
  *other options* comparison, which showed what flying direct costs on that route.

**The question that decides everything:** does it find trips you would book that free tools did not tell you about?
A fair test is two or three such alerts in 6 to 8 weeks. If it finds none, stop or change direction.

## Why not use what exists?

| Alternative | What it does well | The gap |
|---|---|---|
| [Google Flights tracking](https://support.google.com/travel/answer/6235879?hl=en) | Free, and can track a route on any dates | Not built around trip type, hotel cost or your own thresholds |
| [Google Flight Deals](https://support.google.com/travel/answer/16497283?hl=en) | Finds fares at least 20% below typical from a plain-English request | A search tool, not a standing watch on your list with your rules |
| [Going](https://going.com/elite) | Business-class deal alerts, $199 a year | US-focused, and about fares rather than whole trips |

Google is the serious threat: it owns the data and could close most of these gaps. **Judgement:** cheap-flight alerts alone are not
defensible. Whole trips, personal rules and group decisions are better ground.

## How it could grow

### 1. Now: prove it
- ~~Run a live scan.~~ Done. Next, compare ordinary and expensive dates with Google Flights, not just cheap ones.
- Watch 3 to 5 trips you would really book, each with a target price.
- Turn on the schedule in a private copy, and confirm that an email arrives.

### 2. Next few weeks: make it useful
**Product**
- Edit a search's trip, airline or dates instead of removing and adding it again.
- Base the suggested target on past sales. Today it is simply 15% below the usual fare.
- Let you choose whether other options can send alerts, and separate "another airline" from "with a stop".
- Show "book, wait or ignore" on each alert, with *useful* and *not useful* buttons.
- Email a group's alerts to the people in it, with opt-in and unsubscribe, and without your target prices or other trips.
- Check return times, seats and cost for the whole party, and warn about mixed cabins.
- **Add homes and apartments** (idea A below).

**Under the bonnet**
- Use Google's typical price range from day one, while price history builds up.
- Learn which routes have fixed-step fares, and judge them by the lowest fare available, not the median.
- Spend lookups where they matter: scan promising trips more often and quiet ones less.
- Keep raw responses and near-misses, so thresholds can be tuned on evidence.
- Use a proper email service, and send a warning if scans stop.

### 3. Later: close to a professional product
**Product**
- Describe a trip in plain English. Hide dates that clash with your calendar.
- Let a group vote, share free dates and split a budget.
- Include Avios, packages and member rates.
- Learn from the alerts you ignore.

**Under the bonnet**
- Hosted app that works on a phone, with logins, a database, monitoring and backups.
- A second or licensed price supplier.
- Thresholds tested on past prices, with a known false-alert rate.
- Price data shared between users, which spreads the cost and shortens the wait for a reliable "normal".

## Two bigger ideas

### A. Places to stay, not just hotels
For a group of six, one house can beat three hotel rooms and change which destination is cheapest. Trip Watch would compare the
cheapest suitable home with hotels, per person, for the same dates.

- **First version:** Google's holiday rentals. [SerpApi's hotel search](https://serpapi.com/google-hotels-api) has a setting for them, with
  filters for bedrooms and bathrooms, so it fits what is already built. Airbnb's own listings may not be included.
- **Airbnb itself is harder.** Its API is for approved partners, and [its terms](https://www.airbnb.com/terms/api) bar scraping. The safe
  version is a ready-filled Airbnb link in each alert, for you to check yourself.
- **Hard part:** a "normal" price. Homes differ far more than hotel rooms, and good ones sell out. Compare the median of similar
  homes, not one property, and include cleaning fees.

### B. A travel agent that works from your list
An AI agent reads your searches, works out what they have in common, and looks for a better version of the same trip. *Other options*
is a small first step, with fixed rules and no AI: it relaxes the airline and the stops. The agent would go further:

- **Another route:** a different departure airport, a stop on the way, or flying into one city and home from another.
- **Another place:** "Lima is 10% above normal. Bogotá suits the same trip and is 30% below."
- **Another shape:** leave a day earlier, stay a night longer, or fly premium economy out and business back.

**Rule: the AI suggests, the code decides.** The agent only proposes options. The scanner prices them, and the same tests decide
whether to alert. It must never state a price that the scanner did not find.

- **First version:** once a week, suggest up to five alternatives for one search, each with a reason. One click starts watching it.
- **Hard part:** lookups. Five more long-haul long weekends, scanned weekly, use about 87 a month out of the current limit of 240.
  A cheap first pass over many destinations is needed before any full scan.
- **Warn about:** separate tickets. If the first flight is late, the second airline may owe you nothing.

## Three moonshots

These are deliberately ambitious. Each could fail for the reason given.

### 1. The year planner: a portfolio of trips
Stop judging trips one at a time. Give it your leave, budget, school holidays and wish list, and it plans the *year*: which trips,
in which order, on which dates.

- **Example:** "Take Lima in May, not October. The saving pays for the autumn weekend, and you use two fewer days of leave."
- It replans as prices move, and holds back some budget for a deal that has not appeared yet.
- **Why it could matter:** nobody chooses a trip in isolation. Each one uses up money and leave that another could have had.
- **Why it could fail:** people may not know, or want to say, how they value one trip against another.
- **Cheapest test:** plan one real year by hand from the price history, and see whether it changes a decision.

### 2. The trip that books itself
You sign a standing instruction: "Any of these four places, a long weekend between March and June, under £1,800 all in, never
before 7am. Book it and tell me." When a trip qualifies, it books, adds it to your calendar, and starts a cancellation countdown.

- After booking it keeps watching, and rebooks if the price falls. [Pruvo](https://clark.com/travel/pruvo-tracks-hotel-price-drops-after-you-book-and-you-keep-the-savings/)
  and [Autopilot](https://thepointsguy.com/travel/autopilot-travel-savings-tool/) already do versions of that part. The new part is
  the instruction that covers the whole journey, from idea to rebooking.
- **Why it could matter:** the best fares are gone before most people open the email.
- **Why it could fail:** trust. One wrong booking outweighs ten good ones. It also brings payments, refunds and travel-seller rules.
- **Cheapest test:** a "would have booked" log. Run it for three months and count the bookings you would have regretted.

### 3. The reverse auction: let destinations compete for you
Turn waiting travellers into buying power. "Forty groups of six want a warm long weekend in March, will go to any of five cities,
and will pay £450 a head." Hotels, airlines and tourist boards bid for them.

- Flexible people are what a half-empty hotel needs, and Trip Watch would know who they are, what they want and their price.
- **Why it could matter:** it moves from *finding* low prices to *causing* them. Google cannot easily copy a network of committed groups.
- **Why it could fail:** it needs many users before any supplier cares, and firm commitments, which flexible people avoid making.
  It could also bias advice towards whoever pays, so paid offers must be labelled and must pass the same "below normal" test.
- **Cheapest test:** take one real group's request to ten hotels by email, and see whether any beats its public price.

**Which first?** The year planner. It needs no partners, payments or crowd, uses data already being collected, and helps with a
single user. The self-booking trip needs a long record of good alerts first. The auction needs a user base that does not exist.

## What could sink it

| Risk | What to do |
|---|---|
| **Alerts are no better than Google's** | Run both side by side for 6 to 8 weeks |
| **One supplier.** Google [dropped its case against SerpApi](https://ppc.land/google-drops-its-serpapi-lawsuit-after-363-days-and-two-dismissals/) in December 2026 but can file again | Keep the supplier easy to replace, and line up a second |
| **Short sales are missed** by weekly scans | Scan promising trips more often |
| **"Normal" is wrong**, so alerts lose trust. Fixed-step fares already show how | Target prices now; record every alert and near-miss, then tune |
| **Calendar prices that cannot be booked** | Always confirm live, and measure how often they disagree |
| **Rules on selling travel**, if flights and hotels are sold or linked together | Take legal advice before earning from bookings |
| **Too much building before any proof.** Already a temptation | Beyond fixes, no new features until the live test passes |

## Order of play

1. Compare prices with Google Flights, start scheduled scans, then 6 to 8 weeks of real alerts beside Google's.
2. If it wins: group emails, homes and apartments, and feedback buttons.
3. Then the travel agent, suggesting only.
4. Then the year planner, tested by hand first.
5. Hosting, booking and the auction only if people outside your own circle keep using it.

## Input wanted

Blunt answers are the most useful.

1. **Would you use it?** Think of the last trip you booked. Would this have changed when, where or what you paid?
2. **What do you use now**, and what would make you switch?
3. **Try the demo.** Where did you hesitate, and what did you not believe?
4. **Flights, or the whole trip?** Would you trust one combined flight and hotel price?
5. **Alone or in a group?** Would you want your friends to get the same alert, or to vote on where to go?
6. **What should it never do?** For example: book for you, read your calendar, or suggest places you did not ask for.
7. **What is missing** that would matter more than anything listed here?
