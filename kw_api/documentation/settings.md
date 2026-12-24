---
title: Kitworks API. Параметри
---

# Параметри

Відкрийте «Settings → API → API Settings», змініть значення та натисніть «Save». Сторінка доступна користувачу з правом «Administration: Settings».

![Сторінка налаштувань API](img/settings-api.png)

## Токени

| Поле | Системний параметр | Початкове | Що означає |
|---|---|---|---|
| «Token length» | `kw_api.kw_api_token_length` | 40 | кількість випадкових байтів, з яких будується токен; довжина самого токена після префікса від нього не залежить |
| «Token prefix» | `kw_api.kw_api_token_prefix` | `access_token_` | текст на початку кожного нового токена |
| «Token expire after (hours)» | `kw_api.kw_api_token_expire_hours` | 24 | скільки годин діє токен |
| «Refresh token expire after (hours)» | `kw_api.kw_api_refresh_token_expire_hours` | 720 | скільки годин можна оновити токен без пароля |
| «One token per user» | `kw_api.kw_api_one_token_per_user` | вимкнено | новий токен видаляє попередні токени цього користувача |

Зміна строків і префікса діє лише на нові та оновлені токени.

## Відповіді

| Поле | Системний параметр | Початкове | Що означає |
|---|---|---|---|
| «API JSON ensure_ascii» | `kw_api.kw_api_ensure_ascii` | вимкнено | кириличні символи у відповіді кодуються як `\uXXXX` |
| «Use result wrapper» | `kw_api.kw_api_user_result_wrapper` | вимкнено | успішна відповідь загортається в поле `result` |
| «Use False if empty» | `kw_api.kw_api_use_false_if_empty` | вимкнено | порожнє текстове поле віддається як `false`, а не як порожній рядок |
| «First page number» | `kw_api.kw_api_first_page_number` | 0 | у поточній версії не впливає на відповіді: сторінки завжди нумеруються з 0 |

Перед зміною «Use result wrapper» і «Use False if empty» узгодьте це з партнером: формат відповіді зміниться для вже підключених систем.

## Мова

| Поле | Системний параметр | Початкове | Що означає |
|---|---|---|---|
| «Language (locale) param name» | `kw_api.kw_api_update_lang_param_name` | `Accept-Language` | назва заголовка, з якого береться мова відповіді; враховуються перші два символи, наприклад `uk` |
| «Update lang from header» | `kw_api.kw_api_update_lang_from_header` | вимкнено | мова із заголовка зберігається в картці користувача токена; для власних точок доступу в поточній версії не спрацьовує |

## Безпека

| Поле | Системний параметр | Початкове | Що означає |
|---|---|---|---|
| «Api-Key Attachment Required» | `kw_api.kw_api_key_attachment_required` | вимкнено | для роботи з файлами потрібен API-ключ |
| «Accept legacy auth headers» | `kw_api.accept_legacy_headers` | увімкнено | ключ і токен можна передавати в окремих заголовках, а не лише в `Authorization` |

> **Увага.** Поки «Api-Key Attachment Required» вимкнено, будь-хто без ключа й пароля може завантажити з вашої бази будь-який файл за його номером і додати свій. Увімкніть цей параметр на кожній робочій базі. Докладно: [Доступ до файлів](files.md).

Якщо вимкнути «Accept legacy auth headers», зовнішні системи зможуть передати тільки одне значення. Тоді точки доступу, які вимагають одночасно токен і ключ, відповідатимуть помилкою 401. Див. [Як підключити зовнішню систему](connection.md).

## Фонові задачі

Власних запланованих дій модуль не має. Старі записи журналу видаляє задача «Cleaning up outdated logs» модуля HTTP Request Log, раз на день. Див. [Журнал запитів](request-log.md).
