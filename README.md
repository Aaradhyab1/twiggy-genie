# Twiggy Genie

Order food by asking for it, from Twiggy's own web chat or from any AI assistant that supports the Model Context Protocol (MCP).

> **Status, 22 December 2026: planning only.** Nothing is built yet. This repository holds the product definition, and code follows from here.

## What is planned

- **Commerce API:** restaurants, menus, carts, orders and an order-status simulator, seeded with 120 restaurants and 3,000 dishes across six cities.
- **MCP server:** a remote server at `/mcp` with per-user sign-in, so an outside assistant can search, build a cart and order.
- **Genie:** a web chat that uses the same MCP tools, with a visible tool trace and a live cart.

Allergen, diet, budget and confirmation rules will be enforced in server code, not in a prompt. They then apply whichever assistant is connected.

The details are in the [product definition](docs/PRODUCT.md).

## Planned stack

| Part | Choice |
| --- | --- |
| Backend, MCP server and agent | Python with FastAPI and the official MCP Python SDK |
| Web app | React |
| Database | Postgres on Neon |
| Hosting | Vercel |

## Feature status

| Feature | Status |
| --- | --- |
| Sign-up, login and profile | Planned |
| Search, menus, carts and orders | Planned |
| Order lifecycle simulator | Planned |
| MCP server and test token endpoint | Planned |
| Genie chat, tool trace and live cart | Planned |
| Safety rules in code | Planned |
| Eval script and results | Planned |
| Live order tracking and "your usual" | Planned |
| Hinglish, suggestions, voice and group orders | Planned |

Setup steps, test logins and eval results will be added as each part works.

## AI usage log

| Date | Tool | Used for |
| --- | --- | --- |
| 22 Dec 2026 | Claude (Anthropic) | Analysing the dataset, comparing stacks, and drafting the product definition and this README. The author made the product and stack decisions. |
