from flask import (
    Blueprint,
    render_template,
    request,
    flash,
    redirect,
    url_for,
)

from db import (
    get_connection,
    close_connection,
)

from services.paper_recommendation_engine import (
    PaperRecommendationEngine,
)

from services.inventory_engine import (
    InventoryEngine,
)

from invoice_service import (
    consume_inventory_fifo,
    create_stock_movement,
)

from utils.helpers import now

# ================= BLUEPRINT =================
recipe_bp = Blueprint(
    "recipe_bp",
    __name__,
)

# ================= RECIPES MENU =================
@recipe_bp.route("/recipes_menu")
def recipes_menu():

    return render_template(
        "recipes_menu.html"
    )

# ================= RECIPES LIST =================
@recipe_bp.route("/recipes")
def recipes_list():

    conn = get_connection()

    search = request.args.get(
        "search",
        "",
    ).strip()

    production_status = request.args.get(
        "status",
        "",
    ).strip()

    sql = """
    SELECT

        conversion_recipes.*,

        customers.name
        AS customer_name

    FROM conversion_recipes

    LEFT JOIN customers
    ON conversion_recipes.customer_id
    = customers.id

    WHERE 1=1
    """

    params = []

    if search:

        sql += """

        AND (

            LOWER(customers.name)
            LIKE LOWER(?)

            OR

            LOWER(conversion_recipes.finished_product)
            LIKE LOWER(?)

        )
        """

        params.extend(
            [
                f"%{search}%",
                f"%{search}%"
            ]
        )

    if production_status:

        sql += """

        AND conversion_recipes.production_status=?

        """

        params.append(
            production_status
        )

    sql += """

    ORDER BY conversion_recipes.id DESC

    """

    recipes = conn.execute(
        sql,
        params,
    ).fetchall()
    rows = conn.execute("""
    SELECT DISTINCT production_status
    FROM conversion_recipes
    ORDER BY production_status
    """).fetchall()

    print("\n========== الحالات الموجودة ==========\n")

    for r in rows:

        print(r["production_status"])

    close_connection(conn)

    return render_template(
        "recipes.html",
        recipes=recipes,
        search=search,
        production_status=production_status,
    )

