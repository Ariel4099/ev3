import hashlib
import os
from pathlib import Path
from dotenv import load_dotenv
import flet as ft
import oracledb
import requests

load_dotenv(Path(__file__).resolve().parent / ".env")


class Proyecto:
    def __init__(self, id_proyecto, nombre_proyecto, department_id, employee_id, lugar=""):
        self.__id_proyecto = id_proyecto
        self.__nombre_proyecto = nombre_proyecto
        self.__department_id = department_id
        self.__employee_id = employee_id
        self.__lugar = lugar

    def obtener_id_proyecto(self):
        return self.__id_proyecto

    def obtener_nombre_proyecto(self):
        return self.__nombre_proyecto

    def obtener_department_id(self):
        return self.__department_id

    def obtener_employee_id(self):
        return self.__employee_id

    def obtener_lugar(self):
        return self.__lugar


class Database:
    def __init__(self, user, password, dsn):
        self.__user = user
        self.__password = password
        self.__dsn = dsn

    def get_connection(self):
        return oracledb.connect(
            user=self.__user,
            password=self.__password,
            dsn=self.__dsn,
        )


class RepositorioUsuario:
    def __init__(self):
        pass

    def hashear_clave(self, clave: str) -> str:
        return hashlib.sha256(clave.encode("utf-8")).hexdigest()

    def registrar(self, connection: oracledb.Connection, nombre_usuario: str, clave: str, rol: str = "USER"):
        cursor = None
        try:
            clave_hash = self.hashear_clave(clave)
            cursor = connection.cursor()
            cursor.execute(
                statement=(
                    "INSERT INTO USUARIOS(NOMBRE_USUARIO, CLAVE_HASH, ROL) "
                    "VALUES (:nombre_usuario, :clave_hash, :rol)"
                ),
                parameters={
                    "nombre_usuario": nombre_usuario,
                    "clave_hash": clave_hash,
                    "rol": rol.upper(),
                },
            )
            connection.commit()
            return True, "Usuario guardado en Oracle."
        except oracledb.Error as e:
            connection.rollback()
            return False, f"No se pudo guardar el usuario: {e}"
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def validar(self, connection: oracledb.Connection, nombre_usuario: str, clave: str):
        cursor = None
        try:
            clave_hash_ingresada = self.hashear_clave(clave)
            cursor = connection.cursor()
            cursor.execute(
                statement=(
                    "SELECT CLAVE_HASH, ROL FROM USUARIOS "
                    "WHERE NOMBRE_USUARIO = :nombre_usuario"
                ),
                parameters={"nombre_usuario": nombre_usuario},
            )
            fila = cursor.fetchone()
            if fila and fila[0] == clave_hash_ingresada:
                return {"usuario": nombre_usuario, "rol": fila[1]}
            return None
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()


class RepositorioProyecto:
    def __init__(self):
        pass

    def guardar(self, connection: oracledb.Connection, proyecto: Proyecto):
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute(
                statement=(
                    "INSERT INTO PROYECTOS("
                    "ID_PROYECTO, NOMBRE_PROYECTO, DEPARTMENT_ID, EMPLOYEE_ID, LUGAR) "
                    "VALUES ("
                    ":id_proyecto, :nombre_proyecto, :department_id, :employee_id, :lugar)"
                ),
                parameters={
                    "id_proyecto": proyecto.obtener_id_proyecto(),
                    "nombre_proyecto": proyecto.obtener_nombre_proyecto(),
                    "department_id": proyecto.obtener_department_id(),
                    "employee_id": proyecto.obtener_employee_id(),
                    "lugar": proyecto.obtener_lugar(),
                },
            )
            connection.commit()
            return True, "Proyecto y lugar guardados en Oracle."
        except oracledb.Error as e:
            connection.rollback()
            return False, f"No se pudo guardar el proyecto: {e}"
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def obtener_por_id(self, connection: oracledb.Connection, id_proyecto: int):
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute(
                statement=(
                    "SELECT ID_PROYECTO, NOMBRE_PROYECTO, DEPARTMENT_ID, EMPLOYEE_ID, LUGAR "
                    "FROM PROYECTOS WHERE ID_PROYECTO = :id_proyecto"
                ),
                parameters={"id_proyecto": id_proyecto},
            )
            fila = cursor.fetchone()
            if fila:
                return Proyecto(
                    id_proyecto=fila[0],
                    nombre_proyecto=fila[1],
                    department_id=fila[2],
                    employee_id=fila[3],
                    lugar=fila[4] or "",
                )
            return None
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()


