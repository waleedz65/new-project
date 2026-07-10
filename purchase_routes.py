from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    flash,
    url_for,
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

from services.production_purchase_service import (
    create_purchase_order,
    send_order_to_supplier,
    receive_order_and_create_invoice,
    get_production_purchase_requests,
    get_purchase_orders,
)

from constants.purchase_status import (
    REQUEST_NEW,
    REQUEST_SENT_TO_PURCHASING,
    REQUEST_ORDERED,
    REQUEST_DELIVERED,
    ORDER_DRAFT,
    ORDER_SENT,
    ORDER_PARTIAL,
    ORDER_DELIVERED,
)

from db import (
    get_connection,
    close_connection,
)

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

        WHERE ppr.request_status NOT LIKE '%مغلق%'
            AND ppr.request_status NOT LIKE '%توريد%'

        ORDER BY ppr.id DESC
        """
    ).fetchall()

    close_connection(conn)

    return render_template(
        "production_purchase_requests.html",
        requests=requests,
    )


# ================= CREATE PURCHASE ORDER FROM REQUEST =================
@purchase_bp.route("/create_order/<int:request_id>", methods=["GET", "POST"])
def create_order(request_id):
    """
    إنشاء أمر توريد من طلب شراء إنتاج
    """
    
    conn = get_connection()
    
    # جلب بيانات الطلب مع تفاصيل المنتج الكاملة
    request_data = conn.execute("""
        SELECT 
            ppr.*,
            p.name as product_name,
            p.product_type,
            p.gsm,
            p.width,
            p.height,
            p.size,
            p.specification,
            p.brand,
            p.unit_id,
            u.name as unit_name,
            cr.id as recipe_number,
            c.name as customer_name,
            cr.finished_product,
            cr.machine_type
        FROM production_purchase_requests ppr
        JOIN products p ON ppr.product_id = p.id
        LEFT JOIN units u ON p.unit_id = u.id
        JOIN conversion_recipes cr ON ppr.recipe_id = cr.id
        LEFT JOIN customers c ON cr.customer_id = c.id
        WHERE ppr.id = ?
    """, (request_id,)).fetchone()
    
    if not request_data:
        close_connection(conn)
        flash("❌ طلب الشراء غير موجود", "error")
        return redirect("/production_purchase_requests")
    
    # جلب الموردين
    suppliers = conn.execute("""
        SELECT * FROM suppliers ORDER BY name
    """).fetchall()
    
    if request.method == "POST":
        try:
            supplier_id = int(request.form.get("supplier_id"))
            unit_price = float(request.form.get("unit_price") or 0)
            expected_date = request.form.get("expected_date")
            notes = request.form.get("notes", "").strip()
            
            if not supplier_id:
                flash("❌ اختر المورد", "error")
                return redirect(f"/create_order/{request_id}")
            
            if unit_price <= 0:
                flash("❌ سعر الوحدة يجب أن يكون أكبر من صفر", "error")
                return redirect(f"/create_order/{request_id}")
            
            # إنشاء أمر التوريد
            order_id = create_purchase_order(
                conn=conn,
                request_id=request_id,
                supplier_id=supplier_id,
                unit_price=unit_price,
                expected_date=expected_date,
                notes=notes
            )
            
            conn.commit()
            
            flash(f"✅ تم إنشاء أمر توريد #{order_id} بنجاح", "success")
            return redirect("/purchase_orders")
            
        except Exception as e:
            conn.rollback()
            flash(f"❌ {str(e)}", "error")
            return redirect(f"/create_order/{request_id}")
    
    close_connection(conn)
    
    return render_template(
        "create_order.html",
        request=request_data,
        suppliers=suppliers,
        today=today()
    )


# ================= PURCHASE ORDERS LIST =================
@purchase_bp.route("/purchase_orders")
def purchase_orders():
    """
    قائمة أوامر التوريد
    """
    
    conn = get_connection()
    
    status_filter = request.args.get("status", "")
    
    query = """
        SELECT 
            po.*,
            p.name as product_name,
            s.name as supplier_name,
            ppr.recipe_id,
            ppr.shortage_quantity as original_shortage,
            c.name as customer_name
        FROM purchase_orders po
        JOIN products p ON po.product_id = p.id
        JOIN suppliers s ON po.supplier_id = s.id
        JOIN production_purchase_requests ppr ON po.request_id = ppr.id
        JOIN conversion_recipes cr ON ppr.recipe_id = cr.id
        LEFT JOIN customers c ON cr.customer_id = c.id
        WHERE 1=1
    """
    
    params = []
    
    if status_filter:
        query += " AND po.status = ?"
        params.append(status_filter)
    
    query += " ORDER BY po.created_at DESC"
    
    orders = conn.execute(query, params).fetchall()
    
    # جلب الحالات للفلترة
    statuses = conn.execute("""
        SELECT DISTINCT status FROM purchase_orders ORDER BY status
    """).fetchall()
    
    close_connection(conn)
    
    return render_template(
        "purchase_orders.html",
        orders=orders,
        statuses=statuses,
        current_status=status_filter
    )


# ================= SEND ORDER TO SUPPLIER =================
@purchase_bp.route("/send_order/<int:order_id>", methods=["POST"])
def send_order(order_id):
    """
    إرسال أمر التوريد للمورد
    """
    
    conn = get_connection()
    
    try:
        send_order_to_supplier(conn, order_id)
        conn.commit()
        flash("✅ تم إرسال أمر التوريد للمورد", "success")
        
    except Exception as e:
        conn.rollback()
        flash(f"❌ {str(e)}", "error")
        
    finally:
        close_connection(conn)
    
    return redirect("/purchase_orders")


# ================= RECEIVE ORDER =================
@purchase_bp.route("/receive_order/<int:order_id>", methods=["GET", "POST"])
def receive_order(order_id):
    """
    استلام البضاعة وتحويل أمر التوريد إلى فاتورة شراء
    """
    
    conn = get_connection()
    
    # جلب أمر التوريد
    order = conn.execute("""
        SELECT 
            po.*,
            p.name as product_name,
            s.name as supplier_name,
            ppr.recipe_id,
            ppr.shortage_quantity as remaining_shortage
        FROM purchase_orders po
        JOIN products p ON po.product_id = p.id
        JOIN suppliers s ON po.supplier_id = s.id
        JOIN production_purchase_requests ppr ON po.request_id = ppr.id
        WHERE po.id = ?
    """, (order_id,)).fetchone()
    
    if not order:
        close_connection(conn)
        flash("❌ أمر التوريد غير موجود", "error")
        return redirect("/purchase_orders")
    
    if request.method == "POST":
        try:
            received_quantity = float(request.form.get("received_quantity") or 0)
            actual_price = request.form.get("actual_price")
            
            if received_quantity <= 0:
                flash("❌ الكمية المستلمة يجب أن تكون أكبر من صفر", "error")
                return redirect(f"/receive_order/{order_id}")
            
            # تحويل السعر الفعلي
            final_price = None
            if actual_price and float(actual_price) > 0:
                final_price = float(actual_price)
            
            # استلام وإنشاء فاتورة
            invoice_id = receive_order_and_create_invoice(
                conn=conn,
                order_id=order_id,
                received_quantity=received_quantity,
                actual_price=final_price
            )
            
            conn.commit()
            
            flash(f"✅ تم استلام البضاعة وإنشاء فاتورة شراء #{invoice_id}", "success")
            return redirect("/purchase_orders")
            
        except Exception as e:
            conn.rollback()
            flash(f"❌ {str(e)}", "error")
            return redirect(f"/receive_order/{order_id}")
    
    close_connection(conn)
    
    return render_template(
        "receive_order.html",
        order=order,
        today=today()
    )


# ================= MARK REQUEST ORDERED (OLD - DEPRECATED) =================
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
                REQUEST_ORDERED,
                request_id,
            ),
        )

        conn.commit()

        flash(
            "✅ تم تحويل الطلب إلى (تم الطلب)",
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


# ================= SUPPLIER QUOTES =================
@purchase_bp.route("/supplier_quotes/<int:request_id>")
def supplier_quotes(request_id):
    """
    عرض عروض أسعار الموردين لطلب شراء إنتاج
    """
    
    conn = get_connection()
    
    # جلب بيانات الطلب مع تفاصيل المنتج الكاملة
    request_data = conn.execute("""
        SELECT 
            ppr.*,
            p.name as product_name,
            p.product_type,
            p.gsm,
            p.width,
            p.height,
            p.size,
            p.specification,
            p.brand,
            p.unit_id,
            u.name as unit_name,
            cr.id as recipe_number,
            c.name as customer_name,
            cr.finished_product
        FROM production_purchase_requests ppr
        JOIN products p ON ppr.product_id = p.id
        LEFT JOIN units u ON p.unit_id = u.id
        JOIN conversion_recipes cr ON ppr.recipe_id = cr.id
        LEFT JOIN customers c ON cr.customer_id = c.id
        WHERE ppr.id = ?
    """, (request_id,)).fetchone()
    
    if not request_data:
        close_connection(conn)
        flash("❌ طلب الشراء غير موجود", "error")
        return redirect("/production_purchase_requests")
    
    # جلب عروض الأسعار المسجلة مع بيانات الموردين الكاملة
    quotes = conn.execute("""
        SELECT 
            sq.*,
            s.name as supplier_name,
            s.phone as supplier_phone,
            s.whatsapp as supplier_whatsapp,
            s.email as supplier_email,
            s.address as supplier_address
        FROM supplier_quotes sq
        JOIN suppliers s ON sq.supplier_id = s.id
        WHERE sq.request_id = ?
        ORDER BY sq.unit_price ASC
    """, (request_id,)).fetchall()
    
    # جلب العرض المختار
    selected_quote = conn.execute("""
        SELECT 
            sq.*,
            s.name as supplier_name
        FROM supplier_quotes sq
        JOIN suppliers s ON sq.supplier_id = s.id
        WHERE sq.request_id = ? AND sq.is_selected = 1
    """, (request_id,)).fetchone()
    
    # جلب الموردين
    suppliers = conn.execute("""
        SELECT * FROM suppliers ORDER BY name
    """).fetchall()
    
    close_connection(conn)
    
    return render_template(
        "supplier_quotes.html",
        request=request_data,
        quotes=quotes,
        selected_quote=selected_quote,
        suppliers=suppliers,
        today=today()
    )


# ================= ADD SUPPLIER QUOTE =================
@purchase_bp.route("/add_quote/<int:request_id>", methods=["POST"])
def add_quote(request_id):
    """
    إضافة مورد جديد لطلب عرض أسعار
    """
    
    conn = get_connection()
    
    try:
        supplier_id = int(request.form.get("supplier_id"))
        quote_date = request.form.get("quote_date")
        notes = request.form.get("notes", "").strip()
        
        # جلب الكمية المطلوبة
        request_data = conn.execute("""
            SELECT shortage_quantity FROM production_purchase_requests WHERE id = ?
        """, (request_id,)).fetchone()
        
        if not request_data:
            flash("❌ طلب الشراء غير موجود", "error")
            return redirect(f"/supplier_quotes/{request_id}")
        
        # سعر الوحدة = 0 لأنه لم يُحدد بعد (طلب عرض سعر)
        unit_price = 0
        total_price = 0
        
        conn.execute("""
            INSERT INTO supplier_quotes
            (request_id, supplier_id, unit_price, total_price, quote_date, notes)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (request_id, supplier_id, unit_price, total_price, quote_date, notes))
        
        conn.commit()
        
        flash("✅ تم إضافة المورد للطلب بنجاح", "success")
        
    except Exception as e:
        conn.rollback()
        flash(f"❌ {str(e)}", "error")
        
    finally:
        close_connection(conn)
    
    return redirect(f"/supplier_quotes/{request_id}")


