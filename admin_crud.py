"""
ADDED MODULE - admin management screens (insert / update / delete / view) + SQL reports.

It is plugged into app.py with two lines:
    import admin_crud
    admin_crud.register(app, supabase, is_admin)

Screens (each one is a separate page):
    /admin/restaurants   -> restaurants
    /admin/menu-items    -> menu_items
    /admin/orders        -> orders
    /admin/users         -> profiles (Admin role only)
    /admin/deliveries    -> deliveries
    /admin/reviews       -> reviews
    /admin/reports       -> 7 SQL queries (views) + stored functions
"""
from datetime import datetime, timezone

from flask import jsonify, redirect, render_template, request, session
from werkzeug.security import generate_password_hash

ORDER_STATUSES = ["Pending", "Confirmed", "Preparing", "Out for Delivery", "Delivered", "Cancelled"]
DELIVERY_STATUSES = ["Assigned", "Picked Up", "On the Way", "Delivered", "Failed"]

# ---------------------------------------------------------------------------
# Screen definitions: one dictionary per screen / table.
#   type    : text | textarea | int | number | bool
#   lookup  : show a drop-down filled from /api/admin/lookups
#   options : show a drop-down with fixed values
#   insert_only : can be chosen when adding, but cannot be changed later
#   form    : False -> only shown in the table, not in the form
# ---------------------------------------------------------------------------
SCREENS = {
    "restaurants": {
        "title": "Restaurants", "table": "restaurants", "pk": "restaurant_id", "pk_type": "int",
        "list_cols": ["restaurant_id", "restaurant_name", "city", "phone", "owner_profile_id", "is_active"],
        "fields": [
            {"name": "owner_profile_id", "label": "Owner", "type": "text", "lookup": "owners", "required": True},
            {"name": "restaurant_name", "label": "Restaurant name", "type": "text", "required": True},
            {"name": "description", "label": "Description", "type": "textarea"},
            {"name": "address", "label": "Address", "type": "text", "required": True},
            {"name": "city", "label": "City", "type": "text", "required": True},
            {"name": "phone", "label": "Phone", "type": "text"},
            {"name": "is_active", "label": "Active", "type": "bool", "default": True},
        ],
    },
    "menu-items": {
        "title": "Menu Items", "table": "menu_items", "pk": "item_id", "pk_type": "int",
        "list_cols": ["item_id", "item_name", "restaurant_id", "price", "is_available"],
        "fields": [
            {"name": "restaurant_id", "label": "Restaurant", "type": "int", "lookup": "restaurants",
             "required": True, "insert_only": True},
            {"name": "item_name", "label": "Item name", "type": "text", "required": True},
            {"name": "description", "label": "Description", "type": "textarea"},
            {"name": "price", "label": "Price", "type": "number", "required": True},
            {"name": "is_available", "label": "Available", "type": "bool", "default": True},
        ],
    },
    "orders": {
        "title": "Orders", "table": "orders", "pk": "order_id", "pk_type": "int",
        "list_cols": ["order_id", "customer_id", "restaurant_id", "order_status", "delivery_address", "order_date"],
        "fields": [
            {"name": "customer_id", "label": "Customer", "type": "int", "lookup": "customers",
             "required": True, "insert_only": True},
            {"name": "restaurant_id", "label": "Restaurant", "type": "int", "lookup": "restaurants",
             "required": True, "insert_only": True},
            {"name": "order_status", "label": "Status", "type": "text", "options": ORDER_STATUSES,
             "required": True, "default": "Pending"},
            {"name": "delivery_address", "label": "Delivery address", "type": "text", "required": True},
            {"name": "notes", "label": "Notes", "type": "textarea"},
            {"name": "order_date", "label": "Order date", "type": "text", "form": False},
        ],
    },
    "users": {
        "title": "Users", "table": "profiles", "pk": "profile_id", "pk_type": "text", "admin_only": True,
        "select": "profile_id, role_id, full_name, email, phone, is_active, created_at",   # no password_hash
        "list_cols": ["full_name", "email", "role_id", "phone", "is_active"],
        "fields": [
            {"name": "role_id", "label": "Role (group)", "type": "int", "lookup": "roles", "required": True},
            {"name": "full_name", "label": "Full name", "type": "text", "required": True},
            {"name": "email", "label": "Email", "type": "text", "required": True},
            {"name": "phone", "label": "Phone", "type": "text"},
            {"name": "password", "label": "Password (min 6; empty = keep)", "type": "password"},
            {"name": "is_active", "label": "Active", "type": "bool", "default": True},
        ],
    },
    "deliveries": {
        "title": "Deliveries", "table": "deliveries", "pk": "delivery_id", "pk_type": "int",
        "list_cols": ["delivery_id", "order_id", "driver_profile_id", "delivery_status", "delivery_fee"],
        "fields": [
            {"name": "order_id", "label": "Order", "type": "int", "lookup": "orders",
             "required": True, "insert_only": True},
            {"name": "driver_profile_id", "label": "Driver", "type": "text", "lookup": "drivers"},
            {"name": "delivery_status", "label": "Status", "type": "text", "options": DELIVERY_STATUSES,
             "required": True, "default": "Assigned"},
            {"name": "delivery_fee", "label": "Delivery fee", "type": "number", "required": True, "default": 15},
        ],
    },
    "reviews": {
        "title": "Reviews", "table": "reviews", "pk": "review_id", "pk_type": "int",
        "list_cols": ["review_id", "order_id", "restaurant_id", "rating", "comment", "review_date"],
        "fields": [
            {"name": "order_id", "label": "Order", "type": "int", "lookup": "orders",
             "required": True, "insert_only": True},
            {"name": "rating", "label": "Rating (1-5)", "type": "int", "options": [1, 2, 3, 4, 5],
             "required": True, "default": 5},
            {"name": "comment", "label": "Comment", "type": "textarea"},
            {"name": "restaurant_id", "label": "Restaurant", "type": "int", "lookup": "restaurants", "form": False},
            {"name": "review_date", "label": "Date", "type": "text", "form": False},
        ],
    },
}

