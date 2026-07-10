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

product_bp = Blueprint(
    "product_bp",
    __name__,
)


# ================= PRODUCTS LIST =================
@product_bp.route("/products")
def products_list():

    conn = get_connection()

    search = request.args.get(
        "search",
        "",
    ).strip()

    product_type = request.args.get(
        "type",
        "",
    ).strip()

    sql = """
    SELECT

        products.*,

        units.name AS unit_name

    FROM products

    LEFT JOIN units
    ON products.unit_id = units.id

    WHERE 1=1
    """

    params = []

    if search:

        sql += """

        AND LOWER(products.name)
        LIKE LOWER(?)

        """

        params.append(
            f"%{search}%"
        )

    if product_type:

        sql += """

        AND products.product_type=?

        """

        params.append(
            product_type
        )

    sql += """

    ORDER BY products.name

    """

    products = conn.execute(
        sql,
        params,
    ).fetchall()

    close_connection(conn)

    return render_template(
        "products.html",
        products=products,
        search=search,
        product_type=product_type,
    )


# ================= ADD PRODUCT =================
@product_bp.route(
    "/add_product",
    methods=["GET", "POST"],
)
def add_product():

    conn = get_connection()

    units = conn.execute(
        """
        SELECT *
        FROM units
        ORDER BY name
        """
    ).fetchall()

    if request.method == "POST":

        code = request.form.get(
            "code",
            "",
        ).strip()

        name = request.form.get(
            "name",
            "",
        ).strip()

        product_type = request.form.get(
            "product_type",
            "raw",
        )

        unit_id = request.form.get(
            "unit_id"
        )

        price = float(
            request.form.get(
                "price"
            ) or 0
        )

        purchase_price = float(
            request.form.get(
                "purchase_price"
            ) or 0
        )

        quantity = float(
            request.form.get(
                "quantity"
            ) or 0
        )

        min_quantity = float(
            request.form.get(
                "min_quantity"
            ) or 0
        )

        gsm = request.form.get(
            "gsm"
        )

        width = request.form.get(
            "width"
        )

        height = request.form.get(
            "height"
        )

        size = request.form.get(
            "size",
            "",
        ).strip()

        specification = request.form.get(
            "specification",
            "",
        ).strip()

        brand = request.form.get(
            "brand",
            "",
        ).strip()

        # التحقق من عدم التكرار
        existing = conn.execute(
            """
            SELECT id
            FROM products
            WHERE LOWER(name)=LOWER(?)
            LIMIT 1
            """,
            (name,),
        ).fetchone()

        if existing:

            flash(
                "⚠️ المنتج موجود بالفعل",
                "warning",
            )

            return redirect(
                "/add_product"
            )

        conn.execute(
            """
            INSERT INTO products
            (

                code,
                name,
                product_type,
                unit_id,
                price,
                purchase_price,
                quantity,
                min_quantity,
                gsm,
                width,
                height,
                size,
                specification,
                brand

            )

            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (

                code,
                name,
                product_type,
                unit_id,
                price,
                purchase_price,
                quantity,
                min_quantity,
                gsm,
                width,
                height,
                size,
                specification,
                brand,

            ),
        )

        conn.commit()

        flash(
            "✅ تم إضافة المنتج بنجاح",
            "success",
        )

        return redirect(
            "/products"
        )

    close_connection(conn)

    return render_template(
        "add_product.html",
        units=units,
    )


# ================= EDIT PRODUCT =================
@product_bp.route(
    "/edit_product/<int:product_id>",
    methods=["GET", "POST"],
)
def edit_product(product_id):

    conn = get_connection()

    product = conn.execute(
        """
        SELECT *
        FROM products
        WHERE id=?
        """,
        (product_id,),
    ).fetchone()

    if not product:

        close_connection(conn)

        flash(
            "❌ المنتج غير موجود",
            "error",
        )

        return redirect(
            "/products"
        )

    units = conn.execute(
        """
        SELECT *
        FROM units
        ORDER BY name
        """
    ).fetchall()

    if request.method == "POST":

        code = request.form.get(
            "code",
            "",
        ).strip()

        name = request.form.get(
            "name",
            "",
        ).strip()

        product_type = request.form.get(
            "product_type",
            "raw",
        )

        unit_id = request.form.get(
            "unit_id"
        )

        price = float(
            request.form.get(
                "price"
            ) or 0
        )

        purchase_price = float(
            request.form.get(
                "purchase_price"
            ) or 0
        )

        quantity = float(
            request.form.get(
                "quantity"
            ) or 0
        )

        min_quantity = float(
            request.form.get(
                "min_quantity"
            ) or 0
        )

        gsm = request.form.get(
            "gsm"
        )

        width = request.form.get(
            "width"
        )

        height = request.form.get(
            "height"
        )

        size = request.form.get(
            "size",
            "",
        ).strip()

        specification = request.form.get(
            "specification",
            "",
        ).strip()

        brand = request.form.get(
            "brand",
            "",
        ).strip()

        conn.execute(
            """
            UPDATE products

            SET

                code=?,
                name=?,
                product_type=?,
                unit_id=?,
                price=?,
                purchase_price=?,
                quantity=?,
                min_quantity=?,
                gsm=?,
                width=?,
                height=?,
                size=?,
                specification=?,
                brand=?

            WHERE id=?
            """,
            (

                code,
                name,
                product_type,
                unit_id,
                price,
                purchase_price,
                quantity,
                min_quantity,
                gsm,
                width,
                height,
                size,
                specification,
                brand,
                product_id,

            ),
        )

        conn.commit()

        flash(
            "✅ تم تعديل المنتج بنجاح",
            "success",
        )

        return redirect(
            "/products"
        )

    close_connection(conn)

    return render_template(
        "edit_product.html",
        product=product,
        units=units,
    )


# ================= DELETE PRODUCT =================
@product_bp.route(
    "/delete_product/<int:product_id>"
)
def delete_product(product_id):

    conn = get_connection()

    # التحقق من عدم وجود حركات
    movements = conn.execute(
        """
        SELECT COUNT(*) as count
        FROM stock_movements
        WHERE product_id=?
        """,
        (product_id,),
    ).fetchone()["count"]

    if movements > 0:

        close_connection(conn)

        flash(
            "❌ لا يمكن حذف منتج له حركات مخزون",
            "error",
        )

        return redirect(
            "/products"
        )

    conn.execute(
        """
        DELETE FROM products
        WHERE id=?
        """,
        (product_id,),
    )

    conn.commit()

    close_connection(conn)

    flash(
        "🗑 تم حذف المنتج",
        "success",
    )

    return redirect(
        "/products"
    )