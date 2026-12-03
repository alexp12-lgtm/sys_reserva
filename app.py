from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from datetime import datetime
from zoneinfo import ZoneInfo
import mysql.connector
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import check_password_hash, generate_password_hash
from config import Config
app = Flask(__name__)
app.config.from_object(Config)
# Configración Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = ("Debes iniciar sesión para continuar.")
login_manager.login_message_category = "warning"
# Crear modelo de usuario
class Usuario(UserMixin):
    def __init__(self, id, nombre, usuario, rol):
        self.id = id
        self.nombre = nombre
        self.usuario = usuario
        self.rol = rol
# Crear funcion de conexion a la base de datos
def obtener_conexion():
    return mysql.connector.connect(
        host=app.config['MYSQL_HOST'],
        port = 3307,
        user=app.config['MYSQL_USER'],
        password=app.config['MYSQL_PASSWORD'],
        database=app.config['MYSQL_DB']
    )
# Recuperar usuario de la sesion
@login_manager.user_loader
def cargar_usuario(usuario_id):
    conexion = None
    cursor = None
    
    try:
        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(""" 
            SELECT id, nombre, usuario, rol, estado
            FROM usuarios WHERE id = %s
        """,(usuario_id,))
        datos = cursor.fetchone()
        if datos and datos["estado"] == 1:
            return Usuario(
                datos["id"],
                datos["nombre"],
                datos["usuario"],
                datos["rol"]
            )
        return None
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()
# Página de Inicio
@app.route('/')
def inicio():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))
# Ruta para iniciar sesión
@app.route("/login", methods=["GET","POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        usuario = request.form.get("usuario","").strip()
        password = request.form.get("password","").strip()
        if not usuario or not password:
            flash("Complete el usuario y la contraseña","danger")
            return render_template("auth/login.html")
        
        conexion = None
        cursor = None
        
        try:
            conexion = obtener_conexion()
            cursor = conexion.cursor(dictionary=True)
            cursor.execute(""" 
                SELECT id, nombre, usuario, password, rol, estado FROM usuarios WHERE usuario = %s
            """,(usuario,))
            datos = cursor.fetchone()
            if (datos 
                and datos["estado"] == 1
                and check_password_hash(datos["password"], password)):
                usuario_autenticado = Usuario(
                    datos["id"],
                    datos["nombre"],
                    datos["usuario"],
                    datos["rol"]
                )
                login_user(usuario_autenticado)
                flash(f"Bienvenido/a {usuario_autenticado.nombre}","success")
                return redirect(url_for("dashboard"))
            flash("Usuario ó contraseña incorrectos o cuenta inactiva.","danger")
        except mysql.connector.Error:
            app.logger.exception("Error al consultar MySQL.")
            flash("No se pudo conectar con la base de datos","danger")
        finally:
            if cursor is not None:
                cursor.close()
                
            if conexion is not None and conexion.is_connected():
                conexion.close()
    return render_template("auth/login.html")
# Panel Principal Protegido Dashboard
@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard/index.html")
@app.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("Sesión cerrada correctamente.", "info")
    return redirect(url_for("login"))

# Panel de usuario CRUD
# Boton de Acceso a la vista de usuarios
@app.route('/usuarios')
@login_required
def usuarios():
    if current_user.rol != 'admin':
        flash("No tiene permisos para acceder a esta página", "danger")
        return redirect(url_for('dashboard'))

    conexion = None
    cursor = None
    try:
        por_pagina = 10
        pagina = request.args.get('pagina', 1, type=int)

        if pagina < 1:
            pagina = 1

        buscar = request.args.get('buscar', '', type=str).strip()
        parametro = f"%{buscar}%"

        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)

        sql_total = """
            SELECT COUNT(*) AS total FROM usuarios WHERE nombre LIKE %s OR usuario LIKE %s OR correo LIKE %s
        """
        cursor.execute(sql_total, (parametro, parametro, parametro))
        total = cursor.fetchone()['total']

        total_paginas = (total + por_pagina - 1) // por_pagina
        
        if total_paginas > 0 and pagina > total_paginas:
            pagina = total_paginas

        inicio = (pagina - 1) * por_pagina

        sql_usuarios = """
            SELECT id, nombre, usuario, correo, rol, estado, fecha_creacion FROM usuarios
            WHERE nombre LIKE %s OR usuario LIKE %s OR correo LIKE %s ORDER BY id DESC LIMIT %s OFFSET %s
        """

        cursor.execute(sql_usuarios, (parametro, parametro, parametro, por_pagina, inicio))
        usuarios = cursor.fetchall()
        return render_template("usuarios/index.html", usuarios=usuarios, buscar=buscar, pagina=pagina, total_paginas=total_paginas, total=total)
    except mysql.connector.Error:
        app.logger.exception("Error al consultar Usuarios")
        flash("Ocurrió un error al consultar los usuarios", "danger")
        return redirect(url_for('dashboard'))
    finally:
        if cursor is not None:
            cursor.close()

        if conexion is not None and conexion.is_connected():
            conexion.close()

# Rutas para agregar, editar, bloquear y eliminar usuarios
@app.route('/usuarios/agregar', methods=["POST"])
def agregar_usuario():
    if current_user.rol != 'admin':
        flash("No tiene permisos para acceder a esta página","danger")
        return redirect(url_for('dashboard'))

    conexion = None
    cursor = None
    
    try:
        nombre = request.form.get("nombre", "")
        usuario = request.form.get("usuario", "").strip()
        correo = request.form.get("correo", "").strip()
        password = request.form.get("password", "").strip()
        rol = request.form.get("rol", "").strip()

        if not nombre or not usuario or not correo or not password or not rol:
            flash("Complete todos los campos","danger")
            return redirect(url_for('usuarios'))

        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)

        sql_verificar = """
    SELECT id, nombre, usuario, correo FROM usuarios WHERE usuario = %s OR correo = %s
"""

        cursor.execute(sql_verificar, (usuario, correo))

        existente = cursor.fetchone()

        if existente:
            if existente['usuario'] == usuario:
                flash("El nombre de usuario ya existe","danger")
            if existente['correo'] == correo:
                flash("El correo ya existe","danger")
            return redirect(url_for('usuarios'))

        password_hash = generate_password_hash(password)
    
        sql_insertar = """
            INSERT INTO usuarios (nombre, usuario, correo, password, rol) VALUES (%s, %s, %s, %s, %s)
        """
        cursor.execute(sql_insertar, (nombre, usuario, correo, password_hash, rol))
        conexion.commit()
        flash("Usuario agregado correctamente","success")
        return redirect(url_for('usuarios'))

    except mysql.connector.Error:
        app.logger.exception("Error al agregar Usuario")
        flash("Ocurrió un error al agregar el usuario","danger")
        return redirect(url_for('usuarios'))
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()

