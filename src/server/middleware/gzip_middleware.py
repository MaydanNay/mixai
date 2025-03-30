from starlette.middleware.gzip import GZipMiddleware

def gzip_middleware(app):
    """
    Возвращает GZipMiddleware с заданным порогом сжатия.
    """
    minimum_size=1000
    return GZipMiddleware(app, minimum_size=minimum_size)
