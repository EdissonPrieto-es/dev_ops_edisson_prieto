"""Perfil de carga por etapas (se activa pasándolo junto al locustfile).

  locust -f stress/locustfile.py,stress/shape.py --headless --host http://<ALB>

Etapa          Duración   Usuarios   Objetivo
calentamiento  2 min      5          línea base de latencia y Apdex
carga normal   5 min      20         comportamiento esperado
pico           5 min      60         degradación de latencia, primeras alertas
saturación     5 min      150        saturación de CPU (0,25 vCPU), errores 5xx / timeouts
recuperación   2 min      5          cierre de las alertas y vuelta a la normalidad
"""
from locust import LoadTestShape

STAGES = [
    # (fin de la etapa en segundos, usuarios, usuarios nuevos por segundo)
    (120, 5, 5),
    (420, 20, 5),
    (720, 60, 10),
    (1020, 150, 15),
    (1140, 5, 20),
]


class StagedLoad(LoadTestShape):
    def tick(self):
        run_time = self.get_run_time()
        for end, users, spawn_rate in STAGES:
            if run_time < end:
                return users, spawn_rate
        return None