@app.route('/usuarios/editar/<int:id>', methods=["POST"])
def editar_usuario(id):
    if current_user.rol != 'admin':
        flash("No tiene permisos para acceder a esta página","danger")
        return redirect(url_for('dashboard'))

    conexion = None
    cursor = None

    try:
        nombre = request.form.get("nombre", "")
        usuario = request.form.get("usuario", "").strip()
        correo = request.form.get("correo", "").strip()
        rol = request.form.get("rol", "").strip()
        password = request.form.get("password", "").strip()

        if password:
            password_hash = generate_password_hash(password)

        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)

        if password:
            sql_actualizar = """
                UPDATE usuarios SET nombre = %s, usuario = %s, correo = %s, rol = %s, password = %s WHERE id = %s
            """
            parametros = (nombre, usuario, correo, rol, password_hash, id)
        else:
            sql_actualizar = """
                UPDATE usuarios SET nombre = %s, usuario = %s, correo = %s, rol = %s WHERE id = %s
            """
            parametros = (nombre, usuario, correo, rol, id)

        cursor.execute(sql_actualizar, parametros)
        conexion.commit()
        flash("Usuario editado correctamente","success")
        return redirect(url_for('usuarios'))
    except mysql.connector.Error:
        app.logger.exception("Error al editar Usuario")
        flash("Ocurrió un error al editar el usuario","danger")
        return redirect(url_for('usuarios'))
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()

@app.route('/usuarios/eliminar/<int:id>', methods=["POST"])
@login_required
def eliminar_usuario(id):
    if current_user.rol != 'admin':
        flash("No tiene permisos para acceder a esta página", "danger")
        return redirect(url_for('dashboard'))
    conexion = None
    cursor = None
    try:
        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)

        # Validar si el usuario tiene reservas asociadas a su perfil docente
        cursor.execute("""
            SELECT COUNT(*) AS total 
            FROM reservas r
            INNER JOIN docentes d ON r.iddocente = d.iddocente
            WHERE d.idusuario = %s
        """, (id,))
        if cursor.fetchone()['total'] > 0:
            flash("No se puede eliminar este usuario porque tiene reservas registradas.", "warning")
            return redirect(url_for('usuarios'))

        # Si es docente sin reservas, eliminar también su registro en docentes para evitar error de llave foránea
        cursor.execute("DELETE FROM docentes WHERE idusuario = %s", (id,))
        cursor.execute("DELETE FROM usuarios WHERE id = %s", (id,))
        conexion.commit()
        flash("Usuario eliminado correctamente", "success")
        return redirect(url_for('usuarios'))
    except mysql.connector.Error:
        if conexion:
            conexion.rollback()
        app.logger.exception("Error al eliminar Usuario")
        flash("Ocurrió un error al eliminar el usuario", "danger")
        return redirect(url_for('usuarios'))
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()


@app.route('/usuarios/bloquear/<int:id>', methods=["POST"])
def bloquear_usuario(id):
    if current_user.rol != 'admin':
        flash("No tiene permisos para acceder a esta página","danger")
        return redirect(url_for('dashboard'))

    conexion = None
    cursor = None

    try:
        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)

        # Consultar el estado actual del usuario
        cursor.execute("SELECT estado FROM usuarios WHERE id = %s", (id,))
        estado_actual = cursor.fetchone()['estado']

        nuevo_estado = 0 if estado_actual == 1 else 1

        cursor.execute("UPDATE usuarios SET estado = %s WHERE id = %s", (nuevo_estado, id))
        conexion.commit()
        if nuevo_estado == 0:
            flash("Usuario bloqueado correctamente","success")
        else:
            flash("Usuario desbloqueado correctamente","success")
        return redirect(url_for('usuarios'))
    except mysql.connector.Error:
        app.logger.exception("Error al bloquear/desbloquear Usuario")
        flash("Ocurrió un error al bloquear/desbloquear el usuario","danger")
        return redirect(url_for('usuarios'))
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()

# CRUD Docentes y Perfil Docente
@app.route('/docentes')
@login_required
def docentes():
    if current_user.rol != 'admin':
        flash("No tiene permisos para acceder a esta página", "danger")
        return redirect(url_for('dashboard'))

    conexion = None
    cursor = None
    try:
        por_pagina = 10
        pagina = request.args.get('pagina', 1, type=int)

        if pagina < 1:
            pagina = 1

        buscar = request.args.get('buscar', '', type=str).strip()
        parametro = f"%{buscar}%"

        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)

        sql_total = """
            SELECT COUNT(*) AS total FROM docentes WHERE nombres LIKE %s OR apellidos LIKE %s OR dui LIKE %s
        """
        cursor.execute(sql_total, (parametro, parametro, parametro))
        total = cursor.fetchone()['total']

        total_paginas = (total + por_pagina - 1) // por_pagina

        if total_paginas > 0 and pagina > total_paginas:
            pagina = total_paginas

        inicio = (pagina - 1) * por_pagina

        sql_docentes = """
            SELECT d.iddocente, d.nombres, d.apellidos, d.idusuario, d.dui, d.telefono, d.estado, u.usuario, u.correo FROM docentes AS d INNER JOIN usuarios AS u ON d.idusuario = u.id
            WHERE d.nombres LIKE %s OR d.apellidos LIKE %s OR d.dui LIKE %s ORDER BY d.iddocente DESC LIMIT %s OFFSET %s
        """

        cursor.execute(sql_docentes, (parametro, parametro, parametro, por_pagina, inicio))
        docentes = cursor.fetchall()
        return render_template("docentes/index.html", docentes=docentes, buscar=buscar, pagina=pagina, total_paginas=total_paginas, total=total)
    except mysql.connector.Error:
        app.logger.exception("Error al consultar Docentes")
        flash("Ocurrió un error al consultar los docentes", "danger")
        return redirect(url_for('dashboard'))
    finally:
        if cursor is not None:
            cursor.close()

        if conexion is not None and conexion.is_connected():
            conexion.close()


