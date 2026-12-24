FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY .streamlit .streamlit
COPY src src
COPY models models
COPY reports reports
ENV PYTHONPATH=/app/src
RUN useradd --create-home app && mkdir journal && chown app journal
USER app
EXPOSE 8000
CMD ["uvicorn", "fraudshield.api:app", "--host", "0.0.0.0", "--port", "8000"]
