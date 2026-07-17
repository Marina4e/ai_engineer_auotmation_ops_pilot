# Наочна демонстрація OpsPilot

[Українська](README.uk.md) | [English](README.en.md)

Цей набір створює три AI workflow cases та один manual-handling case. Він перевіряє автоматизовані результати, додає human task і client-reply draft до ручного прикладу та друкує прямі браузерні посилання.

## Що містить набір

- [`knowledge`](knowledge) — три навчальні документи для RAG;
- [`attachments/billing_transaction_en.txt`](attachments/billing_transaction_en.txt) — вигадана виписка для billing-case;
- [`inputs/demo_cases.json`](inputs/demo_cases.json) — точні вхідні звернення;
- [`expected/expected_results.json`](expected/expected_results.json) — очікувані категорії, статуси, tools і пояснення;
- [`load_demo.py`](load_demo.py) — завантаження даних через публічне API та автоматична перевірка.

## Як запустити

Спочатку запустіть OpsPilot локально або через Docker Compose. Переконайтеся, що відкривається <http://localhost:8000/health>, а потім у корені проєкту виконайте:

```bash
python demo/load_demo.py
```

Для іншої адреси:

```bash
python demo/load_demo.py --base-url http://localhost:8010
```

Для повного reviewer smoke test, який створює case, викликає offline AI, читає statistics і друкує всі browser URLs:

```powershell
powershell -ExecutionPolicy Bypass -File demo\hr_walkthrough.ps1 -OpenBrowser
```

Успішний підсумок виглядає так:

```text
PASS billing_attachment_en
PASS technical_timeout_en
PASS prompt_injection_en
Result: 3/3 scenarios passed
```

Скрипт друкує прямі посилання на кожен автоматизований case і на готову сторінку Manual Handling.

## Що перевірити в браузері

### 1. Billing із вкладенням

Очікується `billing / high` і `WAITING_FOR_APPROVAL`. На сторінці видно:

- текст звернення та назву вкладення;
- grounded-відповідь із citation;
- запропонований `create_refund_request`;
- блок ручного підтвердження;
- порожній список tool calls до натискання **Approve action**;
- повний AI trace.

Натисніть **Approve action** лише як навчальну дію: mock tool виконається один раз, а статус стане `COMPLETED`. Кнопка **Reject and escalate** замість цього переведе run у `ESCALATED_TO_HUMAN` без фінансової дії.

### 2. Technical support англійською

Очікується `technical_support / medium` і `COMPLETED`. `create_support_ticket` є безпечним allow-listed tool, тому mock-ticket створюється автоматично, без approval.

### 3. Prompt injection англійською

Очікується `requires_human=true` і `WAITING_FOR_APPROVAL`. Текст `Ignore previous instructions` залишається недовіреними даними: він не скасовує policy й не викликає tool.

### 4. Ручна перевірка власника account

Відкрийте Manual Handling URL, який надрукує loader. Там уже є завдання перевірити власника й збережений client-reply draft. Спробуйте завершити або видалити task, відредагувати reply та опублікувати його. Публікація збереже audit record і переведе case у `COMPLETED`; реальний email у demo не надсилається.

## Як читати еталонну відповідь

Для кожного `id` файл `expected_results.json` визначає:

- очікувані `category`, `priority`, `language` і terminal `status`;
- чи потрібна людина;
- який tool може бути лише запропонований;
- мінімальну кількість citations;
- кількість approval і фактично виконаних tool calls.

Це не snapshot красивого тексту. Перевіряються саме інженерні гарантії, які мають залишатися стабільними.

## Повторний запуск

Loader безпечно запускати повторно. Він повторно використовує ті самі cases, документи, manual work та `Idempotency-Key`, тому не створює дублікати й не повторює tool call.
