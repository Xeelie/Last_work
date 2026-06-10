create schema if not exists nds;

drop table if exists nds.sale;
drop table if exists nds.payment_method;
drop table if exists nds.product_line;
drop table if exists nds.customer_segment;
drop table if exists nds.branch;

create table nds.branch (
    branch_id bigserial primary key,
    branch_code varchar(10) not null unique,
    city varchar(100) not null,
    created_at timestamp not null default current_timestamp,
    updated_at timestamp not null default current_timestamp
);

create table nds.customer_segment (
    customer_segment_id bigserial primary key,
    customer_type varchar(50) not null,
    gender varchar(20) not null,
    created_at timestamp not null default current_timestamp,
    updated_at timestamp not null default current_timestamp,
    unique (customer_type, gender)
);

create table nds.product_line (
    product_line_id bigserial primary key,
    product_line_name varchar(100) not null unique,
    created_at timestamp not null default current_timestamp,
    updated_at timestamp not null default current_timestamp
);

create table nds.payment_method (
    payment_method_id bigserial primary key,
    payment_method_name varchar(50) not null unique,
    created_at timestamp not null default current_timestamp,
    updated_at timestamp not null default current_timestamp
);

create table nds.sale (
    sale_id bigserial primary key,
    invoice_id varchar(50) not null unique,
    branch_id bigint not null references nds.branch (branch_id),
    customer_segment_id bigint not null references nds.customer_segment (customer_segment_id),
    product_line_id bigint not null references nds.product_line (product_line_id),
    payment_method_id bigint not null references nds.payment_method (payment_method_id),
    sale_date date not null,
    sale_time time not null,
    unit_price numeric(12, 2) not null,
    quantity integer not null,
    tax_5_percent numeric(12, 4) not null,
    total numeric(12, 4) not null,
    cogs numeric(12, 2) not null,
    gross_margin_percentage numeric(12, 9) not null,
    gross_income numeric(12, 4) not null,
    rating numeric(3, 1),
    created_at timestamp not null default current_timestamp,
    updated_at timestamp not null default current_timestamp
);

create index if not exists ix_nds_sale_sale_date
    on nds.sale (sale_date);

create index if not exists ix_nds_sale_branch_id
    on nds.sale (branch_id);
