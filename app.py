
from flask import Flask, render_template, request, redirect, session, url_for, flash
import sqlite3, os
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.dirname(__file__)
DB_PATH = os.path.join(BASE_DIR, "bank.db")

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                email TEXT UNIQUE,
                password TEXT,
                balance REAL DEFAULT 0
            )''')
    c.execute('''CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender_id INTEGER,
                receiver_id INTEGER,
                amount REAL,
                note TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )''')
    conn.commit()
    conn.close()

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET", "dev_secret_key")

@app.before_first_request
def setup():
    init_db()

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = generate_password_hash(request.form['password'])
        conn = get_db(); c = conn.cursor()
        try:
            c.execute("INSERT INTO users (name,email,password,balance) VALUES (?,?,?,?)", (name,email,password,0))
            conn.commit()
            flash('Account created. Please log in.','success')
            return redirect(url_for('login'))
        except Exception as e:
            flash('Error: ' + str(e),'danger')
        finally:
            conn.close()
    return render_template('register.html')

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']; pw = request.form['password']
        conn = get_db(); c = conn.cursor()
        c.execute("SELECT * FROM users WHERE email=?", (email,))
        user = c.fetchone()
        conn.close()
        if user and check_password_hash(user['password'], pw):
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            return redirect(url_for('dashboard'))
        flash('Invalid credentials','danger')
    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    uid = session['user_id']
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT * FROM users WHERE id=?", (uid,)); user = c.fetchone()
    c.execute("""SELECT t.*, u1.name as sender_name, u2.name as receiver_name
                 FROM transactions t
                 LEFT JOIN users u1 ON t.sender_id = u1.id
                 LEFT JOIN users u2 ON t.receiver_id = u2.id
                 WHERE sender_id=? OR receiver_id=? ORDER BY created_at DESC""", (uid, uid))
    txns = c.fetchall(); conn.close()
    return render_template('dashboard.html', user=user, txns=txns)

@app.route('/create_account', methods=['POST'])
def create_account():
    if 'user_id' not in session: return redirect(url_for('login'))
    amount = float(request.form['amount'] or 0)
    conn = get_db(); c = conn.cursor()
    c.execute("UPDATE users SET balance = balance + ? WHERE id=?", (amount, session['user_id']))
    conn.commit(); conn.close(); flash('Balance updated','success')
    return redirect(url_for('dashboard'))

@app.route('/transfer', methods=['POST'])
def transfer():
    if 'user_id' not in session: return redirect(url_for('login'))
    receiver_email = request.form['receiver']
    amount = float(request.form['amount'] or 0)
    note = request.form.get('note','')
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT * FROM users WHERE email=?", (receiver_email,))
    receiver = c.fetchone()
    c.execute("SELECT * FROM users WHERE id=?", (session['user_id'],)); sender = c.fetchone()
    if not receiver:
        flash('Receiver not found','danger')
        conn.close(); return redirect(url_for('dashboard'))
    if sender['balance'] < amount:
        flash('Insufficient funds','danger'); conn.close(); return redirect(url_for('dashboard'))
    c.execute("UPDATE users SET balance = balance - ? WHERE id=?", (amount, sender['id']))
    c.execute("UPDATE users SET balance = balance + ? WHERE id=?", (amount, receiver['id']))
    c.execute("INSERT INTO transactions (sender_id, receiver_id, amount, note) VALUES (?,?,?,?)",
              (sender['id'], receiver['id'], amount, note))
    conn.commit(); conn.close(); flash('Transfer complete','success')
    return redirect(url_for('dashboard'))

@app.route('/logout')
def logout():
    session.clear(); return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001, debug=True)
