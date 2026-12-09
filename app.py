import os
from datetime import datetime, date, timedelta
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


def jueves_de_semana(fecha_obj):
    dias_desde_jueves = (fecha_obj.weekday() - 3) % 7
    return fecha_obj - timedelta(days=dias_desde_jueves)


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Debes iniciar sesion para entrar.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def lider_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session or session.get("rol") != "Lider":
            flash("Acceso restringido: Solo el Lider de Turno puede realizar esta accion.", "danger")
            return redirect(url_for("dashboard"))
        return f(*args, **kwargs)
    return decorated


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
    flash("Plantilla operativa oficial cargada (15 participantes, clave: 123456).", "success")
    return redirect(url_for("login"))


@app.route("/")
def index():
    return redirect(url_for("dashboard"))
@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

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
        else:
            flash("Numero de empleado o contrasena incorrectos.", "danger")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
def dashboard():
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    cur.execute("SELECT * FROM concursos WHERE estado = 'Activo' LIMIT 1")
    concurso = cur.fetchone()

    hoy = hoy_mexico()
    dias_restantes = (concurso["fecha_fin"] - hoy).days if concurso else 0
    semana_actual_inicio = jueves_de_semana(hoy)

    cur.execute("SELECT DISTINCT fecha FROM jornadas WHERE id_concurso = %s", (concurso["id_concurso"],))
    fechas_db = [row["fecha"] for row in cur.fetchall()]

    jueves_set = {semana_actual_inicio}
    for f in fechas_db:
        jueves_set.add(jueves_de_semana(f))

    semanas_disponibles = []
    for j_inicio in sorted(jueves_set, reverse=True):
        m_fin = j_inicio + timedelta(days=6)
        num_sem = m_fin.isocalendar()[1] - 1
        es_actual = (j_inicio == semana_actual_inicio)
        etiqueta = f"Semana {num_sem} ({j_inicio.strftime('%d/%m')} - {m_fin.strftime('%d/%m')})"
        if es_actual:
            etiqueta += " - Actual"
        semanas_disponibles.append({
            "valor": str(j_inicio),
            "etiqueta": etiqueta,
            "es_actual": es_actual
        })

    semana_param = request.args.get("semana")
    inicio_seleccionado = semana_actual_inicio
    if semana_param:
        try:
            inicio_seleccionado = date.fromisoformat(semana_param)
        except ValueError:
            inicio_seleccionado = semana_actual_inicio

    fin_seleccionado = inicio_seleccionado + timedelta(days=6)
    es_semana_actual = (inicio_seleccionado == semana_actual_inicio)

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
    """, (concurso["id_concurso"], inicio_seleccionado, fin_seleccionado))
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

    dias_disponibles = sorted(fechas_db, reverse=True)
    if hoy not in dias_disponibles:
        dias_disponibles.insert(0, hoy)

    dia_param = request.args.get("dia")
    dia_seleccionado = hoy
    if dia_param:
        try:
            dia_seleccionado = date.fromisoformat(dia_param)
        except ValueError:
            dia_seleccionado = hoy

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
    total_ventas_dia = sum(r["ventas_dia"] for r in ranking_dia)

    cur.execute("""
        SELECT COALESCE(SUM(asistencia_total), 0) AS asistencia
        FROM jornadas WHERE id_concurso = %s AND fecha BETWEEN %s AND %s
    """, (concurso["id_concurso"], inicio_seleccionado, fin_seleccionado))
    asistencia = cur.fetchone()["asistencia"]

    total_ventas_semana = sum(r["ventas_semana"] for r in ranking_semanal)
    total_ventas_general = sum(r["ventas_totales"] for r in ranking_general)
    conversion = round((total_ventas_semana / asistencia) * 100, 2) if asistencia > 0 else 0

    cur.execute("""
        SELECT rs.*, u.nombre AS ganador 
        FROM recompensas_semanales rs
        JOIN usuarios u ON rs.id_usuario_ganador = u.id_usuario
        ORDER BY rs.fecha_cierre DESC LIMIT 10
    """)
    historial_premios = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        "dashboard.html",
        concurso=concurso,
        dias_restantes=max(0, dias_restantes),
        ranking=ranking_semanal,
        ranking_general=ranking_general,
        total_ventas=total_ventas_semana,
        total_general=total_ventas_general,
        asistencia=asistencia,
        conversion=conversion,
        historial_premios=historial_premios,
        semanas_disponibles=semanas_disponibles,
        semana_seleccionada=str(inicio_seleccionado),
        es_semana_actual=es_semana_actual,
        ranking_dia=ranking_dia,
        total_dia=total_ventas_dia,
        fecha_corte=str(dia_seleccionado),
        dias_disponibles=[str(d) for d in dias_disponibles],
        dia_seleccionado=str(dia_seleccionado)
    )


@app.route("/capturar", methods=["GET", "POST"])
@lider_required
def capturar():
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    cur.execute("SELECT * FROM concursos WHERE estado = 'Activo' LIMIT 1")
    concurso = cur.fetchone()

    cur.execute("SELECT id_usuario, nombre, empleado_num FROM usuarios WHERE activo = 1 ORDER BY nombre ASC")
    empleados = cur.fetchall()

    hoy_str = str(hoy_mexico())

    if request.method == "POST" and concurso:
        fecha_op = request.form.get("fecha", hoy_str)
        asistencia = int(request.form.get("asistencia", 1))

        cur.execute("""
            INSERT INTO jornadas (id_concurso, fecha, asistencia_total)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE asistencia_total = VALUES(asistencia_total)
        """, (concurso["id_concurso"], fecha_op, asistencia))
        conn.commit()

        cur.execute("SELECT id_jornada FROM jornadas WHERE id_concurso = %s AND fecha = %s",
                    (concurso["id_concurso"], fecha_op))
        id_jornada = cur.fetchone()["id_jornada"]

        cur.execute("DELETE FROM registros_venta WHERE id_jornada = %s", (id_jornada,))

        for emp in empleados:
            uid = emp["id_usuario"]
            if request.form.get(f"turno_{uid}") == "1":
                ventas = int(request.form.get(f"ventas_{uid}", 0))
                cur.execute("""
                    INSERT INTO registros_venta (id_jornada, id_usuario, cantidad_vendida)
                    VALUES (%s, %s, %s)
                """, (id_jornada, uid, ventas))

        conn.commit()
        flash("Corte del dia guardado correctamente.", "success")
        return redirect(url_for("dashboard"))

    cur.close()
    conn.close()
    return render_template("capturar.html", concurso=concurso, empleados=empleados, hoy=hoy_str)


@app.route("/premiar-semana", methods=["POST"])
@lider_required
def premiar_semana():
    hoy = hoy_mexico()
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    cur.execute("SELECT * FROM concursos WHERE estado = 'Activo' LIMIT 1")
    concurso = cur.fetchone()

    semana_param = request.form.get("semana_inicio")
    if semana_param:
        inicio_semana = date.fromisoformat(semana_param)
    else:
        inicio_semana = jueves_de_semana(hoy)
    fin_semana = inicio_semana + timedelta(days=6)

    etiqueta = request.form.get("etiqueta_semana", f"Semana {fin_semana.isocalendar()[1] - 1}")

    cur.execute("""
        SELECT u.id_usuario, u.nombre, COALESCE(SUM(rv.cantidad_vendida), 0) AS ventas_semana
        FROM usuarios u
        JOIN registros_venta rv ON u.id_usuario = rv.id_usuario
        JOIN jornadas j ON rv.id_jornada = j.id_jornada
        WHERE j.id_concurso = %s AND j.fecha BETWEEN %s AND %s
        GROUP BY u.id_usuario, u.nombre
        ORDER BY ventas_semana DESC LIMIT 1
    """, (concurso["id_concurso"], inicio_semana, fin_semana))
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
        flash(f"Premio semanal otorgado a {ganador['nombre']} con {ganador['ventas_semana']} ventas!", "success")
    else:
        flash("Aun no hay ventas registradas en esa semana para premiar.", "warning")

    cur.close()
    conn.close()
    return redirect(url_for("dashboard", semana=str(inicio_semana)))


@app.route("/usuarios", methods=["GET", "POST"])
@lider_required
def usuarios():
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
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
                flash("Ese numero de empleado ya existe.", "danger")

    cur.execute("""
        SELECT u.*, r.nombre_rol FROM usuarios u
        JOIN roles r ON u.id_rol = r.id_rol ORDER BY u.id_rol ASC, u.nombre ASC
    """)
    lista = cur.fetchall()
    cur.close()
    conn.close()
    return render_template("usuarios.html", usuarios=lista)


if __name__ == "__main__":
    app.run(debug=True, port=5000)