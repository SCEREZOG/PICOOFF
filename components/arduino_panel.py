import streamlit as st

from core.arduino import ArduinoPICOFF
from core.servicio import ejecutar_analisis_arduino


def _mostrar_resultado(resultado):
    escenario = resultado["escenario"]
    lectura = resultado["lectura"]
    maquina = resultado["maquina"]

    st.success(
        f"Análisis registrado: {maquina['codigo']} · "
        f"{escenario['tipo']} · Escenario #{escenario['id']}"
    )

    st.caption(
        "Arduino selecciona el escenario. "
        "Las variables eléctricas de este análisis son simuladas."
    )

    columnas = st.columns(4)
    columnas[0].metric("Tensión", f"{lectura['tension_v']:.1f} V")
    columnas[1].metric("Corriente", f"{lectura['corriente_a']:.2f} A")
    columnas[2].metric("Frecuencia", f"{lectura['frecuencia_hz']:.2f} Hz")
    columnas[3].metric("Factor de potencia", f"{lectura['factor_potencia']:.2f}")

    st.write(
        f"**Potencia activa:** {lectura['potencia_activa_kw']:.2f} kW"
    )
    st.write(
        f"**Potencia aparente:** {lectura['potencia_aparente_kva']:.2f} kVA"
    )
    st.write(
        f"**Potencia reactiva:** {lectura['potencia_reactiva_kvar']:.2f} kVAr"
    )

    diagnosticos = resultado["diagnosticos"]

    st.markdown(f"**Diagnósticos encontrados: {len(diagnosticos)}**")

    if not diagnosticos:
        st.success("No se detectaron anomalías en este análisis.")

    for diagnostico in diagnosticos:
        mensaje = (
            f"**{diagnostico['tipo_anomalia']}** · "
            f"Severidad: {diagnostico['severidad']}\n\n"
            f"Variable: {diagnostico['variable_afectada']}\n\n"
            f"Valor detectado: {diagnostico['valor_detectado']} · "
            f"Referencia: {diagnostico['valor_referencia']}\n\n"
            f"Causa probable: {diagnostico['causa_probable']}\n\n"
            f"Recomendación: {diagnostico['recomendacion']}"
        )

        if diagnostico["severidad"].lower() == "alta":
            st.error(mensaje)
        else:
            st.warning(mensaje)


@st.fragment(run_every=1)
def _vigilar_arduino(maquina_id):
    arduino = st.session_state.get("arduino_picoff")

    if arduino is None or not arduino.conectado:
        st.info("Arduino desconectado. Conecta el dispositivo para comenzar.")
        return

    st.caption(f"Conectado al puerto {arduino.puerto} · Consultando selección física")

    try:
        resultado = ejecutar_analisis_arduino(
            arduino=arduino,
            maquina_id=str(maquina_id)
        )

        if resultado["estado"] == "completado":
            st.session_state["arduino_ultimo_resultado"] = resultado
            st.session_state["arduino_ultima_maquina"] = str(maquina_id)

    except Exception as error:
        st.error(f"Error de comunicación o análisis: {error}")
        try:
            arduino.cerrar()
        finally:
            st.session_state["arduino_picoff"] = None
        return

    ultimo = st.session_state.get("arduino_ultimo_resultado")
    ultima_maquina = st.session_state.get("arduino_ultima_maquina")

    if ultimo is not None and ultima_maquina == str(maquina_id):
        _mostrar_resultado(ultimo)
    else:
        st.info("Esperando un cambio en los interruptores DIP del Arduino.")


def mostrar_panel_arduino(maquina_id):
    st.subheader("Selector físico de escenarios · Arduino")

    if "arduino_picoff" not in st.session_state:
        st.session_state["arduino_picoff"] = None

    arduino = st.session_state.get("arduino_picoff")
    conectado = arduino is not None and arduino.conectado

    col1, col2 = st.columns(2)

    with col1:
        if st.button(
            "Conectar Arduino",
            key="btn_conectar_arduino",
            disabled=conectado,
            use_container_width=True
        ):
            nuevo_arduino = ArduinoPICOFF(puerto="COM3", velocidad=9600)

            try:
                nuevo_arduino.conectar()
                st.session_state["arduino_picoff"] = nuevo_arduino
                st.session_state.pop("arduino_ultimo_resultado", None)
                st.session_state.pop("arduino_ultima_maquina", None)
                st.success("Arduino conectado correctamente.")
            except Exception as error:
                st.session_state["arduino_picoff"] = None
                st.error(f"No se pudo conectar: {error}")

    with col2:
        if st.button(
            "Desconectar Arduino",
            key="btn_desconectar_arduino",
            disabled=not conectado,
            use_container_width=True
        ):
            arduino.cerrar()
            st.session_state["arduino_picoff"] = None
            st.info("Arduino desconectado.")

    st.divider()
    _vigilar_arduino(str(maquina_id))
