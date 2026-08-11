- feature: `kw.api.custom.endpoint.field` gains `is_required` and
  `is_set_default_value`. `is_required` marks an inbound field as mandatory
  in the request payload for `response`/`delete`/`change`; a missing or
  blank value raises a `422 endpoint_error` listing the missing fields.
  `is_set_default_value`, together with the new `default_value_*` fields
  (`default_value_char`, `default_value_integer`, `default_value_float`,
  `default_value_boolean`, `default_value_date`, `default_value_datetime`,
  `default_value_selection_id`, `default_value_many2one_id`,
  `default_value_m2m_ids`), fills the corresponding value on `create`/
  `write` whenever the incoming payload omits that field
  - `default_value_selection_id` and `default_value_many2one_id` are
    constrained (`_check_model_field`) to belong to the endpoint field's
    model field / comodel
  - a new model `kw.api.custom.endpoint.field.default.m2m` stores the
    default line items (via `value_ref`, a `Reference` field) used to
    build the default value for `many2many`/`one2many` fields
- fix: `get_missing_required_fields` / required-field validation is no
  longer duplicated across `response`, `delete` (`custom_endpoint.py`) and
  `change` (`custom_endpoint_inbound.py`); all three now call the shared
  private helper `_kw_assert_required_params`
- fix: `CustomEndpointField.get_default_value` returned the
  `ir.model.fields.selection` recordset for `selection` fields instead of
  its string `value`, which is not serializable / writable through the
  ORM `vals` dict. It now returns `default_value_selection_id.value`
