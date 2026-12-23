FROM python:3.13-slim

# Show print() output in the container logs right away (Dockge's log view)
ENV PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY *.py ./

# The database lives in /app/data, mounted from the server so it survives updates.
CMD ["python", "scheduler.py"]