# ================= ADD RECIPE =================
@recipe_bp.route(
    "/add_recipe",
    methods=["GET", "POST"],
)
def add_recipe():

    conn = get_connection()

    customers = conn.execute(
        """
        SELECT *
        FROM customers
        ORDER BY name
        """
    ).fetchall()

    products = conn.execute(
        """
        SELECT *
        FROM products
        ORDER BY name
        """
    ).fetchall()

    paper_sizes = conn.execute(
        """
        SELECT *
        FROM paper_sizes
        ORDER BY name
        """
    ).fetchall()

    if request.method == "POST":
        print("===add_recipe POST data===")

        customer_id = request.form.get(
            "customer_id"
        )

        finished_product = request.form.get(
            "finished_product"
        )

        final_size_id = request.form.get(
            "final_size_id"
        )

        output_quantity = request.form.get(
            "output_quantity"
        )

        copies_count = request.form.get(
            "copies_count"
        )

        total_pages = request.form.get(
            "total_pages"
        )

        print_type = request.form.get(
            "print_type"
        )

        # ================= الغلاف =================

        has_cover = request.form.get(
            "has_cover"
        )

        cover_size_id = request.form.get(
            "cover_size_id"
        )

        cover_gsm = request.form.get(
            "cover_gsm"
        )

        cover_print_type = request.form.get(
            "cover_print_type"
        )

        cover_waste_percent = request.form.get(
            "cover_waste_percent"
        ) or 2

        machine_type = request.form.get(
            "machine_type"
        )

        delivery_date = request.form.get(
            "delivery_date"
        )

        notes = request.form.get(
            "notes"
        )

        cursor = conn.cursor()
        inner_paper_id = request.form.get(
            "inner_paper"
        )

        inner_gsm = request.form.get(
            "inner_gsm"
        )

        cover_paper_id = (
            request.form.get("cover_paper") or None
        )

        print("HAS COVER =", has_cover)
        print("COVER PAPER =", cover_paper_id)
        print("COVER SIZE =", cover_size_id)
        print(
            "COVER PAPER ID =>",
            cover_paper_id
        )
        print("========== FORM ==========")

        for k, v in request.form.items():
            print(k, "=", v)

        print("==========================")
        cursor.execute(
            """
            
            INSERT INTO conversion_recipes
            (

                customer_id,
                finished_product,
                final_size_id,
                output_quantity,
                copies_count,
                total_pages,
                print_type,
                machine_type,
                delivery_date,
                notes,
                inner_paper_id,
                inner_gsm,
                cover_paper_id,
                has_cover,
                cover_size_id,
                cover_gsm,
                cover_print_type,
                cover_waste_percent

            )

            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                customer_id,
                finished_product,
                final_size_id,
                output_quantity,
                copies_count,
                total_pages,
                print_type,
                machine_type,
                delivery_date,
                notes,
                inner_paper_id,
                inner_gsm,
                cover_paper_id,
                has_cover,
                cover_size_id,
                cover_gsm,
                cover_print_type,
                cover_waste_percent
            ),
        )

        recipe_id = cursor.lastrowid

        conn.commit()

        close_connection(conn)

        return redirect(
            url_for(
                "recipe_bp.recipe_details",
                recipe_id=recipe_id,
            )
        )

    close_connection(conn)

    return render_template(
        "add_recipe.html",
        customers=customers,
        products=products,
        paper_sizes=paper_sizes,
    )

# ================= RECIPE DETAILS =================
@recipe_bp.route(
    "/recipe/<int:recipe_id>",
    methods=["GET", "POST"],
)
def recipe_details(recipe_id):

    conn = get_connection()
    message = request.args.get("message")

    message_type = request.args.get("message_type", "info")

    recipe = conn.execute(
        """
        SELECT

            conversion_recipes.*,

            customers.name
            AS customer_name

        FROM conversion_recipes

        LEFT JOIN customers
        ON conversion_recipes.customer_id
        = customers.id

        WHERE conversion_recipes.id=?
        """,
        (recipe_id,),
    ).fetchone()

    if not recipe:

        close_connection(conn)

        flash(
            "❌ التشغيل غير موجود",
            "error",
        )

        return redirect(
            url_for(
                "recipe_bp.recipes_list"
            )
        )

    # ================= PAPER RECOMMENDATIONS =================


    # ================= PRODUCTS =================

    products = conn.execute(
        """
        SELECT

            id,
            name,
            product_type,
            quantity

        FROM products

        ORDER BY name
        """
    ).fetchall()

    # ================= ITEMS =================

    items = conn.execute(
        """
        SELECT

            recipe_items.*,

            products.name
            AS product_name,

            products.product_type
            AS product_type,

            products.quantity
            AS stock_quantity

        FROM recipe_items

        LEFT JOIN products
        ON recipe_items.product_id
        = products.id

        WHERE recipe_items.recipe_id=?

        ORDER BY recipe_items.id DESC
        """,
        (recipe_id,),
    ).fetchall()
    #================= PAPER ANALYSIS =================

    paper_analysis = conn.execute(
        """
        SELECT *

        FROM recipe_paper_analysis

        WHERE recipe_id=?

        ORDER BY id ASC
        """,
        (recipe_id,),
    ).fetchall()
    show_paper_analysis = any(
    row["approval_status"] in ("pending", "partial")
    for row in paper_analysis
)

    recommendations = paper_analysis

    show_paper_analysis = (
        recipe["production_status"] != "تم صرف الخامات"
    )
    # ================= PAPER SUGGESTIONS =================

    paper_suggestions = conn.execute(
        """
        SELECT

            parent_sizes.name
            AS parent_size,

            child_sizes.name
            AS child_size,

            paper_conversion_rules.imposition_count,

            paper_conversion_rules.waste_percent,

            paper_conversion_rules.direction,

            paper_conversion_rules.priority_level,

            paper_conversion_rules.notes,

            products.quantity
            AS stock_quantity

        FROM paper_conversion_rules

        LEFT JOIN paper_sizes AS parent_sizes
        ON paper_conversion_rules.parent_size_id
        = parent_sizes.id

        LEFT JOIN paper_sizes AS child_sizes
        ON paper_conversion_rules.child_size_id
        = child_sizes.id

        LEFT JOIN products
        ON products.name = parent_sizes.name

        WHERE
            paper_conversion_rules.child_size_id = ?

        ORDER BY

            paper_conversion_rules.priority_level ASC,

            paper_conversion_rules.waste_percent ASC
        """,
        (recipe["final_size_id"],),
    ).fetchall()

    # ================= PRODUCTION STAGES =================

    production_stages = conn.execute(
        """
        SELECT *

        FROM production_stages

        WHERE recipe_id=?

        ORDER BY id ASC
        """,
        (recipe_id,),
    ).fetchall()

    close_connection(conn)

    return render_template(
        "recipe_details.html",
        recipe=recipe,
        products=products,
        items=items,
        paper_suggestions=paper_suggestions,
        production_stages=production_stages,

        recommendations=paper_analysis,
        paper_analysis=paper_analysis,

        show_paper_analysis=show_paper_analysis,
        message=message,
        message_type=message_type,
    )

# ================= CALCULATE PAPER =================
@recipe_bp.route(
    "/calculate_paper/<int:recipe_id>",
    methods=["POST"],
)
def calculate_paper(recipe_id):

    conn = get_connection()

    try:

        recipe = conn.execute(
            """
            SELECT *
            FROM conversion_recipes
            WHERE id=?
            """,
            (recipe_id,),
        ).fetchone()

        if not recipe:

            flash(
                "❌ أمر التشغيل غير موجود",
                "error",
            )

            return redirect(
                url_for(
                    "recipe_bp.recipes_list"
                )
            )

        # ================= حذف التحليلات السابقة =================

        conn.execute(
            """
            DELETE FROM recipe_paper_analysis
            WHERE recipe_id=?
            """,
            (recipe_id,),
        )

        # ================= المتن =================

        inner_engine = PaperRecommendationEngine(

            final_size_id=
                recipe["final_size_id"],

            total_pages=
                recipe["total_pages"],

            copies_count=
                recipe["copies_count"],

            print_type=
                recipe["print_type"],

            section_type="inner",

            paper_product_id=
                recipe["inner_paper_id"],
        )

        inner_recommendations = (
            inner_engine
            .generate_recommendations()
        )

        all_recommendations = (
            inner_recommendations
        )

        # ================= الغلاف =================

        if recipe["has_cover"] == 1:

            cover_engine = (
                PaperRecommendationEngine(

                    final_size_id=
                        recipe["cover_size_id"],

                    total_pages=4,

                    copies_count=
                        recipe["copies_count"],

                    print_type=
                        recipe["cover_print_type"],

                    section_type="cover",

                    waste_percent=
                        recipe["cover_waste_percent"],

                    paper_product_id=
                        recipe["cover_paper_id"],
                )
            )

            cover_recommendations = (
                cover_engine
                .generate_recommendations()
            )

            all_recommendations += (
                cover_recommendations
            )

        # ================= SAVE =================

        for rec in all_recommendations:

            conn.execute(
                """
                INSERT INTO recipe_paper_analysis
                (

                    recipe_id,

                    section_type,

                    product_id,

                    product_name,

                    gsm,

                    paper_size,

                    available_stock,

                    required_sheets,

                    waste_quantity,

                    final_required_sheets,

                    shortage_quantity,

                    stock_status,

                    direction,

                    signatures_count

                )

                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    recipe_id,
                    rec["section_type"],
                    rec["product_id"],
                    rec["product_name"],
                    rec["gsm"],
                    rec["size"],
                    rec["available_stock"],
                    rec["base_sheets"],
                    rec["waste_quantity"],
                    rec["final_required_sheets"],
                    rec["shortage"],
                    rec["stock_status"],
                    rec["direction"],
                    rec["signatures_count"],
                ),
            )

        conn.commit()

        flash(
            "✅ تم حفظ تحليل الورق",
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
        url_for(
            "recipe_bp.recipe_details",
            recipe_id=recipe_id,
        )
    )

