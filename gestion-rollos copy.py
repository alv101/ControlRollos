import streamlit as st
import pyodbc
import bcrypt
from datetime import date

# ---------------------------
def conectar_sql():
    return pyodbc.connect(
        "DRIVER=FreeTDS;"
        "SERVER=192.168.200.3;"
        "PORT=1433;"
        "DATABASE=ROLLOS;"
        "UID=SA;"
        "PWD=spitfire9e;"
        "TDS_Version=7.0"
    )

# ---------------------------

def registrar_historial(cursor, demanda_id, estado, usuario, observaciones=""):
    cursor.execute(
        "INSERT INTO HistorialDemandas (demanda_id, estado, usuario, observaciones) VALUES (?, ?, ?, ?)",
        demanda_id, estado, usuario, observaciones
    )

# ---------------------------

def autenticar(usuario, contrasena):
    conn = conectar_sql()
    cursor = conn.cursor()
    cursor.execute("SELECT contrasena, rol, nombre FROM Usuarios WHERE usuario = ? AND activo = 1", usuario)
    row = cursor.fetchone()
    if row:
        hash_bd, rol, nombre = row
        if bcrypt.checkpw(contrasena.encode(), hash_bd.encode()):
            return {"usuario": usuario, "rol": rol, "nombre": nombre}
    return None

# ---------------------------
def interfaz_gestor():
    st.header("Gestión de demandas internas")
    conn = conectar_sql()
    cursor = conn.cursor()

    # Mostrar demandas pendientes
    cursor.execute("""
        SELECT d.id, 
               r.nombre + ' - ' + CAST(r.ancho_mm AS VARCHAR) + 'mm - Mandril ' + CAST(r.mandril_mm AS VARCHAR) + 'mm' AS rollo,
               u.nombre AS ubicacion,
               d.cantidad,
               CONVERT(VARCHAR(10), d.fecha, 120) AS fecha
        FROM Demandas d
        JOIN Rollos r ON d.rollo_id = r.id
        JOIN Ubicaciones u ON d.ubicacion_id = u.id
        WHERE d.estado = 'pendiente'
        ORDER BY d.fecha ASC
    """)
    demandas = cursor.fetchall()

    if not demandas:
        st.info("No hay demandas pendientes.")
    else:
        seleccionadas = []
        for demanda_id, rollo, ubicacion, cantidad, fecha in demandas:
            texto = f"{fecha} · {ubicacion} · {rollo} · {cantidad} unidades"
            if st.checkbox(texto, key=f"entregar_{demanda_id}"):
                seleccionadas.append(demanda_id)
            st.text_input("Observaciones de entrega:", key=f"obs_gestor_{demanda_id}")

        if seleccionadas and st.button("Marcar como entregadas"):
            for id_demanda in seleccionadas:
                obs = st.session_state.get(f"obs_gestor_{id_demanda}", "")
                cursor.execute("""
                    UPDATE Demandas SET estado = 'entregado', observaciones_gestor = ? WHERE id = ?
                """, obs, id_demanda)

                registrar_historial(cursor, id_demanda, 'entregado', st.session_state.user["usuario"], obs)

            conn.commit()
            st.success(f"{len(seleccionadas)} demanda(s) marcadas como entregadas.")
            st.rerun()

    # Filtros para el historial
    st.divider()
    st.subheader("📊 Filtros para el historial")

    estados = ["todos", "pendiente", "entregado", "recibido"]
    estado_filtro = st.selectbox("Estado", estados)

    cursor.execute("SELECT id, nombre FROM Ubicaciones WHERE activa = 1")
    ubicaciones = cursor.fetchall()
    ubic_dict = {nombre: id for id, nombre in ubicaciones}
    ubic_filtro_nombre = st.selectbox("Ubicación", ["Todas"] + list(ubic_dict.keys()))
    ubic_filtro = ubic_dict.get(ubic_filtro_nombre, None)

    col1, col2 = st.columns(2)
    with col1:
        fecha_inicio = st.date_input("Desde", value=date(2024, 1, 1))
    with col2:
        fecha_fin = st.date_input("Hasta", value=date.today())

    condiciones = []
    if estado_filtro != "todos":
        condiciones.append(f"d.estado = '{estado_filtro}'")
    if ubic_filtro:
        condiciones.append(f"d.ubicacion_id = {ubic_filtro}")
    condiciones.append(f"d.fecha BETWEEN '{fecha_inicio}' AND '{fecha_fin}'")
    filtro_sql = " AND ".join(condiciones)

    cursor.execute(f"""
        SELECT d.id,
               u.nombre AS ubicacion,
               r.nombre + ' - ' + CAST(r.ancho_mm AS VARCHAR) + 'mm - Mandril ' + CAST(r.mandril_mm AS VARCHAR) + 'mm' AS rollo,
               d.cantidad,
               CONVERT(VARCHAR(10), d.fecha, 120) AS fecha,
               d.estado,
               d.observaciones,
               d.observaciones_gestor,
               d.observaciones_receptor
        FROM Demandas d
        JOIN Rollos r ON d.rollo_id = r.id
        JOIN Ubicaciones u ON d.ubicacion_id = u.id
        WHERE {filtro_sql}
        ORDER BY d.fecha DESC
    """)
    historial = cursor.fetchall()

    if historial:
        for id_, ubicacion, rollo, cantidad, fecha, estado, obs_user, obs_gestor, obs_receptor in historial:
            st.markdown(f"📦 **{fecha}** — {ubicacion} · {rollo} · {cantidad} unidades — Estado: `{estado}`")
            if obs_user:
                st.markdown(f"📝 **Obs. solicitud:** {obs_user}")
            if obs_gestor:
                st.markdown(f"🔧 **Obs. entrega:** {obs_gestor}")
            if obs_receptor:
                st.markdown(f"📬 **Obs. recepción:** {obs_receptor}")
            st.markdown("---")
    else:
        st.info("No hay demandas que coincidan con los filtros.")
