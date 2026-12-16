import os
from flask import Flask, render_template, request, jsonify, session, redirect
from supabase import create_client, Client
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash, check_password_hash   # CHANGED: password hashing

load_dotenv()

app = Flask(__name__)

# Read secrets from the local .env file. Never put these values in HTML/JavaScript.
app.secret_key = os.environ.get("FLASK_SECRET_KEY")
url: str = os.environ.get("SUPABASE_URL", "")
key: str = os.environ.get("SUPABASE_KEY", "")

if not app.secret_key or not url or not key:
    raise RuntimeError(
        "Missing configuration. Create a .env file beside app.py "
        "with FLASK_SECRET_KEY, SUPABASE_URL, and SUPABASE_KEY."
    )

supabase: Client = create_client(url, key)


# CHANGED: helper functions -------------------------------------------------
def get_customer_id():
    """customer_id of the logged-in user (None if nobody is logged in)."""
    if 'user_id' not in session:
        return None
    res = supabase.table('customers').select('customer_id').eq('profile_id', session['user_id']).execute()
    if res.data:
        return res.data[0]['customer_id']
    return None


def is_admin():
    """True if the logged-in user is an Admin or a Restaurant Manager."""
    return session.get('role') in ('Admin', 'Restaurant Manager')


def need_login():
    return jsonify({"status": "error", "message": "Please login first."}), 401


def need_admin():
    return jsonify({"status": "error", "message": "Admin only."}), 403


# ----------------- CONNECTION TEST -----------------

@app.route('/test-db')
def test_db():
    """Test Supabase connection and read roles."""
    try:
        result = (
            supabase.table('roles')
            .select('role_id, role_name')
            .limit(5)
            .execute()
        )

        return jsonify({
            "status": "success",
            "message": "Supabase API access is working.",
            "roles": result.data
        }), 200

    except Exception as e:
        app.logger.exception("Supabase test failed")

        return jsonify({
            "status": "error",
            "error_type": type(e).__name__,
            "error_details": str(e)
        }), 500


# ----------------- PAGE ROUTES (5 Screens) -----------------
@app.route('/')
def home():
    return render_template('index.html')


@app.route('/login')
def login_page():
    return render_template('login.html')


@app.route('/register')
def register_page():
    return render_template('register.html')


@app.route('/menu')
def menu_page():
    return render_template('menu.html')


@app.route('/orders')
def orders_page():
    return render_template('orders.html')


@app.route('/admin')
def admin_page():
    if not is_admin():          # CHANGED: only admins can open the page
        return redirect('/login')
    return render_template('admin.html')


@app.route('/logout')           # CHANGED: new
def logout():
    session.clear()
    return redirect('/')


# ----------------- API ENDPOINTS (ALL 11 TABLES) -----------------

# 1 & 2 & 3. ROLES, PROFILES, CUSTOMERS
@app.route('/api/register', methods=['POST'])
def register_api():
    data = request.json
    try:
        if int(data.get('role_id', 3)) == 1:      # CHANGED: nobody can register as Admin
            return jsonify({"status": "error", "message": "This role cannot be selected."}), 403

        password = data.get('password') or ''      # CHANGED: password is required
        if len(password) < 6:
            return jsonify({"status": "error", "message": "Password must have at least 6 characters."}), 400

        profile_payload = {
            "full_name": data.get('full_name'),
            "email": (data.get('email') or '').strip().lower(),
            "phone": data.get('phone'),
            "role_id": int(data.get('role_id', 3)),
            "password_hash": generate_password_hash(password)   # CHANGED: stored as a hash, not plain text
        }
        res = supabase.table('profiles').insert(profile_payload).execute()

        if res.data and profile_payload['role_id'] == 3:   # CHANGED
            prof_id = res.data[0]['profile_id']
            supabase.table('customers').insert({"profile_id": prof_id}).execute()

        return jsonify({"status": "success", "message": "Account created successfully!"}), 201
    except Exception as e:
        msg = str(e)
        if 'duplicate' in msg.lower() or 'unique' in msg.lower():
            msg = "This email is already registered."
        return jsonify({"status": "error", "message": msg}), 400


