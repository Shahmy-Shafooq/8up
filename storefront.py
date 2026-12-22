"""Seller storefront: business profile, opening hours, delivery zones, contact links."""
import re
from datetime import datetime
from functools import wraps

from flask import (Blueprint, abort, redirect, render_template, request,
                   session, url_for)

from db import get_db

store_bp = Blueprint("store", __name__)

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
MAX_ZONES = 10


# ------------------------------------------------------------------ access
def seller_required(view):
    """Only logged-in sellers may use the page; everyone else goes to the login page."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("role") != "seller":
            return redirect(url_for("index"))
        return view(*args, **kwargs)
    return wrapped


# ----------------------------------------------------------- contact links
# We store only a cleaned number/handle and BUILD the link ourselves, so a seller
# can never save a 'javascript:' or other dangerous link.
def clean_handle(value):
    value = (value or "").strip().lstrip("@")
    return re.sub(r"[^A-Za-z0-9._-]", "", value)[:50]


def clean_phone(value):
    return re.sub(r"[^0-9+\- ]", "", (value or "").strip())[:20]


def _digits(value):
    return re.sub(r"\D", "", value or "")


def _wa_number(value):
    digits = _digits(value)
    if digits.startswith("0"):          # 012-345 6789 -> 60123456789 (Malaysia)
        digits = "60" + digits[1:]
    return digits


def contact_links(store):
    links = []
    if store["phone"]:
        links.append(("Call", "tel:+" + _wa_number(store["phone"]).lstrip("+"), store["phone"]))
    if store["whatsapp"] and _wa_number(store["whatsapp"]):
        links.append(("WhatsApp", "https://wa.me/" + _wa_number(store["whatsapp"]), store["whatsapp"]))
    if store["instagram"]:
        links.append(("Instagram", "https://instagram.com/" + store["instagram"], "@" + store["instagram"]))
    if store["facebook"]:
        links.append(("Facebook", "https://facebook.com/" + store["facebook"], store["facebook"]))
    if store["tiktok"]:
        links.append(("TikTok", "https://tiktok.com/@" + store["tiktok"], "@" + store["tiktok"]))
    return links


# ------------------------------------------------------------------- hours
def get_hours(conn, seller_id):
    """Return (list of 7 day dicts, whether the seller has saved hours yet)."""
    saved = {r["day"]: r for r in conn.execute(
        "SELECT * FROM store_hours WHERE seller_id = ?", (seller_id,))}
    hours = []
    for day in range(7):
        r = saved.get(day)
        if r:
            hours.append({"day": day, "name": DAY_NAMES[day], "is_closed": bool(r["is_closed"]),
                          "opens": r["opens"], "closes": r["closes"]})
        else:   # sensible defaults for the edit form: Mon-Sat 9-6, Sunday closed
            hours.append({"day": day, "name": DAY_NAMES[day], "is_closed": day == 6,
                          "opens": "09:00", "closes": "18:00"})
    return hours, bool(saved)


def _window_open(h, t):
    """Is time t ('HH:MM') inside today's opening window? Handles past-midnight shops."""
    if h["is_closed"] or not h["opens"] or not h["closes"]:
        return False
    if h["opens"] < h["closes"]:
        return h["opens"] <= t < h["closes"]
    return t >= h["opens"]                    # e.g. 20:00 -> 02:00


def _spill_open(h, t):
    """Yesterday's past-midnight window still running this morning?"""
    if h["is_closed"] or not h["opens"] or not h["closes"]:
        return False
    return h["closes"] <= h["opens"] and t < h["closes"]


def is_open_now(hours, now):
    t = now.strftime("%H:%M")
    return _window_open(hours[now.weekday()], t) or _spill_open(hours[(now.weekday() - 1) % 7], t)


@store_bp.app_template_filter("t12")
def t12(value):
    """'18:30' -> '6:30 PM'"""
    try:
        return datetime.strptime(value, "%H:%M").strftime("%I:%M %p").lstrip("0")
    except (TypeError, ValueError):
        return value or ""


# --------------------------------------------------------------- data access
def get_storefront(conn, seller_id):
    return conn.execute("SELECT * FROM storefronts WHERE seller_id = ?", (seller_id,)).fetchone()


def get_zones(conn, seller_id):
    return conn.execute(
        "SELECT * FROM delivery_zones WHERE seller_id = ? ORDER BY id", (seller_id,)).fetchall()