# ================= EDIT RECIPE =================
@recipe_bp.route(
    "/edit_recipe/<int:recipe_id>",
    methods=["GET", "POST"],
)
def edit_recipe(recipe_id):

    conn = get_connection()

    recipe = conn.execute(
        """
        SELECT *
        FROM conversion_recipes
        WHERE id=?
        """,
        (recipe_id,),
    ).fetchone()

    if not recipe:

        close_connection(conn)

        flash(
            "❌ التشغيل غير موجود",
            "error",
        )

        return redirect(
            url_for(
                "recipe_bp.recipes_list"
            )
        )

    customers = conn.execute(
        """
        SELECT id, name
        FROM customers
        ORDER BY name
        """
    ).fetchall()

    products = conn.execute(
        """
        SELECT id, name
        FROM products
        ORDER BY name
        """
    ).fetchall()

    paper_sizes = conn.execute(
        """
        SELECT id, name
        FROM paper_sizes
        ORDER BY name
        """
    ).fetchall()

    if request.method == "POST":

        customer_id = request.form.get(
            "customer_id"
        )

        finished_product = request.form.get(
            "finished_product",
            "",
        ).strip()

        final_size_id = request.form.get(
            "final_size_id"
        )

        output_quantity = float(
            request.form.get(
                "output_quantity"
            ) or 0
        )

        copies_count = int(
            request.form.get(
                "copies_count"
            ) or 0
        )

        total_pages = int(
            request.form.get(
                "total_pages"
            ) or 0
        )

        print_type = request.form.get(
            "print_type",
            "وجهين",
        )

        machine_type = request.form.get(
            "machine_type",
            "",
        ).strip()

        delivery_date = request.form.get(
            "delivery_date",
            "",
        ).strip()

        notes = request.form.get(
            "notes",
            "",
        ).strip()

        status = request.form.get(
            "status",
            "جديد",
        )

        conn.execute(
            """
            UPDATE conversion_recipes

            SET

                customer_id=?,
                finished_product=?,
                final_size_id=?,
                output_quantity=?,
                copies_count=?,
                total_pages=?,
                print_type=?,
                machine_type=?,
                delivery_date=?,
                notes=?,
                status=?

            WHERE id=?
            """,
            (
                customer_id,
                finished_product,
                final_size_id,
                output_quantity,
                copies_count,
                total_pages,
                print_type,
                machine_type,
                delivery_date,
                notes,
                status,
                recipe_id
            ),
        )

        conn.commit()

        close_connection(conn)

        flash(
            "✅ تم تعديل التشغيل",
            "success",
        )

        return redirect(
            url_for(
                "recipe_bp.recipes_list"
            )
        )

    close_connection(conn)

    return render_template(
        "edit_recipe.html",
        recipe=recipe,
        customers=customers,
        products=products,
        paper_sizes=paper_sizes,
    )


