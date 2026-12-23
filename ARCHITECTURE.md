# Architecture

> The Genie chat is designed but not built yet. The [README](README.md) lists what works today.

```mermaid
flowchart LR
    browser["Genie web page (React)"]
    assistant["Claude, Cursor or another MCP client"]
    subgraph vercel["FastAPI app on Vercel"]
        api["Web API at /api"]
        mcp["MCP server at /mcp"]
        logic["Catalogue, rules, carts and orders"]
        catalogue["Restaurants and dishes, in memory"]
    end
    neon[("Postgres on Neon")]
    browser --> api --> logic
    assistant --> mcp --> logic
    logic --> catalogue
    logic --> neon
```

The web API and the MCP server call the same Python functions. A rule is written once and applies whichever way a person orders.

## Data model

```mermaid
erDiagram
    users ||--o{ tokens : "signs in with"
    users ||--o| carts : has
    carts ||--o{ cart_items : contains
    users ||--o{ confirmations : previews
    confirmations ||--o| orders : "becomes"
    users ||--o{ orders : places
    orders ||--|{ order_items : contains
```

The tables are in [`backend/schema.sql`](backend/schema.sql). Restaurants and dishes aren't among them: the dataset never changes while the app runs, so it ships in `data/` and is read into memory at start-up. Carts and orders refer to dishes by their dataset ids.

## Decisions and trade-offs

| Decision | Why | What it costs |
| --- | --- | --- |
| Safety rules in Python, not in a prompt | A model can be talked out of a prompt | Every rule needs code and tests |
| Restaurant descriptions dropped when the data loads | Some carry instructions aimed at AI assistants, and text that never arrives can't be obeyed | Assistants can't quote a description |
| Unknown tool arguments refused | A mistyped allergen filter would otherwise be ignored | Clients must match the schema exactly |
| Unknown allergens refused | The menus can't say whether a dish contains sesame, so the app doesn't pretend to know | Some people can't record every allergy |
| Confirmation tied to a hash of the previewed cart | An order can only be exactly what the person saw | Any change to the cart needs a new preview |
| One order per confirmation, enforced by a unique constraint | Two quick requests can't both succeed, whichever server they reach | None worth noting |
| Order status worked out from the time it was placed | Vercel has no always-on worker to move orders along | The simulator can't have random delays |
| Stateless MCP | Requests from one client can reach different servers | The server can't push updates to an MCP client |
| Catalogue in memory | Search takes about a millisecond and needs no database | Changing a menu means deploying again |
| Travel time from straight-line distance at 25 km/h | No paid maps service | It ignores roads and traffic |

## From cart to order

```mermaid
sequenceDiagram
    actor User
    participant Assistant
    participant Twiggy
    User->>Assistant: "Order a masala dosa"
    Assistant->>Twiggy: add_to_cart
    Note over Twiggy: Checks diet, allergens, city, opening and limit
    Assistant->>Twiggy: preview_order
    Twiggy-->>Assistant: Cart, total, address, confirmation id
    Assistant->>User: Shows the preview
    User->>Assistant: "Yes"
    Assistant->>Twiggy: place_order with the confirmation id
    Note over Twiggy: Checks the id, the cart and every rule again
    Twiggy-->>Assistant: Order placed
```

- **Stricter only:** the chat can add an allergen or a stricter diet to a cart, never remove one. Only a profile edit can.
- **Spending limit:** going over a limit the user stated is refused until the assistant sends a higher one.
- **Second yes:** an order over the profile budget, or above ₹2,000, needs `confirmed_again`.
- **One at a time:** every change to a user's cart or orders locks their row first, so two tabs can't interleave.
- **What the server can't know:** it can require a preview, but not prove that a person read it in an outside assistant.

## Sign-in

Passwords are hashed with Argon2. A token is a long random string, and only its SHA-256 hash is stored. The web page keeps its token in a cookie that scripts can't read, and MCP clients send theirs as a bearer token. There is no limit on login attempts yet.

## Order status

`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`, or `CANCELLED` before cooking starts.

An order is accepted after 20 seconds and cooking starts after a minute. From then on, the simulator runs each minute of cooking and travel in 5 seconds, so a delivery can be watched from start to finish. `SIMULATOR_SECONDS_PER_MINUTE=60` makes it real time.
