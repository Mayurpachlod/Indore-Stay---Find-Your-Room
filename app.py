import os
from flask import Flask, render_template, request, redirect, session, url_for
from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "mayur_final_project_2026"
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///indore_stay.db'

# Image Upload Configuration
# 'static' folder must be in the root directory
UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True) 

db = SQLAlchemy(app)

# Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    mobile = db.Column(db.String(10), unique=True)
    password = db.Column(db.String(100))
    role = db.Column(db.String(20), default='owner')
    is_verified = db.Column(db.Boolean, default=False)

class Room(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    property_name = db.Column(db.String(100))
    area = db.Column(db.String(100))
    property_type = db.Column(db.String(50))
    size = db.Column(db.String(20))
    price = db.Column(db.Integer)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    map_link = db.Column(db.String(500))
    image_file = db.Column(db.String(200))
    is_booked = db.Column(db.Boolean, default=False)
    owner = db.relationship('User', backref='rooms')

with app.app_context(): db.create_all()

# --- Index & Filter Route ---
@app.route('/')
def index():
    query = Room.query

    # --- YAHA SEARCH LOGIC ADD KAREIN ---
    search = request.args.get('search')
    if search:
        # Yeh property name ya area mein search karega
        query = query.filter(Room.property_name.contains(search) | Room.area.contains(search))
    # ------------------------------------

    area_filter = request.args.get('area')
    if area_filter: query = query.filter_by(area=area_filter)
    
    p_type = request.args.get('type')
    if p_type: query = query.filter_by(property_type=p_type)
    
    size = request.args.get('size')
    if size: query = query.filter_by(size=size)
    
    rent = request.args.get('rent')
    if rent == "1500-3000": query = query.filter(Room.price.between(1500, 3000))
    elif rent == "3000-5000": query = query.filter(Room.price.between(3000, 5000))
    elif rent == "5000+": query = query.filter(Room.price >= 5000)
    
    all_areas = db.session.query(Room.area).distinct().all()
    areas = [a[0] for a in all_areas if a[0]]
    return render_template('index.html', rooms=query.all(), areas=areas)
# --- Auth Routes ---
@app.route('/owner-signup', methods=['GET', 'POST'])
def owner_signup():
    if request.method == 'POST':
        db.session.add(User(name=request.form.get('name'), mobile=request.form.get('mobile'), password=request.form.get('password'), role='owner'))
        db.session.commit()
        return redirect('/owner-login')
    return render_template('signup.html')

@app.route('/owner-login', methods=['GET', 'POST'])
def owner_login():
    if request.method == 'POST':
        m = request.form.get('mobile').strip()
        p = request.form.get('password').strip()
        
        user = User.query.filter_by(mobile=m, password=p).first()
        
        if user:
            session['user_id'] = user.id
            return redirect('/owner-dashboard')
        else:
            # Login fail hone par ab user ko pata chalega
            return "Invalid Mobile or Password! <br> <a href='/owner-login'>Go Back to Login</a>"
            
    return render_template('login.html')

@app.route('/owner-dashboard')
def owner_dashboard():
    if 'user_id' not in session: return redirect('/owner-login')
    return render_template('owner.html', rooms=Room.query.filter_by(owner_id=session['user_id']).all())

# --- Room Management ---
@app.route('/add-room', methods=['POST'])
def add_room():
    if 'user_id' not in session: return redirect('/owner-login')
    file = request.files.get('image')
    filename = secure_filename(file.filename)
    file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
    
    db.session.add(Room(
        property_name=request.form.get('property_name').title(),
        area=request.form.get('area').title(),
        property_type=request.form.get('property_type'),
        size=request.form.get('size'),
        price=int(request.form.get('price')),
        owner_id=session['user_id'],
        map_link=request.form.get('map_link'),
        image_file=filename
    ))
    db.session.commit()
    return redirect('/owner-dashboard')

@app.route('/edit-room/<int:id>', methods=['GET', 'POST'])
def edit_room(id):
    if 'user_id' not in session: return redirect('/owner-login')
    room = Room.query.get_or_404(id)
    if room.owner_id != session['user_id']: return redirect('/owner-dashboard')
    if request.method == 'POST':
        room.property_name = request.form.get('property_name').title()
        room.area = request.form.get('area').title()
        room.property_type = request.form.get('property_type')
        room.size = request.form.get('size')
        room.price = int(request.form.get('price'))
        room.map_link = request.form.get('map_link')
        room.is_booked = True if request.form.get('is_booked') else False # Booked status handle
     # Photo Update Logic
    if 'image' in request.files:
        file = request.files['image']
        if file.filename != '':
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            room.image_file = filename # Database mein nayi file ka naam save hoga
        db.session.commit()
        return redirect('/owner-dashboard')
    return render_template('edit_room.html', room=room)

# --- Admin & Utils ---
@app.route('/verify-owner/<int:id>')
def verify_owner(id):
    if not session.get('admin'): return redirect('/admin-login')
    user = User.query.get_or_404(id)
    user.is_verified = True
    db.session.commit()
    return redirect('/admin-panel')

@app.route('/admin-login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST' and request.form.get('password') == 'mayur123':
        session['admin'] = True; return redirect('/admin-panel')
    return render_template('admin_login.html')

@app.route('/admin-panel')
def admin_panel():
    if not session.get('admin'): return redirect('/admin-login')
    return render_template('admin.html', users=User.query.all(), rooms=Room.query.all())

@app.route('/delete-user/<int:id>')
def delete_user(id):
    db.session.delete(User.query.get_or_404(id))
    db.session.commit()
    return redirect('/admin-panel')

@app.route('/delete-room/<int:id>')
def delete_room(id):
    db.session.delete(Room.query.get_or_404(id))
    db.session.commit()
    return redirect('/admin-panel')

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

if __name__ == '__main__': app.run(debug=True)