CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    seller_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    price REAL NOT NULL,
    category TEXT,
    in_stock INTEGER DEFAULT 1,
    image TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

-- Seller storefront profile. seller_id = the seller's id in the users table.
CREATE TABLE IF NOT EXISTS storefronts (
    seller_id INTEGER PRIMARY KEY,
    business_name TEXT NOT NULL,
    category TEXT,
    description TEXT,
    address TEXT,
    -- contact links: store only the number / handle, never a full URL
    phone TEXT,
    whatsapp TEXT,
    instagram TEXT,
    facebook TEXT,
    tiktok TEXT,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

-- One row per weekday. day: 0 = Monday ... 6 = Sunday. Times are 'HH:MM' (24h).
CREATE TABLE IF NOT EXISTS store_hours (
    seller_id INTEGER NOT NULL,
    day INTEGER NOT NULL CHECK (day BETWEEN 0 AND 6),
    is_closed INTEGER NOT NULL DEFAULT 0,
    opens TEXT,
    closes TEXT,
    PRIMARY KEY (seller_id, day)
);

-- Where this seller delivers, with the fee and minimum order for each area.
CREATE TABLE IF NOT EXISTS delivery_zones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    seller_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    fee REAL NOT NULL DEFAULT 0,
    min_order REAL NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_products_seller ON products(seller_id);
CREATE INDEX IF NOT EXISTS idx_zones_seller ON delivery_zones(seller_id);
