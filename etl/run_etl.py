import logging
import os
from pathlib import Path

import pandas as pd
import psycopg2
from dotenv import load_dotenv
from psycopg2.extras import execute_values

from data_quality import validate_csv_frame, validate_layer_row_counts, validate_staging


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CSV_PATH = PROJECT_ROOT / "data" / "supermarket_sales.csv"

CSV_COLUMNS = {
    "Invoice ID": "invoice_id",
    "Branch": "branch",
    "City": "city",
    "Customer type": "customer_type",
    "Gender": "gender",
    "Product line": "product_line",
    "Unit price": "unit_price",
    "Quantity": "quantity",
    "Tax 5%": "tax_5_percent",
    "Total": "total",
    "Date": "sale_date",
    "Time": "sale_time",
    "Payment": "payment",
    "cogs": "cogs",
    "gross margin percentage": "gross_margin_percentage",
    "gross income": "gross_income",
    "Rating": "rating",
}

STAGING_COLUMNS = list(CSV_COLUMNS.values())


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )


def get_connection():
    load_dotenv(PROJECT_ROOT / ".env")

    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "supermarket_sales"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD", "postgres"),
    )


def get_csv_path():
    csv_path = os.getenv("CSV_PATH")
    if not csv_path:
        return DEFAULT_CSV_PATH

    path = Path(csv_path)
    if path.is_absolute():
        return path
    return PROJECT_ROOT / path


def read_csv(csv_path):
    logging.info("Reading CSV: %s", csv_path)
    df = pd.read_csv(csv_path, dtype=str)

    missing_columns = set(CSV_COLUMNS) - set(df.columns)
    if missing_columns:
        missing = ", ".join(sorted(missing_columns))
        raise ValueError(f"CSV is missing required columns: {missing}")

    df = df.rename(columns=CSV_COLUMNS)[STAGING_COLUMNS]
    df = df.where(pd.notna(df), None)
    df["source_file"] = csv_path.name
    return df


def load_csv_to_staging(cursor, df):
    logging.info("Loading CSV rows to staging")

    columns = STAGING_COLUMNS + ["source_file"]
    values = [tuple(row) for row in df[columns].itertuples(index=False, name=None)]

    execute_values(
        cursor,
        """
        insert into staging.supermarket_sales_raw (
            invoice_id,
            branch,
            city,
            customer_type,
            gender,
            product_line,
            unit_price,
            quantity,
            tax_5_percent,
            total,
            sale_date,
            sale_time,
            payment,
            cogs,
            gross_margin_percentage,
            gross_income,
            rating,
            source_file
        )
        values %s
        on conflict (invoice_id) do update set
            branch = excluded.branch,
            city = excluded.city,
            customer_type = excluded.customer_type,
            gender = excluded.gender,
            product_line = excluded.product_line,
            unit_price = excluded.unit_price,
            quantity = excluded.quantity,
            tax_5_percent = excluded.tax_5_percent,
            total = excluded.total,
            sale_date = excluded.sale_date,
            sale_time = excluded.sale_time,
            payment = excluded.payment,
            cogs = excluded.cogs,
            gross_margin_percentage = excluded.gross_margin_percentage,
            gross_income = excluded.gross_income,
            rating = excluded.rating,
            source_file = excluded.source_file,
            loaded_at = current_timestamp
        """,
        values,
        page_size=1000,
    )

    logging.info("Staging load completed: %s CSV rows processed", len(df))