# ================= DELETE RECIPE =================
@recipe_bp.route(
    "/delete_recipe/<int:recipe_id>"
)
def delete_recipe(recipe_id):

    conn = get_connection()

    conn.execute(
        """
        DELETE FROM recipe_items
        WHERE recipe_id=?
        """,
        (recipe_id,),
    )

    conn.execute(
        """
        DELETE FROM conversion_recipes
        WHERE id=?
        """,
        (recipe_id,),
    )

    conn.commit()

    close_connection(conn)

    flash(
        "🗑 تم حذف أمر التشغيل",
        "success",
    )

    return redirect(
        url_for(
            "recipe_bp.recipes_list"
        )
    )


# ================= APPROVE PAPER =================

@recipe_bp.route(
    "/approve_paper/<int:recipe_id>",
    methods=["POST"],
)
def approve_paper(recipe_id):

    conn = get_connection()

    try:

        conn.execute("BEGIN")
        analysis_id = int(
            request.form["analysis_id"]
        )

        # =====================================================
        # LOAD RECIPE
        # =====================================================

        recipe = conn.execute(
            """
            SELECT *
            FROM conversion_recipes
            WHERE id=?
            """,
            (recipe_id,)
        ).fetchone()

        if recipe is None:

            flash(
                "❌ أمر التشغيل غير موجود",
                "error"
            )

            conn.rollback()

            return redirect(
                url_for(
                    "recipe_bp.recipes_list"
                )
            )

        # =====================================================
        # LOAD ANALYSIS (SOURCE OF TRUTH)
        # =====================================================

        analysis = conn.execute(
            """
            SELECT *
            FROM recipe_paper_analysis
            WHERE id=?
            LIMIT 1
            """,
            (
                analysis_id,
            ),
        ).fetchone()

        if analysis is None:

            conn.rollback()

            flash(
                "❌ لم يتم حساب الورق بعد",
                "error",
            )

            return redirect(
                url_for(
                    "recipe_bp.recipe_details",
                    recipe_id=recipe_id,
                )
            )

        section_type = analysis["section_type"]
        usage_type = (
            "main_paper"
            if section_type == "inner"
            else "cover_paper"
        )
        # =====================================================
        # PREVENT DUPLICATE APPROVAL
        # =====================================================

        if analysis["approval_status"] == "approved":

            conn.rollback()

            flash(
                "✅ تم اعتماد هذا البند مسبقاً",
                "warning",
            )

            return redirect(
                url_for(
                    "recipe_bp.recipe_details",
                    recipe_id=recipe_id,
                )
            )
        
        # =====================================================
        # PREVENT APPROVING ANOTHER OPTION
        # =====================================================

        existing_approved = conn.execute(
            """
            SELECT id
            FROM recipe_paper_analysis
            WHERE recipe_id=?
            AND section_type=?
            AND approval_status IN ('approved','partial')
            AND id<>?
            LIMIT 1
            """,
            (
                recipe_id,
                analysis["section_type"],
                analysis["id"],
            ),
        ).fetchone()

        if existing_approved:

            conn.rollback()

            return redirect(
                url_for(
                    "recipe_bp.recipe_details",
                    recipe_id=recipe_id,
                    message="❌ تم اختيار خامة أخرى لهذا القسم بالفعل.",
                    message_type="danger",
                )
            )
        # =====================================================
        # SOURCE OF TRUTH
        # =====================================================

        product_id = analysis["product_id"]

        required_qty = float(
            analysis["final_required_sheets"] or 0
        )

        # =====================================================
        # LOAD PRODUCT
        # =====================================================

        product = conn.execute(
            """
            SELECT *
            FROM products
            WHERE id=?
            LIMIT 1
            """,
            (
                product_id,
            ),
        ).fetchone()

        if product is None:

            conn.rollback()

            flash(
                "❌ الخام غير موجود",
                "error",
            )

            return redirect(
                url_for(
                    "recipe_bp.recipe_details",
                    recipe_id=recipe_id,
                )
            )

        # =====================================================
        # REAL STOCK FROM inventory_batches
        # =====================================================

        available_qty = conn.execute(
            """
            SELECT
                COALESCE(
                    SUM(quantity_remaining),
                    0
                )
            FROM inventory_batches
            WHERE product_id=?
              AND quantity_remaining>0
            """,
            (
                product_id,
            ),
        ).fetchone()[0]

        issue_qty = min(
            available_qty,
            required_qty,
        )

        remaining_qty = (
            required_qty
            - issue_qty
        )
        # ===== منع استكمال الاعتماد إذا ما زال يوجد عجز =====

        if (
            analysis["approval_status"] == "partial"
            and remaining_qty > 0
        ):

            conn.rollback()

            return redirect(
                url_for(
                    "recipe_bp.recipe_details",
                    recipe_id=recipe_id,
                    message=f"❌ ما زال بالمخزن عجز قدره {remaining_qty:.0f} فرخ، لا يمكن استكمال الاعتماد.",
                    message_type="danger",
                )
            )

        # =====================================================
        # EXISTING RECIPE ITEM
        # =====================================================

        recipe_item = conn.execute(
            """
            SELECT *
            FROM recipe_items
            WHERE recipe_id=?
              AND product_id=?
            LIMIT 1
            """,
            (
                recipe_id,
                product_id,
            ),
        ).fetchone()

        current_material_cost = (
            recipe["material_cost"] or 0
        )

        # ==========
        # PART 2 يبدأ من هنا
        # ==========


        # =====================================================
        # FIFO (FULL OR PARTIAL)
        # =====================================================

        material_cost = 0

        if issue_qty > 0:

            material_cost = consume_inventory_fifo(
                conn=conn,
                product_id=product_id,
                quantity=issue_qty,
                transaction_type="production",
            )

        conn.execute(
            """
            UPDATE conversion_recipes
            SET material_cost=?
            WHERE id=?
            """,
            (
                current_material_cost + material_cost,
                recipe_id,
            ),
        )

        # =====================================================
        # INSERT / UPDATE RECIPE ITEMS
        # =====================================================

        if recipe_item:

            conn.execute(
                """
                UPDATE recipe_items
                SET

                    required_quantity=?,

                    issued_quantity=?,

                    remaining_quantity=?,

                    usage_type=?

                WHERE id=?
                """,
                (
                    required_qty,
                    issue_qty,
                    remaining_qty,
                    usage_type,
                    recipe_item["id"],
                ),
            )

        else:

            conn.execute(
                """
                INSERT INTO recipe_items
                (

                    recipe_id,

                    product_id,

                    usage_type,

                    required_quantity,

                    issued_quantity,

                    remaining_quantity

                )

                VALUES (?,?,?,?,?,?)
                """,
                (
                    recipe_id,
                    product_id,
                    usage_type,
                    required_qty,
                    issue_qty,
                    remaining_qty,
                ),
            )

        # =====================================================
        # EXISTING PURCHASE REQUEST
        # =====================================================

        purchase_request = conn.execute(
            """
            SELECT *
            FROM production_purchase_requests
            WHERE recipe_id=?
              AND product_id=?
              AND request_status!='مغلق'
            LIMIT 1
            """,
            (
                recipe_id,
                product_id,
            ),
        ).fetchone()

        # =====================================================
        # PARTIAL APPROVAL
        # =====================================================

        if remaining_qty > 0:

            if purchase_request:

                conn.execute(
                    """
                    UPDATE production_purchase_requests
                    SET

                        required_quantity=?,

                        available_quantity=?,

                        shortage_quantity=?

                    WHERE id=?
                    """,
                    (
                        required_qty,
                        available_qty,
                        remaining_qty,
                        purchase_request["id"],
                    ),
                )
            else:

                conn.execute(
                    """
                    INSERT INTO production_purchase_requests
                    (

                        recipe_id,

                        product_id,

                        required_quantity,

                        available_quantity,

                        shortage_quantity,

                        request_status,

                        notes

                    )

                    VALUES (?,?,?,?,?,?,?)
                    """,
                    (
                        recipe_id,
                        product_id,
                        required_qty,
                        available_qty,
                        remaining_qty,
                        "جديد",
                        "عجز تلقائي من أمر تشغيل",
                    ),
                )

        # ==========
        # PART 3 يبدأ من هنا
        # ==========


        # =====================================================
        # UPDATE ANALYSIS STATUS
        # =====================================================

        if remaining_qty > 0:

            conn.execute(
                """
                UPDATE recipe_paper_analysis
                SET

                    approval_status='partial',

                    available_stock=?,

                    shortage_quantity=?

                WHERE id=?
                """,
                (
                    available_qty,
                    remaining_qty,
                    analysis["id"],
                ),
            )

            conn.execute(
                """
                UPDATE conversion_recipes
                SET production_status=?
                WHERE id=?
                """,
                (
                    "بانتظار توريد خامات",
                    recipe_id,
                ),
            )

        else:

            conn.execute(
                """
                UPDATE recipe_paper_analysis
                SET

                    approval_status='approved',

                    available_stock=?,

                    shortage_quantity=0

                WHERE id=?
                """,
                (
                    available_qty,
                    analysis["id"],
                ),
            )

            if purchase_request:

                conn.execute(
                    """
                    UPDATE production_purchase_requests
                    SET

                        available_quantity = required_quantity,

                        shortage_quantity = 0,

                        request_status = 'مغلق'

                    WHERE id = ?
                    """,
                    (
                        purchase_request["id"],
                    ),
                )

        pending_count = conn.execute(
            """
            SELECT COUNT(*)

            FROM recipe_paper_analysis

            WHERE recipe_id=?

            AND approval_status IN ('pending','partial')
            """,
            (
                recipe_id,
            ),
        ).fetchone()[0]

        if pending_count == 0:

            conn.execute(
                """
                UPDATE conversion_recipes

                SET production_status=?

                WHERE id=?
                """,
                (
                    "تم صرف الخامات",
                    recipe_id,
                ),
            )

        # =====================================================
        # CREATE PRODUCTION STAGES (FIRST TIME ONLY)
        # =====================================================

        stages_count = conn.execute(
            """
            SELECT COUNT(*)
            FROM production_stages
            WHERE recipe_id=?
            """,
            (
                recipe_id,
            ),
        ).fetchone()[0]

        if stages_count == 0:

            for stage in (
                "تجهيز",
                "طباعة",
                "تشطيب",
                "تسليم",
            ):

                conn.execute(
                    """
                    INSERT INTO production_stages
                    (

                        recipe_id,

                        stage_name,

                        stage_status

                    )

                    VALUES (?,?,?)
                    """,
                    (
                        recipe_id,
                        stage,
                        "لم تبدأ",
                    ),
                )

        # =====================================================
        # SAVE APPROVED MATERIAL
        # =====================================================

        approved_material = (
            f"{product['name']} "
            f"{product['gsm']} جم "
            f"{product['size']}"
        )

        if section_type == "inner":

            conn.execute(
                """
                UPDATE conversion_recipes
                SET approved_parent_size=?
                WHERE id=?
                """,
                (
                    approved_material,
                    recipe_id,
                ),
            )

        # =====================================================
        # COMMIT
        # =====================================================

        conn.commit()

        if remaining_qty > 0:

            return redirect(
                url_for(
                    "recipe_bp.recipe_details",
                    recipe_id=recipe_id,
                    message=f"⚠️ تم صرف {issue_qty:.0f} فرخ وإنشاء طلب شراء لكمية {remaining_qty:.0f} فرخ.",
                    message_type="warning",
                )
            )

        return redirect(
            url_for(
                "recipe_bp.recipe_details",
                recipe_id=recipe_id,
                message="✅ تم اعتماد الخام وصرفه بالكامل.",
                message_type="success",
            )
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
        url_for(
            "recipe_bp.recipe_details",
            recipe_id=recipe_id,
        )
    )

