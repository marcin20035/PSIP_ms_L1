"""Shared IOP display rules and local application login (not a database role)."""
# Tekst dokumentacji.
import hmac
# Udostępnia hmac.
import tkinter as tk
# Udostępnia tkinter jako tk.
from tkinter import ttk
# Udostępnia ttk z modułu tkinter.

IOP_COLORS = [(-.6, (165, 0, 38)), (-.3, (215, 48, 39)),
# Tworzy listę dla IOP_COLORS.
              (-.05, (244, 165, 130)), (.05, (255, 255, 255)),
              # Dalsza część wyrażenia lub tekstu w moduł.
              (.3, (166, 217, 106)), (.6, (26, 152, 80)), (1, (0, 104, 55))]
              # Dalsza część wyrażenia lub tekstu w moduł.
LABELS = {
# Tworzy słownik dla LABELS.
    'iop_offroad': 'Przejezdność pozadrogowa — IOP v2',
    # Kolejna część danych lub definicji używanej w moduł.
    'road_km_km2': 'Gęstość dróg (km/km²)',
    # Kolejna część danych lub definicji używanej w moduł.
    'barrier_km_km2': 'Gęstość potencjalnych barier (km/km²)',
    # Kolejna część danych lub definicji używanej w moduł.
    'fraction_hard': 'Udział budynków, wód i zbiorników',
    # Kolejna część danych lub definicji używanej w moduł.
    'fraction_urban': 'Udział pozostałej zabudowy',
    # Kolejna część danych lub definicji używanej w moduł.
    'unknown_fraction': 'Udział nierozpoznanego pokrycia',
    # Kolejna część danych lub definicji używanej w moduł.
    'fraction_wet': 'Udział mokradeł i szuwarów',
    # Kolejna część danych lub definicji używanej w moduł.
    'fraction_forest': 'Udział lasów', 'fraction_grass': 'Udział traw i upraw',
    # Kolejna część danych lub definicji używanej w moduł.
    'fraction_excavation': 'Udział wyrobisk', 'fraction_waste': 'Udział składowisk',
    # Kolejna część danych lub definicji używanej w moduł.
    'fraction_shrub': 'Udział krzewów', 'fraction_orchard': 'Udział upraw trwałych',
    # Kolejna część danych lub definicji używanej w moduł.
    'fraction_square': 'Udział placów', 'fraction_unused': 'Udział gruntów nieużytkowanych',
    # Kolejna część danych lub definicji używanej w moduł.
    'fraction_other_open': 'Udział innych terenów otwartych',
    # Kolejna część danych lub definicji używanej w moduł.
}
# Domyka słownik lub zbiór.
SIMPLE_METRICS = ['iop_offroad', 'road_km_km2', 'barrier_km_km2',
# Tworzy listę dla SIMPLE_METRICS.
                  'fraction_hard', 'fraction_urban', 'unknown_fraction']
                  # Dalsza część wyrażenia lub tekstu w moduł.

# [NAUKA] Porównuje podany login i hasło z wartościami demonstracyjnymi; nie tworzy systemu indywidualnych kont.
# Wejście: user, password.
# Ważne wywołania w tym bloku: hmac.compare_digest, user.encode, password.encode.
def valid_login(user, password):
# Porównuje podany login i hasło z wartościami demonstracyjnymi; nie tworzy systemu indywidualnych kont.
    return hmac.compare_digest(user.encode(), b'psip') and hmac.compare_digest(password.encode(), b'psip')
    # Kończy funkcję i zwraca hmac.compare_digest(user.encode(), b'psip') and hmac.compare_digest(password.encode(), b'psip').

# [NAUKA] Funkcja iop_color grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: value.
def iop_color(value):
# Definiuje funkcję iop_color. Ciało wykona się przy wywołaniu.
    for limit, color in IOP_COLORS:
    # Pobiera kolejno elementy z IOP_COLORS i podstawia pod (limit, color).
        if value <= limit:
        # Wykonuje blok, gdy value <= limit.
            return color
            # Kończy funkcję i zwraca color.
    return IOP_COLORS[-1][1]
    # Kończy funkcję i zwraca IOP_COLORS[-1][1]. Pobiera element lub fragment z IOP_COLORS[-1] według indeksu lub klucza.

# [NAUKA] Funkcja display_value grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: column, value, formatter.
# Ważne wywołania w tym bloku: formatter, column.startswith, float.
def display_value(column, value, formatter):
# Definiuje funkcję display_value. Ciało wykona się przy wywołaniu.
    if value is None:
    # Wykonuje blok, gdy value is None.
        return 'Brak danych'
        # Kończy funkcję i zwraca 'Brak danych'.
    if column.startswith('fraction_') or column == 'unknown_fraction':
    # Wykonuje blok, gdy column.startswith('fraction_') or column == 'unknown_fraction'.
        return formatter(100*float(value)) + ' %'
        # Kończy funkcję i zwraca formatter(100 * float(value)) + ' %'. Oblicza formatter(100 * float(value)) + ' %'.
    return formatter(value)
    # Kończy funkcję i zwraca formatter(value). Wywołuje formatter z podanymi argumentami.

