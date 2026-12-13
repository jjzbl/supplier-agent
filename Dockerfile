FROM python:3.12-slim
WORKDIR /supplier-agent
COPY . /supplier-agent
RUN pip install -r requirements.txt
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]