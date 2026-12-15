"""IOP v2: exclusive area coverage; env-test only. No v1 writes."""
# Tekst dokumentacji.
import csv, json, subprocess, sys, pathlib, hashlib
# Udostępnia csv, json, subprocess, sys, pathlib, hashlib.
import psycopg2
# Udostępnia psycopg2.

ROOT = pathlib.Path(__file__).resolve().parents[2]
# Zapisuje wynik w ROOT. Pobiera element lub fragment z pathlib.Path(__file__).resolve().parents według indeksu lub klucza.
OUT = pathlib.Path(sys.argv[1]).resolve()
# Zapisuje wynik w OUT. Wywołuje pathlib.Path(sys.argv[1]).resolve z podanymi argumentami.
OUT.mkdir(parents=True, exist_ok=True)
# Tworzy katalog.
CONTAINER = 'remote-db-env-test-postgis-1'
# Ustawia CONTAINER na podany tekst.
info = json.loads(subprocess.check_output(['docker','inspect',CONTAINER]))[0]
# Zapisuje wynik w info. Pobiera element lub fragment z json.loads(subprocess.check_output(['docker', 'inspect', CONTAINER])) według indeksu lub klucza.
assert info['Name'] == '/'+CONTAINER
# Kontroluje założenie info['Name'] == '/' + CONTAINER. Przy niespełnieniu zgłasza AssertionError.
assert any(m.get('Name') == 'remote-db-env-test-pgdata' for m in info['Mounts'])
# Kontroluje założenie any((m.get('Name') == 'remote-db-env-test-pgdata' for m in info['Mounts'])). Przy niespełnieniu zgłasza AssertionError.
assert any(p['HostPort']=='5444' for p in info['NetworkSettings']['Ports']['5432/tcp'])
# Kontroluje założenie any((p['HostPort'] == '5444' for p in info['NetworkSettings']['Ports']['5432/tcp'])). Przy niespełnieniu zgłasza AssertionError.
env = dict(e.split('=',1) for e in info['Config']['Env'])
# Zapisuje wynik w env. Wywołuje dict z podanymi argumentami.
conn = psycopg2.connect(host='localhost',port=5444,dbname=env['POSTGRES_DB'],user=env['POSTGRES_USER'],password=env['POSTGRES_PASSWORD'])
# Zapisuje wynik w conn. Nawiązuje połączenie według przekazanych ustawień.
cur = conn.cursor()
# Zapisuje wynik w cur. Tworzy kursor do wysyłania SQL i odbierania wyników.
cur.execute("SET statement_timeout='180s'; SET lock_timeout='5s'")
# Wysyła przygotowane polecenie SQL do PostgreSQL.
cur.execute("SELECT jpt_kod_je FROM public.powiat")
# Wysyła przygotowane polecenie SQL do PostgreSQL.
assert {r[0] for r in cur.fetchall()} == {'1412'}
# Kontroluje założenie {r[0] for r in cur.fetchall()} == {'1412'}. Przy niespełnieniu zgłasza AssertionError.
rows = json.loads((ROOT/'app/python/iop_weights.json').read_text(encoding='utf-8'))['rows']
# Zapisuje wynik w rows. Pobiera element lub fragment z json.loads((ROOT / 'app/python/iop_weights.json').read_text(encoding='utf-8')) według indeksu lub klucza.
assert len(rows)==64
# Kontroluje założenie len(rows) == 64. Przy niespełnieniu zgłasza AssertionError.
# Order is explicit spatial precedence. Every square metre contributes ONCE.
# Scenario coefficients, not probabilities or validated vehicle performance.
# [NAUKA] Kolejność ma znaczenie: wcześniejsza grupa zajmuje powierzchnię przed kolejną. To współczynniki scenariuszowe.
groups = [
# Tworzy listę dla groups.
 ('hard',-1.0,['ot_bubd_a','ot_ptwp_a','ot_buzt_a']),
 # Dalsza część wyrażenia lub tekstu w moduł.
 ('wet',-.9,['ot_oimk_a','ot_oisz_a']),
 # Dalsza część wyrażenia lub tekstu w moduł.
 ('urban',-.65,['ot_ptzb_a']),
 # Dalsza część wyrażenia lub tekstu w moduł.
 ('forest',-.8,['ot_ptlz_a']),
 # Dalsza część wyrażenia lub tekstu w moduł.
 ('excavation',-.75,['ot_ptwz_a']),
 # Dalsza część wyrażenia lub tekstu w moduł.
 ('waste',-.7,['ot_ptso_a']),
 # Dalsza część wyrażenia lub tekstu w moduł.
 ('shrub',-.55,['ot_ptrk_a']),
 # Dalsza część wyrażenia lub tekstu w moduł.
 ('orchard',-.45,['ot_ptut_a']),
 # Dalsza część wyrażenia lub tekstu w moduł.
 ('square',.45,['ot_ptpl_a']),
 # Dalsza część wyrażenia lub tekstu w moduł.
 ('grass',.25,['ot_pttr_a']),
 # Dalsza część wyrażenia lub tekstu w moduł.
 ('unused',.2,['ot_ptgn_a']),
 # Dalsza część wyrażenia lub tekstu w moduł.
 ('other_open',.15,['ot_ptnz_a'])]
 # Dalsza część wyrażenia lub tekstu w moduł.
