from flask import (

    Blueprint,
    render_template,
    request,
    redirect,
    flash,

)

from db import (
    get_connection,
    close_connection,
)

from services.purchase_conversion_engine import (
    PurchaseConversionEngine
)

paper_purchase_bp = Blueprint(

    "paper_purchase_bp",
    __name__,

)

# ======================================
# شراء ورق
# ======================================

@paper_purchase_bp.route(

    "/paper_purchase",

    methods=["GET", "POST"],

)
def paper_purchase():

    conn = get_connection()

    if request.method == "POST":

        try:

            paper_name = request.form.get(
                "paper_name"
            )

            width = float(
                request.form.get("width")
            )

            height = float(
                request.form.get("height")
            )

            gsm = float(
                request.form.get("gsm")
            )

            input_unit = request.form.get(
                "input_unit"
            )

            input_quantity = float(
                request.form.get(
                    "input_quantity"
                )
            )

            sheets_per_package = float(

                request.form.get(
                    "sheets_per_package"
                ) or 0

            )

            # ================= التحويل =================

            conversion_engine = (

                PurchaseConversionEngine(

                    width=width,

                    height=height,

                    gsm=gsm,

                    input_unit=input_unit,

                    input_quantity=input_quantity,

                    sheets_per_package=
                        sheets_per_package,
                )
            )

            sheets_quantity = (

                conversion_engine
                .convert_to_sheets()

            )

            cursor = conn.cursor()

            # ================= تسجيل حركة =================

            cursor.execute(

                """

                INSERT INTO
                inventory_transactions

                (

                    transaction_type,

                    source_type,

                    width,

                    height,

                    gsm,

                    sheets_quantity,

                    input_quantity,

                    input_unit,

                    notes

                )

                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)

                """,

                (

                    "purchase",

                    paper_name,

                    width,

                    height,

                    gsm,

                    sheets_quantity,

                    input_quantity,

                    input_unit,

                    "شراء ورق",

                ),
            )

            conn.commit()

            flash(

                f"✅ تم إضافة {sheets_quantity} فرخ",

                "success",

            )

            return redirect(
                "/paper_purchase"
            )

        except Exception as e:

            conn.rollback()

            flash(
                str(e),
                "error",
            )

            raise

    close_connection(conn)

    return render_template(
        "paper_purchase.html"
    )