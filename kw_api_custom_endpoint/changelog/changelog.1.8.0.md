- By-id GET, POST and DELETE resolve the record through the endpoint
  domain for field endpoints (kind='function' endpoints receive the raw
  id as before): a record the domain excludes answers 400 Wrong ID, and
  an archived record is reachable when the domain admits it, e.g.
  [("active", "in", [True, False])].
- POST and DELETE on an id that resolves to nothing answer 400 Wrong ID
  instead of 200.
- A by-id call on an endpoint whose domain cannot be evaluated or
  queried answers 400 Wrong Settings and changes nothing; the reason is
  logged as a server warning.
- A DELETE with no id answers 403 Delete forbidden when delete is
  disabled, and 400 Wrong ID otherwise, for every endpoint kind: it no
  longer resolves the id field against an empty value and unlinks the
  first record that matches, and on a kind=function endpoint the
  response function is no longer called without an id.
- A refused request writes one API log row carrying its code and
  response, instead of two rows of which the first stayed blank, and a
  refusal on a CORS endpoint now answers with the CORS headers.
- Behaviour change: a by-id POST or DELETE on a record outside an
  existing endpoint's domain now answers 400 Wrong ID instead of writing
  or deleting that record, and a DELETE with no id no longer runs a
  kind='function' endpoint's response function, so an integration that
  relied on either has to widen the endpoint domain or start passing an
  id.
