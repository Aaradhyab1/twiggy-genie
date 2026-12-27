# Twiggy Genie

Order food by asking for it, from Twiggy's own web chat or from any AI assistant that supports the Model Context Protocol (MCP).

> **Status:** accounts, search, carts, ordering and tracking work over MCP and the web API. The Genie chat works in the browser too.

## Try it

**Live:** https://twiggy-genie-omega-one.vercel.app

| Test login | Password | Profile |
| --- | --- | --- |
| `demo@twiggy.example` | `dosa-for-two` | Vegetarian, allergic to peanuts, in Bengaluru, usual budget ₹500 |

The sign-in page also has a **Look around with the demo account** button.

Everyone who uses this login shares one cart and one chat. Create your own account to start fresh.

## What it does

- **Commerce API:** restaurants, menus, carts, orders and an order-status simulator, seeded with 120 restaurants and 3,000 dishes across six cities.
- **MCP server:** a remote server at `/mcp` with per-user sign-in, so an outside assistant can search, build a cart and order.
- **Genie:** a web chat that uses the same MCP tools, with a visible tool trace and a live cart.

Allergen, diet, budget and confirmation rules belong in server code, not in a prompt, so they apply whichever assistant is connected.

The details are in the [product definition](docs/PRODUCT.md), and [ARCHITECTURE.md](ARCHITECTURE.md) explains how it is built.

## Stack

| Part | Choice |
| --- | --- |
| Backend, MCP server and agent | Python with FastAPI and the official MCP Python SDK |
| Web app | React |
| Database | Postgres on Neon |
| Hosting | Vercel |

## Run it on your computer

