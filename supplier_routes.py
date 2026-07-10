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
supplier_bp = Blueprint(
    "supplier_bp",
    __name__,
)


# ================= SUPPLIERS =================
# ================= SUPPLIERS =================
@supplier_bp.route("/suppliers")
def suppliers():

    conn = get_connection()

    search = request.args.get(
        "search",
        ""
    )

    if search:

        suppliers = conn.execute(
            """
            SELECT *
            FROM suppliers

            WHERE name LIKE ?

            ORDER BY id DESC
            """,
            (
                f"%{search}%",
            ),
        ).fetchall()

    else:

        suppliers = conn.execute(
            """
            SELECT *
            FROM suppliers
            ORDER BY id DESC
            """
        ).fetchall()

    close_connection(conn)

    return render_template(
        "suppliers.html",
        suppliers=suppliers,
        search=search,
    )

# ================= ADD SUPPLIER PAGE =================
@supplier_bp.route("/add_supplier")
def add_supplier_page():

    return render_template(
        "add_supplier.html"
    )


# ================= ADD SUPPLIER =================
@supplier_bp.route(
    "/add_supplier",
    methods=["POST"],
)
def add_supplier():

    conn = get_connection()

    try:

        name = request.form["name"]

        phone = request.form["phone"]

        address = request.form["address"]

        notes = request.form["notes"]

        conn.execute(
            """
            INSERT INTO suppliers
            (
                name,
                phone,
                address,
                notes
            )

            VALUES (?, ?, ?, ?)
            """,
            (
                name,
                phone,
                address,
                notes,
            ),
        )

        conn.commit()

        flash(
            "✅ تم إضافة المورد",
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
            "supplier_bp.suppliers"
        )
    )