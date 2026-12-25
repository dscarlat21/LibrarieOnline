# Între pagini — librărie online

Aplicație Django 5.2 LTS și PostgreSQL pentru vânzarea de cărți cu livrare prin curier și publicarea de articole editoriale sau academice. Interfață în română, responsive, administrare Django la `/admin/`.

## Versiunea curentă

Fluxul local acoperă catalogul și căutarea, coșul cu actualizare automată, adresa de livrare, alegerea plății, confirmarea comenzii și gestionarea din administrare. Livrarea și confirmarea au aceeași prezentare a pașilor și a costurilor ca pagina coșului. Sunt incluse pagini de eroare pentru modul de producție și navigare cu tastatura către conținutul principal.

Secțiunea pentru descărcarea cărților este amânată și nu face parte din această versiune. Încasările, expedierile și emailurile reale necesită în continuare configurarea serviciilor înainte de lansare.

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

### Configurarea portabilă de pe acest calculator

PostgreSQL portabil poate fi păstrat în `.local/pgsql`, cu datele în `.local/pgdata`. Directorul `.local/` este exclus din Git. Scriptul `scripts/setup_local.py` inițializează instanța numai dacă nu există deja, generează parole aleatoare, ascultă exclusiv pe `127.0.0.1`, creează baza, migrațiile, datele demo și un cont `admin`. Parola acestui cont este generată local în `.local-credentials.txt`, exclus din Git; contul existent nu este resetat la repornire. Utilizatorul PostgreSQL al aplicației are dreptul `CREATEDB` pentru testele locale, dar nu este superuser.

După configurarea portabilă inițială, pornește din PowerShell:

```powershell
.\Start-Local.ps1
```

Scriptul folosește interpretul Python salvat local, repornește PostgreSQL dacă este necesar și pornește Django. Oprește Django cu `Ctrl+C`. PostgreSQL poate fi oprit separat cu:

```powershell
& .\.local\pgsql\bin\pg_ctl.exe stop -D .\.local\pgdata -m fast -w
```

Nu șterge `.local/pgdata`: acesta conține cărțile, articolele și comenzile locale. Configurarea portabilă și parolele nu sunt distribuite prin Git; pe alt calculator urmează instalarea standard de mai sus.

## Plăți și comenzi

- Adăugarea unei cărți din pagina principală, catalog sau pagina cărții păstrează pagina și filtrele curente, afișează o confirmare cu «Vezi coșul» și actualizează contorul din antet fără reîncărcare. Trimiterile duble sunt blocate cât timp se salvează adăugarea. La întreruperea conexiunii nu se reîncearcă automat o adăugare incertă. Fără JavaScript, formularul revine la aceeași pagină după salvare; destinațiile externe sunt respinse.
- Cantitățile din coș se salvează automat după o scurtă pauză de tastare, cu recalcularea totalului și actualizarea numărului de cărți din antet, fără reîncărcarea paginii. Modificările sunt trimise pe rând; continuarea comenzii așteaptă salvarea lor. La erori se oferă reîncercare, iar fără JavaScript rămâne disponibil butonul de actualizare manuală.
- Coșul include coperți, controale de cantitate «− / +» limitate de stoc, rezumat separat al costurilor și «Anulează eliminarea» pentru ultimul titlu eliminat, inclusiv dintr-un coș gol. Restabilirea cantității este verificată din nou pe server, în funcție de disponibilitate. Rezumatul rămâne vizibil lateral pe desktop și se așază sub cărți pe telefon.
- Rambursul la curier creează o comandă neachitată. După livrare și confirmarea încasării de la curier, acțiunea «Confirmă rambursul încasat pentru comenzile livrate» înregistrează plata din administrare. Starea expedierii este separată de starea plății.
- Plata online este **un simulator local**, fără procesator extern, carduri sau bani reali. După comandă poți simula reușita ori refuzul. O plată simulată este marcată separat de o încasare reală.
- Simulatorul este dezactivat automat când `DJANGO_DEBUG=false`. Poate fi oprit și cu `PAYMENT_SIMULATOR_ENABLED=false`.
- Comenzile solicită adresa completă de livrare în România: județ, localitate, adresă și cod poștal. Transportul are un tarif fix de test de **19,90 lei**, configurabil prin `SHIPPING_FEE_RON` în `.env`. Este afișat separat în coș și checkout și se salvează în comandă, astfel încât modificarea tarifului nu schimbă comenzile existente.
- Stările comenzilor sunt «Nouă», «Pregătită pentru expediere», «Expediată» și «Livrată». Curierul și AWB-ul se completează manual în administrare și apar în pagina clientului. Nu există încă integrare cu API-ul unui curier sau generare automată de AWB; versiunea locală nu trimite colete reale.
- Migrarea păstrează comenzile mai vechi fără să le inventeze o adresă sau o încasare. Metodele istorice indisponibile sunt marcate generic pentru actualizare și nu pot fi alese la checkout.
- Stocul este rezervat prin scădere la plasarea comenzii, inclusiv pentru plățile simulate refuzate. Clientul poate reîncerca simularea. Nu există încă anulare/restocare automată sau expirarea rezervării; acestea trebuie adăugate înainte de lansare.
- Prețul final se calculează pe server. Tranzacțiile și blocarea rândurilor PostgreSQL protejează stocurile; un token unic previne crearea dublă a aceleiași comenzi.
- Detaliile comenzilor sunt accesibile clientului numai în sesiunea browserului care le-a creat. Nu există conturi de client sau emailuri automate în această etapă.