REPORT_VIEWS = [
    ("report_q1_order_details", "Query 1 - Order details with customer and restaurant", "INNER JOIN, ORDER BY"),
    ("report_q2_restaurant_sales", "Query 2 - Restaurant sales statistics", "JOIN, GROUP BY, COUNT, SUM, AVG"),
    ("report_q3_best_selling_items", "Query 3 - Best-selling menu items", "JOIN, GROUP BY, SUM, ORDER BY"),
    ("report_q4_customer_spending", "Query 4 - Total spending per customer", "JOIN, GROUP BY, SUM"),
    ("report_q5_restaurant_ratings", "Query 5 - Restaurant ratings", "LEFT JOIN, AVG, COUNT, GROUP BY"),
    ("report_q6_above_avg_orders", "Query 6 - Orders above the average total", "Subquery, GROUP BY, AVG"),
    ("report_q7_customers_no_orders", "Query 7 - Customers who never ordered", "NOT EXISTS, Subquery"),
]


def register(app, supabase, is_admin):
    """Add all admin screens and APIs to the Flask app."""

    # ------------------------------ helpers --------------------------------
    def deny(spec=None):
        """Return an error response if the user may not use this screen, else None."""
        if "user_id" not in session:
            return jsonify({"status": "error", "message": "Please login first."}), 401
        if not is_admin():
            return jsonify({"status": "error", "message": "Admin only."}), 403
        if spec and spec.get("admin_only") and session.get("role") != "Admin":
            return jsonify({"status": "error", "message": "Only the Admin role can manage users."}), 403
        return None

    def to_pk(spec, value):
        return int(value) if spec["pk_type"] == "int" else str(value)

    def clean(spec, data, is_update):
        """Keep only allowed fields and convert them to the right Python type."""
        out = {}
        for f in spec["fields"]:
            if f.get("form") is False:
                continue
            if is_update and f.get("insert_only"):
                continue
            name = f["name"]
            if f["type"] == "password":
                pw = str(data.get(name) or "")
                if pw == "":
                    if not is_update:
                        raise ValueError("Password is required.")
                    continue                      # empty on edit = keep the old password
                if len(pw) < 6:
                    raise ValueError("Password must have at least 6 characters.")
                out["password_hash"] = generate_password_hash(pw)
                continue
            if name not in data:
                if f.get("required") and not is_update:
                    raise ValueError(f"{f['label']} is required.")
                continue
            value = data[name]
            if f["type"] == "bool":
                out[name] = value if isinstance(value, bool) else str(value).lower() in ("true", "1", "yes", "on")
                continue
            if value is None or str(value).strip() == "":
                if f.get("required"):
                    raise ValueError(f"{f['label']} is required.")
                out[name] = None
                continue
            if f["type"] == "int":
                value = int(value)
            elif f["type"] == "number":
                value = float(value)
                if name in ("price", "delivery_fee") and value < 0:
                    raise ValueError(f"{f['label']} cannot be negative.")
            else:
                value = str(value).strip()
            if f.get("options") and value not in f["options"]:
                raise ValueError(f"{f['label']} must be one of: {', '.join(map(str, f['options']))}")
            out[name] = value
        return out

    def public_rows(rows):
        """Never send password hashes to the browser."""
        return [{k: v for k, v in r.items() if k != "password_hash"} for r in (rows or [])]

    def screen_or_404(slug):
        return SCREENS.get(slug)

    # ------------------------------ pages ----------------------------------
    @app.route("/admin/manage")
    def admin_manage_page():
        if "user_id" not in session or not is_admin():
            return redirect("/login")
        screens = [{"slug": k, "title": v["title"], "table": v["table"]} for k, v in SCREENS.items()]
        return render_template("admin_manage.html", screens=screens, is_full_admin=session.get("role") == "Admin")

    @app.route("/admin/reports")
    def admin_reports_page():
        if "user_id" not in session or not is_admin():
            return redirect("/login")
        return render_template("admin_reports.html")

    @app.route("/admin/<slug>")
    def admin_screen_page(slug):
        spec = screen_or_404(slug)
        if not spec:
            return redirect("/admin/manage")
        if "user_id" not in session or not is_admin():
            return redirect("/login")
        if spec.get("admin_only") and session.get("role") != "Admin":
            return redirect("/admin/manage")
        return render_template("admin_table.html", screen=dict(spec, slug=slug))

    # ------------------------------ lookups --------------------------------
    @app.route("/api/admin/lookups", methods=["GET"])
    def admin_lookups():
        blocked = deny()
        if blocked:
            return blocked
        try:
            roles = supabase.table("roles").select("role_id, role_name").execute().data
            role_name = {r["role_id"]: r["role_name"] for r in roles}
            profiles = supabase.table("profiles").select("profile_id, full_name, email, role_id").execute().data
            restaurants = supabase.table("restaurants").select("restaurant_id, restaurant_name").execute().data
            customers = supabase.table("customers").select("customer_id, profile_id").execute().data
            orders = supabase.table("orders").select("order_id, order_status").execute().data
            who = {p["profile_id"]: p for p in profiles}

            def person(p):
                return f"{p['full_name']} ({p['email']})"

            return jsonify({
                "roles": [{"value": r["role_id"], "label": r["role_name"]} for r in roles],
                "restaurants": [{"value": r["restaurant_id"], "label": r["restaurant_name"]} for r in restaurants],
                "owners": [{"value": p["profile_id"], "label": person(p)} for p in profiles
                           if role_name.get(p["role_id"]) in ("Admin", "Restaurant Manager")],
                "drivers": [{"value": p["profile_id"], "label": person(p)} for p in profiles
                            if role_name.get(p["role_id"]) == "Delivery Driver"],
                "customers": [{"value": c["customer_id"],
                               "label": person(who[c["profile_id"]]) if c["profile_id"] in who else f"#{c['customer_id']}"}
                              for c in customers],
                "orders": [{"value": o["order_id"], "label": f"Order #{o['order_id']} - {o['order_status']}"}
                           for o in orders],
            }), 200
        except Exception as e:  # noqa: BLE001
            return jsonify({"status": "error", "message": str(e)}), 400

    # ------------------------------ CRUD API -------------------------------
    @app.route("/api/admin/crud/<slug>", methods=["GET"])
    def crud_list(slug):
        spec = screen_or_404(slug)
        if not spec:
            return jsonify({"status": "error", "message": "Unknown screen."}), 404
        blocked = deny(spec)
        if blocked:
            return blocked
        try:
            res = supabase.table(spec["table"]).select(spec.get("select", "*")).order(spec["pk"], desc=True).execute()
            return jsonify(public_rows(res.data)), 200
        except Exception as e:  # noqa: BLE001
            return jsonify({"status": "error", "message": str(e)}), 400

    @app.route("/api/admin/crud/<slug>", methods=["POST"])
    def crud_insert(slug):
        spec = screen_or_404(slug)
        if not spec:
            return jsonify({"status": "error", "message": "Unknown screen."}), 404
        blocked = deny(spec)
        if blocked:
            return blocked
        try:
            payload = clean(spec, request.get_json(silent=True) or {}, is_update=False)

            # reviews: customer and restaurant come from the chosen order
            if spec["table"] == "reviews":
                if not 1 <= payload["rating"] <= 5:
                    raise ValueError("Rating must be between 1 and 5.")
                order = supabase.table("orders").select("customer_id, restaurant_id") \
                    .eq("order_id", payload["order_id"]).execute().data
                if not order:
                    raise ValueError("Order not found.")
                payload["customer_id"] = order[0]["customer_id"]
                payload["restaurant_id"] = order[0]["restaurant_id"]

            res = supabase.table(spec["table"]).insert(payload).execute()

            # users: a Customer account also needs a row in the customers table
            if spec["table"] == "profiles" and res.data:
                role = supabase.table("roles").select("role_name").eq("role_id", payload["role_id"]).execute().data
                if role and role[0]["role_name"] == "Customer":
                    supabase.table("customers").insert({"profile_id": res.data[0]["profile_id"]}).execute()

            return jsonify({"status": "success", "data": public_rows(res.data)}), 201
        except ValueError as e:
            return jsonify({"status": "error", "message": str(e)}), 400
        except Exception as e:  # noqa: BLE001
            return jsonify({"status": "error", "message": str(e)}), 400

    @app.route("/api/admin/crud/<slug>/<pk>", methods=["PUT"])
    def crud_update(slug, pk):
        spec = screen_or_404(slug)
        if not spec:
            return jsonify({"status": "error", "message": "Unknown screen."}), 404
        blocked = deny(spec)
        if blocked:
            return blocked
        try:
            payload = clean(spec, request.get_json(silent=True) or {}, is_update=True)
            if not payload:
                raise ValueError("Nothing to update.")
            if spec["table"] == "reviews" and "rating" in payload and not 1 <= payload["rating"] <= 5:
                raise ValueError("Rating must be between 1 and 5.")
            if spec["table"] == "deliveries" and payload.get("delivery_status") == "Delivered":
                payload["delivered_at"] = datetime.now(timezone.utc).isoformat()
            if spec["table"] == "profiles" and to_pk(spec, pk) == session.get("user_id") \
                    and payload.get("is_active") is False:
                raise ValueError("You cannot deactivate your own account.")

            # NOTE: for orders, the database trigger records every status change in order_status_history.
            res = supabase.table(spec["table"]).update(payload).eq(spec["pk"], to_pk(spec, pk)).execute()
            if not res.data:
                return jsonify({"status": "error", "message": "Record not found."}), 404
            return jsonify({"status": "success", "data": public_rows(res.data)}), 200
        except ValueError as e:
            return jsonify({"status": "error", "message": str(e)}), 400
        except Exception as e:  # noqa: BLE001
            return jsonify({"status": "error", "message": str(e)}), 400

    @app.route("/api/admin/crud/<slug>/<pk>", methods=["DELETE"])
    def crud_delete(slug, pk):
        spec = screen_or_404(slug)
        if not spec:
            return jsonify({"status": "error", "message": "Unknown screen."}), 404
        blocked = deny(spec)
        if blocked:
            return blocked
        try:
            if spec["table"] == "profiles" and to_pk(spec, pk) == session.get("user_id"):
                raise ValueError("You cannot delete your own account.")
            res = supabase.table(spec["table"]).delete().eq(spec["pk"], to_pk(spec, pk)).execute()
            if not res.data:
                return jsonify({"status": "error", "message": "Record not found."}), 404
            return jsonify({"status": "success"}), 200
        except ValueError as e:
            return jsonify({"status": "error", "message": str(e)}), 400
        except Exception as e:  # noqa: BLE001
            msg = str(e)
            if "foreign key" in msg.lower() or "violates" in msg.lower():
                msg = "This record is used by other records (foreign key), so it cannot be deleted. " \
                      "Delete or change the related records first."
            return jsonify({"status": "error", "message": msg}), 400

    # ------------------------------ reports --------------------------------
    @app.route("/api/admin/reports", methods=["GET"])
    def admin_reports():
        """The 7 SQL queries (created as views in Views_Reports.sql)."""
        blocked = deny()
        if blocked:
            return blocked
        reports = []
        for view, title, concepts in REPORT_VIEWS:
            try:
                rows = supabase.table(view).select("*").execute().data
                reports.append({"view": view, "title": title, "concepts": concepts, "rows": rows})
            except Exception as e:  # noqa: BLE001
                reports.append({"view": view, "title": title, "concepts": concepts, "rows": [],
                                "error": "View not found. Run Views_Reports.sql in the Supabase SQL Editor. " + str(e)})
        return jsonify(reports), 200

    @app.route("/api/admin/functions/order_total/<int:order_id>", methods=["GET"])
    def fn_order_total(order_id):
        blocked = deny()
        if blocked:
            return blocked
        try:
            res = supabase.rpc("calculate_order_total", {"p_order_id": order_id}).execute()
            return jsonify({"order_id": order_id, "total": res.data}), 200
        except Exception as e:  # noqa: BLE001
            return jsonify({"status": "error", "message": str(e)}), 400

    @app.route("/api/admin/functions/restaurant_rating/<int:restaurant_id>", methods=["GET"])
    def fn_restaurant_rating(restaurant_id):
        blocked = deny()
        if blocked:
            return blocked
        try:
            res = supabase.rpc("get_average_restaurant_rating", {"p_restaurant_id": restaurant_id}).execute()
            return jsonify({"restaurant_id": restaurant_id, "average_rating": res.data}), 200
        except Exception as e:  # noqa: BLE001
            return jsonify({"status": "error", "message": str(e)}), 400
