from flask import (
    Blueprint,
    render_template,
)

from db import get_connection

from db import (
    get_connection,
    close_connection,
)

dashboard_bp = Blueprint(
    "dashboard_bp",
    __name__,
)


# ================= DASHBOARD =================
@dashboard_bp.route("/")
def index():

    conn = get_connection()

    total_products = conn.execute(
        """
        SELECT COUNT(*)
        FROM products
        """
    ).fetchone()[0]

    total_customers = conn.execute(
        """
        SELECT COUNT(*)
        FROM customers
        """
    ).fetchone()[0]

    total_invoices = conn.execute(
        """
        SELECT COUNT(*)
        FROM invoices
        """
    ).fetchone()[0]

    # ================= OUT OF STOCK =================

    out_of_stock = conn.execute(
        """
        SELECT *
        FROM products
        WHERE quantity = 0
        ORDER BY name
        """
    ).fetchall()

    # ================= LOW STOCK =================

    low_stock = conn.execute(
        """
        SELECT *
        FROM products
        WHERE quantity > 0
          AND quantity <= minimum_stock
        ORDER BY quantity ASC
        """
    ).fetchall()

    # ================= INVENTORY VALUE =================

    inventory_value = conn.execute(
        """
        SELECT IFNULL(
            SUM(quantity_remaining * unit_cost),
            0
        )
        FROM inventory_batches
        WHERE quantity_remaining > 0
        """
    ).fetchone()[0]

    # ================= PRODUCTION PURCHASE REQUESTS =================
    # الطلبات التي تحتاج إجراءً (جديدة أو بانتظار توريد)

    production_requests_count = conn.execute(
        """
        SELECT COUNT(*)
        FROM production_purchase_requests
        WHERE request_status LIKE '%جديد%'
           OR request_status LIKE '%إرسال%'
           OR request_status LIKE '%طلب%'
        """
    ).fetchone()[0]
    
 # ================= WAITING MATERIAL APPROVAL =================

    waiting_material_approval = conn.execute(
        """
        SELECT COUNT(*)

        FROM conversion_recipes

        WHERE

            production_status IN
            (
                'بانتظار اعتماد الخامات',
                'بانتظار توريد خامات'
            )

            AND production_status != 'تم صرف الخامات'
        """
    ).fetchone()[0]

# ================= READY FOR PRODUCTION =================

    ready_for_production = conn.execute(
        """
        SELECT COUNT(*)
        FROM conversion_recipes
        WHERE production_status='تم صرف الخامات'
        """
    ).fetchone()[0]

# ================= IN PRODUCTION =================

    in_production = conn.execute(
        """
        SELECT COUNT(*)
        FROM conversion_recipes
        WHERE production_status='تحت الإنتاج'
        """
    ).fetchone()[0]

# ================= READY FOR DELIVERY =================

    ready_for_delivery = conn.execute(
        """
        SELECT COUNT(*)
        FROM conversion_recipes
        WHERE production_status='جاهز للتسليم'
        """
    ).fetchone()[0]

# ================= DELIVERED =================
    delivered_count = conn.execute(
        """
        SELECT COUNT(*)

        FROM conversion_recipes

        WHERE production_status='تم التسليم'
        """
    ).fetchone()[0]

    close_connection(conn)

    return render_template(
        "index.html",
        products_count=total_products,
        customers_count=total_customers,
        invoices_count=total_invoices,
        out_of_stock=out_of_stock,
        low_stock=low_stock,
        inventory_value=inventory_value,
        production_requests_count=production_requests_count,
        waiting_material_approval=waiting_material_approval,
        ready_for_production=ready_for_production,
        in_production=in_production,
        ready_for_delivery=ready_for_delivery,
        delivered_count=delivered_count
    )