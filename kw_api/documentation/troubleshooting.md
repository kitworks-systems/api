---
title: Kitworks API. Повідомлення та несправності
---

# Повідомлення та несправності

Повідомлення з відповіді партнер бачить у себе, а ви знаходите в полі «Response» [журналу запитів](request-log.md). Тексти, які в Odoo мають переклад, можуть приходити мовою запиту. Нижче наведено англійські оригінали.

## Вхід, ключі та токени

| Код | Повідомлення | Причина і що робити |
|---|---|---|
| 401 | `No token were given or given wrong one` | токен не передано, він помилковий або прострочений. Партнер оновлює пару або входить знову |
| 401 | `No API-key were given or given wrong one or not allowed request source ip` | ключ не передано, помилковий чи архівований, або адреса партнера не в «Allowed IPs». Порівняйте «Ip» у журналі з дозволеними адресами; перевірте назву заголовка |
| 400 | `Wrong login / password` | помилковий логін або пароль, користувача архівовано чи тимчасово заблоковано після кількох невдалих спроб |
| 400 | `Wrong token` | refresh-токен не знайдено. Партнер входить із паролем |
| 400 | `No token were given or given wrong one` під час оновлення пари | refresh-токен прострочений. Партнер входить із паролем |
| 200 | `Token has been successfully deleted` | токен видалено на прохання партнера |

## Формат запиту

| Код | Повідомлення | Причина і що робити |
|---|---|---|
| 400 | `JSON is invalid` | тіло запиту не є правильним JSON |
| 400 | `Failed to parse HTTP params` | параметри запиту не вдалося прочитати |
| 400 | `"<назва>" is missing` | у тілі запиту немає обов’язкового поля |
| 400 | `"<назва>" is not <тип>` | значення має не той тип |
| 400 | `"limit" is a reserved parameter used internally for search/pagination; use pageSize/pageIndex for pagination instead` | параметри `limit`, `offset`, `order`, `model_name`, `domain`, `user` заборонені. Для сторінок є `pageSize` і `pageIndex` |
| 400 | `Wrong pagination params` | `pageSize` або `pageIndex` не є числом |
| 400 | `Wrong pagination params: pageIndex must be >= 0` | від’ємний номер сторінки |
| 400 | `Wrong pagination params: pageSize must be >= 1` | розмір сторінки менший за 1 |
| 400 | `Wrong pagination params: pageIndex/pageSize must not exceed <число>` | завелике значення |
| 400 | `Wrong pagination params: pageIndex * pageSize (used as the SQL OFFSET) must not exceed <число>` | завеликий добуток номера й розміру сторінки |
| 413 | `Request body is too large` | тіло запиту перевищує обмеження сервера |
| 429 | `Too Many Requests` | перевищено ліміт за хвилину. Партнер повторює пізніше, або ви збільшуєте ліміт |

## Файли

| Код | Повідомлення | Причина і що робити |
|---|---|---|
| 400 | `No file with this id` | немає вкладення з таким номером |
| 400 | `File with FileID is missing from the system` | немає вкладення з таким номером |

## Права та внутрішні помилки

| Код | Повідомлення | Причина і що робити |
|---|---|---|
| 403 | текст помилки доступу Odoo | користувачу токена бракує прав на ці дані |
| 404 | текст помилки Odoo | запис не знайдено |
| 400 | текст помилки Odoo | дані не пройшли перевірку Odoo або порушують обмеження бази |
| 500 | `Internal Server Error` | помилка на сервері. Подробиці є в лозі Odoo, партнеру вони не передаються |

## Повідомлення в інтерфейсі Odoo

| Повідомлення | Коли з’являється і що робити |
|---|---|
| «API-key must be unique» | збіг значень ключа. Згенеруйте ключ ще раз |
| «Token must be unique», «Refresh token must be unique» | таке значення вже є. Створіть новий запис |
| «You are not allowed to access 'API Token' (kw.api.token) records.» | користувач із правом «Access Rights», але без групи «kw api», відкриває картку користувача. Додайте йому групу «kw api: User» |
| «You are not allowed to delete 'API Token' (kw.api.token) records.» | «kw api: Manager» створює другий токен користувачу, коли ввімкнено «One token per user». Створіть токен під «kw api: Admin» |

## Часті ситуації

| Що бачите | Що перевірити |
|---|---|
| Меню «API» немає | режим розробника та [права](access.md) |
| Новий ключ одразу отримує 401 | «Is Ip Required» позначено, а «Allowed IPs» порожньо |
| Усі запити в журналі мають одну й ту саму IP-адресу | Odoo за проксі без `proxy_mode` |
| Запитів немає в журналі | «Log enabled» і «Retention time, days» у джерелі; чи доходить запит до сервера |
| Листи про помилки не приходять | «Alert On Error», email отримувачів, «Alert Min Code», налаштований вихідний поштовий сервер |