@app.route('/agregar_docente', methods=['POST'])
@login_required
def agregar_docente():
    if current_user.rol != 'admin':
        flash("No tiene permisos para realizar esta acción", "danger")
        return redirect(url_for('dashboard'))
    conexion = None
    cursor = None

    try:
        nombres = request.form.get('nombres', '').strip()
        apellidos = request.form.get('apellidos', '').strip()
        usuario = request.form.get('usuario_dui', '').strip() or request.form.get('usuario', '').strip()
        password = request.form.get('password', '').strip()
        correo = request.form.get('correo', '').strip()
        telefono = request.form.get('telefono', '0000-0000').strip()
        dui = usuario

        if not all([nombres, apellidos, usuario, password, correo]):
            flash("Todos los campos son obligatorios", "warning")
            return redirect(url_for('docentes'))

        conexion = obtener_conexion()
        cursor = conexion.cursor()

        cursor.execute(""" SELECT id FROM usuarios
            WHERE usuario = %s OR correo = %s
        """, (usuario, correo))

        if cursor.fetchone():
            flash("El usuario o correo electrónico ya se encuentra registrado", "warning")
            return redirect(url_for('docentes'))

        cursor.execute(""" SELECT iddocente FROM docentes WHERE dui = %s
        """, (dui,))

        if cursor.fetchone():
            flash("El DUI ya se encuentra registrado", "warning")
            return redirect(url_for('docentes'))

        password_hash = generate_password_hash(password)
        nombre_completo = f"{nombres} {apellidos}"

        cursor.execute("""
            INSERT INTO usuarios (nombre, usuario, correo, password, rol, estado)
            VALUES (%s, %s, %s, %s, 'docente', 1)
        """, (nombre_completo, usuario, correo, password_hash))

        idusuario = cursor.lastrowid

        cursor.execute("""
            INSERT INTO docentes (idusuario, nombres, apellidos, telefono, dui, estado)
            VALUES (%s, %s, %s, %s, %s, 1)
        """, (idusuario, nombres, apellidos, telefono, dui))
        conexion.commit()
        flash("Docente agregado correctamente", "success")
    except mysql.connector.Error:
        if conexion:
            conexion.rollback()

        app.logger.exception("Error al agregar docente")
        flash("Ocurrió un error al registrar el docente", "danger")
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()
    return redirect(url_for('docentes'))


@app.route('/bloquear_docente/<int:iddocente>', methods=['POST'])
@login_required
def bloquear_docente(iddocente):
    if current_user.rol != 'admin':
        flash("No tiene permisos para realizar esta acción", "danger")
        return redirect(url_for('dashboard'))
    conexion = None
    cursor = None

    try:
        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)

        cursor.execute("""
            SELECT idusuario, estado
            FROM docentes
            WHERE iddocente = %s
        """, (iddocente,))
        docente = cursor.fetchone()
        if not docente:
            flash("El docente no existe", "warning")
            return redirect(url_for('docentes'))

        nuevo_estado = 0 if docente['estado'] == 1 else 1

        cursor.execute("""
            UPDATE docentes
            SET estado = %s
            WHERE iddocente = %s
        """, (nuevo_estado, iddocente))

        cursor.execute("""
            UPDATE usuarios
            SET estado = %s
            WHERE id = %s
        """, (nuevo_estado, docente['idusuario']))

        conexion.commit()
        if nuevo_estado == 1:
            flash("Docente desbloqueado correctamente", "success")
        else:
            flash("Docente bloqueado correctamente", "success")
    except mysql.connector.Error:
        if conexion:
            conexion.rollback()
        app.logger.exception("Error al cambiar el estado del docente")
        flash("Ocurrió un error al cambiar el estado del docente", "danger")
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()
    return redirect(url_for('docentes'))


@app.route('/editar_docente', methods=['POST'])
@login_required
def editar_docente():
    if current_user.rol != 'admin':
        flash("No tiene permisos para realizar esta acción", "danger")
        return redirect(url_for('dashboard'))

    conexion = None
    cursor = None
    try:
        iddocente = request.form.get('iddocente', type=int)
        nombres = request.form.get('nombres', '').strip()
        apellidos = request.form.get('apellidos', '').strip()
        usuario = request.form.get('usuario_dui', '').strip() or request.form.get('usuario', '').strip()
        telefono = request.form.get('telefono', '0000-0000').strip()
        correo = request.form.get('correo', '').strip()
        password = request.form.get('password', '').strip()

        if not all([iddocente, nombres, apellidos, usuario, correo]):
            flash("Todos los campos obligatorios deben completarse", "warning")
            return redirect(url_for('docentes'))

        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)

        cursor.execute("SELECT idusuario FROM docentes WHERE iddocente = %s", (iddocente,))
        docente = cursor.fetchone()
        if not docente:
            flash("El docente no existe", "warning")
            return redirect(url_for('docentes'))

        idusuario = docente['idusuario']

        cursor.execute("""
            SELECT id FROM usuarios
            WHERE (usuario = %s OR correo = %s) AND id != %s
        """, (usuario, correo, idusuario))
        if cursor.fetchone():
            flash("El DUI o correo electrónico ya está registrado en otro usuario", "warning")
            return redirect(url_for('docentes'))

        nombre_completo = f"{nombres} {apellidos}"

        if password:
            password_hash = generate_password_hash(password)
            cursor.execute("""
                UPDATE usuarios
                SET nombre = %s, usuario = %s, correo = %s, password = %s
                WHERE id = %s
            """, (nombre_completo, usuario, correo, password_hash, idusuario))
        else:
            cursor.execute("""
                UPDATE usuarios
                SET nombre = %s, usuario = %s, correo = %s
                WHERE id = %s
            """, (nombre_completo, usuario, correo, idusuario))

        cursor.execute("""
            UPDATE docentes
            SET nombres = %s, apellidos = %s, telefono = %s, dui = %s
            WHERE iddocente = %s
        """, (nombres, apellidos, telefono, usuario, iddocente))

        conexion.commit()
        flash("Docente actualizado correctamente", "success")

    except mysql.connector.Error:
        if conexion:
            conexion.rollback()
        app.logger.exception("Error al editar docente")
        flash("Ocurrió un error al actualizar el docente", "danger")
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()

    return redirect(url_for('docentes'))



