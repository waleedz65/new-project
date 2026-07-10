from flask import (
    Blueprint,
    render_template,
)

help_bp = Blueprint(
    "help_bp",
    __name__,
)


# ================= HELP CENTER =================

@help_bp.route("/help")
def help_center():

    return render_template(
        "help.html"
    )