FROM python:3.13-alpine
RUN pip install --no-cache-dir "aiohttp>=3.9,<4"
WORKDIR /opt/ma-skip
COPY skip.py words.txt ./
ENV PYTHONDONTWRITEBYTECODE=1
CMD ["python", "-u", "skip.py"]
