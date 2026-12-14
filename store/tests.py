import uuid
from decimal import Decimal
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from .models import Article, Book, Category, Order

class StoreTests(TestCase):
    def setUp(self):
        category = Category.objects.create(name='Literatură', slug='literatura')
        self.book = Book.objects.create(title='Carte de test', slug='carte-test', author='Autor', category=category, description='Descriere', price=Decimal('25.50'), stock=3)

    def add(self, quantity=1):
        return self.client.post(reverse('cart_update', args=[self.book.pk]), {'action': 'add', 'quantity': quantity})

    def checkout_data(self, method='pickup'):
        self.client.get(reverse('checkout'))
        return {'name': 'Cititor Test', 'email': 'test@example.com', 'phone': '0712345678', 'payment_method': method, 'checkout_token': self.client.session['checkout_token']}

    def test_public_pages_render(self):
        article = Article.objects.create(title='Jurnal', slug='jurnal', excerpt='Text', body='Text', published=True)
        for url in ['/', '/carti/', self.book.get_absolute_url(), '/articole/', article.get_absolute_url(), '/cos/', '/comanda/']:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_search_and_filter(self):
        self.assertContains(self.client.get('/carti/?q=Autor&category=literatura&sort=price'), self.book.title)
        self.assertNotContains(self.client.get('/carti/?q=inexistent'), self.book.title)

    def test_unpublished_article_is_private(self):
        Article.objects.create(title='Draft', slug='draft', excerpt='Text', body='Text')
        self.assertEqual(self.client.get('/articole/draft/').status_code, 404)

    def test_cart_enforces_stock(self):
        self.add(4)
        self.assertEqual(self.client.session.get('cart', {}), {})
        self.add(2)
        self.assertEqual(self.client.session['cart'][str(self.book.pk)], 2)
        self.client.post(reverse('cart_update', args=[self.book.pk]), {'quantity': 0})
        self.assertEqual(self.client.session['cart'], {})

    def test_pickup_order_and_price_from_database(self):
        self.add(2)
        response = self.client.post(reverse('checkout'), {**self.checkout_data(), 'total': '0.01'})
        order = Order.objects.get()
        self.assertRedirects(response, reverse('order', args=[order.pk]))
        self.assertEqual(order.total, Decimal('51.00'))
        self.assertEqual(order.payment_status, 'pending')
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 1)
        self.assertEqual(order.items.get().quantity, 2)

    def test_stock_change_rolls_back_order(self):
        self.add(2)
        data = self.checkout_data()
        Book.objects.filter(pk=self.book.pk).update(stock=1)
        response = self.client.post(reverse('checkout'), data)
        self.assertContains(response, 'Stoc insuficient')
        self.assertEqual(Order.objects.count(), 0)
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 1)

    def test_checkout_is_idempotent(self):
        self.add()
        data = self.checkout_data()
        self.client.post(reverse('checkout'), data)
        self.client.post(reverse('checkout'), data)
        self.assertEqual(Order.objects.count(), 1)
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 2)

    def test_customer_can_place_second_order(self):
        self.add()
        self.client.post(reverse('checkout'), self.checkout_data())
        self.add()
        self.client.post(reverse('checkout'), self.checkout_data())
        self.assertEqual(Order.objects.count(), 2)

    def test_order_is_bound_to_session(self):
        self.add()
        self.client.post(reverse('checkout'), self.checkout_data())
        order = Order.objects.get()
        stranger = Client()
        self.assertEqual(stranger.get(reverse('order', args=[order.pk])).status_code, 404)
        self.assertEqual(stranger.post(reverse('simulate_payment', args=[order.pk]), {'result': 'success'}).status_code, 404)

    @override_settings(PAYMENT_SIMULATOR_ENABLED=True)
    def test_test_payment_failure_success_and_replay(self):
        self.add()
        self.client.post(reverse('checkout'), self.checkout_data('test'))
        order = Order.objects.get()
        url = reverse('simulate_payment', args=[order.pk])
        self.client.post(url, {'result': 'failure'})
        order.refresh_from_db()
        self.assertEqual(order.payment_status, 'pending')
        self.client.post(url, {'result': 'success'})
        self.client.post(url, {'result': 'success'})
        order.refresh_from_db()
        self.assertEqual(order.payment_status, 'test_paid')
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 2)
        self.assertEqual(self.client.get(url).status_code, 405)

    @override_settings(PAYMENT_SIMULATOR_ENABLED=False)
    def test_disabled_simulator_rejects_checkout(self):
        self.add()
        response = self.client.post(reverse('checkout'), self.checkout_data('test'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Order.objects.count(), 0)

    def test_pickup_cannot_be_paid_by_simulator(self):
        self.add()
        self.client.post(reverse('checkout'), self.checkout_data())
        order = Order.objects.get()
        self.assertEqual(self.client.post(reverse('simulate_payment', args=[order.pk]), {'result': 'success'}).status_code, 404)

    def test_invalid_token_rejected(self):
        self.add()
        data = self.checkout_data()
        data['checkout_token'] = uuid.uuid4()
        self.client.post(reverse('checkout'), data)
        self.assertEqual(Order.objects.count(), 0)

    def test_csrf_required_for_cart(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post(reverse('cart_update', args=[self.book.pk]), {'quantity': 1}).status_code, 403)

    def test_inactive_book_can_be_removed(self):
        self.add()
        Book.objects.filter(pk=self.book.pk).update(active=False)
        self.assertContains(self.client.get(reverse('cart')), self.book.title)
        self.client.post(reverse('cart_update', args=[self.book.pk]), {'quantity': 0})
        self.assertEqual(self.client.session['cart'], {})


from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless
from django.db import connection, connections
from django.test import TransactionTestCase

@skipUnless(connection.vendor == 'postgresql', 'Necesită blocarea rândurilor PostgreSQL')
class ConcurrentStockTests(TransactionTestCase):
    def test_last_copy_is_sold_only_once(self):
        category = Category.objects.create(name='Literatură', slug='literatura')
        book = Book.objects.create(title='Ultimul exemplar', slug='ultimul', author='Autor', category=category, description='Test', price=Decimal('10.00'), stock=1)
        clients = [Client(), Client()]
        payloads = []
        for client in clients:
            client.post(reverse('cart_update', args=[book.pk]), {'action': 'add', 'quantity': 1})
            client.get(reverse('checkout'))
            payloads.append({'name': 'Client', 'email': 'test@example.com', 'phone': '0712345678', 'payment_method': 'pickup', 'checkout_token': client.session['checkout_token']})
        barrier = Barrier(2)
        def place(index):
            try:
                barrier.wait(timeout=10)
                return clients[index].post(reverse('checkout'), payloads[index]).status_code
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(place, range(2)))
        self.assertCountEqual(results, [200, 302])
        self.assertEqual(Order.objects.count(), 1)
        book.refresh_from_db()
        self.assertEqual(book.stock, 0)
