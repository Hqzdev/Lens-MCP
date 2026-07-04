CREATE TABLE public.customers (
  id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  email text NOT NULL UNIQUE,
  full_name text NOT NULL,
  created_at timestamp NOT NULL DEFAULT now()
);

CREATE TABLE public.orders (
  id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  customer_id integer NOT NULL REFERENCES public.customers(id),
  total numeric(10, 2) NOT NULL,
  status text NOT NULL,
  created_at timestamp NOT NULL DEFAULT now()
);

INSERT INTO public.customers (email, full_name)
VALUES
  ('ada@example.com', 'Ada Lovelace'),
  ('grace@example.com', 'Grace Hopper'),
  ('katherine@example.com', 'Katherine Johnson');

INSERT INTO public.orders (customer_id, total, status)
VALUES
  (1, 149.90, 'paid'),
  (1, 29.50, 'refunded'),
  (2, 499.00, 'paid'),
  (3, 89.99, 'pending');

CREATE USER lens_readonly WITH PASSWORD 'lens_readonly';
GRANT CONNECT ON DATABASE lens_demo TO lens_readonly;
GRANT USAGE ON SCHEMA public TO lens_readonly;
GRANT SELECT ON public.customers TO lens_readonly;
GRANT SELECT ON public.orders TO lens_readonly;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO lens_readonly;
