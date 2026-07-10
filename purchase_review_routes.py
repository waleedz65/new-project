from flask import (
    Blueprint,
    render_template,
    request,
)

from db import (
    get_connection,
    close_connection,
)

purchase_review_bp = Blueprint(
    "purchase_review_bp",
    __name__,
)

# ================= PURCHASE INVOICES =================
@purchase_review_bp.route(
    "/purchase_invoices"
)
def purchase_invoices_list():

    conn = get_connection()

    search = request.args.get(
        "search",
        ""
    ).strip()

    if search:

        invoices = conn.execute(
            """

            SELECT

                purchase_invoice_headers.invoice_number,

                suppliers.name as supplier_name,

                purchase_invoice_headers.total,

                purchase_invoice_headers.invoice_date as date

            FROM purchase_invoice_headers

            LEFT JOIN suppliers

            ON purchase_invoice_headers.supplier_id = suppliers.id

            WHERE purchase_invoice_headers.invoice_number LIKE ?

            ORDER BY purchase_invoice_headers.invoice_number DESC

            """,
            (f"%{search}%",),
        ).fetchall()

    else:

        invoices = conn.execute(
            """

            SELECT

                purchase_invoice_headers.invoice_number,

                suppliers.name as supplier_name,

                purchase_invoice_headers.total,

                purchase_invoice_headers.invoice_date as date

            FROM purchase_invoice_headers

            LEFT JOIN suppliers

            ON purchase_invoice_headers.supplier_id = suppliers.id

            ORDER BY purchase_invoice_headers.invoice_number DESC

            """
        ).fetchall()

    close_connection(conn)

    return render_template(
        "purchase_invoices.html",
        invoices=invoices,
    )