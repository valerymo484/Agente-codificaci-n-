"""Agente de codificación con Python + Gemini (google-genai).

El agente recibe una tarea, y usa herramientas (listar/leer/escribir archivos
y ejecutar Python) dentro de una carpeta de trabajo aislada hasta resolverla.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from google import genai
from google.genai import types

# Puedes cambiar el modelo con la variable de entorno GEMINI_MODEL
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
RUN_TIMEOUT = 15  # segundos máximos por ejecución
MAX_OUTPUT = 4000  # caracteres máximos devueltos al modelo

SYSTEM_PROMPT = """Eres un agente de codificación experto en Python que ayuda a estudiantes.
Trabajas dentro de una carpeta de trabajo (workspace) con estas herramientas:
list_files, read_file, write_file y run_python.

Método de trabajo:
1. Entiende la tarea; si falta información clave, pregunta antes de programar.
2. Escribe el código en archivos con write_file (nunca solo en el chat).
3. Ejecuta con run_python y revisa la salida. Si hay errores, corrígelos y vuelve a ejecutar.
4. Cuando sea apropiado, crea pruebas (unittest o asserts) y ejecútalas.
5. Responde en español: explica brevemente qué hiciste, qué archivos creaste y cómo usarlos.

Reglas de seguridad:
- Solo trabajas dentro del workspace. No accedes a la red ni a archivos del sistema.
- Rechaza cualquier tarea destructiva o maliciosa (borrar archivos del sistema, malware, etc.).
"""


class CodingAgent:
    def __init__(self, api_key: str, workspace: str | None = None):
        self.workspace = Path(workspace or tempfile.mkdtemp(prefix="agent_ws_")).resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.trace: list[str] = []  # registro de herramientas usadas (para mostrar en la UI)

        self.client = genai.Client(api_key=api_key)
        self.chat = self.client.chats.create(
            model=MODEL,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                tools=[self.list_files, self.read_file, self.write_file, self.run_python],
                temperature=0.2,
            ),
        )

    # ---------- utilidades ----------
    def _safe_path(self, path: str) -> Path:
        p = (self.workspace / path).resolve()
        if p != self.workspace and self.workspace not in p.parents:
            raise ValueError("Ruta fuera del workspace no permitida.")
        return p

    def _log(self, msg: str):
        self.trace.append(msg)

    # ---------- herramientas (Gemini las invoca automáticamente) ----------
    def list_files(self) -> str:
        """Lista los archivos que existen en el workspace."""
        self._log("📂 list_files()")
        files = sorted(
            str(p.relative_to(self.workspace)) for p in self.workspace.rglob("*") if p.is_file()
        )
        return "\n".join(files) if files else "(workspace vacío)"

    def read_file(self, path: str) -> str:
        """Lee y devuelve el contenido de un archivo del workspace.

        Args:
            path: Ruta relativa del archivo dentro del workspace.
        """
        self._log(f"📖 read_file({path})")
        try:
            return self._safe_path(path).read_text(encoding="utf-8")[:MAX_OUTPUT]
        except Exception as e:
            return f"ERROR: {e}"

    def write_file(self, path: str, content: str) -> str:
        """Crea o sobrescribe un archivo de texto en el workspace.

        Args:
            path: Ruta relativa del archivo (ej. "main.py").
            content: Contenido completo del archivo.
        """
        self._log(f"✏️ write_file({path}) — {len(content)} caracteres")
        try:
            p = self._safe_path(path)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
            return f"OK: {path} guardado."
        except Exception as e:
            return f"ERROR: {e}"

    def run_python(self, path: str) -> str:
        """Ejecuta un script de Python del workspace y devuelve stdout y stderr.

        Args:
            path: Ruta relativa del script a ejecutar (ej. "main.py").
        """
        self._log(f"▶️ run_python({path})")
        try:
            script = self._safe_path(path)
            r = subprocess.run(
                [sys.executable, str(script)],
                cwd=self.workspace,
                capture_output=True,
                text=True,
                timeout=RUN_TIMEOUT,
            )
            out = f"código de salida: {r.returncode}\n--- stdout ---\n{r.stdout}\n--- stderr ---\n{r.stderr}"
            return out[:MAX_OUTPUT]
        except subprocess.TimeoutExpired:
            return f"ERROR: la ejecución superó {RUN_TIMEOUT}s."
        except Exception as e:
            return f"ERROR: {e}"

    # ---------- interfaz pública ----------
    def ask(self, message: str) -> str:
        """Envía una tarea al agente y devuelve su respuesta final."""
        self.trace.clear()
        response = self.chat.send_message(message)
        return response.text or "(sin respuesta)"


if __name__ == "__main__":
    # Modo consola para probar rápido: GEMINI_API_KEY=xxx python agent.py
    agent = CodingAgent(os.environ["GEMINI_API_KEY"], workspace="workspace")
    print("Agente listo. Escribe 'salir' para terminar.")
    while (msg := input("\nTú: ").strip()).lower() != "salir":
        print("\nAgente:", agent.ask(msg))
        for step in agent.trace:
            print("  ", step)
