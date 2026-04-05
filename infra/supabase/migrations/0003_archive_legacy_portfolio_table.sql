-- Archive legacy table to avoid naming confusion with canonical `public.portfolios`.
-- This preserves historical rows while preventing accidental runtime usage.

do $$
begin
  if to_regclass('public.portfolio') is not null and to_regclass('public.portfolio_legacy_backup') is null then
    execute 'alter table public.portfolio rename to portfolio_legacy_backup';
  end if;
end $$;

comment on table public.portfolio_legacy_backup is
  'Legacy backup table archived on 2026-03-07. Canonical table is public.portfolios.';
