import streamlit as st
import pyodbc
import bcrypt

# Configura conexión a SQL Server
def conectar_sql():
    return pyodbc.connect(
        "DRIVER={ODBC Driver 17 for SQL Server};"
        "SERVER=TU_SERVIDOR;"
        "DATABASE=TU_BASE_DATOS;"
        "UID=TU_USUARIO;"
        "PWD=TU_CONTRASEÑA"
    )

# Función para autenticar usuario
def autenticar(usuario, password):
    conn = conectar_sql()
    cursor = conn.cursor()
    cursor.execute("SELECT contrasena, rol, nombre FROM Usuarios WHERE usuario = ? AND activo = 1", usuario)
    row = cursor.fetchone()
    if row:
        hash_guardado, rol, nombre = row
        if bcrypt.checkpw(password.encode(), hash_guardado.encode()):
            return {"usuario": usuario, "rol": rol, "nombre": nombre}
    return None

# Funciones por rol
def vista_gestor():
    st.success("Bienvenido al panel del GESTOR")
    st.write("- Registrar entradas/salidas")
    st.write("- Aprobar y entregar peticiones")

def vista_solicitante():
    st.success("Bienvenido al panel del SOLICITANTE")
    st.write("- Crear nuevas peticiones de rollos")
    st.write("- Confirmar recepción de entregas")

def vista_admin():
    st.success("Panel de ADMINISTRADOR")
    st.write("- Gestión de usuarios")
    st.write("- Consultas y reportes globales")

# Interfaz principal
st.title("🔐 Sistema de Gestión de Rollos")

if "usuario" not in st.session_state:
    st.subheader("Iniciar sesión")
    usuario_input = st.text_input("Usuario (correo)")
    password_input = st.text_input("Contraseña", type="password")

    if st.button("Ingresar"):
        datos_usuario = autenticar(usuario_input, password_input)
        if datos_usuario:
            st.session_state.usuario = datos_usuario
            st.rerun()
        else:
            st.error("Usuario o contraseña incorrectos.")
else:
    usuario = st.session_state.usuario
    st.sidebar.success(f"Sesión iniciada como: {usuario['nombre']} ({usuario['rol']})")
    if st.sidebar.button("Cerrar sesión"):
        del st.session_state.usuario
        st.rerun()

    # Mostrar vista según rol
    if usuario["rol"] == "gestor":
        vista_gestor()
    elif usuario["rol"] == "solicitante":
        vista_solicitante()
    elif usuario["rol"] == "admin":
        vista_admin()
    else:
        st.warning("Rol desconocido o no autorizado.")
