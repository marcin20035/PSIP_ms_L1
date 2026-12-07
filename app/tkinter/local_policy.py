"""Offline policy for the desktop application (no environment bypass)."""
# [NAUKA] Dopuszcza tylko lokalny adres bazy; odrzuca zewnętrzne serwery.
# Wejście: host.
# Ważne wywołania w tym bloku: ValueError.
def local_db_host(host):
    if host not in ('localhost', '127.0.0.1', '::1'):
        raise ValueError('Tryb lokalny: baza musi działać na tym komputerze.')
    return '127.0.0.1' if host == 'localhost' else host
