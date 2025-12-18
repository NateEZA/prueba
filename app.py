import os                                      # <--- 1. Aquí está 'os'
from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename     # <--- 2. Aquí está 'secure_filename'
from functools import wraps
from datetime import datetime
app = Flask(__name__)
app.config['SECRET_KEY'] = 'clave_super_secreta_proy_web'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///tienda_premium.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Configuración de imágenes
basedir = os.path.abspath(os.path.dirname(__file__))
app.config['UPLOAD_FOLDER'] = os.path.join(basedir, 'static', 'img')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

db = SQLAlchemy(app)

# ---------------- MODELOS ----------------

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    nombre = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(30), nullable=False) # admin, cliente, vendedor
    password_hash = db.Column(db.String(255), nullable=False)
    orders = db.relationship('Order', backref='user', lazy=True)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(200), nullable=False)
    descripcion = db.Column(db.Text, nullable=True)
    precio = db.Column(db.Float, nullable=False)
    entrega = db.Column(db.String(50), nullable=True)
    imagen = db.Column(db.String(255), nullable=True)
    vendor_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    sold_count = db.Column(db.Integer, default=0)
    reviews = db.relationship('Review', backref='product', lazy=True, cascade="all, delete-orphan")

    def get_average_rating(self):
        if not self.reviews: return 0
        total = sum([r.rating for r in self.reviews])
        return round(total / len(self.reviews))

class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    rating = db.Column(db.Integer, nullable=False)
    comentario = db.Column(db.Text, nullable=True)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    user = db.relationship('User', backref='reviews')

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    total = db.Column(db.Float, nullable=False)
    metodo_pago = db.Column(db.String(50), nullable=False)
    detalle = db.Column(db.Text, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='SET NULL'), nullable=True)
    # Relación user ya definida en backref

class CartItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    cantidad = db.Column(db.Integer, default=1)
    product = db.relationship('Product')

# ---------------- HELPERS ----------------

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Inicia sesión primero.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