## Articole editoriale și academice

- Secțiunea `/articole/` prezintă articole publicate, cu căutare după titlu, autori, rezumat, cuvinte-cheie, domeniu și DOI, filtrare după tip și domeniu, plus paginare.
- În administrare sunt disponibile: autori, afiliere, domeniu, introducere, rezumat, cuvinte-cheie, conținut, bibliografie, publicație originală, volum/număr/pagini, DOI și link către sursa originală.
- Articolele academice necesită autori și rezumat la salvarea din administrare. DOI-ul este opțional și trebuie introdus fără prefixul `https://doi.org/`; introducerea unui DOI nu confirmă înregistrarea sau validitatea lui științifică.
- Publicarea necesită bifarea «publicat» și o dată de publicare care nu este în viitor. Ciornele și materialele programate nu apar pe site și nu sunt accesibile prin URL direct.
- Pagina articolului afișează metadatele, rezumatul, bibliografia și o referință bibliografică simplă, care poate fi copiată. Textele sunt afișate ca text cu paragrafe; HTML-ul introdus nu se execută.
- Exemplul academic demonstrativ este marcat explicit ca exemplu de structură, fără rezultate de cercetare sau referințe inventate. Pentru materiale reale, adaugă propriul conținut și sursele corespunzătoare din administrare.

## Verificări

Publicațiile verificate ale Ancăi Monica Stanciu se importă separat, fără acces la internet și fără suprascrierea articolelor existente. La un DOI identic sau la o combinație identică de sursă, titlu, autori și an, importul semnalează un posibil duplicat cu alt slug și îl lasă neatins:

```powershell
python manage.py migrate
python manage.py import_stanciu_articles
```

Sunt nouă publicații, în limbile originale. Opt sunt fișe cu prezentări editoriale și linkuri către originale; articolul „L’apport de la Technologie dans la Traduction Juridique” include textul francez republicat sub CC BY 4.0, cu atribuire. Proveniența și adaptările de formatare sunt documentate în `store/data/README.md`. Administrarea permite alegerea limbii, afișarea numai a anului când ziua publicării nu este cunoscută, marcarea fișelor de publicație și menționarea licenței de republicare.

Cu PostgreSQL pornit (utilizatorul trebuie să poată crea baza temporară de teste):

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

Workflow-ul `.github/workflows/tests.yml` rulează aceleași verificări pe PostgreSQL 17 la push și pull request, inclusiv testul concurent pentru ultimul exemplar din stoc.

Verificarea JavaScript a coșului este păstrată în `scripts/check_cart.cjs` și rulează tot în GitHub Actions. Pentru verificare locală, cu serverul Django și datele demo deja pornite, se pot folosi opțional Node.js 22+ și:

```powershell
npm ci --ignore-scripts
npm run test:cart
```

Verificarea utilizează o sesiune proprie și nu plasează comenzi. Acoperă controalele de cantitate, limitele de stoc, actualizările rapide, anularea eliminării, reîncercarea după întreruperea conexiunii și așteptarea salvării înainte de checkout. Este un test DOM conectat prin HTTP la aplicație; nu verifică aspectul vizual într-un browser. Node.js nu este necesar pentru utilizarea magazinului.

Pentru verificări rapide fără PostgreSQL, există un mod SQLite explicit, care **nu verifică blocările concurente PostgreSQL**:

```powershell
$env:USE_SQLITE_FOR_TESTS = '1'
python manage.py test
Remove-Item Env:USE_SQLITE_FOR_TESTS
```

## Aspect și coperți

Interfața folosește o paletă bleumarin, alb și burgundy, cu tipografie serif pentru titluri și articole. Fonturile sunt locale; nu sunt încărcate servicii externe de fonturi. Stilurile generale sunt în `static/style.css`, iar cele pentru publicații în `static/publications.css`.

Coperțile SVG din `static/covers/` sunt ilustrații demonstrative originale pentru cele patru cărți de exemplu, nu coperți comerciale ale unor ediții reale. Cărțile noi primesc o prezentare tipografică implicită. Înainte de vânzarea unor ediții reale, trebuie adăugate imaginile corespunzătoare acelor ediții.

## Git

Remote: `https://github.com/dscarlat21/LibrarieOnline.git`, ramură `main`. `.gitignore` exclude `.env`, mediile Python, bazele locale și fișierele generate. Migrațiile și `.env.example` se păstrează în Git.

## Înainte de lansare

Aceasta este o versiune locală, nu un magazin pregătit pentru încasări reale. Următoarele etape sunt integrarea unui procesator în sandbox cu webhook semnat și idempotent, anularea și expirarea rezervărilor, emailuri tranzacționale, datele reale ale librăriei, facturarea, politicile comerciale, backupurile și configurarea serverului HTTPS cu `DEBUG=false`. Simulatorul local nu reprezintă o integrare cu un procesator de plăți.
