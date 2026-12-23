# Twiggy Genie

Order food by asking for it, from Twiggy's own web chat or from any AI assistant that supports the Model Context Protocol (MCP).

> **Status:** search and menus work over MCP and the web API. Accounts, carts and ordering aren't built yet.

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

You need [uv](https://docs.astral.sh/uv/), which also installs the right Python version, and [Node.js](https://nodejs.org/) 22.12 or later.

Build the web page once, then start the app from the repository root:

```
cd web
npm ci
npm run build
cd ..
uv run uvicorn backend.main:app --port 8000
```

Open http://localhost:8000 and select **Run the checks**. The API reference is at http://localhost:8000/docs.

To call the MCP server from a real client, leave the app running and use the MCP Inspector in another terminal:

```
npx @modelcontextprotocol/inspector --cli http://localhost:8000/mcp --transport http --method tools/call --tool-name search_restaurants --tool-arg city=Bengaluru --tool-arg "query=masala dosa"
```

Run the tests with `uv run pytest`. The database tests are skipped unless `TEST_DATABASE_URL` points to an empty Postgres database.

## Deploy

Import the repository at [vercel.com/new](https://vercel.com/new) and deploy it without changing any settings. The build steps are in `pyproject.toml`. No environment variables are needed.

## How search works

- **Delivery time** is the dish's preparation time plus travel at 25 km/h, in a straight line from the restaurant. Until accounts exist, travel is measured to the middle of the city's restaurants.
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
| Diet, allergen and budget rules | Written and tested; search uses them, carts will next |
| Sign-up, login and profile | Planned |
| Carts and orders | Planned |
| Order lifecycle simulator | Planned |
| Ordering tools on the MCP server, and test token endpoint | Planned |
| Genie chat, tool trace and live cart | Planned |
| Eval script and results | Planned |
| Live order tracking and "your usual" | Planned |
| Hinglish, suggestions, voice and group orders | Planned |

Test logins and eval results will be added as each part works.

## AI usage log

| Area | My part | Where Claude helped |
| --- | --- | --- |
| Product | Set the scope and feature priorities, and settled the budget rules | Analysed the dataset and drafted the product definition |
| Stack | Chose Python, React, Neon and Vercel | Compared the options |
| Code | Manage the repository and commits | Wrote and tested the app skeleton, search, menus and safety rules |
| Docs | Set what they should cover | Drafted the README |
