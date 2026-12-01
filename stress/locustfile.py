"""Pruebas de stress de la API de lista negra con Locust.

Variables de entorno:
  API_TOKEN  token estático Bearer (obligatorio; no se guarda en el repo)

Mezcla de tráfico (pensada para alimentar los análisis de New Relic):
  * BlacklistUser  - uso normal: altas (POST), consultas de emails que sí existen y que no (GET) -> latencia y DB.
  * ErrorUser      - tráfico defectuoso: sin token / token inválido (401), datos inválidos (400),
                     duplicados (409)                                                  -> errores.
"""
import os
import random
import uuid

from locust import HttpUser, between, task

TOKEN = os.environ.get("API_TOKEN", "")
AUTH = {"Authorization": f"Bearer {TOKEN}"}


def _email():
    return f"stress-{uuid.uuid4().hex[:12]}@example.com"


class BlacklistUser(HttpUser):
    weight = 8
    wait_time = between(0.2, 1.0)

    def on_start(self):
        self.created = []

    @task(3)
    def add_email(self):
        email = _email()
        with self.client.post(
            "/blacklists",
            json={"email": email, "app_uuid": str(uuid.uuid4()), "blocked_reason": "prueba de stress"},
            headers=AUTH,
            name="POST /blacklists",
            catch_response=True,
        ) as resp:
            if resp.status_code == 201:
                self.created.append(email)
                resp.success()
            else:
                resp.failure(f"esperaba 201, recibió {resp.status_code}")

    @task(5)
    def get_existing(self):
        if not self.created:
            return
        self.client.get(
            f"/blacklists/{random.choice(self.created)}",
            headers=AUTH,
            name="GET /blacklists/:email (existe)",
        )

    @task(2)
    def get_missing(self):
        self.client.get(
            f"/blacklists/{_email()}",
            headers=AUTH,
            name="GET /blacklists/:email (no existe)",
        )

    @task(1)
    def health(self):
        self.client.get("/health", name="GET /health")


class ErrorUser(HttpUser):
    """Genera errores esperados: se marcan como éxito en Locust para medirlos en New Relic."""

    weight = 2
    wait_time = between(0.5, 2.0)

    def on_start(self):
        self.known = _email()
        self.client.post(
            "/blacklists",
            json={"email": self.known, "app_uuid": str(uuid.uuid4())},
            headers=AUTH,
            name="POST /blacklists",
        )

    def _expect(self, resp, status):
        if resp.status_code == status:
            resp.success()
        else:
            resp.failure(f"esperaba {status}, recibió {resp.status_code}")

    @task(3)
    def without_token(self):
        with self.client.get(
            f"/blacklists/{_email()}", name="GET /blacklists/:email (sin token)", catch_response=True
        ) as resp:
            self._expect(resp, 401)

    @task(2)
    def invalid_token(self):
        with self.client.post(
            "/blacklists",
            json={"email": _email(), "app_uuid": str(uuid.uuid4())},
            headers={"Authorization": "Bearer token-invalido"},
            name="POST /blacklists (token inválido)",
            catch_response=True,
        ) as resp:
            self._expect(resp, 401)

    @task(3)
    def invalid_payload(self):
        with self.client.post(
            "/blacklists",
            json={"email": "no-es-un-email", "app_uuid": "no-es-uuid"},
            headers=AUTH,
            name="POST /blacklists (datos inválidos)",
            catch_response=True,
        ) as resp:
            self._expect(resp, 400)

    @task(2)
    def duplicate(self):
        with self.client.post(
            "/blacklists",
            json={"email": self.known, "app_uuid": str(uuid.uuid4())},
            headers=AUTH,
            name="POST /blacklists (duplicado)",
            catch_response=True,
        ) as resp:
            self._expect(resp, 409)