# [NAUKA] Słownik pozwala szybko przypisać klasie BDOT rolę i współczynnik bez przeglądania całej listy grup.
active = {t:(name,val) for name,val,tables in groups for t in tables}
# Zapisuje wynik w active. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
barriers = ['ot_biub_l','ot_buhd_l','ot_buuo_l','ot_buzm_l','ot_sktr_l','ot_swkn_l','ot_swrm_l','ot_swrs_l']
# Tworzy listę dla barriers.

# [NAUKA] W skrypcie obliczeniowym wykonuje SELECT i zapisuje nagłówki oraz wyniki do CSV.
# Wejście: name, sql.
# Ważne wywołania w tym bloku: cur.execute, (OUT / name).open, csv.writer, w.writerow, w.writerows.
def export(name, sql):
# W skrypcie obliczeniowym wykonuje SELECT i zapisuje nagłówki oraz wyniki do CSV.
    cur.execute(sql)
    # Wysyła przygotowane polecenie SQL do PostgreSQL.
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
    # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
        w=csv.writer(f,delimiter=';'); w.writerow([d.name for d in cur.description]); w.writerows(cur.fetchall())
        # Zapisuje wynik w w. Wywołuje csv.writer z podanymi argumentami. Wywołuje w.writerow z podanymi argumentami. Wywołuje w.writerows z podanymi argumentami.

# [NAUKA] Wylicza liczbę wierszy i kontrolny skrót wartości v1, aby sprawdzić, czy obliczenia v2 ich nie zmieniły.
# Ważne wywołania w tym bloku: cur.execute, cur.fetchone.
#
# [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
# PO CO: Sprawdzenie, czy obliczanie v2 nie zmieniło wyników v1.
# JAK DZIAŁA: Dla każdej siatki pobiera liczbę rekordów i skrót z uporządkowanych wartości IOP.
# Zapisany wynik jest porównywany przed i po pracy.
# EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Równe wyniki oznaczają zgodność sprawdzanych pól. Nie jest to
# kopia bezpieczeństwa całej bazy.
def fingerprints():
# Definiuje funkcję fingerprints. Ciało wykona się przy wywołaniu.
    result={}
    # Tworzy słownik dla result.
    for r in (7,8,9):
    # Pobiera kolejno elementy z (7, 8, 9) i podstawia pod r.
        cur.execute(f"SELECT count(*),md5(string_agg(h3_id::text||':'||iop::text||':'||iop_raw::text,'|' ORDER BY h3_id)) FROM grid.iop_r{r}")
        # Wysyła przygotowane polecenie SQL do PostgreSQL.
        result[r]=cur.fetchone()
        # Zapisuje wynik w result[r]. Pobiera następny wiersz wyniku albo None.
    return result
    # Kończy funkcję i zwraca result.