@app.route('/eliminar_docente/<int:iddocente>', methods=['POST'])
@login_required
def eliminar_docente(iddocente):
    if current_user.rol != 'admin':
        flash("No tiene permisos para realizar esta acción", "danger")
        return redirect(url_for('dashboard'))
    conexion = None
    cursor = None

    try:
        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)

        cursor.execute("""
            SELECT idusuario
            FROM docentes
            WHERE iddocente = %s
        """, (iddocente,))
        docente = cursor.fetchone()
        if not docente:
            flash("El docente no existe", "warning")
            return redirect(url_for('docentes'))

        idusuario = docente['idusuario']

        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM reservas
            WHERE iddocente = %s
        """, (iddocente,))
        total_reservas = cursor.fetchone()['total']

        if total_reservas > 0:
            flash("No se puede eliminar este docente porque tiene reservas registradas", "warning")
            return redirect(url_for('docentes'))

        cursor.execute("""
            DELETE FROM docentes
            WHERE iddocente = %s
        """, (iddocente,))

        cursor.execute("""
            DELETE FROM usuarios
            WHERE id = %s AND rol = 'docente'
        """, (idusuario,))
        conexion.commit()
        flash("Docente eliminado correctamente", "success")
    except mysql.connector.Error:
        if conexion:
            conexion.rollback()
        app.logger.exception("Error al eliminar docente")
        flash("Ocurrió un error al eliminar el docente", "danger")
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()
    return redirect(url_for('docentes'))


@app.route('/perfiles')
@login_required
def perfiles():
    idusuario = current_user.id
    conexion = None
    cursor = None

    try:
        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)

        cursor.execute("""
            SELECT iddocente, nombres, apellidos, telefono, dui
            FROM docentes
            WHERE idusuario = %s
        """, (idusuario,))
        docente = cursor.fetchone()

        cursor.execute("""
            SELECT usuario, correo
            FROM usuarios
            WHERE id = %s
        """, (idusuario,))
        usuario = cursor.fetchone()

        return render_template(
            'perfiles/index.html',
            docente=docente,
            usuario=usuario['usuario'],
            correo=usuario['correo']
        )
    except mysql.connector.Error:
        app.logger.exception("Error al consultar el perfil")
        flash("Ocurrió un error al cargar tu perfil", "danger")
        return redirect(url_for('dashboard'))
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()

@app.route('/editar_perfil', methods=['POST'])
@login_required
def editar_perfil():
    idusuario = current_user.id
    conexion = None
    cursor = None

    try:
        nombres = request.form.get('nombres', '')
        apellidos = request.form.get('apellidos', '')
        dui = request.form.get('dui', '').strip()
        telefono = request.form.get('telefono', '').strip()

        if not all([nombres, apellidos, dui, telefono]):
            flash("Todos los campos son obligatorios", "warning")
            return redirect(url_for('perfiles'))

        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)

        cursor.execute("""
            SELECT iddocente
            FROM docentes
            WHERE idusuario = %s
        """, (idusuario,))
        docente = cursor.fetchone()

        if docente:
            cursor.execute("""
                UPDATE docentes
                SET nombres = %s,
                    apellidos = %s,
                    dui = %s,
                    telefono = %s
                WHERE idusuario = %s
            """, (nombres, apellidos, dui, telefono, idusuario))
            mensaje = "Tu perfil ha sido actualizado correctamente"
        else:
            cursor.execute("""
                INSERT INTO docentes
                (idusuario, nombres, apellidos, dui, telefono, estado)
                VALUES (%s, %s, %s, %s, %s, 1)
            """, (idusuario, nombres, apellidos, dui, telefono))
            mensaje = "Tu perfil ha sido registrado correctamente"

        cursor.execute("""
            UPDATE usuarios
            SET usuario = %s
            WHERE id = %s
        """, (dui, idusuario))

        conexion.commit()
        flash(mensaje, "success")
    except mysql.connector.Error:
        if conexion:
            conexion.rollback()
        app.logger.exception("Error al guardar el perfil del docente")
        flash("Ocurrió un error al guardar tu información", "danger")
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()
    return redirect(url_for('perfiles'))


@app.route('/cambiar_password', methods=['POST'])
@login_required
def cambiar_password():
    idusuario = current_user.id
    conexion = None
    cursor = None

    try:
        password_actual = request.form.get('password_actual', '')
        password_nueva = request.form.get('password_nueva', '')
        password_confirmar = request.form.get('password_confirmar', '')

        if not all([password_actual, password_nueva, password_confirmar]):
            flash("Todos los campos son obligatorios", "warning")
            return redirect(url_for('perfiles'))

        if len(password_nueva) < 8:
            flash("La contraseña nueva debe tener al menos 8 caracteres", "warning")
            return redirect(url_for('perfiles'))

        if password_nueva != password_confirmar:
            flash("La nueva contraseña y su confirmación no coinciden", "warning")
            return redirect(url_for('perfiles'))

        if password_actual == password_nueva:
            flash("La nueva contraseña debe ser diferente a la actual", "warning")
            return redirect(url_for('perfiles'))

        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)

        cursor.execute("""
            SELECT password
            FROM usuarios
            WHERE id = %s
        """, (idusuario,))
        usuario = cursor.fetchone()

        if not usuario:
            flash("No se encontró la cuenta de usuario", "danger")
            return redirect(url_for('perfiles'))

        if not check_password_hash(usuario['password'], password_actual):
            flash("La contraseña actual es incorrecta", "danger")
            return redirect(url_for('perfiles'))

        password_hash = generate_password_hash(password_nueva)

        cursor.execute("""
            UPDATE usuarios
            SET password = %s
            WHERE id = %s
        """, (password_hash, idusuario))

        conexion.commit()
        flash("Tu contraseña ha sido actualizada correctamente", "success")
    except mysql.connector.Error:
        if conexion:
            conexion.rollback()
        app.logger.exception("Error al cambiar la contraseña")
        flash("Ocurrió un error al actualizar la contraseña", "danger")
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()
    return redirect(url_for('perfiles'))


@app.route('/reservas_docentes')
@login_required
def reservas_docentes():
    if current_user.rol != 'docente':
        flash("Este módulo es exclusivo para docentes", "danger")
        return redirect(url_for('dashboard'))
    conexion = None
    cursor = None
    try:
        pagina = max(1, request.args.get('pagina', 1, type=int))
        por_pagina = 10
        buscar = request.args.get('buscar', '').strip()
        parametro = f"%{buscar}%"
        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)
        cursor.execute("""
            SELECT iddocente FROM docentes
            WHERE idusuario = %s AND estado = 1
        """, (current_user.id,))
        docente = cursor.fetchone()
        if not docente:
            flash("No tienes un perfil de docente activo asociado a tu usuario", "warning")
            return redirect(url_for('dashboard'))
        iddocente = docente['iddocente']
        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM reservas r
            INNER JOIN computos c ON r.idcomputo = c.idcomputo
            WHERE r.iddocente = %s
            AND (c.codigo LIKE %s OR c.nombre LIKE %s)
        """, (iddocente, parametro, parametro))
        total = cursor.fetchone()['total']
        total_paginas = (total + por_pagina - 1) // por_pagina
        if total_paginas > 0 and pagina > total_paginas:
            pagina = total_paginas
        inicio = (pagina - 1) * por_pagina
        cursor.execute("""
            SELECT r.idreserva, r.fecha_inicio, r.hora_inicio,
                r.fecha_fin, r.hora_fin, r.estado,
                c.codigo, c.nombre
            FROM reservas r
            INNER JOIN computos c ON r.idcomputo = c.idcomputo
            WHERE r.iddocente = %s
            AND (c.codigo LIKE %s OR c.nombre LIKE %s)
            ORDER BY r.fecha_inicio DESC, r.hora_inicio DESC
            LIMIT %s OFFSET %s
        """, (iddocente, parametro, parametro, por_pagina, inicio))
        reservas = cursor.fetchall()
        for reserva in reservas:
            for campo in ['hora_inicio', 'hora_fin']:
                hora = reserva[campo]
                if hasattr(hora, 'total_seconds'):
                    segundos = int(hora.total_seconds())
                    reserva[campo] = f"{segundos // 3600:02d}:{(segundos % 3600) // 60:02d}"
                elif hora:
                    reserva[campo] = hora.strftime('%H:%M')
        cursor.execute("""
            SELECT idcomputo, codigo, nombre
            FROM computos
            WHERE estado = 1
            ORDER BY codigo
        """)
        computos = cursor.fetchall()
        cursor.execute("""
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN estado = 1 THEN 1 ELSE 0 END) AS activas,
                SUM(CASE WHEN estado = 2 THEN 1 ELSE 0 END) AS finalizadas,
                SUM(CASE WHEN estado = 0 THEN 1 ELSE 0 END) AS canceladas
            FROM reservas
            WHERE iddocente = %s
        """, (iddocente,))
        estadisticas = cursor.fetchone()
        return render_template(
            "reservas_docentes/index.html",
            reservas=reservas,
            computos=computos,
            buscar=buscar,
            pagina=pagina,
            total_paginas=total_paginas,
            total=total,
            estadisticas=estadisticas
        )
    except mysql.connector.Error:
        app.logger.exception("Error al consultar las reservas del docente")
        flash("Ocurrió un error al consultar tus reservas", "danger")
        return redirect(url_for('dashboard'))
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()

