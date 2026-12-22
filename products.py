import os
import uuid

from flask import (Blueprint, render_template, request, redirect,
                   url_for, abort, current_app, session)

from db import get_db
from storefront import build_store_page, get_storefront, seller_required

products_bp = Blueprint("products", __name__)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
IMAGE_ERROR = "Please upload a PNG, JPG, WEBP or GIF image."


def save_image(file):
    """Save an uploaded image with a random name. Returns the filename, or None if invalid."""
    if "." not in file.filename:
        return None
    ext = file.filename.rsplit(".", 1)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return None
    filename = f"{uuid.uuid4().hex}.{ext}"
    upload_dir = os.path.join(current_app.static_folder, "uploads")
    os.makedirs(upload_dir, exist_ok=True)
    file.save(os.path.join(upload_dir, filename))
    return filename


def delete_image(filename):
    if not filename:
        return
    path = os.path.join(current_app.static_folder, "uploads", filename)
    if os.path.exists(path):
        os.remove(path)


def get_product_or_404(conn, product_id):
    product = conn.execute(
        "SELECT * FROM products WHERE id = ?", (product_id,)
    ).fetchone()
    if product is None:
        abort(404)
    if product["seller_id"] != session["user_id"]:
        abort(403)
    return product


# The seller's own storefront (this used to be the plain products list).
@products_bp.route("/store")
@seller_required
def list_products():
    conn = get_db()
    has_store = get_storefront(conn, session["user_id"]) is not None
    conn.close()
    if not has_store:                       # first visit: set up the storefront
        return redirect(url_for("store.edit_store"))
    return build_store_page(session["user_id"], owner=True)


@products_bp.route("/products/new", methods=["GET", "POST"])
@seller_required
def create_product():
    error = None
    if request.method == "POST":
        image = None
        file = request.files.get("image")
        if file and file.filename:
            image = save_image(file)
            if image is None:
                error = IMAGE_ERROR

        if error is None:
            conn = get_db()
            conn.execute(
                "INSERT INTO products (seller_id, title, description, price, category, image) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    session["user_id"],
                    request.form["title"].strip(),
                    request.form["description"].strip(),
                    request.form["price"],
                    request.form["category"].strip(),
                    image,
                ),
            )
            conn.commit()
            conn.close()
            return redirect(url_for("products.list_products"))
    return render_template("product_form.html", product=None, error=error)


@products_bp.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
@seller_required
def edit_product(product_id):
    conn = get_db()
    product = get_product_or_404(conn, product_id)
    error = None

    if request.method == "POST":
        image = product["image"]
        remove = request.form.get("remove_image") == "1"
        file = request.files.get("image")

        if file and file.filename:
            # A new upload replaces the old picture (and wins over the checkbox)
            new_image = save_image(file)
            if new_image is None:
                error = IMAGE_ERROR
            else:
                delete_image(product["image"])
                image = new_image
        elif remove:
            # No new file, but the seller ticked "Remove picture"
            delete_image(product["image"])
            image = None

        if error is None:
            conn.execute(
                "UPDATE products SET title = ?, description = ?, price = ?, "
                "category = ?, image = ? WHERE id = ?",
                (
                    request.form["title"].strip(),
                    request.form["description"].strip(),
                    request.form["price"],
                    request.form["category"].strip(),
                    image,
                    product_id,
                ),
            )
            conn.commit()
            conn.close()
            return redirect(url_for("products.list_products"))

    conn.close()
    return render_template("product_form.html", product=product, error=error)


@products_bp.route("/products/<int:product_id>/delete", methods=["POST"])
@seller_required
def delete_product(product_id):
    conn = get_db()
    product = get_product_or_404(conn, product_id)
    conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
    conn.commit()
    conn.close()
    delete_image(product["image"])
    return redirect(url_for("products.list_products"))


@products_bp.route("/products/<int:product_id>/toggle-stock", methods=["POST"])
@seller_required
def toggle_stock(product_id):
    conn = get_db()
    get_product_or_404(conn, product_id)
    conn.execute("UPDATE products SET in_stock = 1 - in_stock WHERE id = ?", (product_id,))
    conn.commit()
    conn.close()
    return redirect(url_for("products.list_products"))
