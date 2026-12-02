-- StayOdds: free Aviationstack plan (100 requests/month) used only on the day of a flight.
-- Monthly hard cap (default 90, leaving 10 spare) + shared cache so one lookup serves every device.

CREATE TABLE IF NOT EXISTS public.api_monthly_usage (
  service TEXT NOT NULL,
  usage_month DATE NOT NULL,
  request_count INTEGER NOT NULL DEFAULT 0 CHECK (request_count >= 0),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (service, usage_month)
);
ALTER TABLE public.api_monthly_usage ENABLE ROW LEVEL SECURITY;

CREATE OR REPLACE FUNCTION public.try_consume_monthly_quota(
  p_service TEXT,
  p_monthly_cap INTEGER DEFAULT 90
)
RETURNS TABLE (allowed BOOLEAN, current_count INTEGER, monthly_cap INTEGER)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
#variable_conflict use_column
DECLARE
  v_month DATE := date_trunc('month', NOW() AT TIME ZONE 'UTC')::DATE;
  v_count INTEGER;
BEGIN
  IF p_monthly_cap <= 0 THEN
    RETURN QUERY SELECT FALSE, 0, p_monthly_cap; RETURN;
  END IF;
  INSERT INTO public.api_monthly_usage (service, usage_month, request_count)
  VALUES (p_service, v_month, 0)
  ON CONFLICT (service, usage_month) DO NOTHING;

  UPDATE public.api_monthly_usage
  SET request_count = request_count + 1, updated_at = NOW()
  WHERE service = p_service AND usage_month = v_month AND request_count < p_monthly_cap
  RETURNING request_count INTO v_count;

  IF FOUND THEN
    RETURN QUERY SELECT TRUE, v_count, p_monthly_cap;
  ELSE
    SELECT u.request_count INTO v_count FROM public.api_monthly_usage u
    WHERE u.service = p_service AND u.usage_month = v_month;
    RETURN QUERY SELECT FALSE, COALESCE(v_count, 0), p_monthly_cap;
  END IF;
END;
$$;
REVOKE ALL ON FUNCTION public.try_consume_monthly_quota(TEXT, INTEGER) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.try_consume_monthly_quota(TEXT, INTEGER) TO service_role;

-- Shared cache: one row per flight per departure date.
CREATE TABLE IF NOT EXISTS public.flight_status_cache (
  flight_iata TEXT NOT NULL,
  flight_date DATE NOT NULL,
  payload JSONB,
  lookups INTEGER NOT NULL DEFAULT 0,
  fetched_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (flight_iata, flight_date)
);
ALTER TABLE public.flight_status_cache ENABLE ROW LEVEL SECURITY;
