from decimal import Decimal
from django.core.management.base import BaseCommand
from store.models import Article, Book, Category

class Command(BaseCommand):
    help = 'Adaugă conținut demonstrativ fără să modifice înregistrările existente.'
    def handle(self, *args, **options):
        fiction, _ = Category.objects.get_or_create(slug='literatura', defaults={'name': 'Literatură'})
        ideas, _ = Category.objects.get_or_create(slug='idei-si-eseuri', defaults={'name': 'Idei și eseuri'})
        for title, slug, author, price, category, description in [
            ('Micul prinț', 'micul-print', 'Antoine de Saint-Exupéry', '39.90', fiction, 'O întâlnire între lumi și o poveste despre prietenie, responsabilitate și lucrurile pe care le vedem cu inima.'),
            ('O cameră doar a ei', 'o-camera-doar-a-ei', 'Virginia Woolf', '45.00', ideas, 'Un eseu despre libertatea de a crea, independență și spațiul de care avem nevoie pentru propriile idei.'),
            ('Pădurea spânzuraților', 'padurea-spanzuratilor', 'Liviu Rebreanu', '49.00', fiction, 'Un roman al conștiinței și al alegerilor dificile, într-o lume sfâșiată de război.'),
            ('Pride and Prejudice', 'pride-and-prejudice', 'Jane Austen', '42.50', fiction, 'Ediție în limba engleză. O poveste despre primele impresii, familie și curajul de a ne schimba părerea.'),
        ]:
            Book.objects.get_or_create(slug=slug, defaults={'title': title, 'author': author, 'price': Decimal(price), 'category': category, 'description': description, 'stock': 12})
        for title, slug, excerpt, body in [
            ('Cum să faci loc lecturii în fiecare zi', 'loc-pentru-lectura', 'Câteva pagini, un colț liniștit și un obicei care începe cu pași mici.', 'Nu trebuie să aștepți o după-amiază liberă ca să deschizi o carte. Începe cu zece minute într-un moment al zilei care îți aparține.\n\nȚine cartea aproape. Pe noptieră, în geantă sau lângă fotoliul preferat. Un obiect la îndemână poate deveni o invitație.\n\nAlege curiozitatea în locul obligației. Lectura este o întâlnire, iar cartea potrivită îți va da motive să revii.'),
            ('De ce revenim la cărțile preferate', 'carti-preferate', 'Aceeași poveste ne poate spune altceva de fiecare dată când o redeschidem.', 'La prima lectură urmărim întâmplările. La a doua, descoperim detalii pe care graba le-a ascuns.\n\nÎntre două lecturi ne schimbăm și noi. O replică, o alegere sau o tăcere capătă altă greutate.\n\nRecitirea nu este un pas înapoi. Este o nouă conversație cu o poveste cunoscută.'),
            ('Un raft pentru curiozitățile tale', 'raft-pentru-curiozitati', 'Cum alegi următoarea carte când vrei să descoperi ceva nou.', 'Pornește de la o întrebare, nu de la o listă. Ce ai vrea să înțelegi mai bine?\n\nÎncearcă un autor pe care nu l-ai citit sau un gen pe care îl ocolești de obicei. Citește câteva pagini înainte să alegi.\n\nLasă loc surprizelor. Uneori, cartea de care ai nevoie este cea pe care nu o căutai.'),
        ]:
            Article.objects.get_or_create(slug=slug, defaults={'title': title, 'excerpt': excerpt, 'body': body, 'published': True})
        self.stdout.write(self.style.SUCCESS('Conținut demo adăugat. Prețurile și stocurile sunt fictive.'))
