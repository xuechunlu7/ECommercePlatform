CREATE TABLE IF NOT EXISTS products (
    id SERIAL PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    category VARCHAR(60) NOT NULL,
    description TEXT NOT NULL,
    price NUMERIC(10, 2) NOT NULL CHECK (price >= 0),
    stock INTEGER NOT NULL CHECK (stock >= 0),
    image_tag VARCHAR(40) NOT NULL DEFAULT 'box',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS orders (
    id SERIAL PRIMARY KEY,
    username VARCHAR(60) NOT NULL,
    total_amount NUMERIC(10, 2) NOT NULL CHECK (total_amount >= 0),
    status VARCHAR(30) NOT NULL DEFAULT 'CONFIRMED',
    served_by VARCHAR(40) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS order_items (
    id SERIAL PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id),
    product_name VARCHAR(120) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(10, 2) NOT NULL CHECK (unit_price >= 0)
);

-- Seed initial demo catalog only if products table is empty
INSERT INTO products (name, category, description, price, stock, image_tag)
SELECT * FROM (
    VALUES
        ('Noise-Cancelling Headphones', 'Audio', 'Wireless over-ear headphones with 35-hour battery life and USB-C fast charging.', 199.99, 25, 'headphones'),
        ('Mechanical Keyboard 75%', 'Peripherals', 'Compact hot-swappable mechanical keyboard with tactile switches and PBT keycaps.', 129.50, 40, 'keyboard'),
        ('4K USB-C Monitor 27"', 'Displays', 'IPS 4K UHD monitor with 65W USB-C power delivery and ergonomic stand.', 349.00, 15, 'monitor'),
        ('Ergonomic Wireless Mouse', 'Peripherals', 'Dual-mode Bluetooth/2.4GHz mouse with precision optical sensor.', 59.99, 60, 'mouse'),
        ('Portable NVMe SSD 1TB', 'Storage', 'Rugged USB 3.2 Gen 2 external solid-state drive with up to 1050 MB/s read speed.', 94.99, 35, 'ssd'),
        ('1080p Autofocus Webcam', 'Accessories', 'Full HD webcam with dual noise-reducing microphones and privacy shutter.', 69.00, 30, 'webcam')
) AS seed(name, category, description, price, stock, image_tag)
WHERE NOT EXISTS (SELECT 1 FROM products);

