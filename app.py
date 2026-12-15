import os
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "clave_secreta_ego_sales_2026")

DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "port": int(os.environ.get("DB_PORT", 3306)),
    "user": os.environ.get("DB_USER", "root"),
    "password": os.environ.get("DB_PASSWORD", "123456"),
    "database": os.environ.get("DB_NAME", "ego_sales_db"),
}

if os.environ.get("DB_HOST"):
    DB_CONFIG["ssl_disabled"] = False


def get_db():
    return mysql.connector.connect(**DB_CONFIG)


def hoy_mexico():
    return datetime.now(ZoneInfo("America/Mexico_City")).date()


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def lider_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        if session.get("rol") != "Lider":
            flash("Acceso restringido: se requiere perfil Administrador.", "danger")
            return redirect(url_for("dashboard"))
        return f(*args, **kwargs)
    return decorated


@app.route("/")
def index():
    return redirect(url_for("dashboard"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        empleado_num = request.form.get("empleado_num", "").strip()
        password = request.form.get("password", "")

        conn = get_db()
        cur = conn.cursor(dictionary=True)
        cur.execute("""
            SELECT u.*, r.nombre_rol 
            FROM usuarios u
            JOIN roles r ON u.id_rol = r.id_rol
            WHERE u.empleado_num = %s AND u.activo = 1
        """, (empleado_num,))
        user = cur.fetchone()
        cur.close()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id_usuario"]
            session["nombre"] = user["nombre"]
            session["rol"] = user["nombre_rol"]
            return redirect(url_for("dashboard"))

        flash("NÃƒÂºmero de empleado o contraseÃƒÂ±a incorrectos.", "danger")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("dashboard"))


@app.route("/seed-equipo")
def seed_equipo():
    conn = get_db()
    cur = conn.cursor()
    pw = generate_password_hash("123456")
    equipo = [
        ("MANUEL SILVA", "362154", pw, 1),
        ("DANIELA CUELLAR", "324508", pw, 2),
        ("ALFREDO MALDONADO", "362603", pw, 2),
        ("HANNIA LUCERO", "362153", pw, 2),
        ("JESUS EMILIO FLORES", "361731", pw, 2),
        ("RODRIGO AGUSTIN RAMIREZ", "268857", pw, 2),
        ("ALEXA VAZQUEZ", "356880", pw, 2),
        ("KARLA SOFIA RIVAS", "351950", pw, 2),
        ("OSCAR AXEL GALLARDO", "363813", pw, 2),
        ("ENRIQUE MORA", "361069", pw, 2),
        ("DIEGO ROBERTO ILLESCAS", "296847", pw, 2),
        ("MONICA YAMILE CABRERA", "333932", pw, 2),
        ("ALEX ABDIEL RUANO", "323398", pw, 2),
        ("MARIA FERNANDA MENDEZ", "337306", pw, 2),
        ("LESLI MICHEL LOPEZ", "361777", pw, 2),
    ]
    for nombre, num, p_hash, rol in equipo:
        cur.execute("""
            INSERT IGNORE INTO usuarios (nombre, empleado_num, password_hash, id_rol)
            VALUES (%s, %s, %s, %s)
        """, (nombre, num, p_hash, rol))
    conn.commit()
    cur.close()
    conn.close()
    flash("Plantilla operativa oficial cargada (15 participantes).", "success")
    return redirect(url_for("login"))


@app.route("/dashboard")
def dashboard():
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    cur.execute("""
        SELECT * FROM concursos 
        ORDER BY FIELD(estado, 'Activo', 'Finalizado'), fecha_inicio DESC
    """)
    todos_concursos = cur.fetchall()

    concurso_id_param = request.args.get("concurso_id", type=int)
    concurso = None
    if todos_concursos:
        if concurso_id_param:
            concurso = next((c for c in todos_concursos if c["id_concurso"] == concurso_id_param), todos_concursos[0])
        else:
            concurso = todos_concursos[0]

    hoy = hoy_mexico()
    dias_restantes = max(0, (concurso["fecha_fin"] - hoy).days) if concurso and concurso["estado"] == "Activo" else 0

    dias_desde_jueves = (hoy.weekday() - 3) % 7
    semana_actual_inicio = hoy - timedelta(days=dias_desde_jueves)

    semanas_disponibles = []
    fechas_db = []

    if concurso:
        cur.execute("SELECT DISTINCT fecha FROM jornadas WHERE id_concurso = %s ORDER BY fecha DESC", (concurso["id_concurso"],))
        fechas_db = [row["fecha"] for row in cur.fetchall()]

        inicios_set = {semana_actual_inicio} if concurso["estado"] == "Activo" else set()
        for f in fechas_db:
            diff_j = (f.weekday() - 3) % 7
            inicios_set.add(f - timedelta(days=diff_j))

        if not inicios_set:
            diff_c = (concurso["fecha_inicio"].weekday() - 3) % 7
            inicios_set.add(concurso["fecha_inicio"] - timedelta(days=diff_c))

        for ini in sorted(inicios_set, reverse=True):
            fin = ini + timedelta(days=6)
            etiqueta = f"Semana {ini.isocalendar()[1]} ({ini.strftime('%d/%m')} - {fin.strftime('%d/%m')})"
            if ini == semana_actual_inicio and concurso["estado"] == "Activo":
                etiqueta += " â€¢ Actual"
            semanas_disponibles.append({"valor": ini.isoformat(), "etiqueta": etiqueta})

    semana_param = request.args.get("semana")
    if semana_param and any(s["valor"] == semana_param for s in semanas_disponibles):
        semana_seleccionada = semana_param
    elif semanas_disponibles:
        semana_seleccionada = semanas_disponibles[0]["valor"]
    else:
        semana_seleccionada = semana_actual_inicio.isoformat()

    ini_sel = date.fromisoformat(semana_seleccionada)
    fin_sel = ini_sel + timedelta(days=6)

    dias_disponibles = sorted(fechas_db, reverse=True)
    if concurso and concurso["estado"] == "Activo" and hoy not in dias_disponibles:
        dias_disponibles.insert(0, hoy)
    elif not dias_disponibles and concurso:
        dias_disponibles = [concurso["fecha_inicio"]]

    dia_param = request.args.get("dia")
    dia_seleccionado = dias_disponibles[0] if dias_disponibles else hoy
    if dia_param:
        try:
            parsed_dia = date.fromisoformat(dia_param)
            if parsed_dia in dias_disponibles:
                dia_seleccionado = parsed_dia
        except ValueError:
            pass

    ranking_semanal = []
    ranking_general = []
    ranking_dia = []
    historial_premios = []
    total_ventas_semana = 0
    total_general = 0
    total_ventas_dia = 0
    asistencia = 0
    conversion = 0

    if concurso:
        cur.execute("""
            SELECT u.id_usuario, u.nombre, COALESCE(SUM(rv.cantidad_vendida), 0) AS ventas_semana
            FROM usuarios u
            LEFT JOIN (
                SELECT rv.id_usuario, rv.cantidad_vendida
                FROM registros_venta rv
                JOIN jornadas j ON rv.id_jornada = j.id_jornada
                WHERE j.id_concurso = %s AND j.fecha BETWEEN %s AND %s
            ) rv ON u.id_usuario = rv.id_usuario
            WHERE u.activo = 1
            GROUP BY u.id_usuario, u.nombre
            ORDER BY ventas_semana DESC, u.nombre ASC
        """, (concurso["id_concurso"], ini_sel, fin_sel))
        ranking_semanal = cur.fetchall()

        cur.execute("""
            SELECT u.id_usuario, u.nombre, COALESCE(SUM(rv.cantidad_vendida), 0) AS ventas_totales
            FROM usuarios u
            LEFT JOIN (
                SELECT rv.id_usuario, rv.cantidad_vendida
                FROM registros_venta rv
                JOIN jornadas j ON rv.id_jornada = j.id_jornada
                WHERE j.id_concurso = %s
            ) rv ON u.id_usuario = rv.id_usuario
            WHERE u.activo = 1
            GROUP BY u.id_usuario, u.nombre
            ORDER BY ventas_totales DESC, u.nombre ASC
        """, (concurso["id_concurso"],))
        ranking_general = cur.fetchall()

        cur.execute("""
            SELECT 
                u.id_usuario, 
                u.nombre, 
                COALESCE(SUM(rv.cantidad_vendida), 0) AS ventas_dia,
                CASE WHEN COUNT(rv.id_usuario) > 0 THEN 1 ELSE 0 END AS tuvo_turno
            FROM usuarios u
            LEFT JOIN (
                SELECT rv.id_usuario, rv.cantidad_vendida
                FROM registros_venta rv
                JOIN jornadas j ON rv.id_jornada = j.id_jornada
                WHERE j.id_concurso = %s AND j.fecha = %s
            ) rv ON u.id_usuario = rv.id_usuario
            WHERE u.activo = 1
            GROUP BY u.id_usuario, u.nombre
            ORDER BY ventas_dia DESC, tuvo_turno DESC, u.nombre ASC
        """, (concurso["id_concurso"], dia_seleccionado))
        ranking_dia = cur.fetchall()

        cur.execute("""
            SELECT COALESCE(SUM(asistencia_total), 0) AS asistencia
            FROM jornadas WHERE id_concurso = %s AND fecha BETWEEN %s AND %s
        """, (concurso["id_concurso"], ini_sel, fin_sel))
        asistencia = cur.fetchone()["asistencia"]

        total_ventas_semana = sum(r["ventas_semana"] for r in ranking_semanal)
        total_general = sum(g["ventas_totales"] for g in ranking_general)
        total_ventas_dia = sum(d["ventas_dia"] for d in ranking_dia)
        conversion = round((total_ventas_semana / asistencia) * 100, 2) if asistencia > 0 else 0

        cur.execute("""
            SELECT rs.*, u.nombre AS ganador 
            FROM recompensas_semanales rs
            JOIN usuarios u ON rs.id_usuario_ganador = u.id_usuario
            WHERE rs.id_concurso = %s
            ORDER BY rs.fecha_cierre DESC
        """, (concurso["id_concurso"],))
        historial_premios = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        "dashboard.html",
        todos_concursos=todos_concursos,
        concurso=concurso,
        dias_restantes=dias_restantes,
        semanas_disponibles=semanas_disponibles,
        semana_seleccionada=semana_seleccionada,
        ranking=ranking_semanal,
        ranking_general=ranking_general,
        ranking_dia=ranking_dia,
        total_ventas=total_ventas_semana,
        total_general=total_general,
        total_dia=total_ventas_dia,
        fecha_corte=str(dia_seleccionado),
        dias_disponibles=[str(d) for d in dias_disponibles],
        dia_seleccionado=str(dia_seleccionado),
        asistencia=asistencia,
        conversion=conversion,
        historial_premios=historial_premios
    )


