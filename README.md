# Supermarket Sales Data Engineering Project

Учебный проект для дипломной работы по Data Engineering на датасете `supermarket_sales.csv`.

Проект реализует загрузку данных в PostgreSQL через Python ETL на `pandas` и `psycopg2` без SQLAlchemy.

## Структура проекта

```text
Final_Work/
  data/          # данные проекта
  sql/           # SQL DDL для PostgreSQL
  etl/           # Python ETL
  docs/          # документация проекта
  grafana/       # материалы BI-визуализации
  README.md
  requirements.txt
```

## Архитектура хранилища

Проект использует PostgreSQL и трехслойную модель хранилища:

- `staging` - сырой слой для первичной загрузки CSV без бизнес-преобразований.
- `nds` - нормализованный слой с очищенными и типизированными данными.
- `dds` - аналитический слой в виде звезды для построения витрин и отчетности.

На первом этапе Airflow не используется.

Для BI-визуализации по исходному заданию рассматривался Tableau. В процессе выполнения проекта возникли технические ограничения при работе с Tableau в доступном окружении, поэтому в качестве BI-инструмента была использована Grafana, подключенная к PostgreSQL DDS. При этом логика задания сохранена: дашборды построены на основании аналитического слоя DDS.

## Описание датасета

В проекте используется `Supermarket Sales Dataset`.

Основные характеристики датасета:

- Формат: CSV.
- Количество строк: 1000.
- Количество колонок: 17.
- Гранулярность: одна строка соответствует одной продаже, то есть одному чеку.

Основные поля датасета:

- `Invoice ID` - уникальный идентификатор чека.
- `Branch` - код филиала.
- `City` - город филиала.
- `Customer type` - тип клиента.
- `Gender` - пол клиента.
- `Product line` - товарная линия.
- `Unit price` - цена единицы товара.
- `Quantity` - количество купленных единиц.
- `Tax 5%` - сумма налога 5%.
- `Total` - итоговая сумма чека с учетом налога.
- `Date` - дата продажи.
- `Time` - время продажи.
- `Payment` - способ оплаты.
- `cogs` - себестоимость товаров.
- `gross margin percentage` - процент валовой маржи.
- `gross income` - валовая прибыль.
- `Rating` - оценка клиента.

Бизнес-сущности датасета:

- `Sale` - продажа или чек.
- `Branch` - филиал супермаркета.
- `Customer Segment` - клиентский сегмент, определяемый типом клиента и полом.
- `Product Line` - товарная линия.
- `Payment Method` - способ оплаты.
- `Date` - календарная дата продажи.

Для аналитики используются данные о выручке, количестве продаж, количестве товаров, валовой прибыли, себестоимости, налоге, рейтинге клиентов, филиалах, городах, товарных линиях, клиентских сегментах, способах оплаты и календарных периодах.

## SQL-файлы

- `sql/01_staging_ddl.sql` - схема `staging` и таблица `staging.supermarket_sales_raw`.
- `sql/02_nds_ddl.sql` - схема `nds` и таблицы `branch`, `customer_segment`, `product_line`, `payment_method`, `sale`.
- `sql/03_dds_ddl.sql` - схема `dds`, измерения и факт `fact_sales`.

## ETL

ETL реализован на Python:

- `etl/run_etl.py` - основной сценарий загрузки `CSV -> staging -> NDS -> DDS`.
- `etl/data_quality.py` - проверки качества данных.

Используемые библиотеки:

- `pandas` - чтение CSV.
- `psycopg2` - подключение к PostgreSQL и выполнение обычных SQL-запросов.
- `python-dotenv` - чтение настроек подключения из `.env`.

Повторный запуск безопасен: загрузка использует `ON CONFLICT`, поэтому повторная обработка того же `invoice_id` обновляет существующие записи и не создает дубли.

## Настройка и запуск

1. Перейти в папку проекта:

```bash
cd Final_Work
```

2. Установить зависимости:

```bash
pip install -r requirements.txt
```

3. Настроить подключение к PostgreSQL в `.env`:

```text
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=supermarket_sales
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
CSV_PATH=data/supermarket_sales.csv
```

4. Создать таблицы в PostgreSQL:

```bash
psql -d supermarket_sales -f sql/01_staging_ddl.sql
psql -d supermarket_sales -f sql/02_nds_ddl.sql
psql -d supermarket_sales -f sql/03_dds_ddl.sql
```

5. Запустить ETL:

```bash
python etl/run_etl.py
```

