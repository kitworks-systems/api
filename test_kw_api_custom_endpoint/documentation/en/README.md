---
title: Test KW API Custom Endpoint. Purpose
---

# Test KW API Custom Endpoint

Ukrainian: [../README.md](../README.md)

This is a service module with automated tests for custom endpoints (Custom API controller module). It is used by developers and the code checking system. It has no screens or settings.

## Do not install on a production database

The module creates test tables in the database (categories, tags, documents with lines and others) and gives every internal user full rights to them. The API does not need it to work.

If the module is already installed on a production database, remove it via "Apps". Only the test tables disappear along with it. Before removing it, check that there are no endpoints created on models named "KW API Test": they will be deleted too.
