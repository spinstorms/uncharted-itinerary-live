Before anything else: `git pull --rebase`, read AGENTS_WORKING.md, claim the files you will change there (commit + push the line), and
release it when you finish. Other Claude sessions work on this repo at the same time.

# Rules for every Claude session working in this repo

## Supabase: stay inside the free plan (5 GB egress a month)
In Dec 2026 we went over (5.22 GB) because jobs downloaded every table again on each run. So:
1. Never download whole tables without the cache. Use `sb_get_all()` from scripts/build_stayodds_site.py, which reuses
   `.sb-cache` unless `public.table_versions` says the table changed (triggers bump it). Every workflow that reads
   whole tables needs the "Reuse today's unchanged Supabase tables" actions/cache step (copy it from
   .github/workflows/apply-pending-reviews.yml).
2. Select only the columns you need (`select=id,name`, not `select=*`), and filter on the server (`?id=in.(...)`).
3. Batch work: one run that does 50 hotels, not 50 runs. Don't trigger a data workflow per small change, and don't
   push data/pending-reviews.json over and over (each push runs a full rebuild).
4. Writes are fine and cheap. Reading back what you just wrote is not needed.
5. No new scheduled jobs that read Supabase without Oliver's OK. Check usage before big jobs:
   Supabase dashboard → Organization → Usage → Egress (the cycle resets on the 21st).
6. If a new data table is added, add it to the trigger list in supabase/migrations/006_table_versions.sql.
