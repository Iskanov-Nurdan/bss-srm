proxy_http_version 1.1;
proxy_set_header Host $http_host;
proxy_set_header X-Real-IP $remote_addr;
# ПЕРЕЗАПИСЬ (не $proxy_add_x_forwarded_for): клиент не может подделать цепочку (ARCHITECTURE §13)
proxy_set_header X-Forwarded-For $remote_addr;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Forwarded-Host $http_host;
proxy_set_header Connection "";
proxy_connect_timeout 5s;
# proxy_read_timeout задаётся в каждом location (дубль директивы в блоке - ошибка nginx)
proxy_send_timeout 120s;
