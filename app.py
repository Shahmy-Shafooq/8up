from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from products import products_bp
from db import get_db, init_db


app = Flask(__name__)
app.secret_key = 'change-this-to-any-long-random-text'
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB max upload
app.register_blueprint(products_bp)
from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from products import products_bp
from storefront import store_bp                 # <- NEW (1): import

app = Flask(__name__)
app.secret_key = 'change-this-to-any-long-random-text'
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB max upload
app.register_blueprint(products_bp)
app.register_blueprint(store_bp)                # <- NEW (2): register
# Initialize SQLite Database
def init_db():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL
        )
    ''')
    
    # Pre-create a default admin account if it doesn't exist yet
    cursor.execute("SELECT * FROM users WHERE role = 'admin'")
    if not cursor.fetchone():
        cursor.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", 
                       ('admin', 'admin123', 'admin'))
    
    conn.commit()
    conn.close()

# Home Page (Login Page)
def redirect_by_role(role):
    if role == 'admin':
        return redirect(url_for('admin_dashboard'))
    if role == 'seller':
        return redirect(url_for('products.list_products'))
    return redirect(url_for('home'))
@app.route('/')
def index():
    return render_template('index.html')

# Handle Registration (GET to view page, POST to submit form)
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'GET':
        return render_template('register.html')

    username = request.form['username']
    password = request.form['password']
    role = request.form['role']
    if role not in ('user', 'seller'):   # nobody can sign up as admin
        role = 'user'

    try:
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        cursor.execute('INSERT INTO users (username, password, role) VALUES (?, ?, ?)',
                       (username, password, role))
        new_id = cursor.lastrowid
        conn.commit()
        conn.close()
    except sqlite3.IntegrityError:
        return "Username already exists! <a href='/register'>Try again</a>"

    session['user_id'] = new_id
    session['username'] = username
    session['role'] = role
    return redirect_by_role(role)

# Handle Login & Route to Admin Dashboard if Admin
@app.route('/login', methods=['POST'])
def login():
    username = request.form['username']
    password = request.form['password']

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('SELECT id, username, role FROM users WHERE username = ? AND password = ?',
                   (username, password))
    user = cursor.fetchone()
    conn.close()

    if user:
        session['user_id'] = user[0]
        session['username'] = user[1]
        session['role'] = user[2]
        return redirect_by_role(user[2])
    return "Invalid username or password! <a href='/'>Go back</a>"

# Admin Dashboard: View all users
@app.route('/admin')
def admin_dashboard():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('SELECT id, username, role FROM users')
    all_users = cursor.fetchall()
    conn.close()
    return render_template('admin.html', users=all_users)

# Admin Action: Delete a user by ID
@app.route('/admin/delete/<int:user_id>', methods=['POST'])
def delete_user(user_id):
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('DELETE FROM users WHERE id = ?', (user_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('admin_dashboard'))
@app.route('/home')
def home():
    return render_template('homepage.html')



@app.route("/shops")
def shops():
    conn = get_db()
    shop_rows = conn.execute(
        "SELECT * FROM vendors ORDER BY name COLLATE NOCASE ASC"
    ).fetchall()
    conn.close()

    return render_template("shops.html", shops=shop_rows)

if __name__ == '__main__':
    init_db()
    app.run(debug=True)