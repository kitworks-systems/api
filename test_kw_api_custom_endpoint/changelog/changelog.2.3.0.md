- coverage for many2many sync mode: 'sync' now resolves every inbound
  line to an id (existing ids, {id} dicts, or find_or_create by
  match_field for new ones) and replaces the set via (6,0,ids),
  dropping absent links symmetrically with one2many sync
  (test_relation_inbound.py).
