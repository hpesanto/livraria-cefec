# Serviço de backup: mesma versão do Postgres do banco (pg_dump/pg_restore compatíveis),
# rclone para a nuvem (Google Drive, OneDrive...) e gpg para criptografar.
FROM postgres:16-alpine

RUN apk add --no-cache python3 py3-pip rclone gnupg tzdata \
 && pip install --no-cache-dir --break-system-packages croniter==3.0.3

WORKDIR /app
COPY comum.py servico.py restaurar.py configurar_nuvem.py ./

ENV PYTHONUNBUFFERED=1 RCLONE_CONFIG=/config/rclone.conf
ENTRYPOINT []
CMD ["python3", "/app/servico.py"]