@app.route('/reservas_docentes/agregar', methods=['POST'])
@login_required
def agregar_reserva_docente():
    if current_user.rol != 'docente':
        flash("No tienes permisos para registrar reservas", "danger")
        return redirect(url_for('dashboard'))
    conexion = None
    cursor = None
    try:
        idcomputo = request.form.get('idcomputo', type=int)
        fecha_inicio = request.form.get('fecha_inicio', '').strip()
        hora_inicio = request.form.get('hora_inicio', '').strip()
        fecha_fin = request.form.get('fecha_fin', '').strip()
        hora_fin = request.form.get('hora_fin', '').strip()
        if not all([idcomputo, fecha_inicio, hora_inicio, fecha_fin, hora_fin]):
            flash("Completa todos los campos", "danger")
            return redirect(url_for('reservas_docentes'))
        inicio = datetime.strptime(f"{fecha_inicio} {hora_inicio}", "%Y-%m-%d %H:%M")
        fin = datetime.strptime(f"{fecha_fin} {hora_fin}", "%Y-%m-%d %H:%M")
        if inicio <= datetime.now():
            flash("La fecha y hora de inicio deben ser futuras", "danger")
            return redirect(url_for('reservas_docentes'))
        if fin <= inicio:
            flash("La fecha y hora de finalización deben ser posteriores al inicio", "danger")
            return redirect(url_for('reservas_docentes'))
        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)
        cursor.execute("""
            SELECT iddocente
            FROM docentes
            WHERE idusuario = %s AND estado = 1
        """, (current_user.id,))
        docente = cursor.fetchone()
        if not docente:
            flash("No tienes un perfil de docente activo", "danger")
            return redirect(url_for('reservas_docentes'))
        cursor.execute("""
            SELECT idcomputo
            FROM computos
            WHERE idcomputo = %s AND estado = 1
        """, (idcomputo,))
        if not cursor.fetchone():
            flash("El equipo seleccionado no está disponible", "danger")
            return redirect(url_for('reservas_docentes'))
        cursor.execute("""
            SELECT idreserva
            FROM reservas
            WHERE idcomputo = %s
            AND estado = 1
            AND TIMESTAMP(fecha_inicio, hora_inicio) < %s
            AND TIMESTAMP(fecha_fin, hora_fin) > %s
            LIMIT 1
        """, (idcomputo, fin, inicio))
        if cursor.fetchone():
            flash("El equipo ya tiene una reserva en ese horario", "danger")
            return redirect(url_for('reservas_docentes'))
        cursor.execute("""
            INSERT INTO reservas
            (iddocente, idcomputo, fecha_inicio, hora_inicio, fecha_fin, hora_fin, estado)
            VALUES (%s, %s, %s, %s, %s, %s, 1)
        """, (
            docente['iddocente'],
            idcomputo,
            fecha_inicio,
            hora_inicio,
            fecha_fin,
            hora_fin
        ))
        conexion.commit()
        flash("Reserva registrada correctamente", "success")
        return redirect(url_for('reservas_docentes'))
    except ValueError:
        flash("Verifica el formato de las fechas y horas", "danger")
        return redirect(url_for('reservas_docentes'))
    except mysql.connector.Error:
        if conexion is not None:
            conexion.rollback()
        app.logger.exception("Error al registrar la reserva del docente")
        flash("Ocurrió un error al registrar la reserva", "danger")
        return redirect(url_for('reservas_docentes'))
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()

@app.route('/reservas_docentes/cancelar/<int:idreserva>', methods=['POST'])
@login_required
def cancelar_reserva_docente(idreserva):
    if current_user.rol != 'docente':
        flash("No tienes permisos para cancelar reservas", "danger")
        return redirect(url_for('dashboard'))
    conexion = None
    cursor = None
    try:
        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)
        cursor.execute("""
            SELECT d.iddocente
            FROM docentes d
            WHERE d.idusuario = %s AND d.estado = 1
        """, (current_user.id,))
        docente = cursor.fetchone()
        if not docente:
            flash("No tienes un perfil de docente activo", "danger")
            return redirect(url_for('dashboard'))
        cursor.execute("""
            UPDATE reservas
            SET estado = 0
            WHERE idreserva = %s
            AND iddocente = %s
            AND estado = 1
        """, (idreserva, docente['iddocente']))
        if cursor.rowcount == 0:
            flash("No puedes cancelar esta reserva porque no te pertenece o ya está finalizada o cancelada", "warning")
        else:
            conexion.commit()
            flash("Reserva cancelada correctamente", "success")
        return redirect(url_for('reservas_docentes'))
    except mysql.connector.Error:
        if conexion is not None:
            conexion.rollback()
        app.logger.exception("Error al cancelar la reserva")
        flash("Ocurrió un error al cancelar la reserva", "danger")
        return redirect(url_for('reservas_docentes'))
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()


