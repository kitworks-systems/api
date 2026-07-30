- hardened inbound relation resolution coverage, following a code
  review of the relational inbound resolver: an explicit one2many
  `(1,id,vals)` id (or a find_or_create match) is now checked against
  the parent's current children and a foreign id is rejected with 422
  (test_o2m_foreign_id_rejected); inline create of a related record
  without a configured data endpoint (the is_changeable allow-list)
  returns 422 instead of forwarding arbitrary client keys to
  comodel.create (test_inline_create_requires_data_endpoint); external
  -key lookups are batched instead of one search per inbound line; and
  falsy match values (0, '') are honored via membership instead of
  being treated as missing (test_relation_inbound.py).
- tests that intentionally assert auth/ACL/operation denials are now
  decorated with @mute_logger so the expected access_error / "not
  allowed" / "Access Denied by ACLs" lines no longer pollute test
  output; no behavior change (test_cors.py, test_route_path.py,
  test_security.py).
- CORS-on-early-error coverage: malformed JSON body now returns 4xx
  with CORS headers, an unknown endpoint api_name returns 404 with
  CORS headers, and a malformed body on a non-CORS endpoint carries no
  CORS headers (test_cors.py).