## Результаты запуска ETL

ETL-пайплайн был успешно запущен два раза подряд.

Результат после первого и второго запуска:

| Таблица | Количество строк |
| --- | ---: |
| `staging.supermarket_sales_raw` | 1000 |
| `nds.sale` | 1000 |
| `dds.fact_sales` | 1000 |

Так как повторный запуск не увеличил количество строк и не создал дубли, идемпотентность пайплайна подтверждена. Для этого в staging используется уникальный индекс по `invoice_id`, а загрузка в слои выполняется через `ON CONFLICT`.

## Data Quality

Проверки качества данных находятся в `etl/data_quality.py` и выполняются во время ETL.

Проверки на уровне CSV и staging:

- `invoice_id` не пустой.
- `invoice_id` уникален.
- `quantity > 0`.
- `unit_price > 0`.
- `total > 0`.
- `tax_5_percent >= 0`.
- `rating between 0 and 10`.

Проверка согласованности слоев:

- Количество строк в `staging.supermarket_sales_raw`, `nds.sale` и `dds.fact_sales` должно совпадать.

Если хотя бы одна проверка не проходит, ETL завершается с ошибкой и данные не продвигаются дальше по пайплайну в рамках текущей транзакции.

## NDS ER-диаграмма

В NDS данные нормализованы: справочники хранят бизнес-сущности, а `nds.sale` содержит продажу и внешние ключи на справочники.

```mermaid
erDiagram
    nds_branch {
        bigint branch_id PK
        varchar branch_code UK
        varchar city
        timestamp created_at
        timestamp updated_at
    }

    nds_customer_segment {
        bigint customer_segment_id PK
        varchar customer_type
        varchar gender
        timestamp created_at
        timestamp updated_at
    }

    nds_product_line {
        bigint product_line_id PK
        varchar product_line_name UK
        timestamp created_at
        timestamp updated_at
    }

    nds_payment_method {
        bigint payment_method_id PK
        varchar payment_method_name UK
        timestamp created_at
        timestamp updated_at
    }

    nds_sale {
        bigint sale_id PK
        varchar invoice_id UK
        bigint branch_id FK
        bigint customer_segment_id FK
        bigint product_line_id FK
        bigint payment_method_id FK
        date sale_date
        time sale_time
        numeric unit_price
        integer quantity
        numeric tax_5_percent
        numeric total
        numeric cogs
        numeric gross_margin_percentage
        numeric gross_income
        numeric rating
        timestamp created_at
        timestamp updated_at
    }

    nds_branch ||--o{ nds_sale : branch_id
    nds_customer_segment ||--o{ nds_sale : customer_segment_id
    nds_product_line ||--o{ nds_sale : product_line_id
    nds_payment_method ||--o{ nds_sale : payment_method_id
```

`nds.customer_segment` описывает сегмент клиента через пару `customer_type` и `gender`. Для этой пары задано ограничение `unique(customer_type, gender)`.

## DDS Star Schema

DDS построен как звезда: в центре находится таблица фактов `dds.fact_sales`, вокруг нее измерения.

```mermaid
erDiagram
    dds_fact_sales {
        bigint sale_key PK
        bigint sale_id UK
        varchar invoice_id
        integer date_id FK
        bigint branch_key FK
        bigint customer_segment_key FK
        bigint product_line_key FK
        bigint payment_method_key FK
        time sale_time
        numeric unit_price
        integer quantity
        numeric tax_5_percent
        numeric total
        numeric cogs
        numeric gross_margin_percentage
        numeric gross_income
        numeric rating
    }

    dds_dim_date {
        integer date_id PK
        date full_date UK
        smallint day_of_month
        smallint month_number
        varchar month_name
        smallint quarter_number
        smallint year_number
        smallint day_of_week_number
        varchar day_of_week_name
        boolean is_weekend
    }

    dds_dim_branch {
        bigint branch_key PK
        bigint branch_id UK
        varchar branch_code
        varchar city
    }

    dds_dim_customer_segment {
        bigint customer_segment_key PK
        bigint customer_segment_id UK
        varchar customer_type
        varchar gender
    }

    dds_dim_product_line {
        bigint product_line_key PK
        bigint product_line_id UK
        varchar product_line_name
    }

    dds_dim_payment_method {
        bigint payment_method_key PK
        bigint payment_method_id UK
        varchar payment_method_name
    }

    dds_dim_date ||--o{ dds_fact_sales : date_id
    dds_dim_branch ||--o{ dds_fact_sales : branch_key
    dds_dim_customer_segment ||--o{ dds_fact_sales : customer_segment_key
    dds_dim_product_line ||--o{ dds_fact_sales : product_line_key
    dds_dim_payment_method ||--o{ dds_fact_sales : payment_method_key
```

