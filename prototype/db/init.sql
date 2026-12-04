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
        ('1080p Autofocus Webcam', 'Accessories', 'Full HD webcam with dual noise-reducing microphones and privacy shutter.', 69.00, 30, 'webcam'),
        ('Ergonomic Desk Chair', 'Furniture', 'High-back mesh chair with adjustable lumbar support and headrest.', 249.00, 20, 'chair'),
        ('LED Desk Lamp', 'Lighting', 'Adjustable desk lamp with USB charging port and multiple brightness levels.', 45.50, 50, 'lamp'),
        ('Monitor Mount', 'Accessories', 'Single monitor arm for 17"-32" monitors with VESA mounting.', 89.99, 35, 'mount'),
        ('USB-C Hub 8-in-1', 'Accessories', 'Aluminum hub with HDMI, USB-A, SD card reader, and PD charging.', 42.00, 60, 'hub'),
        ('Smart Watch', 'Wearables', 'Fitness tracker with heart rate monitor and sleep tracking.', 159.00, 25, 'watch'),
        ('Wireless Charger Pad', 'Accessories', 'Fast wireless charging pad compatible with Qi-enabled devices.', 32.50, 70, 'charger'),
        ('Laptop Stand', 'Accessories', 'Adjustable aluminum stand for laptops 10"-17" with cooling vents.', 39.99, 55, 'stand'),
        ('Backpack', 'Bags', 'Water-resistant backpack with laptop compartment and USB charging port.', 74.50, 28, 'backpack'),
        ('Portable Tripod', 'Accessories', 'Compact tripod for phones and small cameras with flexible legs.', 29.00, 45, 'tripod'),
        ('Travel Adapter', 'Accessories', 'Universal travel adapter with surge protection and 4 USB ports.', 24.99, 65, 'adapter'),
        ('Smart Mug', 'Kitchenware', 'Temperature-controlled mug keeping your drink warm for hours.', 119.00, 18, 'mug'),
        ('Air Purifier', 'Home Appliances', 'Compact air purifier with HEPA filter and sleep mode.', 89.99, 32, 'air_purifier')
) AS seed(name, category, description, price, stock, image_tag)
WHERE NOT EXISTS (SELECT 1 FROM products);