# ================= GESTIÓN DE CÓMPUTOS =================
@app.route('/computos')
@login_required
def computos():
    if current_user.rol != 'admin':
        flash("No tiene permisos para acceder a esta página", "danger")
        return redirect(url_for('dashboard'))
    conexion = None
    cursor = None
    try:
        por_pagina = 10
        pagina = max(1, request.args.get('pagina', 1, type=int))
        buscar = request.args.get('buscar', '', type=str).strip()
        parametro = f"%{buscar}%"
        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)
        cursor.execute("""
            SELECT COUNT(*) AS total 
            FROM computos 
            WHERE codigo LIKE %s OR nombre LIKE %s OR descripcion LIKE %s
        """, (parametro, parametro, parametro))
        total = cursor.fetchone()['total']
        total_paginas = (total + por_pagina - 1) // por_pagina
        if total_paginas > 0 and pagina > total_paginas:
            pagina = total_paginas
        inicio = (pagina - 1) * por_pagina
        cursor.execute("""
            SELECT idcomputo, codigo, nombre, descripcion, estado 
            FROM computos 
            WHERE codigo LIKE %s OR nombre LIKE %s OR descripcion LIKE %s 
            ORDER BY idcomputo DESC 
            LIMIT %s OFFSET %s
        """, (parametro, parametro, parametro, por_pagina, inicio))
        lista_computos = cursor.fetchall()
        return render_template(
            'computos/index.html',
            computos=lista_computos,
            buscar=buscar,
            pagina=pagina,
            total_paginas=total_paginas,
            total=total
        )
    except mysql.connector.Error:
        app.logger.exception("Error al consultar los cómputos")
        flash("Ocurrió un error al consultar los cómputos", "danger")
        return redirect(url_for('dashboard'))
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()


@app.route('/agregar_computo', methods=['POST'])
@login_required
def agregar_computo():
    if current_user.rol != 'admin':
        flash("No tiene permisos para realizar esta acción", "danger")
        return redirect(url_for('dashboard'))
    conexion = None
    cursor = None
    try:
        codigo = request.form.get('codigo', '').strip().upper()
        nombre = request.form.get('nombre', '').strip()
        descripcion = request.form.get('descripcion', '').strip()
        if not all([codigo, nombre, descripcion]):
            flash("Todos los campos son obligatorios", "warning")
            return redirect(url_for('computos'))
        conexion = obtener_conexion()
        cursor = conexion.cursor()
        cursor.execute("""
            SELECT idcomputo FROM computos 
            WHERE codigo = %s
        """, (codigo,))
        if cursor.fetchone():
            flash("El código del cómputo ya se encuentra registrado", "warning")
            return redirect(url_for('computos'))
        cursor.execute("""
            INSERT INTO computos (codigo, nombre, descripcion, estado) 
            VALUES (%s, %s, %s, 1)
        """, (codigo, nombre, descripcion))
        conexion.commit()
        flash("Cómputo agregado correctamente", "success")
    except mysql.connector.Error:
        if conexion:
            conexion.rollback()
        app.logger.exception("Error al agregar cómputo")
        flash("Ocurrió un error al registrar el cómputo", "danger")
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()
    return redirect(url_for('computos'))


@app.route('/editar_computo/<int:idcomputo>', methods=['POST'])
@login_required
def editar_computo(idcomputo):
    if current_user.rol != 'admin':
        flash("No tiene permisos para realizar esta acción", "danger")
        return redirect(url_for('dashboard'))
    conexion = None
    cursor = None
    try:
        codigo = request.form.get('codigo', '').strip().upper()
        nombre = request.form.get('nombre', '').strip()
        descripcion = request.form.get('descripcion', '').strip()
        if not all([codigo, nombre, descripcion]):
            flash("Todos los campos son obligatorios", "warning")
            return redirect(url_for('computos'))
        conexion = obtener_conexion()
        cursor = conexion.cursor()
        cursor.execute("""
            SELECT idcomputo FROM computos 
            WHERE codigo = %s AND idcomputo != %s
        """, (codigo, idcomputo))
        if cursor.fetchone():
            flash("El código ya está registrado en otro cómputo", "warning")
            return redirect(url_for('computos'))
        cursor.execute("""
            UPDATE computos 
            SET codigo = %s, nombre = %s, descripcion = %s 
            WHERE idcomputo = %s
        """, (codigo, nombre, descripcion, idcomputo))
        if cursor.rowcount == 0:
            cursor.execute("SELECT idcomputo FROM computos WHERE idcomputo = %s", (idcomputo,))
            if not cursor.fetchone():
                flash("El cómputo no existe", "warning")
                return redirect(url_for('computos'))
        conexion.commit()
        flash("Cómputo actualizado correctamente", "success")
    except mysql.connector.Error:
        if conexion:
            conexion.rollback()
        app.logger.exception("Error al editar cómputo")
        flash("Ocurrió un error al actualizar el cómputo", "danger")
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()
    return redirect(url_for('computos'))


@app.route('/bloquear_computo/<int:idcomputo>', methods=['POST'])
@login_required
def bloquear_computo(idcomputo):
    if current_user.rol != 'admin':
        flash("No tiene permisos para realizar esta acción", "danger")
        return redirect(url_for('dashboard'))
    conexion = None
    cursor = None
    try:
        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)
        cursor.execute("""
            SELECT estado FROM computos 
            WHERE idcomputo = %s
        """, (idcomputo,))
        computo = cursor.fetchone()
        if not computo:
            flash("El cómputo no existe", "warning")
            return redirect(url_for('computos'))
        nuevo_estado = 0 if computo['estado'] == 1 else 1
        cursor.execute("""
            UPDATE computos 
            SET estado = %s 
            WHERE idcomputo = %s
        """, (nuevo_estado, idcomputo))
        conexion.commit()
        if nuevo_estado == 1:
            flash("Cómputo activado correctamente", "success")
        else:
            flash("Cómputo desactivado correctamente", "success")
    except mysql.connector.Error:
        if conexion:
            conexion.rollback()
        app.logger.exception("Error al cambiar el estado del cómputo")
        flash("Ocurrió un error al cambiar el estado del cómputo", "danger")
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()
    return redirect(url_for('computos'))