# [NAUKA] Zapamiętujemy stan wyników v1, aby później wykryć niezamierzoną zmianę.
before=fingerprints()
# Zapisuje wynik w before. Wywołuje fingerprints z podanymi argumentami.
(OUT/'v1_before.json').write_text(json.dumps(before),encoding='utf-8')
# Zapisuje tekst do pliku.
audit=[]
# Tworzy listę dla audit.
for row in rows:
# Pobiera kolejno elementy z rows i podstawia pod row.
    t=row['layer']; reason=row['reason']; role='excluded'; coefficient=None
    # Zapisuje wynik w t. Pobiera element lub fragment z row według indeksu lub klucza. Zapisuje wynik w reason. Pobiera element lub fragment z row według indeksu lub klucza. Ustawia role na podany tekst. Ustawia coefficient na brak wartości (None).
    if t in active:
    # Wykonuje blok, gdy t in active.
        role,coefficient=active[t]
        # Zapisuje wynik w (role, coefficient). Pobiera element lub fragment z active według indeksu lub klucza.
        reason='Udzial rzeczywistej powierzchni po unii i odjeciu grup wyzszego priorytetu; wspolczynnik scenariuszowy.'
        # Ustawia reason na podany tekst.
        if role=='urban': reason+=' PTZB bez obrysow budynkow i innych przeszkod juz policzonych: bez podwojnego liczenia.'
        # Wykonuje blok, gdy role == 'urban'. Aktualizuje reason z użyciem poprzedniej wartości i ' PTZB bez obrysow budynkow i innych przeszkod juz policzonych: bez podwojnego liczenia.'.
    elif t=='ot_skdr_l': role='road_only'; reason='Osobno km drog/km2 i obecność drogi. Nie podnosi IOP pozadrogowego; gestosc nie dowodzi przejazdu.'
    # Wykonuje blok, gdy t == 'ot_skdr_l'. Ustawia role na podany tekst. Ustawia reason na podany tekst.
    elif t in barriers: role='barrier_flag'; reason='Flaga i gestosc potencjalnej bariery; bez arbitralnego bufora i kary. Brak szerokosci/wysokosci oraz topologii przejsc.'
    # Wykonuje blok, gdy t in barriers. Ustawia role na podany tekst. Ustawia reason na podany tekst.
    elif t.startswith('ot_ku'): reason='Kompleks funkcjonalny: nie oznacza jednolitej przeszkody; geometria zabudowy/pokrycia jest liczona osobno.'
    # Wykonuje blok, gdy t.startswith('ot_ku'). Ustawia reason na podany tekst.
    elif t.startswith('ot_oi'): reason+=' Nie przyjmujemy liczby obiektow jako powierzchni ani nieznanego podtypu jako bariery.'
    # Wykonuje blok, gdy t.startswith('ot_oi'). Aktualizuje reason z użyciem poprzedniej wartości i ' Nie przyjmujemy liczby obiektow jako powierzchni ani nieznanego podtypu jako bariery.'.
    elif t=='ot_suln_l': reason='Linia napowietrzna nie blokuje calego pasa terenu; brak obrysu slupow i przeswitu.'
    # Wykonuje blok, gdy t == 'ot_suln_l'. Ustawia reason na podany tekst.
    elif t=='ot_supr_l': reason='Przewod moze byc podziemny; bez polozenia i wymiarow nie tworzymy bariery.'
    # Wykonuje blok, gdy t == 'ot_supr_l'. Ustawia reason na podany tekst.
    cur.execute(f'SELECT count(*) FROM bdot.{t}'); count=cur.fetchone()[0]
    # Wysyła przygotowane polecenie SQL do PostgreSQL. Zapisuje wynik w count. Pobiera element lub fragment z cur.fetchone() według indeksu lub klucza.
    cur.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='bdot' AND table_name=%s AND column_name='rodzaj'",(t,))
    # Wysyła przygotowane polecenie SQL do PostgreSQL.
    types=''
    # Ustawia types na pusty tekst.
    if cur.fetchone():
    # Wykonuje blok, gdy cur.fetchone().
        cur.execute(f'SELECT rodzaj,count(*) FROM bdot.{t} GROUP BY 1 ORDER BY 2 DESC')
        # Wysyła przygotowane polecenie SQL do PostgreSQL.
        types=json.dumps(cur.fetchall(),ensure_ascii=False)
        # Zapisuje wynik w types. Zamienia dane na tekst JSON.
    audit.append([t,row['name_pl'],row['ivrf'],row['priority'],role,coefficient,count,reason,types])
    # Dopisuje element na końcu listy.
with (OUT/'IOP_V2_ANALIZA_64.csv').open('w',encoding='utf-8-sig',newline='') as f:
# Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
    w=csv.writer(f,delimiter=';'); w.writerow(['layer','name_v1','ivrf_v1','priority_v1','role_v2','coefficient_v2','objects','reason','observed_types']); w.writerows(audit)
    # Zapisuje wynik w w. Wywołuje csv.writer z podanymi argumentami. Wywołuje w.writerow z podanymi argumentami. Wywołuje w.writerows z podanymi argumentami.
