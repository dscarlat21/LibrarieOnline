import json
from datetime import date
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from store.models import Article


class Command(BaseCommand):
    help = 'Importă publicațiile verificate ale Ancăi Monica Stanciu; păstrează înregistrările existente.'

    @transaction.atomic
    def handle(self, *args, **options):
        path = Path(__file__).resolve().parents[2] / 'data' / 'stanciu_articles.json'
        records = json.loads(path.read_text(encoding='utf-8'))
        created = 0
        for record in records:
            if Article.objects.filter(slug=record['slug']).exists():
                continue
            record['publication_date'] = date.fromisoformat(record['publication_date'])
            # Un DOI identifică lucrarea; pentru cele fără DOI cerem și titlul,
            # autorii, anul și sursa exactă (unele surse conțin mai multe lucrări).
            matches = Article.objects.filter(source_url=record['source_url'],
                                             title__iexact=record['title'],
                                             authors__iexact=record['authors'],
                                             publication_date__year=record['publication_date'].year)
            if record.get('doi'):
                matches = matches | Article.objects.filter(doi__iexact=record['doi'])
            if matches.exists():
                self.stdout.write(self.style.WARNING(f"Posibil duplicat cu alt URL: {record['slug']}; înregistrarea existentă a fost păstrată."))
                continue
            article = Article(**record)
            article.full_clean()
            article.save()
            created += 1
        self.stdout.write(self.style.SUCCESS(f'{created} publicații adăugate; {len(records) - created} deja existente, păstrate.'))