# ================= SELECT QUOTE =================
@purchase_bp.route("/select_quote/<int:quote_id>", methods=["POST"])
def select_quote(quote_id):
    """
    اختيار عرض سعر كأفضل عرض
    """
    
    conn = get_connection()
    
    try:
        # جلب الطلب المرتبط بالعرض
        quote = conn.execute("""
            SELECT request_id FROM supplier_quotes WHERE id = ?
        """, (quote_id,)).fetchone()
        
        if not quote:
            flash("❌ عرض السعر غير موجود", "error")
            return redirect("/production_purchase_requests")
        
        request_id = quote["request_id"]
        
        # إلغاء جميع الاختيارات السابقة
        conn.execute("""
            UPDATE supplier_quotes SET is_selected = 0 WHERE request_id = ?
        """, (request_id,))
        
        # اختيار العرض الجديد
        conn.execute("""
            UPDATE supplier_quotes SET is_selected = 1 WHERE id = ?
        """, (quote_id,))
        
        conn.commit()
        
        flash("✅ تم اختيار عرض السعر", "success")
        
    except Exception as e:
        conn.rollback()
        flash(f"❌ {str(e)}", "error")
        
    finally:
        close_connection(conn)
    
    return redirect(f"/supplier_quotes/{request_id}")


# ================= SEND QUOTE REQUEST TO SUPPLIERS =================
@purchase_bp.route("/send_quote_request/<int:request_id>", methods=["POST"])
def send_quote_request(request_id):
    """
    إرسال طلب عرض السعر للموردين المضافين
    """
    
    conn = get_connection()
    
    try:
        # جلب الموردين المضافين للطلب
        quotes = conn.execute("""
            SELECT sq.*, s.name as supplier_name, s.phone, s.address
            FROM supplier_quotes sq
            JOIN suppliers s ON sq.supplier_id = s.id
            WHERE sq.request_id = ?
        """, (request_id,)).fetchall()
        
        print(f"DEBUG: Request {request_id} has {len(quotes)} quotes")  # <-- Debug
        
        if not quotes:
            flash("❌ لا يوجد موردين مضافين للطلب رقم " + str(request_id), "error")
            return redirect(f"/supplier_quotes/{request_id}")
        
        # تحديث حالة الطلب
        conn.execute("""
            UPDATE production_purchase_requests
            SET request_status = 'تم إرسال طلب عرض السعر للموردين'
            WHERE id = ?
        """, (request_id,))
        
        conn.commit()
        
        flash(f"✅ تم إرسال طلب عرض السعر لـ {len(quotes)} مورد بنجاح", "success")
        print(f"DEBUG: Success! Updated request {request_id}")  # <-- Debug
        
    except Exception as e:
        conn.rollback()
        flash(f"❌ خطأ: {str(e)}", "error")
        print(f"DEBUG: Error: {str(e)}")  # <-- Debug
        
    finally:
        close_connection(conn)
    
    return redirect(f"/supplier_quotes/{request_id}")

