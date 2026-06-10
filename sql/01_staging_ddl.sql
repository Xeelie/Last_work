create schema if not exists staging;

drop table if exists staging.supermarket_sales_raw;

create table staging.supermarket_sales_raw (
    raw_id bigserial primary key,
    invoice_id text,
    branch text,
    city text,
    customer_type text,
    gender text,
    product_line text,
    unit_price text,
    quantity text,
    tax_5_percent text,
    total text,
    sale_date text,
    sale_time text,
    payment text,
    cogs text,
    gross_margin_percentage text,
    gross_income text,
    rating text,
    source_file text,
    loaded_at timestamp not null default current_timestamp
);

create unique index if not exists ux_supermarket_sales_raw_invoice_id
    on staging.supermarket_sales_raw (invoice_id);
