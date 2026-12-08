FROM python:3.9-slim

WORKDIR /app

# PyMySQL pure-python hai, is liye gcc / libmysqlclient ki zaroorat nahi
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 5000
CMD ["python", "app.py"]
