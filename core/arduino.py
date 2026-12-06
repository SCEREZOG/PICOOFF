from time import sleep
import re

try:
    import serial
except ImportError:  # Permite ejecutar el contrato con un puerto simulado.
    class _SerialNoDisponible(Exception):
        pass

    class _SerialSinPyserial:
        SerialException = _SerialNoDisponible

        @staticmethod
        def Serial(**kwargs):
            raise _SerialNoDisponible("pyserial no está instalado; no hay conexión física disponible.")

    serial = _SerialSinPyserial()


ESCENARIOS_ARDUINO = {
    1: "normal",
    2: "sobrecorriente",
    3: "tension_baja",
    4: "frecuencia_baja",
    5: "arranque"
}


class ArduinoPICOFF:
    """Gestiona la comunicación serial con el selector físico de PICOFF."""

    def __init__(self, puerto="COM3", velocidad=9600, timeout=1):
        self.puerto = puerto
        self.velocidad = velocidad
        self.timeout = timeout
        self.conexion = None
        self.ultimo_codigo = None

    @property
    def conectado(self):
        return self.conexion is not None and self.conexion.is_open

    def conectar(self):
        """Abre el puerto serial y espera el reinicio del Arduino."""
        if self.conectado:
            return True

        try:
            self.conexion = serial.Serial(
                port=self.puerto,
                baudrate=self.velocidad,
                timeout=self.timeout
            )
            sleep(4)
            return True
        except serial.SerialException as error:
            self.conexion = None
            raise ConnectionError(
                f"No se pudo conectar con Arduino en {self.puerto}: {error}"
            ) from error

    def leer_mensaje(self):
        """Lee y valida un mensaje PICOFF recibido por serial."""
        if not self.conectado:
            raise ConnectionError("Arduino no está conectado.")

        linea = self.conexion.readline().decode(
            "utf-8",
            errors="replace"
        ).strip()

        if not linea:
            return None

        coincidencia = re.fullmatch(r"PICOFF:(\d+)", linea)
        if coincidencia is None:
            return None

        codigo = int(coincidencia.group(1))

        if codigo not in ESCENARIOS_ARDUINO:
            return None

        if codigo == self.ultimo_codigo:
            return None

        self.ultimo_codigo = codigo

        return {
            "codigo_arduino": codigo,
            "tipo_escenario": ESCENARIOS_ARDUINO[codigo]
        }

    def cerrar(self):
        """Libera el puerto serial."""
        if self.conexion is not None:
            if self.conexion.is_open:
                self.conexion.close()
            self.conexion = None