class LoginView:
# Definiuje klasę LoginView.
    # [NAUKA] Inicjalizuje obiekt: zapisuje stan, tworzy potrzebne elementy i rejestruje obsługę zdarzeń.
    # Wejście: self, root, on_success. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: root.title, root.geometry, root.minsize, root.configure, tk.Frame.
    def __init__(self, root, on_success):
    # Inicjalizuje obiekt: zapisuje stan, tworzy potrzebne elementy i rejestruje obsługę zdarzeń.
        self.root, self.on_success = root, on_success
        # Tworzy krotkę dla (self.root, self.on_success).
        root.title('PSIP • Logowanie')
        # Wywołuje root.title z podanymi argumentami.
        root.geometry('560x620')
        # Wywołuje root.geometry z podanymi argumentami.
        root.minsize(500, 570)
        # Wywołuje root.minsize z podanymi argumentami.
        root.configure(bg='#0c1621')
        # Zmienia właściwości istniejącego elementu.
        self.frame = tk.Frame(root, bg='#0c1621', padx=55, pady=35)
        # Zapisuje wynik w self.frame. Grupuje elementy interfejsu w jednym kontenerze.
        self.frame.pack(fill='both', expand=True)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        # [NAUKA] Funkcja label grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: text, size, color.
        # Ważne wywołania w tym bloku: tk.Label.
        def label(text, size=11, color='#9eb2c4'):
        # Definiuje funkcję label. Ciało wykona się przy wywołaniu.
            tk.Label(self.frame, text=text, bg='#0c1621', fg=color,
            # Wywołuje tk.Label(self.frame, text=text, bg='#0c1621', fg=color, font=('Segoe UI', size), anchor='w', ju z podanymi argumentami.
                     font=('Segoe UI', size), anchor='w', justify='left').pack(fill='x', pady=6)
                     # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. font.
        label('PSIP  /  ATLAS TERENU', 24, '#2ed77e')
        # Wywołuje label z podanymi argumentami.
        label('Powiat miński • Mapa przejezdności IOP v2', 12)
        # Wywołuje label z podanymi argumentami.
        label('Zaloguj się do mapy', 18, '#eff7fa')
        # Wywołuje label z podanymi argumentami.
        self.user, self.password = tk.StringVar(), tk.StringVar()
        # Tworzy krotkę dla (self.user, self.password).
        label('Login')
        # Wywołuje label z podanymi argumentami.
        self.user_entry = tk.Entry(self.frame, textvariable=self.user, font=('Segoe UI', 13))
        # Zapisuje wynik w self.user_entry. Tworzy jednoliniowe pole do wpisywania tekstu.
        self.user_entry.pack(fill='x', ipady=7)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        label('Hasło')
        # Wywołuje label z podanymi argumentami.
        self.password_entry = tk.Entry(self.frame, textvariable=self.password, show='●', font=('Segoe UI', 13))
        # Zapisuje wynik w self.password_entry. Tworzy jednoliniowe pole do wpisywania tekstu.
        self.password_entry.pack(fill='x', ipady=7)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.reveal = tk.BooleanVar(value=False)
        # Zapisuje wynik w self.reveal. Przechowuje stan włączony lub wyłączony w Tk.
        tk.Checkbutton(self.frame, text='Pokaż hasło', variable=self.reveal,
        # Wywołuje tk.Checkbutton(self.frame, text='Pokaż hasło', variable=self.reveal, command=lambda: self.passw z podanymi argumentami.
            command=lambda: self.password_entry.configure(show='' if self.reveal.get() else '●'),
            # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. command.
            bg='#0c1621', fg='#eff7fa', selectcolor='#142231', activebackground='#0c1621').pack(anchor='w', pady=5)
            # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
        label('Sposób pracy')
        # Wywołuje label z podanymi argumentami.
        self.mode = tk.StringVar(value='Prosty')
        # Zapisuje wynik w self.mode. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk.
        ttk.Combobox(self.frame, textvariable=self.mode, values=['Prosty', 'Profesjonalny'],
        # Wywołuje ttk.Combobox(self.frame, textvariable=self.mode, values=['Prosty', 'Profesjonalny'], state='rea z podanymi argumentami.
                     state='readonly').pack(fill='x', ipady=5)
                     # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. state.
        self.error = tk.Label(self.frame, text='', fg='#ff9b90', bg='#0c1621', font=('Segoe UI', 10))
        # Zapisuje wynik w self.error. Tworzy etykietę z tekstem lub obrazem.
        self.error.pack(fill='x', pady=8)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        tk.Button(self.frame, text='ZALOGUJ I OTWÓRZ MAPĘ', command=self.submit,
        # Wywołuje tk.Button(self.frame, text='ZALOGUJ I OTWÓRZ MAPĘ', command=self.submit, bg='#2ed77e', fg='#062 z podanymi argumentami.
                  bg='#2ed77e', fg='#062016', relief='flat', cursor='hand2',
                  # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
                  font=('Segoe UI', 12, 'bold'), pady=12).pack(fill='x')
                  # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. font.
        self.user_entry.bind('<Return>', lambda e: self.password_entry.focus_set())
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self.password_entry.bind('<Return>', lambda e: self.submit())
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self.user_entry.focus_set()
        # Kieruje klawiaturę do tego pola.

    # [NAUKA] Funkcja submit grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.mode.get, self.password.set, self.frame.destroy, self.on_success, valid_login.
    def submit(self):
    # Definiuje funkcję submit. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not valid_login(self.user.get().strip(), self.password.get()):
        # Usuwa skrajne spacje z loginu, odczytuje hasło i wchodzi do bloku błędu, jeśli dane są niepoprawne.
            self.error.configure(text='Nieprawidłowy login lub hasło.')
            # Zmienia właściwości istniejącego elementu.
            self.password.set('')
            # Czyści wpisane hasło w formularzu.
            self.password_entry.focus_set()
            # Kieruje klawiaturę do tego pola.
            return
            # Kończy funkcję bez wartości wyniku (None).
        mode = self.mode.get()
        # Zapamiętuje wybrany tryb przed usunięciem formularza.
        self.password.set('')
        # Czyści wpisane hasło w formularzu.
        self.frame.destroy()
        # Usuwa formularz logowania, pozostawiając główne okno.
        self.on_success(mode)
        # Wywołuje funkcję przekazaną przy tworzeniu formularza i otwiera mapę w wybranym trybie.
