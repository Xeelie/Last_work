create schema if not exists dds;

drop table if exists dds.fact_sales;
drop table if exists dds.dim_payment_method;
drop table if exists dds.dim_product_line;
drop table if exists dds.dim_customer_segment;
drop table if exists dds.dim_branch;
drop table if exists dds.dim_date;

create table dds.dim_date (
    date_id integer primary key,
    full_date date not null unique,
    day_of_month smallint not null,
    month_number smallint not null,
    month_name varchar(20) not null,
    quarter_number smallint not null,
    year_number smallint not null,
    day_of_week_number smallint not null,
    day_of_week_name varchar(20) not null,
    is_weekend boolean not null
);

create table dds.dim_branch (
    branch_key bigserial primary key,
    branch_id bigint not null unique,
    branch_code varchar(10) not null,
    city varchar(100) not null
);

create table dds.dim_customer_segment (
    customer_segment_key bigserial primary key,
    customer_segment_id bigint not null unique,
    customer_type varchar(50) not null,
    gender varchar(20) not null
);

create table dds.dim_product_line (
    product_line_key bigserial primary key,
    product_line_id bigint not null unique,
    product_line_name varchar(100) not null
);

create table dds.dim_payment_method (
    payment_method_key bigserial primary key,
    payment_method_id bigint not null unique,
    payment_method_name varchar(50) not null
);

create table dds.fact_sales (
    sale_key bigserial primary key,
    sale_id bigint not null unique,
    invoice_id varchar(50) not null,
    date_id integer not null references dds.dim_date (date_id),
    branch_key bigint not null references dds.dim_branch (branch_key),
    customer_segment_key bigint not null references dds.dim_customer_segment (customer_segment_key),
    product_line_key bigint not null references dds.dim_product_line (product_line_key),
    payment_method_key bigint not null references dds.dim_payment_method (payment_method_key),
    sale_time time not null,
    unit_price numeric(12, 2) not null,
    quantity integer not null,
    tax_5_percent numeric(12, 4) not null,
    total numeric(12, 4) not null,
    cogs numeric(12, 2) not null,
    gross_margin_percentage numeric(12, 9) not null,
    gross_income numeric(12, 4) not null,
    rating numeric(3, 1)
);

create index if not exists ix_fact_sales_date_id
    on dds.fact_sales (date_id);

create index if not exists ix_fact_sales_branch_key
    on dds.fact_sales (branch_key);

create index if not exists ix_fact_sales_product_line_key
    on dds.fact_sales (product_line_key);
