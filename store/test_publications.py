from datetime import timedelta
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone
from .models import Article


class PublicationTests(TestCase):
    def setUp(self):
        self.academic = Article.objects.create(
            title='Analiza lecturii digitale', slug='analiza-lecturii', kind=Article.Kind.ACADEMIC,
            authors='Ana Exemplu; Ion Test', affiliation='Instituție de test', subject='Educație',
            excerpt='Introducere pentru test.', abstract='Rezumat metodologic pentru test.',
            keywords='învățare, memorie', body='Conținutul articolului.',
            references='Referință demonstrativă.', publication_title='Publicație de test',
            citation_details='Vol. 2, nr. 1, pp. 10–20', doi='10.1234/example#section',
            source_url='https://example.com/publication', published=True)
        self.editorial = Article.objects.create(
            title='O perspectivă editorială', slug='perspectiva', authors='Echipa editorială',
            excerpt='Text editorial.', body='Conținut editorial.', subject='Cultură', published=True)

    def test_academic_metadata_and_sources_render(self):
        response = self.client.get(self.academic.get_absolute_url())
        for value in [self.academic.authors, self.academic.affiliation, self.academic.abstract,
                      self.academic.references, self.academic.publication_title, 'Bibliografie și referințe',
                      'Referință bibliografică', 'https://doi.org/10.1234/example%23section',
                      'https://example.com/publication']:
            self.assertContains(response, value)

    def test_search_filters_type_domain_author_and_keywords(self):
        response = self.client.get('/articole/', {'q': 'Ana Exemplu', 'kind': 'academic', 'subject': 'Educație'})
        self.assertContains(response, self.academic.title)
        self.assertNotContains(response, self.editorial.title)
        self.assertContains(self.client.get('/articole/', {'q': 'memorie'}), self.academic.title)
        self.assertNotContains(self.client.get('/articole/', {'kind': 'editorial'}), self.academic.title)

    def test_future_and_unpublished_articles_are_hidden_everywhere(self):
        for published, date in [(False, timezone.localdate()), (True, timezone.localdate() + timedelta(days=1))]:
            with self.subTest(published=published):
                self.academic.published = published
                self.academic.publication_date = date
                self.academic.save()
                self.assertNotContains(self.client.get('/'), self.academic.title)
                self.assertNotContains(self.client.get('/articole/'), self.academic.title)
                self.assertNotContains(self.client.get('/articole/'), '<option value="Educație">', html=True)
                self.assertEqual(self.client.get(self.academic.get_absolute_url()).status_code, 404)

    def test_academic_requires_authors_and_abstract_but_not_doi(self):
        self.academic.authors = ''
        self.academic.abstract = ''
        with self.assertRaises(ValidationError) as error:
            self.academic.full_clean()
        self.assertIn('authors', error.exception.message_dict)
        self.assertIn('abstract', error.exception.message_dict)
        self.academic.authors = 'Ana Exemplu'
        self.academic.abstract = 'Rezumat.'
        self.academic.doi = ''
        self.academic.full_clean()

    def test_invalid_doi_and_unsafe_source_url_are_rejected(self):
        self.academic.doi = 'https://doi.org/10.1234/example'
        self.academic.source_url = 'javascript:alert(1)'
        with self.assertRaises(ValidationError) as error:
            self.academic.full_clean()
        self.assertIn('doi', error.exception.message_dict)
        self.assertIn('source_url', error.exception.message_dict)

    def test_article_text_and_references_are_escaped(self):
        self.academic.body = '<script>alert(1)</script>'
        self.academic.references = '<img src=x onerror=alert(1)>'
        self.academic.save()
        response = self.client.get(self.academic.get_absolute_url())
        self.assertNotContains(response, '<script>')
        self.assertNotContains(response, '<img src=x')
        self.assertContains(response, '&lt;script&gt;')

    def test_pagination_preserves_active_filters(self):
        for number in range(10):
            Article.objects.create(title=f'Test academic {number}', slug=f'paper-{number}',
                                   kind=Article.Kind.ACADEMIC, authors='Ana Exemplu', abstract='Rezumat',
                                   subject='Educație', excerpt='Text', body='Text', published=True)
        response = self.client.get('/articole/', {'kind': 'academic', 'q': 'Ana', 'subject': 'Educație'})
        self.assertEqual(len(response.context['articles']), 9)
        self.assertContains(response, 'page=2')
        self.assertContains(response, 'kind=academic')
        self.assertContains(response, 'q=Ana')

    def test_no_physical_store_copy_in_public_navigation(self):
        for path in ['/', '/articole/', self.academic.get_absolute_url(), '/cos/']:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertNotContains(response, 'ridicare', status_code=200)
                self.assertNotContains(response, 'Ridică')
                self.assertNotContains(response, 'Jurnal')
