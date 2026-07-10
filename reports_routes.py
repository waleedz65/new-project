from flask import (
    Blueprint,
    render_template,
)

reports_bp = Blueprint(
    "reports_bp",
    __name__,
)


# ================= REPORTS HOME =================

@reports_bp.route("/reports")
def reports_home():

    return render_template(
        "reports_home.html"
    )