@app.route("/concursos/renombrar", methods=["POST"])
@lider_required
def renombrar_concurso():
    concurso_id = request.form.get("concurso_id", type=int)
    nuevo_nombre = request.form.get("nuevo_nombre", "").strip()

    if not concurso_id or not nuevo_nombre:
        flash("Escribe un nombre vÃ¡lido para el concurso.", "danger")
        return redirect(url_for("dashboard"))

    conn = get_db()
    cur = conn.cursor()
    cur.execute("UPDATE concursos SET titulo = %s WHERE id_concurso = %s", (nuevo_nombre, concurso_id))
    conn.commit()
    cur.close()
    conn.close()

    flash(f"Nombre actualizado a '{nuevo_nombre}'.", "success")
    return redirect(url_for("dashboard", concurso_id=concurso_id))


@app.route("/concursos/nuevo", methods=["POST"])
@lider_required
def crear_concurso():
    nombre = request.form.get("nombre", "").strip()
    producto_meta = request.form.get("producto_meta", "").strip()
    fecha_inicio = request.form.get("fecha_inicio")
    fecha_fin = request.form.get("fecha_fin")
    recompensa_semanal = request.form.get("recompensa_semanal", "").strip()
    marcar_activo = request.form.get("marcar_activo") == "1"

    if not nombre or not fecha_inicio or not fecha_fin or not recompensa_semanal:
        flash("Completa todos los campos obligatorios del concurso.", "danger")
        return redirect(url_for("dashboard"))

    conn = get_db()
    cur = conn.cursor()

    cerrar_anteriores = request.form.get("cerrar_anteriores") == "1"
    if marcar_activo and cerrar_anteriores:
        cur.execute("UPDATE concursos SET estado = 'Finalizado' WHERE estado = 'Activo'")

    estado_nuevo = "Activo" if marcar_activo else "Finalizado"

    cur.execute("SHOW COLUMNS FROM concursos LIKE 'producto_meta'")
    tiene_producto = cur.fetchone() is not None

    if tiene_producto:
        cur.execute("""
            INSERT INTO concursos (titulo, producto_meta, precio_promo, fecha_inicio, fecha_fin, recompensa_semanal, estado)
            VALUES (%s, %s, 59.00, %s, %s, %s, %s)
        """, (nombre, producto_meta, fecha_inicio, fecha_fin, recompensa_semanal, estado_nuevo))
    else:
        cur.execute("""
            INSERT INTO concursos (titulo, producto_meta, precio_promo, fecha_inicio, fecha_fin, recompensa_semanal, estado)
            VALUES (%s, %s, %s, %s, %s)
        """, (nombre, producto_meta, fecha_inicio, fecha_fin, recompensa_semanal, estado_nuevo))

    nuevo_id = cur.lastrowid
    conn.commit()
    cur.close()
    conn.close()

    flash(f"Concurso '{nombre}' creado correctamente.", "success")
    return redirect(url_for("dashboard", concurso_id=nuevo_id))


