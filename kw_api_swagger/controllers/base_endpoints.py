BASE_ENDPOINTS = {
    "/kw_api/auth/token": {
        "post": {
            "summary": "Token creation",
            "description": "Creating a token for "
                           "a user using login and password",
            "security": [
                {
                    "bearerAuth": []
                }
            ],
            "requestBody": {
                "required": True,
                "content": {
                    "application/json": {
                        "schema": {
                            "type": "object",
                            "properties": {
                                "login": {
                                    "type": "string",
                                    "example": "string"
                                },
                                "password": {
                                    "type": "string",
                                    "example": "string"
                                }
                            }
                        }
                    }
                }
            },
            "responses": {
                "200": {
                    "description": "OK (Successfully)",
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "properties": {
                                    "name": {
                                        "type": "string",
                                        "example": "2d3a7e742395b722619a180"
                                                   "41ab97e91993896ab453d"
                                    },
                                    "user_id": {
                                        "type": "integer",
                                        "example": 1
                                    },
                                    "expire_date": {
                                        "type": "string",
                                        "example": "2024-01-01 00:00:00"
                                    },
                                    "is_expired": {
                                        "type": "boolean",
                                        "example": False
                                    },
                                    "refresh_token": {
                                        "type": "string",
                                        "example": "2df15d979966e17ac6644bd3"
                                                   "e0cc7ce99ae0358dbf10"
                                    },
                                    "refresh_token_expire_date": {
                                        "type": "string",
                                        "example": "2024-01-01 00:00:00"
                                    },
                                    "is_refresh_token_expired": {
                                        "type": "boolean",
                                        "example": False
                                    }
                                }
                            }
                        }
                    }
                },
                "400": {
                    "description": "Bad Request (Invalid request)"
                },
                "401": {
                    "description": "Bad Request (Invalid request)",
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "properties": {
                                    "error": {
                                        "type": "object",
                                        "properties": {
                                            "code": {
                                                "type": "string",
                                                "example": "auth_error"
                                            },
                                            "message": {
                                                "type": "string",
                                                "example": "Wrong login "
                                                           "/ password"
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        },
        "delete": {
            "summary": "Delete token",
            "responses": {
                "200": {
                    "description": "Token has been successfully deleted"
                },
                "400": {
                    "description": "Bad Request (Invalid request)"
                }
            }
        }
    },
    "/kw_api/auth/token/refresh": {
        "post": {
            "summary": "Refresh main token with refresh token",
            "description": "Refresh main token with refresh token",
            "security": [
                {
                    "bearerAuth": []
                }
            ],
            "requestBody": {
                "required": True,
                "content": {
                    "application/json": {
                        "schema": {
                            "type": "object",
                            "properties": {
                                "refreshToken": {
                                    "type": "string",
                                    "example": "string"
                                }
                            }
                        }
                    }
                }
            },
            "responses": {
                "200": {
                    "description": "OK (Successfully)",
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "properties": {
                                    "name": {
                                        "type": "string",
                                        "example": "2d3a7e742395b722619a1804"
                                                   "1ab97e91593896ab453d"
                                    },
                                    "user_id": {
                                        "type": "integer",
                                        "example": 1
                                    },
                                    "expire_date": {
                                        "type": "string",
                                        "example": "2024-01-01 00:00:00"
                                    },
                                    "is_expired": {
                                        "type": "boolean",
                                        "example": False
                                    },
                                    "refresh_token": {
                                        "type": "string",
                                        "example": "2df15d979966e17ac6644bd3e"
                                                   "0cc7ce99ae0358dbf10"
                                    },
                                    "refresh_token_expire_date": {
                                        "type": "string",
                                        "example": "2024-01-01 00:00:00"
                                    },
                                    "is_refresh_token_expired": {
                                        "type": "boolean",
                                        "example": False
                                    }
                                }
                            }
                        }
                    }
                },
                "400": {
                    "description": "Bad Request (Invalid request)"
                },
                "401": {
                    "description": "Bad Request (Invalid request)",
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "properties": {
                                    "error": {
                                        "type": "object",
                                        "properties": {
                                            "code": {
                                                "type": "string",
                                                "example": "auth_error"
                                            },
                                            "message": {
                                                "type": "string",
                                                "example": "Wrong token"
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}


ENDPOINT_ATTRS = [
    {
        'endpoint_url': '/kw_api/custom/{API_URL}',
        'check_add': 'is_list_enabled',
        'is_need_body_to_200': True,
        'description_in_403': 'List forbidden',
        'api_method': 'get',
    },
    {
        'endpoint_url': '/kw_api/custom/{API_URL}/{{API_ID_FIELD}}',
        'check_add': 'is_get_enabled',
        'is_need_body_to_200': True,
        'is_need_api_field': True,
        'description_in_403': 'Get forbidden',
        'api_method': 'get',
    },
    {
        'endpoint_url': '/kw_api/custom/{API_URL}',
        'is_required_body': True,
        'check_add': 'is_create_enabled',
        'is_need_body_to_200': True,
        'description_in_403': 'Create forbidden',
        'api_method': 'post',
    },
    {
        'endpoint_url': '/kw_api/custom/{API_URL}/{{API_ID_FIELD}}',
        'check_add': 'is_update_enabled',
        'is_need_body_to_200': True,
        'is_need_api_field': True,
        'is_required_body': True,
        'description_in_403': 'Update forbidden',
        'api_method': 'post',
    },
    {
        'endpoint_url': '/kw_api/custom/{API_URL}/{{API_ID_FIELD}}',
        'check_add': 'is_delete_enabled',
        'is_need_body_to_200': False,
        'description_in_403': 'Delete forbidden',
        'api_method': 'delete',
        'is_need_api_field': True,
        'description_in_200': 'Object {Attribute} was deleted',
    },
]
