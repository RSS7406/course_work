import random
import psycopg2
from psycopg2.extras import DictCursor
from telebot import types, TeleBot, custom_filters
from telebot.storage import StateMemoryStorage
from telebot.handler_backends import State, StatesGroup

print('Start telegram bot...')

# ============ ПРОСТАЯ КОНФИГУРАЦИЯ ============
# Заполните эти данные своими значениями
BOT_TOKEN = 'ВАШ_ТОКЕН_БОТА'  # Получите у @BotFather

# Данные для подключения к PostgreSQL
DB_CONFIG = {
    'dbname': 'english_bot_db',     # Имя базы данных
    'user': 'postgres',             # Имя пользователя БД
    'password': 'ваш_пароль',       # Пароль пользователя БД
    'host': 'localhost',            # Хост БД
    'port': '5432'                  # Порт БД
}
# =============================================

state_storage = StateMemoryStorage()
bot = TeleBot(BOT_TOKEN, state_storage=state_storage)

class Database:
    """Класс для работы с базой данных"""
    
    @staticmethod
    def get_connection():
        return psycopg2.connect(**DB_CONFIG)
    
    @staticmethod
    def create_tables():
        """Создание таблиц если они не существуют"""
        conn = Database.get_connection()
        try:
            with conn.cursor() as cur:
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
                
                conn.commit()
                
                # Заполняем базовыми словами если таблица пуста
                cur.execute("SELECT COUNT(*) FROM common_words")
                count = cur.fetchone()[0]
                
                if count == 0:
                    print("Заполняем базу данных начальными словами...")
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
                    
                    conn.commit()
                    print(f"Добавлено {len(basic_words)} базовых слов")
                    
        except Exception as e:
            print(f"Ошибка при создании таблиц: {e}")
            conn.rollback()
        finally:
            conn.close()
    
    @staticmethod
    def check_connection():
        """Проверка подключения к базе данных"""
        try:
            conn = Database.get_connection()
            conn.close()
            return True
        except Exception as e:
            print(f"Ошибка подключения к БД: {e}")
            return False

# Проверяем подключение к БД
if Database.check_connection():
    print("Подключение к базе данных успешно!")
    # Создаем таблицы
    Database.create_tables()
else:
    print("ОШИБКА: Не удалось подключиться к базе данных!")
    print("Пожалуйста, проверьте настройки DB_CONFIG в коде.")
    exit(1)

class Command:
    ADD_WORD = 'Добавить слово ➕'
    DELETE_WORD = 'Удалить слово🔙'
    NEXT = 'Дальше ⏭'
    STATS = 'Статистика 📊'

class MyStates(StatesGroup):
    target_word = State()
    translate_word = State()
    another_words = State()
    add_word_en = State()
    add_word_ru = State()
    delete_word = State()

def show_hint(*lines):
    return '\n'.join(lines)

def show_target(data):
    return f"{data['target_word']} -> {data['translate_word']}"

