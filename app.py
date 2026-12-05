import hmac
import logging
import os
import re
import uuid
from functools import wraps
from secrets import token_hex

import mysql.connector
from flask import (Flask, abort, g, redirect, render_template, request,
                   send_from_directory, session, url_for)
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from conexion import obtener_conexion
from directorio import DIRECTORIO, VIOLENCIAS, sugerir

log = logging.getLogger("centinela")
logging.basicConfig(level=logging.INFO)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or token_hex(32)
app.config.update(MAX_CONTENT_LENGTH=15 * 1024 * 1024, SESSION_COOKIE_SAMESITE="Lax")

UPLOAD_DIR = os.path.join(app.root_path, "evidencias_privadas")
os.makedirs(UPLOAD_DIR, exist_ok=True)
EXTENSIONES = {"png", "jpg", "jpeg", "gif", "webp", "pdf", "mp4", "mp3", "txt", "doc", "docx"}

TIPOS = VIOLENCIAS
ESTADOS = ["Pendiente", "En proceso", "Concluido"]
RIESGOS = ["Bajo", "Medio", "Alto"]
NIVELES = [
    "Señales leves", "Control", "Desprecio y exclusión", "Presión y vigilancia",
    "Daño y chantaje", "Violencia grave", "Riesgo extremo"
]
PERSONAL = ("orientador", "admin")


def consulta(sql, datos=(), fetch=None):
    con = obtener_conexion()
    try:
        cur = con.cursor(dictionary=True)
        cur.execute(sql, datos)
        if fetch == "uno":
            return cur.fetchone()
        if fetch == "todos":
            return cur.fetchall()
        con.commit()
        return cur.lastrowid
    finally:
        con.close()


def campo(nombre, obligatorio=True, max_len=2000):
    valor = (request.form.get(nombre) or "").strip()
    if obligatorio and not valor:
        abort(400, f"Falta completar el campo «{nombre.replace('_', ' ')}».")
    return valor[:max_len]


def entero(nombre, minimo, maximo, obligatorio=True):
    crudo = campo(nombre, obligatorio)
    if not crudo:
        return None
    try:
        n = int(crudo)
    except ValueError:
        abort(400, f"El campo «{nombre}» debe ser un número.")
    if not minimo <= n <= maximo:
        abort(400, f"El campo «{nombre}» debe estar entre {minimo} y {maximo}.")
    return n


def opcion(nombre, validas):
    valor = campo(nombre)
    if valor not in validas:
        abort(400, f"Valor no válido en «{nombre}».")
    return valor


def correo_valido(correo):
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", correo):
        abort(400, "Escribe un correo válido.")
    return correo


def folio_a_id(folio):
    folio = (folio or "").strip().upper()
    if not folio:
        return None
    fila = consulta("SELECT id FROM reporte WHERE folio=%s", (folio,), "uno")
    if not fila:
        abort(400, "El folio no existe. Revísalo o déjalo en blanco.")
    return fila["id"]


def calcular_riesgo(tipo, nivel):
    r = 1 if tipo in ("Física", "Sexual", "Violencia de género") else 0
    if nivel:
        r = max(r, 2 if nivel >= 6 else 1 if nivel >= 4 else 0)
    return RIESGOS[r]


def registrar(reporte_id, tipo, detalle, usuario_id=None):
    consulta(
        "INSERT INTO bitacora (reporte_id, usuario_id, tipo, detalle) VALUES (%s,%s,%s,%s)",
        (reporte_id, usuario_id, tipo, detalle),
    )


def usuario_personal(admin=False):
    uid = session.get("uid")
    if not uid:
        return None
    u = consulta("SELECT id, nombre, rol, aprobado FROM usuarios WHERE id=%s", (uid,), "uno")
    permitidos = ("admin",) if admin else PERSONAL
    return u if u and u["aprobado"] and u["rol"] in permitidos else None


