---
title: Власні точки доступу. Повідомлення та несправності
---

# Повідомлення та несправності

Помилки ключів, токенів, сторінок і лімітів описані в документації модуля Kitworks API, сторінка «Повідомлення та несправності». Нижче тільки повідомлення цього модуля.

## Відповіді партнеру

| Код | Повідомлення | Причина і що робити |
|---|---|---|
| 404 | `404: Not Found` | немає точки з таким «Api Name», її архівовано, або номер запису в адресі не того типу |
| 405 | `405: Method Not Allowed` | браузер перевіряє CORS, а дозволу для точки немає |
| 403 | `403: List forbidden`, `403: Get forbidden`, `403: Create forbidden`, `403: Update forbidden`, `403: Delete forbidden` | операцію вимкнено на вкладці «Permits» |
| 403 | `403: API key is not allowed on this endpoint` | точки немає в «Allowed endpoints» ключа |
| 400 | `Wrong ID` | запису немає, він не відповідає «Domain», користувач його не бачить чи не має права видаляти, або в запиті на видалення немає номера |
| 400 | `Endpoint domain is invalid` | помилка в «Domain». Задайте умову заново |
| 400 | `Wrong Settings` | помилка в коді, виразі чи назві «Response Function», або порожній код. Текст є в лозі сервера чи в розробника |
| 400 | `Required parameters are missing: ['<поле>']` | у адресі немає параметра поля з позначкою «Is Required» |
| 400 | `Data integrity error` | дані порушують обмеження бази, наприклад унікальність |
| 400 | `Unexpected error while saving data` | запис не вдалося зберегти: часто бракує прав або значення має не той формат |
| 400 | `ID is used from another model.` | запис не можна видалити, на нього посилаються інші |
| 200 | `Object <запис> was deleted` | запис видалено |

## Перевірка даних запиту (код 422)

| Повідомлення | Причина і що робити |
|---|---|
| `body.<поле>: required property is missing` | немає поля, яке вимагає «Validation» |
| `body.<поле>: expected <тип>` | значення має не той тип |
| `body.<поле>: value is not allowed` | значення поза дозволеним переліком |
| `Missing required fields: <перелік>` | не передано поля, обов’язкові для моделі Odoo |
| `Missing required field: <поле>` | те саме, виявлено під час запису в базу |
| `Fields <перелік> on <модель> are not writable without a data endpoint config` | для поля-посилання не вибрано «Data Endpoint» |
| `Inline create of <модель> requires a data endpoint config` | створити зв’язаний запис можна лише з «Data Endpoint» |
| `Cannot resolve <модель> reference (mode=<режим>)` | запис не знайдено, а режим не дозволяє створювати |
| `Related <модель> id <номер> is not part of this record` | рядок із таким номером належить іншому запису |
| `Inbound relation nesting too deep` | у запиті понад 5 рівнів вкладеності |
| `Fetching binary data from a URL is not supported for security reasons; send a "data:" URI (data:<mediatype>;base64,<payload>) or a raw base64 string instead` | замість вмісту файлу передано посилання |

Інші повідомлення з кодом 422 є перевірками самої моделі Odoo.

## Повідомлення під час налаштування

| Повідомлення | Що зробити |
|---|---|
| «API name must be unique: it defines the /kw_api/custom/<api_name> route.» | задайте інший «Api Name» |
| «Route path must be unique» | задайте іншу «Route Path» |
| «Route path must start with "/" and contain only letters, digits, "_" and "-" in each "/"-separated segment (no dynamic converters, no trailing or repeated slashes)» | виправте формат адреси |
| «Route path must not start with /web, /odoo, /kw_api, /website, /my, /mail, /payment, /report, /jsonrpc, /xmlrpc, /websocket, /longpolling, /static, /base_static» | виберіть інший початок адреси |
| «Model ID Field not found in Model» | такого поля в моделі немає |
| «Model ID Field must be integer or char» | виберіть числове чи коротке текстове поле |
| «Request schema is not valid JSON: ...» | виправте JSON на вкладці «Validation» |
| «Request schema must be a JSON object» | опис має бути об’єктом у фігурних дужках |
| «The selected value does not belong to field ...» | значення за замовчуванням вибрано з іншого поля |
| «The record with ID ... does not exist in model ...» | вибраного запису вже немає |
| «Only System administrators can set the code snippet of a custom endpoint.» | код додає користувач із правом «Administration: Settings» |
| «Only System administrators can change the security settings (Respect ACL / Run as user) of a custom endpoint.» | те саме для вкладки «Security» |
| «Only System administrators can set the eval source of a custom endpoint field.» | те саме для виразу «Eval» |
| «Invalid JSON file: ...» | файл імпорту пошкоджений |
| «Expected a JSON array of endpoints» | у файлі не перелік точок доступу |

## Часті ситуації

| Що бачите | Що перевірити |
|---|---|
| Партнер отримує порожній список | «Domain», права користувача токена чи «Run As User» |
| Фільтр нічого не змінює | позначку «Is Searchable» та назву з «Outbound Name» |
| Поле не записується | «Is Changeable», назву з «Inbound Name», «Is Json Required» |
| Після зміни запису поле повернулося до старого значення | «Is Set Default Value» у [налаштуванні поля](fields.md) |
| 401 із коректним ключем | точка вимагає ще й токен |