@bot.message_handler(commands=['start', 'help'])
def send_welcome(message):
    """Приветственное сообщение"""
    cid = message.chat.id
    user = message.from_user
    
    # Регистрируем пользователя в базе данных
    conn = Database.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO users (user_id, username, first_name, last_name)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (user_id) DO UPDATE SET
                username = EXCLUDED.username,
                first_name = EXCLUDED.first_name,
                last_name = EXCLUDED.last_name,
                last_activity = CURRENT_TIMESTAMP
            """, (user.id, user.username, user.first_name, user.last_name))
            conn.commit()
    except Exception as e:
        print(f"Ошибка регистрации пользователя: {e}")
    finally:
        conn.close()
    
    welcome_text = """
    Привет 👋 Давай попрактикуемся в английском языке. 
    Тренировки можешь проходить в удобном для себя темпе.

    У тебя есть возможность использовать тренажёр, как конструктор, 
    и собирать свою собственную базу для обучения. Для этого воспользуйся инструментами:

    • добавить слово ➕
    • удалить слово 🔙
    • статистика 📊

    Ну что, начнём ⬇️

    Используй команду /cards чтобы начать обучение!
    """
    
    bot.send_message(cid, welcome_text)

@bot.message_handler(commands=['cards'])
def create_cards(message):
    """Создание карточки для изучения"""
    cid = message.chat.id
    user = message.from_user
    
    # Регистрируем пользователя
    conn = Database.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO users (user_id, username, first_name, last_name)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (user_id) DO UPDATE SET
                last_activity = CURRENT_TIMESTAMP
            """, (user.id, user.username, user.first_name, user.last_name))
            conn.commit()
    except Exception as e:
        print(f"Ошибка обновления пользователя: {e}")
    finally:
        conn.close()
    
    # Получаем случайное слово
    conn = Database.get_connection()
    try:
        with conn.cursor(cursor_factory=DictCursor) as cur:
            # Получаем случайное слово из общего словаря
            cur.execute("""
                SELECT word_id, english_word, russian_translation 
                FROM common_words 
                ORDER BY RANDOM() 
                LIMIT 1
            """)
            word = cur.fetchone()
            
            if not word:
                bot.send_message(cid, "В базе данных нет слов для изучения.")
                return
            
            # Получаем 3 случайных слова для вариантов ответа
            cur.execute("""
                SELECT english_word FROM common_words 
                WHERE english_word != %s 
                ORDER BY RANDOM() 
                LIMIT 3
            """, (word['english_word'],))
            
            other_words = [row['english_word'] for row in cur.fetchall()]
            
            # Добавляем запись в статистику
            cur.execute("""
                INSERT INTO learning_statistics (user_id, word_id)
                VALUES (%s, %s)
                ON CONFLICT (user_id, word_id) DO NOTHING
            """, (user.id, word['word_id']))
            
            conn.commit()
            
            word_data = {
                'target_word': word['english_word'],
                'translate_word': word['russian_translation'],
                'other_words': other_words,
                'word_id': word['word_id']
            }
            
    except Exception as e:
        print(f"Ошибка получения слова: {e}")
        bot.send_message(cid, "Произошла ошибка при загрузке слов.")
        return
    finally:
        conn.close()
    
    # Создаем клавиатуру с вариантами ответов
    markup = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    
    buttons = []
    
    # Добавляем правильный ответ
    target_word_btn = types.KeyboardButton(word_data['target_word'])
    buttons.append(target_word_btn)
    
    # Добавляем неправильные варианты
    for word in word_data['other_words']:
        buttons.append(types.KeyboardButton(word))
    
    # Перемешиваем кнопки
    random.shuffle(buttons)
    
    # Добавляем управляющие кнопки
    next_btn = types.KeyboardButton(Command.NEXT)
    add_word_btn = types.KeyboardButton(Command.ADD_WORD)
    delete_word_btn = types.KeyboardButton(Command.DELETE_WORD)
    stats_btn = types.KeyboardButton(Command.STATS)
    
    buttons.extend([next_btn, add_word_btn, delete_word_btn, stats_btn])
    markup.add(*buttons)
    
    # Отправляем сообщение
    greeting = f"Выбери перевод слова:\n🇷🇺 {word_data['translate_word']}"
    bot.send_message(cid, greeting, reply_markup=markup)
    
    # Сохраняем состояние
    bot.set_state(user.id, MyStates.target_word, cid)
    with bot.retrieve_data(user.id, cid) as data:
        data.update(word_data)

@bot.message_handler(func=lambda message: message.text == Command.NEXT)
def next_cards(message):
    """Следующая карточка"""
    create_cards(message)

@bot.message_handler(func=lambda message: message.text == Command.ADD_WORD)
def add_word_start(message):
    """Начало добавления нового слова"""
    cid = message.chat.id
    user = message.from_user
    
    bot.set_state(user.id, MyStates.add_word_en, cid)
    bot.send_message(cid, "Введите английское слово:")

@bot.message_handler(state=MyStates.add_word_en)
def add_word_english(message):
    """Получение английского слова"""
    cid = message.chat.id
    user = message.from_user
    
    if not message.text.strip():
        bot.send_message(cid, "Слово не может быть пустым. Попробуйте еще раз:")
        return
    
    bot.set_state(user.id, MyStates.add_word_ru, cid)
    with bot.retrieve_data(user.id, cid) as data:
        data['new_english_word'] = message.text.strip()
    
    bot.send_message(cid, "Теперь введите перевод на русский язык:")

