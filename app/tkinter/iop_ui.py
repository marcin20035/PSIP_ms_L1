"""Shared IOP display rules and local application login (not a database role)."""
import hmac
import tkinter as tk
from tkinter import ttk

IOP_COLORS = [(-.6, (165, 0, 38)), (-.3, (215, 48, 39)),
              (-.05, (244, 165, 130)), (.05, (255, 255, 255)),
              (.3, (166, 217, 106)), (.6, (26, 152, 80)), (1, (0, 104, 55))]
LABELS = {
    'iop_offroad': 'Przejezdność pozadrogowa — IOP v2',
    'road_km_km2': 'Gęstość dróg (km/km²)',
    'barrier_km_km2': 'Gęstość potencjalnych barier (km/km²)',
    'fraction_hard': 'Udział budynków, wód i zbiorników',
    'fraction_urban': 'Udział pozostałej zabudowy',
    'unknown_fraction': 'Udział nierozpoznanego pokrycia',
    'fraction_wet': 'Udział mokradeł i szuwarów',
    'fraction_forest': 'Udział lasów', 'fraction_grass': 'Udział traw i upraw',
    'fraction_excavation': 'Udział wyrobisk', 'fraction_waste': 'Udział składowisk',
    'fraction_shrub': 'Udział krzewów', 'fraction_orchard': 'Udział upraw trwałych',
    'fraction_square': 'Udział placów', 'fraction_unused': 'Udział gruntów nieużytkowanych',
    'fraction_other_open': 'Udział innych terenów otwartych',
}
SIMPLE_METRICS = ['iop_offroad', 'road_km_km2', 'barrier_km_km2',
                  'fraction_hard', 'fraction_urban', 'unknown_fraction']

# [NAUKA] Porównuje podany login i hasło z wartościami demonstracyjnymi; nie tworzy systemu indywidualnych kont.
# Wejście: user, password.
# Ważne wywołania w tym bloku: hmac.compare_digest, user.encode, password.encode.
def valid_login(user, password):
    return hmac.compare_digest(user.encode(), b'psip') and hmac.compare_digest(password.encode(), b'psip')

# [NAUKA] Funkcja iop_color grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: value.
def iop_color(value):
    for limit, color in IOP_COLORS:
        if value <= limit:
            return color
    return IOP_COLORS[-1][1]

# [NAUKA] Funkcja display_value grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: column, value, formatter.
# Ważne wywołania w tym bloku: formatter, column.startswith, float.
def display_value(column, value, formatter):
    if value is None:
        return 'Brak danych'
    if column.startswith('fraction_') or column == 'unknown_fraction':
        return formatter(100*float(value)) + ' %'
    return formatter(value)

class LoginView:
    # [NAUKA] Inicjalizuje obiekt: zapisuje stan, tworzy potrzebne elementy i rejestruje obsługę zdarzeń.
    # Wejście: self, root, on_success. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: root.title, root.geometry, root.minsize, root.configure, tk.Frame.
    def __init__(self, root, on_success):
        self.root, self.on_success = root, on_success
        root.title('PSIP • Logowanie')
        root.geometry('560x620')
        root.minsize(500, 570)
        root.configure(bg='#0c1621')
        self.frame = tk.Frame(root, bg='#0c1621', padx=55, pady=35)
        self.frame.pack(fill='both', expand=True)
        # [NAUKA] Funkcja label grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: text, size, color.
        # Ważne wywołania w tym bloku: tk.Label.
        def label(text, size=11, color='#9eb2c4'):
            tk.Label(self.frame, text=text, bg='#0c1621', fg=color,
                     font=('Segoe UI', size), anchor='w', justify='left').pack(fill='x', pady=6)
        label('PSIP  /  ATLAS TERENU', 24, '#2ed77e')
        label('Powiat miński • Mapa przejezdności IOP v2', 12)
        label('Zaloguj się do mapy', 18, '#eff7fa')
        self.user, self.password = tk.StringVar(), tk.StringVar()
        label('Login')
        self.user_entry = tk.Entry(self.frame, textvariable=self.user, font=('Segoe UI', 13))
        self.user_entry.pack(fill='x', ipady=7)
        label('Hasło')
        self.password_entry = tk.Entry(self.frame, textvariable=self.password, show='●', font=('Segoe UI', 13))
        self.password_entry.pack(fill='x', ipady=7)
        self.reveal = tk.BooleanVar(value=False)
        tk.Checkbutton(self.frame, text='Pokaż hasło', variable=self.reveal,
            command=lambda: self.password_entry.configure(show='' if self.reveal.get() else '●'),
            bg='#0c1621', fg='#eff7fa', selectcolor='#142231', activebackground='#0c1621').pack(anchor='w', pady=5)
        label('Sposób pracy')
        self.mode = tk.StringVar(value='Prosty')
        ttk.Combobox(self.frame, textvariable=self.mode, values=['Prosty', 'Profesjonalny'],
                     state='readonly').pack(fill='x', ipady=5)
        self.error = tk.Label(self.frame, text='', fg='#ff9b90', bg='#0c1621', font=('Segoe UI', 10))
        self.error.pack(fill='x', pady=8)
        tk.Button(self.frame, text='ZALOGUJ I OTWÓRZ MAPĘ', command=self.submit,
                  bg='#2ed77e', fg='#062016', relief='flat', cursor='hand2',
                  font=('Segoe UI', 12, 'bold'), pady=12).pack(fill='x')
        self.user_entry.bind('<Return>', lambda e: self.password_entry.focus_set())
        self.password_entry.bind('<Return>', lambda e: self.submit())
        self.user_entry.focus_set()

    # [NAUKA] Funkcja submit grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.mode.get, self.password.set, self.frame.destroy, self.on_success, valid_login.
    def submit(self):
        if not valid_login(self.user.get().strip(), self.password.get()):
            self.error.configure(text='Nieprawidłowy login lub hasło.')
            self.password.set('')
            self.password_entry.focus_set()
            return
        mode = self.mode.get()
        self.password.set('')
        self.frame.destroy()
        self.on_success(mode)
