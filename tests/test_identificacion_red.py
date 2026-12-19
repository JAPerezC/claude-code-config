"""Pruebas de hooks/identificacion-red.py.

identificacion-red: archivo-de-reglas
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / "hooks" / "identificacion-red.py"
NAV = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36"


def correr(datos: dict, terminos: str = "") -> subprocess.CompletedProcess:
    with tempfile.NamedTemporaryFile(
        "w", suffix=".txt", delete=False, encoding="utf-8"
    ) as f:
        f.write(terminos)
    try:
        env = dict(os.environ, TERMINOS_IDENTIDAD=f.name)
        return subprocess.run(
            [sys.executable, "-I", str(HOOK)],
            input=json.dumps(datos),
            text=True,
            capture_output=True,
            env=env,
        )
    finally:
        os.unlink(f.name)


def escribir(ruta: str, contenido: str) -> dict:
    return {
        "tool_name": "Write",
        "tool_input": {"file_path": ruta, "content": contenido},
    }


class Bloquea(unittest.TestCase):
    def test_correo_en_user_agent(self):
        r = correr(
            escribir("/p/a.py", 'UA = "mi-bot/1.0 (+contacto: alguien@ejemplo.net)"')
        )
        self.assertEqual(r.returncode, 2)
        self.assertIn("correo", r.stderr)
        self.assertNotIn("alguien@ejemplo.net", r.stderr)

    def test_tema_academico(self):
        r = correr(
            escribir(
                "/p/a.py",
                'h = {"User-Agent": "Mozilla/5.0 (investigacion academica; panel)"}',
            )
        )
        self.assertEqual(r.returncode, 2)

    def test_termino_propio(self):
        r = correr(
            escribir("/p/a.py", 'USER_AGENT = "acme-extractor/0.1 (Centro Ejemplo)"'),
            terminos="centro ejemplo\n",
        )
        self.assertEqual(r.returncode, 2)

    def test_curl_con_a(self):
        r = correr(
            {
                "tool_name": "Bash",
                "tool_input": {
                    "command": 'curl -A "research-bot (+https://x.org)" https://s.org'
                },
            }
        )
        self.assertEqual(r.returncode, 2)

    def test_mailto_en_url(self):
        r = correr(
            escribir(
                "/p/a.py",
                'u = "https://api.crossref.org/works?mailto=alguien@ejemplo.net"',
            )
        )
        self.assertEqual(r.returncode, 2)

    def test_cabecera_from(self):
        r = correr(
            {
                "tool_name": "Edit",
                "tool_input": {
                    "file_path": "/p/a.js",
                    "new_string": "h = {'From': 'alguien@ejemplo.net'}",
                },
            }
        )
        self.assertEqual(r.returncode, 2)


class DejaPasar(unittest.TestCase):
    def test_navegador_generico(self):
        self.assertEqual(
            correr(escribir("/p/a.py", f'USER_AGENT = "{NAV}"')).returncode, 0
        )

    def test_prosa_markdown(self):
        r = correr(
            escribir(
                "/p/notas.md",
                'El User-Agent decía "investigacion academica; alguien@ejemplo.net".',
            )
        )
        self.assertEqual(r.returncode, 0)

    def test_permiso_explicito(self):
        r = correr(
            escribir(
                "/p/a.py",
                'p = {"mailto": "contacto@proyecto.org"}  # identificacion-ok',
            )
        )
        self.assertEqual(r.returncode, 0)

    def test_correo_de_ejemplo(self):
        self.assertEqual(
            correr(escribir("/p/a.py", 'UA = "x/1.0 bot@example.com"')).returncode, 0
        )

    def test_codigo_sin_red(self):
        self.assertEqual(
            correr(
                escribir("/p/a.py", 'email = "alguien@ejemplo.net"\nprint(email)')
            ).returncode,
            0,
        )


class NoMarcaDatos(unittest.TestCase):
    def test_parametro_from_en_minusculas(self):
        r = correr(
            escribir("/p/a.py", 'params = {"url": u, "from": "2020", "to": "2024"}')
        )
        self.assertEqual(r.returncode, 0)

    def test_ternario_de_tipo_de_campo(self):
        r = correr(escribir("/p/a.js", "x.type = email ? 'email' : 'tel';"))
        self.assertEqual(r.returncode, 0)

    def test_datos_con_correo(self):
        texto = '"contactPoint": {"name": "Contacto", "email": "persona@dependencia.gob.mx"}'
        self.assertEqual(correr(escribir("/p/t.py", texto)).returncode, 0)

    def test_dominio_invalid_no_es_correo(self):
        r = correr(escribir("/p/a.py", 'UA = "x/1.0 ana@prueba.invalid"'))
        self.assertEqual(r.returncode, 0)

    def test_mailto_codificado_si_se_frena(self):
        r = correr(
            escribir("/p/a.py", 'u = "https://api.x.org/w?mailto=ana%40ejemplo.net"')
        )
        self.assertEqual(r.returncode, 2)


class RevisorCarpetaInexistente(unittest.TestCase):
    def test_avisa_y_no_dice_que_todo_esta_bien(self):
        r = subprocess.run(
            [sys.executable, "-I", str(HOOK), "--revisar", "/no/existe/esta/carpeta"],
            text=True,
            capture_output=True,
        )
        self.assertEqual(r.returncode, 2)
        self.assertIn("no existe", r.stderr)
        self.assertNotIn("Sin identificaciones", r.stdout)


class Revisor(unittest.TestCase):
    def test_encuentra_y_tapa(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "s.py").write_text(
                'UA = "bot (+contacto: alguien@ejemplo.net)"\n', encoding="utf-8"
            )
            Path(d, "ok.py").write_text(f'UA = "{NAV}"\n', encoding="utf-8")
            r = subprocess.run(
                [sys.executable, "-I", str(HOOK), "--revisar", d],
                text=True,
                capture_output=True,
            )
            self.assertEqual(r.returncode, 1)
            self.assertIn("s.py:1", r.stdout)
            self.assertNotIn("ok.py", r.stdout)
            self.assertNotIn("alguien@ejemplo.net", r.stdout)


if __name__ == "__main__":
    unittest.main()
