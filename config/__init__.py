# Permet d'utiliser PyMySQL (pur Python, s'installe partout) à la place de mysqlclient.
try:
    import MySQLdb  # noqa: F401  (mysqlclient est installé : rien à faire)
except ImportError:
    try:
        import pymysql
        pymysql.version_info = (1, 4, 6, 'final', 0)
        pymysql.install_as_MySQLdb()
    except ImportError:
        pass