## ETL Flowchart

```mermaid
flowchart LR
    csv["supermarket_sales.csv"] --> pandas["Python pandas<br/>read_csv"]
    pandas --> dq_csv["DQ checks<br/>invoice_id not null<br/>invoice_id unique"]
    dq_csv --> staging["staging.supermarket_sales_raw"]
    staging --> dq_staging["DQ checks<br/>numeric ranges<br/>rating range"]
    dq_staging --> nds["NDS<br/>normalized tables"]
    nds --> dds["DDS<br/>star schema"]
    dds --> dq_counts["DQ checks<br/>row counts match"]
    dq_counts --> grafana["Grafana<br/>dashboards"]
```

## Поток данных

```text
supermarket_sales.csv
  -> staging.supermarket_sales_raw
  -> nds.branch / nds.customer_segment / nds.product_line / nds.payment_method / nds.sale
  -> dds.dim_date / dds.dim_branch / dds.dim_customer_segment / dds.dim_product_line / dds.dim_payment_method / dds.fact_sales
  -> Grafana
```

## Основные метрики для Grafana

На основе `dds.fact_sales` и измерений DDS можно построить следующие метрики:

- Общая выручка: `sum(total)`.
- Количество продаж: `count(invoice_id)` или `count(sale_key)`.
- Количество проданных товаров: `sum(quantity)`.
- Средний чек: `sum(total) / count(invoice_id)`.
- Валовая прибыль: `sum(gross_income)`.
- Себестоимость: `sum(cogs)`.
- Средний рейтинг: `avg(rating)`.
- Средняя цена единицы товара: `avg(unit_price)`.
- Налог 5%: `sum(tax_5_percent)`.

Основные аналитические разрезы:

- По дате, месяцу, кварталу и дню недели через `dds.dim_date`.
- По филиалу и городу через `dds.dim_branch`.
- По типу клиента и полу через `dds.dim_customer_segment`.
- По товарной линии через `dds.dim_product_line`.
- По способу оплаты через `dds.dim_payment_method`.

## Дашборды Grafana

Для визуализации данных аналитического слоя DDS была использована Grafana, подключенная к PostgreSQL.

Изначально для BI-визуализации рассматривался Tableau, так как он указан в задании. Однако в процессе выполнения проекта возникли технические ограничения при его использовании в рабочем окружении. Поэтому в качестве альтернативного BI-инструмента была выбрана Grafana. Это не изменило архитектуру проекта: дашборды строятся на основании того же аналитического слоя DDS в PostgreSQL.

Источник данных:

- `dds.fact_sales`.
- `dds.dim_date`.
- `dds.dim_branch`.
- `dds.dim_customer_segment`.
- `dds.dim_product_line`.
- `dds.dim_payment_method`.

### Sales Analytics Dashboard

Реализованные панели:

#### Revenue by Product Line

Анализ выручки по товарным категориям.

#### Revenue by Branch

Сравнение выручки между филиалами.

#### Revenue by Payment Method

Анализ распределения выручки по способам оплаты.

#### Revenue Trend

Анализ динамики выручки во времени.

#### Revenue by Customer Segment

Анализ выручки по сочетанию типа клиента и пола клиента.

![Dashboard Overview](screens/All_graphs.png)

![Revenue by Customer Segment](screens/last_graph.png)

![Revenue by Product Line](screens/product_line.png)

![Revenue Trend](screens/revenue_trend.png)

## Выводы

В проекте подготовлена базовая Data Engineering архитектура для датасета supermarket sales:

- Созданы слои `staging`, `nds` и `dds` в PostgreSQL.
- Реализован ETL на Python с использованием `pandas` и `psycopg2`.
- Данные успешно загружаются из CSV в staging, затем нормализуются в NDS и преобразуются в DDS Star Schema.
- Реализованы Data Quality проверки для ключевых бизнес-полей и контроля количества строк между слоями.
- Пайплайн успешно запущен дважды, повторный запуск не создал дубли, идемпотентность подтверждена.
- На основании DDS были построены аналитические дашборды в Grafana, позволяющие анализировать выручку, филиалы, клиентские сегменты, товарные линии и способы оплаты.
