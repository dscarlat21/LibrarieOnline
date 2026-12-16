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
            article = Article(**record)
            article.full_clean()
            article.save()
            created += 1
        self.stdout.write(self.style.SUCCESS(f'{created} publicații adăugate; {len(records) - created} deja existente, păstrate.'))
