"""Offline policy for the desktop application (no environment bypass)."""
# Tekst dokumentacji.
# [NAUKA] Dopuszcza tylko lokalny adres bazy; odrzuca zewnętrzne serwery.
# Wejście: host.
# Ważne wywołania w tym bloku: ValueError.
def local_db_host(host):
# Dopuszcza tylko lokalny adres bazy; odrzuca zewnętrzne serwery.
    if host not in ('localhost', '127.0.0.1', '::1'):
    # Wykonuje blok, gdy host not in ('localhost', '127.0.0.1', '::1').
        raise ValueError('Tryb lokalny: baza musi działać na tym komputerze.')
        # Zgłasza wyjątek i przerywa normalny przebieg.
    return '127.0.0.1' if host == 'localhost' else host
    # Kończy funkcję i zwraca '127.0.0.1' if host == 'localhost' else host. Wybiera pierwszą wartość, gdy zachodzi host == 'localhost', w przeciwnym razie drugą.