def _requiere(admin):
    def deco(vista):
        @wraps(vista)
        def envoltura(*args, **kwargs):
            if "uid" not in session:
                return redirect(url_for("personal_login"))
            g.usuario = usuario_personal(admin)
            if not g.usuario:
                abort(403, "No tienes permiso para ver esta página.")
            return vista(*args, **kwargs)
        return envoltura
    return deco


personal_requerido = _requiere(False)
admin_requerido = _requiere(True)


@app.context_processor
def inyectar_csrf():
    if "csrf" not in session:
        session["csrf"] = token_hex(16)
    return {"csrf_token": lambda: session["csrf"]}


@app.before_request
def verificar_csrf():
    if request.method == "POST":
        if not hmac.compare_digest(request.form.get("csrf_token", ""), session.get("csrf", "")):
            abort(400, "La sesión del formulario expiró. Recarga la página e inténtalo de nuevo.")


@app.errorhandler(Exception)
def manejar_error(e):
    if isinstance(e, HTTPException):
        return render_template("error.html", codigo=e.code, mensaje=e.description), e.code
    if isinstance(e, mysql.connector.Error):
        log.exception("Error de base de datos")
        return render_template("error.html", codigo=500, mensaje=f"Error de base de datos: {e.msg}"), 500
    log.exception("Error no controlado")
    return render_template("error.html", codigo=500, mensaje="Ocurrió un problema inesperado."), 500


# ---------- Páginas ----------
@app.route("/")
def inicio():
    return render_template("index.html")


@app.route("/investigacion")
def investigacion():
    return render_template("investigacion.html")


@app.route("/infografia")
def infografia():
    return render_template("infografia.html")


@app.route("/violentometro")
def violentometro():
    return render_template("violentometro.html", directorio=DIRECTORIO)


@app.route("/violencia")
def violencia():
    return render_template("tipos-violencia.html")


@app.route("/directorio")
def directorio():
    return render_template("directorio.html", directorio=DIRECTORIO)


@app.route("/instituciones")
def instituciones():
    return render_template("instituciones.html")


@app.route("/contacto")
def contacto():
    return render_template("contacto.html")


@app.route("/contacto_emergencia")
def contacto_emergencia():
    return render_template("contacto_emergencia.html")


@app.route("/ubicacion")
def ubicacion():
    return render_template("ubicacion.html")


@app.route("/seguimiento")
def seguimiento():
    return render_template("seguimiento.html")


@app.route("/privacidad")
def privacidad():
    return render_template("privacidad.html")


# ---------- Reporte unificado (Caso + Datos del denunciante + Evidencias) ----------
@app.route("/reportar")
def reportar():
    return render_template("reportar.html", tipos=TIPOS, niveles=NIVELES)


