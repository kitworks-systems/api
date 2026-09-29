- endpoint export/import between databases: "Export JSON" action (form
  button and list server action) produces a portable JSON of the
  selected endpoints; an Import wizard recreates them. References are
  resolved by name, not id (model/fields by name, data_endpoint by
  api_name, run-as and alert users by login); the per-endpoint log
  source is regenerated on import (its random name is never carried
  over). Import mode is chosen by the user: update existing by
  api_name (upsert) or create new only.
- related-model search gating also covers one2many fields.
