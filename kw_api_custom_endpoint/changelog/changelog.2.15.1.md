- fixed a `code` kind endpoint answering a PostgreSQL concurrency error
  raised inside its snippet (serialization failure, lock not available,
  deadlock detected) with a `400 endpoint_error` "Wrong Settings". The
  snippet wrapper now re-raises the errors Odoo lists in
  `PG_CONCURRENCY_EXCEPTIONS_TO_RETRY`, so Odoo's request retry rolls the
  transaction back and reruns the whole request. Every other exception
  from the snippet is answered as before