print('Audyt 64 klas gotowy',flush=True)
# Wyświetla komunikat lub wynik.
# Transform source geometry once; temporary tables disappear on disconnect.
# [NAUKA] Iterujemy według ustalonego priorytetu grup; nazwa, współczynnik i lista tabel pochodzą z groups.
for name,val,tables in groups:
# Pobiera kolejno elementy z groups i podstawia pod (name, val, tables).
    query=' UNION ALL '.join(f'SELECT ST_Transform(ST_MakeValid(geom),2180) geom FROM bdot.{t}' for t in tables)
    # Zapisuje wynik w query. Łączy elementy lub czeka na wątek, zależnie od obiektu.
    cur.execute(f'CREATE TEMP TABLE src_{name} AS {query}; CREATE INDEX ON src_{name} USING gist(geom); ANALYZE src_{name}')
    # Wysyła przygotowane polecenie SQL do PostgreSQL.
sql_log=[]
# Tworzy listę dla sql_log.
# [NAUKA] Ten sam algorytm jest wykonywany oddzielnie dla trzech rozdzielczości H3.
for res,expected in [(7,302),(8,1885),(9,12460)]:
# Pobiera kolejno elementy z [(7, 302), (8, 1885), (9, 12460)] i podstawia pod (res, expected).
    print(f'Obliczam R{res}',flush=True)
    # Wyświetla komunikat lub wynik.
    cur.execute(f'SELECT count(*) FROM grid.agg_h3_r{res}'); assert cur.fetchone()[0]==expected
    # Wysyła przygotowane polecenie SQL do PostgreSQL. Kontroluje założenie cur.fetchone()[0] == expected. Przy niespełnieniu zgłasza AssertionError.
    cur.execute(f'''CREATE TEMP TABLE cells AS SELECT h3_id, ST_Transform(geom,2180) g,
        ST_Area(ST_Transform(geom,2180)) area_m2,
        ST_GeomFromText('POLYGON EMPTY',2180) used, 0.0::double precision score
        FROM grid.agg_h3_r{res}; CREATE INDEX ON cells USING gist(g)''')
    # Wiersz 1 bloku — Wysyła przygotowane polecenie SQL do PostgreSQL.
    # Wiersz 2 bloku — Oblicza pole powierzchni. Dla układu 2180 wynik jest w m².
    # Wiersz 3 bloku — Tworzy geometrię z zapisu tekstowego.
    # Wiersz 4 bloku — Wskazuje źródło danych zapytania.
    # [NAUKA] Iterujemy według ustalonego priorytetu grup; nazwa, współczynnik i lista tabel pochodzą z groups.
    for name,val,tables in groups:
    # Pobiera kolejno elementy z groups i podstawia pod (name, val, tables).
        cur.execute(f'ALTER TABLE cells ADD COLUMN fraction_{name} double precision NOT NULL DEFAULT 0')
        # Wysyła przygotowane polecenie SQL do PostgreSQL.
        cur.execute(f'''WITH clips AS (
          SELECT c.h3_id, ST_UnaryUnion(ST_Collect(ST_Intersection(c.g,b.geom))) geom
          FROM cells c JOIN src_{name} b ON c.g && b.geom AND ST_Intersects(c.g,b.geom)
          GROUP BY c.h3_id
        ), exclusive AS (
          SELECT c.h3_id,ST_Difference(p.geom,c.used) geom FROM cells c JOIN clips p USING(h3_id)
        ) UPDATE cells c SET fraction_{name}=ST_Area(e.geom)/NULLIF(c.area_m2,0),
          score=c.score+({val})*ST_Area(e.geom)/NULLIF(c.area_m2,0),
          used=ST_Union(c.used,e.geom) FROM exclusive e WHERE c.h3_id=e.h3_id''')
        # Wiersz 1 bloku — Wysyła przygotowane polecenie SQL do PostgreSQL.
        # Wiersz 2 bloku — Scala fragmenty w jedną geometrię, eliminując nakładanie powierzchni.
        # Wiersz 3 bloku — Sprawdza, czy geometrie mają wspólne punkty.
        # Wiersz 4 bloku — Grupuje wiersze przed obliczeniem wartości zbiorczych.
        # Wiersz 5 bloku — Domyka nawias wcześniejszego wyrażenia lub wywołania.
        # Wiersz 6 bloku — Odejmuje teren przypisany już wcześniejszym grupom, aby nie policzyć go ponownie.
        # Wiersz 7 bloku — Oblicza pole powierzchni. Dla układu 2180 wynik jest w m².
        # Wiersz 8 bloku — Oblicza pole powierzchni. Dla układu 2180 wynik jest w m².
        # Wiersz 9 bloku — Łączy nową powierzchnię z obszarem już zajętym.
    fractions=','.join('c.fraction_'+g[0] for g in groups)
    # Zapisuje wynik w fractions. Łączy elementy lub czeka na wątek, zależnie od obiektu.
    barrier_sum='+'.join('COALESCE(a.length_'+t+'_m,0)' for t in barriers)
    # Zapisuje wynik w barrier_sum. Łączy elementy lub czeka na wątek, zależnie od obiektu.
    query=f'''CREATE TABLE grid.iop_v2_r{res} AS SELECT a.*, c.area_m2,{fractions},
       GREATEST(0,1-ST_Area(c.used)/c.area_m2) AS unknown_fraction,
       c.score AS iop_offroad,c.score AS iop,
       a.length_ot_skdr_l_m/1000/(c.area_m2/1e6) AS road_km_km2,
       a.length_ot_skdr_l_m>0 AS has_road,
       ({barrier_sum})>0 AS barrier_present,
       ({barrier_sum})/1000/(c.area_m2/1e6) AS barrier_km_km2,
       'screening_v2_unvalidated'::text AS model_status
       FROM grid.agg_h3_r{res} a JOIN cells c USING(h3_id)'''
    # Wiersz 1 bloku — Zapisuje wynik w query. Wstawia aktualne wartości do tekstu w miejscach oznaczonych klamrami.
    # Wiersz 2 bloku — Oblicza pole powierzchni. Dla układu 2180 wynik jest w m².
    # Wiersz 3 bloku — Dalsza część wyrażenia lub tekstu w moduł.
    # Wiersz 4 bloku — Dalsza część wyrażenia lub tekstu w moduł.
    # Wiersz 5 bloku — Dalsza część wyrażenia lub tekstu w moduł.
    # Wiersz 6 bloku — Dalsza część wyrażenia lub tekstu w moduł.
    # Wiersz 7 bloku — Dalsza część wyrażenia lub tekstu w moduł.
    # Wiersz 8 bloku — Kolejna część danych lub definicji używanej w moduł.
    # Wiersz 9 bloku — Łączy pasujące rekordy z dwóch źródeł.
    # Intentionally fail rather than overwrite an existing v2 run.
    # [NAUKA] Wykonujemy zbudowany SQL tworzący tabelę v2; brak DROP chroni przed prostym nadpisaniem istniejącej tabeli.
    cur.execute(query); sql_log.append(query+';')
    # Wysyła przygotowane polecenie SQL do PostgreSQL. Dopisuje element na końcu listy.
    cur.execute(f'''ALTER TABLE grid.iop_v2_r{res} ADD PRIMARY KEY(h3_id);
      ALTER TABLE grid.iop_v2_r{res} ADD CHECK(iop BETWEEN -1.00000001 AND 1.00000001 AND area_m2>0);
      CREATE INDEX ON grid.iop_v2_r{res} USING gist(geom)''')
    # Wiersz 1 bloku — Wysyła przygotowane polecenie SQL do PostgreSQL.
    # Wiersz 2 bloku — Dalsza część wyrażenia lub tekstu w moduł.
    # Wiersz 3 bloku — Dalsza część wyrażenia lub tekstu w moduł.
    cur.execute(f'SELECT count(*),count(*) FILTER(WHERE iop IS NULL),min(iop),max(iop) FROM grid.iop_v2_r{res}')
    # Wysyła przygotowane polecenie SQL do PostgreSQL.
    result=cur.fetchone(); assert result[0]==expected and result[1]==0; print(result,flush=True)
    # Zapisuje wynik w result. Pobiera następny wiersz wyniku albo None. Kontroluje założenie result[0] == expected and result[1] == 0. Przy niespełnieniu zgłasza AssertionError. Wyświetla komunikat lub wynik.
    cur.execute('DROP TABLE cells')
    # Wysyła przygotowane polecenie SQL do PostgreSQL.