@app.route("/capturar", methods=["GET", "POST"])
@lider_required
def capturar():
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    cur.execute("SELECT id_concurso, titulo, producto_meta, estado FROM concursos ORDER BY FIELD(estado, 'Activo', 'Finalizado'), id_concurso DESC")
    concursos_lista = cur.fetchall()

    if not concursos_lista:
        cur.close()
        conn.close()
        flash("No hay concursos registrados.", "danger")
        return redirect(url_for("dashboard"))

    concurso_id_sel = request.values.get("concurso_id", type=int) or concursos_lista[0]["id_concurso"]
    concurso = next((c for c in concursos_lista if c["id_concurso"] == concurso_id_sel), concursos_lista[0])

    if request.method == "POST":
        fecha = request.form.get("fecha")
        asistencia = int(request.form.get("asistencia", 0))

        cur.execute("""
            INSERT INTO jornadas (id_concurso, fecha, asistencia_total)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE asistencia_total = VALUES(asistencia_total)
        """, (concurso["id_concurso"], fecha, asistencia))
        conn.commit()

        cur.execute("SELECT id_jornada FROM jornadas WHERE id_concurso = %s AND fecha = %s",
                    (concurso["id_concurso"], fecha))
        id_jornada = cur.fetchone()["id_jornada"]

        cur.execute("DELETE FROM registros_venta WHERE id_jornada = %s", (id_jornada,))

        cur.execute("SELECT id_usuario FROM usuarios WHERE activo = 1")
        empleados = cur.fetchall()

        for emp in empleados:
            uid = emp["id_usuario"]
            tuvo_turno = request.form.get(f"turno_{uid}") == "1"
            ventas = int(request.form.get(f"ventas_{uid}", 0) or 0)

            if tuvo_turno or ventas > 0:
                cur.execute("""
                    INSERT INTO registros_venta (id_jornada, id_usuario, cantidad_vendida)
                    VALUES (%s, %s, %s)
                """, (id_jornada, uid, ventas))

        conn.commit()
        cur.close()
        conn.close()
        flash(f"Corte diario guardado en '{concurso['titulo']}'.", "success")
        return redirect(url_for("dashboard", concurso_id=concurso["id_concurso"]))

    cur.execute("SELECT id_usuario, nombre, empleado_num FROM usuarios WHERE activo = 1 ORDER BY nombre ASC")
    empleados = cur.fetchall()
    cur.close()
    conn.close()
    return render_template(
        "capturar.html",
        empleados=empleados,
        hoy=str(hoy_mexico()),
        concursos_lista=concursos_lista,
        concurso_seleccionado=concurso
    )


