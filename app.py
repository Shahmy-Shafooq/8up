<<<<<<< HEAD
from flask import Flask, render_template, request, redirect, url_for
import sqlite3
=======
from flask import Flask, render_template
from products import products_bp
>>>>>>> main

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB max upload
app.register_blueprint(products_bp)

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
    
    try:
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        cursor.execute('INSERT INTO users (username, password, role) VALUES (?, ?, ?)', (username, password, role))
        conn.commit()
        conn.close()
        return "Registration successful! <a href='/'>Go back to login</a>"
    except sqlite3.IntegrityError:
        return "Username already exists! <a href='/register'>Try again</a>"

# Handle Login & Route to Admin Dashboard if Admin
@app.route('/login', methods=['POST'])
def login():
    username = request.form['username']
    password = request.form['password']
    
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('SELECT id, username, role FROM users WHERE username = ? AND password = ?', (username, password))
    user = cursor.fetchone()
    conn.close()
    
    if user:
        user_id, uname, role = user
        if role == 'admin':
            return redirect(url_for('admin_dashboard'))
        return f"Welcome back, {uname}! You are logged in as a <b>{role}</b>. <a href='/'>Go back</a>"
    else:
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

if __name__ == '__main__':
    init_db()
    app.run(debug=True)