def load_staging_to_nds(cursor):
    logging.info("Loading staging to NDS")

    cursor.execute(
        """
        insert into nds.branch (branch_code, city)
        select branch, max(city) as city
        from staging.supermarket_sales_raw
        group by branch
        on conflict (branch_code) do update set
            city = excluded.city,
            updated_at = current_timestamp
        """
    )

    cursor.execute(
        """
        insert into nds.customer_segment (customer_type, gender)
        select distinct customer_type, gender
        from staging.supermarket_sales_raw
        on conflict (customer_type, gender) do update set
            updated_at = current_timestamp
        """
    )

    cursor.execute(
        """
        insert into nds.product_line (product_line_name)
        select distinct product_line
        from staging.supermarket_sales_raw
        on conflict (product_line_name) do update set
            updated_at = current_timestamp
        """
    )

    cursor.execute(
        """
        insert into nds.payment_method (payment_method_name)
        select distinct payment
        from staging.supermarket_sales_raw
        on conflict (payment_method_name) do update set
            updated_at = current_timestamp
        """
    )

    cursor.execute(
        """
        insert into nds.sale (
            invoice_id,
            branch_id,
            customer_segment_id,
            product_line_id,
            payment_method_id,
            sale_date,
            sale_time,
            unit_price,
            quantity,
            tax_5_percent,
            total,
            cogs,
            gross_margin_percentage,
            gross_income,
            rating
        )
        select
            s.invoice_id,
            b.branch_id,
            cs.customer_segment_id,
            pl.product_line_id,
            pm.payment_method_id,
            to_date(s.sale_date, 'MM/DD/YYYY') as sale_date,
            s.sale_time::time as sale_time,
            s.unit_price::numeric(12, 2) as unit_price,
            s.quantity::integer as quantity,
            s.tax_5_percent::numeric(12, 4) as tax_5_percent,
            s.total::numeric(12, 4) as total,
            s.cogs::numeric(12, 2) as cogs,
            s.gross_margin_percentage::numeric(12, 9) as gross_margin_percentage,
            s.gross_income::numeric(12, 4) as gross_income,
            s.rating::numeric(3, 1) as rating
        from staging.supermarket_sales_raw s
        join nds.branch b
            on b.branch_code = s.branch
        join nds.customer_segment cs
            on cs.customer_type = s.customer_type
           and cs.gender = s.gender
        join nds.product_line pl
            on pl.product_line_name = s.product_line
        join nds.payment_method pm
            on pm.payment_method_name = s.payment
        on conflict (invoice_id) do update set
            branch_id = excluded.branch_id,
            customer_segment_id = excluded.customer_segment_id,
            product_line_id = excluded.product_line_id,
            payment_method_id = excluded.payment_method_id,
            sale_date = excluded.sale_date,
            sale_time = excluded.sale_time,
            unit_price = excluded.unit_price,
            quantity = excluded.quantity,
            tax_5_percent = excluded.tax_5_percent,
            total = excluded.total,
            cogs = excluded.cogs,
            gross_margin_percentage = excluded.gross_margin_percentage,
            gross_income = excluded.gross_income,
            rating = excluded.rating,
            updated_at = current_timestamp
        """
    )

    logging.info("NDS load completed")