@app.route("/premiar-semana", methods=["POST"])
@lider_required
def premiar_semana():
    etiqueta = request.form.get("etiqueta_semana", "").strip()
    semana_inicio_str = request.form.get("semana_inicio")
    concurso_id = request.form.get("concurso_id", type=int)

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    if concurso_id:
        cur.execute("SELECT * FROM concursos WHERE id_concurso = %s", (concurso_id,))
    else:
        cur.execute("SELECT * FROM concursos WHERE estado = 'Activo' LIMIT 1")
    concurso = cur.fetchone()

    ini_sel = date.fromisoformat(semana_inicio_str) if semana_inicio_str else hoy_mexico()
    fin_sel = ini_sel + timedelta(days=6)

    cur.execute("""
        SELECT u.id_usuario, u.nombre, COALESCE(SUM(rv.cantidad_vendida), 0) AS ventas_semana
        FROM usuarios u
        JOIN registros_venta rv ON u.id_usuario = rv.id_usuario
        JOIN jornadas j ON rv.id_jornada = j.id_jornada
        WHERE j.id_concurso = %s AND j.fecha BETWEEN %s AND %s
        GROUP BY u.id_usuario, u.nombre
        ORDER BY ventas_semana DESC LIMIT 1
    """, (concurso["id_concurso"], ini_sel, fin_sel))
    ganador = cur.fetchone()

    if ganador and ganador["ventas_semana"] > 0:
        cur.execute("""
            INSERT INTO recompensas_semanales 
            (id_concurso, etiqueta_semana, id_usuario_ganador, ventas_semana, premio_otorgado)
            VALUES (%s, %s, %s, %s, %s)
        """, (
            concurso["id_concurso"],
            etiqueta,
            ganador["id_usuario"],
            ganador["ventas_semana"],
            concurso["recompensa_semanal"]
        ))
        conn.commit()
        flash(f"Premio semanal otorgado a {ganador['nombre']} ({ganador['ventas_semana']} uds).", "success")
    else:
        flash("No hay ventas registradas en esa semana para otorgar premio.", "warning")

    cur.close()
    conn.close()
    return redirect(url_for("dashboard", concurso_id=concurso["id_concurso"], semana=semana_inicio_str))


