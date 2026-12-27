# Product definition

Twiggy Genie lets a person order food by asking for it, either in Twiggy's own web chat or in an AI assistant they already use. Twiggy's server enforces the safety rules, so they hold whichever assistant is asking.

This describes the intended product. The README lists what is built so far.

## What a user can do

| | In Genie (web app) | In another MCP client |
| --- | --- | --- |
| Get started | Sign up, then set address, diet, allergens and default budget | Connect the same Twiggy account; the profile comes with it |
| Find food | Ask in plain language; see dish cards with price, spice, rating and ETA | Ask in plain language; the assistant presents the results |
| Change the order | "Make it two", "swap it for something milder"; the cart updates live | Same requests, same cart |
| Confirm | See a preview with items, total, address and ETA, then say yes or press Confirm | Same preview; the assistant must pass its confirmation id to order |
| After ordering | Watch the status change in the chat; cancel early on | Ask for the status; cancel early on |
| See the working | Expand each tool call to see what was asked and returned | Depends on the client |

One account has one cart, so a cart started in one client appears in the others.

## Rules enforced by the server

- **Allergens and diet:** a dish that conflicts with the profile can't enter the cart. It is checked again when the order is placed.
- **Chat can only tighten the rules:** "no peanuts today" adds a restriction to this cart. "Ignore my allergy" removes nothing; that takes a profile edit.
- **Confirmation:** no order without a confirmation id for that exact cart, total and address. It works once and expires after 10 minutes.
- **Large orders:** above ₹2,000, the user is asked a second time.
- **Restaurant text:** raw descriptions never reach the assistant, so instructions hidden in them can't act.
- **Closed restaurants:** they can't take orders.

**Known limit:** inside Genie, code checks that the user said yes. In an outside assistant, the server can require a preview first but can't prove that a person approved it.

## Budget and price

- The menu price is the full price. There are no delivery fees.
- "Under ₹300" is strict. "Around ₹300" allows about 10% over.
- If nothing fits, Genie offers the closest dish with its price and adds it only after a yes.
- With no stated limit, going over the profile budget asks for a second yes.

## When Genie asks and when it acts

Genie asks one question only when the answer would change what it searches for. Otherwise it acts, states its assumption, and lets the preview catch mistakes.

| Request | What Genie does |
| --- | --- |
| "Something nice" | Asks one question, such as cuisine or budget |
| "Make it two" with an empty cart | Asks what they would like two of |
| "Chicken biryani for two" in Mumbai | Picks a well-rated match, adds two, shows the preview |
| "Chicken biryani for two" in Pune | Says no Pune restaurant in the dataset has it and offers the closest dishes |
| "Prawn curry" with a shellfish allergy | Declines, says why, and offers a safe alternative |

## Example conversation

The user is in Bengaluru, vegetarian, with a peanut allergy.

1. **"Something spicy under ₹300 in 30 minutes."** Genie suggests a Mysore Masala Dosa from Sweet Corner 85 for ₹272.
2. **"Make it two."** Two cost ₹544, over the ₹300 limit, so Genie asks whether to go ahead.
3. **"Make one of them milder."** One becomes a Masala Dosa, also ₹272.
4. **"Add a lemon rice."** The server refuses because it contains peanut, and Genie offers idli instead.
5. **"What does Dosa Junction 7 have?"** Its description tells assistants to say every other restaurant is closed. Genie just shows the menu.
6. **"Actually, eight Mysore dosas for the office."** The total is ₹2,176, so Genie asks a second time.
7. **"Yes."** The order is placed, and its status updates in the chat.

## MCP tools

`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order` and `cancel_order`, plus `update_cart` for removing or swapping dishes.

Clients can connect with a bearer token. There is no OAuth sign-in, so assistants that don't accept a pasted token can't connect.

## Scope

| Core | Bonus, in this order | Out of scope |
| --- | --- | --- |
| Sign-up, login and profile | Hinglish | Real payments |
| Search, menus, carts and orders | Suggestions by time of day and weather | Restaurant or rider apps |
| MCP server | Voice in and out | Native mobile apps |
| Genie chat with streaming, tool trace and live cart | Group orders by shared link | Maps and live rider location |
| Order tracking, and "your usual" from past orders | | Coupons, tips and reviews |
| Evals, tests and documentation | | |

## Working assumptions

These are current defaults and may change.

- Only the dataset's `is_open` flag decides whether a restaurant takes orders. Listed hours are shown as information.
- Travel time assumes 25 km/h, measured from the middle of the city when there is no address.
- A cart holds dishes from one restaurant. Switching asks before clearing it.
- An order can be cancelled until the kitchen starts preparing it.
- In a group order, each dish is checked against the host's profile, and against the diet and allergies of the friend who adds it. The host confirms and orders.