# ---------------------------
def interfaz_entrada_stock():
    st.header("Registrar entrada de compra")
    conn = conectar_sql()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, nombre + ' - ' + CAST(ancho_mm AS VARCHAR) + 'mm - Mandril ' + CAST(mandril_mm AS VARCHAR) + 'mm' AS descripcion, proveedor_id
        FROM Rollos
    """)
    rollos = cursor.fetchall()
    opciones_rollo = {desc: (id, prov_id) for id, desc, prov_id in rollos}
    rollo_desc = st.selectbox("Tipo de rollo", list(opciones_rollo.keys()))
    rollo_id, proveedor_id = opciones_rollo[rollo_desc]

    cursor.execute("SELECT nombre FROM Proveedores WHERE id = ?", proveedor_id)
    proveedor_nombre = cursor.fetchone()[0]
    st.markdown(f"**Proveedor asociado:** {proveedor_nombre}")

    cantidad = st.number_input("Cantidad recibida", min_value=1, step=1)
    fecha = st.date_input("Fecha de entrada", value=date.today())
    observaciones = st.text_area("Observaciones (opcional)")

    if st.button("Registrar entrada"):
        cursor.execute("""
            INSERT INTO Entradas (rollo_id, proveedor_id, cantidad, fecha, observaciones)
            VALUES (?, ?, ?, ?, ?)
        """, rollo_id, proveedor_id, cantidad, fecha, observaciones)
        conn.commit()
        st.success("Entrada registrada correctamente.")

# ---------------------------
from datetime import date
import streamlit as st

def interfaz_solicitante(modo="ambos"):
    conn = conectar_sql()
    cursor = conn.cursor()

    if modo == "solicitud":
        st.header("📝 Solicitud de rollos")

        # Estado inicial para evitar envíos duplicados
        if "solicitud_enviada" not in st.session_state:
            st.session_state.solicitud_enviada = False

        # Cargar rollos
        cursor.execute("""
            SELECT id, nombre + ' - ' + CAST(ancho_mm AS VARCHAR) + 'mm - Mandril ' + CAST(mandril_mm AS VARCHAR) + 'mm' AS descripcion
            FROM Rollos
        """)
        rollos = cursor.fetchall()
        rollo_opciones = {desc: id for id, desc in rollos}
        rollo_desc = st.selectbox("Tipo de rollo", list(rollo_opciones.keys()))
        rollo_id = rollo_opciones[rollo_desc]

        # Cargar ubicaciones
        cursor.execute("SELECT id, nombre FROM Ubicaciones WHERE activa = 1")
        ubicaciones = cursor.fetchall()
        ubicacion_opciones = {nombre: id for id, nombre in ubicaciones}
        ubicacion_nombre = st.selectbox("Ubicación destino", list(ubicacion_opciones.keys()))
        ubicacion_id = ubicacion_opciones[ubicacion_nombre]

        cantidad = st.number_input("Cantidad solicitada", min_value=1, step=1)
        observaciones = st.text_area("Observaciones (opcional)")

        # Envío
        if st.button("Enviar solicitud") and not st.session_state.solicitud_enviada:
            cursor.execute("""
                INSERT INTO Demandas (rollo_id, ubicacion_id, cantidad, fecha, estado, observaciones)
                VALUES (?, ?, ?, ?, ?, ?)
            """, rollo_id, ubicacion_id, cantidad, date.today(), 'pendiente', observaciones)

            # Recuperar ID recién insertado (funciona con FreeTDS y SQL Server 2005)
            cursor.execute("SELECT @@IDENTITY")
            demanda_id = cursor.fetchone()[0]

            registrar_historial(cursor, demanda_id, 'pendiente', st.session_state.user["usuario"], observaciones)

            conn.commit()
            st.session_state.solicitud_enviada = True
            st.success("✅ Solicitud registrada correctamente.")
            st.rerun()

        # Mensaje informativo si ya se envió
        if st.session_state.solicitud_enviada:
            st.info("Esta solicitud ya fue enviada.")

    elif modo == "recepcion":
        st.header("📬 Confirmar recepción de rollos entregados")

        # Selección de ubicación
        cursor.execute("SELECT id, nombre FROM Ubicaciones WHERE activa = 1")
        ubicaciones = cursor.fetchall()
        ubic_dict = {nombre: id for id, nombre in ubicaciones}
        ubic_nombre = st.selectbox("Ubicación desde la que recepcionas", list(ubic_dict.keys()))
        ubicacion_id = ubic_dict[ubic_nombre]

        # Consultar entregas pendientes para esa ubicación
        cursor.execute("""
            SELECT d.id, 
                   r.nombre + ' - ' + CAST(r.ancho_mm AS VARCHAR) + 'mm - Mandril ' + CAST(r.mandril_mm AS VARCHAR) + 'mm' AS rollo,
                   d.cantidad,
                   CONVERT(VARCHAR(10), d.fecha, 120) AS fecha
            FROM Demandas d
            JOIN Rollos r ON d.rollo_id = r.id
            WHERE d.estado = 'entregado' AND d.ubicacion_id = ?
            ORDER BY d.fecha
        """, (ubicacion_id,))
        entregas = cursor.fetchall()

        if entregas:
            seleccionadas = []
            for demanda_id, rollo, cantidad, fecha in entregas:
                texto = f"{fecha} · {rollo} · {cantidad} unidades"
                if st.checkbox(texto, key=f"recibido_{demanda_id}"):
                    seleccionadas.append(demanda_id)
                st.text_input("Observaciones al recibir:", key=f"obs_receptor_{demanda_id}")

            if seleccionadas and st.button("Confirmar recepción"):
                for id_ in seleccionadas:
                    obs = st.session_state.get(f"obs_receptor_{id_}", "")
                    cursor.execute("""
                        UPDATE Demandas SET estado = 'recibido', observaciones_receptor = ? WHERE id = ?
                    """, obs, id_)

                    registrar_historial(cursor, id_, 'recibido', st.session_state.user["usuario"], obs)
                    conn.commit()
                st.success(f"Recepción confirmada para {len(seleccionadas)} entrega(s).")
                st.rerun()
        else:
            st.info("No hay entregas pendientes para esta ubicación.")

# ---------------------------

def interfaz_historial():
    st.header("📜 Historial de estados de demandas")
    conn = conectar_sql()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT h.demanda_id, d.fecha, u.nombre, r.nombre + ' - ' + CAST(r.ancho_mm AS VARCHAR) + 'mm' AS rollo,
               h.estado, h.fecha, h.usuario, h.observaciones
        FROM HistorialDemandas h
        JOIN Demandas d ON h.demanda_id = d.id
        JOIN Rollos r ON d.rollo_id = r.id
        JOIN Ubicaciones u ON d.ubicacion_id = u.id
        ORDER BY h.fecha DESC
    """)
    historial = cursor.fetchall()
    if historial:
        for demanda_id, fecha_demanda, ubicacion, rollo, estado, fecha, usuario, obs in historial:
            st.markdown(f"🗓️ **{fecha.strftime('%Y-%m-%d')}** · Demanda #{demanda_id} · {ubicacion} · {rollo}")
            st.markdown(f"📌 Estado: `{estado}` — por `{usuario}`")
            if obs:
                st.markdown(f"📝 Observaciones: {obs}")
            st.markdown("---")
    else:
        st.info("No hay historial de demandas registrado.")