class APIClima:
    def __init__(self, token):
        self.__base_url = "https://api.weatherapi.com/v1/current.json"
        self.__token = token

    def obtener_clima(self, location: str):
        payload = {"q": location, "lang": "es", "key": self.__token}
        response = requests.get(
            url=self.__base_url,
            params=payload,
            timeout=10,
        )
        if response.status_code == 200:
            return response.json(), None
        if response.status_code == 400:
            return None, "Lugar o ciudad no encontrada en la API de clima."
        return None, "Error al consultar el clima."


class RepositorioClima:
    def __init__(self):
        pass

    def guardar(self, connection: oracledb.Connection, informacion_climatica: dict):
        cursor = None
        try:
            cursor = connection.cursor()
            payload = {
                "locacion": informacion_climatica["location"]["name"],
                "region": informacion_climatica["location"]["region"],
                "pais": informacion_climatica["location"]["country"],
                "fecha_consulta": informacion_climatica["current"].get("last_updated") or informacion_climatica["location"].get("localtime", ""),
                "temperatura": informacion_climatica["current"]["temp_c"],
                "humedad": informacion_climatica["current"]["humidity"],
            }
            cursor.execute(
                statement=(
                    "INSERT INTO CONSULTAS_CLIMA(locacion, region, pais, fecha_consulta, temperatura, humedad) "
                    "VALUES (:locacion, :region, :pais, :fecha_consulta, :temperatura, :humedad)"
                ),
                parameters=payload,
            )
            connection.commit()
            return True, "Clima guardado en Oracle."
        except oracledb.Error as e:
            connection.rollback()
            return False, f"No se pudo guardar el clima: {e}"
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()


class APIMoneda:
    def __init__(self, api_key):
        self.__base_url = "https://v6.exchangerate-api.com/v6"
        self.__api_key = api_key

    def convertir(self, moneda_origen: str, moneda_destino: str, monto: float):
        url = f"{self.__base_url}/{self.__api_key}/pair/{moneda_origen}/{moneda_destino}/{monto}"
        response = requests.get(url=url, timeout=10)
        if response.status_code == 200:
            data = response.json()
            if data.get("result") == "success":
                return data, None
            return None, "No se pudo realizar la conversión."
        if response.status_code in (401, 403, 404):
            return None, "Revisa la clave o los códigos de moneda."
        return None, "Error al consultar el tipo de cambio."


class RepositorioMoneda:
    def __init__(self):
        pass

    def guardar(
        self,
        connection: oracledb.Connection,
        moneda_origen: str,
        moneda_destino: str,
        monto: float,
        tasa: float,
        resultado: float,
    ):
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute(
                statement=(
                    "INSERT INTO EC_CONSULTAS_MONEDA "
                    "(MONEDA_ORIGEN, MONEDA_DESTINO, MONTO, TASA_CAMBIO, MONTO_CONVERTIDO) "
                    "VALUES (:1, :2, :3, :4, :5)"
                ),
                parameters=[moneda_origen, moneda_destino, monto, tasa, resultado],
            )
            connection.commit()
            return True, "Conversión guardada en Oracle."
        except oracledb.Error as e:
            connection.rollback()
            return False, f"No se pudo guardar la conversión: {e}"
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()