def build_store_page(seller_id, owner):
    """Render a storefront. owner=True shows the manage buttons (seller's own view)."""
    conn = get_db()
    store = get_storefront(conn, seller_id)
    if store is None:
        conn.close()
        abort(404)
    hours, hours_set = get_hours(conn, seller_id)
    zones = get_zones(conn, seller_id)
    products = conn.execute(
        "SELECT * FROM products WHERE seller_id = ? ORDER BY in_stock DESC, id DESC",
        (seller_id,)).fetchall()
    conn.close()

    now = datetime.now()
    return render_template(
        "store.html", store=store, hours=hours, hours_set=hours_set,
        open_now=is_open_now(hours, now) if hours_set else None, today=now.weekday(),
        zones=zones, contacts=contact_links(store), products=products, owner=owner)


# ------------------------------------------------------------------- routes
@store_bp.route("/store/<int:seller_id>")
def public_store(seller_id):
    """What customers see."""
    owner = session.get("role") == "seller" and session.get("user_id") == seller_id
    return build_store_page(seller_id, owner)


def _money(value):
    try:
        return max(0.0, round(float(value), 2))
    except (TypeError, ValueError):
        return 0.0


@store_bp.route("/store/edit", methods=["GET", "POST"])
@seller_required
def edit_store():
    seller_id = session["user_id"]
    conn = get_db()
    error = None

    if request.method == "POST":
        f = request.form
        name = f.get("business_name", "").strip()[:80]
        if not name:
            error = "Please enter your business name."
        else:
            conn.execute(
                """INSERT INTO storefronts
                       (seller_id, business_name, category, description, address,
                        phone, whatsapp, instagram, facebook, tiktok)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(seller_id) DO UPDATE SET
                       business_name = excluded.business_name,
                       category      = excluded.category,
                       description   = excluded.description,
                       address       = excluded.address,
                       phone         = excluded.phone,
                       whatsapp      = excluded.whatsapp,
                       instagram     = excluded.instagram,
                       facebook      = excluded.facebook,
                       tiktok        = excluded.tiktok,
                       updated_at    = CURRENT_TIMESTAMP""",
                (seller_id, name, f.get("category", "").strip()[:40],
                 f.get("description", "").strip()[:1000], f.get("address", "").strip()[:200],
                 clean_phone(f.get("phone")), clean_phone(f.get("whatsapp")),
                 clean_handle(f.get("instagram")), clean_handle(f.get("facebook")),
                 clean_handle(f.get("tiktok"))),
            )

            # opening hours: a day with no valid open+close time is saved as closed
            for day in range(7):
                opens, closes = f.get(f"open_{day}", ""), f.get(f"close_{day}", "")
                closed = f.get(f"closed_{day}") == "1" or not (
                    TIME_RE.match(opens) and TIME_RE.match(closes))
                conn.execute(
                    "INSERT OR REPLACE INTO store_hours (seller_id, day, is_closed, opens, closes) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (seller_id, day, int(closed), None if closed else opens, None if closed else closes),
                )

            # delivery zones: replace the whole list with what was submitted
            conn.execute("DELETE FROM delivery_zones WHERE seller_id = ?", (seller_id,))
            names = f.getlist("zone_name")
            fees = f.getlist("zone_fee")
            mins = f.getlist("zone_min")
            added = 0
            for i, zname in enumerate(names):
                zname = zname.strip()[:60]
                if not zname or added >= MAX_ZONES:
                    continue
                conn.execute(
                    "INSERT INTO delivery_zones (seller_id, name, fee, min_order) VALUES (?, ?, ?, ?)",
                    (seller_id, zname,
                     _money(fees[i] if i < len(fees) else 0),
                     _money(mins[i] if i < len(mins) else 0)),
                )
                added += 1

            conn.commit()
            conn.close()
            return redirect(url_for("products.list_products"))

    store = get_storefront(conn, seller_id)
    hours, _ = get_hours(conn, seller_id)
    zones = [{"name": z["name"], "fee": f"{z['fee']:g}", "min_order": f"{z['min_order']:g}"}
             for z in get_zones(conn, seller_id)]
    conn.close()
    zones += [{"name": "", "fee": "", "min_order": ""}] * 2     # two empty rows to fill in
    return render_template("store_edit.html", store=store, hours=hours, zones=zones,
                           first_time=store is None, error=error)