# ================= CREATE ORDER FROM QUOTE =================
@purchase_bp.route("/create_order_from_quote/<int:request_id>")
def create_order_from_quote(request_id):
    """
    إنشاء أمر توريد من عرض السعر المختار
    """
    
    conn = get_connection()
    
    # جلب العرض المختار
    selected_quote = conn.execute("""
        SELECT 
            sq.*,
            s.name as supplier_name,
            p.name as product_name,
            p.unit_id,
            u.name as unit_name,
            ppr.shortage_quantity,
            ppr.recipe_id
        FROM supplier_quotes sq
        JOIN suppliers s ON sq.supplier_id = s.id
        JOIN production_purchase_requests ppr ON sq.request_id = ppr.id
        JOIN products p ON ppr.product_id = p.id
        LEFT JOIN units u ON p.unit_id = u.id
        WHERE sq.request_id = ? AND sq.is_selected = 1
    """, (request_id,)).fetchone()
    
    if not selected_quote:
        close_connection(conn)
        flash("❌ لم يتم اختيار عرض سعر", "error")
        return redirect(f"/supplier_quotes/{request_id}")
    
    # إنشاء أمر التوريد مباشرة
    try:
        order_id = create_purchase_order(
            conn=conn,
            request_id=request_id,
            supplier_id=selected_quote["supplier_id"],
            unit_price=selected_quote["unit_price"],
            notes=f"تم الاختيار من عروض الأسعار #{selected_quote['id']}"
        )
        
        conn.commit()
        
        flash(f"✅ تم إنشاء أمر توريد #{order_id} بنجاح", "success")
        return redirect("/purchase_orders")
        
    except Exception as e:
        conn.rollback()
        flash(f"❌ {str(e)}", "error")
        return redirect(f"/supplier_quotes/{request_id}")
        
    finally:
        close_connection(conn)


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