- coverage for the many2many empty-inbound-list fix: an empty array
  for a many2many field now clears the set ((6,0,[]) instead of a
  no-op) (test_relation_inbound.py).
