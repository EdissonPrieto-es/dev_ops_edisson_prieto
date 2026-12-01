# Pruebas de stress (Locust)

Se ejecutan contra el ALB de Fargate para observar el comportamiento en New Relic
(`devops-flask-fargate`). El token no se guarda en el repo: se lee de `API_TOKEN`.

```bash
python3 -m venv .venv-stress && source .venv-stress/bin/activate
pip install -r stress/requirements.txt

export API_TOKEN=$(aws ssm get-parameter --name /devops-flask/API_TOKEN --with-decryption \
  --query Parameter.Value --output text)
export HOST=http://devops-flask-alb-1748837560.us-east-1.elb.amazonaws.com
```

**Con interfaz web** (para subir usuarios a mano, útil en el video): `locust -f stress/locustfile.py --host $HOST`
y abrir http://localhost:8089.

**Escenario completo por etapas (~19 min)**, sin interfaz y con reporte:
```bash
locust -f stress/locustfile.py,stress/shape.py --host $HOST --headless \
  --csv stress/resultados --html stress/resultados.html
```

| Etapa | Duración | Usuarios |
|---|---|---|
| Calentamiento | 2 min | 5 |
| Carga normal | 5 min | 20 |
| Pico | 5 min | 60 |
| Saturación | 5 min | 150 |
| Recuperación | 2 min | 5 |

`BlacklistUser` (80 % de los usuarios) hace altas y consultas; `ErrorUser` (20 %) genera 401, 400 y 409 a
propósito para alimentar el análisis de errores. En Locust esos errores esperados cuentan como éxito.
