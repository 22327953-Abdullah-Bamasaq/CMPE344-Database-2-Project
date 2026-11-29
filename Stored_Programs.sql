


-- 1. FUNCTION: Calculate order total
CREATE OR REPLACE FUNCTION public.calculate_order_total(
    p_order_id BIGINT
)
RETURNS NUMERIC(10,2)
LANGUAGE plpgsql
STABLE
AS $$
DECLARE
    v_total NUMERIC(10,2);
BEGIN
    SELECT COALESCE(
        SUM(quantity * unit_price), 0
    )
    INTO v_total
    FROM public.order_items
    WHERE order_id = p_order_id;

    RETURN v_total;
END;
$$;


-- 2. FUNCTION: Get restaurant average rating
CREATE OR REPLACE FUNCTION public.get_average_restaurant_rating(
    p_restaurant_id BIGINT
)
RETURNS NUMERIC(3,2)
LANGUAGE plpgsql
STABLE
AS $$
DECLARE
    v_average NUMERIC(3,2);
BEGIN
    SELECT ROUND(AVG(rating), 2)
    INTO v_average
    FROM public.reviews
    WHERE restaurant_id = p_restaurant_id;

    RETURN v_average;
END;
$$;


-- 3. PROCEDURE: Update order status
CREATE OR REPLACE PROCEDURE public.update_order_status(
    p_order_id BIGINT,
    p_new_status VARCHAR(30)
)
LANGUAGE plpgsql
AS $$
BEGIN
    IF p_new_status NOT IN (
        'Pending',
        'Confirmed',
        'Preparing',
        'Out for Delivery',
        'Delivered',
        'Cancelled'
    ) THEN
        RAISE EXCEPTION 'Invalid order status: %', p_new_status;
    END IF;

    UPDATE public.orders
    SET order_status = p_new_status
    WHERE order_id = p_order_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Order % does not exist', p_order_id;
    END IF;
END;
$$;


-- 4. PROCEDURE: Assign delivery driver
CREATE OR REPLACE PROCEDURE public.assign_delivery_driver(
    p_order_id BIGINT,
    p_driver_profile_id UUID
)
LANGUAGE plpgsql
AS $$
BEGIN
    -- Check that the driver profile exists and has Driver role.
    IF NOT EXISTS (
        SELECT 1
        FROM public.profiles p
        INNER JOIN public.roles r
            ON p.role_id = r.role_id
        WHERE p.profile_id = p_driver_profile_id
          AND r.role_name = 'Delivery Driver'
          AND p.is_active = TRUE
    ) THEN
        RAISE EXCEPTION 'Invalid or inactive delivery driver';
    END IF;

    UPDATE public.deliveries
    SET driver_profile_id = p_driver_profile_id,
        delivery_status = 'Assigned',
        assigned_at = NOW()
    WHERE order_id = p_order_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Delivery for order % does not exist', p_order_id;
    END IF;
END;
$$;


-- 5. TRIGGER FUNCTION: Record order status changes
CREATE OR REPLACE FUNCTION public.log_order_status_change()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF OLD.order_status IS DISTINCT FROM NEW.order_status THEN
        INSERT INTO public.order_status_history (
            order_id,
            old_status,
            new_status,
            changed_by
        )
        VALUES (
            NEW.order_id,
            OLD.order_status,
            NEW.order_status,
            NULL
        );
    END IF;

    RETURN NEW;
END;
$$;


-- Create the trigger
DROP TRIGGER IF EXISTS trg_order_status_history
ON public.orders;

CREATE TRIGGER trg_order_status_history
AFTER UPDATE OF order_status
ON public.orders
FOR EACH ROW
EXECUTE FUNCTION public.log_order_status_change();


-- =====================================================
-- TEST THE FUNCTIONS AND PROCEDURES
-- =====================================================

-- Test 1: Calculate order 1 total (expected: 360.00)
SELECT public.calculate_order_total(1);

-- Test 2: Get restaurant 1 average rating (expected: 5.00)
SELECT public.get_average_restaurant_rating(1);

-- Test 3: Update order 1 status.
-- The trigger automatically records the status change.
CALL public.update_order_status(1, 'Preparing');

-- Test 4: Assign the delivery driver to order 1.
CALL public.assign_delivery_driver(
    1,
    '55555555-5555-4555-8555-555555555555'
);

-- Test 5: Display the order status history.
SELECT *
FROM public.order_status_history
ORDER BY changed_at DESC;

-- END OF STORED PROGRAMS