@app.route('/api/login', methods=['POST'])
def login_api():
    data = request.json
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''
    try:
        res = supabase.table('profiles').select('*, roles(role_name)').eq('email', email).execute()
        if not res.data:
            return jsonify({"status": "error", "message": "Invalid email or password."}), 401

        user = res.data[0]
        if not user.get('password_hash'):          # CHANGED: old accounts without a password
            return jsonify({"status": "error",
                            "message": "This account has no password yet. Run set_password.py or ask an admin."}), 401
        if not check_password_hash(user['password_hash'], password):   # CHANGED: check the password
            return jsonify({"status": "error", "message": "Invalid email or password."}), 401
        if user.get('is_active') is False:
            return jsonify({"status": "error", "message": "This account is disabled."}), 403

        session.clear()
        session['user_id'] = user['profile_id']
        session['user_name'] = user['full_name']
        session['role'] = user['roles']['role_name']
        user.pop('password_hash', None)            # CHANGED: never send the hash to the browser
        return jsonify({"status": "success", "user": user}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400


# 4. RESTAURANTS
@app.route('/api/restaurants', methods=['GET'])
def get_restaurants():
    try:
        res = supabase.table('restaurants').select('*').eq('is_active', True).execute()
        return jsonify(res.data), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 400


# 5. MENU_ITEMS
@app.route('/api/menu', methods=['GET'])
def get_menu():
    try:
        res = supabase.table('menu_items').select('*').eq('is_available', True).execute()
        return jsonify(res.data), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 400


# 6 & 7 & 8 & 9 & 10. ORDERS, ORDER_ITEMS, PAYMENTS, DELIVERIES, ORDER_STATUS_HISTORY
@app.route('/api/orders', methods=['POST'])
def create_order():
    data = request.json
    cart = data.get('cart', [])
    if not cart:
        return jsonify({"status": "error", "message": "Cart is empty"}), 400

    customer_id = get_customer_id()          # CHANGED: the real logged-in customer
    if customer_id is None:
        return need_login()

    order_id = None
    try:
        # CHANGED: read the prices from the database (never trust the browser)
        qty_by_item = {}
        for line in cart:
            qty_by_item[int(line['item_id'])] = qty_by_item.get(int(line['item_id']), 0) + int(line['qty'])
        if any(q < 1 for q in qty_by_item.values()):
            return jsonify({"status": "error", "message": "Quantity must be at least 1"}), 400

        rows = supabase.table('menu_items').select('item_id, price, restaurant_id, is_available') \
            .in_('item_id', list(qty_by_item)).execute().data
        db_items = {r['item_id']: r for r in rows}

        for item_id in qty_by_item:
            if item_id not in db_items or not db_items[item_id]['is_available']:
                return jsonify({"status": "error", "message": f"Item {item_id} is not available"}), 400

        restaurants = {r['restaurant_id'] for r in db_items.values()}
        if len(restaurants) != 1:            # CHANGED: one restaurant per order
            return jsonify({"status": "error", "message": "Please order from one restaurant at a time"}), 400
        restaurant_id = restaurants.pop()

        total_amount = sum(float(db_items[i]['price']) * q for i, q in qty_by_item.items())

        # Insert Order (Table 6)
        order_res = supabase.table('orders').insert({
            "customer_id": customer_id,
            "restaurant_id": restaurant_id,
            "order_status": "Confirmed",
            "delivery_address": data.get('address', 'Yenişehir, Mersin')
        }).execute()

        order_id = order_res.data[0]['order_id']

        # Insert Order Items (Table 7)
        items_payload = []
        for item_id, qty in qty_by_item.items():
            items_payload.append({
                "order_id": order_id,
                "item_id": item_id,
                "restaurant_id": restaurant_id,
                "quantity": qty,
                "unit_price": db_items[item_id]['price']
            })
        supabase.table('order_items').insert(items_payload).execute()

        # Insert Payment (Table 8)
        supabase.table('payments').insert({
            "order_id": order_id,
            "amount": total_amount,
            "payment_method": "Credit Card",
            "payment_status": "Paid"
        }).execute()

        # Insert Delivery Assignment (Table 9)
        supabase.table('deliveries').insert({
            "order_id": order_id,
            "delivery_status": "Assigned",
            "delivery_fee": 15.00
        }).execute()

        # Log Status History (Table 10)
        supabase.table('order_status_history').insert({
            "order_id": order_id,
            "old_status": "Pending",
            "new_status": "Confirmed"
        }).execute()

        return jsonify({"status": "success", "order_id": order_id}), 201
    except Exception as e:
        # CHANGED: if a step failed, remove the half-created order
        if order_id:
            for table in ('order_status_history', 'deliveries', 'payments', 'order_items'):
                try:
                    supabase.table(table).delete().eq('order_id', order_id).execute()
                except Exception:
                    pass
            try:
                supabase.table('orders').delete().eq('order_id', order_id).execute()
            except Exception:
                pass
        return jsonify({"status": "error", "message": str(e)}), 400


# 11. REVIEWS
@app.route('/api/reviews/add', methods=['POST'])
def add_review():
    data = request.json
    customer_id = get_customer_id()          # CHANGED: logged-in customer only
    if customer_id is None:
        return need_login()
    try:
        rating = int(data.get('rating', 5))
        if not 1 <= rating <= 5:
            return jsonify({"status": "error", "message": "Rating must be between 1 and 5"}), 400

        # CHANGED: the order must belong to this customer; restaurant comes from the order
        order = supabase.table('orders').select('order_id, customer_id, restaurant_id') \
            .eq('order_id', data.get('order_id')).execute().data
        if not order or order[0]['customer_id'] != customer_id:
            return jsonify({"status": "error", "message": "You can only review your own orders"}), 403

        res = supabase.table('reviews').insert({
            "order_id": order[0]['order_id'],
            "customer_id": customer_id,
            "restaurant_id": order[0]['restaurant_id'],
            "rating": rating,
            "comment": data.get('comment')
        }).execute()
        return jsonify({"status": "success", "data": res.data}), 201
    except Exception as e:
        msg = str(e)
        if 'duplicate' in msg.lower() or 'unique' in msg.lower():
            msg = "This order already has a review."
        return jsonify({"status": "error", "message": msg}), 400


# Fetch User Orders
@app.route('/api/user_orders', methods=['GET'])
def get_user_orders():
    customer_id = get_customer_id()          # CHANGED: only my orders
    if customer_id is None:
        return need_login()
    try:
        res = supabase.table('orders').select('*, deliveries(delivery_status)') \
            .eq('customer_id', customer_id).order('order_date', desc=True).execute()
        return jsonify(res.data), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 400


# Admin Menu Operations (Add / Delete)
@app.route('/api/menu/add', methods=['POST'])
def add_menu_item():
    if not is_admin():                       # CHANGED
        return need_admin()
    data = request.json
    try:
        # CHANGED: accept only the expected fields
        allowed = ('restaurant_id', 'item_name', 'description', 'price', 'is_available')
        payload = {k: v for k, v in data.items() if k in allowed}
        res = supabase.table('menu_items').insert(payload).execute()
        return jsonify({"status": "success", "data": res.data}), 201
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400


@app.route('/api/menu/delete/<int:item_id>', methods=['DELETE'])
def delete_menu_item(item_id):
    if not is_admin():                       # CHANGED
        return need_admin()
    try:
        supabase.table('menu_items').delete().eq('item_id', item_id).execute()
        return jsonify({"status": "success"}), 200
    except Exception:
        # CHANGED: the item is used in old orders (foreign key) -> hide it instead
        try:
            supabase.table('menu_items').update({"is_available": False}).eq('item_id', item_id).execute()
            return jsonify({"status": "success", "message": "Item is used in old orders, so it was hidden instead."}), 200
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)}), 400


# ADDED: admin management screens (insert/update/delete for 6 tables) + SQL reports. See admin_crud.py
import admin_crud
admin_crud.register(app, supabase, is_admin)


if __name__ == '__main__':
    app.run(debug=True, port=5000)