FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    AUTOTOM_PROJECT_ROOT=/workspace/autotom_climate_engine

WORKDIR /workspace/autotom_climate_engine

COPY requirements.txt pyproject.toml README.md ./
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

COPY src ./src
RUN pip install --no-cache-dir -e .

VOLUME ["/workspace/autotom_climate_engine"]

ENTRYPOINT ["autotom-climate"]
CMD ["run", "--config", "configs/riseholme_demo.yaml"]
