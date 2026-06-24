FROM python:3.11-slim

WORKDIR /app

# Install uv
RUN pip install uv

# Copy dependency file and install
COPY pyproject.toml .
RUN uv sync

# Copy application code
COPY . .

EXPOSE 8000

# Run with uv so it uses the managed venv
CMD ["uv", "run", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-keep-alive", "300"]
