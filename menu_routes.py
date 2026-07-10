from flask import (
    Blueprint,
    render_template,
)

from db import get_connection, close_connection

menu_bp = Blueprint(
    "menu_bp",
    __name__,
)

# ================= CUSTOMERS MENU =================
@menu_bp.route("/customers_menu")
def customers_menu():

    return render_template(
        "customers_menu.html"
    )

# ================= PRODUCTS MENU =================
@menu_bp.route("/products_menu")
def products_menu():

    return render_template(
        "products_menu.html"
    )

# ================= SUPPLIERS MENU =================
@menu_bp.route("/suppliers_menu")
def suppliers_menu():

    return render_template(
        "suppliers_menu.html"
    )

# ================= PURCHASE MENU =================
@menu_bp.route("/purchase_menu")
def purchase_menu():

    conn = get_connection()
    production_requests_count = conn.execute(
    """
    SELECT COUNT(*)
    FROM production_purchase_requests
    WHERE request_status='✅ تم إرسال طلب شراء الإنتاج إلى إدارة المشتريات.'
    """
).fetchone()[0]
    close_connection(conn)

    return render_template(
        "purchase_menu.html",
        production_requests_count=production_requests_count
    )

# ================= UNITS MENU =================
@menu_bp.route("/units_menu")
def units_menu():

    return render_template(
        "units_menu.html"
    )

# ================= CONVERSIONS MENU =================
@menu_bp.route("/conversions_menu")
def conversions_menu():

    return render_template(
        "conversions_menu.html"
    )
# ================= SALES MENU =================
@menu_bp.route("/invoice_menu")
def invoice_menu():

    return render_template(
        "invoice_menu.html"
    )