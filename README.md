# 🇵🇱 Polish Exam Bot — Telegram-бот для вивчення польської мови

Бот допомагає вчити польські слова по рівнях CEFR (A1, A2, B1, B2) у форматі вікторини —
корисно для підготовки до екзамену з польської.

## Можливості

- Вибір рівня (A1–B2) командою `/level`
- Вікторина `/quiz` — слово + 4 варіанти перекладу, приклад речення після відповіді
- Прогрес зберігається в SQLite: слово вважається "вивченим" після 3 правильних відповідей поспіль
- Перегляд прогресу командою `/stats`
- Легко розширювати словник — просто додай слова у `words_data.py`

## Структура проєкту

```
polish-bot/
├── bot.py            # логіка бота
├── words_data.py     # словник по рівнях
├── requirements.txt  # залежності
├── Procfile          # команда запуску для Railway
└── .gitignore
```

## 1. Створи бота в Telegram

1. Напиши [@BotFather](https://t.me/BotFather) в Telegram
2. Команда `/newbot`, дай ім'я та юзернейм
3. Збережи токен, який видасть BotFather — він знадобиться далі

## 2. Виклади код на GitHub

```bash
cd polish-bot
git init
git add .
git commit -m "Initial commit: Polish exam bot"
git branch -M main
git remote add origin https://github.com/<твій-юзернейм>/polish-bot.git
git push -u origin main
```

## 3. Розгорни на Railway

1. Зайди на [railway.app](https://railway.app) → **New Project** → **Deploy from GitHub repo**
2. Обери свій репозиторій `polish-bot`
3. Railway автоматично визначить Python-проєкт і встановить залежності з `requirements.txt`
4. Перейди у вкладку **Variables** і додай змінну середовища:
   - `TELEGRAM_BOT_TOKEN` = токен від BotFather
5. У вкладці **Settings → Deploy** переконайся, що використовується процес `worker`
   з `Procfile` (`worker: python bot.py`)
6. Натисни **Deploy** — Railway запустить бота

Бот працює через **polling** (не webhook), тому додаткові налаштування домену не потрібні.

## ⚠️ Важливо про збереження прогресу (SQLite)

Railway за замовчуванням має ефемерну файлову систему — при кожному новому деплої
файл `progress.db` може очищатись. Якщо хочеш зберігати прогрес користувачів довгостроково:

- Додай **Railway Volume** (Settings → Volumes) і вкажи шлях, наприклад `/data`,
  а потім став змінну середовища `DB_PATH=/data/progress.db`
- Або перейди на зовнішню БД (наприклад, безкоштовний PostgreSQL на Railway) —
  скажи мені, якщо хочеш, і я перепишу код під Postgres

## Локальний запуск (для тестів)

```bash
pip install -r requirements.txt
export TELEGRAM_BOT_TOKEN="твій_токен"
python bot.py
```

## Ідеї для подальшого розвитку

- Додати аудіо-вимову слів (озвучка через gTTS)
- Граматичні вправи (відмінки, дієслова), не тільки лексика
- Щоденне нагадування "слово дня" через `JobQueue`
- Режим "картки" (flashcards) без варіантів відповіді — писати переклад самому
- Рейтинг/стрік днів навчання поспіль
- Розширити словник — додати більше слів у `words_data.py`, особливо B2/C1 для складніших екзаменів
