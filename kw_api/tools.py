import hashlib

TRUE_STRINGS = ('1', 'true', 'yes', 'on')


def credential_hash(value):
    return hashlib.sha256(value.encode()).hexdigest()


def str2bool(value, default=False):
    if value is None or value is False:
        return default
    if value is True:
        return True
    return str(value).strip().lower() in TRUE_STRINGS