@app.route("/usuarios", methods=["GET", "POST"])
@lider_required
def usuarios():
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip().upper()
        empleado_num = request.form.get("empleado_num", "").strip()
        password = request.form.get("password", "123456")
        id_rol = int(request.form.get("id_rol", 2))

        if nombre and empleado_num:
            try:
                cur.execute("""
                    INSERT INTO usuarios (nombre, empleado_num, password_hash, id_rol)
                    VALUES (%s, %s, %s, %s)
                """, (nombre, empleado_num, generate_password_hash(password), id_rol))
                conn.commit()
                flash(f"Integrante {nombre} registrado.", "success")
            except mysql.connector.Error:
                flash("Ese nÃƒÂºmero de empleado ya existe.", "danger")

    cur.execute("""
        SELECT u.*, r.nombre_rol FROM usuarios u
        JOIN roles r ON u.id_rol = r.id_rol
        WHERE u.activo = 1
        ORDER BY u.id_rol ASC, u.nombre ASC
    """)
    lista = cur.fetchall()
    cur.close()
    conn.close()
    return render_template("usuarios.html", usuarios=lista)



@app.route("/usuarios/alta-rapida", methods=["POST"])
def alta_rapida_usuario():
    if session.get("rol") not in ("Admin", "Lider"):
        return {"ok": False, "error": "No autorizado"}, 403
    data = request.get_json(silent=True) or {}
    nombre = (data.get("nombre") or "").strip().upper()
    ps = (data.get("ps") or "").strip() or f"TMP{int(datetime.now().timestamp()) % 100000}"
    if not nombre:
        return {"ok": False, "error": "Nombre requerido"}, 400

    conn = get_db()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT id_usuario FROM usuarios WHERE UPPER(nombre) = %s", (nombre,))
    existente = cur.fetchone()
    if existente:
        cur.execute("UPDATE usuarios SET activo = 1 WHERE id_usuario = %s", (existente["id_usuario"],))
        uid = existente["id_usuario"]
    else:
        cur.execute(
            "INSERT INTO usuarios (numero_ps, nombre, rol, activo) VALUES (%s, %s, 'Staff', 1)",
            (ps, nombre)
        )
        uid = cur.lastrowid
    conn.commit()
    cur.close()
    conn.close()
    return {"ok": True, "id_usuario": uid, "nombre": nombre, "ps": ps}

if __name__ == '__main__':
    app.run(debug=True, port=5000)