- fixed CORS headers missing on early-error responses: CORS-enabled
  custom endpoints lost their CORS headers when the response was
  produced before the controller body ran (malformed JSON body parsed
  in pre_dispatch, or an unknown-endpoint 404).
- dispatcher.pre_dispatch now gates parse_body/parse_pagination behind
  kw_dynamic_auth, the same way auth is gated, so dynamic-auth routes
  parse inside the controller after the CORS flag is set; this also
  removes a double body parse. Core (non-dynamic) routes are unchanged.
