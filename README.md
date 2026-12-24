# Twiggy Genie

Order food by asking for it, from Twiggy's own web chat or from any AI assistant that supports the Model Context Protocol (MCP).

> **Status:** accounts, search, carts, ordering and tracking work over MCP and the web API. The Genie chat works through the API, and its web page is next.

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

Open http://localhost:8000 and select **Run the checks**. The API reference is at http://localhost:8000/docs.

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

Test tokens last 7 days. With a real account, `POST /api/tokens` makes one that lasts 30 days.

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

## Feature status

| Feature | Status |
| --- | --- |
| App skeleton: `/mcp`, streaming and React page | Built |
| Search and menus, with delivery times | Built |
| Diet, allergen, budget and confirmation rules | Built |
| Sign-up, login and profile | Built in the API; the web pages are planned |
| Carts, orders and tracking | Built |
| Order lifecycle simulator | Built |
| MCP server with all nine tools, and the test token endpoint | Built |
| Genie chat with streaming, tool calls and a backup model | Built in the API; the web page is planned |
| Eval script and results | Planned |
| Live order updates | Built in the API; the web page is planned |
| "Your usual" | Planned |
| Hinglish, suggestions, voice and group orders | Planned |

Test logins and eval results will be added as each part works.

## AI usage log

| Area | My part | Where Claude helped |
| --- | --- | --- |
| Product | Set the scope and feature priorities, and settled the budget rules | Analysed the dataset and drafted the product definition |
| Stack | Chose Python, React, Neon and Vercel | Compared the options |
| Code | Manage the repository and commits | Wrote and tested the backend, the MCP server and the chat agent |
| Docs | Set what they should cover | Drafted the README and architecture document |