@app.route('/eliminar_computo/<int:idcomputo>', methods=['POST'])
@login_required
def eliminar_computo(idcomputo):
    if current_user.rol != 'admin':
        flash("No tiene permisos para realizar esta acción", "danger")
        return redirect(url_for('dashboard'))
    conexion = None
    cursor = None
    try:
        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)
        cursor.execute("""
            SELECT idcomputo FROM computos 
            WHERE idcomputo = %s
        """, (idcomputo,))
        computo = cursor.fetchone()
        if not computo:
            flash("El cómputo no existe", "warning")
            return redirect(url_for('computos'))
        cursor.execute("""
            SELECT COUNT(*) AS total 
            FROM reservas 
            WHERE idcomputo = %s
        """, (idcomputo,))
        total_reservas = cursor.fetchone()['total']
        if total_reservas > 0:
            flash("No se puede eliminar este cómputo porque tiene reservas registradas", "warning")
            return redirect(url_for('computos'))
        cursor.execute("""
            DELETE FROM computos 
            WHERE idcomputo = %s
        """, (idcomputo,))
        conexion.commit()
        flash("Cómputo eliminado correctamente", "success")
    except mysql.connector.Error:
        if conexion:
            conexion.rollback()
        app.logger.exception("Error al eliminar cómputo")
        flash("Ocurrió un error al eliminar el cómputo", "danger")
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()
    return redirect(url_for('computos'))

