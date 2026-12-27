-- Safe to run more than once.

CREATE TABLE IF NOT EXISTS users (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    -- Test users made through /api/eval/token have no email or password.
    email text UNIQUE CHECK (email = lower(email)),
    password_hash text,
    diet text NOT NULL CHECK (diet IN ('veg', 'jain', 'eggetarian', 'nonveg')),
    allergens text[] NOT NULL DEFAULT '{}',
    city text NOT NULL,
    address text NOT NULL,
    lat double precision NOT NULL,
    lng double precision NOT NULL,
    budget integer CHECK (budget > 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK ((email IS NULL) = (password_hash IS NULL))
);

-- Only a hash is kept, so a leaked table can't be used to sign in.
CREATE TABLE IF NOT EXISTS tokens (
    token_hash text PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS tokens_user_id ON tokens (user_id);

-- One cart per user. The diet, allergens and limit here come from the chat
-- and can only add to what the profile already rules out.
CREATE TABLE IF NOT EXISTS carts (
    user_id uuid PRIMARY KEY REFERENCES users ON DELETE CASCADE,
    diet text CHECK (diet IN ('veg', 'jain', 'eggetarian', 'nonveg')),
    avoid_allergens text[] NOT NULL DEFAULT '{}',
    order_limit integer CHECK (order_limit > 0)
);

CREATE TABLE IF NOT EXISTS cart_items (
    user_id uuid NOT NULL REFERENCES carts ON DELETE CASCADE,
    dish_id text NOT NULL,
    quantity integer NOT NULL CHECK (quantity BETWEEN 1 AND 50),
    added_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, dish_id)
);

CREATE TABLE IF NOT EXISTS confirmations (
    id text PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
    -- Hash of the items, prices, total and address that were previewed.
    cart_hash text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    used_at timestamptz
);
CREATE INDEX IF NOT EXISTS confirmations_user_id ON confirmations (user_id);

-- There is no status column: it is worked out from placed_at.
CREATE TABLE IF NOT EXISTS orders (
    id text PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
    -- UNIQUE means one confirmation can never make two orders.
    confirmation_id text NOT NULL UNIQUE REFERENCES confirmations,
    restaurant_id text NOT NULL,
    address text NOT NULL,
    total integer NOT NULL CHECK (total > 0),
    prep_minutes integer NOT NULL,
    travel_minutes integer NOT NULL,
    placed_at timestamptz NOT NULL DEFAULT now(),
    cancelled_at timestamptz
);
CREATE INDEX IF NOT EXISTS orders_user_id ON orders (user_id, placed_at DESC);

-- Name and price are copied so old orders keep what was actually charged.
CREATE TABLE IF NOT EXISTS order_items (
    order_id text NOT NULL REFERENCES orders ON DELETE CASCADE,
    dish_id text NOT NULL,
    name text NOT NULL,
    price integer NOT NULL,
    quantity integer NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, dish_id)
);

-- The chat as the model sees it: user, assistant and tool messages.
CREATE TABLE IF NOT EXISTS chat_messages (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
    message jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS chat_messages_user_id ON chat_messages (user_id, id);

-- The preview Genie last showed, and how many times the user has said yes to it.
CREATE TABLE IF NOT EXISTS chat_previews (
    user_id uuid PRIMARY KEY REFERENCES users ON DELETE CASCADE,
    confirmation_id text NOT NULL REFERENCES confirmations ON DELETE CASCADE,
    yes_count integer NOT NULL DEFAULT 0
);

-- A link that lets friends add to someone's cart. It closes when they order.
CREATE TABLE IF NOT EXISTS group_links (
    user_id uuid PRIMARY KEY REFERENCES users ON DELETE CASCADE,
    code text NOT NULL UNIQUE,
    expires_at timestamptz NOT NULL
);

CREATE TABLE IF NOT EXISTS group_additions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code text NOT NULL REFERENCES group_links (code) ON DELETE CASCADE,
    friend text NOT NULL,
    dish_id text NOT NULL,
    quantity integer NOT NULL CHECK (quantity > 0)
);

-- Slows down password guessing. Kept by email and network address, so a stranger's wrong guesses
-- don't lock the owner out. Kept whether or not the account exists.
CREATE TABLE IF NOT EXISTS failed_logins (
    email text NOT NULL,
    address text NOT NULL,
    failed_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS failed_logins_email ON failed_logins (email, address);
