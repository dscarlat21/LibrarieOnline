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

    def checkout_data(self, method='cod'):
        self.client.get(reverse('checkout'))
        return {'name': 'Cititor Test', 'email': 'test@example.com', 'phone': '0712345678', 'county': 'Cluj', 'city': 'Cluj-Napoca', 'address': 'Strada Exemplu 10, ap. 2', 'postal_code': '400001', 'payment_method': method, 'checkout_token': self.client.session['checkout_token']}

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

    def test_add_rejects_nonpositive_quantity(self):
        self.add(2)
        for quantity in (0, -1, -2):
            with self.subTest(quantity=quantity):
                self.add(quantity)
                self.assertEqual(self.client.session['cart'], {str(self.book.pk): 2})

    def test_cod_receipt_reflects_recorded_payment(self):
        self.add()
        self.client.post(reverse('checkout'), self.checkout_data())
        order = Order.objects.get()
        url = reverse('order', args=[order.pk])
        self.assertContains(self.client.get(url), 'Vei achita curierului')
        order.payment_status = Order.Status.PAID
        order.save(update_fields=['payment_status'])
        response = self.client.get(url)
        self.assertNotContains(response, 'Vei achita curierului')
        self.assertContains(response, 'Plata ramburs a fost înregistrată.')

    def test_demo_checkout_warns_before_contact_information(self):
        self.add()
        response = self.client.get(reverse('checkout'))
        html = response.content.decode()
        self.assertContains(response, 'Folosește date fictive.')
        self.assertLess(html.index('Folosește date fictive.'), html.index('id="id_name"'))

    @override_settings(PAYMENT_SIMULATOR_ENABLED=True)
    def test_paid_simulation_cannot_report_refusal_on_replay(self):
        self.add()
        self.client.post(reverse('checkout'), self.checkout_data('test'))
        order = Order.objects.get()
        url = reverse('simulate_payment', args=[order.pk])
        self.client.post(url, {'result': 'success'}, follow=True)
        response = self.client.post(url, {'result': 'failure'}, follow=True)
        self.assertNotContains(response, 'Plata de test a fost refuzată')
        self.assertContains(response, 'Plata de test a fost confirmată.')
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.Status.TEST_PAID)

    @override_settings(SHIPPING_FEE_RON=Decimal('19.90'))
    def test_cod_order_and_price_from_database(self):
        self.add(2)
        response = self.client.post(reverse('checkout'), {**self.checkout_data(), 'total': '0.01', 'shipping_cost': '0.00'})
        order = Order.objects.get()
        self.assertRedirects(response, reverse('order', args=[order.pk]))
        self.assertEqual(order.total, Decimal('70.90'))
        self.assertEqual(order.subtotal, Decimal('51.00'))
        self.assertEqual(order.shipping_cost, Decimal('19.90'))
        self.assertEqual(order.city, 'Cluj-Napoca')
        self.assertEqual(order.address, 'Strada Exemplu 10, ap. 2')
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

    def test_cod_cannot_be_paid_by_simulator(self):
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

    def test_deleted_book_does_not_block_remaining_order(self):
        self.add()
        other = Book.objects.create(title='Altă carte', slug='alta-carte', author='Autor',
                                   category=self.book.category, description='Text', price=Decimal('15.00'), stock=2)
        self.client.post(reverse('cart_update', args=[other.pk]), {'action': 'add', 'quantity': 1})
        self.book.delete()
        response = self.client.get(reverse('cart'))
        self.assertEqual(len(response.context['rows']), 1)
        self.assertEqual(self.client.session['cart'], {str(other.pk): 1})
        self.client.post(reverse('checkout'), self.checkout_data())
        self.assertEqual(Order.objects.get().items.get().book, other)

    def test_updating_book_deleted_since_page_load_recovers_cart(self):
        self.add()
        key = self.book.pk
        self.book.delete()
        response = self.client.post(reverse('cart_update', args=[key]), {'quantity': 2})
        self.assertRedirects(response, reverse('cart'))
        self.assertEqual(self.client.session['cart'], {})

    @override_settings(DEBUG=False, SECURE_SSL_REDIRECT=False, ALLOWED_HOSTS=['testserver'])
    def test_missing_page_has_a_useful_error_page(self):
        response = self.client.get('/pagina-inexistenta/')
        self.assertContains(response, 'Această pagină nu a fost găsită.', status_code=404)
        self.assertContains(response, 'Înapoi la cărți', status_code=404)

    def test_checkout_errors_preserve_entered_contact_and_address(self):
        self.add()
        data = {**self.checkout_data(), 'postal_code': 'invalid'}
        response = self.client.post(reverse('checkout'), data)
        self.assertContains(response, 'Mai verifică datele comenzii')
        self.assertContains(response, data['email'])
        self.assertContains(response, data['address'])
        self.assertFalse(Order.objects.exists())

    def test_delivery_address_is_required(self):
        self.add()
        data = self.checkout_data()
        for field in ['county', 'city', 'address', 'postal_code']:
            with self.subTest(field=field):
                response = self.client.post(reverse('checkout'), {**data, field: ''})
                self.assertIn(field, response.context['form'].errors)
                self.assertFalse(Order.objects.exists())

    def test_invalid_postal_code_is_rejected(self):
        self.add()
        response = self.client.post(reverse('checkout'), {**self.checkout_data(), 'postal_code': '40000x'})
        self.assertIn('postal_code', response.context['form'].errors)
        self.assertFalse(Order.objects.exists())

    def test_pickup_is_not_available_for_new_orders(self):
        self.add()
        response = self.client.post(reverse('checkout'), self.checkout_data('pickup'))
        self.assertIn('payment_method', response.context['form'].errors)
        self.assertFalse(Order.objects.exists())

    @override_settings(SHIPPING_FEE_RON=Decimal('19.90'))
    def test_cart_totals_and_order_shipping_snapshot(self):
        self.assertEqual(self.client.get(reverse('cart')).context['total'], Decimal('0'))
        self.add()
        response = self.client.get(reverse('cart'))
        self.assertEqual(response.context['subtotal'], Decimal('25.50'))
        self.assertEqual(response.context['shipping_cost'], Decimal('19.90'))
        self.assertEqual(response.context['total'], Decimal('45.40'))
        self.client.post(reverse('checkout'), self.checkout_data())
        order = Order.objects.get()
        with override_settings(SHIPPING_FEE_RON=Decimal('29.90')):
            response = self.client.get(reverse('order', args=[order.pk]))
            self.assertEqual(response.context['order'].shipping_cost, Decimal('19.90'))

    def test_cod_confirmation_applies_only_to_delivered_cod_orders(self):
        from django.contrib.auth import get_user_model
        admin = get_user_model().objects.create_superuser(username='admin', email='admin@example.com', password=None)
        self.add()
        self.client.post(reverse('checkout'), self.checkout_data())
        cod = Order.objects.get()
        self.client.force_login(admin)
        data = {'action': 'confirm_cod_payment', '_selected_action': str(cod.pk), 'index': 0}
        self.client.post('/admin/store/order/', data)
        cod.refresh_from_db()
        self.assertEqual(cod.payment_status, 'pending')
        cod.fulfillment_status = Order.Fulfillment.DELIVERED
        cod.save(update_fields=['fulfillment_status'])
        self.client.post('/admin/store/order/', data)
        cod.refresh_from_db()
        self.assertEqual(cod.payment_status, 'paid')
        cod.payment_method = Order.Payment.TEST
        cod.payment_status = Order.Status.PENDING
        cod.save(update_fields=['payment_method', 'payment_status'])
        self.client.post('/admin/store/order/', data)
        cod.refresh_from_db()
        self.assertEqual(cod.payment_status, 'pending')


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
            payloads.append({'name': 'Client', 'email': 'test@example.com', 'phone': '0712345678', 'county': 'Cluj', 'city': 'Cluj-Napoca', 'address': 'Strada Test 1', 'postal_code': '400001', 'payment_method': 'cod', 'checkout_token': client.session['checkout_token']})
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