# ---------------------------

def main():

    st.markdown("""
        <style>
        /* Aumentar tamaño del texto y separación en el sidebar */
	 section[data-testid="stSidebar"] .css-1v3fvcr, /* para Streamlit 1.25+ */
	 section[data-testid="stSidebar"] .css-10trblm {
	     font-size: 1.2rem !important;
	     line-height: 2rem;
	 }

	 /* Aumentar tamaño de los radio botones */
	 [data-testid="stSidebar"] .stRadio > div {
	    gap: 0.75rem;
	 }

	 /* Opcional: hacer más grande el radio seleccionado */
	 [data-testid="stSidebar"] input[type="radio"] {
	     transform: scale(1.3);
	 }
	 </style>
    """, unsafe_allow_html=True)



    st.title("Gestión de Rollos - Login")
    if "user" not in st.session_state:
        user = st.text_input("Usuario")
        pwd = st.text_input("Contraseña", type="password")
        if st.button("Ingresar"):
            datos = autenticar(user, pwd)
            if datos:
                st.session_state.user = datos
                st.rerun()
            else:
                st.error("Credenciales incorrectas o usuario inactivo.")
        return

    user = st.session_state.user
    st.success(f"Bienvenido, {user['nombre']} ({user['rol']})")
    st.sidebar.button("Cerrar sesión", on_click=lambda: st.session_state.clear())

    st.sidebar.markdown("## 📋 Menú")

    if user["rol"] == "solicitante":
        opcion = st.sidebar.radio("📋 Menú", ["📝 Solicitar rollos", "📬 Confirmar recepción"])

        if opcion == "📝 Solicitar rollos":
            interfaz_solicitante(modo="solicitud")
        elif opcion == "📬 Confirmar recepción":
            interfaz_solicitante(modo="recepcion")

    elif user["rol"] == "gestor":
        opcion = st.sidebar.radio("Gestor", ["📦 Gestionar demandas", "📥 Entradas de stock"])
        if opcion == "📦 Gestionar demandas":
            interfaz_gestor()
        elif opcion == "📥 Entradas de stock":
            interfaz_entrada_stock()

    elif user["rol"] == "admin":
        opcion = st.sidebar.radio("Admin", [
            "📦 Gestionar demandas", 
            "📥 Entradas de stock", 
            "📝 Solicitar rollos", 
            "📬 Confirmar recepción",
            "📜 Historial de cambios"
        ])
        if opcion == "📜 Historial de cambios":
            interfaz_historial()
        if opcion == "📦 Gestionar demandas":
            interfaz_gestor()
        elif opcion == "📥 Entradas de stock":
            interfaz_entrada_stock()
        else:
            interfaz_solicitante()
    else:
        st.warning("Rol desconocido.")

# ---------------------------
if __name__ == "__main__":
    main()