@app.route("/guardar", methods=["POST"])
def guardar():
    if not request.form.get("acepto"):
        abort(400, "Debes aceptar el aviso de privacidad.")

    anonimo = bool(request.form.get("anonimo"))
    nombre = "Anónimo" if anonimo else campo("nombre")
    ap_pat = None if anonimo else campo("apellido_paterno", False, 100)
    ap_mat = None if anonimo else campo("apellido_materno", False, 100)
    edad = None if anonimo else entero("edad", 5, 99, obligatorio=False)
    sexo = None if anonimo else campo("sexo", False, 30)
    telefono = None if anonimo else campo("telefono", False, 30)
    correo_c = None if anonimo else campo("correo_contacto", False, 200)
    ocupacion = None if anonimo else campo("ocupacion", False, 100)

    institucion = campo("institucion")
    tipo = opcion("tipo", TIPOS)
    descripcion = campo("descripcion", max_len=5000)
    nivel = entero("nivel", 1, 7, obligatorio=False)

    folio = "CD-" + uuid.uuid4().hex[:8].upper()
    riesgo = calcular_riesgo(tipo, nivel)
    uid = session.get("uid")

    rid = consulta(
        """INSERT INTO reporte
           (folio, usuario_id, nombre, apellido_paterno, apellido_materno, edad, sexo, telefono,
            correo_contacto, ocupacion, institucion, tipo_violencia, descripcion, nivel_violentometro, riesgo)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (folio, uid, nombre, ap_pat, ap_mat, edad, sexo, telefono, correo_c, ocupacion,
         institucion, tipo, descripcion, nivel, riesgo),
    )

    # Guardar automáticamente en la tabla de clasificación por tipo de violencia para el personal
    consulta(
        """INSERT INTO casos_por_tipo
           (reporte_id, folio, tipo_violencia, nombre_reportante, institucion, riesgo, estado)
           VALUES (%s,%s,%s,%s,%s,%s,'Pendiente')""",
        (rid, folio, tipo, nombre, institucion, riesgo),
    )

    registrar(rid, "canalizacion", "Sugerida automáticamente: " + "; ".join(d["nombre"] for d in sugerir(tipo, riesgo)))

    archivo = request.files.get("archivo")
    desc_evidencia = campo("descripcion_evidencia", False, 1000)
    if archivo and archivo.filename:
        original = secure_filename(archivo.filename)
        ext = original.rsplit(".", 1)[-1].lower() if "." in original else ""
        if ext not in EXTENSIONES:
            abort(400, "Tipo de archivo de evidencia no permitido.")
        guardado = f"{uuid.uuid4().hex}.{ext}"
        archivo.save(os.path.join(UPLOAD_DIR, guardado))
        consulta(
            """INSERT INTO evidencias (reporte_id, nombre_usuario, descripcion, archivo, archivo_original)
               VALUES (%s,%s,%s,%s,%s)""",
            (rid, nombre, desc_evidencia or "Evidencia adjunta al reporte inicial", guardado, original),
        )
        registrar(rid, "nota", f"Se adjuntó evidencia inicial: {original}")

    return render_template(
        "confirmacion.html",
        mensaje=f"Tu reporte y evidencias se registraron correctamente. Tu folio es {folio}. Ya fue enviado al personal y puedes consultar su avance en Estado del caso.",
    )


# ---------- Consultar estado del caso ----------
@app.route("/estado-caso")
def estado_caso():
    folio = (request.args.get("folio") or "").strip().upper()
    reporte = linea = evidencias = None
    mis_reportes = []
    if session.get("uid"):
        mis_reportes = consulta(
            "SELECT folio, tipo_violencia, estado, validado, leido, accion_tomada, canalizado, fecha_creacion FROM reporte WHERE usuario_id=%s ORDER BY id DESC",
            (session["uid"],),
            "todos",
        )
    if folio:
        reporte = consulta(
            "SELECT id, folio, tipo_violencia, institucion, riesgo, estado, validado, leido, accion_tomada, canalizado, fecha_creacion FROM reporte WHERE folio=%s",
            (folio,),
            "uno",
        )
        if reporte:
            linea = consulta(
                "SELECT tipo, detalle, fecha FROM bitacora WHERE reporte_id=%s AND tipo IN ('estado','validacion','canalizacion','aviso_usuario') ORDER BY id",
                (reporte["id"],),
                "todos",
            )
            evidencias = consulta(
                "SELECT archivo_original, descripcion, fecha FROM evidencias WHERE reporte_id=%s ORDER BY id DESC",
                (reporte["id"],),
                "todos",
            )
    return render_template("estado_caso.html", folio=folio, reporte=reporte, linea=linea, evidencias=evidencias, mis_reportes=mis_reportes)


# ---------- Formularios complementarios ----------
@app.route("/guardar_seguimiento", methods=["POST"])
def guardar_seguimiento():
    consulta(
        """INSERT INTO seguimiento (reporte_id, nombre_usuario, estado_caso, continua_problema,
           apoyo_recibido, ayuda_necesaria, comentarios) VALUES (%s,%s,%s,%s,%s,%s,%s)""",
        (folio_a_id(request.form.get("folio")), campo("nombre_usuario"),
         opcion("estado_caso", ["Mejoró", "Continúa igual", "Empeoró"]),
         opcion("continua_problema", ["Sí", "No", "A veces"]),
         opcion("apoyo_recibido", ["Sí", "No"]), campo("ayuda_necesaria"), campo("comentarios", False)),
    )
    return render_template("confirmacion.html", mensaje="Tu seguimiento y solicitud de apoyo fueron registrados.")


@app.route("/guardar_ubicacion", methods=["POST"])
def guardar_ubicacion():
    def coord(n, lim):
        try:
            v = float(request.form.get(n, ""))
            return v if -lim <= v <= lim else None
        except ValueError:
            return None
    consulta(
        """INSERT INTO ubicaciones (reporte_id, nombre_usuario, ubicacion, referencia, latitud, longitud)
           VALUES (%s,%s,%s,%s,%s,%s)""",
        (folio_a_id(request.form.get("folio")), campo("nombre_usuario"), campo("ubicacion"),
         campo("referencia"), coord("latitud", 90), coord("longitud", 180)),
    )
    return render_template("confirmacion.html", mensaje="La ubicación del incidente fue guardada correctamente.")


@app.route("/guardar_contacto_emergencia", methods=["POST"])
def guardar_contacto_emergencia():
    consulta(
        """INSERT INTO contacto_emergencia (nombre_usuario, nombre_contacto, parentesco, telefono, correo)
           VALUES (%s,%s,%s,%s,%s)""",
        (campo("nombre_usuario"), campo("nombre_contacto"), campo("parentesco"),
         campo("telefono", max_len=30), campo("correo", False)),
    )
    return render_template("confirmacion.html", mensaje="Tu contacto de emergencia fue guardado correctamente.")


# ---------- Login y Registro de Usuarios ----------
@app.route("/login")
def login():
    return render_template("login.html")


@app.route("/validar_login", methods=["POST"])
def validar_login():
    correo = correo_valido(campo("correo").lower())
    password = request.form.get("contraseña", "")
    u = consulta("SELECT id, nombre, rol, aprobado, password_hash FROM usuarios WHERE correo=%s", (correo,), "uno")
    if not u or not check_password_hash(u["password_hash"], password):
        abort(401, "Correo o contraseña incorrectos.")
    if u["rol"] in PERSONAL and not u["aprobado"]:
        abort(403, "Tu cuenta institucional aún está pendiente de aprobación.")
    session.clear()
    session.update(uid=u["id"], nombre=u["nombre"], rol=u["rol"])
    if u["rol"] in PERSONAL:
        return redirect(url_for("panel"))
    return redirect(url_for("inicio"))


@app.route("/registro")
def registro():
    return render_template("registro.html")


@app.route("/registrar", methods=["POST"])
def registrar_usuario():
    nombre = campo("nombre")
    correo = correo_valido(campo("correo").lower())
    password = request.form.get("contraseña", "")
    if len(password) < 6:
        abort(400, "La contraseña debe tener al menos 6 caracteres.")
    try:
        uid = consulta(
            "INSERT INTO usuarios (nombre, correo, password_hash, rol, aprobado) VALUES (%s,%s,%s,'alumno',1)",
            (nombre, correo, generate_password_hash(password)),
        )
    except mysql.connector.errors.IntegrityError:
        abort(400, "Ese correo ya está registrado.")
    session.clear()
    session.update(uid=uid, nombre=nombre, rol="alumno")
    return render_template("confirmacion.html", mensaje="Tu cuenta fue creada correctamente y tu sesión está activa.")


# ---------- Login y Registro de Personal / Administradores ----------
@app.route("/personal/login")
def personal_login():
    return render_template("personal_login.html")


@app.route("/personal/validar_login", methods=["POST"])
def personal_validar_login():
    correo = correo_valido(campo("correo").lower())
    password = request.form.get("contraseña", "")
    u = consulta("SELECT id, nombre, rol, aprobado, password_hash FROM usuarios WHERE correo=%s", (correo,), "uno")
    if not u or not check_password_hash(u["password_hash"], password) or u["rol"] not in PERSONAL:
        abort(401, "Credenciales de personal incorrectas.")
    if not u["aprobado"]:
        abort(403, "Tu cuenta de personal aún no ha sido aprobada por un administrador.")
    session.clear()
    session.update(uid=u["id"], nombre=u["nombre"], rol=u["rol"])
    return redirect(url_for("panel"))


@app.route("/personal/registro")
def personal_registro():
    return render_template("personal_registro.html")


@app.route("/personal/registrar", methods=["POST"])
def personal_registrar():
    codigo = os.environ.get("CODIGO_PERSONAL", "CENTINELA2026")
    if not hmac.compare_digest(request.form.get("codigo", "").encode(), codigo.encode()):
        abort(403, "Código institucional incorrecto.")
    correo = correo_valido(campo("correo").lower())
    password = request.form.get("contraseña", "")
    if len(password) < 8:
        abort(400, "La contraseña debe tener al menos 8 caracteres.")
    es_admin = correo == os.environ.get("ADMIN_EMAIL", "").strip().lower()
    try:
        consulta(
            "INSERT INTO usuarios (nombre, correo, password_hash, rol, aprobado) VALUES (%s,%s,%s,%s,%s)",
            (campo("nombre"), correo, generate_password_hash(password),
             "admin" if es_admin else "orientador", 1 if es_admin else 0),
        )
    except mysql.connector.errors.IntegrityError:
        abort(400, "Ese correo ya está registrado.")
    if es_admin:
        return render_template("confirmacion.html", mensaje="Cuenta de administrador creada y aprobada. Ya puedes iniciar sesión.")
    return render_template("confirmacion.html", mensaje="Solicitud enviada. Un administrador debe aprobar tu acceso.")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("inicio"))


# ---------- Panel de Personal y Administración (Casos visibles sin buscar por folio + agrupados por tipo) ----------
@app.route("/panel")
@personal_requerido
def panel():
    estado = request.args.get("estado", "")
    riesgo = request.args.get("riesgo", "")
    validacion = request.args.get("validacion", "")
    tipo_filtro = request.args.get("tipo", "")
    filtros, datos = [], []
    if estado in ESTADOS:
        filtros.append("r.estado=%s")
        datos.append(estado)
    if riesgo in RIESGOS:
        filtros.append("r.riesgo=%s")
        datos.append(riesgo)
    if validacion in ("0", "1", "2"):
        filtros.append("r.validado=%s")
        datos.append(int(validacion))
    if tipo_filtro in TIPOS:
        filtros.append("r.tipo_violencia=%s")
        datos.append(tipo_filtro)
    donde = ("WHERE " + " AND ".join(filtros)) if filtros else ""

    reportes = consulta(
        f"""SELECT r.*, u.nombre AS asignado, DATEDIFF(NOW(), r.fecha_creacion) AS dias
            FROM reporte r LEFT JOIN usuarios u ON u.id=r.asignado_a {donde}
            ORDER BY r.id DESC
            LIMIT 200""",
        tuple(datos),
        "todos",
    )

    # Agrupar todos los casos por tipo de violencia para vista directa del personal
    todos_casos = consulta(
        """SELECT r.id, r.folio, r.nombre, r.institucion, r.tipo_violencia, r.riesgo, r.estado,
                   r.validado, r.leido, r.accion_tomada, r.canalizado, r.fecha_creacion, u.nombre AS asignado
            FROM reporte r LEFT JOIN usuarios u ON u.id=r.asignado_a
            ORDER BY r.id DESC""",
        fetch="todos",
    )
    por_tipo_agrupado = {t: [] for t in TIPOS}
    for c in todos_casos:
        por_tipo_agrupado.setdefault(c["tipo_violencia"], []).append(c)

    return render_template(
        "panel.html",
        tipos=TIPOS,
        estados=ESTADOS,
        riesgos=RIESGOS,
        f_estado=estado,
        f_riesgo=riesgo,
        f_validacion=validacion,
        f_tipo=tipo_filtro,
        reportes=reportes,
        por_tipo_agrupado=por_tipo_agrupado,
        por_estado=consulta("SELECT estado AS k, COUNT(*) AS n FROM reporte GROUP BY estado", fetch="todos"),
        por_riesgo=consulta("SELECT riesgo AS k, COUNT(*) AS n FROM reporte GROUP BY riesgo", fetch="todos"),
        por_validacion=consulta("SELECT validado AS k, COUNT(*) AS n FROM reporte GROUP BY validado", fetch="todos"),
        pendientes=consulta("SELECT id, nombre, correo, fecha_creacion FROM usuarios WHERE rol='orientador' AND aprobado=0", fetch="todos")
        if g.usuario["rol"] == "admin" else [],
        usuarios_activos=consulta("SELECT id, nombre, correo, rol, aprobado, fecha_creacion FROM usuarios ORDER BY id DESC LIMIT 50", fetch="todos")
        if g.usuario["rol"] == "admin" else [],
    )


@app.route("/panel/caso/<int:rid>")
@personal_requerido
def caso(rid):
    r = consulta(
        "SELECT r.*, u.nombre AS asignado FROM reporte r LEFT JOIN usuarios u ON u.id=r.asignado_a WHERE r.id=%s",
        (rid,),
        "uno",
    )
    if not r:
        abort(404, "El caso no existe.")
    return render_template(
        "caso.html",
        r=r,
        estados=ESTADOS,
        directorio=DIRECTORIO,
        sugeridas=sugerir(r["tipo_violencia"], r["riesgo"]),
        linea=consulta(
            "SELECT b.*, u.nombre AS autor FROM bitacora b LEFT JOIN usuarios u ON u.id=b.usuario_id WHERE b.reporte_id=%s ORDER BY b.id DESC",
            (rid,),
            "todos",
        ),
        personal=consulta("SELECT id, nombre FROM usuarios WHERE rol IN ('orientador','admin') AND aprobado=1", fetch="todos"),
        seguimientos=consulta("SELECT * FROM seguimiento WHERE reporte_id=%s ORDER BY id DESC", (rid,), "todos"),
        ubicaciones=consulta("SELECT * FROM ubicaciones WHERE reporte_id=%s ORDER BY id DESC", (rid,), "todos"),
        evidencias=consulta("SELECT * FROM evidencias WHERE reporte_id=%s ORDER BY id DESC", (rid,), "todos"),
    )


@app.route("/panel/caso/<int:rid>/aviso_usuario", methods=["POST"])
@personal_requerido
def caso_aviso_usuario(rid):
    aviso = opcion("aviso", ["leido", "haciendo_algo", "canalizado"])
    if aviso == "leido":
        consulta("UPDATE reporte SET leido=1 WHERE id=%s", (rid,))
        registrar(rid, "aviso_usuario", "Aviso al usuario: Tu caso ya fue leído por el personal.", g.usuario["id"])
    elif aviso == "haciendo_algo":
        consulta("UPDATE reporte SET accion_tomada=1, estado=IF(estado='Pendiente','En proceso',estado) WHERE id=%s", (rid,))
        consulta("UPDATE casos_por_tipo SET estado=IF(estado='Pendiente','En proceso',estado) WHERE reporte_id=%s", (rid,))
        registrar(rid, "aviso_usuario", "Aviso al usuario: Ya se está realizando atención y seguimiento sobre tu caso.", g.usuario["id"])
    elif aviso == "canalizado":
        consulta("UPDATE reporte SET canalizado=1 WHERE id=%s", (rid,))
        registrar(rid, "aviso_usuario", "Aviso al usuario: Tu caso ha sido canalizado a la instancia correspondiente.", g.usuario["id"])
    return redirect(url_for("caso", rid=rid))


@app.route("/panel/caso/<int:rid>/validar", methods=["POST"])
@personal_requerido
def caso_validar(rid):
    decision = opcion("decision", ["1", "2"])
    nota = campo("nota", False, 1500)
    etiqueta = "Caso VALIDADO para atención institucional" if decision == "1" else "Caso marcado como NO PROCEDENTE"
    consulta("UPDATE reporte SET validado=%s WHERE id=%s", (int(decision), rid))
    registrar(rid, "validacion", etiqueta + (f": {nota}" if nota else ""), g.usuario["id"])
    return redirect(url_for("caso", rid=rid))


@app.route("/panel/caso/<int:rid>/estado", methods=["POST"])
@personal_requerido
def caso_estado(rid):
    nuevo_estado = opcion("estado", ESTADOS)
    nota = campo("nota", False, 3000)
    caso_actual = consulta("SELECT estado, asignado_a FROM reporte WHERE id=%s", (rid,), "uno")
    if not caso_actual:
        abort(404, "El caso no existe.")
    if nuevo_estado == "Concluido" and not nota:
        abort(400, "Al concluir el caso debes escribir la resolución y acciones tomadas.")
    consulta("UPDATE reporte SET estado=%s WHERE id=%s", (nuevo_estado, rid))
    consulta("UPDATE casos_por_tipo SET estado=%s WHERE reporte_id=%s", (nuevo_estado, rid))
    registrar(rid, "estado", f"{caso_actual['estado']} → {nuevo_estado}" + (f" · {nota}" if nota else ""), g.usuario["id"])
    if nuevo_estado == "En proceso" and not caso_actual["asignado_a"]:
        consulta("UPDATE reporte SET asignado_a=%s WHERE id=%s", (g.usuario["id"], rid))
        registrar(rid, "asignacion", "Asignado automáticamente al iniciar atención", g.usuario["id"])
    return redirect(url_for("caso", rid=rid))


@app.route("/panel/caso/<int:rid>/nota", methods=["POST"])
@personal_requerido
def caso_nota(rid):
    registrar(rid, "nota", campo("nota", max_len=3000), g.usuario["id"])
    return redirect(url_for("caso", rid=rid))


@app.route("/panel/caso/<int:rid>/asignar", methods=["POST"])
@personal_requerido
def caso_asignar(rid):
    destino = consulta(
        "SELECT id, nombre FROM usuarios WHERE id=%s AND rol IN ('orientador','admin') AND aprobado=1",
        (entero("asignado_a", 1, 10**9),),
        "uno",
    )
    if not destino:
        abort(400, "Personal no válido.")
    consulta("UPDATE reporte SET asignado_a=%s WHERE id=%s", (destino["id"], rid))
    registrar(rid, "asignacion", f"Asignado a {destino['nombre']}", g.usuario["id"])
    return redirect(url_for("caso", rid=rid))


@app.route("/panel/caso/<int:rid>/canalizar", methods=["POST"])
@personal_requerido
def caso_canalizar(rid):
    inst = next((d for d in DIRECTORIO if d["id"] == campo("instancia")), None)
    if not inst:
        abort(400, "Instancia no válida.")
    nota = campo("nota", False, 3000)
    consulta("UPDATE reporte SET canalizado=1 WHERE id=%s", (rid,))
    registrar(rid, "canalizacion", f"Canalizado a: {inst['nombre']}" + (f". {nota}" if nota else ""), g.usuario["id"])
    return redirect(url_for("caso", rid=rid))


@app.route("/panel/personal/<int:uid>/<accion>", methods=["POST"])
@admin_requerido
def gestionar_personal(uid, accion):
    if accion == "aprobar":
        consulta("UPDATE usuarios SET aprobado=1 WHERE id=%s", (uid,))
    elif accion == "rechazar":
        consulta("DELETE FROM usuarios WHERE id=%s AND rol='orientador' AND aprobado=0", (uid,))
    elif accion == "hacer_admin":
        consulta("UPDATE usuarios SET rol='admin', aprobado=1 WHERE id=%s", (uid,))
    else:
        abort(404)
    return redirect(url_for("panel"))


@app.route("/evidencias/<nombre>")
@personal_requerido
def ver_evidencia(nombre):
    return send_from_directory(UPLOAD_DIR, nombre)


if __name__ == "__main__":
    app.run(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "5000")),
        debug=os.environ.get("FLASK_DEBUG") == "1",
    )
