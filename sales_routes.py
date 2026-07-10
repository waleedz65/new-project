from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    flash,
    session,
)

from utils.error_handler import (
    handle_error,
)

from db import get_connection

from invoice_service import (
    process_sales_invoice,
)

from db import (
    get_connection,
    close_connection,
)

sales_bp = Blueprint(
    "sales_bp",
    __name__,
)


# ================= SALES INVOICE =================
@sales_bp.route(
    "/invoice",
    methods=["GET", "POST"],
)
def invoice():

    conn = get_connection()

    products = conn.execute(
        """
        SELECT

            id,

            name,

            quantity AS available_stock,

            price AS sale_price,

            purchase_price

        FROM products

        ORDER BY name
        """
    ).fetchall()

    customers = conn.execute(
        """
        SELECT *
        FROM customers
        ORDER BY name
        """
    ).fetchall()

    if request.method == "POST":

        try:

            customer_id = request.form.get(
                "customer_id"
            )

            if not customer_id:

                flash(
                    "❌ اختر العميل أولاً",
                    "error",
                )

                return redirect("/invoice")

            customer_id = int(customer_id)

            product_ids = request.form.getlist(
                "product[]"
            )

            quantities = request.form.getlist(
                "quantity[]"
            )

            invoice_number = process_sales_invoice(
                conn=conn,
                customer_id=customer_id,
                product_ids=product_ids,
                quantities=quantities,
            )

            session[
                "last_invoice"
            ] = invoice_number

            flash(
                "✅ تم حفظ الفاتورة بنجاح",
                "success",
            )

            return redirect("/invoice")

        except Exception as e:

            handle_error(conn, e)

            return redirect("/invoice")

    close_connection(conn)

    return render_template(
        "invoice.html",
        products=products,
        customers=customers,
    )