# ================= START PRODUCTION =================

@recipe_bp.route(
    "/start_production/<int:recipe_id>",
    methods=["POST"],
)
def start_production(recipe_id):

    conn = get_connection()

    try:

        conn.execute(
            """
            UPDATE conversion_recipes

            SET production_status=?

            WHERE id=?
            """,
            (
                "تحت الإنتاج",
                recipe_id,
            ),
        )

        conn.commit()

        flash(
            "✅ تم تحويل أمر التشغيل إلى (تحت الإنتاج)",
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
        url_for(
            "recipe_bp.recipe_details",
            recipe_id=recipe_id,
        )
    )

# ================= COMPLETE PRODUCTION =================
@recipe_bp.route(
    "/complete_production/<int:recipe_id>",
    methods=["POST"],
)
def complete_production(recipe_id):

    conn = get_connection()

    try:

        # ================= LOAD RECIPE =================

        recipe = conn.execute(
            """
            SELECT *
            FROM conversion_recipes
            WHERE id=?
            """,
            (recipe_id,),
        ).fetchone()
        partial_count = conn.execute(
            """
            SELECT COUNT(*)

            FROM recipe_paper_analysis

            WHERE recipe_id=?

            AND approval_status!='approved'
            """,
            (
                recipe_id,
            ),
        ).fetchone()[0]

        if partial_count > 0:

            flash(
                "❌ لا يمكن إنهاء الإنتاج قبل استكمال اعتماد جميع الخامات.",
                "error",
            )

            return redirect(
                url_for(
                    "recipe_bp.recipe_details",
                    recipe_id=recipe_id,
                )
            )

        if not recipe:

            flash(
                "❌ أمر التشغيل غير موجود",
                "error",
            )

            return redirect(
                url_for(
                    "recipe_bp.recipes_list"
                )
            )

        # ================= FIND FINISHED PRODUCT =================

        finished_product = conn.execute(
            """
            SELECT *
            FROM products
            WHERE
                name=?
                AND product_type='finished'
            LIMIT 1
            """,
            (
                recipe["finished_product"],
            ),
        ).fetchone()

        if not finished_product:

            flash(
                "❌ المنتج النهائي غير موجود بالمخزون",
                "error",
            )

            return redirect(
                url_for(
                    "recipe_bp.recipe_details",
                    recipe_id=recipe_id,
                )
            )

        produced_qty = (
            recipe["output_quantity"] or 0
        )

        material_cost = (
            recipe["material_cost"] or 0
        )

        unit_cost = 0

        if produced_qty > 0:

            unit_cost = (
                material_cost
                / produced_qty
            )

        new_qty = (
            finished_product["quantity"]
            + produced_qty
        )

        # ================= UPDATE FG STOCK =================

        conn.execute(
            """
            UPDATE products

            SET quantity=?

            WHERE id=?
            """,
            (
                new_qty,
                finished_product["id"],
            ),
        )

        # ================= FG BATCH =================

        conn.execute(
            """
            INSERT INTO inventory_batches
            (
                product_id,
                quantity_received,
                quantity_remaining,
                unit_cost,
                total_cost,
                batch_date
            )

            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                finished_product["id"],
                produced_qty,
                produced_qty,
                round(unit_cost, 4),
                round(material_cost, 4),
                now(),
            ),
        )

        # ================= FG MOVEMENT =================

        create_stock_movement(
            conn=conn,
            product_id=finished_product["id"],
            movement_type="finished_production",
            quantity=produced_qty,
            balance=new_qty,
        )


        # ================= UPDATE RECIPE =================

        conn.execute(
            """
            UPDATE conversion_recipes

            SET
                production_status='جاهز للتسليم'

            WHERE id=?
            """,
            (recipe_id,),
        )

        conn.commit()

        flash(
            "✅ تم استلام المنتج النهائي بنجاح",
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
        url_for(
            "recipe_bp.recipe_details",
            recipe_id=recipe_id,
        )
    )
# ================= DELIVER PRODUCTION =================

@recipe_bp.route(
    "/deliver_production/<int:recipe_id>",
    methods=["POST"],
)
def deliver_production(recipe_id):

    conn = get_connection()

    try:

        conn.execute(
            """
            UPDATE conversion_recipes

            SET
                production_status=?,
                status=?

            WHERE id=?
            """,
            (
                "تم التسليم",
                "تم التسليم",
                recipe_id,
            ),
        )

        conn.commit()

        flash(
            "✅ تم تسليم أمر التشغيل للعميل",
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
        url_for(
            "recipe_bp.recipe_details",
            recipe_id=recipe_id,
        )
    )