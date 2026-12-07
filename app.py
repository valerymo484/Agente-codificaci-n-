import os

import streamlit as st

from agent import CodingAgent

st.set_page_config(page_title="Agente de Codificación IA", page_icon="🤖")
st.title("🤖 Agente de Codificación IA")
st.caption("Python + Gemini · Proyecto Integrador Final · TIA-311")

# La clave se toma de los secretos de Streamlit; si no existe, se pide en la barra lateral
api_key = os.environ.get("GEMINI_API_KEY", "")
if not api_key:
    try:
        api_key = st.secrets.get("GEMINI_API_KEY", "")
    except Exception:
        api_key = ""
with st.sidebar:
    if not api_key:
        api_key = st.text_input("Gemini API key", type="password")
    st.markdown("**Ejemplos de tareas**")
    st.markdown(
        "- Crea una calculadora de IMC con pruebas\n"
        "- Escribe una función que valide cédulas dominicanas y pruébala\n"
        "- Arregla este código: `print(1/0)`"
    )
    if st.button("Reiniciar conversación"):
        st.session_state.clear()
        st.rerun()

if not api_key:
    st.info("Ingresa tu API key de Gemini en la barra lateral para comenzar.")
    st.stop()

if "agent" not in st.session_state:
    st.session_state.agent = CodingAgent(api_key)
    st.session_state.messages = []

agent: CodingAgent = st.session_state.agent

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if m.get("trace"):
            with st.expander("🔧 Acciones del agente"):
                st.code("\n".join(m["trace"]))

if prompt := st.chat_input("Describe la tarea de programación..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Trabajando..."):
            try:
                answer = agent.ask(prompt)
            except Exception as e:
                answer = f"Ocurrió un error: {e}"
        st.markdown(answer)
        trace = list(agent.trace)
        if trace:
            with st.expander("🔧 Acciones del agente"):
                st.code("\n".join(trace))
    st.session_state.messages.append({"role": "assistant", "content": answer, "trace": trace})

# Archivos generados por el agente
files = sorted(
    p
    for p in agent.workspace.rglob("*")
    if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
)
if files:
    st.divider()
    st.subheader("📁 Archivos generados")
    for p in files:
        rel = p.relative_to(agent.workspace)
        with st.expander(str(rel)):
            st.code(p.read_text(encoding="utf-8", errors="replace"), language="python")
            st.download_button("Descargar", p.read_bytes(), file_name=p.name, key=f"dl_{rel}")