@bot.message_handler(state=MyStates.add_word_ru)
def add_word_russian(message):
    """Получение русского перевода и сохранение слова"""
    cid = message.chat.id
    user = message.from_user
    
    if not message.text.strip():
        bot.send_message(cid, "Перевод не может быть пустым. Введите перевод:")
        return
    
    with bot.retrieve_data(user.id, cid) as data:
        english_word = data['new_english_word']
        russian_word = message.text.strip()
        
        # Сохраняем слово в БД
        conn = Database.get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO user_words (user_id, english_word, russian_translation)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (user_id, english_word) DO NOTHING
                    RETURNING user_word_id
                """, (user.id, english_word, russian_word))
                
                if cur.fetchone():
                    conn.commit()
                    # Получаем количество слов пользователя
                    cur.execute("SELECT COUNT(*) FROM user_words WHERE user_id = %s", (user.id,))
                    word_count = cur.fetchone()[0]
                    
                    bot.send_message(
                        cid, 
                        f"✅ Слово успешно добавлено!\n\n"
                        f"Английский: {english_word}\n"
                        f"Русский: {russian_word}\n\n"
                        f"Всего слов в вашем словаре: {word_count}"
                    )
                else:
                    bot.send_message(cid, "⚠️ Это слово уже есть в вашем словаре!")
                
        except Exception as e:
            print(f"Ошибка добавления слова: {e}")
            bot.send_message(cid, "Произошла ошибка при добавлении слова.")
        finally:
            conn.close()
    
    bot.delete_state(user.id, cid)
    # Возвращаемся к карточкам
    create_cards(message)

@bot.message_handler(func=lambda message: message.text == Command.DELETE_WORD)
def delete_word_start(message):
    """Начало удаления слова"""
    cid = message.chat.id
    user = message.from_user
    
    # Показываем слова пользователя
    conn = Database.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT english_word, russian_translation 
                FROM user_words 
                WHERE user_id = %s 
                ORDER BY added_date DESC
                LIMIT 10
            """, (user.id,))
            
            words = cur.fetchall()
            
            if not words:
                bot.send_message(cid, "У вас пока нет своих слов для удаления.")
                return
            
            words_list = "\n".join([f"• {en} - {ru}" for en, ru in words])
            bot.send_message(
                cid, 
                f"Ваши последние слова:\n{words_list}\n\n"
                f"Введите английское слово, которое хотите удалить:"
            )
            
    except Exception as e:
        print(f"Ошибка получения слов: {e}")
        bot.send_message(cid, "Произошла ошибка при получении списка слов.")
        return
    finally:
        conn.close()
    
    bot.set_state(user.id, MyStates.delete_word, cid)

@bot.message_handler(state=MyStates.delete_word)
def delete_word_execute(message):
    """Удаление слова"""
    cid = message.chat.id
    user = message.from_user
    
    english_word = message.text.strip()
    
    if not english_word:
        bot.send_message(cid, "Введите слово для удаления:")
        return
    
    # Удаляем слово из БД
    conn = Database.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                DELETE FROM user_words 
                WHERE user_id = %s AND english_word = %s
                RETURNING english_word
            """, (user.id, english_word))
            
            if cur.fetchone():
                conn.commit()
                bot.send_message(cid, f"✅ Слово '{english_word}' удалено из вашего словаря!")
            else:
                bot.send_message(cid, f"⚠️ Слово '{english_word}' не найдено в вашем словаре.")
                
    except Exception as e:
        print(f"Ошибка удаления слова: {e}")
        bot.send_message(cid, "Произошла ошибка при удалении слова.")
    finally:
        conn.close()
    
    bot.delete_state(user.id, cid)
    create_cards(message)

@bot.message_handler(func=lambda message: message.text == Command.STATS)
def show_stats(message):
    """Показать статистику"""
    cid = message.chat.id
    user = message.from_user
    
    conn = Database.get_connection()
    try:
        with conn.cursor() as cur:
            # Общая статистика
            cur.execute("""
                SELECT 
                    COUNT(DISTINCT word_id) as total_words,
                    SUM(correct_answers) as total_correct,
                    SUM(total_attempts) as total_attempts
                FROM learning_statistics 
                WHERE user_id = %s
            """, (user.id,))
            
            stats = cur.fetchone()
            
            # Количество пользовательских слов
            cur.execute("SELECT COUNT(*) FROM user_words WHERE user_id = %s", (user.id,))
            user_word_count = cur.fetchone()[0]
            
            if stats and stats[0]:
                total_words, total_correct, total_attempts = stats
                accuracy = (total_correct / total_attempts * 100) if total_attempts > 0 else 0
                
                stats_text = f"""
📊 Ваша статистика:

• Изучено слов: {total_words}
• Добавлено своих слов: {user_word_count}
• Всего ответов: {total_attempts}
• Правильных ответов: {total_correct}
• Точность: {accuracy:.1f}%

