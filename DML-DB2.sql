
-- =====================================================
-- FILE: 02_DML.sql
-- Run after 01_DDL.sql on a fresh database.
-- =====================================================

-- 1. ROLES
INSERT INTO public.roles (role_name, description) VALUES
('Admin', 'System administrator'),
('Restaurant Manager', 'Manages restaurant and menu'),
('Customer', 'Places food orders'),
('Delivery Driver', 'Delivers customer orders');

-- 2. PROFILES
-- auth_user_id is NULL in sample data.
-- Real login accounts will be linked through Supabase Auth.

INSERT INTO public.profiles
(profile_id, auth_user_id, role_id, full_name, email, phone)
VALUES
('11111111-1111-4111-8111-111111111111', NULL, 1,
 'System Admin', 'admin@example.com', '0500000001'),

('22222222-2222-4222-8222-222222222222', NULL, 2,
 'Restaurant Manager', 'manager@example.com', '0500000002'),

('33333333-3333-4333-8333-333333333333', NULL, 3,
 'Ahmed Ali', 'ahmed@example.com', '0500000003'),

('44444444-4444-4444-8444-444444444444', NULL, 3,
 'Sara Omar', 'sara@example.com', '0500000004'),

('55555555-5555-4555-8555-555555555555', NULL, 4,
 'Delivery Driver', 'driver@example.com', '0500000005');

-- 3. CUSTOMERS
INSERT INTO public.customers
(profile_id, delivery_address, city)
VALUES
('33333333-3333-4333-8333-333333333333',
 'Yenişehir, Mersin', 'Mersin'),

('44444444-4444-4444-8444-444444444444',
 'Mezitli, Mersin', 'Mersin');

-- 4. RESTAURANTS
INSERT INTO public.restaurants
(owner_profile_id, restaurant_name, description, address, city, phone)
VALUES
('22222222-2222-4222-8222-222222222222',
 'Delicious Restaurant',
 'Fast food and fresh meals',
 'Yenişehir, Mersin',
 'Mersin',
 '03240000000');

-- 5. MENU ITEMS
INSERT INTO public.menu_items
(restaurant_id, item_name, description, price)
VALUES
(1, 'Chicken Burger', 'Grilled chicken burger', 150.00),
(1, 'French Fries', 'Crispy french fries', 60.00),
(1, 'Pizza', 'Cheese pizza', 200.00);

-- 6. ORDERS
INSERT INTO public.orders
(customer_id, restaurant_id, order_status, delivery_address, notes)
VALUES
(1, 1, 'Confirmed', 'Yenişehir, Mersin', 'No onions'),
(1, 1, 'Delivered', 'Yenişehir, Mersin', NULL);

-- 7. ORDER ITEMS
INSERT INTO public.order_items
(order_id, item_id, restaurant_id, quantity, unit_price)
VALUES
(1, 1, 1, 2, 150.00),
(1, 2, 1, 1, 60.00),
(2, 3, 1, 1, 200.00);

-- 8. PAYMENTS
INSERT INTO public.payments
(order_id, amount, payment_method, payment_status)
VALUES
(1, 360.00, 'Cash', 'Paid'),
(2, 200.00, 'Credit Card', 'Paid');

-- 9. DELIVERIES
INSERT INTO public.deliveries
(order_id, driver_profile_id, delivery_status, delivery_fee)
VALUES
(1, '55555555-5555-4555-8555-555555555555',
 'Assigned', 20.00),

(2, '55555555-5555-4555-8555-555555555555',
 'Delivered', 20.00);

-- 10. REVIEWS
INSERT INTO public.reviews
(order_id, customer_id, restaurant_id, rating, comment)
VALUES
(2, 1, 1, 5, 'Excellent food and fast delivery');



