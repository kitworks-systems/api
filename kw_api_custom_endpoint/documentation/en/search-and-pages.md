---
title: Custom endpoints. Search and pages
---

# Search and pagination

Pass these rules on to the partner. They apply to endpoints with "Kind" "Fields".

## Filters

You can filter only by fields marked "Is Searchable". The condition is added to the URL: `name__ilike=трейд`. The name is taken from "Outbound Name".

| Suffix | Condition |
|---|---|
| no suffix | substring search for text and selection fields, exact match for the rest |
| `__eq`, `__not_eq` | equals, does not equal |
| `__gt`, `__gte` | greater than, greater than or equal |
| `__lt`, `__lte` | less than, less than or equal |
| `__like`, `__ilike` | contains (case-sensitive, case-insensitive) |
| `__not_like`, `__not_ilike` | does not contain |
| `__empty`, `__not_empty` | empty, not empty (the suffix value is any non-empty one) |

A related record is searched by number, for example `country__eq=233`. Search by fields of a related record (`country__name__ilike=...`) works when the field has a "Data Endpoint" and the required field is marked "Is Searchable" there.

> A filter on a field that is not allowed for search is silently ignored: the partner gets a broader list without an error. When connecting, check together that the filters really narrow the result.

In addition, the `update_date` parameter returns only records changed after the specified date and time.

## Pages

When "Is Paginated" is enabled, the partner controls the output with the `pageIndex` (page number from 0) and `pageSize` (records per page, initially 100) parameters. The response contains the total number of records and a last-page flag.

When "Is Paginated" is disabled, all records are returned as a single list. If exactly one record is found, the record itself is returned instead of a list. Keep pagination enabled for large models.
