# CSP только для SPA. style-src 'unsafe-inline': FullCalendar/Recharts/Radix вставляют <style>/style-атрибуты.
add_header Content-Security-Policy "default-src 'self'; connect-src 'self' wss:; img-src 'self' blob: data:; frame-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; style-src 'self' 'unsafe-inline'; font-src 'self' data:; base-uri 'self'; form-action 'self'" always;
