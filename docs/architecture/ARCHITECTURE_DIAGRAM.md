# Диаграммы целевой архитектуры

## Контекст

```mermaid
flowchart TB
  Staff[Сотрудники] --> ONE((BSC ONE))
  Teach[Преподаватели] --> ONE
  Stud[Студенты и родители] --> ONE
  Guest[Лид-форма, проверка сертификата] --> ONE
  ONE --> SMTP[Почта]
  ONE <--> TG[Telegram / WhatsApp]
  ONE <--> GH[GitHub]
  ONE <--> Bank[Банк: выписки]
  ONE --> Acc[1С: выгрузка]
  ONE <--> PBX[Телефония]
```

## Контейнеры

```mermaid
flowchart LR
  C[SPA staff / portal] --> N[nginx: TLS, rate limit]
  N --> API[Django API gunicorn]
  N --> WS[ASGI uvicorn]
  API --> PG[(PostgreSQL)]
  API --> RD[(Redis)]
  API --> S3[(MinIO)]
  WS --> RD
  PG -. outbox .-> WRK[Celery workers]
  BEAT[Beat] --> RD --> WRK
  WRK --> PG
  WRK --> EXT[Внешние сервисы]
  WRK --> AV[ClamAV]
  API --> ERR[Трекинг ошибок / метрики]
```

## Модули и зависимости

```mermaid
flowchart TB
  subgraph Business
    edu[education] --- crm[crm]
    fin[finance] --- hr[hr + timekeeping]
    legal[legal] --- res[resources]
    itsm[itsm] --- ops[operations / requests]
    mgmt[tasks, projects, comms, knowledge]
  end
  subgraph Core
    acc[accounts] ; dir[directory] ; org[organizations]
    doc[documents] ; wf[workflow] ; ntf[notifications]
    aud[audit] ; plt[platform: outbox]
  end
  an[analytics] --> Business
  Business --> Core
  Core --> common
```

## Событие: оплата активирует зачисление

```mermaid
sequenceDiagram
  participant U as Кассир
  participant F as finance
  participant DB as PostgreSQL
  participant W as Worker
  participant E as education
  U->>F: POST /payments (Idempotency-Key)
  F->>DB: BEGIN; Payment, Allocation, Transaction, OutboxEvent; COMMIT
  F-->>U: 201
  W->>DB: взять OutboxEvent (SKIP LOCKED)
  W->>E: on payment.posted
  E->>DB: активировать Enrollment (идемпотентно)
  E->>DB: Notification
```
