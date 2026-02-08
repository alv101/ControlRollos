import streamlit as st
import pandas as pd
import pyodbc
import bcrypt
import io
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

def registrar_historial(cursor, demanda_id, estado, usuario, observaciones=""):
    cursor.execute(
        "INSERT INTO HistorialDemandas (demanda_id, estado, usuario, observaciones) VALUES (?, ?, ?, ?)",
        demanda_id, estado, usuario, observaciones
    )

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

    # Mostrar alertas Stock
    st.subheader("🚨 Alertas de stock mínimo")
    cursor.execute("SELECT * FROM StockActual WHERE stock_actual < stock_min")
    alertas = cursor.fetchall()

    if alertas:
        for row in alertas:
            st.error(f"⚠️ {row.nombre}: stock actual {row.stock_actual} < mínimo {row.stock_min}")
    else:
        st.success("✅ Todo el stock está dentro de los niveles aceptables.")
    

    # Mostrar demandas pendientes
    st.subheader("⏳ Demandas pendientes")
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
    st.sidebar.subheader("📊 Filtros para historial de demandas")

    estados = ["todos", "pendiente", "entregado", "recibido"]
    estado_filtro = st.sidebar.selectbox("Estado", estados)

    cursor.execute("SELECT id, nombre FROM Ubicaciones WHERE activa = 1")
    ubicaciones = cursor.fetchall()
    ubic_dict = {nombre: id for id, nombre in ubicaciones}
    ubic_filtro_nombre = st.sidebar.selectbox("Ubicación", ["Todas"] + list(ubic_dict.keys()))
    ubic_filtro = ubic_dict.get(ubic_filtro_nombre, None)

    fecha_inicio = st.sidebar.date_input("Desde", value=date(2024, 1, 1))
    fecha_fin = st.sidebar.date_input("Hasta", value=date.today())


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
    st.divider()
    st.markdown("## 🕘 Historial de demandas")
    if historial:
        # for id_, ubicacion, rollo, cantidad, fecha, estado, obs_user, obs_gestor, obs_receptor in historial:
        #     st.markdown(f"📦 **{fecha}** — {ubicacion} · {rollo} · {cantidad} unidades — Estado: `{estado}`")
        #     if obs_user:
        #         st.markdown(f"📝 **Obs. solicitud:** {obs_user}")
        #     if obs_gestor:
        #         st.markdown(f"🔧 **Obs. entrega:** {obs_gestor}")
        #     if obs_receptor:
        #         st.markdown(f"📬 **Obs. recepción:** {obs_receptor}")
        #     st.markdown("---")
        for id_, ubicacion, rollo, cantidad, fecha, estado, obs_user, obs_gestor, obs_receptor in historial:
            estado_iconos = {
                "pendiente": "⏳",
                "entregado": "🚚",
                "recibido": "✅",
                "cancelado": "❌",
                "rechazado": "🚫",
                "en_proceso": "🔄",
                "completado": "✅"
            }
            icono = estado_iconos.get(estado, "📦")
            with st.expander(f"{icono}  {fecha} · {ubicacion} · {rollo} · {cantidad}u — Estado: `{estado}`", expanded=False):
                # if obs_user:
                #     st.markdown(f"📝 **Obs. solicitud:** {obs_user}")
                # if obs_gestor:
                #     st.markdown(f"🔧 **Obs. entrega:** {obs_gestor}")
                # if obs_receptor:
                #     st.markdown(f"📬 **Obs. recepción:** {obs_receptor}")

                # Mostrar historial completo de cambios para esta demanda
                cursor.execute("""
                    SELECT estado, fecha, usuario, observaciones
                    FROM HistorialDemandas
                    WHERE demanda_id = ?
                    ORDER BY fecha ASC
                """, (id_,))
                eventos = cursor.fetchall()

                if eventos:
                    #st.markdown("### 🕓 Evolución del estado:")
                    for estado_ev, fecha_ev, usuario_ev, obs_ev in eventos:
                        st.markdown(f"- `{fecha_ev.strftime('%Y-%m-%d %H:%M')}` · **{estado_ev}** por `{usuario_ev}` 📝{obs_ev}")
                        # if obs_ev:
                        #     st.markdown(f"  ↳ _{obs_ev}_")
                else:
                    st.info("No hay eventos registrados para esta demanda.")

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

    def limpiar_mensaje():
        st.session_state.solicitud_enviada = False

    if "solicitud_enviada" not in st.session_state:
        st.session_state.solicitud_enviada = False

    if modo == "solicitud":
        st.header("Solicitud de envío de rollos a Taquilla")

        # Cargar rollos
        cursor.execute("""
            SELECT id, nombre + ' - ' + CAST(ancho_mm AS VARCHAR) + 'mm - Mandril ' + CAST(mandril_mm AS VARCHAR) + 'mm' AS descripcion
            FROM Rollos
        """)
        rollos = cursor.fetchall()
        rollo_opciones = {desc: id for id, desc in rollos}
        rollo_desc = st.selectbox("Tipo de rollo", list(rollo_opciones.keys()), on_change=limpiar_mensaje)
        rollo_id = rollo_opciones[rollo_desc]

        # Cargar ubicaciones
        cursor.execute("SELECT id, nombre FROM Ubicaciones WHERE activa = 1")
        ubicaciones = cursor.fetchall()
        ubicacion_opciones = {nombre: id for id, nombre in ubicaciones}
        ubicacion_nombre = st.selectbox("Ubicación destino", list(ubicacion_opciones.keys()), on_change=limpiar_mensaje)
        ubicacion_id = ubicacion_opciones[ubicacion_nombre]

        cantidad = st.number_input("Cantidad solicitada", min_value=1, step=1, on_change=limpiar_mensaje)
        observaciones = st.text_area("Observaciones (opcional)", on_change=limpiar_mensaje)

        if st.button("Enviar solicitud"):
            cursor.execute("""
                INSERT INTO Demandas (rollo_id, ubicacion_id, cantidad, fecha, estado, observaciones)
                VALUES (?, ?, ?, ?, ?, ?)
            """, rollo_id, ubicacion_id, cantidad, date.today(), 'pendiente', observaciones)

            cursor.execute("SELECT @@IDENTITY")
            demanda_id = cursor.fetchone()[0]

            registrar_historial(cursor, demanda_id, 'pendiente', st.session_state.user["usuario"], observaciones)

            conn.commit()
            st.session_state.solicitud_enviada = True
            st.rerun()

        if st.session_state.solicitud_enviada:
            st.success("✅ Solicitud registrada correctamente.")

    elif modo == "recepcion":
        st.header("Confirmar recepción de rollos entregados")

        cursor.execute("SELECT id, nombre FROM Ubicaciones WHERE activa = 1")
        ubicaciones = cursor.fetchall()
        ubic_dict = {nombre: id for id, nombre in ubicaciones}
        ubic_nombre = st.selectbox("Ubicación desde la que recepcionas", list(ubic_dict.keys()))
        ubicacion_id = ubic_dict[ubic_nombre]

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
def interfaz_dashboard_stock():
    st.header("Stock y estadísticas")
    conn = conectar_sql()
    cursor = conn.cursor()

    st.sidebar.subheader("Filtros del Dashboard")

    cursor.execute("SELECT id, nombre FROM Proveedores")
    proveedores = cursor.fetchall()
    proveedor_dict = {nombre: id for id, nombre in proveedores}
    proveedor_nombre = st.sidebar.selectbox("Proveedor", ["Todos"] + list(proveedor_dict.keys()))
    proveedor_id = proveedor_dict.get(proveedor_nombre, None)

    cursor.execute("SELECT id, nombre FROM Ubicaciones")
    ubicaciones = cursor.fetchall()
    ubic_dict = {nombre: id for id, nombre in ubicaciones}
    ubic_nombre = st.sidebar.selectbox("Ubicación", ["Todas"] + list(ubic_dict.keys()))
    ubic_id = ubic_dict.get(ubic_nombre, None)

    cursor.execute("""
        SELECT id, nombre + ' - ' + CAST(ancho_mm AS VARCHAR) + 'mm - Mandril ' + CAST(mandril_mm AS VARCHAR) + 'mm' AS descripcion
        FROM Rollos
    """)
    rollos = cursor.fetchall()
    rollo_dict = {desc: id for id, desc in rollos}
    rollo_nombre = st.sidebar.selectbox("Tipo de rollo", ["Todos"] + list(rollo_dict.keys()))
    rollo_id = rollo_dict.get(rollo_nombre, None)

    fecha_inicio = st.sidebar.date_input("Desde", value=date(2024, 1, 1))
    fecha_fin = st.sidebar.date_input("Hasta", value=date.today())

    filtro_prov = f"AND r.proveedor_id = {proveedor_id}" if proveedor_id else ""
    filtro_rollo = f"AND r.id = {rollo_id}" if rollo_id else ""

    cursor.execute(f"""
        SELECT r.id,
               r.nombre + ' - ' + CAST(r.ancho_mm AS VARCHAR) + 'mm - Mandril ' + CAST(r.mandril_mm AS VARCHAR) + 'mm' AS descripcion,
               p.nombre AS proveedor,
               ISNULL(SUM(e.cantidad), 0) AS total_entradas
        FROM Rollos r
        LEFT JOIN Entradas e ON r.id = e.rollo_id AND e.fecha BETWEEN ? AND ?
        LEFT JOIN Proveedores p ON r.proveedor_id = p.id
        WHERE 1=1 {filtro_prov} {filtro_rollo}
        GROUP BY r.id, r.nombre, r.ancho_mm, r.mandril_mm, p.nombre
    """, (fecha_inicio, fecha_fin))
    entradas_df = pd.DataFrame([tuple(row) for row in cursor.fetchall()],
                                columns=["id", "descripcion", "proveedor", "total_entradas"])

    filtro_ubic = f"AND ubicacion_id = {ubic_id}" if ubic_id else ""

    cursor.execute(f"""
        SELECT rollo_id, SUM(cantidad) AS total_salidas
        FROM Demandas
        WHERE estado IN ('entregado', 'recibido') AND fecha BETWEEN ? AND ? {filtro_ubic}
        GROUP BY rollo_id
    """, (fecha_inicio, fecha_fin))
    salidas_df = pd.DataFrame([tuple(row) for row in cursor.fetchall()],
                               columns=["id", "total_salidas"])

    stock_df = pd.merge(entradas_df, salidas_df, on="id", how="left")
    stock_df["total_salidas"] = stock_df["total_salidas"].fillna(0)
    stock_df["stock_actual"] = stock_df["total_entradas"] - stock_df["total_salidas"]

    st.subheader("📦 Stock actual por tipo de rollo")
    st.dataframe(stock_df[["descripcion", "proveedor", "stock_actual"]])

    # Entradas por mes
    cursor.execute(f"""
        SELECT YEAR(fecha) AS anio, MONTH(fecha) AS mes, SUM(cantidad)
        FROM Entradas
        WHERE fecha BETWEEN ? AND ?
        GROUP BY YEAR(fecha), MONTH(fecha)
        ORDER BY anio, mes
    """, (fecha_inicio, fecha_fin))
    entradas_mes = pd.DataFrame([tuple(row) for row in cursor.fetchall()],
                                columns=["Año", "Mes", "Cantidad"])
    if not entradas_mes.empty:
        entradas_mes["Fecha"] = pd.to_datetime(entradas_mes["Año"].astype(str) + "-" + entradas_mes["Mes"].astype(str))
        entradas_mes = entradas_mes.set_index("Fecha")

    # Demandas por mes
    cursor.execute(f"""
        SELECT YEAR(fecha) AS anio, MONTH(fecha) AS mes, SUM(cantidad)
        FROM Demandas
        WHERE estado IN ('entregado', 'recibido') AND fecha BETWEEN ? AND ? {filtro_ubic}
        GROUP BY YEAR(fecha), MONTH(fecha)
        ORDER BY anio, mes
    """, (fecha_inicio, fecha_fin))
    demandas_mes = pd.DataFrame([tuple(row) for row in cursor.fetchall()],
                                columns=["Año", "Mes", "Cantidad"])
    if not demandas_mes.empty:
        demandas_mes["Fecha"] = pd.to_datetime(demandas_mes["Año"].astype(str) + "-" + demandas_mes["Mes"].astype(str))
        demandas_mes = demandas_mes.set_index("Fecha")

    st.subheader("📈 Entradas por mes")
    if not entradas_mes.empty:
        st.bar_chart(entradas_mes["Cantidad"])
    else:
        st.info("No hay entradas.")

    st.subheader("📉 Demandas por mes")
    if not demandas_mes.empty:
        st.line_chart(demandas_mes["Cantidad"])
    else:
        st.info("No hay demandas.")

    comparativa_df = pd.DataFrame()
    if not entradas_mes.empty or not demandas_mes.empty:
        comparativa_df = entradas_mes[["Cantidad"]].rename(columns={"Cantidad": "Entradas"}).join(
            demandas_mes[["Cantidad"]].rename(columns={"Cantidad": "Demandas"}), how="outer"
        ).fillna(0)

    st.subheader("⚖️ Entradas vs Demandas")
    if not comparativa_df.empty:
        st.line_chart(comparativa_df)
    else:
        st.info("Sin datos comparables.")

    st.divider()
    st.subheader("📥 Exportar datos")

    total_entradas = stock_df['total_entradas'].sum()
    total_salidas = stock_df['total_salidas'].sum()
    total_stock = stock_df['stock_actual'].sum()
    st.markdown("**✨ Totales en el período seleccionado:**")
    st.markdown(f"- Total entradas: **{int(total_entradas)}** unidades")
    st.markdown(f"- Total salidas: **{int(total_salidas)}** unidades")
    st.markdown(f"- Stock actual: **{int(total_stock)}** unidades")

    csv_stock = stock_df.to_csv(index=False).encode("utf-8")
    st.download_button("📦 Descargar stock actual (CSV)", data=csv_stock, file_name="stock_actual.csv", mime="text/csv")

    if not comparativa_df.empty:
        csv_comp = comparativa_df.reset_index().to_csv(index=False).encode("utf-8")
        st.download_button("📊 Descargar comparativa entradas vs demandas (CSV)", data=csv_comp, file_name="comparativa.csv", mime="text/csv")

        excel_output = io.BytesIO()
        with pd.ExcelWriter(excel_output, engine='xlsxwriter') as writer:
            stock_df.to_excel(writer, sheet_name="Stock", index=False)
            comparativa_df.to_excel(writer, sheet_name="Comparativa", index=True)
            resumen_df = pd.DataFrame({
                "Total Entradas": [total_entradas],
                "Total Salidas": [total_salidas],
                "Stock Actual": [total_stock]
            })
            resumen_df.to_excel(writer, sheet_name="Resumen", index=False)

        st.download_button(
            label="📄 Descargar todo en Excel (.xlsx)",
            data=excel_output.getvalue(),
            file_name="dashboard_rollos.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

# ---------------------------
def main():
    st.set_page_config(page_title="Gestión de Rollos", layout="centered")

    if "user" not in st.session_state:
        st.title("Gestión de Rollos - Login")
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
    st.sidebar.title(f"👋 Bienvenido, {user['nombre']} ({user['rol']})")
    st.sidebar.button("Cerrar sesión", on_click=lambda: st.session_state.clear())

    opciones_menu = {
        "📊 Dashboard de stock": interfaz_dashboard_stock,
        "📦 Gestionar demandas": interfaz_gestor,
        "📥 Entradas de stock": interfaz_entrada_stock,
        "📝 Solicitar rollos": lambda: interfaz_solicitante("solicitud"),
        "📬 Confirmar recepción": lambda: interfaz_solicitante("recepcion"),
        "📜 Historial de cambios": interfaz_historial
    }

    opciones_disponibles = list(opciones_menu.keys())
    if user["rol"] == "solicitante":
        opciones_disponibles = ["📝 Solicitar rollos", "📬 Confirmar recepción"]
    elif user["rol"] == "gestor":
        opciones_disponibles = ["📦 Gestionar demandas", "📥 Entradas de stock", "📊 Dashboard de stock"]
    elif user["rol"] == "admin":
        opciones_disponibles = list(opciones_menu.keys())
    else:
        st.warning("Rol desconocido.")
        return

    seleccion = st.sidebar.radio("Menú", opciones_disponibles)
    st.title(seleccion)
    opciones_menu[seleccion]()

# ---------------------------
if __name__ == "__main__":
    main()
