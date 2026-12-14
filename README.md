# Între pagini — librărie online

Aplicație Django 5.2 LTS și PostgreSQL pentru cărți, articole și comenzi cu ridicare din librărie. Interfață în română, responsive, administrare Django la `/admin/`.

## Pornire locală pe Windows

Necesită Python 3.12+ și PostgreSQL 14+ (sau Docker Desktop pentru baza de date).

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Completează parola locală în `.env`. Nu publica acest fișier. Setează o cheie Django aleatoare înainte de orice publicare.

Cu Docker Desktop:

```powershell
docker compose up -d db
```

Alternativ, creează în PostgreSQL baza `librarie` și utilizatorul `librarie`, folosind aceeași parolă ca în `.env`. Nu este necesar Node.js.

```powershell
python manage.py migrate
python manage.py seed_demo
python manage.py createsuperuser
python manage.py runserver
```

Deschide http://127.0.0.1:8000/ și http://127.0.0.1:8000/admin/. Nu există conturi sau parole de administrator predefinite. Datele demo sunt fictive; comanda `seed_demo` nu suprascrie modificările existente.

## Plăți și comenzi

- Plata la ridicare creează o comandă neachitată. Din administrare, acțiunea «Confirmă încasarea la ridicare» înregistrează plata. Starea pregătirii/ridicării este separată.
- Plata online este **un simulator local**, fără procesator extern, carduri sau bani reali. După comandă poți simula reușita ori refuzul. O plată simulată este marcată separat de o încasare reală.
- Simulatorul este dezactivat automat când `DJANGO_DEBUG=false`. Poate fi oprit și cu `PAYMENT_SIMULATOR_ENABLED=false`.
- Toate comenzile sunt pentru ridicare. Nu este implementată expedierea prin curier. Locația și programul trebuie stabilite înainte de lansare.
- Stocul este rezervat prin scădere la plasarea comenzii, inclusiv pentru plățile simulate refuzate. Clientul poate reîncerca simularea. Nu există încă anulare/restocare automată sau expirarea rezervării; acestea trebuie adăugate înainte de lansare.
- Prețul final se calculează pe server. Tranzacțiile și blocarea rândurilor PostgreSQL protejează stocurile; un token unic previne crearea dublă a aceleiași comenzi.
- Detaliile comenzilor sunt accesibile clientului numai în sesiunea browserului care le-a creat. Nu există conturi de client sau emailuri automate în această etapă.
- Textul articolelor este text simplu, cu paragrafe; HTML-ul introdus este afișat ca text, fără execuție.

## Verificări

Cu PostgreSQL pornit (utilizatorul trebuie să poată crea baza temporară de teste):

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

Workflow-ul `.github/workflows/tests.yml` rulează aceleași verificări pe PostgreSQL 17 la push și pull request, inclusiv testul concurent pentru ultimul exemplar din stoc.

Pentru verificări rapide fără PostgreSQL, există un mod SQLite explicit, care **nu verifică blocările concurente PostgreSQL**:

```powershell
$env:USE_SQLITE_FOR_TESTS = '1'
python manage.py test
Remove-Item Env:USE_SQLITE_FOR_TESTS
```

## Git

Remote: `https://github.com/dscarlat21/LibrarieOnline.git`, ramură `main`. `.gitignore` exclude `.env`, mediile Python, bazele locale și fișierele generate. Migrațiile și `.env.example` se păstrează în Git.

## Înainte de lansare

Aceasta este o versiune locală, nu un magazin pregătit pentru încasări reale. Următoarele etape sunt integrarea unui procesator în sandbox cu webhook semnat și idempotent, anularea și expirarea rezervărilor, emailuri tranzacționale, datele reale ale librăriei, facturarea, politicile comerciale, backupurile și configurarea serverului HTTPS cu `DEBUG=false`. Simulatorul local nu reprezintă o integrare cu un procesator de plăți.