# [NAUKA] Sprawdzamy zachowanie v1; assert nie działa przy uruchomieniu Python z opcją -O.
assert fingerprints()==before
# Kontroluje założenie fingerprints() == before. Przy niespełnieniu zgłasza AssertionError.
queries=[]
# Tworzy listę dla queries.
for r in (7,8,9):
# Pobiera kolejno elementy z (7, 8, 9) i podstawia pod r.
    queries.append(f'''SELECT {r} resolution,count(*) cells,sum(n.area_m2)/1e6 area_km2,
      min(n.iop) min_v2,max(n.iop) max_v2,sum(n.iop*n.area_m2)/sum(n.area_m2) area_mean_v2,
      avg(o.iop) mean_v1,avg(n.iop) mean_v2,corr(o.iop,n.iop) correlation,
      count(*) FILTER(WHERE n.fraction_urban+n.fraction_hard>=.5) built_or_hard_cells,
      avg(n.iop) FILTER(WHERE n.fraction_urban>=.5) urban_v2,
      avg(o.iop) FILTER(WHERE n.fraction_urban>=.5) urban_v1,
      count(*) FILTER(WHERE n.barrier_present) barrier_cells,
      sum(n.unknown_fraction*n.area_m2)/sum(n.area_m2) unknown_area_fraction
      FROM grid.iop_v2_r{r} n JOIN grid.iop_r{r} o USING(h3_id)''')
    # Wiersz 1 bloku — Dopisuje element na końcu listy.
    # Wiersz 2 bloku — Dalsza część wyrażenia lub tekstu w moduł.
    # Wiersz 3 bloku — Dalsza część wyrażenia lub tekstu w moduł.
    # Wiersz 4 bloku — Ogranicza zbiór wierszy do spełniających warunek.
    # Wiersz 5 bloku — Ogranicza zbiór wierszy do spełniających warunek.
    # Wiersz 6 bloku — Ogranicza zbiór wierszy do spełniających warunek.
    # Wiersz 7 bloku — Ogranicza zbiór wierszy do spełniających warunek.
    # Wiersz 8 bloku — Dalsza część wyrażenia lub tekstu w moduł.
    # Wiersz 9 bloku — Łączy pasujące rekordy z dwóch źródeł.
