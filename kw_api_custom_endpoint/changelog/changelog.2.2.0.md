- api_name is now unique (SQL constraint): it defines the
  /kw_api/custom/<api_name> route, so duplicates left one endpoint
  silently unreachable. A pre-migration aborts the update with the
  list of duplicates if any exist, instead of skipping the constraint.