def role_required(*roles):
    def wrapper(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if 'user_id' not in session: return redirect(url_for('login'))
            if session.get('role') not in roles:
                flash('Acceso denegado.', 'danger')
                return redirect(url_for('index'))
            return f(*args, **kwargs)
        return decorated
    return wrapper

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ---------------- RUTAS ----------------

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        nombre = request.form.get('nombre')
        username = request.form.get('username').strip().lower()
        password = request.form.get('password')
        role = request.form.get('role')
# --- NUEVA VALIDACIÓN DE CONTRASEÑA ---
        if len(password) < 8:
            flash('La contraseña debe tener al menos 8 caracteres.', 'warning')
            return redirect(url_for('register'))
        if not any(c.isupper() for c in password):
            flash('La contraseña debe tener al menos una mayúscula.', 'warning')
            return redirect(url_for('register'))
        if not any(c.isdigit() for c in password):
            flash('La contraseña debe tener al menos un número.', 'warning')
            return redirect(url_for('register'))
        # --------------------------------------
        
        if role == 'admin':
            flash('No puedes registrarte como Admin. Contacta a Nate.', 'danger')
            return redirect(url_for('register'))

        if User.query.filter_by(username=username).first():
            flash('El usuario ya existe.', 'warning')
        else:
            u = User(nombre=nombre, username=username, role=role)
            u.set_password(password)
            db.session.add(u)
            db.session.commit()
            flash('Registro exitoso.', 'success')
            return redirect(url_for('login'))
    return render_template('auth/register.html')

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username').strip().lower()
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            session['user_id'] = user.id
            session['user_nombre'] = user.nombre
            session['username'] = user.username
            session['role'] = user.role
            
            if user.role == 'admin': return redirect(url_for('admin_dashboard'))
            elif user.role == 'vendedor': return redirect(url_for('vendedor_dashboard'))
            else: return redirect(url_for('cliente_dashboard'))
        else:
            flash('Credenciales incorrectas.', 'danger')
    return render_template('auth/login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/recover_password', methods=['GET', 'POST'])
def recover_password():
    if request.method == 'POST':
        username = request.form.get('username')
        new_pass = request.form.get('new_password')
        confirm = request.form.get('confirm_password')
        user = User.query.filter_by(username=username).first()
        if not user: flash('Usuario no existe.', 'danger')
        elif new_pass != confirm: flash('Contraseñas no coinciden.', 'warning')
        else:
            user.set_password(new_pass)
            db.session.commit()
            flash('Contraseña actualizada.', 'success')
            return redirect(url_for('login'))
    return render_template('auth/recover_password.html')

# ---------------- PANELES ----------------

@app.route('/admin')
@login_required
@role_required('admin')
def admin_dashboard():
    total_usuarios = User.query.count()
    total_productos = Product.query.count()
    total_ventas = db.session.query(func.sum(Order.total)).scalar() or 0
    total_ordenes = Order.query.count()
    top_productos = Product.query.order_by(Product.sold_count.desc()).limit(5).all()
    ultimos_pedidos = Order.query.order_by(Order.fecha.desc()).limit(20).all()

    return render_template('dashboard/admin_dashboard.html', 
                           u_count=total_usuarios, 
                           p_count=total_productos,
                           total_ventas=round(total_ventas, 2),
                           total_ordenes=total_ordenes,
                           top_productos=top_productos,
                           pedidos=ultimos_pedidos)

@app.route('/vendedor')
@login_required
@role_required('vendedor')
def vendedor_dashboard():
    products = Product.query.all()
    return render_template('dashboard/vendedor_dashboard.html', products=products)

@app.route('/cliente')
@login_required
@role_required('cliente')
def cliente_dashboard():
    mis_ordenes = Order.query.filter_by(user_id=session['user_id']).order_by(Order.fecha.desc()).all()
    return render_template('dashboard/cliente_dashboard.html', orders=mis_ordenes)

# ---------------- TIENDA ----------------

@app.route('/productos')
def productos():
    prods = Product.query.all()
    return render_template('productos.html', productos=prods)

@app.route('/producto/<int:id>', methods=['GET', 'POST'])
def detalle_producto(id): # O como se llame tu ruta de ver un solo producto
    product = Product.query.get_or_404(id)
    
    # Lógica de Comentarios
    if request.method == 'POST' and 'comentario' in request.form:
        if not session.get('user_id'):
            flash('Inicia sesión para comentar.', 'warning')
            return redirect(url_for('login'))
        
        # 1. VERIFICAR COMPRA
        usuario_id = session['user_id']
        # Buscamos todas las órdenes de este usuario
        mis_ordenes = Order.query.filter_by(user_id=usuario_id).all()
        
        ha_comprado = False
        for orden in mis_ordenes:
            # Buscamos el nombre del producto dentro del detalle de la orden
            if product.nombre in orden.detalle:
                ha_comprado = True
                break
        
        if not ha_comprado:
            flash('Solo puedes comentar productos que has comprado.', 'warning')
            return redirect(url_for('detalle_producto', id=id))

        # 2. GUARDAR COMENTARIO (Aquí iría tu lógica de guardar en BD)
        # Ejemplo:
        # nuevo_comentario = Review(user_id=usuario_id, product_id=id, text=request.form['comentario'])
        # db.session.add(nuevo_comentario)
        # db.session.commit()
        
        flash('¡Gracias por tu comentario!', 'success')
        
    return render_template('producto_detalle.html', product=product)

@app.route('/producto/nuevo', methods=['GET', 'POST'])
@login_required
@role_required('vendedor', 'admin')
def crear_producto():
    if request.method == 'POST':
        nombre = request.form.get('nombre')
        precio = float(request.form.get('precio'))
        desc = request.form.get('descripcion')
        entrega = request.form.get('entrega')
        
        file = request.files.get('imagen')
        filename = 'laptop.jpg' # Default si no sube nada
        
        if file and file.filename != '':
            if allowed_file(file.filename):
                filename = secure_filename(file.filename)
                try:
                    file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                except: pass
        
        prod = Product(nombre=nombre, precio=precio, descripcion=desc, entrega=entrega, imagen=f"/static/img/{filename}", vendor_id=session['user_id'], sold_count=0)
        db.session.add(prod)
        db.session.commit()
        flash('Producto publicado.', 'success')
        return redirect(url_for('vendedor_dashboard'))
    return render_template('crear_producto.html')

# ---------------- CARRITO Y CHECKOUT ----------------

@app.route('/add_to_cart/<int:product_id>')
@login_required
def add_to_cart(product_id):
    product = Product.query.get_or_404(product_id)
    
    # 1. REGLA: Si hay 0 unidades, no se puede agregar
    if product.stock <= 0:
        flash('¡Lo sentimos! Este producto está agotado.', 'danger')
        return redirect(url_for('productos')) # O la página donde estabas

    # Buscar si ya lo tiene en el carrito
    item = CartItem.query.filter_by(user_id=session['user_id'], product_id=product_id).first()
    
    if item:
        # 2. REGLA: No dejar agregar más de lo que existe
        if item.cantidad + 1 > product.stock:
            flash(f'Solo quedan {product.stock} unidades disponibles.', 'warning')
            return redirect(url_for('productos'))
        item.cantidad += 1
    else:
        new_item = CartItem(user_id=session['user_id'], product_id=product_id, cantidad=1)
        db.session.add(new_item)

    db.session.commit()
    flash('Producto agregado al carrito.', 'success')
    return redirect(url_for('productos'))

@app.route('/carrito')
@login_required
def ver_carrito():
    items = CartItem.query.filter_by(user_id=session['user_id']).all()
    total = sum([i.product.precio * i.cantidad for i in items])
    return render_template('carrito.html', items=items, total=total)

@app.route('/carrito/delete/<int:item_id>')
@login_required
def borrar_item_carrito(item_id):
    item = CartItem.query.get_or_404(item_id)
    if item.user_id == session['user_id']:
        db.session.delete(item)
        db.session.commit()
    return redirect(url_for('ver_carrito'))

# En app.py, asegúrate de tener importado datetime arriba:
# from datetime import datetime
@app.route('/checkout_carrito', methods=['GET', 'POST'])
@login_required
def checkout_carrito():
    items = CartItem.query.filter_by(user_id=session['user_id']).all()
    if not items:
        flash('Tu carrito está vacío.', 'warning')
        return redirect(url_for('productos'))
    
    total = sum([i.product.precio * i.cantidad for i in items])
    
    if request.method == 'POST':
        # 1. VALIDACIÓN DE DIRECCIÓN (Obligatoria)
        direccion = request.form.get('direccion')
        if not direccion or len(direccion.strip()) < 5:
            flash('Debes ingresar una dirección de envío válida.', 'danger')
            return redirect(url_for('checkout_carrito'))

        # 2. VALIDACIONES DE TARJETA (Copia exacta de lo que tenías)
        tarjeta = request.form.get('tarjeta')
        expiry = request.form.get('expiry')
        cvv = request.form.get('cvv')

        if not tarjeta or len(tarjeta) != 16 or not tarjeta.isdigit():
            flash('Tarjeta inválida (debe tener 16 dígitos).', 'danger')
            return redirect(url_for('checkout_carrito'))
        
        if not cvv or len(cvv) != 3 or not cvv.isdigit():
            flash('CVV inválido (3 dígitos).', 'danger')
            return redirect(url_for('checkout_carrito'))

        try:
            if '/' not in expiry:
                raise ValueError
            parts = expiry.split('/')
            exp_month = int(parts[0])
            exp_year = int(parts[1]) + 2000 # Asumiendo formato YY
            
            now = datetime.now()
            
            # Validar fechas lógicas
            if exp_month < 1 or exp_month > 12:
                flash('Mes inválido.', 'danger')
                return redirect(url_for('checkout_carrito'))
            
            if exp_year < now.year or (exp_year == now.year and exp_month < now.month):
                flash('Tarjeta caducada.', 'danger')
                return redirect(url_for('checkout_carrito'))
            
            if exp_year > (now.year + 10):
                flash('Año inválido (demasiado lejano).', 'danger')
                return redirect(url_for('checkout_carrito'))

        except ValueError:
            flash('Formato de fecha inválido. Usa MM/YY', 'danger')
            return redirect(url_for('checkout_carrito'))

        # 3. VERIFICACIÓN FINAL DE STOCK Y RESTA
        # Antes de cobrar, revisamos por última vez si hay stock
        for item in items:
            if item.product.stock < item.cantidad:
                flash(f'Error: El producto "{item.product.nombre}" ya no tiene suficiente stock.', 'danger')
                return redirect(url_for('checkout_carrito'))
        
        # Si todo está bien, procedemos:
        
        # A. Crear la orden con la dirección
        detalles_texto = ", ".join([f"{i.cantidad}x {i.product.nombre}" for i in items])
        orden_completa = f"Envío a: {direccion} | Items: {detalles_texto}"
        
        order = Order(
            total=total,
            metodo_pago=request.form.get('metodo_pago'),
            user_id=session['user_id'],
            detalle=orden_completa
        )
        db.session.add(order)
        
        # B. Restar Stock y Limpiar Carrito
        for item in items:
            item.product.stock -= item.cantidad  # <-- Aquí se resta
            item.product.sold_count = (item.product.sold_count or 0) + item.cantidad
            db.session.delete(item)
            
        db.session.commit()
        return redirect(url_for('pagina_gracias')) # O redirige a productos con mensaje de éxito

    return render_template('checkout_carrito.html', items=items, total=total)
@app.route('/gracias')
@login_required
def pagina_gracias():
    return render_template('gracias.html')

# ---------------- GESTIÓN USUARIOS ----------------

@app.route('/users')
@login_required
@role_required('admin')
def users_list():
    users = User.query.all()
    return render_template('admin/crud_usuarios.html', users=users)
# --- AGREGAR ESTA RUTA EN app.py ---

@app.route('/producto/delete/<int:product_id>', methods=['POST'])
@login_required
@role_required('vendedor', 'admin')
def delete_product(product_id):
    product = Product.query.get_or_404(product_id)
    
    # SEGURIDAD EXTRA:
    # Si es vendedor, verificamos si el producto es suyo (Opcional, si quieres que borren todo quita este if)
    # Si es Admin, puede borrar lo que sea.
    if session['role'] == 'vendedor' and product.vendor_id != session['user_id']:
        flash('Solo puedes eliminar productos que tú subiste.', 'danger')
        return redirect(url_for('vendedor_dashboard'))

    # 1. Eliminar este producto de cualquier CARRITO activo para evitar errores
    CartItem.query.filter_by(product_id=product.id).delete()
    
    # 2. Eliminar el producto (Las reseñas se borran solas por el cascade)
    db.session.delete(product)
    db.session.commit()
    
    flash('Producto eliminado correctamente del catálogo.', 'success')
    return redirect(url_for('vendedor_dashboard'))

@app.route('/users/edit/<int:user_id>', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def users_edit(user_id):
    user_to_edit = User.query.get_or_404(user_id)
    if request.method == 'POST':
        user_to_edit.nombre = request.form.get('nombre')
        user_to_edit.username = request.form.get('username')
        new_role = request.form.get('role')
        
        if new_role == 'admin' and session.get('username') != 'nate':
            flash('Solo Nate puede crear admins.', 'danger')
            return redirect(url_for('users_list'))
        
        user_to_edit.role = new_role
        if request.form.get('password'): user_to_edit.set_password(request.form.get('password'))
        db.session.commit()
        flash('Usuario actualizado.', 'success')
        return redirect(url_for('users_list'))
    return render_template('admin/edit_user.html', user=user_to_edit)

@app.route('/users/delete/<int:user_id>', methods=['POST'])
@login_required
@role_required('admin')
def users_delete(user_id):
    u = User.query.get_or_404(user_id)
    if u.username == 'nate': flash('No se puede eliminar a Nate.', 'danger')
    else:
        db.session.delete(u)
        db.session.commit()
    return redirect(url_for('users_list'))

# ---------------- INICIALIZACIÓN DB ----------------
def init_db():
    db.create_all()
    # Usuarios base
    if not User.query.filter_by(username='nate').first():
        db.session.add(User(username='nate', nombre='Admin Nate', role='admin', password_hash=generate_password_hash('1234')))
        db.session.add(User(username='vendedor', nombre='Vendedor X', role='vendedor', password_hash=generate_password_hash('1234')))
        db.session.add(User(username='cliente', nombre='Cliente Y', role='cliente', password_hash=generate_password_hash('1234')))
    
    # PRODUCTOS RECUPERADOS
    if Product.query.count() == 0:
        ps = [
            Product(nombre='iPhone 16 - 128GB', precio=15000, entrega='3 días', imagen='/static/img/iphone16.jpg', descripcion='Smartphone Apple última generación', sold_count=15),
            Product(nombre='Laptop Gamer RTX 4070', precio=32000, entrega='7 días', imagen='/static/img/laptop.jpg', descripcion='Laptop alto rendimiento', sold_count=8),
            Product(nombre='PlayStation 5', precio=11500, entrega='2 días', imagen='/static/img/ps5.jpg', descripcion='Consola Sony PS5', sold_count=20),
            Product(nombre='iPad Pro 11', precio=11000, entrega='6 días', imagen='/static/img/ipad.jpg', descripcion='Tablet Apple M2', sold_count=5),
            Product(nombre='AirPods Pro 3', precio=5000, entrega='5 días', imagen='/static/img/imagen1.png', descripcion='Auriculares inalámbricos', sold_count=30)
        ]
        db.session.add_all(ps)
        
    db.session.commit()

if not os.path.exists('tienda_premium.db'):
    with app.app_context():
        init_db()
        # --- RUTA PARA EDITAR PRODUCTO (SOLO VENDEDOR) ---
# 1. Mantén la ruta igual
@app.route('/producto/edit/<int:product_id>', methods=['GET', 'POST'])

@login_required

def edit_product(product_id):

    product = Product.query.get_or_404(product_id)

    current_user_id = session.get('user_id')

    current_role = session.get('role')



    # 1. Seguridad de acceso

    if current_role != 'admin' and product.vendor_id != current_user_id:

        flash('No tienes permiso para editar este producto.', 'danger')

        return redirect(url_for('vendedor_dashboard'))



    if request.method == 'POST':

        # 2. Validar números positivos

        try:

            nuevo_precio = float(request.form.get('precio'))

            nuevo_stock = int(request.form.get('stock'))

            if nuevo_precio < 0 or nuevo_stock < 0:

                flash('El precio y el stock deben ser números positivos.', 'warning')

                return redirect(url_for('edit_product', product_id=product_id))

        except ValueError:

            flash('Error en los números ingresados.', 'danger')

            return redirect(url_for('edit_product', product_id=product_id))



        # Actualizar datos básicos

        product.nombre = request.form.get('nombre')

        product.precio = nuevo_precio

        product.descripcion = request.form.get('descripcion')

        product.entrega = request.form.get('entrega')



        # 3. Regla: Solo el Admin cambia el stock. 

        # Si es vendedor, ignoramos su input de stock y mantenemos el original.

        if current_role == 'admin':

            product.stock = nuevo_stock

        

        # Imagen

        file = request.files.get('imagen')

        if file and file.filename != '':

            if allowed_file(file.filename):

                filename = secure_filename(file.filename)

                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

                product.imagen = filename



        db.session.commit()

        flash('Producto actualizado correctamente.', 'success')

        # Redirigir según quién sea

        if current_role == 'admin':

            return redirect(url_for('admin_dashboard')) # O la ruta que uses para admin

        return redirect(url_for('vendedor_dashboard'))



    return render_template('editar_producto.html', product=product)
if __name__ == '__main__':
    app.run(debug=True)
