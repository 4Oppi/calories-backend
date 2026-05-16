[alembic]
script_location = alembic
prepend_sys_path = .

# DATABASE_URL is injected at runtime from the environment in env.py.
# You can also set it here for local development:
# sqlalchemy.url = postgresql+asyncpg://postgres:postgres@localhost/nutrios

[loggers]
keys = root,sqlalchemy,alembic

[handlers]
keys = console

[formatters]
keys = generic

[logger_root]
level = WARN
handlers = console
qualname =

[logger_sqlalchemy]
level = WARN
handlers =
qualname = sqlalchemy.engine

[logger_alembic]
level = INFO
handlers =
qualname = alembic

[handler_console]
class = StreamHandler
args = (sys.stderr,)
level = NOTSET
formatter = generic

[formatter_generic]
format = %(levelname)-5.5s [%(name)s] %(message)s
datefmt = %H:%M:%S
