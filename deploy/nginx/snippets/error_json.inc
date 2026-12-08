# JSON вместо HTML для ошибок, которые генерирует сам nginx (контракт §0.2).
# Ответы backend (в т.ч. его собственные JSON 4xx/5xx) не перехватываются: proxy_intercept_errors off.
error_page 413 = @err_413;
error_page 429 = @err_429;
error_page 502 = @err_502;
error_page 503 = @err_503;
error_page 504 = @err_504;

location @err_413 {
  internal;
  default_type application/json;
  include /etc/nginx/snippets/security_headers.inc;
  add_header Cache-Control "no-store" always;
  return 413 '{"error":{"code":"file_too_large","message":"Файл больше допустимого размера","details":{}}}';
}
location @err_429 {
  internal;
  default_type application/json;
  include /etc/nginx/snippets/security_headers.inc;
  add_header Cache-Control "no-store" always;
  add_header Retry-After "60" always;
  return 429 '{"error":{"code":"throttled","message":"Слишком много запросов, попробуйте позже","details":{}}}';
}
location @err_502 {
  internal;
  default_type application/json;
  include /etc/nginx/snippets/security_headers.inc;
  add_header Cache-Control "no-store" always;
  return 502 '{"error":{"code":"service_unavailable","message":"Сервис временно недоступен","details":{}}}';
}
location @err_503 {
  internal;
  default_type application/json;
  include /etc/nginx/snippets/security_headers.inc;
  add_header Cache-Control "no-store" always;
  return 503 '{"error":{"code":"service_unavailable","message":"Сервис временно недоступен","details":{}}}';
}
location @err_504 {
  internal;
  default_type application/json;
  include /etc/nginx/snippets/security_headers.inc;
  add_header Cache-Control "no-store" always;
  return 504 '{"error":{"code":"service_unavailable","message":"Сервис временно недоступен","details":{}}}';
}
