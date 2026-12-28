-- Read-only inventory for the existing Supabase CMS integration.
-- Run in the Supabase SQL editor and share the result before mapping Django models.

select table_schema, table_name, column_name, ordinal_position, data_type,
       udt_name, is_nullable, column_default
from information_schema.columns
where table_name in (
  'cms_pages', 'cms_sections', 'cms_media', 'faqs',
  'announcements', 'cms_menu_items'
)
order by table_schema, table_name, ordinal_position;

select n.nspname as schema_name, c.relname as table_name,
       con.conname as constraint_name, con.contype as constraint_type,
       pg_get_constraintdef(con.oid) as definition
from pg_constraint con
join pg_class c on c.oid = con.conrelid
join pg_namespace n on n.oid = c.relnamespace
where c.relname in (
  'cms_pages', 'cms_sections', 'cms_media', 'faqs',
  'announcements', 'cms_menu_items'
)
order by n.nspname, c.relname, con.conname;

select schemaname, tablename, indexname, indexdef
from pg_indexes
where tablename in (
  'cms_pages', 'cms_sections', 'cms_media', 'faqs',
  'announcements', 'cms_menu_items'
)
order by schemaname, tablename, indexname;

select n.nspname as schema_name, c.relname as table_name,
       c.relrowsecurity as row_security_enabled,
       c.relforcerowsecurity as row_security_forced
from pg_class c
join pg_namespace n on n.oid = c.relnamespace
where c.relname in (
  'cms_pages', 'cms_sections', 'cms_media', 'faqs',
  'announcements', 'cms_menu_items'
)
order by n.nspname, c.relname;

select schemaname, tablename, policyname, permissive, roles, cmd, qual, with_check
from pg_policies
where tablename in (
  'cms_pages', 'cms_sections', 'cms_media', 'faqs',
  'announcements', 'cms_menu_items'
)
order by schemaname, tablename, policyname;

select id, name, public, file_size_limit, allowed_mime_types
from storage.buckets
order by name;