Продолжайте в том же духе! 💪
                """
            else:
                stats_text = "У вас еще нет статистики. Начните обучение!"
            
            bot.send_message(cid, stats_text)
            
    except Exception as e:
        print(f"Ошибка получения статистики: {e}")
        bot.send_message(cid, "Произошла ошибка при получении статистики.")
    finally:
        conn.close()

@bot.message_handler(func=lambda message: True, content_types=['text'])
def message_reply(message):
    """Обработка ответов пользователя на карточки"""
    text = message.text
    cid = message.chat.id
    user = message.from_user
    
    # Пропускаем команды
    if text in [Command.NEXT, Command.ADD_WORD, Command.DELETE_WORD, Command.STATS]:
        return
    
    # Проверяем, есть ли состояние с данными карточки
    with bot.retrieve_data(user.id, cid) as data:
        if 'target_word' not in data:
            # Если нет данных карточки, создаем новую
            create_cards(message)
            return
        
        target_word = data['target_word']
        word_id = data.get('word_id')
        
        # Создаем новую клавиатуру
        markup = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
        buttons = []
        
        if text == target_word:
            # Правильный ответ
            # Обновляем статистику
            conn = Database.get_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute("""
                        UPDATE learning_statistics 
                        SET correct_answers = correct_answers + 1,
                            total_attempts = total_attempts + 1,
                            last_reviewed = CURRENT_TIMESTAMP
                        WHERE user_id = %s AND word_id = %s
                    """, (user.id, word_id))
                    conn.commit()
            except Exception as e:
                print(f"Ошибка обновления статистики: {e}")
            finally:
                conn.close()
            
            # Формируем сообщение
            hint = show_target(data)
            hint_text = ["✅ Отлично! ❤", hint]
            
            # Создаем кнопки для следующего шага
            next_btn = types.KeyboardButton(Command.NEXT)
            add_word_btn = types.KeyboardButton(Command.ADD_WORD)
            delete_word_btn = types.KeyboardButton(Command.DELETE_WORD)
            stats_btn = types.KeyboardButton(Command.STATS)
            
            buttons.extend([next_btn, add_word_btn, delete_word_btn, stats_btn])
            
            hint = show_hint(*hint_text)
            
        else:
            # Неправильный ответ
            # Обновляем статистику
            conn = Database.get_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute("""
                        UPDATE learning_statistics 
                        SET total_attempts = total_attempts + 1,
                            last_reviewed = CURRENT_TIMESTAMP
                        WHERE user_id = %s AND word_id = %s
                    """, (user.id, word_id))
                    conn.commit()
            except Exception as e:
                print(f"Ошибка обновления статистики: {e}")
            finally:
                conn.close()
            
            # Создаем кнопки с вариантами ответов
            all_words = [target_word] + data['other_words']
            
            for word in all_words:
                btn_text = word
                if word == text:
                    btn_text = word + ' ❌'
                elif word == target_word:
                    btn_text = word + ' ✅'
                buttons.append(types.KeyboardButton(btn_text))
            
            # Перемешиваем
            random.shuffle(buttons)
            
            # Добавляем управляющие кнопки
            next_btn = types.KeyboardButton(Command.NEXT)
            add_word_btn = types.KeyboardButton(Command.ADD_WORD)
            delete_word_btn = types.KeyboardButton(Command.DELETE_WORD)
            stats_btn = types.KeyboardButton(Command.STATS)
            
            buttons.extend([next_btn, add_word_btn, delete_word_btn, stats_btn])
            
            hint = show_hint(
                "❌ Допущена ошибка!",
                f"Попробуй ещё раз вспомнить слово 🇷🇺 {data['translate_word']}"
            )
    
    markup.add(*buttons)
    bot.send_message(cid, hint, reply_markup=markup)

# Добавляем фильтры состояний
bot.add_custom_filter(custom_filters.StateFilter(bot))

if __name__ == '__main__':
    print("=" * 50)
    print("Бот для изучения английского языка")
    print("=" * 50)
    print("\nДля работы бота необходимо:")
    print("1. Установить PostgreSQL")
    print("2. Создать базу данных: english_bot_db")
    print("3. Заполнить настройки в коде (BOT_TOKEN и DB_CONFIG)")
    print("4. Установить зависимости: pip install -r requirements.txt")
    print("\nБот запущен. Ожидаем сообщений...")
    print("=" * 50)
    
    bot.infinity_polling(skip_pending=True)