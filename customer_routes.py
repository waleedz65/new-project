from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    flash,
    url_for,
)

from db import (
    get_connection,
    close_connection,
)

from utils.error_handler import (
    handle_error,
)


# ================= BLUEPRINT =================
customer_bp = Blueprint(
    "customer_bp",
    __name__,
)


# ================= CUSTOMERS =================
@customer_bp.route("/customers")
def customers():

    conn = get_connection()

    customers = conn.execute(
        """
        SELECT *
        FROM customers
        ORDER BY id DESC
        """
    ).fetchall()

    close_connection(conn)

    return render_template(
        "customers.html",
        customers=customers,
    )

# ================= ADD CUSTOMER PAGE =================
@customer_bp.route("/add_customer")
def add_customer_page():

    return render_template(
        "add_customer.html"
    )

# ================= ADD CUSTOMER =================
@customer_bp.route(
    "/add_customer",
    methods=["POST"],
)
def add_customer():

    conn = get_connection()

    try:

        name = request.form["name"]

        phone = request.form["phone"]

        address = request.form["address"]

        conn.execute(
            """
            INSERT INTO customers
            (
                name,
                phone,
                address
            )

            VALUES (?, ?, ?)
            """,
            (
                name,
                phone,
                address,
            ),
        )

        conn.commit()

        flash(
            "✅ تم إضافة العميل",
            "success",
        )

    except Exception as e:

        error_message = handle_error(
            conn,
            e,
        )

        flash(
            error_message,
            "error",
        )

    finally:

        close_connection(conn)

    return redirect(
    url_for(
        "customer_bp.customers"
    )
)