import hashlib
import os
from dotenv import load_dotenv
import oracledb
import requests

load_dotenv()

USUARIO_VALIDO = "admin"
CLAVE_HASH = hashlib.sha256("ecotech123".encode("utf-8")).hexdigest()


class Proyecto:
    def __init__(self, id, nombre, pais, ciudad, fecha_entrega):
        self.__id = id
        self.__nombre = nombre
        self.__pais = pais
        self.__ciudad = ciudad
        self.__fecha_entrega = fecha_entrega

    def obtener_id(self):
        return self.__id

    def obtener_nombre(self):
        return self.__nombre

    def obtener_pais(self):
        return self.__pais

    def obtener_ciudad(self):
        return self.__ciudad

    def obtener_fecha_entrega(self):
        return self.__fecha_entrega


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


class RepositorioProyecto:
    def __init__(self):
        pass

    def guardar(self, connection: oracledb.Connection, proyecto: Proyecto):
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute(
                statement=(
                    "INSERT INTO PROYECTOS(id_proyecto, nombre, pais, ciudad, fecha_entrega) "
                    "VALUES (:id_proyecto, :nombre, :pais, :ciudad, :fecha_entrega)"
                ),
                parameters={
                    "id_proyecto": proyecto.obtener_id(),
                    "nombre": proyecto.obtener_nombre(),
                    "pais": proyecto.obtener_pais(),
                    "ciudad": proyecto.obtener_ciudad(),
                    "fecha_entrega": proyecto.obtener_fecha_entrega(),
                },
            )
            connection.commit()
            print("Proyecto guardado en Oracle.")
        except oracledb.Error:
            connection.rollback()
            print("No se pudo guardar el proyecto en la base de datos.")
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
            return response.json()
        if response.status_code == 400:
            print("Ciudad no encontrada.")
        else:
            print("Error al consultar el clima.")
        return None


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
            print("Clima guardado en Oracle.")
        except oracledb.Error:
            connection.rollback()
            print("No se pudo guardar el clima en la base de datos.")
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
                return data
            print("No se pudo realizar la conversión.")
        elif response.status_code in (401, 403, 404):
            print("Revisa la clave o los códigos de moneda.")
        else:
            print("Error al consultar el tipo de cambio.")
        return None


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
            print("Conversión guardada en Oracle.")
        except oracledb.Error:
            connection.rollback()
            print("No se pudo guardar la conversión en la base de datos.")
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()


def login():
    usuario = input("Usuario: ").strip()
    clave = input("Contraseña: ").strip()

    if usuario == "" or clave == "":
        print("Debes ingresar usuario y contraseña.")
        return False

    clave_hash_ingresada = hashlib.sha256(clave.encode("utf-8")).hexdigest()
    if usuario == USUARIO_VALIDO and clave_hash_ingresada == CLAVE_HASH:
        print("Acceso concedido.")
        return True

    print("Usuario o contraseña incorrectos.")
    return False


if __name__ == "__main__":
    if not login():
        raise SystemExit

    database = Database(
        user=os.getenv("user"),
        password=os.getenv("password"),
        dsn=os.getenv("dsn"),
    )

    # 1. Consulta de clima
    api_key_clima = os.getenv("token_weather_api") or os.getenv("weather_api_token")
    ciudad = input("Ingrese la ciudad: ").strip()

    try:
        if not api_key_clima:
            print("Falta la clave de clima en el .env")
        elif ciudad == "":
            print("Debes escribir una ciudad")
        else:
            api_clima = APIClima(token=api_key_clima)
            informacion_climatica = api_clima.obtener_clima(location=ciudad)
            if informacion_climatica:
                print("Ciudad:", informacion_climatica["location"]["name"])
                print("Temperatura (°C):", informacion_climatica["current"]["temp_c"])
                print("Condición:", informacion_climatica["current"]["condition"]["text"])
                print("Humedad (%):", informacion_climatica["current"]["humidity"])

                repo_clima = RepositorioClima()
                repo_clima.guardar(
                    connection=database.get_connection(),
                    informacion_climatica=informacion_climatica,
                )
    except requests.exceptions.Timeout:
        print("Timeout")
    except requests.exceptions.RequestException:
        print("Error de conexión")
    except oracledb.Error:
        print("Error de conexión con la base de datos.")

    # 2. Consulta de tipo de cambio
    api_key_moneda = os.getenv("moneda_api_key")
    moneda_origen = input("Moneda de origen (ej: USD, CLP): ").strip().upper()
    moneda_destino = input("Moneda de destino (ej: CLP, EUR): ").strip().upper()
    monto_texto = input("Monto a convertir: ").strip()

    try:
        if not api_key_moneda:
            print("Falta la clave de moneda en el .env")
        elif moneda_origen == "" or moneda_destino == "":
            print("Debes escribir ambas monedas.")
        else:
            monto = float(monto_texto)
            if monto <= 0:
                print("El monto debe ser mayor que cero.")
            else:
                api_moneda = APIMoneda(api_key=api_key_moneda)
                data_moneda = api_moneda.convertir(moneda_origen, moneda_destino, monto)
                if data_moneda:
                    tasa = data_moneda.get("conversion_rate")
                    resultado = round(data_moneda.get("conversion_result", 0), 2)
                    print("Tasa de cambio:", tasa)
                    print(f"{monto} {moneda_origen} equivalen a {resultado} {moneda_destino}")

                    repo_moneda = RepositorioMoneda()
                    repo_moneda.guardar(
                        connection=database.get_connection(),
                        moneda_origen=moneda_origen,
                        moneda_destino=moneda_destino,
                        monto=monto,
                        tasa=tasa,
                        resultado=resultado,
                    )
    except ValueError:
        print("El monto debe ser un número.")
    except requests.exceptions.Timeout:
        print("Timeout")
    except requests.exceptions.RequestException:
        print("Error de conexión")
    except oracledb.Error:
        print("Error de conexión con la base de datos.")