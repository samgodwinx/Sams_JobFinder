import os
import json, re, secrets, sqlite3
from pathlib import Path
from flask import Flask, session, request, redirect, render_template, abort, flash, g
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__,template_folder='.',static_folder=None)
url=os.getenv("JOBFINDER_DATABASE_URL")
key=os.getenv("JOBFINDER_SECRET_KEY")
enabled=bool(url and key and len(key)>=32)
class Database:
    def __init__(self):
        import psycopg
        self.conn=psycopg.connect(url,connect_timeout=5,autocommit=True)
    def execute(self,sql,args=()):
        return self.conn.execute(sql.replace("?", "%s"),args)
    def close(self):
        self.conn.close()
    def __enter__(self):
        return self
    def __exit__(self,*args):
        pass
app.config.update(SECRET_KEY=key if enabled else secrets.token_hex(32), SESSION_COOKIE_SECURE=enabled, SESSION_COOKIE_NAME='finder_session', SESSION_COOKIE_SAMESITE='Strict',
                  MAX_CONTENT_LENGTH=150000, DATABASE=Path(__file__).with_name('profiles.sqlite'))
roles = ['Junior Software Developer','Junior Data Analyst','Junior AI Engineer','Junior Machine Learning Engineer']
sponsors = ['Yes, now','Yes, later','No','Unsure']
fields = dict(name='Full name', phone='Phone (optional)', location='Preferred UK location',
              education='Education', skills='Skills', projects='Projects', experience='Experience (optional)')

@app.before_request
def prepare():
    if not enabled and not app.testing and request.endpoint in ("account","profile","logout"):
        return redirect("/")
    if request.endpoint == "serve_feed" or (request.endpoint == "public_jobs" and "email" not in session): return
    session.setdefault('token', secrets.token_hex(24))
    if request.method == 'POST' and request.form.get('token') != session['token']:
        abort(400)
    g.db = sqlite3.connect(app.config['DATABASE']) if app.testing else Database()
    g.db.execute("CREATE TABLE IF NOT EXISTS finder_accounts(email TEXT PRIMARY KEY, digest TEXT, profile TEXT DEFAULT '{}')")

@app.teardown_request
def close(error):
    if 'db' in g:
        g.db.close()

@app.after_request
def private(response):
    response.headers['Cache-Control'] = 'no-store'
    response.headers['X-Frame-Options'] = 'DENY'
    return response

@app.get("/")
def public_jobs():
    name = None
    if "email" in session:
        row=g.db.execute("SELECT profile FROM finder_accounts WHERE email=?", (session["email"],)).fetchone()
        if row:
            name=(json.loads(row[0]).get("name") or "").split()
            name=name[0] if name else "there"
        else:
            session.clear()
    return render_template("index.html", first=name, accounts=enabled or app.testing)

@app.route('/register', methods=['GET','POST'])
@app.route('/login', methods=['GET','POST'])
def account():
    if 'email' in session:
        return redirect('/profile')
    signup = request.path == '/register'
    if request.method == 'POST':
        if not app.testing:
            import time
            bucket=int(time.time()//600)
            g.db.execute("CREATE TABLE IF NOT EXISTS finder_limits (ip TEXT PRIMARY KEY, slot BIGINT, attempts INTEGER)")
            ip=request.headers.get("X-Forwarded-For","").split(",")[-1].strip() or request.remote_addr
            count=g.db.execute("INSERT INTO finder_limits VALUES(?,?,1) ON CONFLICT(ip) DO UPDATE SET attempts=CASE WHEN finder_limits.slot=excluded.slot THEN finder_limits.attempts+1 ELSE 1 END,slot=excluded.slot RETURNING attempts",(ip,bucket)).fetchone()[0]
            if count>20: abort(429)
        email = request.form['email'].strip().lower()
        password = request.form['password']
        row = g.db.execute('SELECT digest FROM finder_accounts WHERE email=?',(email,)).fetchone()
        valid = False
        if signup:
            if row:
                flash('Email already registered. Please sign in.')
            elif not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email) or len(password)<12:
                flash('Enter a valid email and at least 12 password characters.')
            else:
                with g.db:
                    g.db.execute('INSERT INTO finder_accounts(email,digest) VALUES(?,?)',(email,generate_password_hash(password, method='pbkdf2:sha256:1000000')))
                valid = True
        elif row and check_password_hash(row[0],password):
            valid = True
        else:
            flash('Check your email and password.')
        if valid:
            session.clear()
            session['email'] = email
            return redirect('/profile')
    return render_template('templates/page.html', signup=signup)

@app.post('/logout')
def logout():
    session.clear()
    return redirect('/')

@app.route('/profile', methods=['GET','POST'])
def profile():
    if 'email' not in session:
        return redirect('/login')
    owner = (session['email'],)
    data = json.loads(g.db.execute('SELECT profile FROM finder_accounts WHERE email=?',owner).fetchone()[0])
    existing = bool(data)
    editing = not existing or request.method == 'POST' or request.args.get('edit') == '1'
    if request.method == 'POST':
        data = {k: request.form.get(k,'').strip() for k in [*fields,'role','sponsor']}
        if (request.form.getlist('role') != [data['role']] or data['role'] not in roles
                or data['sponsor'] not in sponsors or not data['name'] or not data['location']):
            flash('Check your name, location, role and sponsorship choice.')
        else:
            with g.db:
                g.db.execute('UPDATE finder_accounts SET profile=? WHERE email=?',(json.dumps(data),*owner))
            flash('Profile saved. You can update it anytime.')
            return redirect('/profile')
    return render_template('templates/page.html', existing=existing, editing=editing, data=data, fields=fields, choices={'role':roles,'sponsor':sponsors})
