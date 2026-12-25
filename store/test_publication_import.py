from io import StringIO

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase

from .models import Article


class PublicationImportTests(TestCase):
    def setUp(self):
        call_command('import_stanciu_articles', stdout=StringIO())

    def test_import_preserves_existing_content_and_is_repeatable(self):
        self.assertEqual(Article.objects.count(), 9)
        article = Article.objects.first()
        article.excerpt = 'Prezentare editată manual'
        article.save()
        call_command('import_stanciu_articles', stdout=StringIO())
        article.refresh_from_db()
        self.assertEqual(Article.objects.count(), 9)
        self.assertEqual(article.excerpt, 'Prezentare editată manual')
        self.assertEqual(set(Article.objects.values_list('language', flat=True)), {'ro', 'fr', 'en'})

    def test_reimport_does_not_republish_renamed_drafts(self):
        with_doi = Article.objects.exclude(doi='').first()
        without_doi = Article.objects.filter(doi='').first()
        old_urls = [article.get_absolute_url() for article in (with_doi, without_doi)]
        for article in (with_doi, without_doi):
            article.slug = f'renamed-draft-{article.pk}'
            article.published = False
            article.save()
        out = StringIO()
        call_command('import_stanciu_articles', stdout=out)
        self.assertEqual(Article.objects.count(), 9)
        self.assertIn('Posibil duplicat', out.getvalue())
        for url in old_urls:
            self.assertEqual(self.client.get(url).status_code, 404)
        for article in (with_doi, without_doi):
            article.refresh_from_db()
            self.assertFalse(article.published)
            self.assertEqual(self.client.get(article.get_absolute_url()).status_code, 404)

    def test_search_matches_subject_and_doi(self):
        response = self.client.get('/articole/', {'q': 'traducere'})
        self.assertEqual(response.context['page_obj'].paginator.count, 8)
        item = Article.objects.exclude(doi='').first()
        response = self.client.get('/articole/', {'q': item.doi})
        self.assertEqual(list(response.context['page_obj']), [item])
        response = self.client.get('/articole/', {'q': item.doi_url})
        self.assertEqual(list(response.context['page_obj']), [item])

    def test_original_french_text_and_license_are_public(self):
        article = Article.objects.get(slug='stanciu-technologie-traduction-juridique')
        response = self.client.get(article.get_absolute_url())
        self.assertContains(response, 'lang="fr"')
        self.assertContains(response, article.license_url)
        self.assertContains(response, article.source_url)
        self.assertContains(response, 'Text original republicat')
        self.assertContains(response, '7. Conclusions')
        self.assertGreater(len(article.body.split()), 4500)
        self.assertIn('d’augmenter la productivité.', article.body)
        self.assertNotIn('@yahoo', article.body)
        self.assertNotContains(response, 'Prezentare editorială')

    def test_reference_has_original_link_and_honest_year(self):
        article = Article.objects.get(slug='stanciu-methodological-approach-translation')
        response = self.client.get(article.get_absolute_url())
        self.assertContains(response, 'Prezentare editorială')
        self.assertContains(response, 'citește publicația originală')
        self.assertContains(response, article.doi_url)
        self.assertContains(response, 'datetime="2023"')
        self.assertNotContains(response, '2023-01-01')
        self.assertContains(response, 'lang="en"')
        listing = self.client.get('/articole/?q=Anca+Monica+Stanciu')
        self.assertEqual(listing.context['page_obj'].paginator.count, 9)
        for article in Article.objects.public():
            self.assertContains(listing, article.title)
            self.assertEqual(self.client.get(article.get_absolute_url()).status_code, 200)

    def test_reference_and_license_require_complete_source_information(self):
        article = Article.objects.filter(is_reference=True).first()
        article.source_url = ''
        with self.assertRaises(ValidationError) as error:
            article.full_clean()
        self.assertIn('source_url', error.exception.message_dict)
        article.source_url = 'https://example.com/article'
        article.license_name = 'CC BY 4.0'
        with self.assertRaises(ValidationError) as error:
            article.full_clean()
        self.assertIn('license_url', error.exception.message_dict)