def load_nds_to_dds(cursor):
    logging.info("Loading NDS to DDS")

    cursor.execute(
        """
        insert into dds.dim_date (
            date_id,
            full_date,
            day_of_month,
            month_number,
            month_name,
            quarter_number,
            year_number,
            day_of_week_number,
            day_of_week_name,
            is_weekend
        )
        select distinct
            to_char(sale_date, 'YYYYMMDD')::integer as date_id,
            sale_date as full_date,
            extract(day from sale_date)::smallint as day_of_month,
            extract(month from sale_date)::smallint as month_number,
            trim(to_char(sale_date, 'Month')) as month_name,
            extract(quarter from sale_date)::smallint as quarter_number,
            extract(year from sale_date)::smallint as year_number,
            extract(isodow from sale_date)::smallint as day_of_week_number,
            trim(to_char(sale_date, 'Day')) as day_of_week_name,
            extract(isodow from sale_date) in (6, 7) as is_weekend
        from nds.sale
        on conflict (date_id) do update set
            full_date = excluded.full_date,
            day_of_month = excluded.day_of_month,
            month_number = excluded.month_number,
            month_name = excluded.month_name,
            quarter_number = excluded.quarter_number,
            year_number = excluded.year_number,
            day_of_week_number = excluded.day_of_week_number,
            day_of_week_name = excluded.day_of_week_name,
            is_weekend = excluded.is_weekend
        """
    )

    cursor.execute(
        """
        insert into dds.dim_branch (branch_id, branch_code, city)
        select branch_id, branch_code, city
        from nds.branch
        on conflict (branch_id) do update set
            branch_code = excluded.branch_code,
            city = excluded.city
        """
    )

    cursor.execute(
        """
        insert into dds.dim_customer_segment (
            customer_segment_id,
            customer_type,
            gender
        )
        select customer_segment_id, customer_type, gender
        from nds.customer_segment
        on conflict (customer_segment_id) do update set
            customer_type = excluded.customer_type,
            gender = excluded.gender
        """
    )

    cursor.execute(
        """
        insert into dds.dim_product_line (product_line_id, product_line_name)
        select product_line_id, product_line_name
        from nds.product_line
        on conflict (product_line_id) do update set
            product_line_name = excluded.product_line_name
        """
    )

    cursor.execute(
        """
        insert into dds.dim_payment_method (payment_method_id, payment_method_name)
        select payment_method_id, payment_method_name
        from nds.payment_method
        on conflict (payment_method_id) do update set
            payment_method_name = excluded.payment_method_name
        """
    )

    cursor.execute(
        """
        insert into dds.fact_sales (
            sale_id,
            invoice_id,
            date_id,
            branch_key,
            customer_segment_key,
            product_line_key,
            payment_method_key,
            sale_time,
            unit_price,
            quantity,
            tax_5_percent,
            total,
            cogs,
            gross_margin_percentage,
            gross_income,
            rating
        )
        select
            s.sale_id,
            s.invoice_id,
            to_char(s.sale_date, 'YYYYMMDD')::integer as date_id,
            db.branch_key,
            dcs.customer_segment_key,
            dpl.product_line_key,
            dpm.payment_method_key,
            s.sale_time,
            s.unit_price,
            s.quantity,
            s.tax_5_percent,
            s.total,
            s.cogs,
            s.gross_margin_percentage,
            s.gross_income,
            s.rating
        from nds.sale s
        join dds.dim_branch db
            on db.branch_id = s.branch_id
        join dds.dim_customer_segment dcs
            on dcs.customer_segment_id = s.customer_segment_id
        join dds.dim_product_line dpl
            on dpl.product_line_id = s.product_line_id
        join dds.dim_payment_method dpm
            on dpm.payment_method_id = s.payment_method_id
        on conflict (sale_id) do update set
            invoice_id = excluded.invoice_id,
            date_id = excluded.date_id,
            branch_key = excluded.branch_key,
            customer_segment_key = excluded.customer_segment_key,
            product_line_key = excluded.product_line_key,
            payment_method_key = excluded.payment_method_key,
            sale_time = excluded.sale_time,
            unit_price = excluded.unit_price,
            quantity = excluded.quantity,
            tax_5_percent = excluded.tax_5_percent,
            total = excluded.total,
            cogs = excluded.cogs,
            gross_margin_percentage = excluded.gross_margin_percentage,
            gross_income = excluded.gross_income,
            rating = excluded.rating
        """
    )

    logging.info("DDS load completed")


def main():
    setup_logging()
    csv_path = get_csv_path()
    df = read_csv(csv_path)
    validate_csv_frame(df)

    with get_connection() as connection:
        with connection.cursor() as cursor:
            load_csv_to_staging(cursor, df)
            validate_staging(cursor)
            load_staging_to_nds(cursor)
            load_nds_to_dds(cursor)
            validate_layer_row_counts(cursor)

    logging.info("ETL completed successfully")


if __name__ == "__main__":
    main()
