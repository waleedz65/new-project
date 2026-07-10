from flask import (
    Blueprint,
    render_template,
)

from db import get_connection

from db import (
    get_connection,
    close_connection,
)
inventory_bp = Blueprint(
    "inventory_bp",
    __name__,
)


# ================= STOCK MOVEMENTS =================
@inventory_bp.route("/movements")
def movements():

    conn = get_connection()

    data = conn.execute(
        """
        SELECT

            stock_movements.*,

            products.name,

            products.purchase_price

        FROM stock_movements

        JOIN products
        ON stock_movements.product_id = products.id

        ORDER BY stock_movements.id DESC
        """
    ).fetchall()

    close_connection(conn)

    return render_template(
        "movements.html",
        data=data,
    )


# ================= DEBUG BATCHES =================
@inventory_bp.route("/debug_batches")
def debug_batches():

    conn = get_connection()

    rows = conn.execute(
        """
        SELECT *
        FROM inventory_batches
        ORDER BY id DESC
        """
    ).fetchall()

    conn.close()

    output = "<h2>BATCHES</h2><br>"

    for row in rows:

        output += f"{dict(row)}<br><br>"

    return output