# Общий набор location для основного server-блока (http в dev / https в prod).
include /etc/nginx/snippets/security_headers.inc;
include /etc/nginx/snippets/error_json.inc;

root /usr/share/nginx/html;
index index.html;

# --- WebSocket -> asgi (uvicorn) ---
location /ws/ {
  set $asgi http://asgi:8001;
  proxy_pass $asgi;
  proxy_http_version 1.1;
  proxy_set_header Upgrade $http_upgrade;
  proxy_set_header Connection $connection_upgrade;
  proxy_set_header Host $http_host;
  proxy_set_header X-Real-IP $remote_addr;
  proxy_set_header X-Forwarded-For $remote_addr;
  proxy_set_header X-Forwarded-Proto $scheme;
  proxy_read_timeout 3600s;
  proxy_send_timeout 3600s;
  proxy_buffering off;
}

# --- вход: rate limit ---
location = /api/v1/auth/login/ {
  limit_req zone=login burst=5 nodelay;
  set $backend http://backend:8000;
  proxy_pass $backend;
  include /etc/nginx/snippets/proxy_common.inc;
  proxy_read_timeout 120s;
}

# --- вход в Django admin: тот же лимит, что у API-логина ---
location = /admin/login/ {
  limit_req zone=login burst=5 nodelay;
  set $backend http://backend:8000;
  proxy_pass $backend;
  include /etc/nginx/snippets/proxy_common.inc;
  proxy_read_timeout 120s;
}

# --- скачивание файлов: без буферизации (стрим из S3 через backend) ---
location ~ ^/api/v1/(documents/[^/]+|tasks/[^/]+/attachments/[^/]+)/download/$ {
  set $backend http://backend:8000;
  proxy_pass $backend;
  include /etc/nginx/snippets/proxy_common.inc;
  proxy_buffering off;
  proxy_request_buffering off;
  proxy_read_timeout 300s;
}

# --- отчёты и экспорт: 60 с ---
location ^~ /api/v1/reports/ {
  set $backend http://backend:8000;
  proxy_pass $backend;
  include /etc/nginx/snippets/proxy_common.inc;
  proxy_read_timeout 60s;
}

# --- API, Swagger/schema, admin -> backend (gunicorn) ---
location ~ ^/(api|admin)/ {
  set $backend http://backend:8000;
  proxy_pass $backend;
  include /etc/nginx/snippets/proxy_common.inc;
  proxy_read_timeout 120s;
}

# --- статика Django (admin, swagger): общий volume с backend ---
location /static/ {
  alias /srv/static/;
  access_log off;
  expires 7d;
  include /etc/nginx/snippets/security_headers.inc;
}

# --- SPA: хэшированные ассеты кэшируются на год ---
location /assets/ {
  access_log off;
  include /etc/nginx/snippets/security_headers.inc;
  add_header Cache-Control "public, max-age=31536000, immutable";
  try_files $uri =404;
}

# --- SPA fallback; index.html не кэшируется ---
location / {
  include /etc/nginx/snippets/security_headers.inc;
  include /etc/nginx/snippets/csp_spa.inc;
  add_header Cache-Control "no-cache" always;
  try_files $uri /index.html;
}
