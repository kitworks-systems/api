class KwApiError(Exception):

    def __init__(self, *args, http_status=400):
        super().__init__(*args)
        self.http_status = http_status

    @property
    def code(self):
        if len(self.args) > 1:
            return self.args[0]
        if self.args:
            return 'internal_error'
        return ''

    @property
    def user_message(self):
        if len(self.args) > 1:
            return self.args[1]
        if self.args:
            return self.args[0]
        return ''

    @property
    def debug_message(self):
        if len(self.args) > 2:
            return self.args[2]
        return ''
