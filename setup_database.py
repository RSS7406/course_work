"""
Скрипт для настройки базы данных PostgreSQL для бота.
Запустите этот скрипт перед первым запуском бота.
"""

import psycopg2
from psycopg2 import sql

# Настройки подключения к PostgreSQL
DB_CONFIG = {
    'dbname': 'postgres',           # Подключаемся к системной БД
    'user': 'postgres',             # Имя пользователя PostgreSQL
    'password': 'ваш_пароль',       # Пароль пользователя
    'host': 'localhost',
    'port': '5432'
}

def create_database():
    """Создание базы данных и пользователя"""
    try:
        # Подключаемся к PostgreSQL
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        cur = conn.cursor()
        
        # Создаем базу данных если она не существует
        print("Создаю базу данных 'english_bot_db'...")
        cur.execute("SELECT 1 FROM pg_catalog.pg_database WHERE datname = 'english_bot_db'")
        exists = cur.fetchone()
        
        if not exists:
            cur.execute(sql.SQL("CREATE DATABASE {}").format(
                sql.Identifier('english_bot_db')
            ))
            print("База данных создана успешно!")
        else:
            print("База данных уже существует.")
        
        # Закрываем соединение
        cur.close()
        conn.close()
        
        # Подключаемся к новой базе данных
        db_config = DB_CONFIG.copy()
        db_config['dbname'] = 'english_bot_db'
        
        conn = psycopg2.connect(**db_config)
        conn.autocommit = True
        cur = conn.cursor()
        
        # Создаем таблицы
        print("Создаю таблицы...")
        
        # Таблица пользователей
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id BIGINT PRIMARY KEY,
                username VARCHAR(100),
                first_name VARCHAR(100),
                last_name VARCHAR(100),
                registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_activity TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        
        # Таблица общего словаря
        cur.execute("""
            CREATE TABLE IF NOT EXISTS common_words (
                word_id SERIAL PRIMARY KEY,
                english_word VARCHAR(100) NOT NULL UNIQUE,
                russian_translation VARCHAR(100) NOT NULL,
                category VARCHAR(50),
                difficulty_level INTEGER DEFAULT 1
            );
        """)
        
        # Таблица персональных слов
        cur.execute("""
            CREATE TABLE IF NOT EXISTS user_words (
                user_word_id SERIAL PRIMARY KEY,
                user_id BIGINT REFERENCES users(user_id) ON DELETE CASCADE,
                english_word VARCHAR(100) NOT NULL,
                russian_translation VARCHAR(100) NOT NULL,
                added_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, english_word)
            );
        """)
        
        # Таблица статистики
        cur.execute("""
            CREATE TABLE IF NOT EXISTS learning_statistics (
                stat_id SERIAL PRIMARY KEY,
                user_id BIGINT REFERENCES users(user_id) ON DELETE CASCADE,
                word_id INTEGER REFERENCES common_words(word_id),
                correct_answers INTEGER DEFAULT 0,
                total_attempts INTEGER DEFAULT 0,
                last_reviewed TIMESTAMP
            );
        """)
        
        # Заполняем базовыми словами
        print("Заполняю таблицу базовыми словами...")
        basic_words = [
            ('Peace', 'Мир', 'Основные'),
            ('Green', 'Зеленый', 'Цвета'),
            ('White', 'Белый', 'Цвета'),
            ('Hello', 'Привет', 'Приветствия'),
            ('Car', 'Машина', 'Транспорт'),
            ('House', 'Дом', 'Жилье'),
            ('Book', 'Книга', 'Образование'),
            ('Water', 'Вода', 'Природа'),
            ('Friend', 'Друг', 'Люди'),
            ('Time', 'Время', 'Абстрактные')
        ]
        
        for word in basic_words:
            cur.execute("""
                INSERT INTO common_words (english_word, russian_translation, category)
                VALUES (%s, %s, %s)
                ON CONFLICT (english_word) DO NOTHING
            """, word)
        
        print(f"Добавлено {len(basic_words)} базовых слов")
        
        # Создаем индексы для оптимизации
        print("Создаю индексы...")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_user_words_user_id ON user_words(user_id);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_stats_user_id ON learning_statistics(user_id);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_stats_word_id ON learning_statistics(word_id);")
        
        print("\n" + "=" * 50)
        print("НАСТРОЙКА БАЗЫ ДАННЫХ ЗАВЕРШЕНА!")
        print("=" * 50)
        print("\nТеперь вы можете:")
        print("1. Заполнить BOT_TOKEN в файле main.py")
        print("2. Проверить настройки DB_CONFIG в main.py")
        print("3. Запустить бота: python main.py")
        
        cur.close()
        conn.close()
        
    except Exception as e:
        print(f"Ошибка при настройке базы данных: {e}")
        print("\nУбедитесь, что:")
        print("1. PostgreSQL установлен и запущен")
        print("2. Пользователь 'postgres' существует")
        print("3. Пароль указан верно в DB_CONFIG")

if __name__ == '__main__':
    print("=" * 50)
    print("НАСТРОЙКА БАЗЫ ДАННЫХ ДЛЯ ТЕЛЕГРАМ-БОТА")
    print("=" * 50)
    print("\nПеред запуском убедитесь, что:")
    print("1. PostgreSQL установлен и запущен")
    print("2. Вы знаете пароль пользователя 'postgres'")
    print("3. У вас есть права на создание баз данных")
    print("\nЗапускаю настройку...")
    print("-" * 50)
    
    create_database()