def main(page: ft.Page):
    page.title = "EcoTech Solutions - Proyectos"
    page.window.width = 800
    page.window.height = 740
    page.padding = 24
    page.scroll = ft.ScrollMode.AUTO

    database = Database(
        user=os.getenv("user"),
        password=os.getenv("password"),
        dsn=os.getenv("dsn"),
    )
    repo_usuario = RepositorioUsuario()
    repo_proyecto = RepositorioProyecto()
    repo_clima = RepositorioClima()
    repo_moneda = RepositorioMoneda()

    api_key_clima = os.getenv("token_weather_api") or os.getenv("weather_api_token")
    api_key_moneda = os.getenv("moneda_api_key")

    estado = {"sesion": None, "proyecto_actual": None}
    banner_msg = ft.Text("", weight=ft.FontWeight.BOLD)

    def mostrar_banner(texto: str, es_error: bool = False):
        banner_msg.value = texto
        banner_msg.color = "red" if es_error else "green"
        page.update()

    # Login
    txt_usuario = ft.TextField(label="Usuario", width=320)
    txt_clave = ft.TextField(label="Contraseña", password=True, can_reveal_password=True, width=320)

    def on_login_click(e):
        u = txt_usuario.value.strip()
        c = txt_clave.value.strip()
        if not u or not c:
            mostrar_banner("Debes ingresar usuario y contraseña.", es_error=True)
            return
        try:
            sesion = repo_usuario.validar(database.get_connection(), u, c)
            if sesion:
                estado["sesion"] = sesion
                txt_clave.value = ""
                mostrar_banner(f"Acceso concedido ({sesion['usuario']} - {sesion['rol']}).")
                mostrar_vista_principal()
            else:
                mostrar_banner("Usuario o contraseña incorrectos.", es_error=True)
        except oracledb.Error as err:
            mostrar_banner(f"Error de conexión con Oracle: {err}", es_error=True)

    def mostrar_vista_login():
        page.controls.clear()
        page.add(
            ft.Column(
                [
                    ft.Text("EcoTech Solutions — Inicio de sesión", size=22, weight=ft.FontWeight.BOLD),
                    txt_usuario,
                    txt_clave,
                    ft.Button("Iniciar sesión", on_click=on_login_click),
                    banner_msg,
                ],
                spacing=12,
            )
        )
        page.update()

    # Vista principal centrada en el proyecto
    txt_id_proy = ft.TextField(label="ID Proyecto", width=150)
    txt_nom_proy = ft.TextField(label="Nombre Proyecto", width=280)
    txt_lugar_proy = ft.TextField(label="Lugar del Proyecto (ciudad/zona)", width=260)
    txt_dept_id = ft.TextField(label="Department ID", width=150)
    txt_emp_id = ft.TextField(label="Employee ID", width=150)

    lbl_proy_activo = ft.Text("Proyecto activo: ninguno", weight=ft.FontWeight.BOLD, size=15)
    txt_res_clima = ft.Text("Clima del proyecto: sin consultar aún", selectable=True)

    txt_mon_origen = ft.TextField(label="Moneda origen (ej: USD)", width=150)
    txt_mon_destino = ft.TextField(label="Moneda destino (ej: CLP)", width=150)
    txt_monto_proy = ft.TextField(label="Monto del proyecto", width=180)
    txt_res_moneda = ft.Text("", selectable=True)

    txt_adm_user = ft.TextField(label="Nuevo usuario", width=180)
    txt_adm_pass = ft.TextField(label="Nueva contraseña", password=True, width=180)
    txt_adm_rol = ft.TextField(label="Rol (ADMIN/USER)", value="USER", width=140)

    def consultar_clima_de_proyecto(proy: Proyecto, guardar_en_bd: bool = True):
        lugar = (proy.obtener_lugar() or "").strip()
        if not lugar:
            txt_res_clima.value = "El proyecto no tiene lugar registrado."
            page.update()
            return False, "El proyecto no tiene lugar registrado."
        if not api_key_clima:
            txt_res_clima.value = "Falta la clave de clima en .env"
            page.update()
            return False, "Falta la clave de clima en .env"
        try:
            info, err = APIClima(api_key_clima).obtener_clima(lugar)
            if err or not info:
                txt_res_clima.value = err or "No se pudo obtener el clima del proyecto."
                page.update()
                return False, txt_res_clima.value

            txt_res_clima.value = (
                f"Proyecto '{proy.obtener_nombre_proyecto()}' | Lugar: {proy.obtener_lugar()} "
                f"({info['location']['name']}) -> {info['current']['temp_c']} °C, "
                f"{info['current']['condition']['text']}, Humedad: {info['current']['humidity']}%"
            )
            if guardar_en_bd:
                ok_db, msg_db = repo_clima.guardar(database.get_connection(), info)
                page.update()
                return ok_db, msg_db
            page.update()
            return True, "Clima del proyecto actualizado."
        except requests.exceptions.RequestException as err:
            txt_res_clima.value = f"Error de conexión con la API de clima: {err}"
            page.update()
            return False, txt_res_clima.value
        except oracledb.Error as err:
            txt_res_clima.value = f"Error al guardar clima en Oracle: {err}"
            page.update()
            return False, txt_res_clima.value

    def actualizar_proyecto_activo(proy: Proyecto | None, consultar_clima: bool = False):
        estado["proyecto_actual"] = proy
        if proy:
            lbl_proy_activo.value = (
                f"Proyecto activo: [{proy.obtener_id_proyecto()}] {proy.obtener_nombre_proyecto()} "
                f"| Lugar: {proy.obtener_lugar() or 'Sin lugar'} "
                f"| Dept: {proy.obtener_department_id()} | Emp: {proy.obtener_employee_id()}"
            )
            if consultar_clima:
                return consultar_clima_de_proyecto(proy, guardar_en_bd=True)
        else:
            lbl_proy_activo.value = "Proyecto activo: ninguno"
            txt_res_clima.value = "Clima del proyecto: sin consultar aún"
        page.update()
        return True, ""

    def on_guardar_proyecto(e):
        try:
            id_p = int(txt_id_proy.value.strip())
            nom_p = txt_nom_proy.value.strip()
            lugar_p = txt_lugar_proy.value.strip()
            dept_p = int(txt_dept_id.value.strip())
            emp_p = int(txt_emp_id.value.strip())

            if not nom_p or not lugar_p:
                mostrar_banner("Nombre y lugar del proyecto son obligatorios.", es_error=True)
                return

            proy = Proyecto(id_p, nom_p, dept_p, emp_p, lugar_p)
            ok, msg = repo_proyecto.guardar(database.get_connection(), proy)
            if not ok:
                mostrar_banner(msg, es_error=True)
                return

            ok_clima, msg_clima = actualizar_proyecto_activo(proy, consultar_clima=True)
            mostrar_banner(f"{msg} {msg_clima}".strip(), es_error=not ok_clima)
        except ValueError:
            mostrar_banner("ID Proyecto, Department ID y Employee ID deben ser números.", es_error=True)
        except oracledb.Error as err:
            mostrar_banner(f"Error BD: {err}", es_error=True)

    def on_buscar_proyecto(e):
        try:
            proy = repo_proyecto.obtener_por_id(database.get_connection(), int(txt_id_proy.value.strip()))
            if proy:
                txt_nom_proy.value = str(proy.obtener_nombre_proyecto())
                txt_lugar_proy.value = str(proy.obtener_lugar())
                txt_dept_id.value = str(proy.obtener_department_id())
                txt_emp_id.value = str(proy.obtener_employee_id())
                ok_clima, msg_clima = actualizar_proyecto_activo(proy, consultar_clima=True)
                mostrar_banner(f"Proyecto cargado. {msg_clima}".strip(), es_error=not ok_clima)
            else:
                actualizar_proyecto_activo(None)
                mostrar_banner("Proyecto no encontrado.", es_error=True)
        except ValueError:
            mostrar_banner("Ingresa un ID numérico válido.", es_error=True)
        except oracledb.Error as err:
            mostrar_banner(f"Error BD: {err}", es_error=True)

    def on_refrescar_clima_proyecto(e):
        if estado["proyecto_actual"] is None:
            mostrar_banner("Primero crea o busca un proyecto.", es_error=True)
            return
        ok, msg = consultar_clima_de_proyecto(estado["proyecto_actual"], guardar_en_bd=True)
        mostrar_banner(msg, es_error=not ok)

    def on_convertir_moneda_proyecto(e):
        if estado["proyecto_actual"] is None:
            mostrar_banner("Primero crea o busca un proyecto.", es_error=True)
            return
        if not api_key_moneda:
            mostrar_banner("Falta moneda_api_key en .env", es_error=True)
            return
        origen = txt_mon_origen.value.strip().upper()
        destino = txt_mon_destino.value.strip().upper()
        if not origen or not destino:
            mostrar_banner("Ingresa ambas monedas.", es_error=True)
            return
        try:
            monto = float(txt_monto_proy.value.strip())
            if monto <= 0:
                mostrar_banner("El monto debe ser mayor que cero.", es_error=True)
                return
            data, err = APIMoneda(api_key_moneda).convertir(origen, destino, monto)
            if err or not data:
                mostrar_banner(err or "Error al convertir.", es_error=True)
                return
            tasa = data.get("conversion_rate")
            resultado = round(data.get("conversion_result", 0), 2)
            txt_res_moneda.value = (
                f"Proyecto '{estado['proyecto_actual'].obtener_nombre_proyecto()}' | "
                f"Tasa: {tasa} | {monto} {origen} = {resultado} {destino}"
            )
            ok, msg = repo_moneda.guardar(database.get_connection(), origen, destino, monto, tasa, resultado)
            mostrar_banner(msg, es_error=not ok)
        except ValueError:
            mostrar_banner("Monto inválido.", es_error=True)
        except requests.exceptions.RequestException as err:
            mostrar_banner(f"Error de conexión API moneda: {err}", es_error=True)
        except oracledb.Error as err:
            mostrar_banner(f"Error BD moneda: {err}", es_error=True)

    def on_registrar_usuario_admin(e):
        u = txt_adm_user.value.strip()
        c = txt_adm_pass.value.strip()
        r = (txt_adm_rol.value or "USER").strip().upper()
        if not u or not c:
            mostrar_banner("Ingresa usuario y contraseña.", es_error=True)
            return
        try:
            ok, msg = repo_usuario.registrar(database.get_connection(), u, c, r)
            mostrar_banner(msg, es_error=not ok)
            if ok:
                txt_adm_user.value = ""
                txt_adm_pass.value = ""
        except oracledb.Error as err:
            mostrar_banner(f"Error BD usuario: {err}", es_error=True)

    def mostrar_vista_principal():
        page.controls.clear()
        controles = [
            ft.Row(
                [
                    ft.Text("EcoTech Solutions — Gestión por Proyecto", size=20, weight=ft.FontWeight.BOLD),
                    ft.Button("Cerrar sesión", on_click=lambda _: mostrar_vista_login()),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            ft.Row([txt_id_proy, txt_nom_proy, txt_lugar_proy]),
            ft.Row([txt_dept_id, txt_emp_id]),
            ft.Row(
                [
                    ft.Button("Guardar proyecto", on_click=on_guardar_proyecto),
                    ft.Button("Buscar proyecto y ver clima", on_click=on_buscar_proyecto),
                ]
            ),
            ft.Divider(),
            lbl_proy_activo,
            ft.Row([ft.Button("Actualizar clima del proyecto", on_click=on_refrescar_clima_proyecto)]),
            txt_res_clima,
            ft.Divider(),
            ft.Text("Conversión de moneda del proyecto", size=16, weight=ft.FontWeight.BOLD),
            ft.Row([txt_mon_origen, txt_mon_destino, txt_monto_proy]),
            ft.Button("Convertir y guardar moneda", on_click=on_convertir_moneda_proyecto),
            txt_res_moneda,
        ]
        if estado["sesion"] and estado["sesion"]["rol"] == "ADMIN":
            controles.extend([
                ft.Divider(),
                ft.Text("Admin — Registrar usuario en BD", size=16, weight=ft.FontWeight.BOLD),
                ft.Row([txt_adm_user, txt_adm_pass, txt_adm_rol]),
                ft.Button("Registrar usuario", on_click=on_registrar_usuario_admin),
            ])
        controles.extend([ft.Divider(), banner_msg])
        page.add(ft.Column(controles, spacing=10))
        page.update()

    mostrar_vista_login()


if __name__ == "__main__":
    ft.run(main)