comparison=' UNION ALL '.join(queries)
# Zapisuje wynik w comparison. Łączy elementy lub czeka na wątek, zależnie od obiektu.
export('POROWNANIE_R7_R8_R9.csv',comparison)
# Wywołuje export z podanymi argumentami.
coverage=[]
# Tworzy listę dla coverage.
for r in (7,8,9):
# Pobiera kolejno elementy z (7, 8, 9) i podstawia pod r.
    coverage.append(f'''SELECT {r} resolution,ST_Area(ST_SymDifference(g.geom,p.geom)) missing_or_extra_m2
      FROM (SELECT ST_UnaryUnion(ST_Collect(ST_Transform(geom,2180))) geom FROM grid.iop_v2_r{r}) g
      CROSS JOIN (SELECT ST_UnaryUnion(ST_Collect(ST_Transform(geom,2180))) geom FROM public.powiat) p''')
    # Wiersz 1 bloku — Dopisuje element na końcu listy.
    # Wiersz 2 bloku — Scala fragmenty w jedną geometrię, eliminując nakładanie powierzchni.
    # Wiersz 3 bloku — Scala fragmenty w jedną geometrię, eliminując nakładanie powierzchni.
export('KONTROLA_ZASIEGU.csv',' UNION ALL '.join(coverage))
# Wywołuje export z podanymi argumentami.
cur.execute(' UNION ALL '.join(coverage)); assert all(v<1 for r,v in cur.fetchall())
# Wysyła przygotowane polecenie SQL do PostgreSQL. Kontroluje założenie all((v < 1 for r, v in cur.fetchall())). Przy niespełnieniu zgłasza AssertionError.
(OUT/'KONTROLA_SQL.sql').write_text(comparison+';\n'+' UNION ALL '.join(coverage)+';',encoding='utf-8')
# Zapisuje tekst do pliku.
# [NAUKA] Zatwierdzenie dotychczasowych zmian transakcji w bazie.
conn.commit()
# Zatwierdza zmiany w bieżącej transakcji.
(OUT/'v1_after.json').write_text(json.dumps(fingerprints()),encoding='utf-8')
# Zapisuje tekst do pliku.
# [NAUKA] Zwolnienie połączenia z bazą. Niezatwierdzona transakcja nie zostaje utrwalona.
conn.close()
# Zamyka używany zasób.
print('COMMIT OK: tylko grid.iop_v2_r7/r8/r9; v1 bez zmian.',flush=True)
# Wyświetla komunikat lub wynik.
