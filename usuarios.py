import bcrypt

# Lista de usuarios: (nombre, correo, contraseña en texto plano, rol)
usuarios = [
    ("Taquillero","Taquillero", "taquilladonostia@pesa.net", "TaqDonostia", "solicitante"),
    ("Mikel Maestro","Mikel", "mikel.maestro@mobilityado.com", "MikelMaestro", "gestor"),
    ("Alvaro Iparraguirre","Alvaro", "alvaro.iparraguirre@mobilityado.com", "Cefeidas1", "admin")
]

# Genera y muestra los comandos SQL
print("-- Script SQL para insertar usuarios:\n")

for nombre, usuario, email, password, rol in usuarios:
    hash_pw = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    sql = f"""INSERT INTO [dbo].[Usuarios] (nombre, usuario, contrasena, rol, activo, email)
VALUES ('{nombre}', '{usuario}', '{hash_pw}', '{rol}', 1, '{email}');"""
    print(sql, "\n")
