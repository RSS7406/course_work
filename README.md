# ТГ-чат-бот «Обучалка английскому языку»

Telegram-бот для изучения английского языка с использованием карточек и персонального словаря.

## Требования

- Python 3.8 или выше
- PostgreSQL 12 или выше
- Токен Telegram бота (получить у @BotFather)

## Установка

### 1. Установка PostgreSQL

#### Для Windows:
1. Скачайте установщик с [официального сайта](https://www.postgresql.org/download/windows/)
2. Запустите установщик и следуйте инструкциям
3. Запомните пароль, который вы укажете для пользователя postgres

#### Для Linux (Ubuntu/Debian):
```bash
sudo apt update
sudo apt install postgresql postgresql-contrib
sudo systemctl start postgresql
sudo systemctl enable postgresql