@app.route('/reservas')
@login_required
def reservas():
    conexion = None
    cursor = None
    try:
        por_pagina = 10
        pagina = max(1, request.args.get('pagina', 1, type=int))
        buscar = request.args.get('buscar', '', type=str).strip()
        parametro = f"%{buscar}%"
        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)
        filtro = ""
        parametros = [parametro, parametro, parametro]
        if current_user.rol != 'admin':
            filtro = "AND d.idusuario = %s"
            parametros.append(current_user.id)
        cursor.execute(f"""
            SELECT COUNT(*) AS total
            FROM reservas r
            INNER JOIN docentes d ON r.iddocente = d.iddocente
            INNER JOIN computos c ON r.idcomputo = c.idcomputo
            WHERE (d.nombres LIKE %s OR d.apellidos LIKE %s OR c.codigo LIKE %s)
            {filtro}
        """, tuple(parametros))
        total = cursor.fetchone()['total']
        total_paginas = (total + por_pagina - 1) // por_pagina
        if total_paginas and pagina > total_paginas:
            pagina = total_paginas
        inicio = (pagina - 1) * por_pagina
        cursor.execute(f"""
            SELECT r.idreserva, r.iddocente, r.idcomputo,
                r.fecha_inicio, r.hora_inicio, r.fecha_fin,
                r.hora_fin, r.estado,
                d.nombres, d.apellidos,
                c.codigo, c.nombre AS nombre_computo
            FROM reservas r
            INNER JOIN docentes d ON r.iddocente = d.iddocente
            INNER JOIN computos c ON r.idcomputo = c.idcomputo
            WHERE (d.nombres LIKE %s OR d.apellidos LIKE %s OR c.codigo LIKE %s)
            {filtro}
            ORDER BY r.fecha_inicio DESC, r.hora_inicio DESC
            LIMIT %s OFFSET %s
        """, tuple(parametros + [por_pagina, inicio]))
        reservas = cursor.fetchall()
        for reserva in reservas:
            reserva['fecha_inicio'] = reserva['fecha_inicio'].strftime('%d/%m/%Y')
            reserva['fecha_fin'] = reserva['fecha_fin'].strftime('%d/%m/%Y')
            reserva['hora_inicio'] = str(reserva['hora_inicio'])[:5]
            reserva['hora_fin'] = str(reserva['hora_fin'])[:5]
        if current_user.rol == 'admin':
            cursor.execute("SELECT COUNT(*) AS total FROM reservas WHERE estado = 1")
            activas = cursor.fetchone()['total']
        else:
            cursor.execute("""
                SELECT COUNT(*) AS total
                FROM reservas r
                INNER JOIN docentes d ON r.iddocente = d.iddocente
                WHERE r.estado = 1 AND d.idusuario = %s
            """, (current_user.id,))
            activas = cursor.fetchone()['total']
        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM computos
            WHERE estado = 1
        """)
        computos_activos = cursor.fetchone()['total']
        cursor.execute("""
            SELECT idcomputo, codigo, nombre
            FROM computos
            WHERE estado = 1
            ORDER BY codigo
        """)
        computos = cursor.fetchall()
        docentes = []
        if current_user.rol == 'admin':
            cursor.execute("""
                SELECT d.iddocente, d.nombres, d.apellidos
                FROM docentes d
                INNER JOIN usuarios u ON d.idusuario = u.id
                WHERE d.estado = 1 AND u.estado = 1
                ORDER BY d.nombres, d.apellidos
            """)
            docentes = cursor.fetchall()
        else:
            cursor.execute("""
                SELECT iddocente, nombres, apellidos
                FROM docentes
                WHERE idusuario = %s AND estado = 1
            """, (current_user.id,))
            docente = cursor.fetchone()
            if not docente:
                flash("Debes tener un perfil docente activo para realizar reservas", "warning")
                return redirect(url_for('dashboard'))
            docentes = [docente]
        return render_template(
            'reservas/index.html',
            reservas=reservas,
            buscar=buscar,
            pagina=pagina,
            total_paginas=total_paginas,
            total=total,
            activas=activas,
            computos_activos=computos_activos,
            computos=computos,
            docentes=docentes
        )
    except mysql.connector.Error:
        app.logger.exception("Error al consultar las reservas")
        flash("Ocurrió un error al consultar las reservas", "danger")
        return redirect(url_for('dashboard'))
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()

@app.route('/reservas/disponibilidad')
@login_required
def disponibilidad_reserva():
    conexion = None
    cursor = None
    try:
        idcomputo = request.args.get('idcomputo', type=int)
        fecha_inicio = request.args.get('fecha_inicio', '')
        hora_inicio = request.args.get('hora_inicio', '')
        fecha_fin = request.args.get('fecha_fin', '')
        hora_fin = request.args.get('hora_fin', '')
        if not all([idcomputo, fecha_inicio, hora_inicio, fecha_fin, hora_fin]):
            return jsonify({'valido': False, 'mensaje': 'Complete todos los datos del horario'})
        inicio = datetime.strptime(f"{fecha_inicio} {hora_inicio}", "%Y-%m-%d %H:%M")
        fin = datetime.strptime(f"{fecha_fin} {hora_fin}", "%Y-%m-%d %H:%M")
        ahora = datetime.now(ZoneInfo("America/El_Salvador")).replace(tzinfo=None)
        if inicio < ahora:
            return jsonify({'valido': False, 'mensaje': 'No puede reservar fechas u horas anteriores a la actual'})
        if fin <= inicio:
            return jsonify({'valido': False, 'mensaje': 'La fecha y hora de finalización deben ser posteriores al inicio'})
        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)
        cursor.execute("""
            SELECT idcomputo
            FROM computos
            WHERE idcomputo = %s AND estado = 1
        """, (idcomputo,))
        if not cursor.fetchone():
            return jsonify({'valido': False, 'mensaje': 'El equipo seleccionado no está activo'})
        cursor.execute("""
            SELECT idreserva
            FROM reservas
            WHERE idcomputo = %s
            AND estado = 1
            AND TIMESTAMP(fecha_inicio, hora_inicio) < %s
            AND TIMESTAMP(fecha_fin, hora_fin) > %s
            LIMIT 1
        """, (idcomputo, fin, inicio))
        if cursor.fetchone():
            return jsonify({'valido': False, 'mensaje': 'Este equipo ya está reservado en la fecha y horario seleccionado'})
        return jsonify({'valido': True, 'mensaje': 'El equipo está disponible. Puede realizar la reserva'})
    except ValueError:
        return jsonify({'valido': False, 'mensaje': 'La fecha o la hora seleccionada no es válida'})
    except mysql.connector.Error:
        app.logger.exception("Error al verificar disponibilidad")
        return jsonify({'valido': False, 'mensaje': 'No se pudo verificar la disponibilidad'})
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()

@app.route('/agregar_reserva', methods=['POST'])
@login_required
def agregar_reserva():
    conexion = None
    cursor = None
    try:
        idcomputo = request.form.get('idcomputo', type=int)
        fecha_inicio = request.form.get('fecha_inicio', '')
        hora_inicio = request.form.get('hora_inicio', '')
        fecha_fin = request.form.get('fecha_fin', '')
        hora_fin = request.form.get('hora_fin', '')
        iddocente = request.form.get('iddocente', type=int) if current_user.rol == 'admin' else None
        if not all([idcomputo, fecha_inicio, hora_inicio, fecha_fin, hora_fin]):
            flash("Complete todos los campos de la reserva", "warning")
            return redirect(url_for('reservas'))
        inicio = datetime.strptime(f"{fecha_inicio} {hora_inicio}", "%Y-%m-%d %H:%M")
        fin = datetime.strptime(f"{fecha_fin} {hora_fin}", "%Y-%m-%d %H:%M")
        ahora = datetime.now(ZoneInfo("America/El_Salvador")).replace(tzinfo=None)
        if inicio < ahora or fin <= inicio:
            flash("La fecha y el horario de la reserva no son válidos", "warning")
            return redirect(url_for('reservas'))
        conexion = obtener_conexion()
        conexion.start_transaction()
        cursor = conexion.cursor(dictionary=True)
        if current_user.rol == 'admin':
            if not iddocente:
                conexion.rollback()
                flash("Seleccione un docente", "warning")
                return redirect(url_for('reservas'))
        else:
            cursor.execute("""
                SELECT iddocente
                FROM docentes
                WHERE idusuario = %s AND estado = 1
                FOR UPDATE
            """, (current_user.id,))
            docente = cursor.fetchone()
            if not docente:
                conexion.rollback()
                flash("No tienes un perfil docente activo", "warning")
                return redirect(url_for('reservas'))
            iddocente = docente['iddocente']
        cursor.execute("""
            SELECT d.iddocente
            FROM docentes d
            INNER JOIN usuarios u ON d.idusuario = u.id
            WHERE d.iddocente = %s
            AND d.estado = 1
            AND u.estado = 1
            FOR UPDATE
        """, (iddocente,))
        if not cursor.fetchone():
            conexion.rollback()
            flash("El docente seleccionado no está activo", "warning")
            return redirect(url_for('reservas'))
        cursor.execute("""
            SELECT idcomputo
            FROM computos
            WHERE idcomputo = %s AND estado = 1
            FOR UPDATE
        """, (idcomputo,))
        if not cursor.fetchone():
            conexion.rollback()
            flash("El equipo seleccionado no está activo", "warning")
            return redirect(url_for('reservas'))
        cursor.execute("""
            SELECT idreserva
            FROM reservas
            WHERE idcomputo = %s
            AND estado = 1
            AND TIMESTAMP(fecha_inicio, hora_inicio) < %s
            AND TIMESTAMP(fecha_fin, hora_fin) > %s
            LIMIT 1
        """, (idcomputo, fin, inicio))
        if cursor.fetchone():
            conexion.rollback()
            flash("No se puede realizar la reserva. El equipo ya está ocupado en ese horario", "danger")
            return redirect(url_for('reservas'))
        cursor.execute("""
            INSERT INTO reservas (
                iddocente,
                idcomputo,
                fecha_inicio,
                hora_inicio,
                fecha_fin,
                hora_fin,
                estado
            )
            VALUES (%s, %s, %s, %s, %s, %s, 1)
        """, (iddocente, idcomputo, fecha_inicio, hora_inicio, fecha_fin, hora_fin))
        conexion.commit()
        flash("Reserva registrada correctamente", "success")
    except ValueError:
        if conexion:
            conexion.rollback()
        flash("La fecha o la hora ingresada no es válida", "warning")
    except mysql.connector.Error:
        if conexion:
            conexion.rollback()
        app.logger.exception("Error al registrar reserva")
        flash("Ocurrió un error al registrar la reserva", "danger")
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()
    return redirect(url_for('reservas'))


@app.route('/cancelar_reserva/<int:idreserva>', methods=['POST'])
@login_required
def cancelar_reserva(idreserva):
    conexion = None
    cursor = None
    try:
        conexion = obtener_conexion()
        conexion.start_transaction()
        cursor = conexion.cursor(dictionary=True)
        if current_user.rol == 'admin':
            cursor.execute("""
                SELECT idreserva, estado
                FROM reservas
                WHERE idreserva = %s
                FOR UPDATE
            """, (idreserva,))
        else:
            cursor.execute("""
                SELECT r.idreserva, r.estado
                FROM reservas r
                INNER JOIN docentes d ON r.iddocente = d.iddocente
                WHERE r.idreserva = %s
                AND d.idusuario = %s
                FOR UPDATE
            """, (idreserva, current_user.id))
        reserva = cursor.fetchone()
        if not reserva:
            conexion.rollback()
            flash("La reserva no existe o no tienes permiso para cancelarla", "warning")
            return redirect(url_for('reservas'))
        if reserva['estado'] == 0:
            conexion.rollback()
            flash("La reserva ya está cancelada", "warning")
            return redirect(url_for('reservas'))
        cursor.execute("""
            UPDATE reservas
            SET estado = 0
            WHERE idreserva = %s
        """, (idreserva,))
        conexion.commit()
        flash("Reserva cancelada correctamente", "success")
    except mysql.connector.Error:
        if conexion:
            conexion.rollback()
        app.logger.exception("Error al cancelar reserva")
        flash("Ocurrió un error al cancelar la reserva", "danger")
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None and conexion.is_connected():
            conexion.close()
    return redirect(url_for('reservas'))

if __name__ == '__main__':
    app.run(debug=True)
