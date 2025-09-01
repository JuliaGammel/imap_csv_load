## 1. Запуск
Скопировать шаблон
cp .env.example .env

`IMAP_*` - параметры почтового ящика.  
`DATABASE_URL` - строка подключения к postgres.  
`TEST_EMAIL` - e-mail тестового поставщика (этот адрес будет создан в БД с маппингом из тз при первом запуске для теста).
`POSTGRES_USER` - пользователь postgres.
В .env указать свои параметры по аналогии с .env.example

Через docker:
docker compose up -d
Проект будет доступен по адресу localhost:8000
Swagger: http://localhost:8000/docs

Через poetry: 
poetry install
poetry run alembic upgrade head
poetry run uvicorn app.main:app --host 0.0.0.0 --port 8000

## 2. Функционал

При первой миграции создается тестовая запись с поставщиком, указанным в .env TEST_EMAIL.
По вызову `/prices/load_from_mail` создается фоновая задача, который читает все непрочитанные сообщения во входящих
(опционально можно указать IMAP_FOLDER, чтобы выбрать папку), ищет там CSV файлы,
поставщика по базе, если есть совпадение - парсит CSV файл, загружая в базу записи.


## 3. Структура
test_imap/  
├─ alembic/ - миграции  
├─ app/ - приложение  
│  ├─ api/ - REST-слой  
│  │  ├─ __init__.py  
│  │  └─ prices.py   
│  ├─ core/ - сервисные абстракции  
│  │  ├─ __init__.py  
│  │  ├─ background_jobs.py - фоновые задачи  
│  │  ├─ executors.py - настройка ProcessPool  
│  │  └─ lifespan.py - создание приложения fastAPI   
│  ├─ db/ - работа с базой данных  
│  ├─ models/ - ORM-модели  
│  ├─ schemas/ - Pydantic схемы  
│  ├─ services/ - "прикладная" логика  
│  │  ├─ __init__.py  
│  │  ├─ bulk_insert.py - вставка пачками в БД  
│  │  ├─ csv_parser.py - Парс CSV файлов и обработка  
│  │  ├─ imap.py - утилиты для работы с imap  
│  │  └─ suppliers.py - работа с поставщиками  
│  ├─ __init__.py  
│  └─ main.py - запуск приложения   
├─ docker/ - Dockerfile, docker-compose.yml  
├─ .env.example  
├─ .gitignore  
├─ alembic.ini  
├─ pyproject.toml  
  