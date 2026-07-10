from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    flash,
)

from utils.product_formatter import (
    build_product_display,
)

from utils.helpers import today

from utils.error_handler import (
    handle_error,
)

from invoice_service import (
    process_purchase_invoice,
)

from db import (
    get_connection,
    close_connection,
)
from utils.helpers import today

purchase_bp = Blueprint(
    "purchase_bp",
    __name__,
)


# ================= PURCHASE INVOICE =================
@purchase_bp.route(
    "/purchase_invoice",
    methods=["GET", "POST"],
)
def purchase_invoice():

    conn = get_connection()

    # ================= PRODUCTS =================

    products = conn.execute(
        """

        SELECT

            products.*,

            units.name AS unit_name

        FROM products

        LEFT JOIN units
            ON products.unit_id = units.id

        ORDER BY products.name

        """,
    ).fetchall()

    products = [
        dict(p)
        for p in products
    ]

    for p in products:

        p["display_name"] = (
            build_product_display(p)
        )

    # ================= SUPPLIERS =================

    suppliers = conn.execute(
        """

        SELECT *

        FROM suppliers

        ORDER BY name

        """,
    ).fetchall()

    # ================= UNITS =================

    units = conn.execute(
        """

        SELECT *

        FROM units

        ORDER BY name

        """,
    ).fetchall()

    # ================= POST =================

    if request.method == "POST":

        try:

            supplier_id = request.form.get(
                "supplier_id"
            )

            if not supplier_id:

                flash(
                    "❌ اختر المورد",
                    "error",
                )

                return redirect(
                    "/purchase_invoice"
                )

            supplier_id = int(
                supplier_id
            )

            product_ids = request.form.getlist(
                "product[]"
            )

            quantities = request.form.getlist(
                "quantity[]"
            )

            prices = request.form.getlist(
                "price[]"
            )

            purchase_methods = request.form.getlist(
                "purchase_method[]"
            )

            input_quantities = request.form.getlist(
                "input_quantity[]"
            )

            input_units = request.form.getlist(
                "input_unit[]"
            )

            sheets_quantities = request.form.getlist(
                "sheets_quantity[]"
            )

            sheet_costs = request.form.getlist(
                "sheet_cost[]"
            )

            new_product_names = request.form.getlist(
                "new_product_name[]"
            )

            new_product_types = request.form.getlist(
                "new_product_type[]"
            )

            new_unit_ids = request.form.getlist(
                "new_unit_id[]"
            )

            invoice_number = (
                process_purchase_invoice(

                    conn=conn,

                    supplier_id=supplier_id,

                    product_ids=product_ids,

                    quantities=quantities,

                    prices=prices,

                    new_product_names=new_product_names,

                    new_product_types=new_product_types,

                    new_unit_ids=new_unit_ids,

                    purchase_methods=purchase_methods,

                    input_quantities=input_quantities,

                    input_units=input_units,

                    sheets_quantities=sheets_quantities,

                    sheet_costs=sheet_costs,
                )
            )

            flash(
                f"✅ تم حفظ فاتورة الشراء رقم {invoice_number}",
                "success",
            )

            return redirect(
                "/purchase_invoice"
            )

        except Exception as e:

            conn.rollback()

            print(
                "PURCHASE ERROR =>",
                str(e),
            )

            flash(
                f"❌ {str(e)}",
                "error",
            )

            raise

    # ================= NEXT INVOICE NUMBER =================

    last_invoice = conn.execute(
        """

        SELECT
        MAX(invoice_number)

        FROM purchase_invoice_headers

        """,
    ).fetchone()

    last_number = last_invoice[0]

    if last_number:

        next_invoice_number = (
            int(last_number) + 1
        )

    else:

        next_invoice_number = 1001

    close_connection(conn)

    return render_template(

        "purchase_invoice.html",

        products=products,

        suppliers=suppliers,

        units=units,

        today=today(),

        next_invoice_number=next_invoice_number,
    )

# ================= PRODUCTION PURCHASE REQUESTS =================
@purchase_bp.route("/production_purchase_requests")
def production_purchase_requests():

    conn = get_connection()

    requests = conn.execute(
        """
        SELECT

            ppr.*,

            p.name AS product_name,

            cr.id AS recipe_number,

            c.name AS customer_name

        FROM production_purchase_requests ppr

        LEFT JOIN products p
            ON p.id = ppr.product_id

        LEFT JOIN conversion_recipes cr
            ON cr.id = ppr.recipe_id

        LEFT JOIN customers c
            ON c.id = cr.customer_id

        WHERE ppr.request_status IN
        (
            'جديد',
            'تم الإرسال للمشتريات',
            'تم الطلب'
        )

        ORDER BY ppr.id DESC
        """
    ).fetchall()

    close_connection(conn)

    return render_template(
        "production_purchase_requests.html",
        requests=requests,
    )

# ================= MARK REQUEST ORDERED =================
@purchase_bp.route(
    "/mark_request_ordered/<int:request_id>",
    methods=["POST"],
)
def mark_request_ordered(request_id):

    conn = get_connection()

    try:

        conn.execute(
            """
            UPDATE production_purchase_requests

            SET request_status=?

            WHERE id=?
            """,
            (
                "تم الإرسال للمشتريات",
                request_id,
            ),
        )

        conn.commit()

        flash(
            "✅ تم إرسال الطلب إلى إدارة المشتريات.",
            "success",
        )

    except Exception as e:

        conn.rollback()

        flash(
            str(e),
            "error",
        )

    finally:

        close_connection(conn)

    return redirect(
        "/production_purchase_requests"
    )

# ================= DEBUG CUSTOMER =================
@purchase_bp.route("/debug_recipe_customer")
def debug_recipe_customer():

    conn = get_connection()

    rows = conn.execute(
        """
        SELECT

            cr.id AS recipe_id,

            cr.customer_id,

            c.name AS customer_name

        FROM conversion_recipes cr

        LEFT JOIN customers c
            ON c.id = cr.customer_id

        ORDER BY cr.id DESC
        """
    ).fetchall()

    html = "<h2>Recipe Customers</h2><hr>"

    for row in rows:

        html += f"<pre>{dict(row)}</pre>"

    close_connection(conn)

    return html