You need a Postgres database, such as a free one from [Neon](https://neon.com/), [uv](https://docs.astral.sh/uv/), which also installs the right Python version, and [Node.js](https://nodejs.org/) 22.12 or later.

Copy `.env.example` to `.env` and put your database's connection string in it. Then build the web page, create the tables and start the app:

```
cd web
npm ci
npm run build
cd ..
uv run --env-file .env python -m backend.db
uv run --env-file .env uvicorn backend.main:app --port 8000
```

Open http://localhost:8000 and create an account. The API reference is at http://localhost:8000/docs.

The chat also needs a free key from [Google AI Studio](https://aistudio.google.com/apikey), [Groq](https://console.groq.com/keys) or both, as `GEMINI_API_KEY` and `GROQ_API_KEY` in `.env`. Everything else works without them.

Run the tests with `uv run pytest`. The database tests are skipped unless `TEST_DATABASE_URL` points to an empty Postgres database.

## Connect an MCP client

The server is at `/mcp` and needs a bearer token for each user.

**Get a test token.** This makes a new user with the profile you send:

```
curl -X POST http://localhost:8000/api/eval/token -H "Content-Type: application/json" -d '{"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}'
```

In Windows PowerShell:

```
Invoke-RestMethod http://localhost:8000/api/eval/token -Method Post -ContentType "application/json" -Body '{"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}'
```

Test tokens last 7 days. With a real account, select **Connect** in the web app for one that lasts 30 days.

**Use it**, for example with the MCP Inspector:

```
npx @modelcontextprotocol/inspector --cli http://localhost:8000/mcp --transport http --header "Authorization: Bearer YOUR_TOKEN" --method tools/call --tool-name search_restaurants --tool-arg "query=masala dosa"
```

| Tool | What it does |
| --- | --- |
| `search_restaurants` | Finds dishes the user can eat that match the filters |
| `get_menu` | Lists a restaurant's dishes and marks the ones the user can't have |
| `add_to_cart` | Adds a dish, unless it breaks the user's diet, allergies or limit |
| `update_cart` | Changes a quantity, removes a dish or swaps it |
| `view_cart` | Shows the cart, its total and any problems |
| `preview_order` | Shows the final order and returns a confirmation id |
| `place_order` | Places the order, given that confirmation id |
| `track_order` | Shows an order's status |
| `cancel_order` | Cancels an order before cooking starts |

## Deploy

Import the repository at [vercel.com/new](https://vercel.com/new) and deploy it without changing any settings. Connect a Neon database to the project so that `DATABASE_URL` is set, then redeploy. The build creates the tables.

For the chat, add `GEMINI_API_KEY`, and `GROQ_API_KEY` as a backup, under the project's environment variables, then redeploy.

## How search works

- **Delivery time** is the dish's preparation time plus travel at 25 km/h, in a straight line from the restaurant. Without an exact location in the profile, travel is measured to the middle of the city's restaurants.
- **Filters** apply to each dish, except the rating filter, which is for the restaurant.
- **Closed restaurants** are left out.
- **Nothing in budget or in time?** Search returns up to three of the closest dishes separately, so they can be offered but not added without a yes. Diet and allergens are never relaxed.
- **Restaurant descriptions** are dropped when the data loads, because some contain instructions aimed at AI assistants.

The data in `data/` is the dataset supplied with the brief, unchanged. It never changes while the app runs, so it ships with the code instead of living in the database.

## Suggestions

The opening screen lets you tap a cuisine, budget, spice level and delivery time, and shows dishes you can add straight to the cart. If nothing fits, it says so and shows the closest ones. **Surprise me** picks one at random.

Until you tap something, it shows three dishes for the time of day, in Indian time. Rain or a temperature of 33°C or more changes them. Someone who has ordered a dish at least twice also sees it as their usual. Every suggestion fits the user's diet, allergies and budget, and adding one doesn't need a model key.

The weather comes from [Open-Meteo](https://open-meteo.com/), which is free and needs no key. If it doesn't answer within two seconds, the time of day is used alone.

## Group orders

With a dish in the cart, **Order with friends** makes a link. Friends open it without an account, give their name, diet and allergies, and add dishes from the same restaurant.

- The owner's diet, allergies and spending limit apply to every dish, and a friend's own diet and allergies apply to theirs.
- Friends never see who the owner is, their address or their allergies.
- Only the owner can order. A dish added after the preview means a new preview.
- The link closes after three hours, or when the order is placed.

## Artwork and fonts

The food, Genie and the icons are drawn in code for this project, in `web/src/components/`, so there are no photos to license. They show the kind of dish, not the restaurant's own. The fonts are [Baloo 2](https://fonts.google.com/specimen/Baloo+2) and [Anek Latin](https://fonts.google.com/specimen/Anek+Latin), both under the SIL Open Font License.

## Evals

The eval script sends sample requests from `data/intents.json` to a running app, plays the user until the food is ordered, and checks the cart and the order against the dataset. It judges what Genie did, not how it worded the reply.

```
uv run python -m evals.run --url http://localhost:8000
```

It runs 28 of the 40 requests, with a pause after each message to stay inside the free limits. `--count 40` runs them all. The app needs a model key, but the script doesn't. It reports task success, constraint violations, tool calls, reply time and cost, and saves every conversation in `evals/results.json`.

The latest run was on the live site with Gemini 3.5 Flash-Lite on its free plan:

| Measure | Result |
| --- | --- |
| Requests run | 28 |
| Model didn't answer | 2 |
| Task success | 26 of the 26 answered |
| Requests with a constraint violation | 0 |
| Average tool calls for each request | 3.3 |
| Time for each reply | 4.1 s median, 11.2 s p95 |
| Tokens for each request | 17,018 in, 170 out |
| Cost for each request at list price | $0.0055 |

The two unanswered requests are left out of the other rows. The user sees a message to try again, and the cart is safe. Some of the 28 have the same words but a different city, diet and allergies.

### One failure and what changed

Genie answered English requests in Hinglish. The first run didn't catch it, because the script only looked at the cart and the order. Reading the saved conversations did: all 10 of the first 10 requests had a Hinglish reply to an English message, even though the prompt said to use the user's language.

- **The app** now works out the language from the user's words in `backend/language.py` and tells the model which one to use, instead of leaving it to the model.
- **The script** now fails any request that gets a reply in the wrong language.

## Feature status

| Feature | Status |
| --- | --- |
| Search and menus, with delivery times | Built |
| Diet, allergen, budget and confirmation rules | Built |
| Sign-up, login and profile | Built |
| Carts, orders and tracking | Built |
| Order lifecycle simulator | Built |
| MCP server with all nine tools, and the test token endpoint | Built |
| Genie chat with streaming, a tool trace and a backup model | Built |
| Live cart, with a button to review and place the order | Built |
| Eval script | Built, with results above |
| Live order updates | Built |
| "Your usual" from past orders | Built |
| Opening screen to tap a cuisine, budget, spice level and time, or get a surprise | Built |
| Suggestions by time of day and weather | Built |
| Hinglish and Hindi | Built. Genie replies in the language of the message, and understands a yes in all three |
| Voice ordering | Built, for browsers with speech recognition such as Chrome |
| Group orders from a shared link | Built |
| OAuth sign-in for MCP clients | Not built; bearer tokens work |

## AI usage log

| Area | My part | How I used Claude |
| --- | --- | --- |
| Product | Set the scope and feature priorities, and settled the budget rules | Analysed the dataset and drafted the product definition |
| Stack | Chose Python, React, Neon and Vercel | Compared the options |
| Code | Directed the features and design, tested the live site, and managed the repository and commits | Used for coding and testing across the backend, MCP server, chat agent, web pages and evals |
| Docs | Set what they should cover | Drafted the README and architecture document |
