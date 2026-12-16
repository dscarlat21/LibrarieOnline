from django.test import TestCase
from django.urls import reverse

from .models import Book, Category


class AddToCartTests(TestCase):
    def setUp(self):
        category = Category.objects.create(name='Literatură', slug='literatura')
        self.book = Book.objects.create(title='Carte', slug='carte', author='Autor', category=category,
            description='Descriere', price='25.00', stock=2)
        self.url = reverse('cart_update', args=[self.book.pk])

    def test_return_to_current_page_preserves_search_and_quantity(self):
        for target in ['/', '/carti/?q=Autor&sort=price', self.book.get_absolute_url()]:
            with self.subTest(target=target):
                session = self.client.session
                session['cart'] = {}
                session.save()
                response = self.client.post(self.url, {'action': 'add', 'quantity': 2, 'next': target})
                self.assertRedirects(response, target)
                self.assertEqual(self.client.session['cart'], {str(self.book.pk): 2})

    def test_stock_error_returns_to_same_page_without_adding(self):
        response = self.client.post(self.url, {'action': 'add', 'quantity': 3, 'next': '/carti/'}, follow=True)
        self.assertEqual(response.redirect_chain, [('/carti/', 302)])
        self.assertContains(response, 'Cantitatea depășește stocul')
        self.assertEqual(self.client.session['cart'], {})

    def test_external_redirects_are_rejected(self):
        for target in ['https://example.com/', '//example.com/', 'javascript:alert(1)']:
            with self.subTest(target=target):
                response = self.client.post(self.url, {'action': 'add', 'next': target})
                self.assertRedirects(response, reverse('cart'))

    def test_home_catalog_and_detail_expose_enhanced_forms(self):
        for target in ['/', '/carti/?q=Autor', self.book.get_absolute_url()]:
            response = self.client.get(target)
            self.assertContains(response, 'data-add-to-cart')
            self.assertContains(response, 'name="next"')
            self.assertContains(response, 'add-cart.js')
