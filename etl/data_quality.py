import logging


LOGGER = logging.getLogger(__name__)


class DataQualityError(Exception):
    """Raised when a data quality check fails."""


def validate_csv_frame(df):
    LOGGER.info("Running CSV data quality checks")

    empty_invoice_ids = df["invoice_id"].isna() | (df["invoice_id"].str.strip() == "")
    if empty_invoice_ids.any():
        raise DataQualityError(
            f"invoice_id is not empty: failed rows = {empty_invoice_ids.sum()}"
        )
    LOGGER.info("DQ passed: CSV invoice_id is not empty")

    duplicate_invoice_ids = df["invoice_id"].duplicated(keep=False)
    if duplicate_invoice_ids.any():
        raise DataQualityError(
            f"invoice_id is unique in CSV: failed rows = {duplicate_invoice_ids.sum()}"
        )
    LOGGER.info("DQ passed: CSV invoice_id is unique")


def _fetch_one(cursor, query):
    cursor.execute(query)
    return cursor.fetchone()[0]


def _assert_zero(cursor, check_name, query):
    failed_rows = _fetch_one(cursor, query)
    if failed_rows:
        raise DataQualityError(f"{check_name}: failed rows = {failed_rows}")
    LOGGER.info("DQ passed: %s", check_name)


def validate_staging(cursor):
    LOGGER.info("Running staging data quality checks")

    _assert_zero(
        cursor,
        "invoice_id is not empty",
        """
        select count(*)
        from staging.supermarket_sales_raw
        where invoice_id is null
           or btrim(invoice_id) = ''
        """,
    )

    _assert_zero(
        cursor,
        "invoice_id is unique",
        """
        select count(*)
        from (
            select invoice_id
            from staging.supermarket_sales_raw
            group by invoice_id
            having count(*) > 1
        ) duplicates
        """,
    )

    _assert_zero(
        cursor,
        "quantity > 0",
        """
        select count(*)
        from staging.supermarket_sales_raw
        where quantity is null
           or not case
                when btrim(quantity) ~ '^[0-9]+$'
                then btrim(quantity)::integer > 0
                else false
           end
        """,
    )

    _assert_zero(
        cursor,
        "unit_price > 0",
        """
        select count(*)
        from staging.supermarket_sales_raw
        where unit_price is null
           or not case
                when btrim(unit_price) ~ '^[0-9]+(\\.[0-9]+)?$'
                then btrim(unit_price)::numeric > 0
                else false
           end
        """,
    )

    _assert_zero(
        cursor,
        "total > 0",
        """
        select count(*)
        from staging.supermarket_sales_raw
        where total is null
           or not case
                when btrim(total) ~ '^[0-9]+(\\.[0-9]+)?$'
                then btrim(total)::numeric > 0
                else false
           end
        """,
    )

    _assert_zero(
        cursor,
        "tax_5_percent >= 0",
        """
        select count(*)
        from staging.supermarket_sales_raw
        where tax_5_percent is null
           or not case
                when btrim(tax_5_percent) ~ '^[0-9]+(\\.[0-9]+)?$'
                then btrim(tax_5_percent)::numeric >= 0
                else false
           end
        """,
    )

    _assert_zero(
        cursor,
        "rating between 0 and 10",
        """
        select count(*)
        from staging.supermarket_sales_raw
        where rating is null
           or not case
                when btrim(rating) ~ '^[0-9]+(\\.[0-9]+)?$'
                then btrim(rating)::numeric between 0 and 10
                else false
           end
        """,
    )


def validate_layer_row_counts(cursor):
    LOGGER.info("Running layer row count checks")

    cursor.execute(
        """
        select
            (select count(*) from staging.supermarket_sales_raw) as staging_count,
            (select count(*) from nds.sale) as nds_sale_count,
            (select count(*) from dds.fact_sales) as dds_fact_sales_count
        """
    )
    staging_count, nds_sale_count, dds_fact_sales_count = cursor.fetchone()

    if staging_count != nds_sale_count or staging_count != dds_fact_sales_count:
        raise DataQualityError(
            "Layer row counts do not match: "
            f"staging={staging_count}, "
            f"nds.sale={nds_sale_count}, "
            f"dds.fact_sales={dds_fact_sales_count}"
        )

    LOGGER.info(
        "DQ passed: row counts match: staging=%s, nds.sale=%s, dds.fact_sales=%s",
        staging_count,
        nds_sale_count,
        dds_fact_sales_count,
    )
